import Dexie, { liveQuery, type Table } from 'dexie';
import {
  createDefaultDailyMinutes,
  createDefaultExamDates,
  normalizeDailyMinutes,
  normalizeExamDates,
} from '@shared/subjects';
import type {
  AppSettingsRecord,
  BookmarkRecord,
  CustomPdfMetadata,
  CustomPdfRecord,
  ExamAttemptRecord,
  FlashcardProgressRecord,
  IssueReportRecord,
  LessonProgressRecord,
  MistakeRecord,
  PracticeSessionRecord,
  QuestionDraftRecord,
  QuestionProgressRecord,
  ReadingProgressRecord,
  RoadmapPlanRecord,
  SelfCheckOutcome,
  SubjectId,
  ThemePreference,
} from '../core/types';
import {
  createOutboxMiddleware,
  mintDatabaseHlc,
  runWithSuppressedOutbox,
  setRegisteredOutboxListener,
  type OutboxMutationListener,
} from './outboxMiddleware';
import {
  getAccountDbNameFromNamespace,
  getAccountNamespace,
  getDeviceShort8,
  hashUserIdPrefix,
  writeStoredNamespaceHint,
} from './syncDevice';
import {
  SYNC_META_KEYS,
  type MigrationJournalEntry,
  type PracticeAttemptRecord,
  type StorageNamespace,
  type SyncConflictEntry,
  type SyncEntityMetaEntry,
  type SyncMetaEntry,
  type SyncOutboxEntry,
  type SyncTombstoneEntry,
} from './syncTypes';

/**
 * Exam Studio v1.2.0 — Local IndexedDB Persistence (Dexie 4, Namespaced v2)
 *
 * Design guarantees:
 * - Guest mode uses `exam_studio_v1` with outbox middleware disabled (100% passthrough).
 * - Signed-in accounts isolate data in `exam_studio_acct_<sha256_24(userId)>` with atomic
 *   DBCore outbox capture across the 13 synced entities.
 * - `version(2)` is strictly additive over verbatim `version(1)` (zero bulk rewrite).
 * - Every subject-scoped table indexes `subjectId` for strict isolation across
 *   `it3190`, `it3180`, and `it3120`.
 * - Single-subject reset (`resetSubjectData`) never touches other subjects.
 * - `customPdfs` stores binary Blobs locally ONLY (`localOnly: true`); never synced.
 * - Mock exam attempts enforce monotonic `revision` optimistic concurrency (`REG-012`).
 */

export const DB_NAME = 'exam_studio_v1' as const;
export const DB_SCHEMA_VERSION = 2 as const;
export const GUEST_NAMESPACE = 'guest' as const;
export const THEME_STORAGE_KEY = 'exam-studio-theme' as const;
export const LOW_QUOTA_WARNING_THRESHOLD = 0.85;

const UNWRAP_DB_SYM = Symbol('examStudioUnwrapDb');

const V1_STORES = {
  appSettings: 'id',
  questionProgress: 'id, subjectId, [subjectId+questionId], questionId, lastAttemptAt, updatedAt',
  questionDrafts: 'id, subjectId, [subjectId+questionId], questionId, updatedAt',
  practiceSessions: 'sessionId, subjectId, updatedAt, startedAt',
  examAttempts: 'attemptId, subjectId, [subjectId+status], examId, status, startedAt, updatedAt',
  mistakes:
    'id, subjectId, [subjectId+reviewStatus], [subjectId+chapterId], questionId, reviewStatus, lastWrongAt, updatedAt',
  bookmarks: 'id, subjectId, [subjectId+chapterId], questionId, createdAt, updatedAt',
  lessonProgress: 'id, subjectId, [subjectId+lessonId], lessonId, completedAt, updatedAt',
  flashcardProgress:
    'id, subjectId, [subjectId+nextDueAt], [subjectId+chapterId], flashcardId, nextDueAt, updatedAt',
  roadmapPlans: 'id, subjectId, updatedAt',
  readingProgress: 'id, subjectId, [subjectId+materialId], materialId, isCustomPdf, updatedAt',
  issueReports: 'reportId, subjectId, [subjectId+status], questionId, status, createdAt, updatedAt',
  customPdfs: 'pdfId, subjectId, sha256, fileName, importedAt, updatedAt',
} as const;

export interface ExamStudioDatabaseOptions {
  enableSyncOutbox?: boolean;
  getDeviceShort?: () => string;
  onOutboxMutated?: OutboxMutationListener;
}

export function makeScopedId(subjectId: SubjectId, entityId: string): string {
  return `${subjectId}:${entityId}`;
}

