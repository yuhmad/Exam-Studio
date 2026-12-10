import {
  createDefaultDailyMinutes,
  createDefaultExamDates,
  normalizeDailyMinutes,
  normalizeExamDates,
} from '@shared/subjects';
import {
  MAX_FLASHCARD_REVIEW_LOG,
  MAX_MISTAKE_HISTORY,
  MAX_PAGE_BOOKMARKS,
  MAX_RECENT_ATTEMPT_IDS,
  MAX_REMOVED_CAUSAL_ENTRIES,
  SUBJECT_IDS,
  TOMBSTONE_RETENTION_DAYS,
  buildConflictAttemptId,
  compareHlc,
  isClosedExamAttemptStatus,
  maxHlc,
  parseHlc,
  projectAppSettingsForSync,
  projectReadingProgressForSync,
  tryParseHlc,
  type AppSettingsFieldClocks,
  type FlashcardReviewLogEntry,
  type HlcTimestamp,
  type SubjectId,
  type SyncEntityPayloadMap,
  type SyncEntityType,
  type SyncedAppSettingsPayload,
  type SyncedBookmarkPayload,
  type SyncedExamAttemptPayload,
  type SyncedFlashcardProgressPayload,
  type SyncedIssueReportPayload,
  type SyncedLessonProgressPayload,
  type SyncedMistakePayload,
  type SyncedPracticeAttemptPayload,
  type SyncedPracticeSessionPayload,
  type SyncedQuestionDraftPayload,
  type SyncedQuestionProgressPayload,
  type SyncedReadingProgressPayload,
  type SyncedRoadmapPlanPayload,
} from '@shared/sync-contract';
import { rateFlashcard } from '../core/engine/flashcards';
import type {
  AppSettingsRecord,
  FlashcardProgressRecord,
  LessonProgressRecord,
  MistakeHistoryEntry,
  MistakeRecord,
  QuestionProgressRecord,
  ReadingProgressRecord,
  RoadmapPlanRecord,
} from '../core/types';
import { sha256HexSync } from './syncDevice';
import {
  makeSyncEntityId,
  type PracticeAttemptRecord,
  type SyncConflictEntry,
  type SyncEntityMetaEntry,
} from './syncTypes';

const TOMBSTONE_RETENTION_MS = TOMBSTONE_RETENTION_DAYS * 24 * 60 * 60 * 1000;
const CONFLICT_TITLE_SUFFIX = ' (Bản nộp song song offline)';

export const DEFAULT_SHARED_EXAM_DATES: Record<SubjectId, string | null> =
  createDefaultExamDates();

export const DEFAULT_SHARED_DAILY_MINUTES: Record<SubjectId, number> =
  createDefaultDailyMinutes();

function normalizeTextAnswersMap(
  textAnswers?: Readonly<Record<string, string>>,
): Record<string, string> {
  if (!textAnswers) return {};
  const normalized: Record<string, string> = {};
  for (const qid of Object.keys(textAnswers).sort(asciiCompare)) {
    const val = textAnswers[qid];
    if (typeof val === 'string' && val.length > 0) {
      normalized[qid] = val;
    }
  }
  return normalized;
}

const ISSUE_STATUS_RANK: Readonly<Record<SyncedIssueReportPayload['status'], number>> = {
  open: 0,
  exported: 1,
  resolved: 2,
};

const MISTAKE_STATUS_SAFETY_RANK: Readonly<Record<SyncedMistakePayload['reviewStatus'], number>> = {
  resolved: 0,
  reviewing: 1,
  unresolved: 2,
};

function asciiCompare(a: string, b: string): -1 | 0 | 1 {
  if (a === b) return 0;
  return a < b ? -1 : 1;
}

/**
 * Recursive deterministic JSON serialization with lexicographically sorted object keys
 * (omitting `undefined` object entries). Safe for equality comparisons and digests.
 */
export function canonicalStringify(value: unknown): string {
  if (value === null || typeof value !== 'object') {
    return JSON.stringify(value);
  }
  if (Array.isArray(value)) {
    return `[${value.map((item) => (item === undefined ? 'null' : canonicalStringify(item))).join(',')}]`;
  }
  const record = value as Record<string, unknown>;
  const keys = Object.keys(record).sort(asciiCompare);
  const parts: string[] = [];
  for (const key of keys) {
    const entry = record[key];
    if (entry === undefined) continue;
    parts.push(`${JSON.stringify(key)}:${canonicalStringify(entry)}`);
  }
  return `{${parts.join(',')}}`;
}

/**
 * Safely merges two user-authored text notes without discarding distinct content.
 * Callers should pass the higher-HLC text as `primary` so output is commutative.
 */
export function combineDistinctNotes(primary: string, secondary: string, maxLen: number): string {
  const ta = primary.trim();
  const tb = secondary.trim();
  if (!ta) return tb.slice(0, maxLen);
  if (!tb) return ta.slice(0, maxLen);
  if (ta === tb || ta.includes(tb)) return ta.slice(0, maxLen);
  if (tb.includes(ta)) return tb.slice(0, maxLen);
  return `${ta}\n\n${tb}`.slice(0, maxLen);
}

/**
 * Normalizes `mistakes.history` strictly descending by `timestamp`, tie-breaking
 * deterministically by ascending `attemptKey`, bounded to `MAX_MISTAKE_HISTORY` (30).
 * Reconciles opposite ordering produced by PracticePage vs OriginalExamDetailPage/db.ts.
 */
export function normalizeMistakeHistory(
  entries: readonly MistakeHistoryEntry[],
): MistakeHistoryEntry[] {
  const dedup = new Map<string, MistakeHistoryEntry>();
  for (const entry of entries) {
    const prev = dedup.get(entry.attemptKey);
    if (!prev) {
      dedup.set(entry.attemptKey, {
        ...entry,
        selectedOptionIds: [...entry.selectedOptionIds],
      });
      continue;
    }
    if (
      entry.timestamp < prev.timestamp ||
      (entry.timestamp === prev.timestamp &&
        asciiCompare(canonicalStringify(entry), canonicalStringify(prev)) < 0)
    ) {
      dedup.set(entry.attemptKey, {
        ...entry,
        selectedOptionIds: [...entry.selectedOptionIds],
      });
    }
  }
  return Array.from(dedup.values())
    .sort((a, b) => b.timestamp - a.timestamp || asciiCompare(a.attemptKey, b.attemptKey))
    .slice(0, MAX_MISTAKE_HISTORY);
}

export function pruneCausalClockMap(
  map: Readonly<Record<string, HlcTimestamp>>,
  nowMs: number = Date.now(),
  maxEntries: number = MAX_REMOVED_CAUSAL_ENTRIES,
): Record<string, HlcTimestamp> {
  const entries = Object.entries(map);
  if (entries.length <= maxEntries) {
    return Object.fromEntries(entries);
  }
  const cutoffMs = nowMs - TOMBSTONE_RETENTION_MS;
  const fresh = entries.filter(([, hlc]) => {
    const parsed = tryParseHlc(hlc);
    return parsed !== null && parsed.ms >= cutoffMs;
  });
  const pool = fresh.length >= maxEntries ? fresh : entries;
  pool.sort((a, b) => compareHlc(b[1], a[1]) || asciiCompare(a[0], b[0]));
  return Object.fromEntries(pool.slice(0, maxEntries));
}

function mergeClockMaps(
  a?: Readonly<Record<string, HlcTimestamp>>,
  b?: Readonly<Record<string, HlcTimestamp>>,
  nowMs?: number,
): Record<string, HlcTimestamp> {
  const merged: Record<string, HlcTimestamp> = {};
  if (a) {
    for (const [key, clock] of Object.entries(a)) {
      merged[key] = clock;
    }
  }
  if (b) {
    for (const [key, clock] of Object.entries(b)) {
      const prev = merged[key];
      merged[key] = prev && compareHlc(prev, clock) >= 0 ? prev : clock;
    }
  }
  return pruneCausalClockMap(merged, nowMs);
}

function minPositive(a: number, b: number): number {
  if (a <= 0) return b;
  if (b <= 0) return a;
  return Math.min(a, b);
}

function minDefined(a: number | undefined, b: number | undefined): number | undefined {
  if (a === undefined) return b;
  if (b === undefined) return a;
  return Math.min(a, b);
}

function maxDefined(a: number | undefined, b: number | undefined): number | undefined {
  if (a === undefined) return b;
  if (b === undefined) return a;
  return Math.max(a, b);
}

function normalizedSortedUnique(values: readonly string[]): string[] {
  return Array.from(new Set(values)).sort(asciiCompare);
}

function stringSetsEqual(a: readonly string[], b: readonly string[]): boolean {
  const sa = normalizedSortedUnique(a);
  const sb = normalizedSortedUnique(b);
  if (sa.length !== sb.length) return false;
  for (let i = 0; i < sa.length; i += 1) {
    if (sa[i] !== sb[i]) return false;
  }
  return true;
}

function normalizeAnswersMap(
  answers: Readonly<Record<string, readonly string[]>>,
): Record<string, string[]> {
  const normalized: Record<string, string[]> = {};
  for (const key of Object.keys(answers).sort(asciiCompare)) {
    const selected = normalizedSortedUnique(answers[key] ?? []);
    if (selected.length > 0) {
      normalized[key] = selected;
    }
  }
  return normalized;
}

/**
 * Computes a deterministic SHA-256 hex digest of an exam score snapshot or answer map,
 * normalizing object key order and selected option ordering.
 */
export function computeAttemptSnapshotDigest(snapshot: unknown): string {
  if (!snapshot || typeof snapshot !== 'object') {
    return sha256HexSync(canonicalStringify(snapshot ?? null));
  }
  const obj = snapshot as Record<string, unknown>;
  if ('perQuestion' in obj && obj.perQuestion && typeof obj.perQuestion === 'object') {
    const rawPerQuestion = obj.perQuestion as Record<string, Record<string, unknown>>;
    const normalizedPerQuestion: Record<string, unknown> = {};
    for (const qid of Object.keys(rawPerQuestion).sort(asciiCompare)) {
      const entry = rawPerQuestion[qid];
      if (!entry) continue;
      normalizedPerQuestion[qid] = {
        ...entry,
        selectedOptionIds: Array.isArray(entry.selectedOptionIds)
          ? normalizedSortedUnique(entry.selectedOptionIds.filter((v): v is string => typeof v === 'string'))
          : [],
      };
    }
    return sha256HexSync(canonicalStringify({ ...obj, perQuestion: normalizedPerQuestion }));
  }
  const isAnswersMap = Object.values(obj).every(
    (v) => Array.isArray(v) && v.every((item) => typeof item === 'string'),
  );
  if (isAnswersMap) {
    return sha256HexSync(
      canonicalStringify(normalizeAnswersMap(obj as Record<string, string[]>)),
    );
  }
  return sha256HexSync(canonicalStringify(obj));
}

export interface DraftDivergenceReport {
  contractVersionDiffers: boolean;
  choicesDiffer: boolean;
  textAnswerDiffers: boolean;
  scratchpadDiffers: boolean;
  needsUserResolution: boolean;
}

