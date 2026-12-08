import Dexie, { liveQuery, type Table } from 'dexie';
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
  SubjectId,
  ThemePreference,
} from '../core/types';

/**
 * Exam Studio v1.0.0 — Local IndexedDB Persistence (Dexie 4)
 *
 * Design guarantees:
 * - Every subject-scoped table indexes `subjectId` for strict isolation across
 *   `it3190`, `it3180`, and `it3120`.
 * - Single-subject reset (`resetSubjectData`) never touches other subjects.
 * - `customPdfs` stores binary Blobs locally ONLY (`localOnly: true`); never uploaded.
 * - Mock exam attempts enforce monotonic `revision` optimistic concurrency (`REG-012`).
 */

export const DB_NAME = 'exam_studio_v1' as const;
export const DB_SCHEMA_VERSION = 1 as const;
export const THEME_STORAGE_KEY = 'exam-studio-theme' as const;
export const LOW_QUOTA_WARNING_THRESHOLD = 0.85;

export function makeScopedId(subjectId: SubjectId, entityId: string): string {
  return `${subjectId}:${entityId}`;
}

export function createDefaultAppSettings(now = Date.now()): AppSettingsRecord {
  return {
    id: 'singleton',
    theme: 'system',
    fontSize: 'md',
    compactMode: false,
    examDates: {
      it3190: null,
      it3180: null,
      it3120: null,
    },
    dailyMinutes: {
      it3190: 60,
      it3180: 60,
      it3120: 60,
    },
    lastVisitedRoute: null,
    lastSubjectId: null,
    schemaNoticeDismissed: false,
    updatedAt: now,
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

  constructor(dbName: string = DB_NAME) {
    super(dbName);

    this.version(DB_SCHEMA_VERSION).stores({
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
    });
  }
}

export const db = new ExamStudioDatabase();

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
  const existing = await database.appSettings.get('singleton');
  if (existing) return existing;
  return createDefaultAppSettings();
}

