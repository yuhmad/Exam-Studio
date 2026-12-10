import {
  SUBJECT_IDS,
  normalizeDailyMinutes,
  normalizeExamDates,
} from '@shared/subjects';
import {
  APP_VERSION,
  BACKUP_FORMAT_ID,
  BACKUP_SCHEMA_VERSION,
  BackupEnvelopeHeaderSchema,
  BackupPayloadV1Schema,
  BackupPayloadV2Schema,
  type AppSettingsRecord,
  type BackupPayloadV1,
  type BackupPayloadV2,
  type BackupTables,
  type BookmarkRecord,
  type ExamAttemptRecord,
  type MistakeRecord,
  type QuestionDraftRecord,
  type ReadingProgressRecord,
  type RoadmapPlanRecord,
} from '../core/schemas/backup.schema';
import type { SubjectId } from '../core/types';
import {
  countTotalLearningRecords,
  db,
  hydrateAppSettings,
  syncThemeToLocalStorage,
  toCustomPdfMetadata,
  type ExamStudioDatabase,
} from './db';

export const MAX_BACKUP_PAYLOAD_BYTES = 10 * 1024 * 1024; // 10 MiB (mitigates zod GHSA-mrhx-c7xc-m3w5)

export type BackupErrorCode =
  | 'PAYLOAD_TOO_LARGE'
  | 'INVALID_JSON'
  | 'INVALID_FORMAT'
  | 'FUTURE_SCHEMA_VERSION'
  | 'VALIDATION_FAILED';

function measureUtf8Bytes(raw: string): number {
  if (raw.length > MAX_BACKUP_PAYLOAD_BYTES) {
    // Each JS UTF-16 code unit encodes to >= 1 UTF-8 byte, so fast-fail without allocating.
    return raw.length;
  }
  return new TextEncoder().encode(raw).byteLength;
}

/**
 * Parses a raw JSON backup string after enforcing the 10 MiB byte-size limit
 * (`GHSA-mrhx-c7xc-m3w5` mitigation against oversized collection validation).
 */
export function parseBackupJson(rawJson: string): unknown {
  const byteLength = measureUtf8Bytes(rawJson);
  if (byteLength > MAX_BACKUP_PAYLOAD_BYTES) {
    const mb = (byteLength / (1024 * 1024)).toFixed(2);
    throw new IncompatibleBackupError(
      'PAYLOAD_TOO_LARGE',
      `Tệp sao lưu quá lớn (${mb} MiB). Giới hạn tối đa là 10 MiB để bảo vệ bộ nhớ trình duyệt.`,
    );
  }
  try {
    return JSON.parse(rawJson);
  } catch {
    throw new IncompatibleBackupError(
      'INVALID_JSON',
      'Tệp không phải JSON hợp lệ.',
      ['Không thể phân tích cú pháp JSON.'],
    );
  }
}

export class IncompatibleBackupError extends Error {
  readonly code: BackupErrorCode;
  readonly details: string[];

  constructor(code: BackupErrorCode, message: string, details: string[] = []) {
    super(message);
    this.name = 'IncompatibleBackupError';
    this.code = code;
    this.details = details;
  }
}

export interface ExportBackupOptions {
  subjectId?: SubjectId;
  layoutPreferences?: Record<string, unknown>;
  database?: ExamStudioDatabase;
  now?: Date;
}

/**
 * Exports a lightweight versioned JSON backup object.
 * Local custom PDF binary Blobs are excluded; only `customPdfsMeta` is listed.
 */