export function computeDraftDivergence(
  local: Pick<
    SyncedQuestionDraftPayload,
    'selectedOptionIds' | 'textAnswer' | 'scratchpad' | 'answerContractVersion'
  >,
  remote: Pick<
    SyncedQuestionDraftPayload,
    'selectedOptionIds' | 'textAnswer' | 'scratchpad' | 'answerContractVersion'
  >,
): DraftDivergenceReport {
  const contractVersionDiffers = local.answerContractVersion !== remote.answerContractVersion;
  const choicesDiffer = !stringSetsEqual(local.selectedOptionIds, remote.selectedOptionIds);
  const textAnswerDiffers = (local.textAnswer ?? '').trim() !== (remote.textAnswer ?? '').trim();
  const scratchpadDiffers = local.scratchpad.trim() !== remote.scratchpad.trim();
  return {
    contractVersionDiffers,
    choicesDiffer,
    textAnswerDiffers,
    scratchpadDiffers,
    needsUserResolution: !contractVersionDiffers && (choicesDiffer || textAnswerDiffers),
  };
}

function compareOptionalClockWithFallback(
  localClock: HlcTimestamp | undefined,
  remoteClock: HlcTimestamp | undefined,
  localFallback: HlcTimestamp,
  remoteFallback: HlcTimestamp,
): -1 | 0 | 1 {
  if (localClock && !remoteClock) return 1;
  if (!localClock && remoteClock) return -1;
  if (localClock && remoteClock) return compareHlc(localClock, remoteClock);
  return compareHlc(localFallback, remoteFallback);
}

// ---------------------------------------------------------------------------
// Per-Entity Deterministic Merge Helpers
// ---------------------------------------------------------------------------

export function mergeAppSettings(
  local: SyncedAppSettingsPayload,
  remote: SyncedAppSettingsPayload,
  localHlc: HlcTimestamp,
  remoteHlc: HlcTimestamp,
): SyncedAppSettingsPayload {
  const localDates = normalizeExamDates(local.examDates);
  const remoteDates = normalizeExamDates(remote.examDates);
  const localMinutes = normalizeDailyMinutes(local.dailyMinutes);
  const remoteMinutes = normalizeDailyMinutes(remote.dailyMinutes);
  const examDates = { ...DEFAULT_SHARED_EXAM_DATES };
  const dailyMinutes = { ...DEFAULT_SHARED_DAILY_MINUTES };
  const fieldClocks: AppSettingsFieldClocks = { examDates: {}, dailyMinutes: {} };

  for (const subject of SUBJECT_IDS) {
    const lDateClock = local.fieldClocks?.examDates?.[subject];
    const rDateClock = remote.fieldClocks?.examDates?.[subject];
    const dateCmp = compareOptionalClockWithFallback(lDateClock, rDateClock, localHlc, remoteHlc);
    if (dateCmp > 0) {
      examDates[subject] = localDates[subject];
      if (lDateClock) fieldClocks.examDates[subject] = lDateClock;
    } else if (dateCmp < 0) {
      examDates[subject] = remoteDates[subject];
      if (rDateClock) fieldClocks.examDates[subject] = rDateClock;
    } else {
      const lVal = localDates[subject];
      const rVal = remoteDates[subject];
      if (lVal === rVal) {
        examDates[subject] = lVal;
      } else if (lVal === null) {
        examDates[subject] = rVal;
      } else if (rVal === null) {
        examDates[subject] = lVal;
      } else {
        examDates[subject] = asciiCompare(lVal, rVal) >= 0 ? lVal : rVal;
      }
      const winnerClock = maxHlc(lDateClock, rDateClock);
      if (winnerClock) fieldClocks.examDates[subject] = winnerClock;
    }

    const lMinClock = local.fieldClocks?.dailyMinutes?.[subject];
    const rMinClock = remote.fieldClocks?.dailyMinutes?.[subject];
    const minCmp = compareOptionalClockWithFallback(lMinClock, rMinClock, localHlc, remoteHlc);
    if (minCmp > 0) {
      dailyMinutes[subject] = localMinutes[subject];
      if (lMinClock) fieldClocks.dailyMinutes[subject] = lMinClock;
    } else if (minCmp < 0) {
      dailyMinutes[subject] = remoteMinutes[subject];
      if (rMinClock) fieldClocks.dailyMinutes[subject] = rMinClock;
    } else {
      dailyMinutes[subject] = Math.max(localMinutes[subject], remoteMinutes[subject]);
      const winnerClock = maxHlc(lMinClock, rMinClock);
      if (winnerClock) fieldClocks.dailyMinutes[subject] = winnerClock;
    }
  }

  return projectAppSettingsForSync({
    examDates,
    dailyMinutes,
    fieldClocks,
    updatedAt: Math.max(local.updatedAt, remote.updatedAt),
  });
}

export function mergePracticeAttempt(
  local: SyncedPracticeAttemptPayload,
  remote: SyncedPracticeAttemptPayload,
): SyncedPracticeAttemptPayload {
  const cmp = compareHlc(local.hlc, remote.hlc);
  if (cmp !== 0) {
    return cmp < 0 ? { ...local } : { ...remote };
  }
  return asciiCompare(canonicalStringify(local), canonicalStringify(remote)) <= 0
    ? { ...local }
    : { ...remote };
}

export function mergeQuestionProgress(
  local: SyncedQuestionProgressPayload,
  remote: SyncedQuestionProgressPayload,
  localHlc: HlcTimestamp,
  remoteHlc: HlcTimestamp,
  knownAttempts: readonly PracticeAttemptRecord[] = [],
  afterTombstoneHlc: HlcTimestamp | null = null,
): SyncedQuestionProgressPayload {
  const localIds = local.recentAttemptIds ?? [];
  const remoteIds = remote.recentAttemptIds ?? [];

  const localBaseAttempt = local.legacyAttemptCount ?? Math.max(0, local.attemptCount - localIds.length);
  const localBaseCorrect = local.legacyCorrectCount ?? local.correctCount;
  const localBaseWrong = local.legacyWrongCount ?? local.wrongCount;

  const remoteBaseAttempt = remote.legacyAttemptCount ?? Math.max(0, remote.attemptCount - remoteIds.length);
  const remoteBaseCorrect = remote.legacyCorrectCount ?? remote.correctCount;
  const remoteBaseWrong = remote.legacyWrongCount ?? remote.wrongCount;

  const legacyAttemptCount = Math.max(localBaseAttempt, remoteBaseAttempt);
  const legacyCorrectCount = Math.max(localBaseCorrect, remoteBaseCorrect);
  const legacyWrongCount = Math.max(localBaseWrong, remoteBaseWrong);

  const attemptMap = new Map<string, PracticeAttemptRecord>();
  const unionSet = new Set<string>();
  for (const id of localIds) unionSet.add(id);
  for (const id of remoteIds) unionSet.add(id);
  for (const evt of knownAttempts) {
    if (evt.subjectId !== local.subjectId || evt.questionId !== local.questionId) continue;
    if (afterTombstoneHlc && compareHlc(evt.hlc, afterTombstoneHlc) <= 0) continue;
    attemptMap.set(evt.attemptEventId, evt);
    unionSet.add(evt.attemptEventId);
  }

  const allUniqueIds = Array.from(unionSet).sort((a, b) => {
    const ea = attemptMap.get(a);
    const eb = attemptMap.get(b);
    if (ea && eb) {
      return compareHlc(ea.hlc, eb.hlc) || asciiCompare(a, b);
    }
    if (ea && !eb) return 1;
    if (!ea && eb) return -1;
    return asciiCompare(a, b);
  });

  let trackedCorrect = 0;
  let trackedWrong = 0;
  let allTrackedResolved = allUniqueIds.length > 0;
  for (const id of allUniqueIds) {
    const evt = attemptMap.get(id);
    if (!evt) {
      allTrackedResolved = false;
      continue;
    }
    if (evt.countsAsOfficialCorrect) trackedCorrect += 1;
    if (evt.countsAsOfficialWrong) trackedWrong += 1;
  }

  const attemptCount = Math.max(
    local.attemptCount,
    remote.attemptCount,
    legacyAttemptCount + allUniqueIds.length,
  );

  let correctCount = Math.max(local.correctCount, remote.correctCount);
  let wrongCount = Math.max(local.wrongCount, remote.wrongCount);

  if (allTrackedResolved) {
    correctCount = Math.max(correctCount, legacyCorrectCount + trackedCorrect);
    wrongCount = Math.max(wrongCount, legacyWrongCount + trackedWrong);
  } else {
    const localIdSet = new Set(localIds);
    let overlap = 0;
    for (const id of remoteIds) {
      if (localIdSet.has(id)) overlap += 1;
    }
    if (
      overlap === 0 &&
      localIds.length > 0 &&
      remoteIds.length > 0 &&
      local.legacyAttemptCount !== undefined &&
      remote.legacyAttemptCount !== undefined &&
      local.legacyAttemptCount === remote.legacyAttemptCount &&
      local.legacyCorrectCount !== undefined &&
      remote.legacyCorrectCount !== undefined &&
      local.legacyCorrectCount === remote.legacyCorrectCount &&
      local.legacyWrongCount !== undefined &&
      remote.legacyWrongCount !== undefined &&
      local.legacyWrongCount === remote.legacyWrongCount
    ) {
      const localDeltaCorrect = Math.max(0, local.correctCount - localBaseCorrect);
      const remoteDeltaCorrect = Math.max(0, remote.correctCount - remoteBaseCorrect);
      const localDeltaWrong = Math.max(0, local.wrongCount - localBaseWrong);
      const remoteDeltaWrong = Math.max(0, remote.wrongCount - remoteBaseWrong);
      correctCount = Math.max(correctCount, legacyCorrectCount + localDeltaCorrect + remoteDeltaCorrect);
      wrongCount = Math.max(wrongCount, legacyWrongCount + localDeltaWrong + remoteDeltaWrong);
    } else {
      correctCount = Math.max(correctCount, legacyCorrectCount + trackedCorrect);
      wrongCount = Math.max(wrongCount, legacyWrongCount + trackedWrong);
    }
  }

  correctCount = Math.min(attemptCount, correctCount);
  wrongCount = Math.min(attemptCount, wrongCount);

  let stateWinner: SyncedQuestionProgressPayload;
  if (local.answerContractVersion !== remote.answerContractVersion) {
    stateWinner = local.answerContractVersion > remote.answerContractVersion ? local : remote;
  } else {
    const hlcCmp = compareHlc(localHlc, remoteHlc);
    if (hlcCmp !== 0) {
      stateWinner = hlcCmp > 0 ? local : remote;
    } else if (local.lastAttemptAt !== remote.lastAttemptAt) {
      stateWinner = local.lastAttemptAt > remote.lastAttemptAt ? local : remote;
    } else {
      stateWinner =
        asciiCompare(canonicalStringify(local.lastSelectedOptionIds), canonicalStringify(remote.lastSelectedOptionIds)) >= 0
          ? local
          : remote;
    }
  }

  const keptRecentIds = allUniqueIds.slice(-MAX_RECENT_ATTEMPT_IDS);
  return {
    id: local.id,
    subjectId: local.subjectId,
    questionId: local.questionId,
    attemptCount,
    correctCount,
    wrongCount,
    lastSelectedOptionIds: [...stateWinner.lastSelectedOptionIds],
    ...(stateWinner.lastTextAnswer !== undefined
      ? { lastTextAnswer: stateWinner.lastTextAnswer }
      : {}),
    ...(stateWinner.lastSelfCheckOutcome !== undefined
      ? { lastSelfCheckOutcome: stateWinner.lastSelfCheckOutcome }
      : {}),
    ...(stateWinner.lastVerdict !== undefined ? { lastVerdict: stateWinner.lastVerdict } : {}),
    ...(stateWinner.lastVerificationStatus !== undefined
      ? { lastVerificationStatus: stateWinner.lastVerificationStatus }
      : {}),
    answerContractVersion: stateWinner.answerContractVersion,
    contentVersion: stateWinner.contentVersion,
    firstAttemptAt: minPositive(local.firstAttemptAt, remote.firstAttemptAt),
    lastAttemptAt: Math.max(local.lastAttemptAt, remote.lastAttemptAt),
    updatedAt: Math.max(local.updatedAt, remote.updatedAt),
    legacyAttemptCount,
    legacyCorrectCount,
    legacyWrongCount,
    recentAttemptIds: keptRecentIds,
  };
}

