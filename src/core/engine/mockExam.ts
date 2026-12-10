import {
  SUBJECT_REGISTRY,
  type Chapter,
  type Difficulty,
  type ExamAccessMode,
  type ExamAttemptRecord,
  type ExamChapterBreakdown,
  type ExamQuestionScoreSnapshot,
  type ExamScoreSnapshot,
  type OriginalExam,
  type Question,
  type QuestionSourceType,
  type QuestionType,
  type SubjectId,
} from '../types';
import {
  computeRemainingSeconds,
  createRuntimeId,
  formatDurationSeconds,
  hashStringToSeed,
  seededShuffle,
} from '../utils';
import {
  computeScorecard,
  detectAnswerContractStaleness,
  outcomeToVerdict,
  type GradeOutcome,
  type QuestionGradeResult,
  type ScorecardSummary,
} from './grading';
import { dedupeCanonicalQuestions } from './canonicalDuplicates';

export interface MockExamBannerCounts {
  total: number;
  verified: number;
  provisional: number;
  conflicting: number;
  unverified: number;
  ungradedReviewOnly: number;
  selfCheck?: number;
}

export interface BuiltMockExam {
  mode: 'original_exam' | 'blueprint' | 'custom';
  subjectId: SubjectId;
  examId: string | null;
  title: string;
  durationMinutes: number;
  durationIsEstimated: boolean;
  includeProvisional: boolean;
  isSimulatedConfig?: boolean;
  simulatedDisclaimerVi?: string | null;
  questionOrder: string[];
  mcqQuestionIds?: string[];
  writtenQuestionIds?: string[];
  optionOrderByQuestion: Record<string, string[]>;
  verifiedIds: string[];
  provisionalIds: string[];
  ungradedReviewOnlyIds: string[];
  selfCheckIds?: string[];
  missingQuestionIds: string[];
  requestedCount: number;
  actualCount: number;
  shortfallCount: number;
  mcqShortfallCount?: number;
  writtenShortfallCount?: number;
  bannerCounts: MockExamBannerCounts;
  bannerNoticeVi: string | null;
  seed: number | null;
}

export interface SimulatedMockExamConfig {
  subjectId: SubjectId;
  /** Number of objective questions (MCQ / true_false / short_answer). Defaults to subject profile (45 for IT3100). */
  mcqCount?: number;
  /** Number of written/code SELF_CHECK questions. Defaults to subject profile (2 for IT3100). */
  writtenCount?: number;
  /** Duration in minutes. Defaults to subject profile (70 for IT3100). */
  durationMinutes?: number;
  /** Defaults to `false`: strictly selects `VERIFIED` objective questions only. Never injects UNVERIFIED/CONFLICTING. */
  includeProvisional?: boolean;
  chapterIds?: readonly string[];
  chapterQuotas?: Readonly<Record<string, number>>;
  shuffleOptions?: boolean;
  seed?: number;
  title?: string;
}

export interface OriginalMockExamOptions {
  shuffleQuestions?: boolean;
  shuffleOptions?: boolean;
  seed?: number;
  durationMinutesOverride?: number;
  defaultDurationMinutes?: number;
}

export interface CustomMockExamConfig {
  subjectId: SubjectId;
  chapterIds?: readonly string[];
  topicIds?: readonly string[];
  count: number;
  durationMinutes: number;
  /** Defaults to `false`: strictly selects `VERIFIED` questions only. */
  includeProvisional?: boolean;
  difficulty?: Difficulty | readonly Difficulty[];
  sourceTypes?: readonly QuestionSourceType[];
  /** Optional question types filter (defaults to objective auto-gradable types when omitted). */
  questionTypes?: readonly QuestionType[];
  /** Include `written_code` (`SELF_CHECK`) items in custom pool when `questionTypes` is not explicitly set. */
  includeWritten?: boolean;
  /** Optional per-chapter target quotas (for blueprint exams). */
  chapterQuotas?: Readonly<Record<string, number>>;
  shuffleOptions?: boolean;
  seed?: number;
  title?: string;
}

export interface ExamCountdownState {
  endsAtMs: number;
  remainingSeconds: number;
  formatted: string;
  isWarning5m: boolean;
  isUrgent1m: boolean;
  shouldAutoSubmit: boolean;
}

export interface EvaluatedChapterRow extends ExamChapterBreakdown {
  chapterId: string;
  chapterTitle: string;
  chapterOrder: number;
  verifiedPercent: number | null;
  provisionalPercent: number | null;
  wrongQuestionIds: string[];
}

export interface EvaluatedExamReport {
  attemptId: string;
  subjectId: SubjectId;
  title: string;
  mode: ExamAttemptRecord['mode'];
  examId: string | null;
  elapsedSeconds: number;
  scorecard: ScorecardSummary;
  snapshot: ExamScoreSnapshot;
  chapterBreakdown: EvaluatedChapterRow[];
  /** Wrong question IDs from VERIFIED items only (eligible for Mistake Notebook). */
  wrongQuestionIds: string[];
  /** Mismatched PROVISIONAL question IDs (indicative only). */
  provisionalMismatchIds: string[];
  ungradedExcluded: {
    conflictingIds: string[];
    unverifiedIds: string[];
    totalExcluded: number;
    noteVi: string | null;
  };
  staleContractQuestionIds: string[];
}

export interface ChapterDeltaRow {
  chapterId: string;
  currentPercent: number | null;
  previousPercent: number | null;
  deltaPercent: number | null;
}

export interface ExamAttemptComparison {
  currentOfficialPercent: number | null;
  previousOfficialPercent: number | null;
  deltaOfficialPercent: number | null;
  deltaVerifiedCorrect: number;
  deltaVerifiedTotal: number;
  deltaElapsedSeconds: number;
  improvedChapters: ChapterDeltaRow[];
  regressedChapters: ChapterDeltaRow[];
  unchangedChapters: ChapterDeltaRow[];
}