export async function exportBackup(
  options: ExportBackupOptions = {},
): Promise<BackupPayloadV1> {
  const database = options.database ?? db;
  const subjectId = options.subjectId;
  const now = options.now ?? new Date();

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
    readingProgress,
    issueReports,
    customPdfs,
  ] = await Promise.all([
    database.appSettings.toArray(),
    subjectId
      ? database.questionProgress.where('subjectId').equals(subjectId).toArray()
      : database.questionProgress.toArray(),
    subjectId
      ? database.questionDrafts.where('subjectId').equals(subjectId).toArray()
      : database.questionDrafts.toArray(),
    subjectId
      ? database.practiceSessions.where('subjectId').equals(subjectId).toArray()
      : database.practiceSessions.toArray(),
    subjectId
      ? database.examAttempts.where('subjectId').equals(subjectId).toArray()
      : database.examAttempts.toArray(),
    subjectId
      ? database.mistakes.where('subjectId').equals(subjectId).toArray()
      : database.mistakes.toArray(),
    subjectId
      ? database.bookmarks.where('subjectId').equals(subjectId).toArray()
      : database.bookmarks.toArray(),
    subjectId
      ? database.lessonProgress.where('subjectId').equals(subjectId).toArray()
      : database.lessonProgress.toArray(),
    subjectId
      ? database.flashcardProgress.where('subjectId').equals(subjectId).toArray()
      : database.flashcardProgress.toArray(),
    subjectId
      ? database.roadmapPlans.where('subjectId').equals(subjectId).toArray()
      : database.roadmapPlans.toArray(),
    subjectId
      ? database.readingProgress.where('subjectId').equals(subjectId).toArray()
      : database.readingProgress.toArray(),
    subjectId
      ? database.issueReports.where('subjectId').equals(subjectId).toArray()
      : database.issueReports.toArray(),
    subjectId
      ? database.customPdfs.where('subjectId').equals(subjectId).toArray()
      : database.customPdfs.toArray(),
  ]);

  const payload: BackupPayloadV1 = {
    format: BACKUP_FORMAT_ID,
    schemaVersion: BACKUP_SCHEMA_VERSION,
    appVersion: APP_VERSION,
    exportedAt: now.toISOString(),
    scope: subjectId ? 'single_subject' : 'all',
    ...(subjectId ? { subjectId } : { subjectId: null }),
    ...(options.layoutPreferences && Object.keys(options.layoutPreferences).length > 0
      ? { layoutPreferences: options.layoutPreferences }
      : {}),
    tables: {
      appSettings: subjectId ? [] : appSettings.map(hydrateAppSettings),
      questionProgress,
      questionDrafts,
      practiceSessions,
      examAttempts,
      mistakes,
      bookmarks,
      lessonProgress,
      flashcardProgress,
      roadmapPlans,
      readingProgress,
      issueReports,
      customPdfsMeta: customPdfs.map(toCustomPdfMetadata),
    },
  };

  return BackupPayloadV2Schema.parse(payload);
}

/**
 * Upgrades a v1.0–v1.2 (`schemaVersion: 1`) backup payload to `schemaVersion: 2`
 * by hydrating newly added subject settings keys (`it3100: null` / `60`) while
 * preserving all existing 3-subject tables verbatim.
 */
export function upgradeV1ToV2(raw: Record<string, unknown>): Record<string, unknown> {
  const rawTables =
    raw.tables && typeof raw.tables === 'object' && !Array.isArray(raw.tables)
      ? (raw.tables as Record<string, unknown>)
      : {};
  const rawSettings = Array.isArray(rawTables.appSettings) ? rawTables.appSettings : [];
  const upgradedSettings = rawSettings.map((entry) => {
    if (!entry || typeof entry !== 'object' || Array.isArray(entry)) return entry;
    const rec = entry as Record<string, unknown>;
    return {
      ...rec,
      examDates: normalizeExamDates(
        rec.examDates && typeof rec.examDates === 'object'
          ? (rec.examDates as Partial<Record<string, string | null>>)
          : undefined,
      ),
      dailyMinutes: normalizeDailyMinutes(
        rec.dailyMinutes && typeof rec.dailyMinutes === 'object'
          ? (rec.dailyMinutes as Partial<Record<string, number>>)
          : undefined,
      ),
    };
  });

  return {
    ...raw,
    schemaVersion: BACKUP_SCHEMA_VERSION,
    tables: {
      ...rawTables,
      appSettings: upgradedSettings,
    },
  };
}

export async function exportBackupJson(options: ExportBackupOptions = {}): Promise<string> {
  const payload = await exportBackup(options);
  return JSON.stringify(payload, null, 2);
}

export interface MigrateBackupResult {
  payload: BackupPayloadV1;
  migratedFromVersion: number | null;
  migrationNotes: string[];
}

/**
 * Validates the backup envelope header, rejects future incompatible schema versions
 * fail-closed, runs incremental migrations for older versions, and validates with Zod.
 */