export function createDefaultAppSettings(now = Date.now()): AppSettingsRecord {
  return {
    id: 'singleton',
    theme: 'system',
    fontSize: 'md',
    compactMode: false,
    examDates: createDefaultExamDates(),
    dailyMinutes: createDefaultDailyMinutes(),
    lastVisitedRoute: null,
    lastSubjectId: null,
    schemaNoticeDismissed: false,
    updatedAt: now,
  };
}

export function hydrateAppSettings(record: AppSettingsRecord): AppSettingsRecord {
  return {
    ...record,
    examDates: normalizeExamDates(record.examDates),
    dailyMinutes: normalizeDailyMinutes(record.dailyMinutes),
  };
}

export class ExamStudioDatabase extends Dexie {
  appSettings!: Table<AppSettingsRecord, 'singleton'>;
  questionProgress!: Table<QuestionProgressRecord, string>;
  questionDrafts!: Table<QuestionDraftRecord, string>;
  practiceSessions!: Table<PracticeSessionRecord, string>;
  examAttempts!: Table<ExamAttemptRecord, string>;
  mistakes!: Table<MistakeRecord, string>;
  bookmarks!: Table<BookmarkRecord, string>;
  lessonProgress!: Table<LessonProgressRecord, string>;
  flashcardProgress!: Table<FlashcardProgressRecord, string>;
  roadmapPlans!: Table<RoadmapPlanRecord, string>;
  readingProgress!: Table<ReadingProgressRecord, string>;
  issueReports!: Table<IssueReportRecord, string>;
  customPdfs!: Table<CustomPdfRecord, string>;

  // Additive v2 stores
  practiceAttempts!: Table<PracticeAttemptRecord, string>;
  _syncOutbox!: Table<SyncOutboxEntry, string>;
  _syncMeta!: Table<SyncMetaEntry, string>;
  _syncEntityMeta!: Table<SyncEntityMetaEntry, string>;
  _syncTombstones!: Table<SyncTombstoneEntry, string>;
  _syncConflicts!: Table<SyncConflictEntry, string>;
  _migrationJournal!: Table<MigrationJournalEntry, string>;

  readonly syncOutboxEnabled: boolean;

  constructor(dbName: string = DB_NAME, options: ExamStudioDatabaseOptions = {}) {
    super(dbName);
    this.syncOutboxEnabled = options.enableSyncOutbox === true;

    // Preserve v1.1.0 schema definition verbatim (13 stores & indexes untouched).
    this.version(1).stores({ ...V1_STORES });

    // Strictly additive v1.2.0 schema upgrade (zero bulk rewrite on open).
    this.version(2).stores({
      ...V1_STORES,
      practiceAttempts: 'attemptEventId, subjectId, [subjectId+questionId], questionId, attemptedAt',
      _syncOutbox:
        'outboxId, &[entityType+entityKey], entityType, subjectId, hlc, priority, createdAt, nextRetryAt',
      _syncMeta: 'key',
      _syncEntityMeta: 'id, &[entityType+entityKey], entityType',
      _syncTombstones: 'id, &[entityType+entityKey], entityType, subjectId, hlc, deletedAt',
      _syncConflicts: 'conflictId, [entityType+entityKey], entityType, subjectId, status, createdAt',
      _migrationJournal: 'id, userIdHash, state, updatedAt',
    });

    if (options.onOutboxMutated) {
      setRegisteredOutboxListener(this, options.onOutboxMutated);
    }

    if (this.syncOutboxEnabled) {
      this.use(
        createOutboxMiddleware({
          database: this,
          getDeviceShort: options.getDeviceShort ?? getDeviceShort8,
        }),
      );
    }
  }
}

function unwrapDatabase(database: ExamStudioDatabase): ExamStudioDatabase {
  const maybeWrapped = database as unknown as Record<symbol, ExamStudioDatabase | undefined>;
  return maybeWrapped[UNWRAP_DB_SYM] ?? database;
}

let guestDbInstance: ExamStudioDatabase | null = null;
const accountDbInstances = new Map<StorageNamespace, ExamStudioDatabase>();
let activeNamespace: StorageNamespace = GUEST_NAMESPACE;

export function getGuestDatabase(): ExamStudioDatabase {
  if (!guestDbInstance) {
    guestDbInstance = new ExamStudioDatabase(DB_NAME, { enableSyncOutbox: false });
  }
  return guestDbInstance;
}

let activeDbInstance: ExamStudioDatabase = getGuestDatabase();

export function getActiveDatabase(): ExamStudioDatabase {
  return activeDbInstance;
}

export function getActiveNamespace(): StorageNamespace {
  return activeNamespace;
}

export function setOutboxMutationListener(
  database: ExamStudioDatabase,
  listener: ((info: { priority: number }) => void) | null,
): void {
  setRegisteredOutboxListener(unwrapDatabase(database), listener);
}