function roundOne(value: number): number {
  const rounded = Math.round(value * 10) / 10;
  return rounded === 0 ? 0 : rounded;
}

function buildOptionOrderMap(
  orderedQuestions: readonly Question[],
  shuffleOptions: boolean,
  baseSeed: number | null,
): Record<string, string[]> {
  const map: Record<string, string[]> = {};
  for (const q of orderedQuestions) {
    const rawIds = q.options.map((opt) => opt.id);
    if (!shuffleOptions || q.disableOptionShuffle || q.questionType === 'true_false') {
      map[q.id] = rawIds;
    } else {
      const qSeed =
        (baseSeed ?? 0x5f3759df) ^ hashStringToSeed(`${q.subjectId}:${q.id}`);
      map[q.id] = seededShuffle(rawIds, qSeed >>> 0);
    }
  }
  return map;
}

function summarizeBanner(questions: readonly Question[]): {
  verifiedIds: string[];
  provisionalIds: string[];
  ungradedReviewOnlyIds: string[];
  selfCheckIds: string[];
  bannerCounts: MockExamBannerCounts;
  bannerNoticeVi: string | null;
} {
  const verifiedIds: string[] = [];
  const provisionalIds: string[] = [];
  const conflictingIds: string[] = [];
  const unverifiedIds: string[] = [];
  const selfCheckIds: string[] = [];

  for (const q of questions) {
    if (q.questionType === 'written_code') {
      selfCheckIds.push(q.id);
      continue;
    }
    switch (q.verificationStatus) {
      case 'VERIFIED':
        verifiedIds.push(q.id);
        break;
      case 'PROVISIONAL':
        provisionalIds.push(q.id);
        break;
      case 'CONFLICTING':
        conflictingIds.push(q.id);
        break;
      case 'UNVERIFIED':
        unverifiedIds.push(q.id);
        break;
    }
  }

  const ungradedReviewOnlyIds = [...conflictingIds, ...unverifiedIds];
  const bannerCounts: MockExamBannerCounts = {
    total: questions.length,
    verified: verifiedIds.length,
    provisional: provisionalIds.length,
    conflicting: conflictingIds.length,
    unverified: unverifiedIds.length,
    ungradedReviewOnly: ungradedReviewOnlyIds.length,
    ...(selfCheckIds.length > 0 ? { selfCheck: selfCheckIds.length } : {}),
  };

  const parts: string[] = [];
  if (provisionalIds.length > 0) {
    parts.push(`${provisionalIds.length} câu đáp án tham khảo (tách khỏi điểm đã xác minh)`);
  }
  if (conflictingIds.length > 0) {
    parts.push(`${conflictingIds.length} câu đáp án còn mâu thuẫn (chỉ tự đối chiếu)`);
  }
  if (unverifiedIds.length > 0) {
    parts.push(`${unverifiedIds.length} câu chưa đủ dữ kiện (chỉ tự đối chiếu)`);
  }
  if (selfCheckIds.length > 0) {
    parts.push(`${selfCheckIds.length} câu tự luận/viết mã (tự chấm theo barem)`);
  }

  const bannerNoticeVi =
    parts.length > 0
      ? `Đề gồm ${verifiedIds.length}/${questions.length} câu đã xác minh được chấm điểm chính thức; còn lại ${parts.join(', ')}.`
      : null;

  return {
    verifiedIds,
    provisionalIds,
    ungradedReviewOnlyIds,
    selfCheckIds,
    bannerCounts,
    bannerNoticeVi,
  };
}

/**
 * Builds a timed mock exam directly from an `OriginalExam`.
 * - Preserves original question order unless `shuffleQuestions: true`.
 * - Never includes `GENERATED_PRACTICE` items even if mistakenly referenced.
 * - Flags non-`VERIFIED` items transparently so users know which questions are review-only.
 */
export function buildMockExamFromOriginal(
  exam: OriginalExam,
  questions: readonly Question[],
  options: OriginalMockExamOptions = {},
): BuiltMockExam {
  const byId = new Map<string, Question>();
  for (const q of questions) {
    if (q.subjectId === exam.subjectId && q.sourceType !== 'GENERATED_PRACTICE') {
      byId.set(q.id, q);
    }
  }

  const resolved: Question[] = [];
  const missingQuestionIds: string[] = [];
  for (const qid of exam.questionOrder) {
    const q = byId.get(qid);
    if (q) {
      resolved.push(q);
    } else {
      missingQuestionIds.push(qid);
    }
  }

  const seed = options.seed ?? null;
  const effectiveSeed = seed ?? hashStringToSeed(`${exam.subjectId}:${exam.id}`);
  const ordered = options.shuffleQuestions
    ? seededShuffle(resolved, effectiveSeed)
    : resolved;

  const durationMinutes = Math.max(
    1,
    Math.min(
      300,
      Math.round(
        options.durationMinutesOverride ??
          exam.durationMinutes ??
          options.defaultDurationMinutes ??
          Math.max(15, Math.min(90, Math.ceil(ordered.length * 1.5))),
      ),
    ),
  );
  const durationIsEstimated =
    options.durationMinutesOverride === undefined &&
    (exam.durationMinutes === undefined || Boolean(exam.durationIsEstimated));

  const {
    verifiedIds,
    provisionalIds,
    ungradedReviewOnlyIds,
    bannerCounts,
    bannerNoticeVi,
  } = summarizeBanner(ordered);

  return {
    mode: 'original_exam',
    subjectId: exam.subjectId,
    examId: exam.id,
    title: exam.title,
    durationMinutes,
    durationIsEstimated,
    includeProvisional: provisionalIds.length > 0,
    questionOrder: ordered.map((q) => q.id),
    optionOrderByQuestion: buildOptionOrderMap(
      ordered,
      Boolean(options.shuffleOptions),
      effectiveSeed,
    ),
    verifiedIds,
    provisionalIds,
    ungradedReviewOnlyIds,
    missingQuestionIds,
    requestedCount: exam.questionOrder.length,
    actualCount: ordered.length,
    shortfallCount: missingQuestionIds.length,
    bannerCounts,
    bannerNoticeVi,
    seed: options.shuffleQuestions || options.shuffleOptions ? effectiveSeed : seed,
  };
}

