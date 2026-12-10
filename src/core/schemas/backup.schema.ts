import { z } from 'zod';
import { MAX_TEXT_ANSWER_CHARS, SelfCheckOutcomeSchema } from '@shared/sync-contract';
import {
  IsoDateSchema,
  IsoDateTimeSchema,
  QuestionTypeSchema,
  SHA256_HEX_REGEX,
  StableIdSchema,
  SubjectIdSchema,
  VerificationStatusSchema,
} from './content.schema';

/**
 * Exam Studio v1.3.0 — Backup & Persistence Record Schemas (Zod v4)
 *
 * All subject-scoped records carry an explicit `subjectId` for strict isolation
 * across all registered subjects (`it3190`, `it3180`, `it3120`, `it3100`).
 * Local custom PDF binary Blobs are NEVER embedded in JSON backups; only lightweight
 * metadata records are exported alongside an explicit warning.
 */

export const BACKUP_FORMAT_ID = 'exam-studio-backup' as const;
export const BACKUP_SCHEMA_VERSION = 2 as const;
export const APP_VERSION = '1.3.0' as const;

export const ThemePreferenceSchema = z.enum(['light', 'dark', 'system']);
export const FontSizePreferenceSchema = z.enum(['sm', 'md', 'lg']);

export const SubjectDateRecordSchema = z.object({
  it3190: IsoDateSchema.nullable(),
  it3180: IsoDateSchema.nullable(),
  it3120: IsoDateSchema.nullable(),
  it3100: IsoDateSchema.nullable().optional().default(null),
});

export const SubjectMinutesRecordSchema = z.object({
  it3190: z.number().int().min(10).max(720),
  it3180: z.number().int().min(10).max(720),
  it3120: z.number().int().min(10).max(720),
  it3100: z.number().int().min(10).max(720).optional().default(60),
});

export const AppSettingsRecordSchema = z.object({
  id: z.literal('singleton'),
  theme: ThemePreferenceSchema,
  fontSize: FontSizePreferenceSchema,
  compactMode: z.boolean(),
  examDates: SubjectDateRecordSchema,
  dailyMinutes: SubjectMinutesRecordSchema,
  lastVisitedRoute: z.string().max(400).nullable(),
  lastSubjectId: SubjectIdSchema.nullable(),
  schemaNoticeDismissed: z.boolean(),
  updatedAt: z.number().int().nonnegative(),
});

export { SelfCheckOutcomeSchema };

export const QuestionCheckVerdictSchema = z.enum([
  'correct',
  'incorrect',
  'provisional_match',
  'provisional_mismatch',
  'ungraded_conflicting',
  'ungraded_unverified',
  'invalid_input',
  'self_check_pending',
  'self_checked_correct',
  'self_checked_partial',
  'self_checked_incorrect',
]);

export const QuestionProgressRecordSchema = z.object({
  id: z.string().min(1), // `${subjectId}:${questionId}`
  subjectId: SubjectIdSchema,
  questionId: StableIdSchema,
  attemptCount: z.number().int().nonnegative(),
  correctCount: z.number().int().nonnegative(),
  wrongCount: z.number().int().nonnegative(),
  lastSelectedOptionIds: z.array(StableIdSchema),
  lastTextAnswer: z.string().max(MAX_TEXT_ANSWER_CHARS).optional(),
  lastSelfCheckOutcome: SelfCheckOutcomeSchema.optional(),
  lastVerdict: QuestionCheckVerdictSchema.optional(),
  lastVerificationStatus: VerificationStatusSchema.optional(),
  answerContractVersion: z.number().int().min(1),
  contentVersion: z.string().min(1).max(40),
  firstAttemptAt: z.number().int().nonnegative(),
  lastAttemptAt: z.number().int().nonnegative(),
  updatedAt: z.number().int().nonnegative(),
});

export const ArchivedLegacyAnswerSchema = z.object({
  previousContractVersion: z.number().int().min(1),
  selectedOptionIds: z.array(z.string()),
  textAnswer: z.string().max(MAX_TEXT_ANSWER_CHARS).optional(),
  lastVerdict: QuestionCheckVerdictSchema.optional(),
  archivedAt: z.number().int().nonnegative(),
});