export function migrateBackup(raw: unknown): MigrateBackupResult {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) {
    throw new IncompatibleBackupError(
      'INVALID_FORMAT',
      'Tệp sao lưu không phải đối tượng JSON hợp lệ của Exam Studio.',
    );
  }

  const headerResult = BackupEnvelopeHeaderSchema.safeParse(raw);
  if (!headerResult.success) {
    const details = headerResult.error.issues.map(
      (iss) => `${iss.path.join('.') || 'root'}: ${iss.message}`,
    );
    throw new IncompatibleBackupError(
      'INVALID_FORMAT',
      `Tệp không đúng định dạng "${BACKUP_FORMAT_ID}".`,
      details,
    );
  }

  const { schemaVersion } = headerResult.data;
  if (schemaVersion > BACKUP_SCHEMA_VERSION) {
    throw new IncompatibleBackupError(
      'FUTURE_SCHEMA_VERSION',
      `Tệp sao lưu dùng schemaVersion=${schemaVersion}, mới hơn phiên bản ứng dụng hỗ trợ (${BACKUP_SCHEMA_VERSION}). Hãy cập nhật Exam Studio trước khi nhập.`,
    );
  }

  let candidate: unknown = raw;
  const migrationNotes: string[] = [];
  const migratedFromVersion: number | null =
    schemaVersion < BACKUP_SCHEMA_VERSION ? schemaVersion : null;

  if (schemaVersion === 1) {
    candidate = upgradeV1ToV2(raw as Record<string, unknown>);
    migrationNotes.push(
      'Đã tự động nâng cấp cấu trúc sao lưu v1 → v2 (bổ sung cấu hình mặc định cho học phần IT3100, giữ nguyên 100% dữ liệu cũ).',
    );
  }

  const validated = BackupPayloadV2Schema.safeParse(candidate);
  if (!validated.success) {
    const details = validated.error.issues.slice(0, 20).map(
      (iss) => `${iss.path.join('.') || 'root'}: ${iss.message}`,
    );
    throw new IncompatibleBackupError(
      'VALIDATION_FAILED',
      `Tệp sao lưu chứa ${validated.error.issues.length} lỗi cấu trúc dữ liệu.`,
      details,
    );
  }

  return {
    payload: validated.data as BackupPayloadV2,
    migratedFromVersion,
    migrationNotes,
  };
}

export type BackupTableCounts = Record<keyof BackupTables, number>;

export interface BackupInspectionSummary {
  format: typeof BACKUP_FORMAT_ID;
  schemaVersion: number;
  appVersion: string;
  exportedAt: string;
  scope: 'all' | 'single_subject';
  subjectId: SubjectId | null;
  migratedFromVersion: number | null;
  subjectsPresent: SubjectId[];
  totalRecords: number;
  countsByTable: BackupTableCounts;
}

export interface BackupInspectionResult {
  valid: boolean;
  errorCode?: BackupErrorCode;
  errorMessage?: string;
  errors: string[];
  payload?: BackupPayloadV1;
  summary?: BackupInspectionSummary;
  existingRecordsInScope: number;
  warnings: string[];
}

function computeTableCounts(tables: BackupTables): BackupTableCounts {
  return {
    appSettings: tables.appSettings.length,
    questionProgress: tables.questionProgress.length,
    questionDrafts: tables.questionDrafts.length,
    practiceSessions: tables.practiceSessions.length,
    examAttempts: tables.examAttempts.length,
    mistakes: tables.mistakes.length,
    bookmarks: tables.bookmarks.length,
    lessonProgress: tables.lessonProgress.length,
    flashcardProgress: tables.flashcardProgress.length,
    roadmapPlans: tables.roadmapPlans.length,
    readingProgress: tables.readingProgress.length,
    issueReports: tables.issueReports.length,
    customPdfsMeta: tables.customPdfsMeta.length,
  };
}

function collectSubjectsPresent(tables: BackupTables): SubjectId[] {
  const set = new Set<SubjectId>();
  const addAll = (rows: ReadonlyArray<{ subjectId: SubjectId }>) => {
    for (const r of rows) set.add(r.subjectId);
  };
  addAll(tables.questionProgress);
  addAll(tables.questionDrafts);
  addAll(tables.practiceSessions);
  addAll(tables.examAttempts);
  addAll(tables.mistakes);
  addAll(tables.bookmarks);
  addAll(tables.lessonProgress);
  addAll(tables.flashcardProgress);
  addAll(tables.roadmapPlans);
  addAll(tables.readingProgress);
  addAll(tables.issueReports);
  addAll(tables.customPdfsMeta);
  return SUBJECT_IDS.filter((id) => set.has(id));
}