type HintLevel = 0 | 1 | 2 | 3;
type CollapsibleHintLevel = 1 | 2 | 3;

function clampHintLevel(level: number): HintLevel {
  if (level >= 3) return 3;
  if (level === 2) return 2;
  if (level === 1) return 1;
  return 0;
}

function intersectCollapsedHints(
  a: readonly CollapsibleHintLevel[],
  b: readonly CollapsibleHintLevel[],
): CollapsibleHintLevel[] {
  const setB = new Set(b);
  const out: CollapsibleHintLevel[] = [];
  for (const level of [1, 2, 3] as const) {
    if (a.includes(level) && setB.has(level)) {
      out.push(level);
    }
  }
  return out;
}

type LegacyAnswerEntry = NonNullable<SyncedQuestionDraftPayload['legacyAnswers']>[number];

function unionLegacyAnswers(
  ...lists: ReadonlyArray<readonly LegacyAnswerEntry[] | undefined>
): LegacyAnswerEntry[] {
  const map = new Map<string, LegacyAnswerEntry>();
  for (const list of lists) {
    if (!list) continue;
    for (const item of list) {
      const key = `${item.previousContractVersion}|${item.selectedOptionIds.join(',')}|${item.archivedAt}`;
      if (!map.has(key)) {
        map.set(key, {
          ...item,
          selectedOptionIds: [...item.selectedOptionIds],
        });
      }
    }
  }
  return Array.from(map.values())
    .sort((a, b) => a.archivedAt - b.archivedAt || a.previousContractVersion - b.previousContractVersion)
    .slice(-50);
}

export interface MergeQuestionDraftOptions {
  hasLocalPending: boolean;
  remoteDeviceId?: string;
  remoteServerRev?: number;
  nowMs?: number;
}

export interface MergeQuestionDraftResult {
  payload: SyncedQuestionDraftPayload;
  conflict: SyncConflictEntry | null;
  upgradedRemoteContract: boolean;
}

export function mergeQuestionDraft(
  local: SyncedQuestionDraftPayload,
  remote: SyncedQuestionDraftPayload,
  localHlc: HlcTimestamp,
  remoteHlc: HlcTimestamp,
  options: MergeQuestionDraftOptions = { hasLocalPending: true },
): MergeQuestionDraftResult {
  const divergence = computeDraftDivergence(local, remote);
  const revealedHintLevel = clampHintLevel(Math.max(local.revealedHintLevel, remote.revealedHintLevel));
  const collapsedHintLevels = intersectCollapsedHints(
    local.collapsedHintLevels,
    remote.collapsedHintLevels,
  );

  // REG-013: never downgrade answerContractVersion
  if (divergence.contractVersionDiffers) {
    const localWins = local.answerContractVersion > remote.answerContractVersion;
    const higher = localWins ? local : remote;
    const lower = localWins ? remote : local;
    const archivedLower: LegacyAnswerEntry[] =
      lower.selectedOptionIds.length > 0 || (lower.textAnswer?.trim().length ?? 0) > 0
        ? [
            {
              previousContractVersion: lower.answerContractVersion,
              selectedOptionIds: [...lower.selectedOptionIds],
              ...(lower.textAnswer !== undefined ? { textAnswer: lower.textAnswer } : {}),
              ...(lower.lastVerdict !== undefined ? { lastVerdict: lower.lastVerdict } : {}),
              archivedAt: lower.updatedAt,
            },
          ]
        : [];
    const legacyAnswers = unionLegacyAnswers(local.legacyAnswers, remote.legacyAnswers, archivedLower);
    return {
      payload: {
        ...higher,
        selectedOptionIds: [...higher.selectedOptionIds],
        scratchpad: combineDistinctNotes(higher.scratchpad, lower.scratchpad, 32_000),
        revealedHintLevel,
        collapsedHintLevels,
        ...(legacyAnswers.length > 0 ? { legacyAnswers } : {}),
        updatedAt: Math.max(local.updatedAt, remote.updatedAt),
      },
      conflict: null,
      upgradedRemoteContract: localWins,
    };
  }

  const legacyAnswers = unionLegacyAnswers(local.legacyAnswers, remote.legacyAnswers);

  if (!options.hasLocalPending) {
    return {
      payload: {
        ...remote,
        selectedOptionIds: [...remote.selectedOptionIds],
        collapsedHintLevels: [...remote.collapsedHintLevels],
        ...(legacyAnswers.length > 0 ? { legacyAnswers } : {}),
      },
      conflict: null,
      upgradedRemoteContract: false,
    };
  }

  const hlcCmp = compareHlc(localHlc, remoteHlc);
  const primary =
    hlcCmp > 0 || (hlcCmp === 0 && asciiCompare(local.scratchpad, remote.scratchpad) >= 0)
      ? local
      : remote;
  const secondary = primary === local ? remote : local;

  if (!divergence.choicesDiffer && !divergence.textAnswerDiffers) {
    return {
      payload: {
        id: local.id,
        subjectId: local.subjectId,
        questionId: local.questionId,
        selectedOptionIds: [...primary.selectedOptionIds],
        ...(primary.textAnswer !== undefined ? { textAnswer: primary.textAnswer } : {}),
        ...(primary.selfCheckOutcome !== undefined
          ? { selfCheckOutcome: primary.selfCheckOutcome }
          : {}),
        ...(primary.selfCheckRubricIds !== undefined
          ? { selfCheckRubricIds: [...primary.selfCheckRubricIds] }
          : {}),
        scratchpad: combineDistinctNotes(primary.scratchpad, secondary.scratchpad, 32_000),
        revealedHintLevel,
        collapsedHintLevels,
        ...(primary.lastVerdict !== undefined ? { lastVerdict: primary.lastVerdict } : {}),
        ...(primary.lastVerdictMessage !== undefined
          ? { lastVerdictMessage: primary.lastVerdictMessage }
          : {}),
        ...(primary.previousCheck !== undefined ? { previousCheck: primary.previousCheck } : {}),
        answerContractVersion: local.answerContractVersion,
        contentVersion: primary.contentVersion,
        ...(legacyAnswers.length > 0 ? { legacyAnswers } : {}),
        updatedAt: Math.max(local.updatedAt, remote.updatedAt),
      },
      conflict: null,
      upgradedRemoteContract: false,
    };
  }

  // Divergent offline option selections: preserve local active draft without silent overwrite
  const conflict: SyncConflictEntry = {
    conflictId: `draft:${local.id}:${options.remoteServerRev ?? 0}`,
    entityType: 'question_draft',
    entityKey: local.id,
    subjectId: local.subjectId,
    status: 'open',
    localPayload: { ...local },
    remotePayload: { ...remote },
    remoteDeviceId: options.remoteDeviceId ?? 'remote',
    remoteHlc,
    ...(options.remoteServerRev !== undefined ? { remoteServerRev: options.remoteServerRev } : {}),
    createdAt: options.nowMs ?? Date.now(),
  };

  return {
    payload: {
      ...local,
      selectedOptionIds: [...local.selectedOptionIds],
      revealedHintLevel,
      ...(legacyAnswers.length > 0 ? { legacyAnswers } : {}),
      updatedAt: Math.max(local.updatedAt, remote.updatedAt),
    },
    conflict,
    upgradedRemoteContract: false,
  };
}

export function mergePracticeSession(
  local: SyncedPracticeSessionPayload,
  remote: SyncedPracticeSessionPayload,
  localHlc: HlcTimestamp,
  remoteHlc: HlcTimestamp,
): SyncedPracticeSessionPayload {
  const cmp = compareHlc(localHlc, remoteHlc);
  if (cmp > 0) return { ...local };
  if (cmp < 0) return { ...remote };
  if (local.updatedAt !== remote.updatedAt) {
    return local.updatedAt > remote.updatedAt ? { ...local } : { ...remote };
  }
  return asciiCompare(canonicalStringify(local), canonicalStringify(remote)) >= 0
    ? { ...local }
    : { ...remote };
}

export interface MergeExamAttemptOptions {
  localDeviceShort?: string;
  remoteDeviceId?: string;
  remoteServerRev?: number;
  nowMs?: number;
}

export interface MergeExamAttemptResult {
  payload: SyncedExamAttemptPayload;
  cloneAttempt: SyncedExamAttemptPayload | null;
  conflict: SyncConflictEntry | null;
}

function buildConflictTitle(originalTitle: string): string {
  if (originalTitle.endsWith(CONFLICT_TITLE_SUFFIX)) {
    return originalTitle.slice(0, 240);
  }
  const maxBase = 240 - CONFLICT_TITLE_SUFFIX.length;
  return `${originalTitle.slice(0, maxBase)}${CONFLICT_TITLE_SUFFIX}`;
}