export const PreviousCheckSnapshotSchema = z.object({
  selectedOptionIds: z.array(StableIdSchema),
  textAnswer: z.string().max(MAX_TEXT_ANSWER_CHARS).optional(),
  verdict: QuestionCheckVerdictSchema,
  message: z.string(),
  checkedAt: z.number().int().nonnegative(),
});

export const QuestionDraftRecordSchema = z.object({
  id: z.string().min(1), // `${subjectId}:${questionId}`
  subjectId: SubjectIdSchema,
  questionId: StableIdSchema,
  selectedOptionIds: z.array(StableIdSchema),
  textAnswer: z.string().max(MAX_TEXT_ANSWER_CHARS).optional(),
  selfCheckOutcome: SelfCheckOutcomeSchema.optional(),
  selfCheckRubricIds: z.array(StableIdSchema).max(32).optional(),
  scratchpad: z.string(),
  revealedHintLevel: z.union([z.literal(0), z.literal(1), z.literal(2), z.literal(3)]),
  collapsedHintLevels: z.array(z.union([z.literal(1), z.literal(2), z.literal(3)])),
  lastVerdict: QuestionCheckVerdictSchema.optional(),
  lastVerdictMessage: z.string().optional(),
  previousCheck: PreviousCheckSnapshotSchema.optional(),
  answerContractVersion: z.number().int().min(1),
  contentVersion: z.string().min(1).max(40),
  legacyAnswers: z.array(ArchivedLegacyAnswerSchema).optional(),
  updatedAt: z.number().int().nonnegative(),
});

export const PracticeSessionRecordSchema = z.object({
  sessionId: z.string().min(1),
  subjectId: SubjectIdSchema,
  activeQuestionId: StableIdSchema.nullable(),
  questionIds: z.array(StableIdSchema),
  filters: z.record(z.string(), z.unknown()),
  scopeLabel: z.string().max(200).nullable().optional(),
  startedAt: z.number().int().nonnegative(),
  updatedAt: z.number().int().nonnegative(),
});

export const ExamAccessModeSchema = z.enum(['strict_exam', 'open_reference']);
export const ExamAttemptStatusSchema = z.enum(['in_progress', 'submitted', 'expired']);

export const ExamQuestionScoreSnapshotSchema = z.object({
  questionId: StableIdSchema,
  questionType: QuestionTypeSchema.optional(),
  selectedOptionIds: z.array(StableIdSchema),
  textAnswer: z.string().max(MAX_TEXT_ANSWER_CHARS).optional(),
  verificationStatus: VerificationStatusSchema,
  verdict: QuestionCheckVerdictSchema.or(z.literal('unanswered')),
  countedInOfficialScore: z.boolean(),
  countedInProvisionalScore: z.boolean(),
  answerContractVersion: z.number().int().min(1),
});

export const ExamChapterBreakdownSchema = z.object({
  total: z.number().int().nonnegative(),
  verifiedTotal: z.number().int().nonnegative(),
  verifiedCorrect: z.number().int().nonnegative(),
  provisionalTotal: z.number().int().nonnegative(),
  provisionalMatch: z.number().int().nonnegative(),
  ungradedTotal: z.number().int().nonnegative(),
  blank: z.number().int().nonnegative(),
});

export const ExamScoreSnapshotSchema = z.object({
  totalQuestions: z.number().int().nonnegative(),
  answeredCount: z.number().int().nonnegative(),
  blankCount: z.number().int().nonnegative(),
  verifiedTotal: z.number().int().nonnegative(),
  verifiedCorrect: z.number().int().nonnegative(),
  verifiedIncorrect: z.number().int().nonnegative(),
  verifiedBlank: z.number().int().nonnegative(),
  officialAccuracyPercent: z.number().min(0).max(100).nullable(),
  provisionalTotal: z.number().int().nonnegative(),
  provisionalMatch: z.number().int().nonnegative(),
  provisionalMismatch: z.number().int().nonnegative(),
  provisionalBlank: z.number().int().nonnegative(),
  provisionalAccuracyPercent: z.number().min(0).max(100).nullable(),
  conflictingCount: z.number().int().nonnegative(),
  unverifiedCount: z.number().int().nonnegative(),
  selfCheckCount: z.number().int().nonnegative().optional(),
  writtenAnsweredCount: z.number().int().nonnegative().optional(),
  elapsedSeconds: z.number().int().nonnegative(),
  byChapter: z.record(z.string(), ExamChapterBreakdownSchema),
  perQuestion: z.record(z.string(), ExamQuestionScoreSnapshotSchema),
});

