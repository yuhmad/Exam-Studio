import {
  createSubjectRecord,
  isSubjectId,
  normalizeDailyMinutes,
  normalizeExamDates,
} from '@shared/subjects';
import {
  MAX_FLASHCARD_REVIEW_LOG,
  MAX_RECENT_ATTEMPT_IDS,
  SUBJECT_IDS,
  extractPayloadEntityKey,
  isClosedExamAttemptStatus,
  maxHlc,
  projectAppSettingsForSync,
  projectReadingProgressForSync,
  receiveHlc,
  tickHlc,
  tryParseHlc,
  type HlcTimestamp,
  type SubjectId,
  type SyncEntityType,
} from '@shared/sync-contract';
import Dexie, {
  type DBCore,
  type DBCoreMutateRequest,
  type DBCoreMutateResponse,
  type DBCoreTable,
  type DBCoreTransaction,
  type Middleware,
  type Transaction,
} from 'dexie';
import type {
  AppSettingsRecord,
  FlashcardProgressRecord,
  LessonProgressRecord,
  MistakeRecord,
  QuestionProgressRecord,
  ReadingProgressRecord,
  RoadmapPlanRecord,
} from '../core/types';
import { getDeviceShort8, randomUuidLower } from './syncDevice';
import {
  DEFAULT_SHARED_DAILY_MINUTES,
  DEFAULT_SHARED_EXAM_DATES,
  canonicalStringify,
  normalizeMistakeHistory,
  pruneCausalClockMap,
} from './syncMerge';
import {
  DEXIE_TABLE_TO_ENTITY_TYPE,
  SYNC_META_KEYS,
  SYNC_PRIORITY,
  makeSyncEntityId,
  type PracticeAttemptRecord,
  type SyncEntityMetaEntry,
  type SyncMetaEntry,
  type SyncOutboxEntry,
  type SyncTombstoneEntry,
} from './syncTypes';

export type OutboxMutationListener = (info: { priority: number }) => void;

const SYNC_INTERNAL_STORES = [
  '_syncOutbox',
  '_syncMeta',
  '_syncTombstones',
  '_syncEntityMeta',
] as const;

/** Minimum elapsed gap before a view-only `lessonProgress` timestamp tick emits a cloud write. */
export const LESSON_VIEW_SYNC_MIN_GAP_MS = 5 * 60 * 1000;

function omitUpdatedAt(row: Record<string, unknown>): Record<string, unknown> {
  const { updatedAt: _ignored, ...rest } = row;
  return rest;
}

function sortedUniqueStrings(values: readonly string[]): string[] {
  return Array.from(new Set(values)).sort((a, b) => (a < b ? -1 : a > b ? 1 : 0));
}

const outboxListeners = new WeakMap<Dexie, OutboxMutationListener | null>();
const lastHlcCache = new WeakMap<Dexie, HlcTimestamp | null>();
const suppressedDexieTxs = new WeakSet<Transaction>();
const suppressedCoreTxs = new WeakSet<DBCoreTransaction>();
const txMaxPriority = new WeakMap<DBCoreTransaction, number>();
const txCompleteHooked = new WeakSet<DBCoreTransaction>();

// `isSubjectId` imported from `@shared/subjects` (configuration-driven SUBJECT_IDS).

export function setRegisteredOutboxListener(
  database: Dexie,
  listener: OutboxMutationListener | null,
): void {
  outboxListeners.set(database, listener);
}

export function notifyRegisteredOutboxListener(database: Dexie, priority: number): void {
  const listener = outboxListeners.get(database);
  if (listener) {
    listener({ priority });
  }
}

export function seedLastHlcCache(database: Dexie, hlc: HlcTimestamp | null): void {
  if (!hlc || !tryParseHlc(hlc)) return;
  const current = lastHlcCache.get(database) ?? null;
  lastHlcCache.set(database, maxHlc(current, hlc));
}

export function resetLastHlcCache(database: Dexie, hlc: HlcTimestamp | null): void {
  lastHlcCache.set(database, hlc);
}

/**
 * Synchronously mints a strictly monotonic HLC for `database`, merging both
 * the persisted `_syncMeta.lastHlc` and the per-database in-memory cache so
 * parallel `Promise.all` writes within a single transaction stay strictly ordered.
 */
export function mintDatabaseHlc(
  database: Dexie,
  storedLastHlc: HlcTimestamp | null,
  nowMs: number,
  deviceShort8: string,
): HlcTimestamp {
  const cached = lastHlcCache.get(database) ?? null;
  const validStored = storedLastHlc && tryParseHlc(storedLastHlc) ? storedLastHlc : null;
  const baseline = maxHlc(cached, validStored);
  const safeNowMs = Math.max(0, Math.trunc(nowMs));
  const next = tickHlc(baseline, safeNowMs, deviceShort8);
  lastHlcCache.set(database, next);
  return next;
}

/**
 * Runs `fn` inside a Dexie readwrite transaction on `database` whose writes are
 * strictly suppressed from generating `_syncOutbox` / `_syncTombstones` rows.
 * Scoped via `WeakSet` on Dexie `Transaction` and `DBCoreTransaction` instances
 * so concurrent user writes outside this call are NEVER suppressed.
 */
export async function runWithSuppressedOutbox<T>(
  database: Dexie,
  fn: () => Promise<T>,
): Promise<T> {
  const activeTx = Dexie.currentTransaction;
  if (activeTx && activeTx.db === database && suppressedDexieTxs.has(activeTx)) {
    return fn();
  }
  return database.transaction('rw', database.tables, (tx) => {
    suppressedDexieTxs.add(tx);
    return fn();
  });
}

function isCurrentTxSuppressed(database: Dexie, coreTx?: DBCoreTransaction): boolean {
  if (coreTx && suppressedCoreTxs.has(coreTx)) {
    return true;
  }
  const activeTx = Dexie.currentTransaction;
  if (activeTx && activeTx.db === database && suppressedDexieTxs.has(activeTx)) {
    if (coreTx) {
      suppressedCoreTxs.add(coreTx);
    }
    return true;
  }
  return false;
}