/**
 * Builds a custom or blueprint mock exam strictly from `VERIFIED` questions by default.
 * When `includeProvisional: true`, `PROVISIONAL` items may also enter the pool,
 * but `CONFLICTING` and `UNVERIFIED` items are NEVER injected into auto-graded pools.
 */
export function buildCustomMockExam(
  questions: readonly Question[],
  config: CustomMockExamConfig,
): BuiltMockExam {
  const includeProvisional = Boolean(config.includeProvisional);
  const chapterFilter =
    config.chapterIds && config.chapterIds.length > 0
      ? new Set(config.chapterIds)
      : null;
  const topicFilter =
    config.topicIds && config.topicIds.length > 0 ? new Set(config.topicIds) : null;
  const difficultyList =
    config.difficulty === undefined
      ? null
      : Array.isArray(config.difficulty)
        ? config.difficulty
        : [config.difficulty];
  const difficultyFilter =
    difficultyList && difficultyList.length > 0 ? new Set(difficultyList) : null;
  const sourceTypeFilter =
    config.sourceTypes && config.sourceTypes.length > 0
      ? new Set(config.sourceTypes)
      : null;
  const questionTypeFilter =
    config.questionTypes && config.questionTypes.length > 0
      ? new Set(config.questionTypes)
      : null;
  const allowWritten = Boolean(config.includeWritten) || Boolean(questionTypeFilter?.has('written_code'));

  const rawEligible = questions.filter((q) => {
    if (q.subjectId !== config.subjectId) return false;
    if (q.questionType === 'written_code' && !allowWritten) {
      return false;
    }
    if (questionTypeFilter && !questionTypeFilter.has(q.questionType)) {
      return false;
    }
    // STRICT RULE: never silently inject CONFLICTING or UNVERIFIED into custom mock pool.
    if (q.verificationStatus === 'CONFLICTING' || q.verificationStatus === 'UNVERIFIED') {
      return false;
    }
    if (q.verificationStatus === 'PROVISIONAL' && !includeProvisional) {
      return false;
    }
    if (chapterFilter && !chapterFilter.has(q.chapterId)) return false;
    if (topicFilter && !topicFilter.has(q.topicId)) return false;
    if (difficultyFilter && !difficultyFilter.has(q.difficulty)) return false;
    if (sourceTypeFilter && !sourceTypeFilter.has(q.sourceType)) return false;
    return true;
  });
  // Collapse the 16 verified exact legacy duplicate pairs so an auto mock never co-samples duplicates.
  const { canonical: eligible } = dedupeCanonicalQuestions(rawEligible);

  const requestedCount = Math.max(0, Math.floor(config.count));
  const seed = config.seed ?? null;
  const effectiveSeed =
    seed ??
    hashStringToSeed(
      `${config.subjectId}:${requestedCount}:${config.durationMinutes}:${includeProvisional}`,
    );

  // When a deterministic seed is provided, shuffle with seededShuffle; otherwise still
  // order deterministically using effectiveSeed so results are reproducible.
  const hasQuotas =
    config.chapterQuotas !== undefined &&
    Object.keys(config.chapterQuotas).length > 0;

  let selected: Question[];
  if (hasQuotas && config.chapterQuotas) {
    const shuffledPool = seededShuffle(eligible, effectiveSeed);
    const chosenIds = new Set<string>();
    selected = [];

    // Prefer VERIFIED ahead of PROVISIONAL when satisfying chapter quotas.
    const sortedByTrust = shuffledPool.slice().sort((a, b) => {
      if (a.verificationStatus === b.verificationStatus) return 0;
      return a.verificationStatus === 'VERIFIED' ? -1 : 1;
    });

    for (const [chapterId, rawQuota] of Object.entries(config.chapterQuotas)) {
      const quota = Math.max(0, Math.floor(rawQuota));
      if (quota === 0) continue;
      let taken = 0;
      for (const q of sortedByTrust) {
        if (taken >= quota || selected.length >= requestedCount) break;
        if (q.chapterId === chapterId && !chosenIds.has(q.id)) {
          chosenIds.add(q.id);
          selected.push(q);
          taken += 1;
        }
      }
    }

    // Backfill remaining slots from unused eligible items.
    for (const q of sortedByTrust) {
      if (selected.length >= requestedCount) break;
      if (!chosenIds.has(q.id)) {
        chosenIds.add(q.id);
        selected.push(q);
      }
    }
    selected = seededShuffle(selected, (effectiveSeed ^ 0x9e3779b9) >>> 0);
  } else {
    const verifiedPool = seededShuffle(
      eligible.filter((q) => q.verificationStatus === 'VERIFIED'),
      effectiveSeed,
    );
    const provisionalPool = includeProvisional
      ? seededShuffle(
          eligible.filter((q) => q.verificationStatus === 'PROVISIONAL'),
          (effectiveSeed ^ 0x85ebca6b) >>> 0,
        )
      : [];
    const combined =
      seed !== null && includeProvisional
        ? seededShuffle([...verifiedPool, ...provisionalPool], effectiveSeed)
        : [...verifiedPool, ...provisionalPool];
    selected = combined.slice(0, requestedCount);
  }

  const durationMinutes = Math.max(
    1,
    Math.min(300, Math.round(config.durationMinutes)),
  );
  const {
    verifiedIds,
    provisionalIds,
    ungradedReviewOnlyIds,
    bannerCounts,
    bannerNoticeVi,
  } = summarizeBanner(selected);

  const shortfallCount = Math.max(0, requestedCount - selected.length);
  const mode: BuiltMockExam['mode'] = hasQuotas ? 'blueprint' : 'custom';

  const defaultTitle =
    mode === 'blueprint'
      ? `Đề thi thử theo ma trận (${selected.length} câu)`
      : `Đề thi thử tự chọn (${selected.length} câu)`;

  return {
    mode,
    subjectId: config.subjectId,
    examId: null,
    title: config.title?.trim() || defaultTitle,
    durationMinutes,
    durationIsEstimated: false,
    includeProvisional,
    questionOrder: selected.map((q) => q.id),
    optionOrderByQuestion: buildOptionOrderMap(
      selected,
      Boolean(config.shuffleOptions),
      effectiveSeed,
    ),
    verifiedIds,
    provisionalIds,
    ungradedReviewOnlyIds,
    missingQuestionIds: [],
    requestedCount,
    actualCount: selected.length,
    shortfallCount,
    bannerCounts,
    bannerNoticeVi,
    seed: effectiveSeed,
  };
}