export function mergeExamAttempt(
  local: SyncedExamAttemptPayload,
  remote: SyncedExamAttemptPayload,
  localHlc: HlcTimestamp,
  remoteHlc: HlcTimestamp,
  options: MergeExamAttemptOptions = {},
): MergeExamAttemptResult {
  const localClosed = isClosedExamAttemptStatus(local.status);
  const remoteClosed = isClosedExamAttemptStatus(remote.status);
  const nowMs = options.nowMs ?? Date.now();

  if (localClosed && remoteClosed) {
    const sameStatus = local.status === remote.status;
    const sameAnswers =
      canonicalStringify(normalizeAnswersMap(local.answers)) ===
        canonicalStringify(normalizeAnswersMap(remote.answers)) &&
      canonicalStringify(normalizeTextAnswersMap(local.textAnswers)) ===
        canonicalStringify(normalizeTextAnswersMap(remote.textAnswers));
    if (sameStatus && sameAnswers) {
      return { payload: { ...remote }, cloneAttempt: null, conflict: null };
    }
    const deviceShort8 = options.localDeviceShort ?? parseHlc(localHlc).node;
    const cloneId = buildConflictAttemptId(local.attemptId, deviceShort8);
    const cloneAttempt: SyncedExamAttemptPayload = {
      ...local,
      attemptId: cloneId,
      title: buildConflictTitle(local.title),
      conflictOfAttemptId: local.attemptId,
      conflictDeviceShort: deviceShort8,
    };
    const conflict: SyncConflictEntry = {
      conflictId: `exam-diverged:${cloneId}`,
      entityType: 'exam_attempt',
      entityKey: local.attemptId,
      subjectId: local.subjectId,
      status: 'open',
      localPayload: { ...cloneAttempt },
      remotePayload: { ...remote },
      remoteDeviceId: options.remoteDeviceId ?? 'remote',
      remoteHlc,
      ...(options.remoteServerRev !== undefined ? { remoteServerRev: options.remoteServerRev } : {}),
      conflictAttemptId: cloneId,
      createdAt: nowMs,
    };
    return {
      payload: { ...remote },
      cloneAttempt,
      conflict,
    };
  }

  if (!localClosed && remoteClosed) {
    const localAnswersNorm = normalizeAnswersMap(local.answers);
    const remoteAnswersNorm = normalizeAnswersMap(remote.answers);
    const localTextNorm = normalizeTextAnswersMap(local.textAnswers);
    const remoteTextNorm = normalizeTextAnswersMap(remote.textAnswers);
    const hasUnsyncedLocalDiff =
      (Object.keys(localAnswersNorm).length > 0 &&
        canonicalStringify(localAnswersNorm) !== canonicalStringify(remoteAnswersNorm)) ||
      (Object.keys(localTextNorm).length > 0 &&
        canonicalStringify(localTextNorm) !== canonicalStringify(remoteTextNorm));
    const conflict: SyncConflictEntry | null = hasUnsyncedLocalDiff
      ? {
          conflictId: `exam-closed:${local.attemptId}:${options.remoteServerRev ?? 0}`,
          entityType: 'exam_attempt',
          entityKey: local.attemptId,
          subjectId: local.subjectId,
          status: 'open',
          localPayload: { ...local },
          remotePayload: { ...remote },
          remoteDeviceId: options.remoteDeviceId ?? 'remote',
          remoteHlc,
          ...(options.remoteServerRev !== undefined
            ? { remoteServerRev: options.remoteServerRev }
            : {}),
          createdAt: nowMs,
        }
      : null;
    return { payload: { ...remote }, cloneAttempt: null, conflict };
  }

  if (localClosed && !remoteClosed) {
    return {
      payload: {
        ...local,
        revision: Math.max(local.revision, remote.revision) + 1,
      },
      cloneAttempt: null,
      conflict: null,
    };
  }

  // Both in_progress: union disjoint answers; tie-break conflicting answers by revision then HLC
  const hlcCmp = compareHlc(localHlc, remoteHlc);
  const localWinsConflict =
    local.revision > remote.revision ||
    (local.revision === remote.revision &&
      (hlcCmp > 0 || (hlcCmp === 0 && asciiCompare(canonicalStringify(local), canonicalStringify(remote)) >= 0)));

  const allQuestionKeys = normalizedSortedUnique([
    ...Object.keys(local.answers),
    ...Object.keys(remote.answers),
  ]);
  const mergedAnswers: Record<string, string[]> = {};
  for (const qid of allQuestionKeys) {
    const lAns = local.answers[qid];
    const rAns = remote.answers[qid];
    const lHas = lAns !== undefined && lAns.length > 0;
    const rHas = rAns !== undefined && rAns.length > 0;
    if (lHas && !rHas) {
      mergedAnswers[qid] = [...lAns];
    } else if (!lHas && rHas) {
      mergedAnswers[qid] = [...rAns];
    } else if (lHas && rHas) {
      mergedAnswers[qid] = localWinsConflict ? [...lAns] : [...rAns];
    }
  }

  const allTextKeys = normalizedSortedUnique([
    ...Object.keys(local.textAnswers ?? {}),
    ...Object.keys(remote.textAnswers ?? {}),
  ]);
  const mergedTextAnswers: Record<string, string> = {};
  for (const qid of allTextKeys) {
    const lText = local.textAnswers?.[qid];
    const rText = remote.textAnswers?.[qid];
    const lHas = typeof lText === 'string' && lText.length > 0;
    const rHas = typeof rText === 'string' && rText.length > 0;
    if (lHas && !rHas) {
      mergedTextAnswers[qid] = lText;
    } else if (!lHas && rHas) {
      mergedTextAnswers[qid] = rText;
    } else if (lHas && rHas) {
      mergedTextAnswers[qid] = localWinsConflict ? lText : rText;
    }
  }
  const hasMergedTextAnswers = Object.keys(mergedTextAnswers).length > 0;

  const flaggedQuestionIds = normalizedSortedUnique([
    ...local.flaggedQuestionIds,
    ...remote.flaggedQuestionIds,
  ]).slice(0, 500);

  const deadlineAt = Math.min(local.deadlineAt, remote.deadlineAt);
  const hlcWinner = hlcCmp >= 0 ? local : remote;
  const activeQuestionId = hlcWinner.activeQuestionId;

  const matchesRemote =
    remote.revision >= local.revision &&
    deadlineAt === remote.deadlineAt &&
    activeQuestionId === remote.activeQuestionId &&
    stringSetsEqual(flaggedQuestionIds, remote.flaggedQuestionIds) &&
    canonicalStringify(normalizeAnswersMap(mergedAnswers)) ===
      canonicalStringify(normalizeAnswersMap(remote.answers)) &&
    canonicalStringify(normalizeTextAnswersMap(mergedTextAnswers)) ===
      canonicalStringify(normalizeTextAnswersMap(remote.textAnswers));

  if (matchesRemote) {
    return { payload: { ...remote }, cloneAttempt: null, conflict: null };
  }

  const matchesLocal =
    local.revision >= remote.revision &&
    deadlineAt === local.deadlineAt &&
    activeQuestionId === local.activeQuestionId &&
    stringSetsEqual(flaggedQuestionIds, local.flaggedQuestionIds) &&
    canonicalStringify(normalizeAnswersMap(mergedAnswers)) ===
      canonicalStringify(normalizeAnswersMap(local.answers)) &&
    canonicalStringify(normalizeTextAnswersMap(mergedTextAnswers)) ===
      canonicalStringify(normalizeTextAnswersMap(local.textAnswers));

  if (matchesLocal) {
    return { payload: { ...local }, cloneAttempt: null, conflict: null };
  }

  return {
    payload: {
      ...hlcWinner,
      answers: mergedAnswers,
      ...(hasMergedTextAnswers ? { textAnswers: mergedTextAnswers } : {}),
      flaggedQuestionIds,
      deadlineAt,
      activeQuestionId,
      revision: Math.max(local.revision, remote.revision) + 1,
      updatedAt: Math.max(local.updatedAt, remote.updatedAt),
    },
    cloneAttempt: null,
    conflict: null,
  };
}

export function mergeMistake(
  local: SyncedMistakePayload,
  remote: SyncedMistakePayload,
  localHlc: HlcTimestamp,
  remoteHlc: HlcTimestamp,
): SyncedMistakePayload {
  const dedup = new Map<string, MistakeHistoryEntry>();
  for (const entry of [...local.history, ...remote.history]) {
    const prev = dedup.get(entry.attemptKey);
    if (
      !prev ||
      entry.timestamp < prev.timestamp ||
      (entry.timestamp === prev.timestamp &&
        asciiCompare(canonicalStringify(entry), canonicalStringify(prev)) < 0)
    ) {
      dedup.set(entry.attemptKey, {
        ...entry,
        selectedOptionIds: [...entry.selectedOptionIds],
      });
    }
  }
  const sortedAll = Array.from(dedup.values()).sort(
    (a, b) => b.timestamp - a.timestamp || asciiCompare(a.attemptKey, b.attemptKey),
  );
  const totalUnique = sortedAll.length;
  const mergedHistory = sortedAll.slice(0, MAX_MISTAKE_HISTORY);

  const localBase = local.legacyWrongBaseline ?? Math.max(0, local.wrongCount - local.history.length);
  const remoteBase =
    remote.legacyWrongBaseline ?? Math.max(0, remote.wrongCount - remote.history.length);
  const legacyWrongBaseline = Math.max(localBase, remoteBase);
  const wrongCount = Math.max(1, local.wrongCount, remote.wrongCount, legacyWrongBaseline + totalUnique);

  const newestHistoryEntry = mergedHistory[0];
  const lastWrongAt = Math.max(local.lastWrongAt, remote.lastWrongAt, newestHistoryEntry?.timestamp ?? 0);

  let lastSelectedOptionIds: string[];
  if (newestHistoryEntry && newestHistoryEntry.timestamp >= lastWrongAt) {
    lastSelectedOptionIds = [...newestHistoryEntry.selectedOptionIds];
  } else if (local.lastWrongAt !== remote.lastWrongAt) {
    lastSelectedOptionIds =
      local.lastWrongAt > remote.lastWrongAt
        ? [...local.lastSelectedOptionIds]
        : [...remote.lastSelectedOptionIds];
  } else {
    lastSelectedOptionIds =
      compareHlc(localHlc, remoteHlc) >= 0
        ? [...local.lastSelectedOptionIds]
        : [...remote.lastSelectedOptionIds];
  }

  const localStatusHlc = local.statusHlc ?? localHlc;
  const remoteStatusHlc = remote.statusHlc ?? remoteHlc;
  const statusCmp = compareHlc(localStatusHlc, remoteStatusHlc);
  let reviewStatus: SyncedMistakePayload['reviewStatus'];
  if (statusCmp > 0) {
    reviewStatus = local.reviewStatus;
  } else if (statusCmp < 0) {
    reviewStatus = remote.reviewStatus;
  } else {
    reviewStatus =
      MISTAKE_STATUS_SAFETY_RANK[local.reviewStatus] >=
      MISTAKE_STATUS_SAFETY_RANK[remote.reviewStatus]
        ? local.reviewStatus
        : remote.reviewStatus;
  }
  const statusHlc = statusCmp >= 0 ? localStatusHlc : remoteStatusHlc;

  const localNoteHlc = local.noteHlc ?? localHlc;
  const remoteNoteHlc = remote.noteHlc ?? remoteHlc;
  const noteCmp = compareHlc(localNoteHlc, remoteNoteHlc);
  const primaryNote =
    noteCmp > 0 || (noteCmp === 0 && asciiCompare(local.personalNote, remote.personalNote) >= 0)
      ? local.personalNote
      : remote.personalNote;
  const secondaryNote = primaryNote === local.personalNote ? remote.personalNote : local.personalNote;
  const personalNote = combineDistinctNotes(primaryNote, secondaryNote, 16_000);
  const noteHlc = noteCmp >= 0 ? localNoteHlc : remoteNoteHlc;

  const lastPracticedCorrectAt = maxDefined(
    local.lastPracticedCorrectAt,
    remote.lastPracticedCorrectAt,
  );
  const lastReattemptedAt = maxDefined(local.lastReattemptedAt, remote.lastReattemptedAt);
  const selfMarkedResolvedAt =
    reviewStatus === 'resolved'
      ? maxDefined(local.selfMarkedResolvedAt, remote.selfMarkedResolvedAt)
      : undefined;

  const lastTextAnswer =
    newestHistoryEntry && newestHistoryEntry.timestamp >= lastWrongAt
      ? newestHistoryEntry.textAnswer
      : local.lastWrongAt !== remote.lastWrongAt
        ? local.lastWrongAt > remote.lastWrongAt
          ? local.lastTextAnswer
          : remote.lastTextAnswer
        : compareHlc(localHlc, remoteHlc) >= 0
          ? local.lastTextAnswer
          : remote.lastTextAnswer;

  const metaWinner = compareHlc(localHlc, remoteHlc) >= 0 ? local : remote;
  return {
    id: local.id,
    subjectId: local.subjectId,
    questionId: local.questionId,
    chapterId: metaWinner.chapterId,
    topicId: metaWinner.topicId,
    wrongCount,
    lastWrongAt,
    lastSelectedOptionIds,
    ...(lastTextAnswer !== undefined ? { lastTextAnswer } : {}),
    history: mergedHistory,
    reviewStatus,
    personalNote,
    ...(lastPracticedCorrectAt !== undefined ? { lastPracticedCorrectAt } : {}),
    ...(lastReattemptedAt !== undefined ? { lastReattemptedAt } : {}),
    ...(selfMarkedResolvedAt !== undefined ? { selfMarkedResolvedAt } : {}),
    updatedAt: Math.max(local.updatedAt, remote.updatedAt),
    legacyWrongBaseline,
    statusHlc,
    noteHlc,
  };
}