/**
 * Parses and validates a raw JSON backup string BEFORE mutating IndexedDB, returning
 * summary counts and human-readable warnings for the Settings overwrite confirmation modal.
 */
export async function inspectBackupFile(
  rawJson: string,
  database: ExamStudioDatabase = db,
): Promise<BackupInspectionResult> {
  let parsed: unknown;
  try {
    parsed = parseBackupJson(rawJson);
  } catch (err) {
    if (err instanceof IncompatibleBackupError) {
      return {
        valid: false,
        errorCode: err.code,
        errorMessage: err.message,
        errors: err.details.length > 0 ? err.details : [err.message],
        existingRecordsInScope: 0,
        warnings: [],
      };
    }
    return {
      valid: false,
      errorCode: 'INVALID_JSON',
      errorMessage: 'Tệp không phải JSON hợp lệ.',
      errors: ['Không thể phân tích cú pháp JSON.'],
      existingRecordsInScope: 0,
      warnings: [],
    };
  }

  let migrated: MigrateBackupResult;
  try {
    migrated = migrateBackup(parsed);
  } catch (err) {
    if (err instanceof IncompatibleBackupError) {
      return {
        valid: false,
        errorCode: err.code,
        errorMessage: err.message,
        errors: err.details.length > 0 ? err.details : [err.message],
        existingRecordsInScope: 0,
        warnings: [],
      };
    }
    const msg = err instanceof Error ? err.message : String(err);
    return {
      valid: false,
      errorCode: 'VALIDATION_FAILED',
      errorMessage: msg,
      errors: [msg],
      existingRecordsInScope: 0,
      warnings: [],
    };
  }

  const { payload, migratedFromVersion, migrationNotes } = migrated;
  const countsByTable = computeTableCounts(payload.tables);
  const totalRecords =
    countsByTable.questionProgress +
    countsByTable.questionDrafts +
    countsByTable.practiceSessions +
    countsByTable.examAttempts +
    countsByTable.mistakes +
    countsByTable.bookmarks +
    countsByTable.lessonProgress +
    countsByTable.flashcardProgress +
    countsByTable.roadmapPlans +
    countsByTable.readingProgress +
    countsByTable.issueReports;

  const targetSubject =
    payload.scope === 'single_subject' && payload.subjectId ? payload.subjectId : undefined;
  const existingRecordsInScope = await countTotalLearningRecords(targetSubject, database);

  const warnings: string[] = [...migrationNotes];

  if (existingRecordsInScope > 0) {
    warnings.push(
      targetSubject
        ? `Hiện có ${existingRecordsInScope} bản ghi của môn ${targetSubject.toUpperCase()} trên trình duyệt này. Chọn "Thay thế" sẽ ghi đè toàn bộ tiến độ môn này (các môn khác được giữ nguyên).`
        : `Hiện có ${existingRecordsInScope} bản ghi tiến độ trên trình duyệt này. Chọn "Thay thế" sẽ ghi đè toàn bộ dữ liệu học tập hiện tại.`,
    );
  }

  if (totalRecords === 0) {
    warnings.push(
      'Tệp sao lưu không chứa bản ghi học tập nào. Cân nhắc kỹ trước khi chọn chế độ "Thay thế".',
    );
  }

  if (countsByTable.customPdfsMeta > 0) {
    warnings.push(
      `Tệp sao lưu ghi nhận ${countsByTable.customPdfsMeta} PDF cá nhân cục bộ (chỉ lưu metadata, không đính kèm nội dung PDF để giữ file gọn). Bạn cần tự nạp lại các file PDF này nếu chuyển trình duyệt/thiết bị.`,
    );
  }

  if (payload.appVersion !== APP_VERSION) {
    warnings.push(
      `Bản sao lưu được xuất từ Exam Studio v${payload.appVersion} (hiện tại v${APP_VERSION}).`,
    );
  }

  return {
    valid: true,
    errors: [],
    payload,
    summary: {
      format: payload.format,
      schemaVersion: payload.schemaVersion,
      appVersion: payload.appVersion,
      exportedAt: payload.exportedAt,
      scope: payload.scope,
      subjectId: payload.subjectId ?? null,
      migratedFromVersion,
      subjectsPresent: collectSubjectsPresent(payload.tables),
      totalRecords,
      countsByTable,
    },
    existingRecordsInScope,
    warnings,
  };
}

