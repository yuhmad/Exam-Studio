import type {
  Question,
  QuestionCheckVerdict,
  QuestionDraftRecord,
  QuestionProgressRecord,
  QuestionType,
  VerificationStatus,
} from '../types';

export type GradeOutcome =
  | 'CORRECT'
  | 'INCORRECT'
  | 'PROVISIONAL_MATCH'
  | 'PROVISIONAL_MISMATCH'
  | 'UNGRADED_CONFLICTING'
  | 'UNGRADED_UNVERIFIED'
  | 'UNANSWERED';

export interface MultiChoiceDiagnostic {
  /** Selected option IDs that match the reference answer set. */
  matched: string[];
  /** Reference correct option IDs omitted by the user. */
  missed: string[];
  /** Selected option IDs not in the reference answer set. */
  extra: string[];
  /** True only when user selected the exact reference set with no misses or extras. */
  isExactMatch: boolean;
  /** True when user got at least one match on a multiple_choice item without an exact match. */
  isPartial: boolean;
}

export interface QuestionGradeResult {
  questionId: string;
  questionType: QuestionType;
  verificationStatus: VerificationStatus;
  /** Deduplicated valid option IDs chosen by the user. */
  selectedOptionIds: string[];
  /** Any unrecognized option IDs dropped before evaluation (e.g. from stale drafts). */
  invalidOptionIds: string[];
  /** Reference answer option IDs (empty for ungraded CONFLICTING/UNVERIFIED items). */
  correctOptionIds: string[];
  isAnswered: boolean;
  outcome: GradeOutcome;
  /** Lowercase verdict compatible with Dexie persistence & backup schemas. */
  verdict: QuestionCheckVerdict | 'unanswered';
  /** True ONLY when `verificationStatus === 'VERIFIED'`. */
  countsTowardOfficialScore: boolean;
  /** True ONLY when `verificationStatus === 'PROVISIONAL'`. */
  countsTowardProvisionalScore: boolean;
  /** True ONLY for VERIFIED exact matches. Never awards partial official points. */
  isOfficialPointAwarded: boolean;
  /** True ONLY for PROVISIONAL exact matches (indicative reference only). */
  isProvisionalMatch: boolean;
  /** True ONLY for VERIFIED incorrect answers. Never penalizes UNVERIFIED/CONFLICTING. */
  shouldRecordMistake: boolean;
  diagnostic: MultiChoiceDiagnostic;
  answerContractVersion: number;
  messageVi: string;
}

export interface SimulatedTenPointScale {
  score: number | null;
  maxScore: 10;
  /** Always true: Exam Studio never presents simulated scores as official lecturer rubrics. */
  isSimulatedScale: true;
  basis: 'VERIFIED_ONLY' | 'VERIFIED_PLUS_PROVISIONAL';
  noteVi: string;
}

export interface ScorecardSummary {
  totalQuestions: number;
  answeredCount: number;
  unansweredCount: number;
  verifiedTotal: number;
  verifiedCorrect: number;
  verifiedWrong: number;
  verifiedUnanswered: number;
  verifiedPercent: number | null;
  provisionalTotal: number;
  provisionalMatched: number;
  provisionalMismatched: number;
  provisionalUnanswered: number;
  provisionalPercent: number | null;
  conflictingCount: number;
  unverifiedCount: number;
  ungradedTotal: number;
  simulatedScaleOfficial: SimulatedTenPointScale;
  simulatedScaleIndicative: SimulatedTenPointScale | null;
  results: QuestionGradeResult[];
}

export interface ContractStalenessResult {
  questionId: string;
  isStale: boolean;
  savedVersion: number | null;
  currentVersion: number;
  reasonVi: string | null;
}

function roundToOneDecimal(value: number): number {
  const rounded = Math.round(value * 10) / 10;
  return rounded === 0 ? 0 : rounded;
}

function roundToTwoDecimals(value: number): number {
  const rounded = Math.round(value * 100) / 100;
  return rounded === 0 ? 0 : rounded;
}

/**
 * Maps engine `GradeOutcome` to the persisted lowercase `QuestionCheckVerdict`.
 */
