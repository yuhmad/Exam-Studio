import {
  isSubjectId,
  normalizeDailyMinutes,
  normalizeExamDates,
} from '@shared/subjects';
import {
  ENTITY_TYPE_TO_DEXIE_TABLE,
  IDEMPOTENCY_KEY_REGEX,
  SUBJECT_IDS,
  extractPayloadEntityKey,
  formatHlc,
  isClosedExamAttemptStatus,
  measureUtf8Bytes,
  tryParseHlc,
  type HlcTimestamp,
  type SubjectId,
  type SyncEntityType,
} from '@shared/sync-contract';
import type { Table } from 'dexie';
import type { AppSettingsRecord } from '../core/types';
import { exportBackupJson } from './backup';
import {
  createDefaultAppSettings,
  getGuestDatabase,
  runWithoutSyncOutbox,
  type ExamStudioDatabase,
} from './db';
import { mintDatabaseHlc } from './outboxMiddleware';
import {
  getDeviceShort8,
  hashUserIdPrefix,
  readGuestMigrationDecision,
  sha256HexBrowser,
  sha256HexSync,
  writeGuestMigrationDecision,
} from './syncDevice';
import {
  DEFAULT_SHARED_DAILY_MINUTES,
  DEFAULT_SHARED_EXAM_DATES,
  canonicalStringify,
  fromWirePayloadToLocal,
  mergeEntityRecord,
  toWirePayloadWithMeta,
} from './syncMerge';
import {
  SYNC_META_KEYS,
  SYNC_PRIORITY,
  makeSyncEntityId,
  type GuestDataCounts,
  type GuestDataSummary,
  type MigrationDecision,
  type MigrationJournalEntry,
  type MigrationResult,
} from './syncTypes';

const MAX_INLINE_BACKUP_BYTES = 8 * 1024 * 1024; // 8 MiB
const BACKUP_RETENTION_MS = 7 * 24 * 60 * 60 * 1000; // 7 days

const MIGRATABLE_SUBJECT_ENTITIES: readonly SyncEntityType[] = [
  'practice_attempt',
  'question_progress',
  'question_draft',
  'practice_session',
  'exam_attempt',
  'mistake',
  'bookmark',
  'lesson_progress',
  'flashcard_progress',
  'roadmap_plan',
  'reading_progress',
  'issue_report',
];

function getEntityTable(
  database: ExamStudioDatabase,
  entityType: SyncEntityType,
): Table<Record<string, unknown>, string> {
  return database.table(ENTITY_TYPE_TO_DEXIE_TABLE[entityType]) as Table<
    Record<string, unknown>,
    string
  >;
}

function isAppSettingsSharedCustomized(settings: AppSettingsRecord | undefined): boolean {
  if (!settings) return false;
  const dates = normalizeExamDates(settings.examDates);
  const minutes = normalizeDailyMinutes(settings.dailyMinutes);
  for (const s of SUBJECT_IDS) {
    if (dates[s] !== DEFAULT_SHARED_EXAM_DATES[s]) return true;
    if (minutes[s] !== DEFAULT_SHARED_DAILY_MINUTES[s]) return true;
  }
  return false;
}

function buildMigrationIdempotencyKey(
  runShort: string,
  entityType: SyncEntityType,
  entityKey: string,
): string {
  const direct = `mig:${runShort}:${entityType}:${entityKey}`;
  if (direct.length <= 128 && IDEMPOTENCY_KEY_REGEX.test(direct)) {
    return direct;
  }
  const hashed = sha256HexSync(`${entityType}:${entityKey}`).slice(0, 24);
  return `mig:${runShort}:${hashed}`;
}

function toMigrationResult(
  entry: MigrationJournalEntry,
  alreadyCompleted: boolean,
  guestCleared: boolean,
): MigrationResult {
  return {
    migrationId: entry.id,
    mode: entry.decision,
    alreadyCompleted,
    mergedRecords: entry.mergedRecords,
    preservedCloudRecords: entry.preservedCloudRecords,
    enqueuedMutations: entry.enqueuedMutations,
    localOnlyPdfsSkipped: entry.localOnlyPdfsSkipped,
    guestCleared,
    backupSaved: typeof entry.backupJson === 'string' && entry.backupJson.length > 0,
  };
}

/**
 * Inspects the local Guest database (`exam_studio_v1` by default) in read-only mode
 * and returns categorized counts, subjects present, and a deterministic digest of
 * syncable records. Local-only custom PDFs are reported separately and excluded from
 * `totalSyncableRecords` and `digest`.
 */
