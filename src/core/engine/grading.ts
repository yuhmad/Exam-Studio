import type {
  Question,
  QuestionCheckVerdict,
  QuestionDraftRecord,
  QuestionProgressRecord,
  QuestionType,
  SelfCheckOutcome,
  ShortAnswerConfig,
  VerificationStatus,
} from '../types';

export type GradingMode = 'AUTO_OBJECTIVE' | 'SELF_CHECK' | 'UNGRADED';

export type GradeOutcome =
  | 'CORRECT'
  | 'INCORRECT'
  | 'PROVISIONAL_MATCH'
  | 'PROVISIONAL_MISMATCH'
  | 'UNGRADED_CONFLICTING'
  | 'UNGRADED_UNVERIFIED'
  | 'SELF_CHECK'
  | 'UNANSWERED';

export interface QuestionAnswerInput {
  readonly selectedOptionIds?: readonly string[];
  readonly textAnswer?: string;
  readonly selfCheckOutcome?: SelfCheckOutcome;
  readonly selfCheckRubricIds?: readonly string[];
}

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
  gradingMode: GradingMode;
  verificationStatus: VerificationStatus;
  /** Deduplicated valid option IDs chosen by the user. */
  selectedOptionIds: string[];
  /** Raw text/code answer submitted for `short_answer` or `written_code`. */
  textAnswer?: string;
  /** Normalized short answer after applying per-question normalization policy. */
  normalizedTextAnswer?: string;
  /** Student self-assessment outcome for `written_code` (`SELF_CHECK`). */
  selfCheckOutcome?: SelfCheckOutcome;
  /** Any unrecognized option IDs dropped before evaluation (e.g. from stale drafts). */
  invalidOptionIds: string[];
  /** Reference answer option IDs (empty for ungraded CONFLICTING/UNVERIFIED or non-choice items). */
  correctOptionIds: string[];
  isAnswered: boolean;
  outcome: GradeOutcome;
  /** Lowercase verdict compatible with Dexie persistence & backup schemas. */
  verdict: QuestionCheckVerdict | 'unanswered';
  /** True ONLY when `verificationStatus === 'VERIFIED'` and objective auto-grading applies. */
  countsTowardOfficialScore: boolean;
  /** True ONLY when `verificationStatus === 'PROVISIONAL'` and objective auto-grading applies. */
  countsTowardProvisionalScore: boolean;
  /** True ONLY for VERIFIED exact objective matches. Never awards partial official points. */
  isOfficialPointAwarded: boolean;
  /** True ONLY for PROVISIONAL exact objective matches (indicative reference only). */
  isProvisionalMatch: boolean;
  /** True ONLY for VERIFIED incorrect objective answers. Never penalizes UNVERIFIED/CONFLICTING/SELF_CHECK. */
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
  /** Count of written/code (`SELF_CHECK`) items excluded from official MCQ auto-grading. */
  selfCheckCount: number;
  /** Count of `written_code` items that contain a non-empty learner response. */
  writtenAnsweredCount: number;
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
  selfCheckOutcome?: SelfCheckOutcome,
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
    case 'SELF_CHECK':
      if (selfCheckOutcome === 'correct') return 'self_checked_correct';
      if (selfCheckOutcome === 'partial') return 'self_checked_partial';
      if (selfCheckOutcome === 'incorrect') return 'self_checked_incorrect';
      return 'self_check_pending';
    case 'UNANSWERED':
      return 'unanswered';
  }
}

/**
 * Normalizes a learner's short-answer response according to the question's explicit
 * normalization policy (defaulting to Java-aware case-sensitive output comparison).
 */