export function outcomeToVerdict(
  outcome: GradeOutcome,
): QuestionCheckVerdict | 'unanswered' {
  switch (outcome) {
    case 'CORRECT':
      return 'correct';
    case 'INCORRECT':
      return 'incorrect';
    case 'PROVISIONAL_MATCH':
      return 'provisional_match';
    case 'PROVISIONAL_MISMATCH':
      return 'provisional_mismatch';
    case 'UNGRADED_CONFLICTING':
      return 'ungraded_conflicting';
    case 'UNGRADED_UNVERIFIED':
      return 'ungraded_unverified';
    case 'UNANSWERED':
      return 'unanswered';
  }
}

function computeDiagnostic(
  questionType: QuestionType,
  selected: readonly string[],
  expected: readonly string[],
): MultiChoiceDiagnostic {
  const selectedSet = new Set(selected);
  const expectedSet = new Set(expected);

  const matched = expected.filter((id) => selectedSet.has(id));
  const missed = expected.filter((id) => !selectedSet.has(id));
  const extra = selected.filter((id) => !expectedSet.has(id));

  const validCardinality =
    questionType === 'multiple_choice'
      ? expected.length > 0
      : expected.length === 1 && selected.length === 1;

  const isExactMatch =
    validCardinality &&
    matched.length === expectedSet.size &&
    missed.length === 0 &&
    extra.length === 0;

  const isPartial =
    questionType === 'multiple_choice' && !isExactMatch && matched.length > 0;

  return { matched, missed, extra, isExactMatch, isPartial };
}

function partitionSelectedOptions(
  question: Question,
  rawSelected: readonly string[],
): { valid: string[]; invalid: string[] } {
  const knownOptionIds = new Set(question.options.map((opt) => opt.id));
  const seen = new Set<string>();
  const valid: string[] = [];
  const invalid: string[] = [];

  for (const id of rawSelected) {
    if (seen.has(id)) continue;
    seen.add(id);
    if (knownOptionIds.has(id)) {
      valid.push(id);
    } else {
      invalid.push(id);
    }
  }
  return { valid, invalid };
}

/**
 * Grades a single question (practice or mock exam) according to the strict
 * 4-tier verification contract:
 * - `VERIFIED`: officially auto-graded (exact set match only; no fake partial points).
 * - `PROVISIONAL`: indicative comparison only, excluded from official score.
 * - `CONFLICTING` / `UNVERIFIED`: NEVER auto-graded or penalized.
 */