export async function runWithoutSyncOutbox<T>(
  database: ExamStudioDatabase,
  fn: () => Promise<T>,
): Promise<T> {
  return runWithSuppressedOutbox(unwrapDatabase(database), fn);
}

export async function openAccountDatabase(
  userId: string,
  onOutboxMutated?: (info: { priority: number }) => void,
): Promise<{ namespace: StorageNamespace; userIdHash: string; database: ExamStudioDatabase }> {
  const userIdHash = await hashUserIdPrefix(userId);
  const namespace = await getAccountNamespace(userId);
  const dbName = getAccountDbNameFromNamespace(namespace);

  let database = accountDbInstances.get(namespace);
  if (!database) {
    database = new ExamStudioDatabase(dbName, {
      enableSyncOutbox: true,
      getDeviceShort: getDeviceShort8,
      onOutboxMutated,
    });
    accountDbInstances.set(namespace, database);
  } else if (onOutboxMutated !== undefined) {
    setRegisteredOutboxListener(database, onOutboxMutated);
  }

  if (!database.isOpen()) {
    await database.open();
  }
  return { namespace, userIdHash, database };
}

export async function switchToAccountDatabase(
  userId: string,
  onOutboxMutated?: (info: { priority: number }) => void,
): Promise<{ namespace: StorageNamespace; userIdHash: string; database: ExamStudioDatabase }> {
  const prevNamespace = activeNamespace;
  const prevDb = activeDbInstance;
  const opened = await openAccountDatabase(userId, onOutboxMutated);

  if (prevNamespace !== GUEST_NAMESPACE && prevNamespace !== opened.namespace) {
    setRegisteredOutboxListener(prevDb, null);
    prevDb.close();
    accountDbInstances.delete(prevNamespace);
  }

  activeNamespace = opened.namespace;
  activeDbInstance = opened.database;
  writeStoredNamespaceHint(opened.namespace);
  return opened;
}

export async function switchToGuestDatabase(): Promise<ExamStudioDatabase> {
  const prevNamespace = activeNamespace;
  const prevDb = activeDbInstance;
  const guestDb = getGuestDatabase();

  activeNamespace = GUEST_NAMESPACE;
  activeDbInstance = guestDb;
  writeStoredNamespaceHint(GUEST_NAMESPACE);

  if (prevNamespace !== GUEST_NAMESPACE) {
    setRegisteredOutboxListener(prevDb, null);
    prevDb.close();
    accountDbInstances.delete(prevNamespace);
  }

  return guestDb;
}

export async function deleteAccountDatabaseByUserId(userId: string): Promise<void> {
  const namespace = await getAccountNamespace(userId);
  const dbName = getAccountDbNameFromNamespace(namespace);

  if (activeNamespace === namespace) {
    activeNamespace = GUEST_NAMESPACE;
    activeDbInstance = getGuestDatabase();
    writeStoredNamespaceHint(GUEST_NAMESPACE);
  }

  const cached = accountDbInstances.get(namespace);
  if (cached) {
    setRegisteredOutboxListener(cached, null);
    cached.close();
    accountDbInstances.delete(namespace);
  }

  await Dexie.delete(dbName);
}

/**
 * Transparent Proxy delegating all table references and method calls to whichever
 * namespaced `ExamStudioDatabase` (`guest` or `acct:<hash24>`) is currently active.
 */
export const db: ExamStudioDatabase = new Proxy(activeDbInstance, {
  get(_target, prop) {
    if (prop === UNWRAP_DB_SYM) {
      return activeDbInstance;
    }
    const value: unknown = Reflect.get(activeDbInstance, prop, activeDbInstance);
    if (typeof value === 'function') {
      return (value as (...args: unknown[]) => unknown).bind(activeDbInstance);
    }
    return value;
  },
  set(_target, prop, value) {
    return Reflect.set(activeDbInstance, prop, value, activeDbInstance);
  },
  has(_target, prop) {
    if (prop === UNWRAP_DB_SYM) return true;
    return Reflect.has(activeDbInstance, prop);
  },
  ownKeys() {
    return Reflect.ownKeys(activeDbInstance);
  },
  getOwnPropertyDescriptor(_target, prop) {
    return Reflect.getOwnPropertyDescriptor(activeDbInstance, prop);
  },
  getPrototypeOf() {
    return Reflect.getPrototypeOf(activeDbInstance);
  },
});

/**
 * Thrown when a concurrent tab mutates or closes an exam attempt first (`REG-012`).
 */
export class ExamAttemptConflictError extends Error {
  readonly storedAttempt: ExamAttemptRecord | undefined;

  constructor(message: string, storedAttempt: ExamAttemptRecord | undefined) {
    super(message);
    this.name = 'ExamAttemptConflictError';
    this.storedAttempt = storedAttempt;
  }
}

