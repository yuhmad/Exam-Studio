import { z } from 'zod';
import {
  LEGACY_V12_SUBJECT_IDS,
  QUESTION_TYPES,
  SUBJECT_IDS,
  isLegacyV12SubjectId,
  isSubjectId,
  type QuestionType,
  type SubjectId,
} from './subjects';

export {
  LEGACY_V12_SUBJECT_IDS,
  QUESTION_TYPES,
  SUBJECT_IDS,
  isLegacyV12SubjectId,
  isSubjectId,
};
export type { QuestionType, SubjectId };

/**
 * Exam Studio v1.3.0 — Cloud Sync Shared Contract (Single Source of Truth)
 *
 * Pure ESM module depending ONLY on `zod` (v4) and `./subjects`. Must NEVER import
 * browser, DOM, React, Dexie, or Node-only APIs so both `worker/` (Cloudflare Workers)
 * and `src/` (Vite SPA) can bundle it identically via `@shared/sync-contract`.
 */

export const SYNC_PROTOCOL_VERSION = 1 as const;
export const CLOUD_SYNC_APP_VERSION = '1.3.0' as const;

export const SYNC_CUSTOM_HEADER = 'X-Exam-Studio-Sync' as const;
export const SYNC_CUSTOM_HEADER_VALUE = '1' as const;
export const SYNC_CAPABILITIES_HEADER = 'X-Exam-Studio-Sync-Caps' as const;
export const SYNC_CAPABILITIES_V13_VALUE =
  'subjects=it3190,it3180,it3120,it3100;answers=v2' as const;
export const CURRENT_SYNC_CAPABILITY_LEVEL = 2 as const;
export const MAX_TEXT_ANSWER_CHARS = 16_000 as const;

export const TOMBSTONE_RETENTION_DAYS = 180 as const;
export const DEFAULT_SESSION_TTL_DAYS = 14 as const;
export const DEFAULT_SESSION_IDLE_DAYS = 7 as const;

export const MAX_PUSH_BATCH_SIZE = 50 as const;
export const MAX_REQUEST_BODY_BYTES = 512 * 1024; // 512 KiB
export const MAX_SINGLE_RECORD_BYTES = 256 * 1024; // 256 KiB (covers largest 197q frozen mock snapshot)
export const MAX_PULL_PAGE_LIMIT = 100 as const;
export const DEFAULT_PULL_PAGE_LIMIT = 100 as const;
export const MAX_CLOCK_DRIFT_FUTURE_MS = 5 * 60 * 1000; // 5 minutes

export const MAX_FLASHCARD_REVIEW_LOG = 30 as const;
export const MAX_RECENT_ATTEMPT_IDS = 100 as const;
export const MAX_MISTAKE_HISTORY = 30 as const;
export const MAX_REMOVED_CAUSAL_ENTRIES = 1000 as const;
export const MAX_PAGE_BOOKMARKS = 500 as const;

/**
 * Canonical same-origin Worker API routes.
 */
export const API_ROUTES = {
  AUTH_SESSION: '/api/auth/session',
  AUTH_GOOGLE_START: '/api/auth/google/start',
  AUTH_GOOGLE_CALLBACK: '/api/auth/google/callback',
  AUTH_LOGOUT: '/api/auth/logout',
  SYNC_BOOTSTRAP: '/api/sync/bootstrap',
  SYNC_PUSH: '/api/sync/push',
  SYNC_PULL: '/api/sync/pull',
  ACCOUNT_EXPORT: '/api/account/export',
  ACCOUNT: '/api/account',
  HEALTH: '/api/health',
} as const;

export type ApiRoute = (typeof API_ROUTES)[keyof typeof API_ROUTES];

/**
 * Strict v1.2.0 synced entity registry.
 * `customPdfs` is strictly `LOCAL_ONLY` and forbidden from ever entering this union.
 */
export const SYNC_ENTITY_TYPES = [
  'app_settings',
  'question_progress',
  'practice_attempt',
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
] as const;

export type SyncEntityType = (typeof SYNC_ENTITY_TYPES)[number];
export const SyncEntityTypeSchema = z.enum(SYNC_ENTITY_TYPES);

/**
 * Dexie stores explicitly excluded from cloud synchronization.
 */
export const LOCAL_ONLY_DEXIE_STORES = [
  'customPdfs',
  '_syncOutbox',
  '_syncMeta',
  '_syncTombstones',
  '_syncConflicts',
  '_migrationJournal',
] as const;

export type LocalOnlyDexieStore = (typeof LOCAL_ONLY_DEXIE_STORES)[number];

/**
 * Device-local fields excluded from `app_settings` synchronization.
 */
export const LOCAL_ONLY_APP_SETTINGS_FIELDS = [
  'theme',
  'fontSize',
  'compactMode',
  'lastVisitedRoute',
  'lastSubjectId',
  'schemaNoticeDismissed',
] as const;

/**
 * Device-local fields excluded from `reading_progress` synchronization.
 */
export const LOCAL_ONLY_READING_PROGRESS_FIELDS = ['zoomPercent'] as const;

/**
 * Maps wire `SyncEntityType` to the Dexie v2 table name.
 */
export const ENTITY_TYPE_TO_DEXIE_TABLE: Readonly<Record<SyncEntityType, string>> = {
  app_settings: 'appSettings',
  question_progress: 'questionProgress',
  practice_attempt: 'practiceAttempts',
  question_draft: 'questionDrafts',
  practice_session: 'practiceSessions',
  exam_attempt: 'examAttempts',
  mistake: 'mistakes',
  bookmark: 'bookmarks',
  lesson_progress: 'lessonProgress',
  flashcard_progress: 'flashcardProgress',
  roadmap_plan: 'roadmapPlans',
  reading_progress: 'readingProgress',
  issue_report: 'issueReports',
};

/**
 * Configuration-driven subject scope matching `shared/subjects.ts` and
 * `src/core/schemas/content.schema.ts`.
 */
export const SubjectIdSchema = z.enum(SUBJECT_IDS);
export const NullableSubjectIdSchema = SubjectIdSchema.nullable();
export const QuestionTypeSchema = z.enum(QUESTION_TYPES);

export const APP_ENVS = ['production', 'preview', 'development'] as const;
export type AppEnv = (typeof APP_ENVS)[number];
export const AppEnvSchema = z.enum(APP_ENVS);

export const CLOSED_EXAM_ATTEMPT_STATUSES = ['submitted', 'expired'] as const;
export type ClosedExamAttemptStatus = (typeof CLOSED_EXAM_ATTEMPT_STATUSES)[number];

export function isClosedExamAttemptStatus(
  status: string,
): status is ClosedExamAttemptStatus {
  return status === 'submitted' || status === 'expired';
}

// ---------------------------------------------------------------------------
// Primitive Regexes & Schemas
// ---------------------------------------------------------------------------

export const STABLE_ID_REGEX = /^[a-z0-9][a-z0-9-]*$/;
export const ISO_DATE_REGEX = /^\d{4}-\d{2}-\d{2}$/;
export const ISO_DATETIME_REGEX =
  /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$/;
export const ENTITY_KEY_REGEX = /^[a-z0-9][a-z0-9:._-]{0,199}$/;
export const IDEMPOTENCY_KEY_REGEX = /^[A-Za-z0-9][A-Za-z0-9:._-]{7,127}$/;
export const DEVICE_ID_REGEX = /^[A-Za-z0-9][A-Za-z0-9_-]{7,63}$/;
export const DEVICE_SHORT_REGEX = /^[0-9a-z]{8}$/;

/**
 * Hybrid Logical Clock canonical wire format:
 * `<13-digit-zero-padded-ms>:<4-digit-base36-counter>:<deviceShort8>`
 *
 * Strictly fixed-width lowercase ASCII so UTF-16 code-unit ordering in JS and
 * `BINARY` TEXT collation in SQLite/D1 agree on a deterministic total order.
 */
export const HLC_REGEX = /^\d{13}:[0-9a-z]{4}:[0-9a-z]{8}$/;
export const MAX_HLC_MS = 9_999_999_999_999; // Year 2286-11-20
export const MAX_HLC_COUNTER = 36 ** 4 - 1; // 1,679,615 ('zzzz')

const NonNegIntSchema = z.number().int().nonnegative().max(Number.MAX_SAFE_INTEGER);
const EpochMsSchema = z.number().int().nonnegative().max(MAX_HLC_MS);

export const StableIdSchema = z
  .string()
  .min(2)
  .max(120)
  .regex(STABLE_ID_REGEX, 'ID must contain only lowercase ASCII letters, digits, and hyphens');