export async function inspectGuestData(
  guestDb: ExamStudioDatabase = getGuestDatabase(),
): Promise<GuestDataSummary> {
  const [
    appSettings,
    questionProgress,
    questionDrafts,
    practiceSessions,
    examAttempts,
    mistakes,
    bookmarks,
    lessonProgress,
    flashcardProgress,
    roadmapPlans,
    readingProgressAll,
    issueReports,
    customPdfs,
  ] = await Promise.all([
    guestDb.appSettings.get('singleton'),
    guestDb.questionProgress.toArray(),
    guestDb.questionDrafts.toArray(),
    guestDb.practiceSessions.toArray(),
    guestDb.examAttempts.toArray(),
    guestDb.mistakes.toArray(),
    guestDb.bookmarks.toArray(),
    guestDb.lessonProgress.toArray(),
    guestDb.flashcardProgress.toArray(),
    guestDb.roadmapPlans.toArray(),
    guestDb.readingProgress.toArray(),
    guestDb.issueReports.toArray(),
    guestDb.customPdfs.toArray(),
  ]);

  const readingProgressPublic = readingProgressAll.filter((r) => !r.isCustomPdf);
  const appSettingsCustomized = isAppSettingsSharedCustomized(appSettings) ? 1 : 0;
  let customPdfsBytes = 0;
  for (const pdf of customPdfs) {
    customPdfsBytes += pdf.sizeBytes;
  }

  const counts: GuestDataCounts = {
    questionProgress: questionProgress.length,
    questionDrafts: questionDrafts.length,
    practiceSessions: practiceSessions.length,
    examAttempts: examAttempts.length,
    mistakes: mistakes.length,
    bookmarks: bookmarks.length,
    lessonProgress: lessonProgress.length,
    flashcardProgress: flashcardProgress.length,
    roadmapPlans: roadmapPlans.length,
    readingProgressPublic: readingProgressPublic.length,
    issueReports: issueReports.length,
    appSettingsCustomized,
    customPdfsLocalOnly: customPdfs.length,
    customPdfsBytes,
  };

  const totalSyncableRecords =
    counts.questionProgress +
    counts.questionDrafts +
    counts.practiceSessions +
    counts.examAttempts +
    counts.mistakes +
    counts.bookmarks +
    counts.lessonProgress +
    counts.flashcardProgress +
    counts.roadmapPlans +
    counts.readingProgressPublic +
    counts.issueReports +
    counts.appSettingsCustomized;

  const subjectSet = new Set<SubjectId>();
  const fingerprintParts: string[] = [];

  const collect = <T extends { subjectId: SubjectId; updatedAt: number }>(
    tag: string,
    rows: readonly T[],
    getKey: (row: T) => string,
  ): void => {
    for (const row of rows) {
      subjectSet.add(row.subjectId);
      fingerprintParts.push(`${tag}|${getKey(row)}|${row.updatedAt}`);
    }
  };

  collect('qp', questionProgress, (r) => r.id);
  collect('qd', questionDrafts, (r) => r.id);
  collect('ps', practiceSessions, (r) => r.sessionId);
  collect('ea', examAttempts, (r) => `${r.attemptId}:${r.revision}:${r.status}`);
  collect('mk', mistakes, (r) => `${r.id}:${r.wrongCount}`);
  collect('bm', bookmarks, (r) => r.id);
  collect('lp', lessonProgress, (r) => `${r.id}:${r.completedAt ?? ''}`);
  collect('fc', flashcardProgress, (r) => `${r.id}:${r.reviewCount}`);
  collect('rp', roadmapPlans, (r) => `${r.id}:${r.completedTaskIds.length}`);
  collect('rd', readingProgressPublic, (r) => `${r.id}:${r.lastPage}:${r.pageBookmarks.length}`);
  collect('ir', issueReports, (r) => `${r.reportId}:${r.status}`);

  if (appSettings && appSettingsCustomized === 1) {
    const normDates = normalizeExamDates(appSettings.examDates);
    const normMinutes = normalizeDailyMinutes(appSettings.dailyMinutes);
    for (const s of SUBJECT_IDS) {
      if (
        normDates[s] !== DEFAULT_SHARED_EXAM_DATES[s] ||
        normMinutes[s] !== DEFAULT_SHARED_DAILY_MINUTES[s]
      ) {
        subjectSet.add(s);
      }
    }
    fingerprintParts.push(
      `as|${canonicalStringify({
        examDates: normDates,
        dailyMinutes: normMinutes,
      })}`,
    );
  }

  fingerprintParts.sort();
  const digest =
    fingerprintParts.length === 0
      ? 'empty'
      : (await sha256HexBrowser(fingerprintParts.join('\n'))).slice(0, 32);

  const subjectsPresent = SUBJECT_IDS.filter((s) => subjectSet.has(s));

  return {
    hasData: totalSyncableRecords > 0,
    totalSyncableRecords,
    counts,
    digest,
    subjectsPresent,
  };
}