export const ExamAttemptRecordSchema = z.object({
  attemptId: z.string().min(1),
  subjectId: SubjectIdSchema,
  revision: z.number().int().min(1),
  mistakesSynced: z.boolean(),
  mode: z.enum(['original_exam', 'blueprint', 'custom']),
  examId: StableIdSchema.nullable(),
  title: z.string().min(1).max(240),
  accessMode: ExamAccessModeSchema,
  status: ExamAttemptStatusSchema,
  includeProvisional: z.boolean(),
  durationMinutes: z.number().int().min(1).max(300),
  startedAt: z.number().int().nonnegative(),
  deadlineAt: z.number().int().nonnegative(),
  submittedAt: z.number().int().nonnegative().optional(),
  questionOrder: z.array(StableIdSchema),
  activeQuestionId: StableIdSchema.nullable(),
  flaggedQuestionIds: z.array(StableIdSchema),
  answers: z.record(z.string(), z.array(StableIdSchema)),
  textAnswers: z.record(z.string(), z.string().max(MAX_TEXT_ANSWER_CHARS)).optional(),
  snapshot: ExamScoreSnapshotSchema.optional(),
  updatedAt: z.number().int().nonnegative(),
});

export const MistakeHistoryEntrySchema = z.object({
  attemptKey: z.string().min(1),
  context: z.enum(['practice', 'mock_exam']),
  attemptId: z.string().optional(),
  selectedOptionIds: z.array(StableIdSchema),
  textAnswer: z.string().max(MAX_TEXT_ANSWER_CHARS).optional(),
  timestamp: z.number().int().nonnegative(),
});

export const MistakeRecordSchema = z.object({
  id: z.string().min(1), // `${subjectId}:${questionId}`
  subjectId: SubjectIdSchema,
  questionId: StableIdSchema,
  chapterId: StableIdSchema,
  topicId: StableIdSchema,
  wrongCount: z.number().int().min(1),
  lastWrongAt: z.number().int().nonnegative(),
  lastSelectedOptionIds: z.array(StableIdSchema),
  lastTextAnswer: z.string().max(MAX_TEXT_ANSWER_CHARS).optional(),
  history: z.array(MistakeHistoryEntrySchema).max(30),
  reviewStatus: z.enum(['unresolved', 'reviewing', 'resolved']),
  personalNote: z.string(),
  lastPracticedCorrectAt: z.number().int().nonnegative().optional(),
  lastReattemptedAt: z.number().int().nonnegative().optional(),
  selfMarkedResolvedAt: z.number().int().nonnegative().optional(),
  updatedAt: z.number().int().nonnegative(),
});

export const BookmarkRecordSchema = z.object({
  id: z.string().min(1), // `${subjectId}:${questionId}`
  subjectId: SubjectIdSchema,
  questionId: StableIdSchema,
  chapterId: StableIdSchema,
  note: z.string(),
  createdAt: z.number().int().nonnegative(),
  updatedAt: z.number().int().nonnegative(),
});

export const LessonProgressRecordSchema = z.object({
  id: z.string().min(1), // `${subjectId}:${lessonId}`
  subjectId: SubjectIdSchema,
  lessonId: StableIdSchema,
  openedAt: z.number().int().nonnegative(),
  lastViewedAt: z.number().int().nonnegative(),
  completedAt: z.number().int().nonnegative().optional(),
  scrollPosition: z.number().nonnegative().optional(),
  updatedAt: z.number().int().nonnegative(),
});

export const FlashcardRatingSchema = z.enum(['again', 'hard', 'good', 'easy']);