export const EntityKeySchema = z
  .string()
  .min(1)
  .max(200)
  .regex(ENTITY_KEY_REGEX, 'Invalid sync entityKey format');

export const IdempotencyKeySchema = z
  .string()
  .min(8)
  .max(128)
  .regex(IDEMPOTENCY_KEY_REGEX, 'Invalid idempotencyKey format');

export const DeviceIdSchema = z
  .string()
  .min(8)
  .max(64)
  .regex(DEVICE_ID_REGEX, 'Invalid deviceId format');

export const DeviceShortSchema = z
  .string()
  .length(8)
  .regex(DEVICE_SHORT_REGEX, 'deviceShort8 must be 8 lowercase alphanumeric ASCII chars');

export const HlcTimestampSchema = z
  .string()
  .length(27)
  .regex(HLC_REGEX, 'Expected HLC formatted as <13-digit-ms>:<4-char-base36>:<deviceShort8>');

export type HlcTimestamp = z.infer<typeof HlcTimestampSchema>;

export const IsoDateSchema = z
  .string()
  .regex(ISO_DATE_REGEX, 'Expected ISO date formatted as YYYY-MM-DD');

export const IsoDateTimeSchema = z.iso.datetime({ offset: true }).or(
  z.string().regex(ISO_DATETIME_REGEX, 'Expected ISO-8601 datetime'),
);

export const VerificationStatusSchema = z.enum([
  'VERIFIED',
  'PROVISIONAL',
  'CONFLICTING',
  'UNVERIFIED',
]);

export const SelfCheckOutcomeSchema = z.enum(['correct', 'partial', 'incorrect']);
export type SelfCheckOutcome = z.infer<typeof SelfCheckOutcomeSchema>;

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

export const CausalClockMapSchema = z
  .record(z.string().min(1).max(160), HlcTimestampSchema)
  .refine(
    (record) => Object.keys(record).length <= MAX_REMOVED_CAUSAL_ENTRIES,
    `Causal clock map must contain at most ${MAX_REMOVED_CAUSAL_ENTRIES} entries`,
  );

// ---------------------------------------------------------------------------
// Hybrid Logical Clock (HLC) Helpers
// ---------------------------------------------------------------------------

export interface ParsedHlc {
  readonly ms: number;
  readonly counter: number;
  readonly node: string;
}

function assertValidDeviceShort(deviceShort8: string): void {
  if (!DEVICE_SHORT_REGEX.test(deviceShort8)) {
    throw new RangeError(
      `Invalid deviceShort8 "${deviceShort8}": expected 8 lowercase [0-9a-z] characters`,
    );
  }
}

function clampWallMs(nowMs: number): number {
  if (!Number.isFinite(nowMs)) {
    throw new RangeError('HLC physical timestamp must be a finite number');
  }
  const truncated = Math.trunc(nowMs);
  if (truncated < 0 || truncated > MAX_HLC_MS) {
    throw new RangeError(`HLC physical timestamp out of range [0, ${MAX_HLC_MS}]: ${truncated}`);
  }
  return truncated;
}

/**
 * Deterministically collapses an arbitrary `deviceId` into an 8-char `[0-9a-z]`
 * node tie-breaker suitable for the tail segment of `HlcTimestamp`.
 */
export function normalizeDeviceShort(deviceId: string): string {
  const cleaned = deviceId.toLowerCase().replace(/[^0-9a-z]/g, '');
  if (cleaned.length >= 8) {
    return cleaned.slice(-8);
  }
  return cleaned.padEnd(8, '0');
}

/**
 * Formats validated HLC components into the fixed-width 27-char wire string.
 */
export function formatHlc(parts: ParsedHlc): HlcTimestamp {
  const ms = clampWallMs(parts.ms);
  const counter = Math.trunc(parts.counter);
  if (!Number.isInteger(parts.counter) || counter < 0 || counter > MAX_HLC_COUNTER) {
    throw new RangeError(`HLC counter out of range [0, ${MAX_HLC_COUNTER}]: ${parts.counter}`);
  }
  assertValidDeviceShort(parts.node);
  const msStr = String(ms).padStart(13, '0');
  const counterStr = counter.toString(36).padStart(4, '0');
  return `${msStr}:${counterStr}:${parts.node}`;
}

/**
 * Parses a canonical HLC timestamp string, throwing if malformed.
 */
export function parseHlc(raw: string): ParsedHlc {
  if (!HLC_REGEX.test(raw)) {
    throw new Error(`Malformed HLC timestamp: "${raw}"`);
  }
  const msPart = raw.slice(0, 13);
  const counterPart = raw.slice(14, 18);
  const nodePart = raw.slice(19, 27);
  return {
    ms: Number.parseInt(msPart, 10),
    counter: Number.parseInt(counterPart, 36),
    node: nodePart,
  };
}

/**
 * Non-throwing variant of `parseHlc`.
 */
export function tryParseHlc(raw: string): ParsedHlc | null {
  if (!HLC_REGEX.test(raw)) {
    return null;
  }
  return parseHlc(raw);
}

/**
 * Strictly deterministic total-order comparator using ASCII/UTF-16 code units.
 * Never delegates to locale-sensitive `String.prototype.localeCompare`.
 */
export function compareHlc(a: HlcTimestamp, b: HlcTimestamp): -1 | 0 | 1 {
  if (a === b) return 0;
  return a < b ? -1 : 1;
}

/**
 * Returns the greater of two HLC timestamps (handling nullable inputs).
 */
export function maxHlc(a: HlcTimestamp | null | undefined, b: HlcTimestamp | null | undefined): HlcTimestamp | null {
  if (!a) return b ?? null;
  if (!b) return a;
  return compareHlc(a, b) >= 0 ? a : b;
}

/**
 * Advances the local HLC for a new local write or tombstone event.
 * Always yields a timestamp strictly greater than `lastHlc`.
 */
export function tickHlc(
  lastHlc: HlcTimestamp | null,
  nowMs: number,
  deviceShort8: string,
): HlcTimestamp {
  assertValidDeviceShort(deviceShort8);
  const physicalMs = clampWallMs(nowMs);
  if (lastHlc === null) {
    return formatHlc({ ms: physicalMs, counter: 0, node: deviceShort8 });
  }
  const prev = parseHlc(lastHlc);
  let nextMs = Math.max(prev.ms, physicalMs);
  let nextCounter = nextMs === prev.ms ? prev.counter + 1 : 0;
  if (nextCounter > MAX_HLC_COUNTER) {
    nextMs = clampWallMs(nextMs + 1);
    nextCounter = 0;
  }
  return formatHlc({ ms: nextMs, counter: nextCounter, node: deviceShort8 });
}

/**
 * Merges an incoming remote HLC with the local HLC using the canonical Kulkarni
 * receive transition. Always yields a timestamp strictly greater than both
 * `localHlc` (when non-null) and `remoteHlc`.
 */
export function receiveHlc(
  localHlc: HlcTimestamp | null,
  remoteHlc: HlcTimestamp,
  nowMs: number,
  deviceShort8: string,
): HlcTimestamp {
  assertValidDeviceShort(deviceShort8);
  const physicalMs = clampWallMs(nowMs);
  const remote = parseHlc(remoteHlc);

  if (localHlc === null) {
    let nextMs = Math.max(physicalMs, remote.ms);
    let nextCounter = nextMs === remote.ms ? remote.counter + 1 : 0;
    if (nextCounter > MAX_HLC_COUNTER) {
      nextMs = clampWallMs(nextMs + 1);
      nextCounter = 0;
    }
    return formatHlc({ ms: nextMs, counter: nextCounter, node: deviceShort8 });
  }

  const local = parseHlc(localHlc);
  let nextMs = Math.max(physicalMs, local.ms, remote.ms);
  let nextCounter: number;
  if (nextMs === local.ms && nextMs === remote.ms) {
    nextCounter = Math.max(local.counter, remote.counter) + 1;
  } else if (nextMs === local.ms) {
    nextCounter = local.counter + 1;
  } else if (nextMs === remote.ms) {
    nextCounter = remote.counter + 1;
  } else {
    nextCounter = 0;
  }

  if (nextCounter > MAX_HLC_COUNTER) {
    nextMs = clampWallMs(nextMs + 1);
    nextCounter = 0;
  }
  return formatHlc({ ms: nextMs, counter: nextCounter, node: deviceShort8 });
}