export function mergeBookmark(
  local: SyncedBookmarkPayload,
  remote: SyncedBookmarkPayload,
  localHlc: HlcTimestamp,
  remoteHlc: HlcTimestamp,
): SyncedBookmarkPayload {
  const cmp = compareHlc(localHlc, remoteHlc);
  const primary =
    cmp > 0 || (cmp === 0 && asciiCompare(local.note, remote.note) >= 0) ? local : remote;
  const secondary = primary === local ? remote : local;
  return {
    id: local.id,
    subjectId: local.subjectId,
    questionId: local.questionId,
    chapterId: primary.chapterId,
    note: combineDistinctNotes(primary.note, secondary.note, 16_000),
    createdAt: minPositive(local.createdAt, remote.createdAt),
    updatedAt: Math.max(local.updatedAt, remote.updatedAt),
  };
}

export function mergeLessonProgress(
  local: SyncedLessonProgressPayload,
  remote: SyncedLessonProgressPayload,
  localHlc: HlcTimestamp,
  remoteHlc: HlcTimestamp,
): SyncedLessonProgressPayload {
  const openedAt = minPositive(local.openedAt, remote.openedAt);
  const lastViewedAt = Math.max(local.lastViewedAt, remote.lastViewedAt);

  let scrollPosition: number | undefined;
  if (local.lastViewedAt !== remote.lastViewedAt) {
    const viewWinner = local.lastViewedAt > remote.lastViewedAt ? local : remote;
    const viewLoser = viewWinner === local ? remote : local;
    scrollPosition = viewWinner.scrollPosition ?? viewLoser.scrollPosition;
  } else {
    const hlcWinner = compareHlc(localHlc, remoteHlc) >= 0 ? local : remote;
    const hlcLoser = hlcWinner === local ? remote : local;
    scrollPosition = hlcWinner.scrollPosition ?? hlcLoser.scrollPosition;
  }

  let completedAt: number | undefined;
  let completionStateHlc: HlcTimestamp | undefined;
  if (local.completionStateHlc || remote.completionStateHlc) {
    if (local.completionStateHlc && !remote.completionStateHlc) {
      completedAt = local.completedAt;
      completionStateHlc = local.completionStateHlc;
    } else if (!local.completionStateHlc && remote.completionStateHlc) {
      completedAt = remote.completedAt;
      completionStateHlc = remote.completionStateHlc;
    } else if (local.completionStateHlc && remote.completionStateHlc) {
      const cmp = compareHlc(local.completionStateHlc, remote.completionStateHlc);
      if (cmp > 0) {
        completedAt = local.completedAt;
        completionStateHlc = local.completionStateHlc;
      } else if (cmp < 0) {
        completedAt = remote.completedAt;
        completionStateHlc = remote.completionStateHlc;
      } else {
        completedAt = minDefined(local.completedAt, remote.completedAt);
        completionStateHlc = local.completionStateHlc;
      }
    }
  } else {
    // Both legacy v1.1.0 records without completionStateHlc: add-wins monotonic
    completedAt = minDefined(local.completedAt, remote.completedAt);
  }

  return {
    id: local.id,
    subjectId: local.subjectId,
    lessonId: local.lessonId,
    openedAt,
    lastViewedAt,
    ...(completedAt !== undefined ? { completedAt } : {}),
    ...(scrollPosition !== undefined ? { scrollPosition } : {}),
    updatedAt: Math.max(local.updatedAt, remote.updatedAt),
    ...(completionStateHlc !== undefined ? { completionStateHlc } : {}),
  };
}

function countAgainRatings(log: readonly FlashcardReviewLogEntry[]): number {
  let count = 0;
  for (const entry of log) {
    if (entry.rating === 'again') count += 1;
  }
  return count;
}

function sortReviewLog(entries: readonly FlashcardReviewLogEntry[]): FlashcardReviewLogEntry[] {
  const dedup = new Map<string, FlashcardReviewLogEntry>();
  for (const entry of entries) {
    const prev = dedup.get(entry.reviewId);
    if (!prev || compareHlc(entry.hlc, prev.hlc) < 0) {
      dedup.set(entry.reviewId, { ...entry });
    }
  }
  return Array.from(dedup.values()).sort(
    (a, b) => compareHlc(a.hlc, b.hlc) || asciiCompare(a.reviewId, b.reviewId),
  );
}

function isSubsetIds(sub: readonly FlashcardReviewLogEntry[], supSet: ReadonlySet<string>): boolean {
  for (const item of sub) {
    if (!supSet.has(item.reviewId)) return false;
  }
  return true;
}

function pickLegacyFlashcardWinner(
  local: SyncedFlashcardProgressPayload,
  remote: SyncedFlashcardProgressPayload,
  localHlc: HlcTimestamp,
  remoteHlc: HlcTimestamp,
): SyncedFlashcardProgressPayload {
  if (local.reviewCount !== remote.reviewCount) {
    return local.reviewCount > remote.reviewCount ? { ...local } : { ...remote };
  }
  if (local.againCount !== remote.againCount) {
    return local.againCount > remote.againCount ? { ...local } : { ...remote };
  }
  const cmp = compareHlc(localHlc, remoteHlc);
  if (cmp !== 0) {
    return cmp > 0 ? { ...local } : { ...remote };
  }
  return asciiCompare(canonicalStringify(local), canonicalStringify(remote)) >= 0
    ? { ...local }
    : { ...remote };
}

export function mergeFlashcardProgress(
  local: SyncedFlashcardProgressPayload,
  remote: SyncedFlashcardProgressPayload,
  localHlc: HlcTimestamp,
  remoteHlc: HlcTimestamp,
): SyncedFlashcardProgressPayload {
  const localLog = sortReviewLog(local.reviewLog ?? []);
  const remoteLog = sortReviewLog(remote.reviewLog ?? []);

  const localBase = local.legacyReviewBaseline ?? {
    reviewCount: Math.max(0, local.reviewCount - localLog.length),
    againCount: Math.max(0, local.againCount - countAgainRatings(localLog)),
  };
  const remoteBase = remote.legacyReviewBaseline ?? {
    reviewCount: Math.max(0, remote.reviewCount - remoteLog.length),
    againCount: Math.max(0, remote.againCount - countAgainRatings(remoteLog)),
  };
  const cardMeta = {
    id: local.flashcardId,
    subjectId: local.subjectId,
    chapterId: local.chapterId,
  };

  // Both legacy (no reviewLog)
  if (localLog.length === 0 && remoteLog.length === 0) {
    const winner = pickLegacyFlashcardWinner(local, remote, localHlc, remoteHlc);
    return {
      ...winner,
      updatedAt: Math.max(local.updatedAt, remote.updatedAt),
    };
  }

  // Only one side has reviewLog (mixed legacy + v1.2.0)
  if (localLog.length === 0 || remoteLog.length === 0) {
    const withLog = localLog.length > 0 ? local : remote;
    const withLogEntries = localLog.length > 0 ? localLog : remoteLog;
    const withLogBase = localLog.length > 0 ? localBase : remoteBase;
    const legacy = localLog.length > 0 ? remote : local;
    const cutoff = legacy.lastReviewedAt ?? 0;
    const toReplay = withLogEntries.filter((entry) => entry.reviewedAt > cutoff);

    let acc: FlashcardProgressRecord = {
      id: legacy.id,
      subjectId: legacy.subjectId,
      flashcardId: legacy.flashcardId,
      chapterId: legacy.chapterId,
      reviewCount: legacy.reviewCount,
      againCount: legacy.againCount,
      streak: legacy.streak,
      easeFactor: legacy.easeFactor,
      intervalDays: legacy.intervalDays,
      ...(legacy.lastRating !== undefined ? { lastRating: legacy.lastRating } : {}),
      ...(legacy.lastReviewedAt !== undefined ? { lastReviewedAt: legacy.lastReviewedAt } : {}),
      nextDueAt: legacy.nextDueAt,
      updatedAt: legacy.updatedAt,
    };

    for (const entry of toReplay) {
      acc = rateFlashcard(cardMeta, entry.rating, acc, entry.reviewedAt).record;
    }

    const baseReviewCount = Math.max(legacy.reviewCount, withLogBase.reviewCount);
    const baseAgainCount = Math.max(legacy.againCount, withLogBase.againCount);
    const reviewCount = Math.max(legacy.reviewCount, withLog.reviewCount, acc.reviewCount);
    const againCount = Math.max(legacy.againCount, withLog.againCount, acc.againCount);
    const keptLog = withLogEntries.slice(-MAX_FLASHCARD_REVIEW_LOG);

    return {
      ...acc,
      reviewCount,
      againCount,
      updatedAt: Math.max(local.updatedAt, remote.updatedAt, acc.updatedAt),
      reviewLog: keptLog,
      legacyReviewBaseline: {
        reviewCount: baseReviewCount,
        againCount: baseAgainCount,
      },
    };
  }

  // Both sides have non-empty reviewLog
  const sortedUnion = sortReviewLog([...localLog, ...remoteLog]);
  const localIds = new Set(localLog.map((e) => e.reviewId));
  const remoteIds = new Set(remoteLog.map((e) => e.reviewId));
  const localInRemote = isSubsetIds(localLog, remoteIds);
  const remoteInLocal = isSubsetIds(remoteLog, localIds);

  const baseReviewCount = Math.max(localBase.reviewCount, remoteBase.reviewCount);
  const baseAgainCount = Math.max(localBase.againCount, remoteBase.againCount);
  const totalReviewCount = Math.max(
    local.reviewCount,
    remote.reviewCount,
    baseReviewCount + sortedUnion.length,
  );
  const totalAgainCount = Math.max(
    local.againCount,
    remote.againCount,
    baseAgainCount + countAgainRatings(sortedUnion),
  );
  const keptLog = sortedUnion.slice(-MAX_FLASHCARD_REVIEW_LOG);

  if (localInRemote && remoteInLocal) {
    const winner = pickLegacyFlashcardWinner(local, remote, localHlc, remoteHlc);
    return {
      ...winner,
      reviewCount: totalReviewCount,
      againCount: totalAgainCount,
      updatedAt: Math.max(local.updatedAt, remote.updatedAt),
      reviewLog: keptLog,
      legacyReviewBaseline: { reviewCount: baseReviewCount, againCount: baseAgainCount },
    };
  }

  if (localInRemote) {
    return {
      ...remote,
      reviewCount: totalReviewCount,
      againCount: totalAgainCount,
      updatedAt: Math.max(local.updatedAt, remote.updatedAt),
      reviewLog: keptLog,
      legacyReviewBaseline: { reviewCount: baseReviewCount, againCount: baseAgainCount },
    };
  }

  if (remoteInLocal) {
    return {
      ...local,
      reviewCount: totalReviewCount,
      againCount: totalAgainCount,
      updatedAt: Math.max(local.updatedAt, remote.updatedAt),
      reviewLog: keptLog,
      legacyReviewBaseline: { reviewCount: baseReviewCount, againCount: baseAgainCount },
    };
  }

  // Truly concurrent divergent offline reviews: deterministic SM-2 replay in (hlc, reviewId) order
  let acc: FlashcardProgressRecord | null = null;
  for (const entry of sortedUnion) {
    acc = rateFlashcard(cardMeta, entry.rating, acc, entry.reviewedAt).record;
  }

  const finalRecord = acc!;
  return {
    ...finalRecord,
    reviewCount: totalReviewCount,
    againCount: totalAgainCount,
    updatedAt: Math.max(local.updatedAt, remote.updatedAt, finalRecord.updatedAt),
    reviewLog: keptLog,
    legacyReviewBaseline: { reviewCount: baseReviewCount, againCount: baseAgainCount },
  };
}