/**
 * Builds a configurable simulated two-section mock exam (Section I: objective MCQ/short_answer
 * + Section II: written/code SELF_CHECK), primarily for IT3100 (default 45 MCQ + 2 written, 70 min;
 * configurable range 40–45 MCQ, 1–2 written, 60–70 min).
 *
 * STRICT SAFETY:
 * - Refuses to fill shortfall slots with `UNVERIFIED` or `CONFLICTING` items.
 * - Reports exact `shortfallCount`, `mcqShortfallCount`, and `writtenShortfallCount`.
 * - Clearly marks `isSimulatedConfig: true` with transparent Vietnamese disclaimer.
 */
export function buildSimulatedMockExam(
  questions: readonly Question[],
  config: SimulatedMockExamConfig,
): BuiltMockExam {
  const subjectMeta = SUBJECT_REGISTRY[config.subjectId];
  const profile = subjectMeta.mockExamProfile;
  const includeProvisional = Boolean(config.includeProvisional);

  const requestedMcq = Math.max(
    0,
    Math.floor(config.mcqCount ?? profile?.defaultMcqCount ?? 45),
  );
  const requestedWritten = Math.max(
    0,
    Math.floor(config.writtenCount ?? profile?.defaultWrittenCount ?? 2),
  );
  const durationMinutes = Math.max(
    1,
    Math.min(300, Math.round(config.durationMinutes ?? profile?.defaultDurationMinutes ?? 70)),
  );
  const chapterFilter =
    config.chapterIds && config.chapterIds.length > 0 ? new Set(config.chapterIds) : null;

  const baseSeed =
    config.seed ??
    hashStringToSeed(
      `sim:${config.subjectId}:${requestedMcq}:${requestedWritten}:${durationMinutes}:${includeProvisional}`,
    );

  // Section I: objective auto-gradable pool (STRICTLY no UNVERIFIED or CONFLICTING)
  const mcqBuilt = buildCustomMockExam(questions, {
    subjectId: config.subjectId,
    count: requestedMcq,
    durationMinutes,
    includeProvisional,
    includeWritten: false,
    ...(config.chapterIds ? { chapterIds: config.chapterIds } : {}),
    ...(config.chapterQuotas ? { chapterQuotas: config.chapterQuotas } : {}),
    shuffleOptions: config.shuffleOptions,
    seed: baseSeed,
  });

  // Section II: written/code SELF_CHECK pool (STRICTLY no UNVERIFIED or CONFLICTING)
  const writtenRaw = questions.filter((q) => {
    if (q.subjectId !== config.subjectId) return false;
    if (q.questionType !== 'written_code') return false;
    if (q.verificationStatus === 'CONFLICTING' || q.verificationStatus === 'UNVERIFIED') {
      return false;
    }
    if (q.verificationStatus === 'PROVISIONAL' && !includeProvisional) {
      return false;
    }
    if (chapterFilter && !chapterFilter.has(q.chapterId)) return false;
    return true;
  });
  const { canonical: eligibleWritten } = dedupeCanonicalQuestions(writtenRaw);
  const verifiedWritten = seededShuffle(
    eligibleWritten.filter((q) => q.verificationStatus === 'VERIFIED'),
    (baseSeed ^ 0xc2b2ae35) >>> 0,
  );
  const provisionalWritten = includeProvisional
    ? seededShuffle(
        eligibleWritten.filter((q) => q.verificationStatus === 'PROVISIONAL'),
        (baseSeed ^ 0x27d4eb2f) >>> 0,
      )
    : [];
  const selectedWritten = [...verifiedWritten, ...provisionalWritten].slice(0, requestedWritten);

  const byId = new Map(questions.map((q) => [q.id, q]));
  const selectedMcqQuestions: Question[] = [];
  for (const qid of mcqBuilt.questionOrder) {
    const q = byId.get(qid);
    if (q) selectedMcqQuestions.push(q);
  }
  const combined = [...selectedMcqQuestions, ...selectedWritten];
  const {
    verifiedIds,
    provisionalIds,
    ungradedReviewOnlyIds,
    selfCheckIds,
    bannerCounts,
    bannerNoticeVi,
  } = summarizeBanner(combined);

  const mcqShortfallCount = Math.max(0, requestedMcq - selectedMcqQuestions.length);
  const writtenShortfallCount = Math.max(0, requestedWritten - selectedWritten.length);
  const requestedCount = requestedMcq + requestedWritten;
  const shortfallCount = mcqShortfallCount + writtenShortfallCount;

  const defaultTitle =
    selectedWritten.length > 0
      ? `Đề thi thử mô phỏng ${subjectMeta.courseCode} (${selectedMcqQuestions.length} TN + ${selectedWritten.length} Tự luận · ${durationMinutes} phút)`
      : `Đề thi thử mô phỏng ${subjectMeta.courseCode} (${selectedMcqQuestions.length} câu · ${durationMinutes} phút)`;

  return {
    mode: 'blueprint',
    subjectId: config.subjectId,
    examId: null,
    title: config.title?.trim() || defaultTitle,
    durationMinutes,
    durationIsEstimated: false,
    includeProvisional,
    isSimulatedConfig: true,
    simulatedDisclaimerVi:
      profile?.disclaimerVi ??
      'Cấu hình đề thi thử mô phỏng để tự luyện (không thay thế cấu trúc đề chính thức của giảng viên).',
    questionOrder: combined.map((q) => q.id),
    mcqQuestionIds: selectedMcqQuestions.map((q) => q.id),
    writtenQuestionIds: selectedWritten.map((q) => q.id),
    optionOrderByQuestion: buildOptionOrderMap(
      combined,
      Boolean(config.shuffleOptions),
      baseSeed,
    ),
    verifiedIds,
    provisionalIds,
    ungradedReviewOnlyIds,
    selfCheckIds,
    missingQuestionIds: [],
    requestedCount,
    actualCount: combined.length,
    shortfallCount,
    mcqShortfallCount,
    writtenShortfallCount,
    bannerCounts,
    bannerNoticeVi,
    seed: baseSeed,
  };
}