function combineDistinctNotes(a: string, b: string): string {
  const ta = a.trim();
  const tb = b.trim();
  if (!ta) return tb;
  if (!tb) return ta;
  if (ta === tb || ta.includes(tb)) return ta;
  if (tb.includes(ta)) return tb;
  return `${ta}\n\n${tb}`;
}

function mergeByUpdatedAt<T extends { updatedAt: number }>(
  existing: readonly T[],
  incoming: readonly T[],
  getKey: (item: T) => string,
  customMerge?: (a: T, b: T) => T,
): T[] {
  const map = new Map<string, T>();
  for (const row of existing) {
    map.set(getKey(row), row);
  }
  for (const row of incoming) {
    const key = getKey(row);
    const prev = map.get(key);
    if (!prev) {
      map.set(key, row);
    } else if (customMerge) {
      map.set(key, customMerge(prev, row));
    } else {
      map.set(key, row.updatedAt >= prev.updatedAt ? row : prev);
    }
  }
  return Array.from(map.values());
}

function mergeDraftPair(a: QuestionDraftRecord, b: QuestionDraftRecord): QuestionDraftRecord {
  // Never downgrade a higher answerContractVersion draft (`REG-013`)
  const primary =
    a.answerContractVersion !== b.answerContractVersion
      ? a.answerContractVersion > b.answerContractVersion
        ? a
        : b
      : b.updatedAt >= a.updatedAt
        ? b
        : a;
  const secondary = primary === b ? a : b;

  const combinedLegacy = [...(primary.legacyAnswers ?? []), ...(secondary.legacyAnswers ?? [])];
  const dedupedLegacy = Array.from(
    new Map(
      combinedLegacy.map((item) => [
        `${item.previousContractVersion}|${item.selectedOptionIds.join(',')}|${item.archivedAt}`,
        item,
      ]),
    ).values(),
  );

  return {
    ...primary,
    scratchpad: combineDistinctNotes(primary.scratchpad, secondary.scratchpad),
    revealedHintLevel: Math.max(primary.revealedHintLevel, secondary.revealedHintLevel) as
      | 0
      | 1
      | 2
      | 3,
    ...(dedupedLegacy.length > 0 ? { legacyAnswers: dedupedLegacy } : {}),
    updatedAt: Math.max(a.updatedAt, b.updatedAt),
  };
}

function mergeMistakePair(a: MistakeRecord, b: MistakeRecord): MistakeRecord {
  const primary = b.lastWrongAt >= a.lastWrongAt ? b : a;
  const historyMap = new Map(a.history.map((h) => [h.attemptKey, h]));
  for (const h of b.history) {
    if (!historyMap.has(h.attemptKey)) {
      historyMap.set(h.attemptKey, h);
    }
  }
  const mergedHistory = Array.from(historyMap.values())
    .sort((x, y) => y.timestamp - x.timestamp)
    .slice(0, 30);

  const lastPracticedCorrectAt =
    a.lastPracticedCorrectAt !== undefined || b.lastPracticedCorrectAt !== undefined
      ? Math.max(a.lastPracticedCorrectAt ?? 0, b.lastPracticedCorrectAt ?? 0)
      : undefined;
  const lastReattemptedAt =
    a.lastReattemptedAt !== undefined || b.lastReattemptedAt !== undefined
      ? Math.max(a.lastReattemptedAt ?? 0, b.lastReattemptedAt ?? 0)
      : undefined;
  const selfMarkedResolvedAt =
    a.selfMarkedResolvedAt !== undefined || b.selfMarkedResolvedAt !== undefined
      ? Math.max(a.selfMarkedResolvedAt ?? 0, b.selfMarkedResolvedAt ?? 0)
      : undefined;

  return {
    ...primary,
    wrongCount: Math.max(a.wrongCount, b.wrongCount, mergedHistory.length),
    history: mergedHistory,
    personalNote: combineDistinctNotes(
      b.updatedAt >= a.updatedAt ? b.personalNote : a.personalNote,
      b.updatedAt >= a.updatedAt ? a.personalNote : b.personalNote,
    ),
    ...(lastPracticedCorrectAt !== undefined ? { lastPracticedCorrectAt } : {}),
    ...(lastReattemptedAt !== undefined ? { lastReattemptedAt } : {}),
    ...(selfMarkedResolvedAt !== undefined ? { selfMarkedResolvedAt } : {}),
    updatedAt: Math.max(a.updatedAt, b.updatedAt),
  };
}