export function mergeRoadmapPlan(
  local: SyncedRoadmapPlanPayload,
  remote: SyncedRoadmapPlanPayload,
  localHlc: HlcTimestamp,
  remoteHlc: HlcTimestamp,
  nowMs?: number,
): SyncedRoadmapPlanPayload {
  const localSchedHlc = local.scheduleHlc ?? localHlc;
  const remoteSchedHlc = remote.scheduleHlc ?? remoteHlc;
  const schedCmp = compareHlc(localSchedHlc, remoteSchedHlc);
  const schedWinner =
    schedCmp > 0 ||
    (schedCmp === 0 &&
      asciiCompare(
        `${local.startDate}|${local.targetExamDate ?? ''}|${local.dailyMinutes}`,
        `${remote.startDate}|${remote.targetExamDate ?? ''}|${remote.dailyMinutes}`,
      ) >= 0)
      ? local
      : remote;
  const scheduleHlc = schedCmp >= 0 ? localSchedHlc : remoteSchedHlc;

  const localAdd: Record<string, HlcTimestamp> = { ...(local.completedTaskClocks ?? {}) };
  for (const taskId of local.completedTaskIds) {
    if (!localAdd[taskId]) localAdd[taskId] = localHlc;
  }
  const remoteAdd: Record<string, HlcTimestamp> = { ...(remote.completedTaskClocks ?? {}) };
  for (const taskId of remote.completedTaskIds) {
    if (!remoteAdd[taskId]) remoteAdd[taskId] = remoteHlc;
  }

  const completedTaskClocks = mergeClockMaps(localAdd, remoteAdd, nowMs);
  const removedTaskIds = mergeClockMaps(local.removedTaskIds, remote.removedTaskIds, nowMs);

  const completedTaskIds = Object.keys(completedTaskClocks)
    .filter((taskId) => {
      const addClock = completedTaskClocks[taskId];
      const remClock = removedTaskIds[taskId];
      if (!addClock) return false;
      return !remClock || compareHlc(addClock, remClock) > 0;
    })
    .sort(asciiCompare)
    .slice(0, 1000);

  return {
    id: local.id,
    subjectId: local.subjectId,
    startDate: schedWinner.startDate,
    targetExamDate: schedWinner.targetExamDate,
    dailyMinutes: schedWinner.dailyMinutes,
    completedTaskIds,
    updatedAt: Math.max(local.updatedAt, remote.updatedAt),
    completedTaskClocks,
    removedTaskIds,
    scheduleHlc,
  };
}

export function mergeReadingProgress(
  local: SyncedReadingProgressPayload,
  remote: SyncedReadingProgressPayload,
  localHlc: HlcTimestamp,
  remoteHlc: HlcTimestamp,
  nowMs?: number,
): SyncedReadingProgressPayload {
  const hlcCmp = compareHlc(localHlc, remoteHlc);
  const winner =
    hlcCmp > 0 || (hlcCmp === 0 && local.lastPage >= remote.lastPage) ? local : remote;
  const loser = winner === local ? remote : local;

  const winnerTotal = typeof winner.totalPages === 'number' && winner.totalPages > 0 ? winner.totalPages : null;
  const loserTotal = typeof loser.totalPages === 'number' && loser.totalPages > 0 ? loser.totalPages : null;
  const totalPages =
    winnerTotal ?? loserTotal ?? (winner.totalPages !== undefined ? winner.totalPages : loser.totalPages);

  const localByPage = new Map<string, SyncedReadingProgressPayload['pageBookmarks'][number]>();
  const localAdd: Record<string, HlcTimestamp> = { ...(local.pageBookmarkClocks ?? {}) };
  for (const bm of local.pageBookmarks) {
    const key = String(bm.page);
    localByPage.set(key, bm);
    if (!localAdd[key]) localAdd[key] = localHlc;
  }

  const remoteByPage = new Map<string, SyncedReadingProgressPayload['pageBookmarks'][number]>();
  const remoteAdd: Record<string, HlcTimestamp> = { ...(remote.pageBookmarkClocks ?? {}) };
  for (const bm of remote.pageBookmarks) {
    const key = String(bm.page);
    remoteByPage.set(key, bm);
    if (!remoteAdd[key]) remoteAdd[key] = remoteHlc;
  }

  const pageBookmarkClocks = mergeClockMaps(localAdd, remoteAdd, nowMs);
  const removedPageBookmarkKeys = mergeClockMaps(
    local.removedPageBookmarkKeys,
    remote.removedPageBookmarkKeys,
    nowMs,
  );

  const candidatePages = normalizedSortedUnique([
    ...localByPage.keys(),
    ...remoteByPage.keys(),
  ]);
  const mergedBookmarks: SyncedReadingProgressPayload['pageBookmarks'] = [];

  for (const key of candidatePages) {
    const lBm = localByPage.get(key);
    const rBm = remoteByPage.get(key);
    const addClock = pageBookmarkClocks[key];
    if (!addClock) continue;

    const lCompatRem = lBm ? removedPageBookmarkKeys[`${lBm.page}|${lBm.label}`] : undefined;
    const rCompatRem = rBm ? removedPageBookmarkKeys[`${rBm.page}|${rBm.label}`] : undefined;
    const remClock = maxHlc(removedPageBookmarkKeys[key], maxHlc(lCompatRem, rCompatRem));
    if (remClock && compareHlc(addClock, remClock) <= 0) {
      continue;
    }

    if (lBm && rBm) {
      const lClock = localAdd[key] ?? localHlc;
      const rClock = remoteAdd[key] ?? remoteHlc;
      const bmCmp = compareHlc(lClock, rClock);
      const chosen =
        bmCmp > 0 || (bmCmp === 0 && (hlcCmp > 0 || (hlcCmp === 0 && asciiCompare(lBm.label, rBm.label) >= 0)))
          ? lBm
          : rBm;
      mergedBookmarks.push({
        page: chosen.page,
        label: chosen.label,
        createdAt: minPositive(lBm.createdAt, rBm.createdAt),
      });
    } else if (lBm) {
      mergedBookmarks.push({ ...lBm });
    } else if (rBm) {
      mergedBookmarks.push({ ...rBm });
    }
  }

  mergedBookmarks.sort((a, b) => a.page - b.page);

  return projectReadingProgressForSync({
    id: local.id,
    subjectId: local.subjectId,
    materialId: local.materialId,
    isCustomPdf: false,
    lastPage: winner.lastPage,
    ...(totalPages !== undefined ? { totalPages } : {}),
    pageBookmarks: mergedBookmarks.slice(0, MAX_PAGE_BOOKMARKS),
    updatedAt: Math.max(local.updatedAt, remote.updatedAt),
    pageBookmarkClocks,
    removedPageBookmarkKeys,
  })!;
}

export function mergeIssueReport(
  local: SyncedIssueReportPayload,
  remote: SyncedIssueReportPayload,
  localHlc: HlcTimestamp,
  remoteHlc: HlcTimestamp,
): SyncedIssueReportPayload {
  const hlcCmp = compareHlc(localHlc, remoteHlc);
  const winner =
    hlcCmp > 0 || (hlcCmp === 0 && asciiCompare(local.description, remote.description) >= 0)
      ? local
      : remote;
  const loser = winner === local ? remote : local;

  const status =
    ISSUE_STATUS_RANK[local.status] >= ISSUE_STATUS_RANK[remote.status]
      ? local.status
      : remote.status;

  const combinedFix = combineDistinctNotes(winner.suggestedFix ?? '', loser.suggestedFix ?? '', 1000);

  return {
    reportId: local.reportId,
    subjectId: local.subjectId,
    questionId: winner.questionId,
    ...(winner.lessonId !== undefined ? { lessonId: winner.lessonId } : {}),
    ...(winner.materialId !== undefined ? { materialId: winner.materialId } : {}),
    category: winner.category,
    description: winner.description,
    ...(combinedFix.length > 0 ? { suggestedFix: combinedFix } : {}),
    status,
    createdAt: minPositive(local.createdAt, remote.createdAt),
    updatedAt: Math.max(local.updatedAt, remote.updatedAt),
  };
}

// ---------------------------------------------------------------------------
// Unified Entity Merge Dispatcher
// ---------------------------------------------------------------------------