export function normalizeShortAnswer(raw: string, config: ShortAnswerConfig): string {
  const policy = config.normalizationPolicy ?? 'JAVA_OUTPUT';
  let value = config.normalizeLineEndings !== false ? raw.replace(/\r\n?/g, '\n') : raw;

  switch (policy) {
    case 'EXACT':
      return config.caseSensitive === false ? value.toLowerCase() : value;

    case 'TRIM_ONLY':
    case 'JAVA_IDENTIFIER': {
      value = value.trim();
      return config.caseSensitive === false ? value.toLowerCase() : value;
    }

    case 'JAVA_OUTPUT': {
      const lines = value.split('\n').map((line) =>
        config.trimLineEnds !== false ? line.replace(/[ \t]+$/g, '') : line,
      );
      while (lines.length > 0 && lines[0] === '') lines.shift();
      while (lines.length > 0 && lines[lines.length - 1] === '') lines.pop();
      value = lines.join('\n');
      if (!config.preserveInternalWhitespace) {
        value = value.replace(/[ \t]+/g, ' ');
      }
      return config.caseSensitive === false ? value.toLowerCase() : value;
    }

    case 'WHITESPACE_COLLAPSE': {
      value = value.trim().replace(/\s+/g, ' ');
      return config.caseSensitive === false ? value.toLowerCase() : value;
    }

    case 'CASE_INSENSITIVE':
      return value.trim().replace(/\s+/g, ' ').toLowerCase();

    case 'NUMERIC':
    case 'NUMERIC_TOLERANCE':
      return value.trim();
  }
}