function mergeBookmarkPair(a: BookmarkRecord, b: BookmarkRecord): BookmarkRecord {
  const primary = b.updatedAt >= a.updatedAt ? b : a;
  const secondary = primary === b ? a : b;
  return {
    ...primary,
    note: combineDistinctNotes(primary.note, secondary.note),
    createdAt: Math.min(a.createdAt, b.createdAt),
    updatedAt: Math.max(a.updatedAt, b.updatedAt),
  };
}

function mergeExamAttemptPair(a: ExamAttemptRecord, b: ExamAttemptRecord): ExamAttemptRecord {
  const aClosed = a.status !== 'in_progress';
  const bClosed = b.status !== 'in_progress';
  if (aClosed && !bClosed) return a;
  if (bClosed && !aClosed) return b;
  if (b.revision !== a.revision) {
    return b.revision > a.revision ? b : a;
  }
  return b.updatedAt >= a.updatedAt ? b : a;
}

function mergeReadingPair(
  a: ReadingProgressRecord,
  b: ReadingProgressRecord,
): ReadingProgressRecord {
  const primary = b.updatedAt >= a.updatedAt ? b : a;
  const bmMap = new Map(a.pageBookmarks.map((bm) => [`${bm.page}|${bm.label}`, bm]));
  for (const bm of b.pageBookmarks) {
    const key = `${bm.page}|${bm.label}`;
    if (!bmMap.has(key)) bmMap.set(key, bm);
  }
  const pageBookmarks = Array.from(bmMap.values()).sort((x, y) => x.page - y.page);
  return {
    ...primary,
    pageBookmarks,
    updatedAt: Math.max(a.updatedAt, b.updatedAt),
  };
}

function mergeRoadmapPair(a: RoadmapPlanRecord, b: RoadmapPlanRecord): RoadmapPlanRecord {
  const primary = b.updatedAt >= a.updatedAt ? b : a;
  const completedTaskIds = Array.from(new Set([...a.completedTaskIds, ...b.completedTaskIds]));
  return {
    ...primary,
    completedTaskIds,
    updatedAt: Math.max(a.updatedAt, b.updatedAt),
  };
}

function mergeSettingsPair(a: AppSettingsRecord, b: AppSettingsRecord): AppSettingsRecord {
  return b.updatedAt >= a.updatedAt ? b : a;
}

export type BackupImportMode = 'replace' | 'merge';

export interface ImportBackupOptions {
  database?: ExamStudioDatabase;
  onLayoutPreferences?: (prefs: Record<string, unknown>) => void;
}

export interface BackupImportResult {
  mode: BackupImportMode;
  scope: 'all' | 'single_subject';
  subjectId: SubjectId | null;
  importedRecords: number;
  missingCustomPdfs: string[];
}

/**
 * Transactionally imports a validated `BackupPayloadV1` into IndexedDB (`replace` or `merge`).
 * Local binary `customPdfs` Blobs are preserved and never deleted by backup restore;
 * any metadata entries absent locally are returned in `missingCustomPdfs`.
 */