/**
 * Checks whether an HLC's physical wall-clock component stays within the allowed
 * future drift relative to `referenceNowMs` (typically server `Date.now()`).
 */
export function isHlcWithinDrift(
  hlc: HlcTimestamp,
  referenceNowMs: number,
  maxFutureDriftMs: number = MAX_CLOCK_DRIFT_FUTURE_MS,
): boolean {
  const parsed = tryParseHlc(hlc);
  if (!parsed) return false;
  return parsed.ms <= referenceNowMs + maxFutureDriftMs;
}

/**
 * Builds a deterministic clone ID when two offline devices finalize the same
 * `in_progress` mock exam attempt with divergent answer snapshots.
 */
export function buildConflictAttemptId(attemptId: string, deviceShort8: string): string {
  assertValidDeviceShort(deviceShort8);
  const suffix = `--conflict-${deviceShort8}`;
  const normalizedBase = attemptId.toLowerCase().replace(/[^a-z0-9:._-]/g, '-');
  const maxBaseLen = 200 - suffix.length;
  const trimmedBase = normalizedBase.slice(0, maxBaseLen) || 'att';
  return `${trimmedBase}${suffix}`;
}

// ---------------------------------------------------------------------------
// Error Codes
// ---------------------------------------------------------------------------

export const API_ERROR_CODES = [
  'UNAUTHORIZED',
  'FORBIDDEN',
  'CSRF_INVALID',
  'AUTH_NOT_CONFIGURED',
  'PREVIEW_NOT_ALLOWED',
  'INVALID_REQUEST',
  'PAYLOAD_TOO_LARGE',
  'RATE_LIMITED',
  'QUOTA_EXCEEDED',
  'CURSOR_EXPIRED',
  'CONFLICT',
  'NOT_FOUND',
  'METHOD_NOT_ALLOWED',
  'INTERNAL_ERROR',
] as const;

export type ApiErrorCode = (typeof API_ERROR_CODES)[number];
export const ApiErrorCodeSchema = z.enum(API_ERROR_CODES);

// ---------------------------------------------------------------------------
// Per-Entity Wire Payload Schemas (mirrors `src/core/schemas/backup.schema.ts`
// cleanly with additive optional sync metadata and zero browser dependencies)
// ---------------------------------------------------------------------------

export const SubjectDateRecordSchema = z
  .object({
    it3190: IsoDateSchema.nullable(),
    it3180: IsoDateSchema.nullable(),
    it3120: IsoDateSchema.nullable(),
    it3100: IsoDateSchema.nullable().optional(),
  })
  .strict();

export const SubjectMinutesRecordSchema = z
  .object({
    it3190: z.number().int().min(10).max(720),
    it3180: z.number().int().min(10).max(720),
    it3120: z.number().int().min(10).max(720),
    it3100: z.number().int().min(10).max(720).optional(),
  })
  .strict();

const SubjectFieldClockMapSchema = z
  .object({
    it3190: HlcTimestampSchema.optional(),
    it3180: HlcTimestampSchema.optional(),
    it3120: HlcTimestampSchema.optional(),
    it3100: HlcTimestampSchema.optional(),
  })
  .strict();

export const AppSettingsFieldClocksSchema = z
  .object({
    examDates: SubjectFieldClockMapSchema.default({}),
    dailyMinutes: SubjectFieldClockMapSchema.default({}),
  })
  .strict();

/**
 * `app_settings` (`PARTIAL_SYNC`): strictly carries shared study planning fields.
 * `.strict()` guarantees device-local fields (`theme`, `fontSize`, `compactMode`,
 * `lastVisitedRoute`, `lastSubjectId`, `schemaNoticeDismissed`) are rejected.
 */
export const SyncedAppSettingsPayloadSchema = z
  .object({
    id: z.literal('singleton'),
    examDates: SubjectDateRecordSchema,
    dailyMinutes: SubjectMinutesRecordSchema,
    fieldClocks: AppSettingsFieldClocksSchema.default({ examDates: {}, dailyMinutes: {} }),
    updatedAt: EpochMsSchema,
  })
  .strict();

/**
 * `question_progress` (`CLOUD_SYNC`): backward-compatible with v1.1.0
 * `QuestionProgressRecord` plus optional additive sync reconciliation fields.
 */
export const SyncedQuestionProgressPayloadSchema = z.object({
  id: EntityKeySchema,
  subjectId: SubjectIdSchema,
  questionId: StableIdSchema,
  attemptCount: NonNegIntSchema,
  correctCount: NonNegIntSchema,
  wrongCount: NonNegIntSchema,
  lastSelectedOptionIds: z.array(StableIdSchema).max(32),
  lastTextAnswer: z.string().max(MAX_TEXT_ANSWER_CHARS).optional(),
  lastSelfCheckOutcome: SelfCheckOutcomeSchema.optional(),
  lastVerdict: QuestionCheckVerdictSchema.optional(),
  lastVerificationStatus: VerificationStatusSchema.optional(),
  answerContractVersion: z.number().int().min(1),
  contentVersion: z.string().min(1).max(40),
  firstAttemptAt: EpochMsSchema,
  lastAttemptAt: EpochMsSchema,
  updatedAt: EpochMsSchema,
  // Optional additive sync metadata (legacy v1.1.0 records omit these)
  legacyAttemptCount: NonNegIntSchema.optional(),
  legacyCorrectCount: NonNegIntSchema.optional(),
  legacyWrongCount: NonNegIntSchema.optional(),
  recentAttemptIds: z.array(EntityKeySchema).max(MAX_RECENT_ATTEMPT_IDS).optional(),
});

/**
 * `practice_attempt` (`CLOUD_SYNC`): immutable append-only attempt event emitted on
 * practice check, original-exam check, lesson self-check, or mock finalization so
 * cross-device `question_progress` counters converge without double-counting or loss.
 */
export const PracticeAttemptSourceSchema = z.enum([
  'practice',
  'original_exam',
  'lesson_self_check',
  'mock_exam',
]);

export const SyncedPracticeAttemptPayloadSchema = z.object({
  attemptEventId: EntityKeySchema,
  subjectId: SubjectIdSchema,
  questionId: StableIdSchema,
  source: PracticeAttemptSourceSchema,
  examAttemptId: EntityKeySchema.optional(),
  originalExamId: StableIdSchema.optional(),
  selectedOptionIds: z.array(StableIdSchema).max(32),
  textAnswer: z.string().max(MAX_TEXT_ANSWER_CHARS).optional(),
  selfCheckOutcome: SelfCheckOutcomeSchema.optional(),
  selfCheckRubricIds: z.array(StableIdSchema).max(32).optional(),
  verdict: QuestionCheckVerdictSchema,
  verificationStatus: VerificationStatusSchema,
  countsAsOfficialCorrect: z.boolean(),
  countsAsOfficialWrong: z.boolean(),
  answerContractVersion: z.number().int().min(1),
  contentVersion: z.string().min(1).max(40),
  attemptedAt: EpochMsSchema,
  hlc: HlcTimestampSchema,
});

const ArchivedLegacyAnswerSchema = z.object({
  previousContractVersion: z.number().int().min(1),
  selectedOptionIds: z.array(z.string().max(120)).max(32),
  textAnswer: z.string().max(MAX_TEXT_ANSWER_CHARS).optional(),
  lastVerdict: QuestionCheckVerdictSchema.optional(),
  archivedAt: EpochMsSchema,
});

const PreviousCheckSnapshotSchema = z.object({
  selectedOptionIds: z.array(StableIdSchema).max(32),
  textAnswer: z.string().max(MAX_TEXT_ANSWER_CHARS).optional(),
  verdict: QuestionCheckVerdictSchema,
  message: z.string().max(2000),
  checkedAt: EpochMsSchema,
});

export const SyncedQuestionDraftPayloadSchema = z.object({
  id: EntityKeySchema,
  subjectId: SubjectIdSchema,
  questionId: StableIdSchema,
  selectedOptionIds: z.array(StableIdSchema).max(32),
  textAnswer: z.string().max(MAX_TEXT_ANSWER_CHARS).optional(),
  selfCheckOutcome: SelfCheckOutcomeSchema.optional(),
  selfCheckRubricIds: z.array(StableIdSchema).max(32).optional(),
  scratchpad: z.string().max(32_000),
  revealedHintLevel: z.union([z.literal(0), z.literal(1), z.literal(2), z.literal(3)]),
  collapsedHintLevels: z.array(z.union([z.literal(1), z.literal(2), z.literal(3)])).max(3),
  lastVerdict: QuestionCheckVerdictSchema.optional(),
  lastVerdictMessage: z.string().max(2000).optional(),
  previousCheck: PreviousCheckSnapshotSchema.optional(),
  answerContractVersion: z.number().int().min(1),
  contentVersion: z.string().min(1).max(40),
  legacyAnswers: z.array(ArchivedLegacyAnswerSchema).max(50).optional(),
  updatedAt: EpochMsSchema,
});