export interface MergeEntityRecordParams {
  entityType: SyncEntityType;
  entityKey: string;
  localPayload: Record<string, unknown> | null;
  localDeleted: boolean;
  localHlc: HlcTimestamp | null;
  remotePayload: Record<string, unknown> | null;
  remoteDeleted: boolean;
  remoteHlc: HlcTimestamp;
  remoteDeviceId?: string;
  remoteServerRev?: number;
  hasLocalPending: boolean;
  localDeviceShort?: string;
  knownAttempts?: readonly PracticeAttemptRecord[];
  afterTombstoneHlc?: HlcTimestamp | null;
  nowMs?: number;
}

export type MergeEntityRecordOutcome =
  | {
      status: 'deleted';
      hlc: HlcTimestamp;
      needsPush: boolean;
      conflict: SyncConflictEntry | null;
      cloneAttempt: null;
    }
  | {
      status: 'present';
      wirePayload: Record<string, unknown>;
      hlc: HlcTimestamp;
      needsPush: boolean;
      conflict: SyncConflictEntry | null;
      cloneAttempt: SyncedExamAttemptPayload | null;
    };

function normalizeIncomingPayload(
  entityType: SyncEntityType,
  payload: Record<string, unknown>,
): Record<string, unknown> {
  if (entityType === 'mistake') {
    const typed = payload as unknown as SyncedMistakePayload;
    return {
      ...typed,
      history: normalizeMistakeHistory(typed.history ?? []),
    };
  }
  if (entityType === 'app_settings') {
    const typed = payload as unknown as SyncedAppSettingsPayload;
    return projectAppSettingsForSync(typed);
  }
  if (entityType === 'reading_progress') {
    const typed = payload as unknown as SyncedReadingProgressPayload;
    return (
      projectReadingProgressForSync({
        ...typed,
        isCustomPdf: false,
      }) ?? payload
    );
  }
  return { ...payload };
}

export function mergeEntityRecord(params: MergeEntityRecordParams): MergeEntityRecordOutcome {
  const {
    entityType,
    entityKey,
    localPayload,
    localDeleted,
    localHlc,
    remotePayload,
    remoteDeleted,
    remoteHlc,
    remoteDeviceId,
    remoteServerRev,
    hasLocalPending,
    localDeviceShort,
    knownAttempts,
    afterTombstoneHlc,
    nowMs = Date.now(),
  } = params;

  // app_settings singleton can never be deleted
  if (entityType === 'app_settings' && remoteDeleted) {
    if (localPayload) {
      return {
        status: 'present',
        wirePayload: normalizeIncomingPayload(entityType, localPayload),
        hlc: maxHlc(localHlc, remoteHlc)!,
        needsPush: true,
        conflict: null,
        cloneAttempt: null,
      };
    }
  }

  // Both deleted
  if (localDeleted && remoteDeleted) {
    return {
      status: 'deleted',
      hlc: maxHlc(localHlc, remoteHlc)!,
      needsPush: false,
      conflict: null,
      cloneAttempt: null,
    };
  }

  // Absent locally without tombstone
  if (!localPayload && !localDeleted) {
    if (remoteDeleted || !remotePayload) {
      return {
        status: 'deleted',
        hlc: remoteHlc,
        needsPush: false,
        conflict: null,
        cloneAttempt: null,
      };
    }
    return {
      status: 'present',
      wirePayload: normalizeIncomingPayload(entityType, remotePayload),
      hlc: remoteHlc,
      needsPush: false,
      conflict: null,
      cloneAttempt: null,
    };
  }

  // Local tombstone vs remote upsert
  if (localDeleted && !remoteDeleted && remotePayload) {
    if (localHlc && compareHlc(localHlc, remoteHlc) > 0) {
      return {
        status: 'deleted',
        hlc: localHlc,
        needsPush: hasLocalPending,
        conflict: null,
        cloneAttempt: null,
      };
    }
    return {
      status: 'present',
      wirePayload: normalizeIncomingPayload(entityType, remotePayload),
      hlc: remoteHlc,
      needsPush: false,
      conflict: null,
      cloneAttempt: null,
    };
  }

  // Local upsert vs remote delete (tombstone)
  if (localPayload && (remoteDeleted || !remotePayload)) {
    const effectiveLocalHlc = localHlc ?? remoteHlc;
    if (localHlc && hasLocalPending && compareHlc(localHlc, remoteHlc) > 0) {
      return {
        status: 'present',
        wirePayload: normalizeIncomingPayload(entityType, localPayload),
        hlc: effectiveLocalHlc,
        needsPush: true,
        conflict: null,
        cloneAttempt: null,
      };
    }

    // Preserve student's non-empty scratchpad draft note in _syncConflicts before deleting
    if (entityType === 'question_draft' && hasLocalPending) {
      const draft = localPayload as unknown as SyncedQuestionDraftPayload;
      if (draft.scratchpad.trim().length > 0) {
        const conflict: SyncConflictEntry = {
          conflictId: `draft-del:${entityKey}:${remoteServerRev ?? 0}`,
          entityType: 'question_draft',
          entityKey,
          subjectId: draft.subjectId,
          status: 'open',
          localPayload: { ...draft },
          remotePayload: { _deleted: true },
          remoteDeviceId: remoteDeviceId ?? 'remote',
          remoteHlc,
          ...(remoteServerRev !== undefined ? { remoteServerRev } : {}),
          createdAt: nowMs,
        };
        return {
          status: 'deleted',
          hlc: remoteHlc,
          needsPush: false,
          conflict,
          cloneAttempt: null,
        };
      }
    }

    return {
      status: 'deleted',
      hlc: remoteHlc,
      needsPush: false,
      conflict: null,
      cloneAttempt: null,
    };
  }

  // Both present: dispatch per-entity deterministic merge
  const effectiveLocalHlc = localHlc ?? remoteHlc;
  const mergedHlc = maxHlc(effectiveLocalHlc, remoteHlc)!;
  const normalizedRemote = normalizeIncomingPayload(entityType, remotePayload!);
  const normalizedLocal = normalizeIncomingPayload(entityType, localPayload!);

  let merged: Record<string, unknown>;
  let conflict: SyncConflictEntry | null = null;
  let cloneAttempt: SyncedExamAttemptPayload | null = null;
  let forceNeedsPush = false;

  switch (entityType) {
    case 'app_settings':
      merged = mergeAppSettings(
        normalizedLocal as unknown as SyncEntityPayloadMap['app_settings'],
        normalizedRemote as unknown as SyncEntityPayloadMap['app_settings'],
        effectiveLocalHlc,
        remoteHlc,
      );
      break;
    case 'practice_attempt':
      merged = mergePracticeAttempt(
        normalizedLocal as unknown as SyncEntityPayloadMap['practice_attempt'],
        normalizedRemote as unknown as SyncEntityPayloadMap['practice_attempt'],
      );
      break;
    case 'question_progress':
      merged = mergeQuestionProgress(
        normalizedLocal as unknown as SyncEntityPayloadMap['question_progress'],
        normalizedRemote as unknown as SyncEntityPayloadMap['question_progress'],
        effectiveLocalHlc,
        remoteHlc,
        knownAttempts,
        afterTombstoneHlc ?? null,
      );
      break;
    case 'question_draft': {
      const res = mergeQuestionDraft(
        normalizedLocal as unknown as SyncEntityPayloadMap['question_draft'],
        normalizedRemote as unknown as SyncEntityPayloadMap['question_draft'],
        effectiveLocalHlc,
        remoteHlc,
        { hasLocalPending, remoteDeviceId, remoteServerRev, nowMs },
      );
      merged = res.payload;
      conflict = res.conflict;
      forceNeedsPush = res.upgradedRemoteContract;
      break;
    }
    case 'practice_session':
      merged = mergePracticeSession(
        normalizedLocal as unknown as SyncEntityPayloadMap['practice_session'],
        normalizedRemote as unknown as SyncEntityPayloadMap['practice_session'],
        effectiveLocalHlc,
        remoteHlc,
      );
      break;
    case 'exam_attempt': {
      const res = mergeExamAttempt(
        normalizedLocal as unknown as SyncEntityPayloadMap['exam_attempt'],
        normalizedRemote as unknown as SyncEntityPayloadMap['exam_attempt'],
        effectiveLocalHlc,
        remoteHlc,
        { localDeviceShort, remoteDeviceId, remoteServerRev, nowMs },
      );
      merged = res.payload;
      cloneAttempt = res.cloneAttempt;
      conflict = res.conflict;
      break;
    }
    case 'mistake':
      merged = mergeMistake(
        normalizedLocal as unknown as SyncEntityPayloadMap['mistake'],
        normalizedRemote as unknown as SyncEntityPayloadMap['mistake'],
        effectiveLocalHlc,
        remoteHlc,
      );
      break;
    case 'bookmark':
      merged = mergeBookmark(
        normalizedLocal as unknown as SyncEntityPayloadMap['bookmark'],
        normalizedRemote as unknown as SyncEntityPayloadMap['bookmark'],
        effectiveLocalHlc,
        remoteHlc,
      );
      break;
    case 'lesson_progress':
      merged = mergeLessonProgress(
        normalizedLocal as unknown as SyncEntityPayloadMap['lesson_progress'],
        normalizedRemote as unknown as SyncEntityPayloadMap['lesson_progress'],
        effectiveLocalHlc,
        remoteHlc,
      );
      break;
    case 'flashcard_progress':
      merged = mergeFlashcardProgress(
        normalizedLocal as unknown as SyncEntityPayloadMap['flashcard_progress'],
        normalizedRemote as unknown as SyncEntityPayloadMap['flashcard_progress'],
        effectiveLocalHlc,
        remoteHlc,
      );
      break;
    case 'roadmap_plan':
      merged = mergeRoadmapPlan(
        normalizedLocal as unknown as SyncEntityPayloadMap['roadmap_plan'],
        normalizedRemote as unknown as SyncEntityPayloadMap['roadmap_plan'],
        effectiveLocalHlc,
        remoteHlc,
        nowMs,
      );
      break;
    case 'reading_progress':
      merged = mergeReadingProgress(
        normalizedLocal as unknown as SyncEntityPayloadMap['reading_progress'],
        normalizedRemote as unknown as SyncEntityPayloadMap['reading_progress'],
        effectiveLocalHlc,
        remoteHlc,
        nowMs,
      );
      break;
    case 'issue_report':
      merged = mergeIssueReport(
        normalizedLocal as unknown as SyncEntityPayloadMap['issue_report'],
        normalizedRemote as unknown as SyncEntityPayloadMap['issue_report'],
        effectiveLocalHlc,
        remoteHlc,
      );
      break;
  }

  let needsPush = false;
  if (entityType === 'question_draft' && conflict !== null) {
    // Pause push for the conflicting key until user picks a resolution in SyncConflictModal
    needsPush = false;
  } else if (entityType === 'exam_attempt' && cloneAttempt !== null) {
    // Original attemptId keeps immutable remote; cloneAttempt is pushed separately under baseServerRev=0
    needsPush = false;
  } else if (forceNeedsPush) {
    needsPush = true;
  } else if (hasLocalPending) {
    needsPush = canonicalStringify(merged) !== canonicalStringify(normalizedRemote);
  }

  return {
    status: 'present',
    wirePayload: merged,
    hlc: mergedHlc,
    needsPush,
    conflict,
    cloneAttempt,
  };
}