export function gradeQuestion(
  question: Question,
  rawSelectedOptionIds: readonly string[],
): QuestionGradeResult {
  const { valid: selectedOptionIds, invalid: invalidOptionIds } =
    partitionSelectedOptions(question, rawSelectedOptionIds);
  const isAnswered = selectedOptionIds.length > 0;

  if (question.verificationStatus === 'CONFLICTING') {
    const competingCount = question.answerProvenance.competingAnswers?.length ?? 0;
    return {
      questionId: question.id,
      questionType: question.questionType,
      verificationStatus: 'CONFLICTING',
      selectedOptionIds,
      invalidOptionIds,
      correctOptionIds: [],
      isAnswered,
      outcome: 'UNGRADED_CONFLICTING',
      verdict: 'ungraded_conflicting',
      countsTowardOfficialScore: false,
      countsTowardProvisionalScore: false,
      isOfficialPointAwarded: false,
      isProvisionalMatch: false,
      shouldRecordMistake: false,
      diagnostic: {
        matched: [],
        missed: [],
        extra: [],
        isExactMatch: false,
        isPartial: false,
      },
      answerContractVersion: question.answerContractVersion,
      messageVi:
        competingCount >= 2
          ? `Không chấm điểm tự động: có ${competingCount} nguồn đáp án mâu thuẫn. Vui lòng đối chiếu phân tích và tài liệu gốc.`
          : 'Không chấm điểm tự động: các nguồn đáp án mâu thuẫn. Vui lòng đối chiếu tài liệu gốc.',
    };
  }

  if (question.verificationStatus === 'UNVERIFIED') {
    return {
      questionId: question.id,
      questionType: question.questionType,
      verificationStatus: 'UNVERIFIED',
      selectedOptionIds,
      invalidOptionIds,
      correctOptionIds: [],
      isAnswered,
      outcome: 'UNGRADED_UNVERIFIED',
      verdict: 'ungraded_unverified',
      countsTowardOfficialScore: false,
      countsTowardProvisionalScore: false,
      isOfficialPointAwarded: false,
      isProvisionalMatch: false,
      shouldRecordMistake: false,
      diagnostic: {
        matched: [],
        missed: [],
        extra: [],
        isExactMatch: false,
        isPartial: false,
      },
      answerContractVersion: question.answerContractVersion,
      messageVi:
        'Không chấm điểm tự động: câu hỏi chưa đủ dữ kiện hoặc chưa có đáp án xác minh. Chỉ dùng để tự luyện và tra cứu tài liệu gốc.',
    };
  }

  const expected = question.correctOptionIds.slice();
  const diagnostic = computeDiagnostic(
    question.questionType,
    selectedOptionIds,
    expected,
  );

  if (question.verificationStatus === 'VERIFIED') {
    if (!isAnswered) {
      return {
        questionId: question.id,
        questionType: question.questionType,
        verificationStatus: 'VERIFIED',
        selectedOptionIds,
        invalidOptionIds,
        correctOptionIds: expected,
        isAnswered: false,
        outcome: 'UNANSWERED',
        verdict: 'unanswered',
        countsTowardOfficialScore: true,
        countsTowardProvisionalScore: false,
        isOfficialPointAwarded: false,
        isProvisionalMatch: false,
        shouldRecordMistake: false,
        diagnostic,
        answerContractVersion: question.answerContractVersion,
        messageVi: 'Chưa chọn đáp án.',
      };
    }

    if (diagnostic.isExactMatch) {
      return {
        questionId: question.id,
        questionType: question.questionType,
        verificationStatus: 'VERIFIED',
        selectedOptionIds,
        invalidOptionIds,
        correctOptionIds: expected,
        isAnswered: true,
        outcome: 'CORRECT',
        verdict: 'correct',
        countsTowardOfficialScore: true,
        countsTowardProvisionalScore: false,
        isOfficialPointAwarded: true,
        isProvisionalMatch: false,
        shouldRecordMistake: false,
        diagnostic,
        answerContractVersion: question.answerContractVersion,
        messageVi: 'Chính xác (đối chiếu đáp án đã xác minh).',
      };
    }

    const partialSuffix = diagnostic.isPartial
      ? ` Chọn đúng ${diagnostic.matched.length}/${expected.length} ý, thiếu ${diagnostic.missed.length}, dư ${diagnostic.extra.length} (chỉ tính điểm khi khớp toàn bộ).`
      : '';

    return {
      questionId: question.id,
      questionType: question.questionType,
      verificationStatus: 'VERIFIED',
      selectedOptionIds,
      invalidOptionIds,
      correctOptionIds: expected,
      isAnswered: true,
      outcome: 'INCORRECT',
      verdict: 'incorrect',
      countsTowardOfficialScore: true,
      countsTowardProvisionalScore: false,
      isOfficialPointAwarded: false,
      isProvisionalMatch: false,
      shouldRecordMistake: true,
      diagnostic,
      answerContractVersion: question.answerContractVersion,
      messageVi: `Chưa chính xác.${partialSuffix}`,
    };
  }

  // PROVISIONAL (indicative comparison only — strictly excluded from official score)
  if (!isAnswered) {
    return {
      questionId: question.id,
      questionType: question.questionType,
      verificationStatus: 'PROVISIONAL',
      selectedOptionIds,
      invalidOptionIds,
      correctOptionIds: expected,
      isAnswered: false,
      outcome: 'UNANSWERED',
      verdict: 'unanswered',
      countsTowardOfficialScore: false,
      countsTowardProvisionalScore: true,
      isOfficialPointAwarded: false,
      isProvisionalMatch: false,
      shouldRecordMistake: false,
      diagnostic,
      answerContractVersion: question.answerContractVersion,
      messageVi: 'Chưa chọn đáp án (đáp án tham khảo, không tính vào điểm đã xác minh).',
    };
  }

  if (diagnostic.isExactMatch) {
    return {
      questionId: question.id,
      questionType: question.questionType,
      verificationStatus: 'PROVISIONAL',
      selectedOptionIds,
      invalidOptionIds,
      correctOptionIds: expected,
      isAnswered: true,
      outcome: 'PROVISIONAL_MATCH',
      verdict: 'provisional_match',
      countsTowardOfficialScore: false,
      countsTowardProvisionalScore: true,
      isOfficialPointAwarded: false,
      isProvisionalMatch: true,
      shouldRecordMistake: false,
      diagnostic,
      answerContractVersion: question.answerContractVersion,
      messageVi:
        'Khớp đáp án tham khảo (tách riêng khỏi điểm đã xác minh).',
    };
  }

  const partialSuffix = diagnostic.isPartial
    ? ` Khớp ${diagnostic.matched.length}/${expected.length} ý, thiếu ${diagnostic.missed.length}, dư ${diagnostic.extra.length}.`
    : '';

  return {
    questionId: question.id,
    questionType: question.questionType,
    verificationStatus: 'PROVISIONAL',
    selectedOptionIds,
    invalidOptionIds,
    correctOptionIds: expected,
    isAnswered: true,
    outcome: 'PROVISIONAL_MISMATCH',
    verdict: 'provisional_mismatch',
    countsTowardOfficialScore: false,
    countsTowardProvisionalScore: true,
    isOfficialPointAwarded: false,
    isProvisionalMatch: false,
    shouldRecordMistake: false,
    diagnostic,
    answerContractVersion: question.answerContractVersion,
    messageVi: `Khác đáp án tham khảo (không tính vào điểm đã xác minh; nên kiểm tra lại slide nguồn).${partialSuffix}`,
  };
}