export const SyncedPracticeSessionPayloadSchema = z.object({
  sessionId: EntityKeySchema,
  subjectId: SubjectIdSchema,
  activeQuestionId: StableIdSchema.nullable(),
  questionIds: z.array(StableIdSchema).max(2500),
  filters: z
    .record(z.string().max(64), z.unknown())
    .refine((obj) => Object.keys(obj).length <= 40, 'filters may contain at most 40 keys'),
  scopeLabel: z.string().max(200).nullable().optional(),
  startedAt: EpochMsSchema,
  updatedAt: EpochMsSchema,
});

const ExamQuestionScoreSnapshotSchema = z.object({
  questionId: StableIdSchema,
  questionType: QuestionTypeSchema.optional(),
  selectedOptionIds: z.array(StableIdSchema).max(32),
  textAnswer: z.string().max(MAX_TEXT_ANSWER_CHARS).optional(),
  verificationStatus: VerificationStatusSchema,
  verdict: QuestionCheckVerdictSchema.or(z.literal('unanswered')),
  countedInOfficialScore: z.boolean(),
  countedInProvisionalScore: z.boolean(),
  answerContractVersion: z.number().int().min(1),
});

const ExamChapterBreakdownSchema = z.object({
  total: NonNegIntSchema,
  verifiedTotal: NonNegIntSchema,
  verifiedCorrect: NonNegIntSchema,
  provisionalTotal: NonNegIntSchema,
  provisionalMatch: NonNegIntSchema,
  ungradedTotal: NonNegIntSchema,
  blank: NonNegIntSchema,
});

const ExamScoreSnapshotSchema = z.object({
  totalQuestions: NonNegIntSchema,
  answeredCount: NonNegIntSchema,
  blankCount: NonNegIntSchema,
  verifiedTotal: NonNegIntSchema,
  verifiedCorrect: NonNegIntSchema,
  verifiedIncorrect: NonNegIntSchema,
  verifiedBlank: NonNegIntSchema,
  officialAccuracyPercent: z.number().min(0).max(100).nullable(),
  provisionalTotal: NonNegIntSchema,
  provisionalMatch: NonNegIntSchema,
  provisionalMismatch: NonNegIntSchema,
  provisionalBlank: NonNegIntSchema,
  provisionalAccuracyPercent: z.number().min(0).max(100).nullable(),
  conflictingCount: NonNegIntSchema,
  unverifiedCount: NonNegIntSchema,
  selfCheckCount: NonNegIntSchema.optional(),
  writtenAnsweredCount: NonNegIntSchema.optional(),
  elapsedSeconds: NonNegIntSchema,
  byChapter: z
    .record(z.string().max(120), ExamChapterBreakdownSchema)
    .refine((obj) => Object.keys(obj).length <= 64, 'byChapter may contain at most 64 chapters'),
  perQuestion: z
    .record(z.string().max(120), ExamQuestionScoreSnapshotSchema)
    .refine(
      (obj) => Object.keys(obj).length <= 500,
      'perQuestion may contain at most 500 questions',
    ),
});

export const ExamAttemptStatusSchema = z.enum(['in_progress', 'submitted', 'expired']);

/**
 * `exam_attempt` (`CLOUD_SYNC`): closed statuses (`submitted` | `expired`) are
 * strictly immutable once committed to the server (`snapshot` & `submittedAt` required).
 */
export const SyncedExamAttemptPayloadSchema = z
  .object({
    attemptId: EntityKeySchema,
    subjectId: SubjectIdSchema,
    revision: z.number().int().min(1),
    mistakesSynced: z.boolean(),
    mode: z.enum(['original_exam', 'blueprint', 'custom']),
    examId: StableIdSchema.nullable(),
    title: z.string().min(1).max(240),
    accessMode: z.enum(['strict_exam', 'open_reference']),
    status: ExamAttemptStatusSchema,
    includeProvisional: z.boolean(),
    durationMinutes: z.number().int().min(1).max(300),
    startedAt: EpochMsSchema,
    deadlineAt: EpochMsSchema,
    submittedAt: EpochMsSchema.optional(),
    questionOrder: z.array(StableIdSchema).max(500),
    activeQuestionId: StableIdSchema.nullable(),
    flaggedQuestionIds: z.array(StableIdSchema).max(500),
    answers: z
      .record(z.string().max(120), z.array(StableIdSchema).max(32))
      .refine((obj) => Object.keys(obj).length <= 500, 'answers may contain at most 500 entries'),
    textAnswers: z
      .record(z.string().max(120), z.string().max(MAX_TEXT_ANSWER_CHARS))
      .refine(
        (obj) => Object.keys(obj).length <= 500,
        'textAnswers may contain at most 500 entries',
      )
      .optional(),
    snapshot: ExamScoreSnapshotSchema.optional(),
    updatedAt: EpochMsSchema,
    // Optional additive metadata when cloning a double-offline divergent submission
    conflictOfAttemptId: EntityKeySchema.optional(),
    conflictDeviceShort: DeviceShortSchema.optional(),
  })
  .superRefine((attempt, ctx) => {
    if (isClosedExamAttemptStatus(attempt.status)) {
      if (attempt.submittedAt === undefined) {
        ctx.addIssue({
          code: 'custom',
          path: ['submittedAt'],
          message: 'Closed exam attempt must include submittedAt',
        });
      }
      if (attempt.snapshot === undefined) {
        ctx.addIssue({
          code: 'custom',
          path: ['snapshot'],
          message: 'Closed exam attempt must include frozen snapshot',
        });
      }
    }
  });

const MistakeHistoryEntrySchema = z.object({
  attemptKey: z.string().min(1).max(240),
  context: z.enum(['practice', 'mock_exam']),
  attemptId: z.string().max(200).optional(),
  selectedOptionIds: z.array(StableIdSchema).max(32),
  textAnswer: z.string().max(MAX_TEXT_ANSWER_CHARS).optional(),
  timestamp: EpochMsSchema,
});

export const SyncedMistakePayloadSchema = z.object({
  id: EntityKeySchema,
  subjectId: SubjectIdSchema,
  questionId: StableIdSchema,
  chapterId: StableIdSchema,
  topicId: StableIdSchema,
  wrongCount: z.number().int().min(1),
  lastWrongAt: EpochMsSchema,
  lastSelectedOptionIds: z.array(StableIdSchema).max(32),
  lastTextAnswer: z.string().max(MAX_TEXT_ANSWER_CHARS).optional(),
  history: z.array(MistakeHistoryEntrySchema).max(MAX_MISTAKE_HISTORY),
  reviewStatus: z.enum(['unresolved', 'reviewing', 'resolved']),
  personalNote: z.string().max(16_000),
  lastPracticedCorrectAt: EpochMsSchema.optional(),
  lastReattemptedAt: EpochMsSchema.optional(),
  selfMarkedResolvedAt: EpochMsSchema.optional(),
  updatedAt: EpochMsSchema,
  // Optional additive sync metadata for causal reconciliation
  legacyWrongBaseline: NonNegIntSchema.optional(),
  statusHlc: HlcTimestampSchema.optional(),
  noteHlc: HlcTimestampSchema.optional(),
});

export const SyncedBookmarkPayloadSchema = z.object({
  id: EntityKeySchema,
  subjectId: SubjectIdSchema,
  questionId: StableIdSchema,
  chapterId: StableIdSchema,
  note: z.string().max(16_000),
  createdAt: EpochMsSchema,
  updatedAt: EpochMsSchema,
});

export const SyncedLessonProgressPayloadSchema = z.object({
  id: EntityKeySchema,
  subjectId: SubjectIdSchema,
  lessonId: StableIdSchema,
  openedAt: EpochMsSchema,
  lastViewedAt: EpochMsSchema,
  completedAt: EpochMsSchema.optional(),
  scrollPosition: z.number().nonnegative().max(1_000_000).optional(),
  updatedAt: EpochMsSchema,
  // Causal HLC specifically tracking explicit check/uncheck toggles (`completedAt` set vs cleared)
  completionStateHlc: HlcTimestampSchema.optional(),
});