export function matchesShortAnswer(
  rawInput: string,
  config: ShortAnswerConfig,
): { isMatch: boolean; normalizedInput: string; matchedExpected: string | null } {
  const normalizedInput = normalizeShortAnswer(rawInput, config);
  if (normalizedInput.length === 0) {
    return { isMatch: false, normalizedInput, matchedExpected: null };
  }

  if (
    config.normalizationPolicy === 'NUMERIC' ||
    config.normalizationPolicy === 'NUMERIC_TOLERANCE'
  ) {
    const parsedInput = Number(normalizedInput);
    const tol = config.numericTolerance ?? 1e-6;
    if (!Number.isFinite(parsedInput)) {
      return { isMatch: false, normalizedInput, matchedExpected: null };
    }
    for (const expected of config.acceptedAnswers) {
      const parsedExpected = Number(expected.trim());
      if (Number.isFinite(parsedExpected) && Math.abs(parsedInput - parsedExpected) <= tol) {
        return { isMatch: true, normalizedInput, matchedExpected: expected };
      }
    }
    return { isMatch: false, normalizedInput, matchedExpected: null };
  }

  for (const expected of config.acceptedAnswers) {
    if (normalizeShortAnswer(expected, config) === normalizedInput) {
      return { isMatch: true, normalizedInput, matchedExpected: expected };
    }
  }
  return { isMatch: false, normalizedInput, matchedExpected: null };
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
 * verification & grading-mode contract:
 * - `written_code`: ALWAYS `SELF_CHECK` (rubric + model solution; NEVER auto-graded
 *   into official MCQ scores and NEVER penalized automatically).
 * - `VERIFIED` (choice / `short_answer`): officially auto-graded (exact set match for
 *   `multiple_choice`, per-question normalization policy for `short_answer`).
 * - `PROVISIONAL`: indicative comparison only, excluded from official score.
 * - `CONFLICTING` / `UNVERIFIED`: NEVER auto-graded or penalized.
 */
export function gradeQuestion(
  question: Question,
  rawInput: readonly string[] | QuestionAnswerInput,
): QuestionGradeResult {
  const answerInput: QuestionAnswerInput = Array.isArray(rawInput)
    ? { selectedOptionIds: rawInput }
    : (rawInput as QuestionAnswerInput);
  const rawSelectedOptionIds = answerInput.selectedOptionIds ?? [];
  const rawTextAnswer = answerInput.textAnswer ?? '';
  const selfCheckOutcome = answerInput.selfCheckOutcome;

  const emptyDiagnostic: MultiChoiceDiagnostic = {
    matched: [],
    missed: [],
    extra: [],
    isExactMatch: false,
    isPartial: false,
  };

  // Written / Code-writing items are ALWAYS SELF_CHECK — never auto-graded.
  if (question.questionType === 'written_code') {
    const isAnswered = rawTextAnswer.trim().length > 0;
    const verdict = outcomeToVerdict('SELF_CHECK', selfCheckOutcome);
    const rubricCount = question.writtenConfig?.rubric.length ?? 0;
    const messageVi =
      selfCheckOutcome === 'correct'
        ? 'Tự đánh giá: Đạt đầy đủ các tiêu chí theo barem (tách khỏi điểm trắc nghiệm tự động).'
        : selfCheckOutcome === 'partial'
          ? 'Tự đánh giá: Đạt một phần tiêu chí theo barem (nên rà soát thêm lời giải mẫu).'
          : selfCheckOutcome === 'incorrect'
            ? 'Tự đánh giá: Cần ôn lại và đối chiếu kỹ lời giải mẫu cùng các lỗi thường gặp.'
            : rubricCount > 0
              ? `Câu tự luận / viết mã (tự đối chiếu theo ${rubricCount} tiêu chí barem và lời giải mẫu — không chấm điểm trừ tự động).`
              : 'Câu tự luận / viết mã (tự đối chiếu lời giải mẫu — không chấm điểm trừ tự động).';

    return {
      questionId: question.id,
      questionType: 'written_code',
      gradingMode: 'SELF_CHECK',
      verificationStatus: question.verificationStatus,
      selectedOptionIds: [],
      ...(rawTextAnswer.length > 0 ? { textAnswer: rawTextAnswer } : {}),
      ...(selfCheckOutcome !== undefined ? { selfCheckOutcome } : {}),
      invalidOptionIds: [],
      correctOptionIds: [],
      isAnswered,
      outcome: 'SELF_CHECK',
      verdict,
      countsTowardOfficialScore: false,
      countsTowardProvisionalScore: false,
      isOfficialPointAwarded: false,
      isProvisionalMatch: false,
      shouldRecordMistake: false,
      diagnostic: emptyDiagnostic,
      answerContractVersion: question.answerContractVersion,
      messageVi,
    };
  }

  const isShortAnswer = question.questionType === 'short_answer';
  const { valid: selectedOptionIds, invalid: invalidOptionIds } = isShortAnswer
    ? { valid: [], invalid: [] }
    : partitionSelectedOptions(question, rawSelectedOptionIds);
  const isAnswered = isShortAnswer ? rawTextAnswer.trim().length > 0 : selectedOptionIds.length > 0;

  if (question.verificationStatus === 'CONFLICTING') {
    const competingCount = question.answerProvenance.competingAnswers?.length ?? 0;
    return {
      questionId: question.id,
      questionType: question.questionType,
      gradingMode: 'UNGRADED',
      verificationStatus: 'CONFLICTING',
      selectedOptionIds,
      ...(isShortAnswer && rawTextAnswer.length > 0 ? { textAnswer: rawTextAnswer } : {}),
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
      diagnostic: emptyDiagnostic,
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
      gradingMode: 'UNGRADED',
      verificationStatus: 'UNVERIFIED',
      selectedOptionIds,
      ...(isShortAnswer && rawTextAnswer.length > 0 ? { textAnswer: rawTextAnswer } : {}),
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
      diagnostic: emptyDiagnostic,
      answerContractVersion: question.answerContractVersion,
      messageVi:
        'Không chấm điểm tự động: câu hỏi chưa đủ dữ kiện hoặc chưa có đáp án xác minh. Chỉ dùng để tự luyện và tra cứu tài liệu gốc.',
    };
  }

  // Short-answer objective grading (VERIFIED or PROVISIONAL)
  if (isShortAnswer) {
    const config = question.shortAnswerConfig;
    if (!config || config.acceptedAnswers.length === 0) {
      return {
        questionId: question.id,
        questionType: 'short_answer',
        gradingMode: 'UNGRADED',
        verificationStatus: question.verificationStatus,
        selectedOptionIds: [],
        ...(rawTextAnswer.length > 0 ? { textAnswer: rawTextAnswer } : {}),
        invalidOptionIds: [],
        correctOptionIds: [],
        isAnswered,
        outcome: 'UNGRADED_UNVERIFIED',
        verdict: 'ungraded_unverified',
        countsTowardOfficialScore: false,
        countsTowardProvisionalScore: false,
        isOfficialPointAwarded: false,
        isProvisionalMatch: false,
        shouldRecordMistake: false,
        diagnostic: emptyDiagnostic,
        answerContractVersion: question.answerContractVersion,
        messageVi: 'Câu trả lời ngắn chưa có đáp án đối chiếu hợp lệ.',
      };
    }

    const match = matchesShortAnswer(rawTextAnswer, config);
    const shortDiag: MultiChoiceDiagnostic = {
      matched: [],
      missed: [],
      extra: [],
      isExactMatch: match.isMatch,
      isPartial: false,
    };

    if (question.verificationStatus === 'VERIFIED') {
      if (!isAnswered) {
        return {
          questionId: question.id,
          questionType: 'short_answer',
          gradingMode: 'AUTO_OBJECTIVE',
          verificationStatus: 'VERIFIED',
          selectedOptionIds: [],
          normalizedTextAnswer: match.normalizedInput,
          invalidOptionIds: [],
          correctOptionIds: [],
          isAnswered: false,
          outcome: 'UNANSWERED',
          verdict: 'unanswered',
          countsTowardOfficialScore: true,
          countsTowardProvisionalScore: false,
          isOfficialPointAwarded: false,
          isProvisionalMatch: false,
          shouldRecordMistake: false,
          diagnostic: shortDiag,
          answerContractVersion: question.answerContractVersion,
          messageVi: 'Chưa nhập đáp án.',
        };
      }
      if (match.isMatch) {
        return {
          questionId: question.id,
          questionType: 'short_answer',
          gradingMode: 'AUTO_OBJECTIVE',
          verificationStatus: 'VERIFIED',
          selectedOptionIds: [],
          textAnswer: rawTextAnswer,
          normalizedTextAnswer: match.normalizedInput,
          invalidOptionIds: [],
          correctOptionIds: [],
          isAnswered: true,
          outcome: 'CORRECT',
          verdict: 'correct',
          countsTowardOfficialScore: true,
          countsTowardProvisionalScore: false,
          isOfficialPointAwarded: true,
          isProvisionalMatch: false,
          shouldRecordMistake: false,
          diagnostic: shortDiag,
          answerContractVersion: question.answerContractVersion,
          messageVi: 'Chính xác (khớp đáp án đã xác minh).',
        };
      }
      const policyNote = config.caseSensitive
        ? ' Lưu ý kiểm tra chữ hoa/thường và khoảng trắng đúng quy ước Java.'
        : '';
      return {
        questionId: question.id,
        questionType: 'short_answer',
        gradingMode: 'AUTO_OBJECTIVE',
        verificationStatus: 'VERIFIED',
        selectedOptionIds: [],
        textAnswer: rawTextAnswer,
        normalizedTextAnswer: match.normalizedInput,
        invalidOptionIds: [],
        correctOptionIds: [],
        isAnswered: true,
        outcome: 'INCORRECT',
        verdict: 'incorrect',
        countsTowardOfficialScore: true,
        countsTowardProvisionalScore: false,
        isOfficialPointAwarded: false,
        isProvisionalMatch: false,
        shouldRecordMistake: true,
        diagnostic: shortDiag,
        answerContractVersion: question.answerContractVersion,
        messageVi: `Chưa chính xác.${policyNote}`,
      };
    }

    // PROVISIONAL short_answer
    if (!isAnswered) {
      return {
        questionId: question.id,
        questionType: 'short_answer',
        gradingMode: 'AUTO_OBJECTIVE',
        verificationStatus: 'PROVISIONAL',
        selectedOptionIds: [],
        normalizedTextAnswer: match.normalizedInput,
        invalidOptionIds: [],
        correctOptionIds: [],
        isAnswered: false,
        outcome: 'UNANSWERED',
        verdict: 'unanswered',
        countsTowardOfficialScore: false,
        countsTowardProvisionalScore: true,
        isOfficialPointAwarded: false,
        isProvisionalMatch: false,
        shouldRecordMistake: false,
        diagnostic: shortDiag,
        answerContractVersion: question.answerContractVersion,
        messageVi: 'Chưa nhập đáp án (đáp án tham khảo, không tính vào điểm đã xác minh).',
      };
    }
    if (match.isMatch) {
      return {
        questionId: question.id,
        questionType: 'short_answer',
        gradingMode: 'AUTO_OBJECTIVE',
        verificationStatus: 'PROVISIONAL',
        selectedOptionIds: [],
        textAnswer: rawTextAnswer,
        normalizedTextAnswer: match.normalizedInput,
        invalidOptionIds: [],
        correctOptionIds: [],
        isAnswered: true,
        outcome: 'PROVISIONAL_MATCH',
        verdict: 'provisional_match',
        countsTowardOfficialScore: false,
        countsTowardProvisionalScore: true,
        isOfficialPointAwarded: false,
        isProvisionalMatch: true,
        shouldRecordMistake: false,
        diagnostic: shortDiag,
        answerContractVersion: question.answerContractVersion,
        messageVi: 'Khớp đáp án tham khảo (tách riêng khỏi điểm đã xác minh).',
      };
    }
    return {
      questionId: question.id,
      questionType: 'short_answer',
      gradingMode: 'AUTO_OBJECTIVE',
      verificationStatus: 'PROVISIONAL',
      selectedOptionIds: [],
      textAnswer: rawTextAnswer,
      normalizedTextAnswer: match.normalizedInput,
      invalidOptionIds: [],
      correctOptionIds: [],
      isAnswered: true,
      outcome: 'PROVISIONAL_MISMATCH',
      verdict: 'provisional_mismatch',
      countsTowardOfficialScore: false,
      countsTowardProvisionalScore: true,
      isOfficialPointAwarded: false,
      isProvisionalMatch: false,
      shouldRecordMistake: false,
      diagnostic: shortDiag,
      answerContractVersion: question.answerContractVersion,
      messageVi: 'Khác đáp án tham khảo (không tính vào điểm đã xác minh; nên kiểm tra lại slide nguồn).',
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
        gradingMode: 'AUTO_OBJECTIVE',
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
        gradingMode: 'AUTO_OBJECTIVE',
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
      gradingMode: 'AUTO_OBJECTIVE',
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
      gradingMode: 'AUTO_OBJECTIVE',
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
      gradingMode: 'AUTO_OBJECTIVE',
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
    gradingMode: 'AUTO_OBJECTIVE',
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
 * `VERIFIED` official totals from `PROVISIONAL`, `CONFLICTING`, `UNVERIFIED`,
 * and `SELF_CHECK` (`written_code`) items.
 */
export function computeScorecard(
  questions: readonly Question[],
  answers: Readonly<Record<string, readonly string[]>>,
  textAnswers?: Readonly<Record<string, string>>,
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
  let selfCheckCount = 0;
  let writtenAnsweredCount = 0;

  for (const question of questions) {
    const selected = answers[question.id] ?? [];
    const textAnswer = textAnswers?.[question.id];
    const graded =
      question.questionType === 'short_answer' || question.questionType === 'written_code'
        ? gradeQuestion(question, { selectedOptionIds: selected, textAnswer })
        : gradeQuestion(question, selected);
    results.push(graded);

    if (graded.isAnswered) {
      answeredCount += 1;
    }

    if (graded.gradingMode === 'SELF_CHECK') {
      selfCheckCount += 1;
      if (graded.isAnswered) {
        writtenAnsweredCount += 1;
      }
      continue;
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

  const selfCheckNoteSuffix =
    selfCheckCount > 0
      ? ` Phần tự luận/viết mã (${selfCheckCount} câu) tách riêng để tự chấm theo barem.`
      : '';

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
        ? `Thang điểm 10 mô phỏng (chia đều trên ${verifiedTotal} câu ĐÃ XÁC MINH, không phải biểu điểm chính thức của giảng viên).${selfCheckNoteSuffix}`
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
          noteVi: `Thang 10 mô phỏng mở rộng (gồm ${verifiedTotal} câu đã xác minh + ${provisionalTotal} câu đáp án tham khảo, chỉ để tham khảo).${selfCheckNoteSuffix}`,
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
    selfCheckCount,
    writtenAnsweredCount,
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