/**
 * Instantiates a Dexie-ready `ExamAttemptRecord` with wall-clock `deadlineAt`
 * (`endsAtMs`) so reloading the browser always recovers accurate remaining time.
 */
export function createExamAttemptRecord(
  built: BuiltMockExam,
  options: {
    attemptId?: string;
    accessMode?: ExamAccessMode;
    nowMs?: number;
  } = {},
): ExamAttemptRecord {
  const nowMs = options.nowMs ?? Date.now();
  const endsAtMs = nowMs + built.durationMinutes * 60_000;
  return {
    attemptId: options.attemptId ?? createRuntimeId(`att-${built.subjectId}`),
    subjectId: built.subjectId,
    revision: 1,
    mistakesSynced: false,
    mode: built.mode,
    examId: built.examId,
    title: built.title,
    accessMode: options.accessMode ?? 'strict_exam',
    status: 'in_progress',
    includeProvisional: built.includeProvisional,
    durationMinutes: built.durationMinutes,
    startedAt: nowMs,
    deadlineAt: endsAtMs,
    questionOrder: built.questionOrder.slice(),
    activeQuestionId: built.questionOrder[0] ?? null,
    flaggedQuestionIds: [],
    answers: {},
    updatedAt: nowMs,
  };
}

/**
 * Computes reload-safe wall-clock countdown state from an attempt's `endsAtMs` (`deadlineAt`).
 */
export function getExamCountdownState(
  endsAtMs: number,
  nowMs: number = Date.now(),
): ExamCountdownState {
  const remainingSeconds = computeRemainingSeconds(endsAtMs, nowMs);
  return {
    endsAtMs,
    remainingSeconds,
    formatted: formatDurationSeconds(remainingSeconds),
    isWarning5m: remainingSeconds > 0 && remainingSeconds <= 300,
    isUrgent1m: remainingSeconds > 0 && remainingSeconds <= 60,
    shouldAutoSubmit: remainingSeconds <= 0,
  };
}

/**
 * Evaluates a mock exam attempt against current subject questions and chapters,
 * producing both an extended UI report and a schema-valid `ExamScoreSnapshot`.
 */