export const FlashcardRatingSchema = z.enum(['again', 'hard', 'good', 'easy']);

export const FlashcardReviewLogEntrySchema = z.object({
  reviewId: EntityKeySchema,
  rating: FlashcardRatingSchema,
  reviewedAt: EpochMsSchema,
  hlc: HlcTimestampSchema,
});

export const FlashcardLegacyReviewBaselineSchema = z.object({
  reviewCount: NonNegIntSchema,
  againCount: NonNegIntSchema,
});

export const SyncedFlashcardProgressPayloadSchema = z.object({
  id: EntityKeySchema,
  subjectId: SubjectIdSchema,
  flashcardId: StableIdSchema,
  chapterId: StableIdSchema,
  reviewCount: NonNegIntSchema,
  againCount: NonNegIntSchema,
  streak: NonNegIntSchema,
  easeFactor: z.number().min(1.3).max(3.5),
  intervalDays: z.number().nonnegative().max(3650),
  lastRating: FlashcardRatingSchema.optional(),
  lastReviewedAt: EpochMsSchema.optional(),
  nextDueAt: EpochMsSchema,
  updatedAt: EpochMsSchema,
  // Optional additive replay log for deterministic concurrent SM-2 merging
  reviewLog: z.array(FlashcardReviewLogEntrySchema).max(MAX_FLASHCARD_REVIEW_LOG).optional(),
  legacyReviewBaseline: FlashcardLegacyReviewBaselineSchema.optional(),
});

export const SyncedRoadmapPlanPayloadSchema = z.object({
  id: EntityKeySchema,
  subjectId: SubjectIdSchema,
  startDate: IsoDateSchema,
  targetExamDate: IsoDateSchema.nullable(),
  dailyMinutes: z.number().int().min(10).max(720),
  completedTaskIds: z.array(z.string().min(1).max(160)).max(1000),
  updatedAt: EpochMsSchema,
  // Optional causal metadata preventing resurrection of unchecked roadmap tasks
  completedTaskClocks: CausalClockMapSchema.optional(),
  removedTaskIds: CausalClockMapSchema.optional(),
  scheduleHlc: HlcTimestampSchema.optional(),
});

const ReadingPageBookmarkSchema = z.object({
  page: z.number().int().min(1).max(10_000),
  label: z.string().trim().min(1).max(160),
  createdAt: EpochMsSchema,
});

/**
 * `reading_progress` (`PARTIAL_SYNC`): strictly rejects custom local PDF rows
 * (`isCustomPdf` must be `false`) and forbids device-local `zoomPercent` via `.strict()`.
 */
export const SyncedReadingProgressPayloadSchema = z
  .object({
    id: EntityKeySchema,
    subjectId: SubjectIdSchema,
    materialId: z.string().min(1).max(120),
    isCustomPdf: z.literal(false),
    lastPage: z.number().int().min(1).max(10_000),
    totalPages: z.number().int().positive().max(10_000).nullable().optional(),
    pageBookmarks: z.array(ReadingPageBookmarkSchema).max(MAX_PAGE_BOOKMARKS),
    updatedAt: EpochMsSchema,
    // Optional causal metadata preventing resurrection of removed page bookmarks
    pageBookmarkClocks: CausalClockMapSchema.optional(),
    removedPageBookmarkKeys: CausalClockMapSchema.optional(),
  })
  .strict();

export const IssueReportCategorySchema = z.enum([
  'WRONG_ANSWER',
  'AMBIGUOUS_STEM',
  'KATEX_OR_TYPO',
  'MISSING_OR_BROKEN_FIGURE',
  'WRONG_SOURCE_PAGE',
  'OTHER',
]);

export const SyncedIssueReportPayloadSchema = z.object({
  reportId: EntityKeySchema,
  subjectId: SubjectIdSchema,
  questionId: StableIdSchema.nullable(),
  lessonId: StableIdSchema.nullable().optional(),
  materialId: z.string().max(120).nullable().optional(),
  category: IssueReportCategorySchema,
  description: z.string().trim().min(1).max(2000),
  suggestedFix: z.string().trim().max(1000).optional(),
  status: z.enum(['open', 'exported', 'resolved']),
  createdAt: EpochMsSchema,
  updatedAt: EpochMsSchema,
});

export const SYNC_ENTITY_PAYLOAD_SCHEMAS = {
  app_settings: SyncedAppSettingsPayloadSchema,
  question_progress: SyncedQuestionProgressPayloadSchema,
  practice_attempt: SyncedPracticeAttemptPayloadSchema,
  question_draft: SyncedQuestionDraftPayloadSchema,
  practice_session: SyncedPracticeSessionPayloadSchema,
  exam_attempt: SyncedExamAttemptPayloadSchema,
  mistake: SyncedMistakePayloadSchema,
  bookmark: SyncedBookmarkPayloadSchema,
  lesson_progress: SyncedLessonProgressPayloadSchema,
  flashcard_progress: SyncedFlashcardProgressPayloadSchema,
  roadmap_plan: SyncedRoadmapPlanPayloadSchema,
  reading_progress: SyncedReadingProgressPayloadSchema,
  issue_report: SyncedIssueReportPayloadSchema,
} as const;

export type SyncEntityPayloadMap = {
  app_settings: z.infer<typeof SyncedAppSettingsPayloadSchema>;
  question_progress: z.infer<typeof SyncedQuestionProgressPayloadSchema>;
  practice_attempt: z.infer<typeof SyncedPracticeAttemptPayloadSchema>;
  question_draft: z.infer<typeof SyncedQuestionDraftPayloadSchema>;
  practice_session: z.infer<typeof SyncedPracticeSessionPayloadSchema>;
  exam_attempt: z.infer<typeof SyncedExamAttemptPayloadSchema>;
  mistake: z.infer<typeof SyncedMistakePayloadSchema>;
  bookmark: z.infer<typeof SyncedBookmarkPayloadSchema>;
  lesson_progress: z.infer<typeof SyncedLessonProgressPayloadSchema>;
  flashcard_progress: z.infer<typeof SyncedFlashcardProgressPayloadSchema>;
  roadmap_plan: z.infer<typeof SyncedRoadmapPlanPayloadSchema>;
  reading_progress: z.infer<typeof SyncedReadingProgressPayloadSchema>;
  issue_report: z.infer<typeof SyncedIssueReportPayloadSchema>;
};

export type SyncedAppSettingsPayload = SyncEntityPayloadMap['app_settings'];
export type SyncedQuestionProgressPayload = SyncEntityPayloadMap['question_progress'];
export type SyncedPracticeAttemptPayload = SyncEntityPayloadMap['practice_attempt'];
export type SyncedQuestionDraftPayload = SyncEntityPayloadMap['question_draft'];
export type SyncedPracticeSessionPayload = SyncEntityPayloadMap['practice_session'];
export type SyncedExamAttemptPayload = SyncEntityPayloadMap['exam_attempt'];
export type SyncedMistakePayload = SyncEntityPayloadMap['mistake'];
export type SyncedBookmarkPayload = SyncEntityPayloadMap['bookmark'];
export type SyncedLessonProgressPayload = SyncEntityPayloadMap['lesson_progress'];
export type SyncedFlashcardProgressPayload = SyncEntityPayloadMap['flashcard_progress'];
export type SyncedRoadmapPlanPayload = SyncEntityPayloadMap['roadmap_plan'];
export type SyncedReadingProgressPayload = SyncEntityPayloadMap['reading_progress'];
export type SyncedIssueReportPayload = SyncEntityPayloadMap['issue_report'];
export type FlashcardReviewLogEntry = z.infer<typeof FlashcardReviewLogEntrySchema>;
export type AppSettingsFieldClocks = z.infer<typeof AppSettingsFieldClocksSchema>;

// ---------------------------------------------------------------------------
// Payload Size & Validation Helpers
// ---------------------------------------------------------------------------

const utf8Encoder = new TextEncoder();

/**
 * Measures UTF-8 byte length with an optional fast-fail bound (every UTF-16 code
 * unit encodes to at least 1 UTF-8 byte).
 */
export function measureUtf8Bytes(raw: string, fastFailLimitBytes?: number): number {
  if (fastFailLimitBytes !== undefined && raw.length > fastFailLimitBytes) {
    return raw.length;
  }
  return utf8Encoder.encode(raw).byteLength;
}