export function normalizeThemePreference(raw: unknown): ThemePreference {
  if (raw === 'light' || raw === 'dark' || raw === 'system') {
    return raw;
  }
  return 'system';
}

export function syncThemeToLocalStorage(theme: ThemePreference): void {
  if (typeof window === 'undefined') return;
  try {
    window.localStorage.setItem(THEME_STORAGE_KEY, theme);
  } catch {
    // Ignore storage access errors in restricted/private contexts
  }
}

export function readInitialThemePreference(): ThemePreference {
  if (typeof window === 'undefined') return 'system';
  try {
    return normalizeThemePreference(window.localStorage.getItem(THEME_STORAGE_KEY));
  } catch {
    return 'system';
  }
}

export function toCustomPdfMetadata(record: CustomPdfRecord): CustomPdfMetadata {
  return {
    pdfId: record.pdfId,
    subjectId: record.subjectId,
    fileName: record.fileName,
    sizeBytes: record.sizeBytes,
    ...(record.sha256 ? { sha256: record.sha256 } : {}),
    ...(record.pageCount !== undefined ? { pageCount: record.pageCount } : {}),
    localOnly: true,
    importedAt: record.importedAt,
    updatedAt: record.updatedAt,
  };
}

export async function getAppSettings(
  database: ExamStudioDatabase = db,
): Promise<AppSettingsRecord> {
  const target = unwrapDatabase(database);
  const existing = await target.appSettings.get('singleton');
  if (existing) return hydrateAppSettings(existing);
  return createDefaultAppSettings();
}

export type AppSettingsPatch = Partial<
  Omit<AppSettingsRecord, 'id' | 'examDates' | 'dailyMinutes'>
> & {
  examDates?: Partial<Record<SubjectId, string | null>>;
  dailyMinutes?: Partial<Record<SubjectId, number>>;
};

export async function updateAppSettings(
  patch: AppSettingsPatch,
  database: ExamStudioDatabase = db,
): Promise<AppSettingsRecord> {
  const target = unwrapDatabase(database);
  const current = await getAppSettings(target);
  const next: AppSettingsRecord = {
    ...current,
    ...patch,
    id: 'singleton',
    examDates: patch.examDates
      ? normalizeExamDates({ ...current.examDates, ...patch.examDates })
      : current.examDates,
    dailyMinutes: patch.dailyMinutes
      ? normalizeDailyMinutes({ ...current.dailyMinutes, ...patch.dailyMinutes })
      : current.dailyMinutes,
    updatedAt: patch.updatedAt ?? Date.now(),
  };
  await target.appSettings.put(next);
  if (patch.theme !== undefined) {
    syncThemeToLocalStorage(next.theme);
  }
  return next;
}

export interface PostExamSelfCheckInput {
  readonly subjectId: SubjectId;
  readonly questionId: string;
  readonly examAttemptId?: string;
  readonly textAnswer?: string;
  readonly selfCheckOutcome: SelfCheckOutcome;
  readonly selfCheckRubricIds?: readonly string[];
  readonly verificationStatus: QuestionProgressRecord['lastVerificationStatus'];
  readonly answerContractVersion: number;
  readonly contentVersion: string;
  readonly nowMs?: number;
}

/**
 * Persists a learner's post-exam (or practice) `SELF_CHECK` rubric evaluation for a
 * `written_code` question WITHOUT mutating any closed/immutable `exam_attempt` record.
 * Updates `questionProgress` + `questionDrafts` and appends an immutable `practiceAttempt`
 * linked via `examAttemptId` so Cloud Sync converges with zero `409 CONFLICT` errors.
 */