async function countSyncableRecordsInDb(database: ExamStudioDatabase): Promise<number> {
  const summary = await inspectGuestData(database);
  return summary.totalSyncableRecords;
}

export async function checkGuestMigrationNeeded(
  userId: string,
  accountDb: ExamStudioDatabase,
  guestDb: ExamStudioDatabase = getGuestDatabase(),
): Promise<{
  needed: boolean;
  interrupted: boolean;
  summary: GuestDataSummary;
  existingCloudRecords: number;
}> {
  const [userIdHash, summary, existingCloudRecords, journalRows] = await Promise.all([
    hashUserIdPrefix(userId),
    inspectGuestData(guestDb),
    countSyncableRecordsInDb(accountDb),
    accountDb._migrationJournal.toArray(),
  ]);

  const userJournals = journalRows.filter((entry) => entry.userIdHash === userIdHash);
  const interruptedEntry = userJournals.find((entry) => entry.state !== 'completed');
  if (interruptedEntry) {
    return {
      needed: false,
      interrupted: true,
      summary,
      existingCloudRecords,
    };
  }

  if (!summary.hasData) {
    return {
      needed: false,
      interrupted: false,
      summary,
      existingCloudRecords,
    };
  }

  const alreadyHandledInJournal = userJournals.some(
    (entry) => entry.state === 'completed' && entry.guestDigest === summary.digest,
  );
  if (alreadyHandledInJournal) {
    return {
      needed: false,
      interrupted: false,
      summary,
      existingCloudRecords,
    };
  }

  const storedDecision = readGuestMigrationDecision(userIdHash);
  if (storedDecision && storedDecision.digest === summary.digest) {
    return {
      needed: false,
      interrupted: false,
      summary,
      existingCloudRecords,
    };
  }

  return {
    needed: true,
    interrupted: false,
    summary,
    existingCloudRecords,
  };
}

/**
 * Clears ONLY syncable learning records from `guestDb`.
 * Strictly preserves `customPdfs`, `readingProgress` rows with `isCustomPdf === true`,
 * and device-local presentation fields inside `appSettings`.
 */
async function clearSyncableGuestData(guestDb: ExamStudioDatabase): Promise<void> {
  const tables = [
    guestDb.appSettings,
    guestDb.practiceAttempts,
    guestDb.questionProgress,
    guestDb.questionDrafts,
    guestDb.practiceSessions,
    guestDb.examAttempts,
    guestDb.mistakes,
    guestDb.bookmarks,
    guestDb.lessonProgress,
    guestDb.flashcardProgress,
    guestDb.roadmapPlans,
    guestDb.readingProgress,
    guestDb.issueReports,
  ];

  await guestDb.transaction('rw', tables, async () => {
    await Promise.all([
      guestDb.practiceAttempts.clear(),
      guestDb.questionProgress.clear(),
      guestDb.questionDrafts.clear(),
      guestDb.practiceSessions.clear(),
      guestDb.examAttempts.clear(),
      guestDb.mistakes.clear(),
      guestDb.bookmarks.clear(),
      guestDb.lessonProgress.clear(),
      guestDb.flashcardProgress.clear(),
      guestDb.roadmapPlans.clear(),
      guestDb.readingProgress.filter((r) => !r.isCustomPdf).delete(),
      guestDb.issueReports.clear(),
    ]);

    const settings = await guestDb.appSettings.get('singleton');
    if (settings) {
      await guestDb.appSettings.put({
        ...settings,
        examDates: { ...DEFAULT_SHARED_EXAM_DATES },
        dailyMinutes: { ...DEFAULT_SHARED_DAILY_MINUTES },
        updatedAt: Date.now(),
      });
    }
  });
}

async function pruneOldPreMigrationBackups(
  accountDb: ExamStudioDatabase,
  keepId: string,
  nowMs: number,
): Promise<void> {
  const entries = await accountDb._migrationJournal.toArray();
  const cutoff = nowMs - BACKUP_RETENTION_MS;
  for (const entry of entries) {
    if (
      entry.id !== keepId &&
      entry.state === 'completed' &&
      entry.backupJson &&
      (entry.completedAt ?? entry.updatedAt) < cutoff
    ) {
      const { backupJson: _removed, ...rest } = entry;
      await accountDb._migrationJournal.put(rest);
    }
  }
}