export function evaluateExamAttempt(
  attempt: ExamAttemptRecord,
  questions: readonly Question[],
  chapters: readonly Chapter[],
  submittedAtMs?: number,
): EvaluatedExamReport {
  const questionById = new Map<string, Question>();
  for (const q of questions) {
    if (q.subjectId === attempt.subjectId) {
      questionById.set(q.id, q);
    }
  }

  const orderedQuestions: Question[] = [];
  for (const qid of attempt.questionOrder) {
    const q = questionById.get(qid);
    if (q) orderedQuestions.push(q);
  }

  const scorecard = computeScorecard(orderedQuestions, attempt.answers, attempt.textAnswers);
  const endTimestamp = submittedAtMs ?? attempt.submittedAt ?? Date.now();
  const maxDurationSeconds = attempt.durationMinutes * 60;
  const rawElapsed = Math.max(0, Math.floor((endTimestamp - attempt.startedAt) / 1000));
  const elapsedSeconds = Math.min(rawElapsed, maxDurationSeconds);

  const chapterMeta = new Map<string, Chapter>();
  for (const ch of chapters) {
    if (ch.subjectId === attempt.subjectId) {
      chapterMeta.set(ch.id, ch);
    }
  }

  const byChapter: Record<string, ExamChapterBreakdown> = {};
  const wrongByChapter = new Map<string, string[]>();
  const perQuestion: Record<string, ExamQuestionScoreSnapshot> = {};
  const wrongQuestionIds: string[] = [];
  const provisionalMismatchIds: string[] = [];
  const conflictingIds: string[] = [];
  const unverifiedIds: string[] = [];
  const staleContractQuestionIds: string[] = [];

  const previousPerQuestion = attempt.snapshot?.perQuestion;

  for (let i = 0; i < orderedQuestions.length; i += 1) {
    const q = orderedQuestions[i];
    const res = scorecard.results[i];
    if (!q || !res) continue;

    if (previousPerQuestion && previousPerQuestion[q.id]) {
      const staleness = detectAnswerContractStaleness(q, previousPerQuestion[q.id]);
      if (staleness.isStale) {
        staleContractQuestionIds.push(q.id);
      }
    }

    perQuestion[q.id] = {
      questionId: q.id,
      ...(q.questionType !== 'single_choice' ? { questionType: q.questionType } : {}),
      selectedOptionIds: res.selectedOptionIds,
      ...(res.textAnswer !== undefined ? { textAnswer: res.textAnswer } : {}),
      verificationStatus: q.verificationStatus,
      verdict: res.verdict,
      countedInOfficialScore: res.countsTowardOfficialScore,
      countedInProvisionalScore: res.countsTowardProvisionalScore,
      answerContractVersion: q.answerContractVersion,
    };

    const bucket = (byChapter[q.chapterId] ??= {
      total: 0,
      verifiedTotal: 0,
      verifiedCorrect: 0,
      provisionalTotal: 0,
      provisionalMatch: 0,
      ungradedTotal: 0,
      blank: 0,
    });
    bucket.total += 1;
    if (!res.isAnswered) {
      bucket.blank += 1;
    }

    if (res.gradingMode === 'SELF_CHECK') {
      bucket.ungradedTotal += 1;
    } else if (q.verificationStatus === 'VERIFIED') {
      bucket.verifiedTotal += 1;
      if (res.outcome === 'CORRECT') {
        bucket.verifiedCorrect += 1;
      } else if (res.outcome === 'INCORRECT') {
        wrongQuestionIds.push(q.id);
        const list = wrongByChapter.get(q.chapterId) ?? [];
        list.push(q.id);
        wrongByChapter.set(q.chapterId, list);
      }
    } else if (q.verificationStatus === 'PROVISIONAL') {
      bucket.provisionalTotal += 1;
      if (res.outcome === 'PROVISIONAL_MATCH') {
        bucket.provisionalMatch += 1;
      } else if (res.outcome === 'PROVISIONAL_MISMATCH') {
        provisionalMismatchIds.push(q.id);
      }
    } else if (q.verificationStatus === 'CONFLICTING') {
      bucket.ungradedTotal += 1;
      conflictingIds.push(q.id);
    } else {
      bucket.ungradedTotal += 1;
      unverifiedIds.push(q.id);
    }
  }

  const chapterBreakdown: EvaluatedChapterRow[] = Object.entries(byChapter)
    .map(([chapterId, stats]) => {
      const meta = chapterMeta.get(chapterId);
      return {
        ...stats,
        chapterId,
        chapterTitle: meta?.title ?? chapterId,
        chapterOrder: meta?.order ?? Number.MAX_SAFE_INTEGER,
        verifiedPercent:
          stats.verifiedTotal > 0
            ? roundOne((stats.verifiedCorrect / stats.verifiedTotal) * 100)
            : null,
        provisionalPercent:
          stats.provisionalTotal > 0
            ? roundOne((stats.provisionalMatch / stats.provisionalTotal) * 100)
            : null,
        wrongQuestionIds: wrongByChapter.get(chapterId) ?? [],
      };
    })
    .sort((a, b) => a.chapterOrder - b.chapterOrder || a.chapterId.localeCompare(b.chapterId));

  const snapshot: ExamScoreSnapshot = {
    totalQuestions: scorecard.totalQuestions,
    answeredCount: scorecard.answeredCount,
    blankCount: scorecard.unansweredCount,
    verifiedTotal: scorecard.verifiedTotal,
    verifiedCorrect: scorecard.verifiedCorrect,
    verifiedIncorrect: scorecard.verifiedWrong,
    verifiedBlank: scorecard.verifiedUnanswered,
    officialAccuracyPercent: scorecard.verifiedPercent,
    provisionalTotal: scorecard.provisionalTotal,
    provisionalMatch: scorecard.provisionalMatched,
    provisionalMismatch: scorecard.provisionalMismatched,
    provisionalBlank: scorecard.provisionalUnanswered,
    provisionalAccuracyPercent: scorecard.provisionalPercent,
    conflictingCount: scorecard.conflictingCount,
    unverifiedCount: scorecard.unverifiedCount,
    ...(scorecard.selfCheckCount > 0 ? { selfCheckCount: scorecard.selfCheckCount } : {}),
    ...(scorecard.writtenAnsweredCount > 0
      ? { writtenAnsweredCount: scorecard.writtenAnsweredCount }
      : {}),
    elapsedSeconds,
    byChapter,
    perQuestion,
  };

  const totalExcluded = conflictingIds.length + unverifiedIds.length;
  const noteVi =
    totalExcluded > 0
      ? `Đã loại trừ ${totalExcluded} câu (${conflictingIds.length} đáp án còn mâu thuẫn, ${unverifiedIds.length} chưa đủ dữ kiện) khỏi điểm chính thức để tránh chấm sai.`
      : null;

  return {
    attemptId: attempt.attemptId,
    subjectId: attempt.subjectId,
    title: attempt.title,
    mode: attempt.mode,
    examId: attempt.examId,
    elapsedSeconds,
    scorecard,
    snapshot,
    chapterBreakdown,
    wrongQuestionIds,
    provisionalMismatchIds,
    ungradedExcluded: {
      conflictingIds,
      unverifiedIds,
      totalExcluded,
      noteVi,
    },
    staleContractQuestionIds,
  };
}

function verdictToOutcome(verdict: ExamQuestionScoreSnapshot['verdict']): GradeOutcome {
  switch (verdict) {
    case 'correct':
      return 'CORRECT';
    case 'incorrect':
      return 'INCORRECT';
    case 'provisional_match':
      return 'PROVISIONAL_MATCH';
    case 'provisional_mismatch':
      return 'PROVISIONAL_MISMATCH';
    case 'ungraded_conflicting':
      return 'UNGRADED_CONFLICTING';
    case 'ungraded_unverified':
      return 'UNGRADED_UNVERIFIED';
    case 'self_check_pending':
    case 'self_checked_correct':
    case 'self_checked_partial':
    case 'self_checked_incorrect':
      return 'SELF_CHECK';
    default:
      return 'UNANSWERED';
  }
}

function roundTwo(value: number): number {
  const rounded = Math.round(value * 100) / 100;
  return rounded === 0 ? 0 : rounded;
}