export const FlashcardProgressRecordSchema = z.object({
  id: z.string().min(1), // `${subjectId}:${flashcardId}`
  subjectId: SubjectIdSchema,
  flashcardId: StableIdSchema,
  chapterId: StableIdSchema,
  reviewCount: z.number().int().nonnegative(),
  againCount: z.number().int().nonnegative(),
  streak: z.number().int().nonnegative(),
  easeFactor: z.number().min(1.3).max(3.5),
  intervalDays: z.number().nonnegative(),
  lastRating: FlashcardRatingSchema.optional(),
  lastReviewedAt: z.number().int().nonnegative().optional(),
  nextDueAt: z.number().int().nonnegative(),
  updatedAt: z.number().int().nonnegative(),
});

export const RoadmapPlanRecordSchema = z.object({
  id: z.string().min(1), // `${subjectId}`
  subjectId: SubjectIdSchema,
  startDate: IsoDateSchema,
  targetExamDate: IsoDateSchema.nullable(),
  dailyMinutes: z.number().int().min(10).max(720),
  completedTaskIds: z.array(z.string().min(1)),
  updatedAt: z.number().int().nonnegative(),
});

export const ReadingPageBookmarkSchema = z.object({
  page: z.number().int().min(1),
  label: z.string().trim().min(1).max(160),
  createdAt: z.number().int().nonnegative(),
});

export const ReadingProgressRecordSchema = z.object({
  id: z.string().min(1), // `${subjectId}:${materialId}`
  subjectId: SubjectIdSchema,
  materialId: z.string().min(1),
  isCustomPdf: z.boolean(),
  lastPage: z.number().int().min(1),
  totalPages: z.number().int().positive().nullable().optional(),
  zoomPercent: z.number().min(25).max(400).optional(),
  pageBookmarks: z.array(ReadingPageBookmarkSchema),
  updatedAt: z.number().int().nonnegative(),
});

export const IssueReportCategorySchema = z.enum([
  'WRONG_ANSWER',
  'AMBIGUOUS_STEM',
  'KATEX_OR_TYPO',
  'MISSING_OR_BROKEN_FIGURE',
  'WRONG_SOURCE_PAGE',
  'OTHER',
]);

export const IssueReportRecordSchema = z.object({
  reportId: z.string().min(1),
  subjectId: SubjectIdSchema,
  questionId: StableIdSchema.nullable(),
  lessonId: StableIdSchema.nullable().optional(),
  materialId: z.string().nullable().optional(),
  category: IssueReportCategorySchema,
  description: z.string().trim().min(1).max(2000),
  suggestedFix: z.string().trim().max(1000).optional(),
  status: z.enum(['open', 'exported', 'resolved']),
  createdAt: z.number().int().nonnegative(),
  updatedAt: z.number().int().nonnegative(),
});

/**
 * Lightweight metadata exported in JSON backups (no binary PDF data).
 */
export const CustomPdfMetadataSchema = z.object({
  pdfId: z.string().min(1),
  subjectId: SubjectIdSchema,
  fileName: z.string().trim().min(1).max(260),
  sizeBytes: z.number().int().nonnegative(),
  sha256: z.string().regex(SHA256_HEX_REGEX).optional(),
  pageCount: z.number().int().positive().nullable().optional(),
  localOnly: z.literal(true),
  importedAt: z.number().int().nonnegative(),
  updatedAt: z.number().int().nonnegative(),
});

export const BackupTablesSchema = z.object({
  appSettings: z.array(AppSettingsRecordSchema).max(1).default([]),
  questionProgress: z.array(QuestionProgressRecordSchema).default([]),
  questionDrafts: z.array(QuestionDraftRecordSchema).default([]),
  practiceSessions: z.array(PracticeSessionRecordSchema).default([]),
  examAttempts: z.array(ExamAttemptRecordSchema).default([]),
  mistakes: z.array(MistakeRecordSchema).default([]),
  bookmarks: z.array(BookmarkRecordSchema).default([]),
  lessonProgress: z.array(LessonProgressRecordSchema).default([]),
  flashcardProgress: z.array(FlashcardProgressRecordSchema).default([]),
  roadmapPlans: z.array(RoadmapPlanRecordSchema).default([]),
  readingProgress: z.array(ReadingProgressRecordSchema).default([]),
  issueReports: z.array(IssueReportRecordSchema).default([]),
  customPdfsMeta: z.array(CustomPdfMetadataSchema).default([]),
});