async function executeMergeJournal(params: {
  journal: MigrationJournalEntry;
  accountDb: ExamStudioDatabase;
  guestDb: ExamStudioDatabase;
}): Promise<MigrationResult> {
  const { accountDb, guestDb } = params;
  let journal = { ...params.journal };
  const deviceShort8 = getDeviceShort8();
  const runShort = sha256HexSync(journal.id).slice(0, 12);

  // Step 1: persist inline pre-migration backup snapshot (<= 8 MiB, never synced to cloud)
  if (journal.state === 'init') {
    let backupJson = journal.backupJson;
    if (!backupJson) {
      try {
        const exported = await exportBackupJson({ database: guestDb });
        if (measureUtf8Bytes(exported, MAX_INLINE_BACKUP_BYTES) <= MAX_INLINE_BACKUP_BYTES) {
          backupJson = exported;
        }
      } catch {
        // Non-fatal: continue migration even if backup serialization fails
      }
    }
    const now = Date.now();
    journal = {
      ...journal,
      ...(backupJson ? { backupJson } : {}),
      state: 'backup_saved',
      updatedAt: now,
    };
    await runWithoutSyncOutbox(accountDb, async () => {
      await accountDb._migrationJournal.put(journal);
    });
  }

  // Step 2: read syncable guest rows (strictly read-only; skips customPdfs & custom readingProgress)
  if (journal.state === 'backup_saved' || journal.state === 'merging') {
    const nowStart = Date.now();
    if (journal.state === 'backup_saved') {
      journal = { ...journal, state: 'merging', updatedAt: nowStart };
      await runWithoutSyncOutbox(accountDb, async () => {
        await accountDb._migrationJournal.put(journal);
      });
    }

    const guestSettings = await guestDb.appSettings.get('singleton');
    const guestRowsByEntity = new Map<SyncEntityType, Record<string, unknown>[]>();
    for (const entityType of MIGRATABLE_SUBJECT_ENTITIES) {
      const rows = await getEntityTable(guestDb, entityType).toArray();
      guestRowsByEntity.set(
        entityType,
        entityType === 'reading_progress' ? rows.filter((r) => r.isCustomPdf !== true) : rows,
      );
    }

    // Step 3: single atomic rw transaction merging guest rows into accountDb & enqueuing deterministic outbox mutations
    await runWithoutSyncOutbox(accountDb, async () => {
      const [lastHlcRow, offsetRow] = await Promise.all([
        accountDb._syncMeta.get(SYNC_META_KEYS.LAST_HLC),
        accountDb._syncMeta.get(SYNC_META_KEYS.SERVER_CLOCK_OFFSET_MS),
      ]);
      let storedLastHlc: HlcTimestamp | null =
        typeof lastHlcRow?.value === 'string' && tryParseHlc(lastHlcRow.value)
          ? lastHlcRow.value
          : null;
      const offsetMs =
        typeof offsetRow?.value === 'number' && Number.isFinite(offsetRow.value)
          ? offsetRow.value
          : 0;
      const wallNow = Date.now();
      const adjustedNow = Math.max(0, wallNow + offsetMs);

      const mint = (): HlcTimestamp => {
        const next = mintDatabaseHlc(accountDb, storedLastHlc, adjustedNow, deviceShort8);
        storedLastHlc = next;
        return next;
      };

      let mergedRecords = 0;
      let preservedCloudRecords = 0;
      let enqueuedMutations = 0;

      // App settings: copy visual preferences locally if accountDb has none; sync shared planning fields only if customized
      const existingAcctSettings = await accountDb.appSettings.get('singleton');
      if (guestSettings && isAppSettingsSharedCustomized(guestSettings)) {
        const entityId = makeSyncEntityId('app_settings', 'singleton');
        const [acctMeta, acctOutbox] = await Promise.all([
          accountDb._syncEntityMeta.get(entityId),
          accountDb._syncOutbox.get(entityId),
        ]);
        const guestDates = normalizeExamDates(guestSettings.examDates);
        const guestMinutes = normalizeDailyMinutes(guestSettings.dailyMinutes);
        const normalizedGuestSettings: AppSettingsRecord = {
          ...guestSettings,
          examDates: guestDates,
          dailyMinutes: guestMinutes,
        };
        const guestFieldHlc = formatHlc({
          ms: Math.max(0, Math.trunc(guestSettings.updatedAt || adjustedNow)),
          counter: 0,
          node: deviceShort8,
        });
        const guestFieldClocks: NonNullable<typeof acctMeta>['fieldClocks'] = {
          examDates: {},
          dailyMinutes: {},
        };
        for (const s of SUBJECT_IDS) {
          if (guestDates[s] !== DEFAULT_SHARED_EXAM_DATES[s]) {
            guestFieldClocks.examDates[s] = guestFieldHlc;
          }
          if (guestMinutes[s] !== DEFAULT_SHARED_DAILY_MINUTES[s]) {
            guestFieldClocks.dailyMinutes[s] = guestFieldHlc;
          }
        }
        const guestWire = toWirePayloadWithMeta(
          'app_settings',
          normalizedGuestSettings as unknown as Record<string, unknown>,
          {
            id: entityId,
            entityType: 'app_settings',
            entityKey: 'singleton',
            serverRev: 0,
            hlc: guestFieldHlc,
            updatedAt: wallNow,
            fieldClocks: guestFieldClocks,
          },
        )!;

        const baseLocal = existingAcctSettings ?? {
          ...createDefaultAppSettings(wallNow),
          theme: guestSettings.theme,
          fontSize: guestSettings.fontSize,
          compactMode: guestSettings.compactMode,
        };
        const acctWire = existingAcctSettings
          ? toWirePayloadWithMeta(
              'app_settings',
              existingAcctSettings as unknown as Record<string, unknown>,
              acctMeta,
            )
          : null;

        if (!acctWire || !isAppSettingsSharedCustomized(existingAcctSettings)) {
          const nextHlc = mint();
          const freshClocks = {
            examDates: {} as Partial<Record<SubjectId, HlcTimestamp>>,
            dailyMinutes: {} as Partial<Record<SubjectId, HlcTimestamp>>,
          };
          for (const s of SUBJECT_IDS) {
            if (guestDates[s] !== DEFAULT_SHARED_EXAM_DATES[s]) {
              freshClocks.examDates[s] = nextHlc;
            }
            if (guestMinutes[s] !== DEFAULT_SHARED_DAILY_MINUTES[s]) {
              freshClocks.dailyMinutes[s] = nextHlc;
            }
          }
          const finalWire = { ...guestWire, fieldClocks: freshClocks };
          const baseServerRev = acctMeta?.serverRev ?? acctOutbox?.baseServerRev ?? 0;
          const { localRecord, entityMeta } = fromWirePayloadToLocal(
            'app_settings',
            'singleton',
            finalWire,
            baseLocal as unknown as Record<string, unknown>,
            baseServerRev,
            nextHlc,
            wallNow,
          );
          await accountDb.appSettings.put(localRecord as unknown as AppSettingsRecord);
          await accountDb._syncEntityMeta.put(entityMeta);
          await accountDb._syncOutbox.put({
            outboxId: entityId,
            entityType: 'app_settings',
            entityKey: 'singleton',
            subjectId: null,
            op: 'upsert',
            baseServerRev,
            hlc: nextHlc,
            idempotencyKey: buildMigrationIdempotencyKey(runShort, 'app_settings', 'singleton'),
            payload: finalWire,
            priority: SYNC_PRIORITY.DEFAULT,
            createdAt: acctOutbox?.createdAt ?? wallNow,
            updatedAt: wallNow,
            attempts: 0,
            nextRetryAt: 0,
          });
          mergedRecords += 1;
          enqueuedMutations += 1;
        } else {
          preservedCloudRecords += 1;
          const acctHlc = acctOutbox?.hlc ?? acctMeta?.hlc ?? mint();
          const outcome = mergeEntityRecord({
            entityType: 'app_settings',
            entityKey: 'singleton',
            localPayload: acctWire,
            localDeleted: false,
            localHlc: acctHlc,
            remotePayload: guestWire,
            remoteDeleted: false,
            remoteHlc: guestFieldHlc,
            hasLocalPending: true,
            localDeviceShort: deviceShort8,
            nowMs: wallNow,
          });
          if (
            outcome.status === 'present' &&
            canonicalStringify(outcome.wirePayload) !== canonicalStringify(acctWire)
          ) {
            const nextHlc = mint();
            const baseServerRev = acctMeta?.serverRev ?? acctOutbox?.baseServerRev ?? 0;
            const { localRecord, entityMeta } = fromWirePayloadToLocal(
              'app_settings',
              'singleton',
              outcome.wirePayload,
              baseLocal as unknown as Record<string, unknown>,
              baseServerRev,
              nextHlc,
              wallNow,
            );
            await accountDb.appSettings.put(localRecord as unknown as AppSettingsRecord);
            await accountDb._syncEntityMeta.put(entityMeta);
            await accountDb._syncOutbox.put({
              outboxId: entityId,
              entityType: 'app_settings',
              entityKey: 'singleton',
              subjectId: null,
              op: 'upsert',
              baseServerRev,
              hlc: nextHlc,
              idempotencyKey: buildMigrationIdempotencyKey(runShort, 'app_settings', 'singleton'),
              payload: outcome.wirePayload,
              priority: SYNC_PRIORITY.DEFAULT,
              createdAt: acctOutbox?.createdAt ?? wallNow,
              updatedAt: wallNow,
              attempts: 0,
              nextRetryAt: 0,
            });
            mergedRecords += 1;
            enqueuedMutations += 1;
          }
        }
      } else if (guestSettings && !existingAcctSettings) {
        await accountDb.appSettings.put({
          ...createDefaultAppSettings(wallNow),
          theme: guestSettings.theme,
          fontSize: guestSettings.fontSize,
          compactMode: guestSettings.compactMode,
        });
      }

      // Subject-scoped entities
      for (const entityType of MIGRATABLE_SUBJECT_ENTITIES) {
        const guestRows = guestRowsByEntity.get(entityType) ?? [];
        if (guestRows.length === 0) continue;
        const acctTable = getEntityTable(accountDb, entityType);

        for (const guestRow of guestRows) {
          if (entityType === 'reading_progress' && guestRow.isCustomPdf === true) {
            continue;
          }
          const entityKey = extractPayloadEntityKey(entityType, guestRow);
          if (!entityKey || !isSubjectId(guestRow.subjectId)) continue;
          const subjectId = guestRow.subjectId;
          const entityId = makeSyncEntityId(entityType, entityKey);

          const guestWire = toWirePayloadWithMeta(entityType, guestRow, null);
          if (!guestWire) continue;

          const [acctRow, acctMeta, acctOutbox] = await Promise.all([
            acctTable.get(entityKey),
            accountDb._syncEntityMeta.get(entityId),
            accountDb._syncOutbox.get(entityId),
          ]);

          const priority =
            entityType === 'exam_attempt' &&
            typeof guestWire.status === 'string' &&
            isClosedExamAttemptStatus(guestWire.status)
              ? SYNC_PRIORITY.CLOSED_EXAM_ATTEMPT
              : entityType === 'practice_attempt'
                ? SYNC_PRIORITY.PRACTICE_ATTEMPT
                : SYNC_PRIORITY.DEFAULT;

          if (!acctRow) {
            const nextHlc = mint();
            const wireToSave =
              entityType === 'practice_attempt' && typeof guestWire.hlc !== 'string'
                ? { ...guestWire, hlc: nextHlc }
                : guestWire;
            const { localRecord, entityMeta } = fromWirePayloadToLocal(
              entityType,
              entityKey,
              wireToSave,
              null,
              0,
              nextHlc,
              wallNow,
            );
            await acctTable.put(localRecord);
            await accountDb._syncEntityMeta.put(entityMeta);
            await accountDb._syncTombstones.delete(entityId);
            await accountDb._syncOutbox.put({
              outboxId: entityId,
              entityType,
              entityKey,
              subjectId,
              op: 'upsert',
              baseServerRev: 0,
              hlc: nextHlc,
              idempotencyKey: buildMigrationIdempotencyKey(runShort, entityType, entityKey),
              payload: wireToSave,
              priority,
              createdAt: wallNow,
              updatedAt: wallNow,
              attempts: 0,
              nextRetryAt: 0,
            });
            mergedRecords += 1;
            enqueuedMutations += 1;
            continue;
          }

          preservedCloudRecords += 1;
          const acctWire = toWirePayloadWithMeta(entityType, acctRow, acctMeta);
          if (!acctWire) continue;

          const guestUpdatedAt =
            typeof guestRow.updatedAt === 'number' && Number.isFinite(guestRow.updatedAt)
              ? guestRow.updatedAt
              : adjustedNow;
          const guestHlc = formatHlc({
            ms: Math.max(0, Math.trunc(guestUpdatedAt)),
            counter: 0,
            node: deviceShort8,
          });
          const acctHlc = acctOutbox?.hlc ?? acctMeta?.hlc ?? mint();

          const knownAttempts =
            entityType === 'question_progress' && typeof guestRow.questionId === 'string'
              ? await accountDb.practiceAttempts
                  .where('[subjectId+questionId]')
                  .equals([subjectId, guestRow.questionId])
                  .toArray()
              : undefined;

          // Treat existing cloud row in `accountDb` as authoritative `remote` when double-offline
          // closed exam attempts diverge, so guest attempt clones cleanly instead of mutating cloud key.
          const outcome = mergeEntityRecord({
            entityType,
            entityKey,
            localPayload: guestWire,
            localDeleted: false,
            localHlc: guestHlc,
            remotePayload: acctWire,
            remoteDeleted: false,
            remoteHlc: acctHlc,
            remoteDeviceId: 'cloud',
            remoteServerRev: acctMeta?.serverRev ?? 0,
            hasLocalPending: true,
            localDeviceShort: deviceShort8,
            knownAttempts,
            nowMs: wallNow,
          });

          if (outcome.conflict) {
            await accountDb._syncConflicts.put(outcome.conflict);
          }

          if (outcome.cloneAttempt) {
            const clone = outcome.cloneAttempt;
            const cloneId = makeSyncEntityId('exam_attempt', clone.attemptId);
            const cloneHlc = mint();
            await getEntityTable(accountDb, 'exam_attempt').put(
              clone as unknown as Record<string, unknown>,
            );
            await accountDb._syncEntityMeta.put({
              id: cloneId,
              entityType: 'exam_attempt',
              entityKey: clone.attemptId,
              serverRev: 0,
              hlc: cloneHlc,
              updatedAt: wallNow,
            });
            await accountDb._syncOutbox.put({
              outboxId: cloneId,
              entityType: 'exam_attempt',
              entityKey: clone.attemptId,
              subjectId: clone.subjectId,
              op: 'upsert',
              baseServerRev: 0,
              hlc: cloneHlc,
              idempotencyKey: buildMigrationIdempotencyKey(runShort, 'exam_attempt', clone.attemptId),
              payload: clone as unknown as Record<string, unknown>,
              priority: SYNC_PRIORITY.CLOSED_EXAM_ATTEMPT,
              createdAt: wallNow,
              updatedAt: wallNow,
              attempts: 0,
              nextRetryAt: 0,
            });
            mergedRecords += 1;
            enqueuedMutations += 1;
          }

          if (
            outcome.status === 'present' &&
            canonicalStringify(outcome.wirePayload) !== canonicalStringify(acctWire)
          ) {
            const nextHlc = mint();
            const baseServerRev = acctMeta?.serverRev ?? acctOutbox?.baseServerRev ?? 0;
            const { localRecord, entityMeta } = fromWirePayloadToLocal(
              entityType,
              entityKey,
              outcome.wirePayload,
              acctRow,
              baseServerRev,
              nextHlc,
              wallNow,
            );
            await acctTable.put(localRecord);
            await accountDb._syncEntityMeta.put(entityMeta);
            if (!outcome.conflict) {
              await accountDb._syncOutbox.put({
                outboxId: entityId,
                entityType,
                entityKey,
                subjectId,
                op: 'upsert',
                baseServerRev,
                hlc: nextHlc,
                idempotencyKey: buildMigrationIdempotencyKey(runShort, entityType, entityKey),
                payload: outcome.wirePayload,
                priority,
                createdAt: acctOutbox?.createdAt ?? wallNow,
                updatedAt: wallNow,
                attempts: 0,
                nextRetryAt: 0,
              });
              enqueuedMutations += 1;
            }
            mergedRecords += 1;
          }
        }
      }

      if (storedLastHlc) {
        await accountDb._syncMeta.put({
          key: SYNC_META_KEYS.LAST_HLC,
          value: storedLastHlc,
          updatedAt: wallNow,
        });
      }

      journal = {
        ...journal,
        state: 'enqueued',
        mergedRecords,
        preservedCloudRecords,
        enqueuedMutations,
        updatedAt: wallNow,
      };
      await accountDb._migrationJournal.put(journal);
    });
  }

  // Step 4: after durable atomic commit to accountDb (including inline backup & outbox),
  // optionally clear syncable rows from guestDb (NEVER customPdfs or custom readingProgress).
  let guestCleared = false;
  if (journal.clearGuestAfterMerge) {
    await clearSyncableGuestData(guestDb);
    guestCleared = true;
  }

  const completedAt = Date.now();
  journal = {
    ...journal,
    state: 'completed',
    updatedAt: completedAt,
    completedAt,
  };
  await runWithoutSyncOutbox(accountDb, async () => {
    await accountDb._migrationJournal.put(journal);
    await pruneOldPreMigrationBackups(accountDb, journal.id, completedAt);
  });

  writeGuestMigrationDecision(journal.userIdHash, {
    digest: journal.guestDigest,
    decision: 'merge',
    decidedAt: completedAt,
  });

  return toMigrationResult(journal, false, guestCleared);
}