/**
 * Computes a separated scorecard across a list of questions, strictly isolating
 * `VERIFIED` official totals from `PROVISIONAL`, `CONFLICTING`, and `UNVERIFIED`.
 */
export function computeScorecard(
  questions: readonly Question[],
  answers: Readonly<Record<string, readonly string[]>>,
): ScorecardSummary {
  const results: QuestionGradeResult[] = [];
  let answeredCount = 0;
  let verifiedTotal = 0;
  let verifiedCorrect = 0;
  let verifiedWrong = 0;
  let verifiedUnanswered = 0;
  let provisionalTotal = 0;
  let provisionalMatched = 0;
  let provisionalMismatched = 0;
  let provisionalUnanswered = 0;
  let conflictingCount = 0;
  let unverifiedCount = 0;

  for (const question of questions) {
    const selected = answers[question.id] ?? [];
    const graded = gradeQuestion(question, selected);
    results.push(graded);

    if (graded.isAnswered) {
      answeredCount += 1;
    }

    switch (question.verificationStatus) {
      case 'VERIFIED':
        verifiedTotal += 1;
        if (graded.outcome === 'CORRECT') verifiedCorrect += 1;
        else if (graded.outcome === 'INCORRECT') verifiedWrong += 1;
        else verifiedUnanswered += 1;
        break;
      case 'PROVISIONAL':
        provisionalTotal += 1;
        if (graded.outcome === 'PROVISIONAL_MATCH') provisionalMatched += 1;
        else if (graded.outcome === 'PROVISIONAL_MISMATCH') provisionalMismatched += 1;
        else provisionalUnanswered += 1;
        break;
      case 'CONFLICTING':
        conflictingCount += 1;
        break;
      case 'UNVERIFIED':
        unverifiedCount += 1;
        break;
    }
  }

  const totalQuestions = questions.length;
  const unansweredCount = totalQuestions - answeredCount;
  const ungradedTotal = conflictingCount + unverifiedCount;

  const verifiedPercent =
    verifiedTotal > 0 ? roundToOneDecimal((verifiedCorrect / verifiedTotal) * 100) : null;
  const provisionalPercent =
    provisionalTotal > 0
      ? roundToOneDecimal((provisionalMatched / provisionalTotal) * 100)
      : null;

  const simulatedScaleOfficial: SimulatedTenPointScale = {
    score:
      verifiedTotal > 0
        ? roundToTwoDecimals((verifiedCorrect / verifiedTotal) * 10)
        : null,
    maxScore: 10,
    isSimulatedScale: true,
    basis: 'VERIFIED_ONLY',
    noteVi:
      verifiedTotal > 0
        ? `Thang điểm 10 mô phỏng (chia đều trên ${verifiedTotal} câu ĐÃ XÁC MINH, không phải biểu điểm chính thức của giảng viên).`
        : 'Không có câu đã xác minh để quy đổi thang 10 mô phỏng.',
  };

  const combinedTotal = verifiedTotal + provisionalTotal;
  const simulatedScaleIndicative: SimulatedTenPointScale | null =
    provisionalTotal > 0 && combinedTotal > 0
      ? {
          score: roundToTwoDecimals(
            ((verifiedCorrect + provisionalMatched) / combinedTotal) * 10,
          ),
          maxScore: 10,
          isSimulatedScale: true,
          basis: 'VERIFIED_PLUS_PROVISIONAL',
          noteVi: `Thang 10 mô phỏng mở rộng (gồm ${verifiedTotal} câu đã xác minh + ${provisionalTotal} câu đáp án tham khảo, chỉ để tham khảo).`,
        }
      : null;

  return {
    totalQuestions,
    answeredCount,
    unansweredCount,
    verifiedTotal,
    verifiedCorrect,
    verifiedWrong,
    verifiedUnanswered,
    verifiedPercent,
    provisionalTotal,
    provisionalMatched,
    provisionalMismatched,
    provisionalUnanswered,
    provisionalPercent,
    conflictingCount,
    unverifiedCount,
    ungradedTotal,
    simulatedScaleOfficial,
    simulatedScaleIndicative,
    results,
  };
}