export async function importBackup(
  data: BackupPayloadV1,
  mode: BackupImportMode,
  options: ImportBackupOptions = {},
): Promise<BackupImportResult> {
  const validated = BackupPayloadV1Schema.parse(data);
  const database = options.database ?? db;
  const scopedSubject =
    validated.scope === 'single_subject' && validated.subjectId ? validated.subjectId : null;
  const t = validated.tables;

  const filterScope = <T extends { subjectId: SubjectId }>(rows: readonly T[]): T[] =>
    scopedSubject ? rows.filter((r) => r.subjectId === scopedSubject) : [...rows];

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

  const missingCustomPdfs: string[] = [];

  await database.transaction('rw', tables, async () => {
    const incomingProgress = filterScope(t.questionProgress);
    const incomingDrafts = filterScope(t.questionDrafts);
    const incomingSessions = filterScope(t.practiceSessions);
    const incomingAttempts = filterScope(t.examAttempts);
    const incomingMistakes = filterScope(t.mistakes);
    const incomingBookmarks = filterScope(t.bookmarks);
    const incomingLessons = filterScope(t.lessonProgress);
    const incomingFlashcards = filterScope(t.flashcardProgress);
    const incomingRoadmaps = filterScope(t.roadmapPlans);
    const incomingReading = filterScope(t.readingProgress);
    const incomingReports = filterScope(t.issueReports);

    if (mode === 'replace') {
      if (scopedSubject) {
        await Promise.all([
          database.questionProgress.where('subjectId').equals(scopedSubject).delete(),
          database.questionDrafts.where('subjectId').equals(scopedSubject).delete(),
          database.practiceSessions.where('subjectId').equals(scopedSubject).delete(),
          database.examAttempts.where('subjectId').equals(scopedSubject).delete(),
          database.mistakes.where('subjectId').equals(scopedSubject).delete(),
          database.bookmarks.where('subjectId').equals(scopedSubject).delete(),
          database.lessonProgress.where('subjectId').equals(scopedSubject).delete(),
          database.flashcardProgress.where('subjectId').equals(scopedSubject).delete(),
          database.roadmapPlans.where('subjectId').equals(scopedSubject).delete(),
          database.readingProgress.where('subjectId').equals(scopedSubject).delete(),
          database.issueReports.where('subjectId').equals(scopedSubject).delete(),
        ]);
      } else {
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
          database.readingProgress.clear(),
          database.issueReports.clear(),
        ]);
        if (t.appSettings.length > 0) {
          await database.appSettings.bulkPut(t.appSettings);
        }
      }

      await Promise.all([
        incomingProgress.length > 0 ? database.questionProgress.bulkPut(incomingProgress) : undefined,
        incomingDrafts.length > 0 ? database.questionDrafts.bulkPut(incomingDrafts) : undefined,
        incomingSessions.length > 0 ? database.practiceSessions.bulkPut(incomingSessions) : undefined,
        incomingAttempts.length > 0 ? database.examAttempts.bulkPut(incomingAttempts) : undefined,
        incomingMistakes.length > 0 ? database.mistakes.bulkPut(incomingMistakes) : undefined,
        incomingBookmarks.length > 0 ? database.bookmarks.bulkPut(incomingBookmarks) : undefined,
        incomingLessons.length > 0 ? database.lessonProgress.bulkPut(incomingLessons) : undefined,
        incomingFlashcards.length > 0 ? database.flashcardProgress.bulkPut(incomingFlashcards) : undefined,
        incomingRoadmaps.length > 0 ? database.roadmapPlans.bulkPut(incomingRoadmaps) : undefined,
        incomingReading.length > 0 ? database.readingProgress.bulkPut(incomingReading) : undefined,
        incomingReports.length > 0 ? database.issueReports.bulkPut(incomingReports) : undefined,
      ]);
    } else {
      const [
        exSettings,
        exProgress,
        exDrafts,
        exSessions,
        exAttempts,
        exMistakes,
        exBookmarks,
        exLessons,
        exFlashcards,
        exRoadmaps,
        exReading,
        exReports,
      ] = await Promise.all([
        database.appSettings.toArray(),
        database.questionProgress.toArray(),
        database.questionDrafts.toArray(),
        database.practiceSessions.toArray(),
        database.examAttempts.toArray(),
        database.mistakes.toArray(),
        database.bookmarks.toArray(),
        database.lessonProgress.toArray(),
        database.flashcardProgress.toArray(),
        database.roadmapPlans.toArray(),
        database.readingProgress.toArray(),
        database.issueReports.toArray(),
      ]);

      const mergedSettings = scopedSubject
        ? exSettings
        : mergeByUpdatedAt(exSettings, t.appSettings, (r) => r.id, mergeSettingsPair);
      const mergedProgress = mergeByUpdatedAt(exProgress, incomingProgress, (r) => r.id);
      const mergedDrafts = mergeByUpdatedAt(exDrafts, incomingDrafts, (r) => r.id, mergeDraftPair);
      const mergedSessions = mergeByUpdatedAt(exSessions, incomingSessions, (r) => r.sessionId);
      const mergedAttempts = mergeByUpdatedAt(
        exAttempts,
        incomingAttempts,
        (r) => r.attemptId,
        mergeExamAttemptPair,
      );
      const mergedMistakes = mergeByUpdatedAt(
        exMistakes,
        incomingMistakes,
        (r) => r.id,
        mergeMistakePair,
      );
      const mergedBookmarks = mergeByUpdatedAt(
        exBookmarks,
        incomingBookmarks,
        (r) => r.id,
        mergeBookmarkPair,
      );
      const mergedLessons = mergeByUpdatedAt(exLessons, incomingLessons, (r) => r.id);
      const mergedFlashcards = mergeByUpdatedAt(exFlashcards, incomingFlashcards, (r) => r.id);
      const mergedRoadmaps = mergeByUpdatedAt(
        exRoadmaps,
        incomingRoadmaps,
        (r) => r.id,
        mergeRoadmapPair,
      );
      const mergedReading = mergeByUpdatedAt(
        exReading,
        incomingReading,
        (r) => r.id,
        mergeReadingPair,
      );
      const mergedReports = mergeByUpdatedAt(exReports, incomingReports, (r) => r.reportId);

      await Promise.all([
        mergedSettings.length > 0 ? database.appSettings.bulkPut(mergedSettings) : undefined,
        mergedProgress.length > 0 ? database.questionProgress.bulkPut(mergedProgress) : undefined,
        mergedDrafts.length > 0 ? database.questionDrafts.bulkPut(mergedDrafts) : undefined,
        mergedSessions.length > 0 ? database.practiceSessions.bulkPut(mergedSessions) : undefined,
        mergedAttempts.length > 0 ? database.examAttempts.bulkPut(mergedAttempts) : undefined,
        mergedMistakes.length > 0 ? database.mistakes.bulkPut(mergedMistakes) : undefined,
        mergedBookmarks.length > 0 ? database.bookmarks.bulkPut(mergedBookmarks) : undefined,
        mergedLessons.length > 0 ? database.lessonProgress.bulkPut(mergedLessons) : undefined,
        mergedFlashcards.length > 0 ? database.flashcardProgress.bulkPut(mergedFlashcards) : undefined,
        mergedRoadmaps.length > 0 ? database.roadmapPlans.bulkPut(mergedRoadmaps) : undefined,
        mergedReading.length > 0 ? database.readingProgress.bulkPut(mergedReading) : undefined,
        mergedReports.length > 0 ? database.issueReports.bulkPut(mergedReports) : undefined,
      ]);
    }

    const existingPdfs = await database.customPdfs.toArray();
    const existingById = new Set(existingPdfs.map((p) => p.pdfId));
    const existingBySha = new Set(
      existingPdfs.map((p) => p.sha256).filter((s): s is string => Boolean(s)),
    );
    for (const meta of filterScope(t.customPdfsMeta)) {
      const present = existingById.has(meta.pdfId) || Boolean(meta.sha256 && existingBySha.has(meta.sha256));
      if (!present) {
        missingCustomPdfs.push(meta.fileName);
      }
    }
  });

  if (!scopedSubject) {
    const activeSettings = await database.appSettings.get('singleton');
    if (activeSettings) {
      syncThemeToLocalStorage(activeSettings.theme);
    }
  }

  if (validated.layoutPreferences && options.onLayoutPreferences) {
    options.onLayoutPreferences(validated.layoutPreferences);
  }

  const importedRecords =
    filterScope(t.questionProgress).length +
    filterScope(t.questionDrafts).length +
    filterScope(t.practiceSessions).length +
    filterScope(t.examAttempts).length +
    filterScope(t.mistakes).length +
    filterScope(t.bookmarks).length +
    filterScope(t.lessonProgress).length +
    filterScope(t.flashcardProgress).length +
    filterScope(t.roadmapPlans).length +
    filterScope(t.readingProgress).length +
    filterScope(t.issueReports).length;

  return {
    mode,
    scope: validated.scope,
    subjectId: scopedSubject,
    importedRecords,
    missingCustomPdfs,
  };
}