export async function runGuestToAccountMigration(params: {
  userId: string;
  accountDb: ExamStudioDatabase;
  guestDb?: ExamStudioDatabase;
  decision: MigrationDecision;
}): Promise<MigrationResult> {
  const guestDb = params.guestDb ?? getGuestDatabase();
  const { userId, accountDb, decision } = params;
  const [userIdHash, summary] = await Promise.all([
    hashUserIdPrefix(userId),
    inspectGuestData(guestDb),
  ]);

  const migrationId = `mig:${userIdHash}:${summary.digest.slice(0, 16)}`;
  const existing = await accountDb._migrationJournal.get(migrationId);
  if (existing?.state === 'completed') {
    return toMigrationResult(existing, true, existing.clearGuestAfterMerge);
  }

  const now = Date.now();
  if (decision.mode === 'keep_separate') {
    const existingCloudRecords = await countSyncableRecordsInDb(accountDb);
    const entry: MigrationJournalEntry = {
      id: migrationId,
      userIdHash,
      guestDigest: summary.digest,
      decision: 'keep_separate',
      state: 'completed',
      clearGuestAfterMerge: false,
      countsByTable: summary.counts,
      mergedRecords: 0,
      preservedCloudRecords: existingCloudRecords,
      enqueuedMutations: 0,
      localOnlyPdfsSkipped: summary.counts.customPdfsLocalOnly,
      startedAt: existing?.startedAt ?? now,
      updatedAt: now,
      completedAt: now,
    };
    await runWithoutSyncOutbox(accountDb, async () => {
      await accountDb._migrationJournal.put(entry);
    });
    writeGuestMigrationDecision(userIdHash, {
      digest: summary.digest,
      decision: 'keep_separate',
      decidedAt: now,
    });
    return toMigrationResult(entry, false, false);
  }

  const journal: MigrationJournalEntry = existing
    ? {
        ...existing,
        decision: 'merge',
        clearGuestAfterMerge: decision.clearGuestAfterMerge,
        updatedAt: now,
      }
    : {
        id: migrationId,
        userIdHash,
        guestDigest: summary.digest,
        decision: 'merge',
        state: 'init',
        clearGuestAfterMerge: decision.clearGuestAfterMerge,
        countsByTable: summary.counts,
        mergedRecords: 0,
        preservedCloudRecords: 0,
        enqueuedMutations: 0,
        localOnlyPdfsSkipped: summary.counts.customPdfsLocalOnly,
        startedAt: now,
        updatedAt: now,
      };

  if (!existing) {
    await runWithoutSyncOutbox(accountDb, async () => {
      await accountDb._migrationJournal.put(journal);
    });
  }

  try {
    return await executeMergeJournal({ journal, accountDb, guestDb });
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err);
    await runWithoutSyncOutbox(accountDb, async () => {
      const latest = await accountDb._migrationJournal.get(migrationId);
      if (latest && latest.state !== 'completed') {
        await accountDb._migrationJournal.put({
          ...latest,
          lastError: message,
          updatedAt: Date.now(),
        });
      }
    });
    throw err;
  }
}