/**
 * Detects stale saved answers/verdicts when a question's `answerContractVersion`
 * has been bumped in a newer content pack (prevents DB Studio REG-012).
 */
export function detectAnswerContractStaleness(
  question: Pick<Question, 'id' | 'answerContractVersion'>,
  saved: { answerContractVersion?: number | null } | null | undefined,
): ContractStalenessResult {
  if (!saved || saved.answerContractVersion == null) {
    return {
      questionId: question.id,
      isStale: true,
      savedVersion: null,
      currentVersion: question.answerContractVersion,
      reasonVi:
        'Bản lưu trước đây thiếu answerContractVersion nên cần đối chiếu hoặc làm lại theo đáp án mới nhất.',
    };
  }

  if (saved.answerContractVersion !== question.answerContractVersion) {
    return {
      questionId: question.id,
      isStale: true,
      savedVersion: saved.answerContractVersion,
      currentVersion: question.answerContractVersion,
      reasonVi: `Phiên bản đáp án đã thay đổi (v${saved.answerContractVersion} → v${question.answerContractVersion}). Vui lòng kiểm tra lại kết quả.`,
    };
  }

  return {
    questionId: question.id,
    isStale: false,
    savedVersion: saved.answerContractVersion,
    currentVersion: question.answerContractVersion,
    reasonVi: null,
  };
}

export function findStaleProgressRecords(
  questions: readonly Question[],
  progressRecords: readonly QuestionProgressRecord[],
): ContractStalenessResult[] {
  const byId = new Map(questions.map((q) => [q.id, q]));
  const stale: ContractStalenessResult[] = [];
  for (const record of progressRecords) {
    const q = byId.get(record.questionId);
    if (!q) continue;
    const check = detectAnswerContractStaleness(q, record);
    if (check.isStale) stale.push(check);
  }
  return stale;
}

export function findStaleDraftRecords(
  questions: readonly Question[],
  draftRecords: readonly QuestionDraftRecord[],
): ContractStalenessResult[] {
  const byId = new Map(questions.map((q) => [q.id, q]));
  const stale: ContractStalenessResult[] = [];
  for (const record of draftRecords) {
    const q = byId.get(record.questionId);
    if (!q) continue;
    const check = detectAnswerContractStaleness(q, record);
    if (check.isStale) stale.push(check);
  }
  return stale;
}