export async function savePostExamSelfCheck(
  input: PostExamSelfCheckInput,
  database: ExamStudioDatabase = db,
): Promise<{ progress: QuestionProgressRecord; draft: QuestionDraftRecord }> {
  const target = unwrapDatabase(database);
  const now = input.nowMs ?? Date.now();
  const scopedId = makeScopedId(input.subjectId, input.questionId);
  const verdict =
    input.selfCheckOutcome === 'correct'
      ? 'self_checked_correct'
      : input.selfCheckOutcome === 'partial'
        ? 'self_checked_partial'
        : 'self_checked_incorrect';

  let savedProgress!: QuestionProgressRecord;
  let savedDraft!: QuestionDraftRecord;

  const [lastHlcRow, offsetRow] = await Promise.all([
    target._syncMeta.get(SYNC_META_KEYS.LAST_HLC),
    target._syncMeta.get(SYNC_META_KEYS.SERVER_CLOCK_OFFSET_MS),
  ]);
  const storedLastHlc = typeof lastHlcRow?.value === 'string' ? lastHlcRow.value : null;
  const clockOffsetMs =
    typeof offsetRow?.value === 'number' && Number.isFinite(offsetRow.value) ? offsetRow.value : 0;
  const deviceShort = getDeviceShort8();
  const hlc = mintDatabaseHlc(target, storedLastHlc, Math.max(0, now + clockOffsetMs), deviceShort);

  await target.transaction(
    'rw',
    [target.questionProgress, target.questionDrafts, target.practiceAttempts],
    async () => {
      const existingProgress = await target.questionProgress.get(scopedId);
      savedProgress = {
        id: scopedId,
        subjectId: input.subjectId,
        questionId: input.questionId,
        attemptCount: (existingProgress?.attemptCount ?? 0) + 1,
        // SELF_CHECK NEVER modifies official objective correctCount / wrongCount
        correctCount: existingProgress?.correctCount ?? 0,
        wrongCount: existingProgress?.wrongCount ?? 0,
        lastSelectedOptionIds: existingProgress?.lastSelectedOptionIds ?? [],
        ...(input.textAnswer !== undefined
          ? { lastTextAnswer: input.textAnswer }
          : existingProgress?.lastTextAnswer !== undefined
            ? { lastTextAnswer: existingProgress.lastTextAnswer }
            : {}),
        lastSelfCheckOutcome: input.selfCheckOutcome,
        lastVerdict: verdict,
        ...(input.verificationStatus !== undefined
          ? { lastVerificationStatus: input.verificationStatus }
          : {}),
        answerContractVersion: input.answerContractVersion,
        contentVersion: input.contentVersion,
        firstAttemptAt: existingProgress?.firstAttemptAt ?? now,
        lastAttemptAt: now,
        updatedAt: now,
      };
      await target.questionProgress.put(savedProgress);

      const existingDraft = await target.questionDrafts.get(scopedId);
      savedDraft = {
        id: scopedId,
        subjectId: input.subjectId,
        questionId: input.questionId,
        selectedOptionIds: existingDraft?.selectedOptionIds ?? [],
        ...(input.textAnswer !== undefined
          ? { textAnswer: input.textAnswer }
          : existingDraft?.textAnswer !== undefined
            ? { textAnswer: existingDraft.textAnswer }
            : {}),
        selfCheckOutcome: input.selfCheckOutcome,
        ...(input.selfCheckRubricIds !== undefined
          ? { selfCheckRubricIds: [...input.selfCheckRubricIds] }
          : existingDraft?.selfCheckRubricIds !== undefined
            ? { selfCheckRubricIds: existingDraft.selfCheckRubricIds }
            : {}),
        scratchpad: existingDraft?.scratchpad ?? '',
        revealedHintLevel: existingDraft?.revealedHintLevel ?? 0,
        collapsedHintLevels: existingDraft?.collapsedHintLevels ?? [],
        lastVerdict: verdict,
        answerContractVersion: input.answerContractVersion,
        contentVersion: input.contentVersion,
        ...(existingDraft?.legacyAnswers ? { legacyAnswers: existingDraft.legacyAnswers } : {}),
        updatedAt: now,
      };
      await target.questionDrafts.put(savedDraft);

      const attemptEventId = `sc:${input.subjectId}:${input.questionId}:${now.toString(36)}:${deviceShort}`;
      await target.practiceAttempts.put({
        attemptEventId,
        subjectId: input.subjectId,
        questionId: input.questionId,
        source: input.examAttemptId ? 'mock_exam' : 'practice',
        ...(input.examAttemptId ? { examAttemptId: input.examAttemptId } : {}),
        selectedOptionIds: [],
        ...(input.textAnswer !== undefined ? { textAnswer: input.textAnswer } : {}),
        selfCheckOutcome: input.selfCheckOutcome,
        ...(input.selfCheckRubricIds !== undefined
          ? { selfCheckRubricIds: [...input.selfCheckRubricIds] }
          : {}),
        verdict,
        verificationStatus: input.verificationStatus ?? 'VERIFIED',
        countsAsOfficialCorrect: false,
        countsAsOfficialWrong: false,
        answerContractVersion: input.answerContractVersion,
        contentVersion: input.contentVersion,
        attemptedAt: now,
        hlc,
      });
    },
  );

  return { progress: savedProgress, draft: savedDraft };
}

/**
 * Saves an exam attempt with optimistic revision control and optional atomic mistake sync.
 * Prevents split-brain multi-tab overwrites and duplicate mistake entries (`REG-012`).
 */