function scheduleCommitNotification(
  database: Dexie,
  coreTx: DBCoreTransaction,
  priority: number,
): void {
  const prev = txMaxPriority.get(coreTx) ?? 0;
  if (priority > prev) {
    txMaxPriority.set(coreTx, priority);
  }
  if (txCompleteHooked.has(coreTx)) return;
  txCompleteHooked.add(coreTx);

  const maybeIdbTx = coreTx as unknown as {
    addEventListener?: (type: string, cb: () => void, opts?: { once?: boolean }) => void;
  };
  if (typeof maybeIdbTx.addEventListener === 'function') {
    maybeIdbTx.addEventListener(
      'complete',
      () => {
        notifyRegisteredOutboxListener(database, txMaxPriority.get(coreTx) ?? priority);
      },
      { once: true },
    );
  } else {
    queueMicrotask(() => {
      notifyRegisteredOutboxListener(database, txMaxPriority.get(coreTx) ?? priority);
    });
  }
}

function priorityForMutation(
  entityType: SyncEntityType,
  op: 'upsert' | 'delete',
  record?: Record<string, unknown>,
): number {
  if (entityType === 'exam_attempt') {
    if (op === 'upsert' && record && typeof record.status === 'string' && isClosedExamAttemptStatus(record.status)) {
      return SYNC_PRIORITY.CLOSED_EXAM_ATTEMPT;
    }
    return SYNC_PRIORITY.EXAM_ATTEMPT_IN_PROGRESS;
  }
  if (entityType === 'practice_attempt') {
    return SYNC_PRIORITY.PRACTICE_ATTEMPT;
  }
  if (entityType === 'practice_session') {
    return SYNC_PRIORITY.PRACTICE_SESSION;
  }
  return SYNC_PRIORITY.DEFAULT;
}

function hasReadingProgressSyncedDiff(
  prev: ReadingProgressRecord,
  next: ReadingProgressRecord,
): boolean {
  if (prev.lastPage !== next.lastPage) return true;
  if ((prev.totalPages ?? null) !== (next.totalPages ?? null)) return true;
  if (prev.pageBookmarks.length !== next.pageBookmarks.length) return true;
  for (let i = 0; i < prev.pageBookmarks.length; i += 1) {
    const a = prev.pageBookmarks[i];
    const b = next.pageBookmarks[i];
    if (!a || !b || a.page !== b.page || a.label !== b.label || a.createdAt !== b.createdAt) {
      return true;
    }
  }
  return false;
}

function makeDefaultAppSettingsReset(hlc: HlcTimestamp, nowMs: number): {
  wirePayload: Record<string, unknown>;
  fieldClocks: NonNullable<SyncEntityMetaEntry['fieldClocks']>;
} {
  const fieldClocks: NonNullable<SyncEntityMetaEntry['fieldClocks']> = {
    examDates: createSubjectRecord(() => hlc),
    dailyMinutes: createSubjectRecord(() => hlc),
  };
  const wirePayload = projectAppSettingsForSync({
    examDates: { ...DEFAULT_SHARED_EXAM_DATES },
    dailyMinutes: { ...DEFAULT_SHARED_DAILY_MINUTES },
    fieldClocks,
    updatedAt: nowMs,
  });
  return { wirePayload, fieldClocks };
}

function toRecordMap(
  keys: readonly string[],
  rows: readonly unknown[],
): Map<string, Record<string, unknown> | undefined> {
  const map = new Map<string, Record<string, unknown> | undefined>();
  for (let i = 0; i < keys.length; i += 1) {
    const key = keys[i];
    if (!key) continue;
    const row = rows[i];
    map.set(key, row && typeof row === 'object' ? (row as Record<string, unknown>) : undefined);
  }
  return map;
}

interface InternalTables {
  outbox: DBCoreTable;
  meta: DBCoreTable;
  tombstones: DBCoreTable;
  entityMeta: DBCoreTable;
  practiceAttempts: DBCoreTable;
}

async function readClockState(
  metaTable: DBCoreTable,
  trans: DBCoreTransaction,
): Promise<{ storedLastHlc: HlcTimestamp | null; serverClockOffsetMs: number }> {
  const rows = (await metaTable.getMany({
    trans,
    keys: [SYNC_META_KEYS.LAST_HLC, SYNC_META_KEYS.SERVER_CLOCK_OFFSET_MS],
  })) as Array<SyncMetaEntry | undefined>;
  const lastHlcRaw = rows[0]?.value;
  const offsetRaw = rows[1]?.value;
  const storedLastHlc =
    typeof lastHlcRaw === 'string' && tryParseHlc(lastHlcRaw) ? lastHlcRaw : null;
  const serverClockOffsetMs =
    typeof offsetRaw === 'number' && Number.isFinite(offsetRaw) ? offsetRaw : 0;
  return { storedLastHlc, serverClockOffsetMs };
}

export interface OutboxMiddlewareOptions {
  database: Dexie;
  getDeviceShort?: () => string;
}

/**
 * Dexie 4 DBCore middleware that captures all local mutations across the 13 synced
 * tables into `_syncOutbox`, `_syncEntityMeta`, `_syncTombstones`, and `_syncMeta`
 * inside the exact same atomic IndexedDB `readwrite` transaction.
 *
 * Also handles:
 * - Fresh monotonic HLC minting (immune to stale `updatedAt` restores like Bookmark Undo).
 * - Semantic diffs against prior rows + sidecar `_syncEntityMeta` so fresh object-literal
 *   `put()` calls without `...existing` never discard causal clocks or replay logs.
 * - Strict exclusion of `customPdfs`, `readingProgress` with `isCustomPdf === true`,
 *   `readingProgress.zoomPercent`-only writes, and `appSettings` device-local fields.
 * - Synthetic immutable `practice_attempt` event emission on `questionProgress` increments.
 */