export type SyncPayloadValidationResult<T extends SyncEntityType = SyncEntityType> =
  | {
      readonly success: true;
      readonly data: SyncEntityPayloadMap[T];
      readonly byteLength: number;
    }
  | {
      readonly success: false;
      readonly errorCode: 'INVALID_REQUEST' | 'PAYLOAD_TOO_LARGE';
      readonly issues: readonly string[];
      readonly byteLength?: number;
    };

/**
 * Extracts the canonical primary key field from an entity payload object.
 */
export function extractPayloadEntityKey(
  entityType: SyncEntityType,
  payload: Readonly<Record<string, unknown>>,
): string | null {
  let raw: unknown;
  switch (entityType) {
    case 'practice_attempt':
      raw = payload.attemptEventId;
      break;
    case 'practice_session':
      raw = payload.sessionId;
      break;
    case 'exam_attempt':
      raw = payload.attemptId;
      break;
    case 'issue_report':
      raw = payload.reportId;
      break;
    default:
      raw = payload.id;
      break;
  }
  return typeof raw === 'string' ? raw : null;
}

/**
 * Validates that a candidate entity payload fits within `MAX_SINGLE_RECORD_BYTES`
 * (256 KiB UTF-8 JSON) and conforms strictly to its per-entity Zod v4 schema.
 */
export function validateSyncPayloadForEntity<T extends SyncEntityType>(
  entityType: T,
  payload: unknown,
  maxBytes: number = MAX_SINGLE_RECORD_BYTES,
): SyncPayloadValidationResult<T> {
  if (!payload || typeof payload !== 'object' || Array.isArray(payload)) {
    return {
      success: false,
      errorCode: 'INVALID_REQUEST',
      issues: ['payload must be a plain JSON object'],
    };
  }

  let serialized: string;
  try {
    serialized = JSON.stringify(payload);
  } catch {
    return {
      success: false,
      errorCode: 'INVALID_REQUEST',
      issues: ['payload is not JSON-serializable'],
    };
  }

  const byteLength = measureUtf8Bytes(serialized, maxBytes);
  if (byteLength > maxBytes) {
    return {
      success: false,
      errorCode: 'PAYLOAD_TOO_LARGE',
      issues: [`payload exceeds maximum size of ${maxBytes} bytes (${byteLength} bytes)`],
      byteLength,
    };
  }

  const schema = SYNC_ENTITY_PAYLOAD_SCHEMAS[entityType];
  const parsed = schema.safeParse(payload);
  if (!parsed.success) {
    const issues = parsed.error.issues.slice(0, 25).map((issue) => {
      const path = issue.path.length > 0 ? issue.path.join('.') : 'payload';
      return `${path}: ${issue.message}`;
    });
    return {
      success: false,
      errorCode: 'INVALID_REQUEST',
      issues,
      byteLength,
    };
  }

  return {
    success: true,
    data: parsed.data as SyncEntityPayloadMap[T],
    byteLength,
  };
}

/**
 * Projects a full local `AppSettingsRecord` into the strictly shared wire payload,
 * stripping all device-local presentation and navigation preferences.
 */
export function projectAppSettingsForSync(input: {
  readonly examDates: Partial<Record<SubjectId, string | null>> & {
    readonly it3190: string | null;
    readonly it3180: string | null;
    readonly it3120: string | null;
  };
  readonly dailyMinutes: Partial<Record<SubjectId, number>> & {
    readonly it3190: number;
    readonly it3180: number;
    readonly it3120: number;
  };
  readonly fieldClocks?: AppSettingsFieldClocks;
  readonly updatedAt: number;
}): SyncedAppSettingsPayload {
  const examDatesClocks: Partial<Record<SubjectId, HlcTimestamp>> = {};
  const dailyMinutesClocks: Partial<Record<SubjectId, HlcTimestamp>> = {};
  for (const subjectId of SUBJECT_IDS) {
    const dc = input.fieldClocks?.examDates?.[subjectId];
    if (dc !== undefined) examDatesClocks[subjectId] = dc;
    const mc = input.fieldClocks?.dailyMinutes?.[subjectId];
    if (mc !== undefined) dailyMinutesClocks[subjectId] = mc;
  }

  return {
    id: 'singleton',
    examDates: {
      it3190: input.examDates.it3190,
      it3180: input.examDates.it3180,
      it3120: input.examDates.it3120,
      ...(input.examDates.it3100 !== undefined ? { it3100: input.examDates.it3100 } : {}),
    },
    dailyMinutes: {
      it3190: input.dailyMinutes.it3190,
      it3180: input.dailyMinutes.it3180,
      it3120: input.dailyMinutes.it3120,
      ...(input.dailyMinutes.it3100 !== undefined ? { it3100: input.dailyMinutes.it3100 } : {}),
    },
    fieldClocks: {
      examDates: examDatesClocks,
      dailyMinutes: dailyMinutesClocks,
    },
    updatedAt: input.updatedAt,
  };
}

export interface SyncClientCapabilities {
  readonly isLegacyV12: boolean;
  readonly supportsIt3100: boolean;
  readonly supportsAnswersV2: boolean;
  readonly supportedSubjects: ReadonlySet<string>;
}

/**
 * Parses the additive `X-Exam-Studio-Sync-Caps` header sent by v1.3+ clients.
 * Clients omitting the header are treated as legacy v1.2 clients (3-subject scope).
 */
export function parseSyncClientCapabilities(
  headerValue: string | null | undefined,
): SyncClientCapabilities {
  if (!headerValue || headerValue.trim().length === 0) {
    return {
      isLegacyV12: true,
      supportsIt3100: false,
      supportsAnswersV2: false,
      supportedSubjects: new Set<string>(LEGACY_V12_SUBJECT_IDS),
    };
  }

  const subjects = new Set<string>(LEGACY_V12_SUBJECT_IDS);
  let supportsAnswersV2 = false;

  for (const rawPart of headerValue.split(';')) {
    const part = rawPart.trim();
    if (!part) continue;
    const eqIdx = part.indexOf('=');
    if (eqIdx <= 0) continue;
    const key = part.slice(0, eqIdx).trim().toLowerCase();
    const val = part.slice(eqIdx + 1).trim().toLowerCase();
    if (key === 'subjects') {
      for (const token of val.split(',')) {
        const s = token.trim();
        if (isSubjectId(s)) {
          subjects.add(s);
        }
      }
    } else if (key === 'answers' && (val === 'v2' || val === '2')) {
      supportsAnswersV2 = true;
    }
  }

  const supportsIt3100 = subjects.has('it3100');
  return {
    isLegacyV12: !supportsIt3100,
    supportsIt3100,
    supportsAnswersV2,
    supportedSubjects: subjects,
  };
}

/**
 * Projects a v1.3 `app_settings` wire payload down to the strict 3-subject v1.2
 * shape so un-reloaded v1.2 browser tabs never fail `.strict()` Zod validation.
 */
export function projectAppSettingsForLegacyV12(
  payload: Readonly<Record<string, unknown>>,
): Record<string, unknown> {
  const examDates =
    payload.examDates && typeof payload.examDates === 'object'
      ? (payload.examDates as Record<string, unknown>)
      : {};
  const dailyMinutes =
    payload.dailyMinutes && typeof payload.dailyMinutes === 'object'
      ? (payload.dailyMinutes as Record<string, unknown>)
      : {};
  const rawClocks =
    payload.fieldClocks && typeof payload.fieldClocks === 'object'
      ? (payload.fieldClocks as Record<string, unknown>)
      : {};
  const rawDateClocks =
    rawClocks.examDates && typeof rawClocks.examDates === 'object'
      ? (rawClocks.examDates as Record<string, unknown>)
      : {};
  const rawMinClocks =
    rawClocks.dailyMinutes && typeof rawClocks.dailyMinutes === 'object'
      ? (rawClocks.dailyMinutes as Record<string, unknown>)
      : {};

  const legacyDateClocks: Record<string, unknown> = {};
  const legacyMinClocks: Record<string, unknown> = {};
  for (const sid of LEGACY_V12_SUBJECT_IDS) {
    if (rawDateClocks[sid] !== undefined) legacyDateClocks[sid] = rawDateClocks[sid];
    if (rawMinClocks[sid] !== undefined) legacyMinClocks[sid] = rawMinClocks[sid];
  }

  return {
    id: 'singleton',
    examDates: {
      it3190: examDates.it3190 ?? null,
      it3180: examDates.it3180 ?? null,
      it3120: examDates.it3120 ?? null,
    },
    dailyMinutes: {
      it3190: dailyMinutes.it3190 ?? 60,
      it3180: dailyMinutes.it3180 ?? 60,
      it3120: dailyMinutes.it3120 ?? 60,
    },
    fieldClocks: {
      examDates: legacyDateClocks,
      dailyMinutes: legacyMinClocks,
    },
    updatedAt: payload.updatedAt,
  };
}