export const BackupEnvelopeHeaderSchema = z.object({
  format: z.literal(BACKUP_FORMAT_ID),
  schemaVersion: z.number().int().min(1),
  appVersion: z.string().trim().min(1).max(40),
  exportedAt: IsoDateTimeSchema,
  scope: z.enum(['all', 'single_subject']).default('all'),
  subjectId: SubjectIdSchema.nullable().optional(),
  layoutPreferences: z.record(z.string(), z.unknown()).optional(),
});

export const BackupPayloadV2Schema = BackupEnvelopeHeaderSchema.extend({
  schemaVersion: z.literal(BACKUP_SCHEMA_VERSION),
  tables: BackupTablesSchema,
});

/**
 * Backward-compatible alias accepting both schemaVersion 1 (v1.0–v1.2) and 2 (v1.3+).
 */
export const BackupPayloadV1Schema = BackupEnvelopeHeaderSchema.extend({
  schemaVersion: z.union([z.literal(1), z.literal(BACKUP_SCHEMA_VERSION)]),
  tables: BackupTablesSchema,
});

export type AppSettingsRecord = z.infer<typeof AppSettingsRecordSchema>;
export type SelfCheckOutcome = z.infer<typeof SelfCheckOutcomeSchema>;
export type QuestionCheckVerdict = z.infer<typeof QuestionCheckVerdictSchema>;
export type QuestionProgressRecord = z.infer<typeof QuestionProgressRecordSchema>;
export type QuestionDraftRecord = z.infer<typeof QuestionDraftRecordSchema>;
export type PracticeSessionRecord = z.infer<typeof PracticeSessionRecordSchema>;
export type ExamAccessMode = z.infer<typeof ExamAccessModeSchema>;
export type ExamAttemptStatus = z.infer<typeof ExamAttemptStatusSchema>;
export type ExamQuestionScoreSnapshot = z.infer<typeof ExamQuestionScoreSnapshotSchema>;
export type ExamChapterBreakdown = z.infer<typeof ExamChapterBreakdownSchema>;
export type ExamScoreSnapshot = z.infer<typeof ExamScoreSnapshotSchema>;
export type ExamAttemptRecord = z.infer<typeof ExamAttemptRecordSchema>;
export type MistakeHistoryEntry = z.infer<typeof MistakeHistoryEntrySchema>;
export type MistakeRecord = z.infer<typeof MistakeRecordSchema>;
export type BookmarkRecord = z.infer<typeof BookmarkRecordSchema>;
export type LessonProgressRecord = z.infer<typeof LessonProgressRecordSchema>;
export type FlashcardRating = z.infer<typeof FlashcardRatingSchema>;
export type FlashcardProgressRecord = z.infer<typeof FlashcardProgressRecordSchema>;
export type RoadmapPlanRecord = z.infer<typeof RoadmapPlanRecordSchema>;
export type ReadingPageBookmark = z.infer<typeof ReadingPageBookmarkSchema>;
export type ReadingProgressRecord = z.infer<typeof ReadingProgressRecordSchema>;
export type IssueReportCategory = z.infer<typeof IssueReportCategorySchema>;
export type IssueReportRecord = z.infer<typeof IssueReportRecordSchema>;
export type CustomPdfMetadata = z.infer<typeof CustomPdfMetadataSchema>;
export type BackupTables = z.infer<typeof BackupTablesSchema>;
export type BackupPayloadV2 = z.infer<typeof BackupPayloadV2Schema>;
export type BackupPayloadV1 = z.infer<typeof BackupPayloadV1Schema>;
export type ThemePreference = z.infer<typeof ThemePreferenceSchema>;
export type FontSizePreference = z.infer<typeof FontSizePreferenceSchema>;