export async function saveExamAttemptAtomic(
  attempt: ExamAttemptRecord,
  expectedRevision: number | null,
  newMistakes: MistakeRecord[] = [],
  database: ExamStudioDatabase = db,
): Promise<ExamAttemptRecord> {
  const target = unwrapDatabase(database);
  return target.transaction('rw', target.examAttempts, target.mistakes, async () => {
    const stored = await target.examAttempts.get(attempt.attemptId);
    const storedRevision = stored ? stored.revision : null;

    if (
      (stored && stored.status !== 'in_progress') ||
      storedRevision !== expectedRevision ||
      (storedRevision !== null && attempt.revision <= storedRevision)
    ) {
      throw new ExamAttemptConflictError(
        'Phiên thi thử đã thay đổi trong một tab khác hoặc đã được nộp.',
        stored,
      );
    }

    let attemptToSave = attempt;
    if (attempt.status !== 'in_progress' && !attempt.mistakesSynced && newMistakes.length > 0) {
      for (const incoming of newMistakes) {
        const existing = await target.mistakes.get(incoming.id);
        if (!existing) {
          await target.mistakes.put(incoming);
          continue;
        }
        const seenKeys = new Set(existing.history.map((h) => h.attemptKey));
        const freshEntries = incoming.history.filter((h) => !seenKeys.has(h.attemptKey));
        if (freshEntries.length === 0) {
          continue;
        }
        const mergedHistory = [...freshEntries, ...existing.history]
          .sort(
            (a, b) =>
              b.timestamp - a.timestamp ||
              (a.attemptKey < b.attemptKey ? -1 : a.attemptKey > b.attemptKey ? 1 : 0),
          )
          .slice(0, 30);
        const latestWrongAt = Math.max(existing.lastWrongAt, incoming.lastWrongAt);
        await target.mistakes.put({
          ...existing,
          wrongCount: existing.wrongCount + freshEntries.length,
          lastWrongAt: latestWrongAt,
          lastSelectedOptionIds:
            incoming.lastWrongAt >= existing.lastWrongAt
              ? incoming.lastSelectedOptionIds
              : existing.lastSelectedOptionIds,
          history: mergedHistory,
          reviewStatus: existing.reviewStatus === 'resolved' ? 'reviewing' : existing.reviewStatus,
          updatedAt: Math.max(existing.updatedAt, incoming.updatedAt),
        });
      }
      attemptToSave = { ...attempt, mistakesSynced: true };
    }

    await target.examAttempts.put(attemptToSave);
    return attemptToSave;
  });
}

export function observeClosedExamAttempts(
  subjectId: SubjectId,
  onChange: (attempts: ExamAttemptRecord[]) => void,
  database: ExamStudioDatabase = db,
): () => void {
  const target = unwrapDatabase(database);
  const subscription = liveQuery(() =>
    target.examAttempts
      .where('subjectId')
      .equals(subjectId)
      .filter((a) => a.status === 'submitted' || a.status === 'expired')
      .toArray(),
  ).subscribe({
    next: onChange,
    error: () => {
      // Non-fatal in restricted/closed IndexedDB environments
    },
  });
  return () => subscription.unsubscribe();
}

export async function saveCustomPdf(
  record: Omit<CustomPdfRecord, 'localOnly'>,
  database: ExamStudioDatabase = db,
): Promise<CustomPdfRecord> {
  const target = unwrapDatabase(database);
  const safeRecord: CustomPdfRecord = {
    ...record,
    localOnly: true,
    sizeBytes: record.sizeBytes || record.blob.size,
  };
  await target.customPdfs.put(safeRecord);
  return safeRecord;
}

export async function deleteCustomPdf(
  pdfId: string,
  database: ExamStudioDatabase = db,
): Promise<void> {
  const target = unwrapDatabase(database);
  await target.transaction('rw', target.customPdfs, target.readingProgress, async () => {
    const existing = await target.customPdfs.get(pdfId);
    await target.customPdfs.delete(pdfId);
    if (existing) {
      await target.readingProgress.delete(makeScopedId(existing.subjectId, pdfId));
    }
  });
}

export async function getCustomPdfUsage(
  subjectId?: SubjectId,
  database: ExamStudioDatabase = db,
): Promise<{ count: number; totalBytes: number }> {
  const target = unwrapDatabase(database);
  const rows = subjectId
    ? await target.customPdfs.where('subjectId').equals(subjectId).toArray()
    : await target.customPdfs.toArray();
  let totalBytes = 0;
  for (const row of rows) {
    totalBytes += row.sizeBytes;
  }
  return { count: rows.length, totalBytes };
}

export interface ResetSubjectResult {
  subjectId: SubjectId;
  deletedRecords: number;
  customPdfsDeleted: number;
}

/**
 * Deletes ALL local learning data for a single subject (`subjectId`) inside one
 * atomic transaction without modifying any other subject's data.
 * For account databases, the DBCore middleware records delete tombstones and bumps
 * only `subjectId`'s `appSettings` field clocks inside the same transaction.
 */