/**
 * When a legacy v1.2 client pushes an `app_settings` upsert that omits `it3100`
 * keys/clocks, preserves existing D1 `it3100` values and clocks so v1.2 clients
 * can never silently wipe IT3100 study planning data.
 */
export function preserveNonLegacyAppSettingsFields(
  incoming: Readonly<Record<string, unknown>>,
  existing: Readonly<Record<string, unknown>> | null,
): Record<string, unknown> {
  if (!existing) return { ...incoming };

  const inDates =
    incoming.examDates && typeof incoming.examDates === 'object'
      ? { ...(incoming.examDates as Record<string, unknown>) }
      : {};
  const exDates =
    existing.examDates && typeof existing.examDates === 'object'
      ? (existing.examDates as Record<string, unknown>)
      : {};

  const inMins =
    incoming.dailyMinutes && typeof incoming.dailyMinutes === 'object'
      ? { ...(incoming.dailyMinutes as Record<string, unknown>) }
      : {};
  const exMins =
    existing.dailyMinutes && typeof existing.dailyMinutes === 'object'
      ? (existing.dailyMinutes as Record<string, unknown>)
      : {};

  const inClocks =
    incoming.fieldClocks && typeof incoming.fieldClocks === 'object'
      ? (incoming.fieldClocks as Record<string, unknown>)
      : {};
  const exClocks =
    existing.fieldClocks && typeof existing.fieldClocks === 'object'
      ? (existing.fieldClocks as Record<string, unknown>)
      : {};

  const inDateClocks =
    inClocks.examDates && typeof inClocks.examDates === 'object'
      ? { ...(inClocks.examDates as Record<string, unknown>) }
      : {};
  const exDateClocks =
    exClocks.examDates && typeof exClocks.examDates === 'object'
      ? (exClocks.examDates as Record<string, unknown>)
      : {};

  const inMinClocks =
    inClocks.dailyMinutes && typeof inClocks.dailyMinutes === 'object'
      ? { ...(inClocks.dailyMinutes as Record<string, unknown>) }
      : {};
  const exMinClocks =
    exClocks.dailyMinutes && typeof exClocks.dailyMinutes === 'object'
      ? (exClocks.dailyMinutes as Record<string, unknown>)
      : {};

  for (const sid of SUBJECT_IDS) {
    if (isLegacyV12SubjectId(sid)) continue;
    if (inDates[sid] === undefined && exDates[sid] !== undefined) {
      inDates[sid] = exDates[sid];
    }
    if (inMins[sid] === undefined && exMins[sid] !== undefined) {
      inMins[sid] = exMins[sid];
    }
    if (inDateClocks[sid] === undefined && exDateClocks[sid] !== undefined) {
      inDateClocks[sid] = exDateClocks[sid];
    }
    if (inMinClocks[sid] === undefined && exMinClocks[sid] !== undefined) {
      inMinClocks[sid] = exMinClocks[sid];
    }
  }

  return {
    ...incoming,
    examDates: inDates,
    dailyMinutes: inMins,
    fieldClocks: {
      examDates: inDateClocks,
      dailyMinutes: inMinClocks,
    },
  };
}

/**
 * Projects a local `ReadingProgressRecord` into the wire payload.
 * Returns `null` when `isCustomPdf` is `true` so local-only PDF progress never syncs.
 */
export function projectReadingProgressForSync(input: {
  readonly id: string;
  readonly subjectId: SubjectId;
  readonly materialId: string;
  readonly isCustomPdf: boolean;
  readonly lastPage: number;
  readonly totalPages?: number | null;
  readonly pageBookmarks: SyncedReadingProgressPayload['pageBookmarks'];
  readonly updatedAt: number;
  readonly pageBookmarkClocks?: Record<string, HlcTimestamp>;
  readonly removedPageBookmarkKeys?: Record<string, HlcTimestamp>;
}): SyncedReadingProgressPayload | null {
  if (input.isCustomPdf) {
    return null;
  }
  return {
    id: input.id,
    subjectId: input.subjectId,
    materialId: input.materialId,
    isCustomPdf: false,
    lastPage: input.lastPage,
    ...(input.totalPages !== undefined ? { totalPages: input.totalPages } : {}),
    pageBookmarks: input.pageBookmarks.map((bm) => ({
      page: bm.page,
      label: bm.label,
      createdAt: bm.createdAt,
    })),
    updatedAt: input.updatedAt,
    ...(input.pageBookmarkClocks ? { pageBookmarkClocks: { ...input.pageBookmarkClocks } } : {}),
    ...(input.removedPageBookmarkKeys
      ? { removedPageBookmarkKeys: { ...input.removedPageBookmarkKeys } }
      : {}),
  };
}

// ---------------------------------------------------------------------------
// Sync & Auth API Envelope Schemas
// ---------------------------------------------------------------------------

export const SyncOpSchema = z.enum(['upsert', 'delete']);
export type SyncOp = z.infer<typeof SyncOpSchema>;

export const SyncServerRecordSchema = z.object({
  entityType: SyncEntityTypeSchema,
  entityKey: EntityKeySchema,
  subjectId: NullableSubjectIdSchema,
  deleted: z.boolean(),
  payload: z.record(z.string(), z.unknown()).nullable(),
  serverRev: NonNegIntSchema,
  hlc: HlcTimestampSchema,
  schemaVersion: z.number().int().min(1),
  updatedByDeviceId: DeviceIdSchema,
  updatedAtMs: EpochMsSchema,
});

export type SyncServerRecord = z.infer<typeof SyncServerRecordSchema>;

export const SyncMutationInputSchema = z
  .object({
    idempotencyKey: IdempotencyKeySchema,
    entityType: SyncEntityTypeSchema,
    entityKey: EntityKeySchema,
    subjectId: NullableSubjectIdSchema,
    op: SyncOpSchema,
    baseServerRev: NonNegIntSchema,
    hlc: HlcTimestampSchema,
    schemaVersion: z.number().int().min(1).max(10).default(SYNC_PROTOCOL_VERSION),
    payload: z.record(z.string(), z.unknown()).nullable(),
  })
  .superRefine((mutation, ctx) => {
    if (mutation.entityType === 'app_settings') {
      if (mutation.subjectId !== null) {
        ctx.addIssue({
          code: 'custom',
          path: ['subjectId'],
          message: 'app_settings must use subjectId = null',
        });
      }
      if (mutation.entityKey !== 'singleton') {
        ctx.addIssue({
          code: 'custom',
          path: ['entityKey'],
          message: 'app_settings must use entityKey = "singleton"',
        });
      }
      if (mutation.op === 'delete') {
        ctx.addIssue({
          code: 'custom',
          path: ['op'],
          message: 'app_settings singleton cannot be deleted; upsert reset values instead',
        });
      }
    } else if (mutation.subjectId === null) {
      ctx.addIssue({
        code: 'custom',
        path: ['subjectId'],
        message: `${mutation.entityType} requires a non-null subjectId`,
      });
    }

    if (mutation.op === 'delete') {
      if (mutation.payload !== null) {
        ctx.addIssue({
          code: 'custom',
          path: ['payload'],
          message: 'delete mutations must pass payload = null',
        });
      }
      return;
    }

    if (mutation.payload === null) {
      ctx.addIssue({
        code: 'custom',
        path: ['payload'],
        message: 'upsert mutations must include a JSON object payload',
      });
      return;
    }

    const payloadKey = extractPayloadEntityKey(mutation.entityType, mutation.payload);
    if (payloadKey !== mutation.entityKey) {
      ctx.addIssue({
        code: 'custom',
        path: ['entityKey'],
        message: `entityKey ("${mutation.entityKey}") must match payload primary key ("${String(payloadKey)}")`,
      });
    }

    if (mutation.entityType !== 'app_settings' && mutation.payload.subjectId !== mutation.subjectId) {
      ctx.addIssue({
        code: 'custom',
        path: ['subjectId'],
        message: 'Envelope subjectId must match payload subjectId',
      });
    }

    const validation = validateSyncPayloadForEntity(mutation.entityType, mutation.payload);
    if (!validation.success) {
      for (const issue of validation.issues.slice(0, 10)) {
        ctx.addIssue({
          code: 'custom',
          path: ['payload'],
          message: issue,
        });
      }
    }
  });

export type SyncMutationInput = z.infer<typeof SyncMutationInputSchema>;