export function createOutboxMiddleware(options: OutboxMiddlewareOptions): Middleware<DBCore> {
  const { database } = options;
  const resolveDeviceShort = options.getDeviceShort ?? getDeviceShort8;

  return {
    stack: 'dbcore',
    name: 'examStudioSyncOutbox',
    create(downlevelDatabase: DBCore): DBCore {
      const getInternalTables = (): InternalTables => ({
        outbox: downlevelDatabase.table('_syncOutbox'),
        meta: downlevelDatabase.table('_syncMeta'),
        tombstones: downlevelDatabase.table('_syncTombstones'),
        entityMeta: downlevelDatabase.table('_syncEntityMeta'),
        practiceAttempts: downlevelDatabase.table('practiceAttempts'),
      });

      return {
        ...downlevelDatabase,
        transaction(tables, mode, txOptions) {
          const suppressed = isCurrentTxSuppressed(database);
          let expandedTables = tables;
          if (
            mode === 'readwrite' &&
            !suppressed &&
            tables.some((name) => Object.prototype.hasOwnProperty.call(DEXIE_TABLE_TO_ENTITY_TYPE, name))
          ) {
            const storeSet = new Set<string>(tables);
            for (const internal of SYNC_INTERNAL_STORES) {
              storeSet.add(internal);
            }
            if (storeSet.has('questionProgress')) {
              storeSet.add('practiceAttempts');
            }
            expandedTables = Array.from(storeSet);
          }
          const coreTx = downlevelDatabase.transaction(expandedTables, mode, txOptions);
          if (suppressed) {
            suppressedCoreTxs.add(coreTx);
          }
          return coreTx;
        },

        table(tableName: string): DBCoreTable {
          const downlevelTable = downlevelDatabase.table(tableName);
          const entityType = DEXIE_TABLE_TO_ENTITY_TYPE[tableName];
          if (!entityType) {
            return downlevelTable;
          }

          return {
            ...downlevelTable,
            async mutate(req: DBCoreMutateRequest): Promise<DBCoreMutateResponse> {
              if (isCurrentTxSuppressed(database, req.trans)) {
                return downlevelTable.mutate(req);
              }

              const internal = getInternalTables();
              const deviceShort8 = resolveDeviceShort();

              if (req.type === 'add' || req.type === 'put') {
                const rawKeys: Array<string | null> = req.values.map((val, idx) => {
                  const explicit = req.keys?.[idx];
                  if (typeof explicit === 'string') return explicit;
                  if (val && typeof val === 'object') {
                    return extractPayloadEntityKey(entityType, val as Record<string, unknown>);
                  }
                  return null;
                });
                const uniqueKeys = Array.from(
                  new Set(rawKeys.filter((k): k is string => k !== null)),
                );
                const uniqueEntityIds = uniqueKeys.map((k) => makeSyncEntityId(entityType, k));

                const [prevRowsArr, prevMetaArr, prevTombArr, prevOutboxArr, clockState] =
                  await Promise.all([
                    uniqueKeys.length > 0
                      ? downlevelTable.getMany({ trans: req.trans, keys: uniqueKeys })
                      : Promise.resolve([]),
                    uniqueEntityIds.length > 0
                      ? internal.entityMeta.getMany({ trans: req.trans, keys: uniqueEntityIds })
                      : Promise.resolve([]),
                    uniqueEntityIds.length > 0
                      ? internal.tombstones.getMany({ trans: req.trans, keys: uniqueEntityIds })
                      : Promise.resolve([]),
                    uniqueEntityIds.length > 0
                      ? internal.outbox.getMany({ trans: req.trans, keys: uniqueEntityIds })
                      : Promise.resolve([]),
                    readClockState(internal.meta, req.trans),
                  ]);

                const response = await downlevelTable.mutate(req);

                const prevRowMap = toRecordMap(uniqueKeys, prevRowsArr);
                const prevMetaMap = new Map<string, SyncEntityMetaEntry | undefined>();
                const prevTombMap = new Map<string, SyncTombstoneEntry | undefined>();
                const prevOutboxMap = new Map<string, SyncOutboxEntry | undefined>();
                for (let i = 0; i < uniqueEntityIds.length; i += 1) {
                  const eid = uniqueEntityIds[i]!;
                  prevMetaMap.set(eid, prevMetaArr[i] as SyncEntityMetaEntry | undefined);
                  prevTombMap.set(eid, prevTombArr[i] as SyncTombstoneEntry | undefined);
                  prevOutboxMap.set(eid, prevOutboxArr[i] as SyncOutboxEntry | undefined);
                }

                const metaWrites = new Map<string, SyncEntityMetaEntry>();
                const outboxWrites = new Map<string, SyncOutboxEntry>();
                const tombDeletes = new Set<string>();
                const attemptInserts: PracticeAttemptRecord[] = [];
                let latestMintedHlc: HlcTimestamp | null = null;
                let maxPriority = 0;

                const mint = (nowMs: number): HlcTimestamp => {
                  const next = mintDatabaseHlc(database, clockState.storedLastHlc, nowMs, deviceShort8);
                  latestMintedHlc = next;
                  return next;
                };

                const wallNow = Date.now();
                const adjustedNow = Math.max(0, wallNow + clockState.serverClockOffsetMs);

                for (let i = 0; i < req.values.length; i += 1) {
                  if (response.failures && Object.prototype.hasOwnProperty.call(response.failures, i)) {
                    continue;
                  }
                  const rawValue = req.values[i];
                  if (!rawValue || typeof rawValue !== 'object') continue;
                  const nextRow = rawValue as Record<string, unknown>;
                  const resultKey = response.results?.[i];
                  const entityKey =
                    rawKeys[i] ?? (typeof resultKey === 'string' ? resultKey : null);
                  if (!entityKey) continue;

                  const entityId = makeSyncEntityId(entityType, entityKey);
                  const prevRow = prevRowMap.get(entityKey);
                  const prevMeta = metaWrites.get(entityId) ?? prevMetaMap.get(entityId);
                  const prevTomb = prevTombMap.get(entityId);
                  const prevOutbox = outboxWrites.get(entityId) ?? prevOutboxMap.get(entityId);
                  const baseServerRev = Math.max(
                    prevMeta?.serverRev ?? 0,
                    prevTomb?.serverRev ?? 0,
                    prevOutbox?.baseServerRev ?? 0,
                  );

                  let subjectId: SubjectId | null = null;
                  if (entityType !== 'app_settings') {
                    if (!isSubjectId(nextRow.subjectId)) continue;
                    subjectId = nextRow.subjectId;
                  }

                  let wirePayload: Record<string, unknown> | null = null;
                  let nextMeta: SyncEntityMetaEntry | null = null;
                  let entryHlc: HlcTimestamp | null = null;

                  switch (entityType) {
                    case 'app_settings': {
                      const nextSettings = nextRow as unknown as AppSettingsRecord;
                      const prevSettings = prevRow as unknown as AppSettingsRecord | undefined;
                      const nextDates = normalizeExamDates(nextSettings.examDates);
                      const nextMinutes = normalizeDailyMinutes(nextSettings.dailyMinutes);
                      const baseDates = prevSettings
                        ? normalizeExamDates(prevSettings.examDates)
                        : DEFAULT_SHARED_EXAM_DATES;
                      const baseMinutes = prevSettings
                        ? normalizeDailyMinutes(prevSettings.dailyMinutes)
                        : DEFAULT_SHARED_DAILY_MINUTES;

                      const changedDates: SubjectId[] = [];
                      const changedMinutes: SubjectId[] = [];
                      for (const s of SUBJECT_IDS) {
                        if (nextDates[s] !== baseDates[s]) changedDates.push(s);
                        if (nextMinutes[s] !== baseMinutes[s]) changedMinutes.push(s);
                      }
                      if (changedDates.length === 0 && changedMinutes.length === 0) {
                        prevRowMap.set(entityKey, nextRow);
                        continue;
                      }
                      entryHlc = mint(adjustedNow);
                      const fieldClocks: NonNullable<SyncEntityMetaEntry['fieldClocks']> = {
                        examDates: { ...(prevMeta?.fieldClocks?.examDates ?? {}) },
                        dailyMinutes: { ...(prevMeta?.fieldClocks?.dailyMinutes ?? {}) },
                      };
                      for (const s of changedDates) fieldClocks.examDates[s] = entryHlc;
                      for (const s of changedMinutes) fieldClocks.dailyMinutes[s] = entryHlc;

                      wirePayload = projectAppSettingsForSync({
                        examDates: nextDates,
                        dailyMinutes: nextMinutes,
                        fieldClocks,
                        updatedAt: nextSettings.updatedAt,
                      });
                      nextMeta = {
                        id: entityId,
                        entityType,
                        entityKey,
                        serverRev: baseServerRev,
                        hlc: entryHlc,
                        updatedAt: wallNow,
                        fieldClocks,
                      };
                      break;
                    }

                    case 'reading_progress': {
                      const nextRead = nextRow as unknown as ReadingProgressRecord;
                      if (nextRead.isCustomPdf) {
                        prevRowMap.set(entityKey, nextRow);
                        continue;
                      }
                      const prevRead = prevRow as unknown as ReadingProgressRecord | undefined;
                      if (prevRead && !prevRead.isCustomPdf && !hasReadingProgressSyncedDiff(prevRead, nextRead)) {
                        prevRowMap.set(entityKey, nextRow);
                        continue;
                      }
                      entryHlc = mint(adjustedNow);
                      const pageBookmarkClocks: Record<string, HlcTimestamp> = {
                        ...(prevMeta?.pageBookmarkClocks ?? {}),
                      };
                      const removedPageBookmarkKeys: Record<string, HlcTimestamp> = {
                        ...(prevMeta?.removedPageBookmarkKeys ?? {}),
                      };
                      const prevByPage = new Map<string, ReadingProgressRecord['pageBookmarks'][number]>();
                      for (const bm of prevRead?.pageBookmarks ?? []) {
                        const key = String(bm.page);
                        prevByPage.set(key, bm);
                        if (!pageBookmarkClocks[key]) {
                          pageBookmarkClocks[key] = prevMeta?.hlc ?? entryHlc;
                        }
                      }
                      const nextPages = new Set<string>();
                      for (const bm of nextRead.pageBookmarks) {
                        const key = String(bm.page);
                        nextPages.add(key);
                        const before = prevByPage.get(key);
                        if (!before || before.label !== bm.label) {
                          pageBookmarkClocks[key] = entryHlc;
                        }
                      }
                      for (const key of prevByPage.keys()) {
                        if (!nextPages.has(key)) {
                          removedPageBookmarkKeys[key] = entryHlc;
                        }
                      }
                      const prunedAdd = pruneCausalClockMap(pageBookmarkClocks, adjustedNow);
                      const prunedRem = pruneCausalClockMap(removedPageBookmarkKeys, adjustedNow);
                      wirePayload = projectReadingProgressForSync({
                        id: nextRead.id,
                        subjectId: nextRead.subjectId,
                        materialId: nextRead.materialId,
                        isCustomPdf: false,
                        lastPage: nextRead.lastPage,
                        ...(nextRead.totalPages !== undefined ? { totalPages: nextRead.totalPages } : {}),
                        pageBookmarks: nextRead.pageBookmarks,
                        updatedAt: nextRead.updatedAt,
                        pageBookmarkClocks: prunedAdd,
                        removedPageBookmarkKeys: prunedRem,
                      });
                      nextMeta = {
                        id: entityId,
                        entityType,
                        entityKey,
                        serverRev: baseServerRev,
                        hlc: entryHlc,
                        updatedAt: wallNow,
                        pageBookmarkClocks: prunedAdd,
                        removedPageBookmarkKeys: prunedRem,
                      };
                      break;
                    }

                    case 'lesson_progress': {
                      const nextLesson = nextRow as unknown as LessonProgressRecord;
                      const prevLesson = prevRow as unknown as LessonProgressRecord | undefined;
                      if (
                        prevLesson &&
                        prevLesson.openedAt === nextLesson.openedAt &&
                        prevLesson.completedAt === nextLesson.completedAt &&
                        Math.abs(nextLesson.lastViewedAt - prevLesson.lastViewedAt) <
                          LESSON_VIEW_SYNC_MIN_GAP_MS
                      ) {
                        // Suppress scrollPosition-only and rapid same-session view ticks
                        continue;
                      }
                      entryHlc = mint(adjustedNow);
                      const completionChanged = prevLesson
                        ? prevLesson.completedAt !== nextLesson.completedAt
                        : nextLesson.completedAt !== undefined;
                      const completionStateHlc = completionChanged
                        ? entryHlc
                        : prevMeta?.completionStateHlc;
                      wirePayload = {
                        ...nextLesson,
                        ...(completionStateHlc !== undefined ? { completionStateHlc } : {}),
                      };
                      nextMeta = {
                        id: entityId,
                        entityType,
                        entityKey,
                        serverRev: baseServerRev,
                        hlc: entryHlc,
                        updatedAt: wallNow,
                        ...(completionStateHlc !== undefined ? { completionStateHlc } : {}),
                      };
                      break;
                    }

                    case 'roadmap_plan': {
                      const nextPlan = nextRow as unknown as RoadmapPlanRecord;
                      const prevPlan = prevRow as unknown as RoadmapPlanRecord | undefined;
                      const scheduleChanged =
                        !prevPlan ||
                        prevPlan.startDate !== nextPlan.startDate ||
                        prevPlan.targetExamDate !== nextPlan.targetExamDate ||
                        prevPlan.dailyMinutes !== nextPlan.dailyMinutes;
                      if (
                        prevPlan &&
                        !scheduleChanged &&
                        canonicalStringify(sortedUniqueStrings(prevPlan.completedTaskIds)) ===
                          canonicalStringify(sortedUniqueStrings(nextPlan.completedTaskIds))
                      ) {
                        prevRowMap.set(entityKey, nextRow);
                        continue;
                      }
                      entryHlc = mint(adjustedNow);
                      const scheduleHlc = scheduleChanged
                        ? entryHlc
                        : prevMeta?.scheduleHlc ?? entryHlc;

                      const taskClocks: Record<string, HlcTimestamp> = {
                        ...(prevMeta?.taskClocks ?? {}),
                      };
                      const removedTaskIds: Record<string, HlcTimestamp> = {
                        ...(prevMeta?.removedTaskIds ?? {}),
                      };
                      const prevSet = new Set(prevPlan?.completedTaskIds ?? []);
                      for (const taskId of prevSet) {
                        if (!taskClocks[taskId]) {
                          taskClocks[taskId] = prevMeta?.hlc ?? entryHlc;
                        }
                      }
                      const nextSet = new Set(nextPlan.completedTaskIds);
                      for (const taskId of nextSet) {
                        if (!prevSet.has(taskId)) {
                          taskClocks[taskId] = entryHlc;
                        }
                      }
                      for (const taskId of prevSet) {
                        if (!nextSet.has(taskId)) {
                          removedTaskIds[taskId] = entryHlc;
                        }
                      }
                      const prunedTaskClocks = pruneCausalClockMap(taskClocks, adjustedNow);
                      const prunedRemoved = pruneCausalClockMap(removedTaskIds, adjustedNow);

                      wirePayload = {
                        ...nextPlan,
                        completedTaskIds: [...nextPlan.completedTaskIds],
                        completedTaskClocks: prunedTaskClocks,
                        removedTaskIds: prunedRemoved,
                        scheduleHlc,
                      };
                      nextMeta = {
                        id: entityId,
                        entityType,
                        entityKey,
                        serverRev: baseServerRev,
                        hlc: entryHlc,
                        updatedAt: wallNow,
                        scheduleHlc,
                        taskClocks: prunedTaskClocks,
                        removedTaskIds: prunedRemoved,
                      };
                      break;
                    }

                    case 'mistake': {
                      const nextMistake = nextRow as unknown as MistakeRecord;
                      const prevMistake = prevRow as unknown as MistakeRecord | undefined;
                      const normalizedHistory = normalizeMistakeHistory(nextMistake.history);
                      const prevNormalized = prevMistake
                        ? normalizeMistakeHistory(prevMistake.history)
                        : [];
                      if (
                        prevMistake &&
                        canonicalStringify(
                          omitUpdatedAt({ ...prevMistake, history: prevNormalized }),
                        ) ===
                          canonicalStringify(
                            omitUpdatedAt({ ...nextMistake, history: normalizedHistory }),
                          )
                      ) {
                        prevRowMap.set(entityKey, nextRow);
                        continue;
                      }
                      entryHlc = mint(adjustedNow);
                      let legacyWrongBaseline =
                        prevMeta?.legacyWrongBaseline ??
                        (prevMistake
                          ? Math.max(0, prevMistake.wrongCount - prevNormalized.length)
                          : Math.max(0, nextMistake.wrongCount - normalizedHistory.length));
                      if (prevMistake && prevNormalized.length > 0) {
                        const nextKeys = new Set(normalizedHistory.map((h) => h.attemptKey));
                        let evictedCount = 0;
                        for (const oldEntry of prevNormalized) {
                          if (!nextKeys.has(oldEntry.attemptKey)) {
                            evictedCount += 1;
                          }
                        }
                        if (evictedCount > 0) {
                          legacyWrongBaseline = Math.max(
                            legacyWrongBaseline + evictedCount,
                            nextMistake.wrongCount - normalizedHistory.length,
                          );
                        }
                      }

                      const statusChanged =
                        !prevMistake ||
                        prevMistake.reviewStatus !== nextMistake.reviewStatus ||
                        nextMistake.wrongCount > prevMistake.wrongCount;
                      const noteChanged =
                        !prevMistake || prevMistake.personalNote !== nextMistake.personalNote;
                      const statusHlc = statusChanged ? entryHlc : prevMeta?.statusHlc ?? entryHlc;
                      const noteHlc = noteChanged ? entryHlc : prevMeta?.noteHlc ?? entryHlc;

                      wirePayload = {
                        ...nextMistake,
                        lastSelectedOptionIds: [...nextMistake.lastSelectedOptionIds],
                        history: normalizedHistory,
                        legacyWrongBaseline,
                        statusHlc,
                        noteHlc,
                      };
                      nextMeta = {
                        id: entityId,
                        entityType,
                        entityKey,
                        serverRev: baseServerRev,
                        hlc: entryHlc,
                        updatedAt: wallNow,
                        legacyWrongBaseline,
                        statusHlc,
                        noteHlc,
                      };
                      break;
                    }

                    case 'question_progress': {
                      const nextProg = nextRow as unknown as QuestionProgressRecord;
                      const prevProg = prevRow as unknown as QuestionProgressRecord | undefined;
                      if (
                        prevProg &&
                        canonicalStringify(omitUpdatedAt(prevRow!)) ===
                          canonicalStringify(omitUpdatedAt(nextRow))
                      ) {
                        prevRowMap.set(entityKey, nextRow);
                        continue;
                      }
                      const legacyBaseline = prevMeta?.legacyAttemptBaseline
                        ? { ...prevMeta.legacyAttemptBaseline }
                        : prevProg
                          ? {
                              attemptCount: prevProg.attemptCount,
                              correctCount: prevProg.correctCount,
                              wrongCount: prevProg.wrongCount,
                            }
                          : { attemptCount: 0, correctCount: 0, wrongCount: 0 };
                      const recentAttemptIds = [...(prevMeta?.recentAttemptIds ?? [])];

                      const deltaAttempts = nextProg.attemptCount - (prevProg?.attemptCount ?? 0);
                      const isSelfCheckVerdict =
                        typeof nextProg.lastVerdict === 'string' &&
                        nextProg.lastVerdict.startsWith('self_check');
                      if (deltaAttempts > 0 && !isSelfCheckVerdict) {
                        const deltaCorrect = Math.max(
                          0,
                          nextProg.correctCount - (prevProg?.correctCount ?? 0),
                        );
                        const deltaWrong = Math.max(
                          0,
                          nextProg.wrongCount - (prevProg?.wrongCount ?? 0),
                        );
                        const countsAsOfficialCorrect = deltaCorrect > 0;
                        const countsAsOfficialWrong = !countsAsOfficialCorrect && deltaWrong > 0;
                        if (deltaAttempts > 1) {
                          legacyBaseline.attemptCount += deltaAttempts - 1;
                          legacyBaseline.correctCount += Math.max(
                            0,
                            deltaCorrect - (countsAsOfficialCorrect ? 1 : 0),
                          );
                          legacyBaseline.wrongCount += Math.max(
                            0,
                            deltaWrong - (countsAsOfficialWrong ? 1 : 0),
                          );
                        }
                        const eventHlc = mint(adjustedNow);
                        const attemptEventId = `pa-${randomUuidLower()}`;
                        const attemptEvent: PracticeAttemptRecord = {
                          attemptEventId,
                          subjectId: nextProg.subjectId,
                          questionId: nextProg.questionId,
                          source: 'practice',
                          selectedOptionIds: [...nextProg.lastSelectedOptionIds],
                          ...(nextProg.lastTextAnswer !== undefined
                            ? { textAnswer: nextProg.lastTextAnswer }
                            : {}),
                          verdict: nextProg.lastVerdict ?? 'incorrect',
                          verificationStatus: nextProg.lastVerificationStatus ?? 'VERIFIED',
                          countsAsOfficialCorrect,
                          countsAsOfficialWrong,
                          answerContractVersion: nextProg.answerContractVersion,
                          contentVersion: nextProg.contentVersion,
                          attemptedAt: nextProg.lastAttemptAt,
                          hlc: eventHlc,
                        };
                        attemptInserts.push(attemptEvent);
                        const evtEntityId = makeSyncEntityId('practice_attempt', attemptEventId);
                        metaWrites.set(evtEntityId, {
                          id: evtEntityId,
                          entityType: 'practice_attempt',
                          entityKey: attemptEventId,
                          serverRev: 0,
                          hlc: eventHlc,
                          updatedAt: wallNow,
                        });
                        outboxWrites.set(evtEntityId, {
                          outboxId: evtEntityId,
                          entityType: 'practice_attempt',
                          entityKey: attemptEventId,
                          subjectId: nextProg.subjectId,
                          op: 'upsert',
                          baseServerRev: 0,
                          hlc: eventHlc,
                          idempotencyKey: `mut-${randomUuidLower()}`,
                          payload: { ...attemptEvent },
                          priority: SYNC_PRIORITY.PRACTICE_ATTEMPT,
                          createdAt: wallNow,
                          updatedAt: wallNow,
                          attempts: 0,
                          nextRetryAt: 0,
                        });
                        maxPriority = Math.max(maxPriority, SYNC_PRIORITY.PRACTICE_ATTEMPT);

                        recentAttemptIds.push(attemptEventId);
                        while (recentAttemptIds.length > MAX_RECENT_ATTEMPT_IDS) {
                          const evictedId = recentAttemptIds.shift();
                          if (evictedId) {
                            const evicted = (await internal.practiceAttempts.get({
                              trans: req.trans,
                              key: evictedId,
                            })) as PracticeAttemptRecord | undefined;
                            legacyBaseline.attemptCount += 1;
                            if (evicted?.countsAsOfficialCorrect) legacyBaseline.correctCount += 1;
                            if (evicted?.countsAsOfficialWrong) legacyBaseline.wrongCount += 1;
                          }
                        }
                      }

                      entryHlc = mint(adjustedNow);
                      wirePayload = {
                        ...nextProg,
                        lastSelectedOptionIds: [...nextProg.lastSelectedOptionIds],
                        legacyAttemptCount: legacyBaseline.attemptCount,
                        legacyCorrectCount: legacyBaseline.correctCount,
                        legacyWrongCount: legacyBaseline.wrongCount,
                        recentAttemptIds,
                      };
                      nextMeta = {
                        id: entityId,
                        entityType,
                        entityKey,
                        serverRev: baseServerRev,
                        hlc: entryHlc,
                        updatedAt: wallNow,
                        legacyAttemptBaseline: legacyBaseline,
                        recentAttemptIds,
                      };
                      break;
                    }

                    case 'flashcard_progress': {
                      const nextCard = nextRow as unknown as FlashcardProgressRecord;
                      const prevCard = prevRow as unknown as FlashcardProgressRecord | undefined;
                      if (
                        prevCard &&
                        canonicalStringify(omitUpdatedAt(prevRow!)) ===
                          canonicalStringify(omitUpdatedAt(nextRow))
                      ) {
                        prevRowMap.set(entityKey, nextRow);
                        continue;
                      }
                      entryHlc = mint(adjustedNow);
                      const reviewLog = (prevMeta?.reviewLog ?? []).map((e) => ({ ...e }));
                      const legacyReviewBaseline = prevMeta?.legacyReviewBaseline
                        ? { ...prevMeta.legacyReviewBaseline }
                        : prevCard
                          ? { reviewCount: prevCard.reviewCount, againCount: prevCard.againCount }
                          : { reviewCount: 0, againCount: 0 };

                      const deltaReviews = nextCard.reviewCount - (prevCard?.reviewCount ?? 0);
                      if (deltaReviews > 0 && nextCard.lastRating) {
                        const deltaAgain = Math.max(
                          0,
                          nextCard.againCount - (prevCard?.againCount ?? 0),
                        );
                        if (deltaReviews > 1) {
                          legacyReviewBaseline.reviewCount += deltaReviews - 1;
                          legacyReviewBaseline.againCount += Math.max(
                            0,
                            deltaAgain - (nextCard.lastRating === 'again' ? 1 : 0),
                          );
                        }
                        reviewLog.push({
                          reviewId: `rv-${randomUuidLower()}`,
                          rating: nextCard.lastRating,
                          reviewedAt: nextCard.lastReviewedAt ?? nextCard.updatedAt,
                          hlc: entryHlc,
                        });
                        while (reviewLog.length > MAX_FLASHCARD_REVIEW_LOG) {
                          const evicted = reviewLog.shift();
                          if (evicted) {
                            legacyReviewBaseline.reviewCount += 1;
                            if (evicted.rating === 'again') {
                              legacyReviewBaseline.againCount += 1;
                            }
                          }
                        }
                      }

                      wirePayload = {
                        ...nextCard,
                        reviewLog,
                        legacyReviewBaseline,
                      };
                      nextMeta = {
                        id: entityId,
                        entityType,
                        entityKey,
                        serverRev: baseServerRev,
                        hlc: entryHlc,
                        updatedAt: wallNow,
                        reviewLog,
                        legacyReviewBaseline,
                      };
                      break;
                    }

                    case 'practice_attempt': {
                      if (prevRow && canonicalStringify(prevRow) === canonicalStringify(nextRow)) {
                        continue;
                      }
                      const nextAttempt = nextRow as unknown as PracticeAttemptRecord;
                      if (typeof nextAttempt.hlc === 'string' && tryParseHlc(nextAttempt.hlc)) {
                        const cached = maxHlc(
                          lastHlcCache.get(database) ?? null,
                          clockState.storedLastHlc,
                        );
                        const advanced = receiveHlc(cached, nextAttempt.hlc, adjustedNow, deviceShort8);
                        lastHlcCache.set(database, advanced);
                        latestMintedHlc = advanced;
                        entryHlc = nextAttempt.hlc;
                      } else {
                        entryHlc = mint(adjustedNow);
                      }
                      wirePayload = { ...nextAttempt, hlc: entryHlc };
                      nextMeta = {
                        id: entityId,
                        entityType,
                        entityKey,
                        serverRev: baseServerRev,
                        hlc: entryHlc,
                        updatedAt: wallNow,
                      };
                      break;
                    }

                    default: {
                      // bookmark, question_draft, practice_session, exam_attempt, issue_report:
                      // ALWAYS mint a fresh HLC on create/recreate (prevRow === undefined, e.g. Bookmark Undo).
                      if (
                        prevRow &&
                        canonicalStringify(omitUpdatedAt(prevRow)) ===
                          canonicalStringify(omitUpdatedAt(nextRow))
                      ) {
                        prevRowMap.set(entityKey, nextRow);
                        continue;
                      }
                      entryHlc = mint(adjustedNow);
                      wirePayload = { ...nextRow };
                      nextMeta = {
                        id: entityId,
                        entityType,
                        entityKey,
                        serverRev: baseServerRev,
                        hlc: entryHlc,
                        updatedAt: wallNow,
                      };
                      break;
                    }
                  }

                  if (!wirePayload || !nextMeta || !entryHlc) continue;
                  const priority = priorityForMutation(entityType, 'upsert', nextRow);
                  maxPriority = Math.max(maxPriority, priority);

                  metaWrites.set(entityId, nextMeta);
                  tombDeletes.add(entityId);
                  outboxWrites.set(entityId, {
                    outboxId: entityId,
                    entityType,
                    entityKey,
                    subjectId,
                    op: 'upsert',
                    baseServerRev,
                    hlc: entryHlc,
                    idempotencyKey: `mut-${randomUuidLower()}`,
                    payload: wirePayload,
                    priority,
                    createdAt: prevOutbox?.createdAt ?? wallNow,
                    updatedAt: wallNow,
                    attempts: 0,
                    nextRetryAt: 0,
                  });
                  prevRowMap.set(entityKey, nextRow);
                }

                const ops: Array<Promise<unknown>> = [];
                if (attemptInserts.length > 0) {
                  ops.push(
                    internal.practiceAttempts.mutate({
                      trans: req.trans,
                      type: 'put',
                      values: attemptInserts,
                    }),
                  );
                }
                if (metaWrites.size > 0) {
                  ops.push(
                    internal.entityMeta.mutate({
                      trans: req.trans,
                      type: 'put',
                      values: Array.from(metaWrites.values()),
                    }),
                  );
                }
                if (tombDeletes.size > 0) {
                  ops.push(
                    internal.tombstones.mutate({
                      trans: req.trans,
                      type: 'delete',
                      keys: Array.from(tombDeletes),
                    }),
                  );
                }
                if (outboxWrites.size > 0) {
                  ops.push(
                    internal.outbox.mutate({
                      trans: req.trans,
                      type: 'put',
                      values: Array.from(outboxWrites.values()),
                    }),
                  );
                }
                if (latestMintedHlc) {
                  const metaRow: SyncMetaEntry = {
                    key: SYNC_META_KEYS.LAST_HLC,
                    value: latestMintedHlc,
                    updatedAt: wallNow,
                  };
                  ops.push(
                    internal.meta.mutate({
                      trans: req.trans,
                      type: 'put',
                      values: [metaRow],
                    }),
                  );
                }

                if (ops.length > 0) {
                  await Promise.all(ops);
                }
                if (outboxWrites.size > 0) {
                  scheduleCommitNotification(database, req.trans, maxPriority);
                }
                return response;
              }

              if (req.type === 'delete' || req.type === 'deleteRange') {
                let candidateRows: Array<{ key: string; row: Record<string, unknown> }> = [];
                if (req.type === 'delete') {
                  const strKeys = req.keys.filter((k): k is string => typeof k === 'string');
                  if (strKeys.length > 0) {
                    const fetched = await downlevelTable.getMany({ trans: req.trans, keys: strKeys });
                    for (let i = 0; i < strKeys.length; i += 1) {
                      const row = fetched[i];
                      if (row && typeof row === 'object') {
                        candidateRows.push({
                          key: strKeys[i]!,
                          row: row as Record<string, unknown>,
                        });
                      }
                    }
                  }
                } else {
                  const queryRes = await downlevelTable.query({
                    trans: req.trans,
                    query: { index: downlevelTable.schema.primaryKey, range: req.range },
                    values: true,
                  });
                  for (const item of queryRes.result) {
                    if (!item || typeof item !== 'object') continue;
                    const rec = item as Record<string, unknown>;
                    const key = extractPayloadEntityKey(entityType, rec);
                    if (key) {
                      candidateRows.push({ key, row: rec });
                    }
                  }
                }

                if (entityType === 'reading_progress') {
                  candidateRows = candidateRows.filter((entry) => entry.row.isCustomPdf !== true);
                }

                if (candidateRows.length === 0) {
                  return downlevelTable.mutate(req);
                }

                const entityIds = candidateRows.map((entry) =>
                  makeSyncEntityId(entityType, entry.key),
                );
                const [prevMetaArr, prevTombArr, prevOutboxArr, clockState] = await Promise.all([
                  internal.entityMeta.getMany({ trans: req.trans, keys: entityIds }),
                  internal.tombstones.getMany({ trans: req.trans, keys: entityIds }),
                  internal.outbox.getMany({ trans: req.trans, keys: entityIds }),
                  readClockState(internal.meta, req.trans),
                ]);

                const response = await downlevelTable.mutate(req);

                const wallNow = Date.now();
                const adjustedNow = Math.max(0, wallNow + clockState.serverClockOffsetMs);
                const tombWrites: SyncTombstoneEntry[] = [];
                const outboxWrites: SyncOutboxEntry[] = [];
                const metaWrites: SyncEntityMetaEntry[] = [];
                let latestMintedHlc: HlcTimestamp | null = null;
                let maxPriority = 0;

                for (let i = 0; i < candidateRows.length; i += 1) {
                  const { key, row } = candidateRows[i]!;
                  const entityId = entityIds[i]!;
                  const prevMeta = prevMetaArr[i] as SyncEntityMetaEntry | undefined;
                  const prevTomb = prevTombArr[i] as SyncTombstoneEntry | undefined;
                  const prevOutbox = prevOutboxArr[i] as SyncOutboxEntry | undefined;
                  const baseServerRev = Math.max(
                    prevMeta?.serverRev ?? 0,
                    prevTomb?.serverRev ?? 0,
                    prevOutbox?.baseServerRev ?? 0,
                  );

                  const hlc = mintDatabaseHlc(
                    database,
                    clockState.storedLastHlc,
                    adjustedNow,
                    deviceShort8,
                  );
                  latestMintedHlc = hlc;

                  if (entityType === 'app_settings') {
                    // Protocol forbids deleting app_settings singleton; emit upsert resetting shared fields.
                    const { wirePayload, fieldClocks } = makeDefaultAppSettingsReset(hlc, adjustedNow);
                    metaWrites.push({
                      id: entityId,
                      entityType,
                      entityKey: 'singleton',
                      serverRev: baseServerRev,
                      hlc,
                      updatedAt: wallNow,
                      fieldClocks,
                    });
                    const priority = SYNC_PRIORITY.DEFAULT;
                    maxPriority = Math.max(maxPriority, priority);
                    outboxWrites.push({
                      outboxId: entityId,
                      entityType,
                      entityKey: 'singleton',
                      subjectId: null,
                      op: 'upsert',
                      baseServerRev,
                      hlc,
                      idempotencyKey: `mut-${randomUuidLower()}`,
                      payload: wirePayload,
                      priority,
                      createdAt: prevOutbox?.createdAt ?? wallNow,
                      updatedAt: wallNow,
                      attempts: 0,
                      nextRetryAt: 0,
                    });
                    continue;
                  }

                  if (!isSubjectId(row.subjectId)) continue;
                  const priority = priorityForMutation(entityType, 'delete', row);
                  maxPriority = Math.max(maxPriority, priority);

                  tombWrites.push({
                    id: entityId,
                    entityType,
                    entityKey: key,
                    subjectId: row.subjectId,
                    hlc,
                    serverRev: baseServerRev,
                    deletedAt: wallNow,
                  });
                  metaWrites.push({
                    id: entityId,
                    entityType,
                    entityKey: key,
                    serverRev: baseServerRev,
                    hlc,
                    updatedAt: wallNow,
                  });
                  outboxWrites.push({
                    outboxId: entityId,
                    entityType,
                    entityKey: key,
                    subjectId: row.subjectId,
                    op: 'delete',
                    baseServerRev,
                    hlc,
                    idempotencyKey: `mut-${randomUuidLower()}`,
                    payload: null,
                    priority,
                    createdAt: prevOutbox?.createdAt ?? wallNow,
                    updatedAt: wallNow,
                    attempts: 0,
                    nextRetryAt: 0,
                  });
                }

                const ops: Array<Promise<unknown>> = [];
                if (tombWrites.length > 0) {
                  ops.push(
                    internal.tombstones.mutate({
                      trans: req.trans,
                      type: 'put',
                      values: tombWrites,
                    }),
                  );
                }
                if (metaWrites.length > 0) {
                  ops.push(
                    internal.entityMeta.mutate({
                      trans: req.trans,
                      type: 'put',
                      values: metaWrites,
                    }),
                  );
                }
                if (outboxWrites.length > 0) {
                  ops.push(
                    internal.outbox.mutate({
                      trans: req.trans,
                      type: 'put',
                      values: outboxWrites,
                    }),
                  );
                }
                if (latestMintedHlc) {
                  const metaRow: SyncMetaEntry = {
                    key: SYNC_META_KEYS.LAST_HLC,
                    value: latestMintedHlc,
                    updatedAt: wallNow,
                  };
                  ops.push(
                    internal.meta.mutate({
                      trans: req.trans,
                      type: 'put',
                      values: [metaRow],
                    }),
                  );
                }

                if (ops.length > 0) {
                  await Promise.all(ops);
                }
                if (outboxWrites.length > 0) {
                  scheduleCommitNotification(database, req.trans, maxPriority);
                }
                return response;
              }

              return downlevelTable.mutate(req);
            },
          };
        },
      };
    },
  };
}