export async function resetSubjectData(
  subjectId: SubjectId,
  options: { includeCustomPdfs?: boolean; database?: ExamStudioDatabase } = {},
): Promise<ResetSubjectResult> {
  const target = unwrapDatabase(options.database ?? db);
  const includeCustomPdfs = options.includeCustomPdfs ?? false;

  const tables = [
    target.appSettings,
    target.questionProgress,
    target.practiceAttempts,
    target.questionDrafts,
    target.practiceSessions,
    target.examAttempts,
    target.mistakes,
    target.bookmarks,
    target.lessonProgress,
    target.flashcardProgress,
    target.roadmapPlans,
    target.readingProgress,
    target.issueReports,
    target.customPdfs,
  ];

  return target.transaction('rw', tables, async () => {
    const counts = await Promise.all([
      target.questionProgress.where('subjectId').equals(subjectId).delete(),
      target.questionDrafts.where('subjectId').equals(subjectId).delete(),
      target.practiceSessions.where('subjectId').equals(subjectId).delete(),
      target.examAttempts.where('subjectId').equals(subjectId).delete(),
      target.mistakes.where('subjectId').equals(subjectId).delete(),
      target.bookmarks.where('subjectId').equals(subjectId).delete(),
      target.lessonProgress.where('subjectId').equals(subjectId).delete(),
      target.flashcardProgress.where('subjectId').equals(subjectId).delete(),
      target.roadmapPlans.where('subjectId').equals(subjectId).delete(),
      includeCustomPdfs
        ? target.readingProgress.where('subjectId').equals(subjectId).delete()
        : target.readingProgress
            .where('subjectId')
            .equals(subjectId)
            .filter((r) => !r.isCustomPdf)
            .delete(),
      target.issueReports.where('subjectId').equals(subjectId).delete(),
    ]);

    await target.practiceAttempts.where('subjectId').equals(subjectId).delete();

    const customPdfsDeleted = includeCustomPdfs
      ? await target.customPdfs.where('subjectId').equals(subjectId).delete()
      : 0;

    const settings = await target.appSettings.get('singleton');
    if (settings) {
      await target.appSettings.put({
        ...settings,
        examDates: { ...settings.examDates, [subjectId]: null },
        dailyMinutes: { ...settings.dailyMinutes, [subjectId]: 60 },
        lastSubjectId: settings.lastSubjectId === subjectId ? null : settings.lastSubjectId,
        updatedAt: Date.now(),
      });
    }

    const deletedRecords = counts.reduce((sum, n) => sum + n, 0) + customPdfsDeleted;
    return { subjectId, deletedRecords, customPdfsDeleted };
  });
}

/**
 * Wipes every learning table in Exam Studio's local IndexedDB database atomically.
 * Preserves device identity (`exam-studio:device-id`) and active namespace hint keys.
 */
export async function resetAllData(
  options: { includeCustomPdfs?: boolean; database?: ExamStudioDatabase } = {},
): Promise<void> {
  const target = unwrapDatabase(options.database ?? db);
  const includeCustomPdfs = options.includeCustomPdfs ?? true;

  const tables = [
    target.appSettings,
    target.questionProgress,
    target.practiceAttempts,
    target.questionDrafts,
    target.practiceSessions,
    target.examAttempts,
    target.mistakes,
    target.bookmarks,
    target.lessonProgress,
    target.flashcardProgress,
    target.roadmapPlans,
    target.readingProgress,
    target.issueReports,
    target.customPdfs,
  ];

  await target.transaction('rw', tables, async () => {
    await Promise.all([
      target.appSettings.clear(),
      target.questionProgress.clear(),
      target.practiceAttempts.clear(),
      target.questionDrafts.clear(),
      target.practiceSessions.clear(),
      target.examAttempts.clear(),
      target.mistakes.clear(),
      target.bookmarks.clear(),
      target.lessonProgress.clear(),
      target.flashcardProgress.clear(),
      target.roadmapPlans.clear(),
      target.issueReports.clear(),
      includeCustomPdfs
        ? target.readingProgress.clear()
        : target.readingProgress.filter((r) => !r.isCustomPdf).delete(),
      ...(includeCustomPdfs ? [target.customPdfs.clear()] : []),
    ]);
  });

  if (typeof window !== 'undefined') {
    try {
      window.localStorage.removeItem(THEME_STORAGE_KEY);
    } catch {
      // Ignore
    }
  }
}