/**
 * Reconstructs a closed attempt's `EvaluatedExamReport` strictly from its persisted
 * `attempt.snapshot` so updating answer keys in a newer content pack never silently
 * alters historical mock exam scores. Still detects `staleContractQuestionIds` for
 * transparent user notification and optional read-only comparison.
 */
export function buildReportFromSnapshot(
  attempt: ExamAttemptRecord,
  questions: readonly Question[],
  chapters: readonly Chapter[],
): EvaluatedExamReport {
  const snap = attempt.snapshot;
  if (!snap) {
    return evaluateExamAttempt(attempt, questions, chapters, attempt.submittedAt);
  }

  const questionById = new Map<string, Question>();
  for (const q of questions) {
    if (q.subjectId === attempt.subjectId) {
      questionById.set(q.id, q);
    }
  }
  const chapterMeta = new Map<string, Chapter>();
  for (const ch of chapters) {
    if (ch.subjectId === attempt.subjectId) {
      chapterMeta.set(ch.id, ch);
    }
  }

  const orderedQuestions: Question[] = [];
  for (const qid of attempt.questionOrder) {
    const q = questionById.get(qid);
    if (q) orderedQuestions.push(q);
  }
  const liveScorecard = computeScorecard(orderedQuestions, attempt.answers, attempt.textAnswers);
  const liveById = new Map(liveScorecard.results.map((r) => [r.questionId, r]));

  const results: QuestionGradeResult[] = [];
  const wrongByChapter = new Map<string, string[]>();
  const wrongQuestionIds: string[] = [];
  const provisionalMismatchIds: string[] = [];
  const conflictingIds: string[] = [];
  const unverifiedIds: string[] = [];
  const staleContractQuestionIds: string[] = [];

  for (const q of orderedQuestions) {
    const saved = snap.perQuestion[q.id];
    const live = liveById.get(q.id);
    if (!saved) {
      if (live) results.push(live);
      continue;
    }

    const staleness = detectAnswerContractStaleness(q, saved);
    if (staleness.isStale) {
      staleContractQuestionIds.push(q.id);
    }

    const outcome = verdictToOutcome(saved.verdict);
    if (saved.verificationStatus === 'VERIFIED' && outcome === 'INCORRECT') {
      wrongQuestionIds.push(q.id);
      const list = wrongByChapter.get(q.chapterId) ?? [];
      list.push(q.id);
      wrongByChapter.set(q.chapterId, list);
    } else if (saved.verificationStatus === 'PROVISIONAL' && outcome === 'PROVISIONAL_MISMATCH') {
      provisionalMismatchIds.push(q.id);
    } else if (saved.verificationStatus === 'CONFLICTING') {
      conflictingIds.push(q.id);
    } else if (saved.verificationStatus === 'UNVERIFIED') {
      unverifiedIds.push(q.id);
    }

    if (!staleness.isStale && live) {
      results.push(live);
    } else {
      const selectedOptionIds = saved.selectedOptionIds.slice();
      results.push({
        questionId: q.id,
        questionType: q.questionType,
        gradingMode:
          q.questionType === 'written_code'
            ? 'SELF_CHECK'
            : saved.verificationStatus === 'VERIFIED' || saved.verificationStatus === 'PROVISIONAL'
              ? 'AUTO_OBJECTIVE'
              : 'UNGRADED',
        verificationStatus: saved.verificationStatus,
        selectedOptionIds,
        ...(saved.textAnswer !== undefined ? { textAnswer: saved.textAnswer } : {}),
        invalidOptionIds: [],
        correctOptionIds: q.correctOptionIds.slice(),
        isAnswered:
          selectedOptionIds.length > 0 || (saved.textAnswer?.trim().length ?? 0) > 0,
        outcome,
        verdict: outcomeToVerdict(outcome),
        countsTowardOfficialScore: saved.countedInOfficialScore,
        countsTowardProvisionalScore: saved.countedInProvisionalScore,
        isOfficialPointAwarded:
          saved.verificationStatus === 'VERIFIED' && outcome === 'CORRECT',
        isProvisionalMatch:
          saved.verificationStatus === 'PROVISIONAL' && outcome === 'PROVISIONAL_MATCH',
        shouldRecordMistake:
          saved.verificationStatus === 'VERIFIED' && outcome === 'INCORRECT',
        diagnostic: {
          matched: [],
          missed: [],
          extra: [],
          isExactMatch: outcome === 'CORRECT' || outcome === 'PROVISIONAL_MATCH',
          isPartial: false,
        },
        answerContractVersion: saved.answerContractVersion,
        messageVi:
          staleness.reasonVi ??
          'Kết quả được giữ nguyên theo đáp án tại thời điểm nộp bài.',
      });
    }
  }

  const combinedTotal = snap.verifiedTotal + snap.provisionalTotal;
  const scorecard: ScorecardSummary = {
    totalQuestions: snap.totalQuestions,
    answeredCount: snap.answeredCount,
    unansweredCount: snap.blankCount,
    verifiedTotal: snap.verifiedTotal,
    verifiedCorrect: snap.verifiedCorrect,
    verifiedWrong: snap.verifiedIncorrect,
    verifiedUnanswered: snap.verifiedBlank,
    verifiedPercent: snap.officialAccuracyPercent,
    provisionalTotal: snap.provisionalTotal,
    provisionalMatched: snap.provisionalMatch,
    provisionalMismatched: snap.provisionalMismatch,
    provisionalUnanswered: snap.provisionalBlank,
    provisionalPercent: snap.provisionalAccuracyPercent,
    conflictingCount: snap.conflictingCount,
    unverifiedCount: snap.unverifiedCount,
    ungradedTotal: snap.conflictingCount + snap.unverifiedCount,
    selfCheckCount: snap.selfCheckCount ?? 0,
    writtenAnsweredCount: snap.writtenAnsweredCount ?? 0,
    simulatedScaleOfficial: {
      score:
        snap.verifiedTotal > 0 ? roundTwo((snap.verifiedCorrect / snap.verifiedTotal) * 10) : null,
      maxScore: 10,
      isSimulatedScale: true,
      basis: 'VERIFIED_ONLY',
      noteVi:
        snap.verifiedTotal > 0
          ? `Thang điểm 10 mô phỏng (chia đều trên ${snap.verifiedTotal} câu ĐÃ XÁC MINH tại thời điểm nộp bài, không phải biểu điểm chính thức của giảng viên).`
          : 'Không có câu đã xác minh để quy đổi thang 10 mô phỏng.',
    },
    simulatedScaleIndicative:
      snap.provisionalTotal > 0 && combinedTotal > 0
        ? {
            score: roundTwo(
              ((snap.verifiedCorrect + snap.provisionalMatch) / combinedTotal) * 10,
            ),
            maxScore: 10,
            isSimulatedScale: true,
            basis: 'VERIFIED_PLUS_PROVISIONAL',
            noteVi: `Thang 10 mô phỏng mở rộng (gồm ${snap.verifiedTotal} câu đã xác minh + ${snap.provisionalTotal} câu đáp án tham khảo tại thời điểm nộp bài).`,
          }
        : null,
    results,
  };

  const chapterBreakdown: EvaluatedChapterRow[] = Object.entries(snap.byChapter)
    .map(([chapterId, stats]) => {
      const meta = chapterMeta.get(chapterId);
      return {
        ...stats,
        chapterId,
        chapterTitle: meta?.title ?? chapterId,
        chapterOrder: meta?.order ?? Number.MAX_SAFE_INTEGER,
        verifiedPercent:
          stats.verifiedTotal > 0
            ? roundOne((stats.verifiedCorrect / stats.verifiedTotal) * 100)
            : null,
        provisionalPercent:
          stats.provisionalTotal > 0
            ? roundOne((stats.provisionalMatch / stats.provisionalTotal) * 100)
            : null,
        wrongQuestionIds: wrongByChapter.get(chapterId) ?? [],
      };
    })
    .sort((a, b) => a.chapterOrder - b.chapterOrder || a.chapterId.localeCompare(b.chapterId));

  const totalExcluded = snap.conflictingCount + snap.unverifiedCount;
  const noteVi =
    totalExcluded > 0
      ? `Đã loại trừ ${totalExcluded} câu (${snap.conflictingCount} đáp án còn mâu thuẫn, ${snap.unverifiedCount} chưa đủ dữ kiện) khỏi điểm chính thức để tránh chấm sai.`
      : null;

  return {
    attemptId: attempt.attemptId,
    subjectId: attempt.subjectId,
    title: attempt.title,
    mode: attempt.mode,
    examId: attempt.examId,
    elapsedSeconds: snap.elapsedSeconds,
    scorecard,
    snapshot: snap,
    chapterBreakdown,
    wrongQuestionIds,
    provisionalMismatchIds,
    ungradedExcluded: {
      conflictingIds,
      unverifiedIds,
      totalExcluded,
      noteVi,
    },
    staleContractQuestionIds,
  };
}