export async function resumeInterruptedMigrationIfAny(
  userId: string,
  accountDb: ExamStudioDatabase,
  guestDb: ExamStudioDatabase = getGuestDatabase(),
): Promise<MigrationResult | null> {
  const userIdHash = await hashUserIdPrefix(userId);
  const entries = await accountDb._migrationJournal.toArray();
  const unfinished = entries
    .filter((entry) => entry.userIdHash === userIdHash && entry.state !== 'completed')
    .sort((a, b) => b.updatedAt - a.updatedAt)[0];

  if (!unfinished) return null;

  if (unfinished.decision === 'keep_separate') {
    const now = Date.now();
    const completed: MigrationJournalEntry = {
      ...unfinished,
      state: 'completed',
      updatedAt: now,
      completedAt: now,
    };
    await runWithoutSyncOutbox(accountDb, async () => {
      await accountDb._migrationJournal.put(completed);
    });
    writeGuestMigrationDecision(userIdHash, {
      digest: completed.guestDigest,
      decision: 'keep_separate',
      decidedAt: now,
    });
    return toMigrationResult(completed, false, false);
  }

  return executeMergeJournal({ journal: unfinished, accountDb, guestDb });
}

export async function getLatestPreMigrationBackup(
  accountDb: ExamStudioDatabase,
): Promise<{ migrationId: string; createdAt: number; backupJson: string } | null> {
  const entries = await accountDb._migrationJournal.toArray();
  const withBackup = entries
    .filter(
      (entry): entry is MigrationJournalEntry & { backupJson: string } =>
        typeof entry.backupJson === 'string' && entry.backupJson.length > 0,
    )
    .sort((a, b) => (b.completedAt ?? b.startedAt) - (a.completedAt ?? a.startedAt));
  const latest = withBackup[0];
  if (!latest) return null;
  return {
    migrationId: latest.id,
    createdAt: latest.completedAt ?? latest.startedAt,
    backupJson: latest.backupJson,
  };
}

export async function exportGuestBackupForDownload(
  guestDb: ExamStudioDatabase = getGuestDatabase(),
): Promise<string> {
  return exportBackupJson({ database: guestDb });
}