// ---------------------------------------------------------------------------
// Local Dexie Record <-> Wire Payload + Sidecar `_syncEntityMeta` Conversion
// ---------------------------------------------------------------------------

/**
 * Hydrates a local Dexie record with its causality metadata from `_syncEntityMeta`
 * and strips device-local fields (`app_settings`, `reading_progress`).
 * Returns `null` for `reading_progress` records with `isCustomPdf === true`.
 */
export function toWirePayloadWithMeta(
  entityType: SyncEntityType,
  localRecord: Record<string, unknown>,
  entityMeta?: SyncEntityMetaEntry | null,
): Record<string, unknown> | null {
  switch (entityType) {
    case 'app_settings': {
      const rec = localRecord as unknown as AppSettingsRecord;
      return projectAppSettingsForSync({
        examDates: rec.examDates,
        dailyMinutes: rec.dailyMinutes,
        fieldClocks: entityMeta?.fieldClocks
          ? {
              examDates: { ...entityMeta.fieldClocks.examDates },
              dailyMinutes: { ...entityMeta.fieldClocks.dailyMinutes },
            }
          : { examDates: {}, dailyMinutes: {} },
        updatedAt: rec.updatedAt,
      });
    }
    case 'reading_progress': {
      const rec = localRecord as unknown as ReadingProgressRecord;
      if (rec.isCustomPdf) return null;
      return projectReadingProgressForSync({
        id: rec.id,
        subjectId: rec.subjectId,
        materialId: rec.materialId,
        isCustomPdf: false,
        lastPage: rec.lastPage,
        ...(rec.totalPages !== undefined ? { totalPages: rec.totalPages } : {}),
        pageBookmarks: rec.pageBookmarks,
        updatedAt: rec.updatedAt,
        ...(entityMeta?.pageBookmarkClocks
          ? { pageBookmarkClocks: { ...entityMeta.pageBookmarkClocks } }
          : {}),
        ...(entityMeta?.removedPageBookmarkKeys
          ? { removedPageBookmarkKeys: { ...entityMeta.removedPageBookmarkKeys } }
          : {}),
      });
    }
    case 'question_progress': {
      const rec = localRecord as unknown as QuestionProgressRecord;
      const base = entityMeta?.legacyAttemptBaseline;
      const recent = entityMeta?.recentAttemptIds;
      return {
        ...rec,
        lastSelectedOptionIds: [...rec.lastSelectedOptionIds],
        legacyAttemptCount: base?.attemptCount ?? rec.attemptCount,
        legacyCorrectCount: base?.correctCount ?? rec.correctCount,
        legacyWrongCount: base?.wrongCount ?? rec.wrongCount,
        recentAttemptIds: recent ? [...recent] : [],
      };
    }
    case 'mistake': {
      const rec = localRecord as unknown as MistakeRecord;
      const history = normalizeMistakeHistory(rec.history);
      return {
        ...rec,
        lastSelectedOptionIds: [...rec.lastSelectedOptionIds],
        history,
        legacyWrongBaseline:
          entityMeta?.legacyWrongBaseline ?? Math.max(0, rec.wrongCount - history.length),
        ...(entityMeta?.statusHlc ? { statusHlc: entityMeta.statusHlc } : {}),
        ...(entityMeta?.noteHlc ? { noteHlc: entityMeta.noteHlc } : {}),
      };
    }
    case 'lesson_progress': {
      const rec = localRecord as unknown as LessonProgressRecord;
      return {
        ...rec,
        ...(entityMeta?.completionStateHlc
          ? { completionStateHlc: entityMeta.completionStateHlc }
          : {}),
      };
    }
    case 'flashcard_progress': {
      const rec = localRecord as unknown as FlashcardProgressRecord;
      return {
        ...rec,
        ...(entityMeta?.reviewLog ? { reviewLog: entityMeta.reviewLog.map((e) => ({ ...e })) } : {}),
        legacyReviewBaseline: entityMeta?.legacyReviewBaseline
          ? { ...entityMeta.legacyReviewBaseline }
          : { reviewCount: rec.reviewCount, againCount: rec.againCount },
      };
    }
    case 'roadmap_plan': {
      const rec = localRecord as unknown as RoadmapPlanRecord;
      return {
        ...rec,
        completedTaskIds: [...rec.completedTaskIds],
        ...(entityMeta?.taskClocks ? { completedTaskClocks: { ...entityMeta.taskClocks } } : {}),
        ...(entityMeta?.removedTaskIds
          ? { removedTaskIds: { ...entityMeta.removedTaskIds } }
          : {}),
        ...(entityMeta?.scheduleHlc ? { scheduleHlc: entityMeta.scheduleHlc } : {}),
      };
    }
    default:
      return { ...localRecord };
  }
}

/**
 * Splits a validated wire payload back into:
 * 1. A clean local Dexie record preserving all device-local preferences.
 * 2. Its sidecar `SyncEntityMetaEntry` for `_syncEntityMeta`.
 */
export function fromWirePayloadToLocal(
  entityType: SyncEntityType,
  entityKey: string,
  wirePayload: Record<string, unknown>,
  existingLocal: Record<string, unknown> | null | undefined,
  serverRev: number,
  hlc: HlcTimestamp,
  nowMs: number = Date.now(),
): { localRecord: Record<string, unknown>; entityMeta: SyncEntityMetaEntry } {
  const baseMeta: SyncEntityMetaEntry = {
    id: makeSyncEntityId(entityType, entityKey),
    entityType,
    entityKey,
    serverRev,
    hlc,
    updatedAt: nowMs,
  };

  switch (entityType) {
    case 'app_settings': {
      const wire = wirePayload as unknown as SyncedAppSettingsPayload;
      const prev = existingLocal as AppSettingsRecord | null | undefined;
      const localRecord: AppSettingsRecord = {
        id: 'singleton',
        theme: prev?.theme ?? 'system',
        fontSize: prev?.fontSize ?? 'md',
        compactMode: prev?.compactMode ?? false,
        examDates: normalizeExamDates(wire.examDates),
        dailyMinutes: normalizeDailyMinutes(wire.dailyMinutes),
        lastVisitedRoute: prev?.lastVisitedRoute ?? null,
        lastSubjectId: prev?.lastSubjectId ?? null,
        schemaNoticeDismissed: prev?.schemaNoticeDismissed ?? false,
        updatedAt: wire.updatedAt,
      };
      return {
        localRecord: localRecord as unknown as Record<string, unknown>,
        entityMeta: {
          ...baseMeta,
          fieldClocks: {
            examDates: { ...(wire.fieldClocks?.examDates ?? {}) },
            dailyMinutes: { ...(wire.fieldClocks?.dailyMinutes ?? {}) },
          },
        },
      };
    }
    case 'reading_progress': {
      const wire = wirePayload as unknown as SyncedReadingProgressPayload;
      const prev = existingLocal as ReadingProgressRecord | null | undefined;
      const localRecord: ReadingProgressRecord = {
        id: wire.id,
        subjectId: wire.subjectId,
        materialId: wire.materialId,
        isCustomPdf: false,
        lastPage: wire.lastPage,
        ...(wire.totalPages !== undefined ? { totalPages: wire.totalPages } : {}),
        ...(prev?.zoomPercent !== undefined ? { zoomPercent: prev.zoomPercent } : {}),
        pageBookmarks: wire.pageBookmarks.map((bm) => ({ ...bm })),
        updatedAt: wire.updatedAt,
      };
      return {
        localRecord: localRecord as unknown as Record<string, unknown>,
        entityMeta: {
          ...baseMeta,
          ...(wire.pageBookmarkClocks
            ? { pageBookmarkClocks: { ...wire.pageBookmarkClocks } }
            : {}),
          ...(wire.removedPageBookmarkKeys
            ? { removedPageBookmarkKeys: { ...wire.removedPageBookmarkKeys } }
            : {}),
        },
      };
    }
    case 'question_progress': {
      const {
        legacyAttemptCount,
        legacyCorrectCount,
        legacyWrongCount,
        recentAttemptIds,
        ...rest
      } = wirePayload as unknown as SyncedQuestionProgressPayload;
      return {
        localRecord: rest as unknown as Record<string, unknown>,
        entityMeta: {
          ...baseMeta,
          legacyAttemptBaseline: {
            attemptCount: legacyAttemptCount ?? rest.attemptCount,
            correctCount: legacyCorrectCount ?? rest.correctCount,
            wrongCount: legacyWrongCount ?? rest.wrongCount,
          },
          recentAttemptIds: recentAttemptIds ? [...recentAttemptIds] : [],
        },
      };
    }
    case 'mistake': {
      const { legacyWrongBaseline, statusHlc, noteHlc, history, ...rest } =
        wirePayload as unknown as SyncedMistakePayload;
      const normalizedHistory = normalizeMistakeHistory(history ?? []);
      return {
        localRecord: {
          ...rest,
          history: normalizedHistory,
        },
        entityMeta: {
          ...baseMeta,
          legacyWrongBaseline:
            legacyWrongBaseline ?? Math.max(0, rest.wrongCount - normalizedHistory.length),
          ...(statusHlc ? { statusHlc } : {}),
          ...(noteHlc ? { noteHlc } : {}),
        },
      };
    }
    case 'lesson_progress': {
      const { completionStateHlc, ...rest } = wirePayload as unknown as SyncedLessonProgressPayload;
      return {
        localRecord: rest as unknown as Record<string, unknown>,
        entityMeta: {
          ...baseMeta,
          ...(completionStateHlc ? { completionStateHlc } : {}),
        },
      };
    }
    case 'flashcard_progress': {
      const { reviewLog, legacyReviewBaseline, ...rest } =
        wirePayload as unknown as SyncedFlashcardProgressPayload;
      return {
        localRecord: rest as unknown as Record<string, unknown>,
        entityMeta: {
          ...baseMeta,
          ...(reviewLog ? { reviewLog: reviewLog.map((e) => ({ ...e })) } : {}),
          legacyReviewBaseline: legacyReviewBaseline
            ? { ...legacyReviewBaseline }
            : { reviewCount: rest.reviewCount, againCount: rest.againCount },
        },
      };
    }
    case 'roadmap_plan': {
      const { completedTaskClocks, removedTaskIds, scheduleHlc, ...rest } =
        wirePayload as unknown as SyncedRoadmapPlanPayload;
      return {
        localRecord: rest as unknown as Record<string, unknown>,
        entityMeta: {
          ...baseMeta,
          ...(completedTaskClocks ? { taskClocks: { ...completedTaskClocks } } : {}),
          ...(removedTaskIds ? { removedTaskIds: { ...removedTaskIds } } : {}),
          ...(scheduleHlc ? { scheduleHlc } : {}),
        },
      };
    }
    default:
      return {
        localRecord: { ...wirePayload },
        entityMeta: baseMeta,
      };
  }
}