export const SyncMutationStatusSchema = z.enum(['applied', 'duplicate', 'conflict', 'rejected']);
export type SyncMutationStatus = z.infer<typeof SyncMutationStatusSchema>;

export const SyncMutationResultSchema = z.object({
  idempotencyKey: IdempotencyKeySchema,
  entityType: SyncEntityTypeSchema,
  entityKey: EntityKeySchema,
  status: SyncMutationStatusSchema,
  serverRev: NonNegIntSchema.optional(),
  serverRecord: SyncServerRecordSchema.optional(),
  errorCode: ApiErrorCodeSchema.optional(),
  message: z.string().max(500).optional(),
});

export type SyncMutationResult = z.infer<typeof SyncMutationResultSchema>;

export const SyncPushRequestSchema = z.object({
  protocolVersion: z.literal(SYNC_PROTOCOL_VERSION),
  deviceId: DeviceIdSchema,
  clientTimeMs: EpochMsSchema,
  mutations: z.array(SyncMutationInputSchema).min(1).max(MAX_PUSH_BATCH_SIZE),
});

export type SyncPushRequest = z.infer<typeof SyncPushRequestSchema>;

export const SyncPushResponseSchema = z.object({
  protocolVersion: z.literal(SYNC_PROTOCOL_VERSION),
  serverTimeMs: EpochMsSchema,
  currentRev: NonNegIntSchema,
  minValidRev: NonNegIntSchema,
  results: z.array(SyncMutationResultSchema),
});

export type SyncPushResponse = z.infer<typeof SyncPushResponseSchema>;

export const SyncPullQuerySchema = z.object({
  cursor: z.coerce.number().int().nonnegative().max(Number.MAX_SAFE_INTEGER),
  limit: z.coerce.number().int().min(1).max(MAX_PULL_PAGE_LIMIT).default(DEFAULT_PULL_PAGE_LIMIT),
});

export type SyncPullQuery = z.infer<typeof SyncPullQuerySchema>;

export const SyncPullResponseSchema = z.object({
  protocolVersion: z.literal(SYNC_PROTOCOL_VERSION),
  serverTimeMs: EpochMsSchema,
  currentRev: NonNegIntSchema,
  minValidRev: NonNegIntSchema,
  nextCursor: NonNegIntSchema,
  hasMore: z.boolean(),
  records: z.array(SyncServerRecordSchema),
});

export type SyncPullResponse = z.infer<typeof SyncPullResponseSchema>;

export const SyncBootstrapQuerySchema = z.object({
  cursor: z.string().min(1).max(320).optional(),
  snapshotRev: z.coerce.number().int().nonnegative().max(Number.MAX_SAFE_INTEGER).optional(),
  limit: z.coerce.number().int().min(1).max(MAX_PULL_PAGE_LIMIT).default(DEFAULT_PULL_PAGE_LIMIT),
  includeTombstones: z
    .enum(['0', '1', 'true', 'false'])
    .optional()
    .transform((v) => v === '1' || v === 'true'),
});

export type SyncBootstrapQuery = z.infer<typeof SyncBootstrapQuerySchema>;

export const SyncBootstrapResponseSchema = z.object({
  protocolVersion: z.literal(SYNC_PROTOCOL_VERSION),
  serverTimeMs: EpochMsSchema,
  snapshotRev: NonNegIntSchema,
  currentRev: NonNegIntSchema,
  minValidRev: NonNegIntSchema,
  nextCursor: z.string().max(320).nullable(),
  hasMore: z.boolean(),
  totalActiveRecords: NonNegIntSchema.optional(),
  records: z.array(SyncServerRecordSchema),
});

export type SyncBootstrapResponse = z.infer<typeof SyncBootstrapResponseSchema>;

// ---------------------------------------------------------------------------
// Auth, Account & Health Schemas
// ---------------------------------------------------------------------------

export const AuthUserProfileSchema = z.object({
  userId: z.string().min(1).max(128),
  email: z.email().max(320),
  emailVerified: z.boolean(),
  displayName: z.string().max(200).nullable(),
  avatarUrl: z.url().max(2048).nullable(),
  createdAtMs: EpochMsSchema,
});

export type AuthUserProfile = z.infer<typeof AuthUserProfileSchema>;

const AuthSessionUnauthenticatedSchema = z.object({
  authenticated: z.literal(false),
  authConfigured: z.boolean(),
  appEnv: AppEnvSchema,
  protocolVersion: z.literal(SYNC_PROTOCOL_VERSION),
  serverTimeMs: EpochMsSchema,
  user: z.null(),
});

const AuthSessionAuthenticatedSchema = z.object({
  authenticated: z.literal(true),
  authConfigured: z.literal(true),
  appEnv: AppEnvSchema,
  protocolVersion: z.literal(SYNC_PROTOCOL_VERSION),
  serverTimeMs: EpochMsSchema,
  user: AuthUserProfileSchema,
  session: z.object({
    expiresAtMs: EpochMsSchema,
    idleExpiresAtMs: EpochMsSchema,
    createdAtMs: EpochMsSchema,
    deviceId: DeviceIdSchema.nullable(),
  }),
  sync: z.object({
    currentRev: NonNegIntSchema,
    minValidRev: NonNegIntSchema,
    tombstoneRetentionDays: z.number().int().min(1).max(3650),
  }),
});

export const AuthSessionResponseSchema = z.discriminatedUnion('authenticated', [
  AuthSessionUnauthenticatedSchema,
  AuthSessionAuthenticatedSchema,
]);

export type AuthSessionResponse = z.infer<typeof AuthSessionResponseSchema>;

export const AuthLogoutResponseSchema = z.object({
  loggedOut: z.literal(true),
  serverTimeMs: EpochMsSchema,
});

export type AuthLogoutResponse = z.infer<typeof AuthLogoutResponseSchema>;

export const SyncedDeviceSummarySchema = z.object({
  deviceId: DeviceIdSchema,
  label: z.string().max(120).nullable(),
  firstSeenAtMs: EpochMsSchema,
  lastSeenAtMs: EpochMsSchema,
});

export type SyncedDeviceSummary = z.infer<typeof SyncedDeviceSummarySchema>;

export const ACCOUNT_EXPORT_FORMAT_ID = 'exam-studio-cloud-export' as const;

export const AccountExportResponseSchema = z.object({
  format: z.literal(ACCOUNT_EXPORT_FORMAT_ID),
  protocolVersion: z.literal(SYNC_PROTOCOL_VERSION),
  appVersion: z.string().min(1).max(40),
  exportedAt: IsoDateTimeSchema,
  currentRev: NonNegIntSchema,
  user: AuthUserProfileSchema,
  devices: z.array(SyncedDeviceSummarySchema),
  records: z.array(SyncServerRecordSchema),
  tombstoneCount: NonNegIntSchema,
});

export type AccountExportResponse = z.infer<typeof AccountExportResponseSchema>;

export const ACCOUNT_DELETE_CONFIRMATION = 'DELETE_MY_CLOUD_DATA' as const;

export const AccountDeleteRequestSchema = z.object({
  confirmation: z.literal(ACCOUNT_DELETE_CONFIRMATION),
});

export type AccountDeleteRequest = z.infer<typeof AccountDeleteRequestSchema>;

export const AccountDeleteResponseSchema = z.object({
  deleted: z.literal(true),
  deletedAtMs: EpochMsSchema,
  deletedRecords: NonNegIntSchema,
  revokedSessions: NonNegIntSchema,
});

export type AccountDeleteResponse = z.infer<typeof AccountDeleteResponseSchema>;

export const HealthResponseSchema = z.object({
  status: z.enum(['ok', 'degraded']),
  appVersion: z.string().min(1).max(40),
  protocolVersion: z.literal(SYNC_PROTOCOL_VERSION),
  appEnv: AppEnvSchema,
  serverTimeMs: EpochMsSchema,
  dbConnected: z.boolean(),
  authConfigured: z.boolean(),
});

export type HealthResponse = z.infer<typeof HealthResponseSchema>;

export const ApiErrorResponseSchema = z.object({
  error: z.object({
    code: ApiErrorCodeSchema,
    message: z.string().min(1).max(500),
    details: z.array(z.string().max(300)).max(25).optional(),
    retryAfterSeconds: z.number().int().positive().optional(),
    minValidRev: NonNegIntSchema.optional(),
    requestId: z.string().max(64).optional(),
  }),
});

export type ApiErrorResponse = z.infer<typeof ApiErrorResponseSchema>;