function extractSnapshot(
  input: EvaluatedExamReport | ExamScoreSnapshot,
): ExamScoreSnapshot {
  return 'snapshot' in input ? input.snapshot : input;
}

/**
 * Compares two evaluated mock exam attempts (current vs previous) for history
 * delta displays across overall official score, time spent, and chapter accuracy.
 */
export function compareExamAttempts(
  currentInput: EvaluatedExamReport | ExamScoreSnapshot,
  previousInput: EvaluatedExamReport | ExamScoreSnapshot,
): ExamAttemptComparison {
  const current = extractSnapshot(currentInput);
  const previous = extractSnapshot(previousInput);

  const deltaOfficialPercent =
    current.officialAccuracyPercent !== null &&
    previous.officialAccuracyPercent !== null
      ? roundOne(current.officialAccuracyPercent - previous.officialAccuracyPercent)
      : null;

  const allChapterIds = Array.from(
    new Set([...Object.keys(current.byChapter), ...Object.keys(previous.byChapter)]),
  ).sort();

  const improvedChapters: ChapterDeltaRow[] = [];
  const regressedChapters: ChapterDeltaRow[] = [];
  const unchangedChapters: ChapterDeltaRow[] = [];

  for (const chapterId of allChapterIds) {
    const curStats = current.byChapter[chapterId];
    const prevStats = previous.byChapter[chapterId];
    const curPct =
      curStats && curStats.verifiedTotal > 0
        ? roundOne((curStats.verifiedCorrect / curStats.verifiedTotal) * 100)
        : null;
    const prevPct =
      prevStats && prevStats.verifiedTotal > 0
        ? roundOne((prevStats.verifiedCorrect / prevStats.verifiedTotal) * 100)
        : null;
    const delta = curPct !== null && prevPct !== null ? roundOne(curPct - prevPct) : null;

    const row: ChapterDeltaRow = {
      chapterId,
      currentPercent: curPct,
      previousPercent: prevPct,
      deltaPercent: delta,
    };

    if (delta === null || delta === 0) {
      unchangedChapters.push(row);
    } else if (delta > 0) {
      improvedChapters.push(row);
    } else {
      regressedChapters.push(row);
    }
  }

  return {
    currentOfficialPercent: current.officialAccuracyPercent,
    previousOfficialPercent: previous.officialAccuracyPercent,
    deltaOfficialPercent,
    deltaVerifiedCorrect: current.verifiedCorrect - previous.verifiedCorrect,
    deltaVerifiedTotal: current.verifiedTotal - previous.verifiedTotal,
    deltaElapsedSeconds: current.elapsedSeconds - previous.elapsedSeconds,
    improvedChapters,
    regressedChapters,
    unchangedChapters,
  };
}