export async function updateAppSettings(
  patch: Partial<Omit<AppSettingsRecord, 'id'>>,
  database: ExamStudioDatabase = db,
): Promise<AppSettingsRecord> {
  const current = await getAppSettings(database);
  const next: AppSettingsRecord = {
    ...current,
    ...patch,
    id: 'singleton',
    examDates: patch.examDates ? { ...current.examDates, ...patch.examDates } : current.examDates,
    dailyMinutes: patch.dailyMinutes
      ? { ...current.dailyMinutes, ...patch.dailyMinutes }
      : current.dailyMinutes,
    updatedAt: patch.updatedAt ?? Date.now(),
  };
  await database.appSettings.put(next);
  if (patch.theme !== undefined) {
    syncThemeToLocalStorage(next.theme);
  }
  return next;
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
  return database.transaction('rw', database.examAttempts, database.mistakes, async () => {
    const stored = await database.examAttempts.get(attempt.attemptId);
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
        const existing = await database.mistakes.get(incoming.id);
        if (!existing) {
          await database.mistakes.put(incoming);
          continue;
        }
        const seenKeys = new Set(existing.history.map((h) => h.attemptKey));
        const freshEntries = incoming.history.filter((h) => !seenKeys.has(h.attemptKey));
        if (freshEntries.length === 0) {
          continue;
        }
        const mergedHistory = [...freshEntries, ...existing.history]
          .sort((a, b) => b.timestamp - a.timestamp)
          .slice(0, 30);
        const latestWrongAt = Math.max(existing.lastWrongAt, incoming.lastWrongAt);
        await database.mistakes.put({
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

    await database.examAttempts.put(attemptToSave);
    return attemptToSave;
  });
}

export function observeClosedExamAttempts(
  subjectId: SubjectId,
  onChange: (attempts: ExamAttemptRecord[]) => void,
  database: ExamStudioDatabase = db,
): () => void {
  const subscription = liveQuery(() =>
    database.examAttempts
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
  const safeRecord: CustomPdfRecord = {
    ...record,
    localOnly: true,
    sizeBytes: record.sizeBytes || record.blob.size,
  };
  await database.customPdfs.put(safeRecord);
  return safeRecord;
}

export async function deleteCustomPdf(
  pdfId: string,
  database: ExamStudioDatabase = db,
): Promise<void> {
  await database.transaction('rw', database.customPdfs, database.readingProgress, async () => {
    const existing = await database.customPdfs.get(pdfId);
    await database.customPdfs.delete(pdfId);
    if (existing) {
      await database.readingProgress.delete(makeScopedId(existing.subjectId, pdfId));
    }
  });
}

export async function getCustomPdfUsage(
  subjectId?: SubjectId,
  database: ExamStudioDatabase = db,
): Promise<{ count: number; totalBytes: number }> {
  const rows = subjectId
    ? await database.customPdfs.where('subjectId').equals(subjectId).toArray()
    : await database.customPdfs.toArray();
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
 */
export async function resetSubjectData(
  subjectId: SubjectId,
  options: { includeCustomPdfs?: boolean; database?: ExamStudioDatabase } = {},
): Promise<ResetSubjectResult> {
  const database = options.database ?? db;
  const includeCustomPdfs = options.includeCustomPdfs ?? false;

  const tables = [
    database.appSettings,
    database.questionProgress,
    database.questionDrafts,
    database.practiceSessions,
    database.examAttempts,
    database.mistakes,
    database.bookmarks,
    database.lessonProgress,
    database.flashcardProgress,
    database.roadmapPlans,
    database.readingProgress,
    database.issueReports,
    database.customPdfs,
  ];

  return database.transaction('rw', tables, async () => {
    const counts = await Promise.all([
      database.questionProgress.where('subjectId').equals(subjectId).delete(),
      database.questionDrafts.where('subjectId').equals(subjectId).delete(),
      database.practiceSessions.where('subjectId').equals(subjectId).delete(),
      database.examAttempts.where('subjectId').equals(subjectId).delete(),
      database.mistakes.where('subjectId').equals(subjectId).delete(),
      database.bookmarks.where('subjectId').equals(subjectId).delete(),
      database.lessonProgress.where('subjectId').equals(subjectId).delete(),
      database.flashcardProgress.where('subjectId').equals(subjectId).delete(),
      database.roadmapPlans.where('subjectId').equals(subjectId).delete(),
      includeCustomPdfs
        ? database.readingProgress.where('subjectId').equals(subjectId).delete()
        : database.readingProgress
            .where('subjectId')
            .equals(subjectId)
            .filter((r) => !r.isCustomPdf)
            .delete(),
      database.issueReports.where('subjectId').equals(subjectId).delete(),
    ]);

    const customPdfsDeleted = includeCustomPdfs
      ? await database.customPdfs.where('subjectId').equals(subjectId).delete()
      : 0;

    const settings = await database.appSettings.get('singleton');
    if (settings) {
      await database.appSettings.put({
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
 * Wipes every table in Exam Studio's local IndexedDB database atomically.
 */
export async function resetAllData(
  options: { includeCustomPdfs?: boolean; database?: ExamStudioDatabase } = {},
): Promise<void> {
  const database = options.database ?? db;
  const includeCustomPdfs = options.includeCustomPdfs ?? true;

  const tables = [
    database.appSettings,
    database.questionProgress,
    database.questionDrafts,
    database.practiceSessions,
    database.examAttempts,
    database.mistakes,
    database.bookmarks,
    database.lessonProgress,
    database.flashcardProgress,
    database.roadmapPlans,
    database.readingProgress,
    database.issueReports,
    database.customPdfs,
  ];

  await database.transaction('rw', tables, async () => {
    await Promise.all([
      database.appSettings.clear(),
      database.questionProgress.clear(),
      database.questionDrafts.clear(),
      database.practiceSessions.clear(),
      database.examAttempts.clear(),
      database.mistakes.clear(),
      database.bookmarks.clear(),
      database.lessonProgress.clear(),
      database.flashcardProgress.clear(),
      database.roadmapPlans.clear(),
      database.issueReports.clear(),
      includeCustomPdfs
        ? database.readingProgress.clear()
        : database.readingProgress.filter((r) => !r.isCustomPdf).delete(),
      ...(includeCustomPdfs ? [database.customPdfs.clear()] : []),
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
  if (subjectId) {
    const counts = await Promise.all([
      database.questionProgress.where('subjectId').equals(subjectId).count(),
      database.questionDrafts.where('subjectId').equals(subjectId).count(),
      database.practiceSessions.where('subjectId').equals(subjectId).count(),
      database.examAttempts.where('subjectId').equals(subjectId).count(),
      database.mistakes.where('subjectId').equals(subjectId).count(),
      database.bookmarks.where('subjectId').equals(subjectId).count(),
      database.lessonProgress.where('subjectId').equals(subjectId).count(),
      database.flashcardProgress.where('subjectId').equals(subjectId).count(),
      database.roadmapPlans.where('subjectId').equals(subjectId).count(),
      database.readingProgress.where('subjectId').equals(subjectId).count(),
      database.issueReports.where('subjectId').equals(subjectId).count(),
    ]);
    return counts.reduce((sum, n) => sum + n, 0);
  }

  const counts = await Promise.all([
    database.questionProgress.count(),
    database.questionDrafts.count(),
    database.practiceSessions.count(),
    database.examAttempts.count(),
    database.mistakes.count(),
    database.bookmarks.count(),
    database.lessonProgress.count(),
    database.flashcardProgress.count(),
    database.roadmapPlans.count(),
    database.readingProgress.count(),
    database.issueReports.count(),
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
      warningMessage: 'Trình duyệt hiện không hỗ trợ hoặc đang chặn IndexedDB. Tiến độ sẽ không được lưu lâu dài.',
      error: 'INDEXEDDB_UNAVAILABLE',
    };
  }

  try {
    await database.open();
    const pdfUsage = await getCustomPdfUsage(undefined, database);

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