export async function countTotalLearningRecords(
  subjectId?: SubjectId,
  database: ExamStudioDatabase = db,
): Promise<number> {
  const target = unwrapDatabase(database);
  if (subjectId) {
    const counts = await Promise.all([
      target.questionProgress.where('subjectId').equals(subjectId).count(),
      target.questionDrafts.where('subjectId').equals(subjectId).count(),
      target.practiceSessions.where('subjectId').equals(subjectId).count(),
      target.examAttempts.where('subjectId').equals(subjectId).count(),
      target.mistakes.where('subjectId').equals(subjectId).count(),
      target.bookmarks.where('subjectId').equals(subjectId).count(),
      target.lessonProgress.where('subjectId').equals(subjectId).count(),
      target.flashcardProgress.where('subjectId').equals(subjectId).count(),
      target.roadmapPlans.where('subjectId').equals(subjectId).count(),
      target.readingProgress.where('subjectId').equals(subjectId).count(),
      target.issueReports.where('subjectId').equals(subjectId).count(),
    ]);
    return counts.reduce((sum, n) => sum + n, 0);
  }

  const counts = await Promise.all([
    target.questionProgress.count(),
    target.questionDrafts.count(),
    target.practiceSessions.count(),
    target.examAttempts.count(),
    target.mistakes.count(),
    target.bookmarks.count(),
    target.lessonProgress.count(),
    target.flashcardProgress.count(),
    target.roadmapPlans.count(),
    target.readingProgress.count(),
    target.issueReports.count(),
  ]);
  return counts.reduce((sum, n) => sum + n, 0);
}

export interface StorageHealthReport {
  available: boolean;
  usageBytes: number | null;
  quotaBytes: number | null;
  usagePercent: number | null;
  lowQuotaWarning: boolean;
  persisted: boolean | null;
  customPdfCount: number;
  customPdfBytes: number;
  warningMessage: string | null;
  error: string | null;
}

/**
 * Checks IndexedDB availability (private browsing / blocked storage) and browser
 * storage quota (`navigator.storage.estimate()`), surfacing a warning above 85%.
 */
export async function checkStorageHealth(
  database: ExamStudioDatabase = db,
): Promise<StorageHealthReport> {
  const target = unwrapDatabase(database);
  if (typeof indexedDB === 'undefined') {
    return {
      available: false,
      usageBytes: null,
      quotaBytes: null,
      usagePercent: null,
      lowQuotaWarning: false,
      persisted: null,
      customPdfCount: 0,
      customPdfBytes: 0,
      warningMessage:
        'Trình duyệt hiện không hỗ trợ hoặc đang chặn IndexedDB. Tiến độ sẽ không được lưu lâu dài.',
      error: 'INDEXEDDB_UNAVAILABLE',
    };
  }

  try {
    await target.open();
    const pdfUsage = await getCustomPdfUsage(undefined, target);

    let usageBytes: number | null = null;
    let quotaBytes: number | null = null;
    let usagePercent: number | null = null;
    let persisted: boolean | null = null;

    if (typeof navigator !== 'undefined' && navigator.storage) {
      if (typeof navigator.storage.estimate === 'function') {
        try {
          const est = await navigator.storage.estimate();
          if (typeof est.usage === 'number' && Number.isFinite(est.usage)) {
            usageBytes = est.usage;
          }
          if (typeof est.quota === 'number' && Number.isFinite(est.quota) && est.quota > 0) {
            quotaBytes = est.quota;
          }
          if (usageBytes !== null && quotaBytes !== null) {
            usagePercent = Math.round((usageBytes / quotaBytes) * 1000) / 10;
          }
        } catch {
          // Ignore estimate failures in sandboxed browsers
        }
      }
      if (typeof navigator.storage.persisted === 'function') {
        try {
          persisted = await navigator.storage.persisted();
        } catch {
          persisted = null;
        }
      }
    }

    const lowQuotaWarning =
      usageBytes !== null &&
      quotaBytes !== null &&
      usageBytes / quotaBytes >= LOW_QUOTA_WARNING_THRESHOLD;

    const warningMessage = lowQuotaWarning
      ? `Dung lượng lưu trữ trình duyệt đã dùng ${usagePercent?.toFixed(1)}% (>85%). Hãy xuất sao lưu JSON hoặc xóa bớt PDF cá nhân không cần thiết.`
      : null;

    return {
      available: true,
      usageBytes,
      quotaBytes,
      usagePercent,
      lowQuotaWarning,
      persisted,
      customPdfCount: pdfUsage.count,
      customPdfBytes: pdfUsage.totalBytes,
      warningMessage,
      error: null,
    };
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err);
    return {
      available: false,
      usageBytes: null,
      quotaBytes: null,
      usagePercent: null,
      lowQuotaWarning: false,
      persisted: null,
      customPdfCount: 0,
      customPdfBytes: 0,
      warningMessage:
        'Không thể mở IndexedDB (có thể do chế độ duyệt web riêng tư hoặc hết dung lượng). Hãy sao lưu dữ liệu thủ công.',
      error: message,
    };
  }
}
