import { describe, expect, it } from 'vitest';
import {
  buildSimulatedMockExam,
  computeScorecard,
  createExamAttemptRecord,
  evaluateExamAttempt,
  gradeQuestion,
  matchesShortAnswer,
  normalizeShortAnswer,
} from '@/core/engine';
import { QuestionSchema } from '@/core/schemas/content.schema';
import type { Chapter, Question, ShortAnswerConfig } from '@/core/types';

function makeOopQuestion(overrides: Partial<Question> = {}): Question {
  return {
    id: 'it3100-q-unit-001',
    subjectId: 'it3100',
    chapterId: 'it3100-ch-08',
    topicId: 'it3100-tp-polymorphism',
    questionType: 'single_choice',
    stem: 'Đoạn mã Java sau in ra kết quả nào?',
    options: [
      { id: 'opt-a', label: 'A', text: 'Parent' },
      { id: 'opt-b', label: 'B', text: 'Child' },
      { id: 'opt-c', label: 'C', text: 'Compile error' },
      { id: 'opt-d', label: 'D', text: 'NullPointerException' },
    ],
    correctOptionIds: ['opt-b'],
    verificationStatus: 'VERIFIED',
    answerProvenance: {
      basis: 'LECTURER_SLIDE_PROOF',
      verificationNotes: 'Verified against IT3100 Ch.8 polymorphism slides.',
    },
    explanation: {
      summary: 'Phương thức non-static bị override được liên kết động theo kiểu thực tế lúc chạy.',
      correctReasoning: 'Biến tham chiếu kiểu Parent nhưng đối tượng thực tế là Child.',
    },
    optionExplanations: {
      'opt-a': 'Sai vì Java dùng dynamic binding cho phương thức thực thể.',
      'opt-b': 'Đúng vì phương thức của Child được gọi lúc chạy.',
    },
    hints: [],
    difficulty: 'STANDARD',
    sourceType: 'ORIGINAL_FINAL_EXAM',
    sourceRefs: [{ materialId: 'it3100-mat-008', pdfPage: 14, evidenceType: 'SLIDE' }],
    relatedLessonIds: [],
    figureRefs: [],
    originalExamRefs: [],
    tags: ['oop', 'polymorphism', 'java'],
    contentVersion: '1.0.0',
    answerContractVersion: 1,
    ...overrides,
  };
}

function makeShortAnswerQuestion(
  config: ShortAnswerConfig,
  overrides: Partial<Question> = {},
): Question {
  return makeOopQuestion({
    id: 'it3100-q-sa-001',
    questionType: 'short_answer',
    options: [],
    correctOptionIds: [],
    optionExplanations: {},
    shortAnswerConfig: config,
    ...overrides,
  });
}

function makeWrittenQuestion(overrides: Partial<Question> = {}): Question {
  return makeOopQuestion({
    id: 'it3100-q-wr-001',
    questionType: 'written_code',
    options: [],
    correctOptionIds: [],
    optionExplanations: {},
    writtenConfig: {
      responseFormat: 'java_code',
      modelSolution: [
        'public class Rectangle extends Shape {',
        '    private double width, height;',
        '    @Override',
        '    public double area() { return width * height; }',
        '}',
      ].join('\n'),
      rubric: [
        { id: 'rub-extends', criterion: 'Khai báo kế thừa extends Shape', required: true },
        { id: 'rub-encap', criterion: 'Thuộc tính đóng gói private', required: true },
        { id: 'rub-override', criterion: 'Ghi đè đúng chữ ký public double area()', required: true },
      ],
    },
    ...overrides,
  });
}

describe('IT3100 OOP Grading Engine & Simulated Mock Exam (Phase O7.3)', () => {
  describe('1. Single-Choice Grading', () => {
    it('grades VERIFIED single-choice correct, incorrect, unanswered, and drops invalid option IDs', () => {
      const q = makeOopQuestion();

      const ok = gradeQuestion(q, ['opt-b']);
      expect(ok.gradingMode).toBe('AUTO_OBJECTIVE');
      expect(ok.outcome).toBe('CORRECT');
      expect(ok.verdict).toBe('correct');
      expect(ok.isAnswered).toBe(true);
      expect(ok.countsTowardOfficialScore).toBe(true);
      expect(ok.isOfficialPointAwarded).toBe(true);
      expect(ok.shouldRecordMistake).toBe(false);
      expect(ok.diagnostic.isExactMatch).toBe(true);

      const wrong = gradeQuestion(q, ['opt-a']);
      expect(wrong.outcome).toBe('INCORRECT');
      expect(wrong.verdict).toBe('incorrect');
      expect(wrong.countsTowardOfficialScore).toBe(true);
      expect(wrong.isOfficialPointAwarded).toBe(false);
      expect(wrong.shouldRecordMistake).toBe(true);
      expect(wrong.diagnostic.missed).toEqual(['opt-b']);
      expect(wrong.diagnostic.extra).toEqual(['opt-a']);

      const blank = gradeQuestion(q, []);
      expect(blank.outcome).toBe('UNANSWERED');
      expect(blank.verdict).toBe('unanswered');
      expect(blank.isAnswered).toBe(false);
      expect(blank.countsTowardOfficialScore).toBe(true);
      expect(blank.isOfficialPointAwarded).toBe(false);
      expect(blank.shouldRecordMistake).toBe(false);

      const withStaleId = gradeQuestion(q, ['opt-b', 'opt-stale-99']);
      expect(withStaleId.selectedOptionIds).toEqual(['opt-b']);
      expect(withStaleId.invalidOptionIds).toEqual(['opt-stale-99']);
      expect(withStaleId.outcome).toBe('CORRECT');
    });

    it('strictly separates PROVISIONAL, CONFLICTING, and UNVERIFIED from official auto-grading', () => {
      const provQ = makeOopQuestion({
        id: 'it3100-q-prov-01',
        verificationStatus: 'PROVISIONAL',
        answerProvenance: { basis: 'COMMUNITY_OR_STUDENT_KEY', verificationNotes: 'Student key' },
      });
      const provMatch = gradeQuestion(provQ, ['opt-b']);
      expect(provMatch.outcome).toBe('PROVISIONAL_MATCH');
      expect(provMatch.countsTowardOfficialScore).toBe(false);
      expect(provMatch.countsTowardProvisionalScore).toBe(true);
      expect(provMatch.isOfficialPointAwarded).toBe(false);
      expect(provMatch.isProvisionalMatch).toBe(true);
      expect(provMatch.shouldRecordMistake).toBe(false);

      const provMismatch = gradeQuestion(provQ, ['opt-a']);
      expect(provMismatch.outcome).toBe('PROVISIONAL_MISMATCH');
      expect(provMismatch.shouldRecordMistake).toBe(false);

      const confQ = makeOopQuestion({
        id: 'it3100-q-conf-01',
        verificationStatus: 'CONFLICTING',
        correctOptionIds: [],
        answerProvenance: {
          basis: 'CONFLICTING_SOURCES',
          verificationNotes: 'Two sources disagree',
        },
      });
      const confRes = gradeQuestion(confQ, ['opt-a']);
      expect(confRes.gradingMode).toBe('UNGRADED');
      expect(confRes.outcome).toBe('UNGRADED_CONFLICTING');
      expect(confRes.countsTowardOfficialScore).toBe(false);
      expect(confRes.shouldRecordMistake).toBe(false);

      const unvQ = makeOopQuestion({
        id: 'it3100-q-unv-01',
        verificationStatus: 'UNVERIFIED',
        correctOptionIds: [],
        answerProvenance: { basis: 'NO_KEY_AVAILABLE', verificationNotes: 'Missing key' },
      });
      const unvRes = gradeQuestion(unvQ, ['opt-a']);
      expect(unvRes.gradingMode).toBe('UNGRADED');
      expect(unvRes.outcome).toBe('UNGRADED_UNVERIFIED');
      expect(unvRes.countsTowardOfficialScore).toBe(false);
      expect(unvRes.shouldRecordMistake).toBe(false);
    });
  });

  describe('2. Multiple-Choice Exact-Match Order-Independent Set Grading', () => {
    const mcQ = makeOopQuestion({
      id: 'it3100-q-mc-01',
      questionType: 'multiple_choice',
      options: [
        { id: 'opt-a', label: 'A', text: 'public' },
        { id: 'opt-b', label: 'B', text: 'private' },
        { id: 'opt-c', label: 'C', text: 'protected' },
        { id: 'opt-d', label: 'D', text: 'package-private (default)' },
      ],
      correctOptionIds: ['opt-a', 'opt-c'],
    });

    it('awards exact match regardless of option order and deduplicates repeated IDs', () => {
      const canonical = gradeQuestion(mcQ, ['opt-a', 'opt-c']);
      expect(canonical.outcome).toBe('CORRECT');
      expect(canonical.isOfficialPointAwarded).toBe(true);
      expect(canonical.diagnostic).toEqual({
        matched: ['opt-a', 'opt-c'],
        missed: [],
        extra: [],
        isExactMatch: true,
        isPartial: false,
      });

      const reversed = gradeQuestion(mcQ, ['opt-c', 'opt-a']);
      expect(reversed.outcome).toBe('CORRECT');
      expect(reversed.isOfficialPointAwarded).toBe(true);

      const duplicated = gradeQuestion(mcQ, ['opt-c', 'opt-a', 'opt-c']);
      expect(duplicated.outcome).toBe('CORRECT');
      expect(duplicated.selectedOptionIds).toEqual(['opt-c', 'opt-a']);
    });

    it('marks missing, extra, mixed, completely wrong, and unanswered cases accurately without awarding partial official points', () => {
      const missing = gradeQuestion(mcQ, ['opt-a']);
      expect(missing.outcome).toBe('INCORRECT');
      expect(missing.isOfficialPointAwarded).toBe(false);
      expect(missing.shouldRecordMistake).toBe(true);
      expect(missing.diagnostic).toEqual({
        matched: ['opt-a'],
        missed: ['opt-c'],
        extra: [],
        isExactMatch: false,
        isPartial: true,
      });

      const extra = gradeQuestion(mcQ, ['opt-a', 'opt-b', 'opt-c']);
      expect(extra.outcome).toBe('INCORRECT');
      expect(extra.isOfficialPointAwarded).toBe(false);
      expect(extra.diagnostic).toEqual({
        matched: ['opt-a', 'opt-c'],
        missed: [],
        extra: ['opt-b'],
        isExactMatch: false,
        isPartial: true,
      });

      const missingAndExtra = gradeQuestion(mcQ, ['opt-a', 'opt-d']);
      expect(missingAndExtra.outcome).toBe('INCORRECT');
      expect(missingAndExtra.diagnostic).toEqual({
        matched: ['opt-a'],
        missed: ['opt-c'],
        extra: ['opt-d'],
        isExactMatch: false,
        isPartial: true,
      });

      const allWrong = gradeQuestion(mcQ, ['opt-b', 'opt-d']);
      expect(allWrong.outcome).toBe('INCORRECT');
      expect(allWrong.diagnostic.isPartial).toBe(false);
      expect(allWrong.diagnostic.matched).toEqual([]);

      const blank = gradeQuestion(mcQ, []);
      expect(blank.outcome).toBe('UNANSWERED');
      expect(blank.shouldRecordMistake).toBe(false);
    });
  });

  describe('3. Short-Answer Grading & Normalization Policies (Java-aware)', () => {
    it('treats empty or whitespace-only short answers as UNANSWERED', () => {
      const q = makeShortAnswerQuestion({
        acceptedAnswers: ['42'],
        normalizationPolicy: 'NUMERIC',
        caseSensitive: true,
      });
      expect(gradeQuestion(q, { textAnswer: '' }).outcome).toBe('UNANSWERED');
      expect(gradeQuestion(q, { textAnswer: '   \n\t  ' }).outcome).toBe('UNANSWERED');
      expect(gradeQuestion(q, { textAnswer: '   ' }).shouldRecordMistake).toBe(false);
    });

    it('handles NUMERIC and NUMERIC_TOLERANCE normalization cleanly', () => {
      const numericQ = makeShortAnswerQuestion({
        acceptedAnswers: ['42'],
        normalizationPolicy: 'NUMERIC',
        caseSensitive: true,
      });
      expect(gradeQuestion(numericQ, { textAnswer: ' 42 ' }).outcome).toBe('CORRECT');
      expect(gradeQuestion(numericQ, { textAnswer: '42.0' }).outcome).toBe('CORRECT');
      expect(gradeQuestion(numericQ, { textAnswer: '42.5' }).outcome).toBe('INCORRECT');
      expect(gradeQuestion(numericQ, { textAnswer: 'NaN' }).outcome).toBe('INCORRECT');
      expect(gradeQuestion(numericQ, { textAnswer: 'Infinity' }).outcome).toBe('INCORRECT');

      const tolQ = makeShortAnswerQuestion({
        acceptedAnswers: ['3.1416'],
        normalizationPolicy: 'NUMERIC_TOLERANCE',
        numericTolerance: 0.001,
        caseSensitive: true,
      });
      expect(gradeQuestion(tolQ, { textAnswer: '3.142' }).outcome).toBe('CORRECT');
      expect(gradeQuestion(tolQ, { textAnswer: '3.14' }).outcome).toBe('INCORRECT');
    });

    it('enforces Java case sensitivity for JAVA_IDENTIFIER and EXACT policies', () => {
      const identQ = makeShortAnswerQuestion({
        acceptedAnswers: ['ArrayIndexOutOfBoundsException', 'java.lang.ArrayIndexOutOfBoundsException'],
        normalizationPolicy: 'JAVA_IDENTIFIER',
        caseSensitive: true,
      });
      expect(gradeQuestion(identQ, { textAnswer: '  ArrayIndexOutOfBoundsException  ' }).outcome).toBe(
        'CORRECT',
      );
      expect(
        gradeQuestion(identQ, { textAnswer: 'java.lang.ArrayIndexOutOfBoundsException' }).outcome,
      ).toBe('CORRECT');
      expect(gradeQuestion(identQ, { textAnswer: 'arrayindexoutofboundsexception' }).outcome).toBe(
        'INCORRECT',
      );
      expect(gradeQuestion(identQ, { textAnswer: 'ArrayIndexOutOfBounds Exception' }).outcome).toBe(
        'INCORRECT',
      );

      const exactQ = makeShortAnswerQuestion({
        acceptedAnswers: ['  a  '],
        normalizationPolicy: 'EXACT',
        caseSensitive: true,
      });
      expect(gradeQuestion(exactQ, { textAnswer: '  a  ' }).outcome).toBe('CORRECT');
      expect(gradeQuestion(exactQ, { textAnswer: 'a' }).outcome).toBe('INCORRECT');
      expect(gradeQuestion(exactQ, { textAnswer: '  A  ' }).outcome).toBe('INCORRECT');
    });

    it('normalizes multiline Java console output while preserving significant internal whitespace & case', () => {
      const outputConfig: ShortAnswerConfig = {
        acceptedAnswers: ['A  1\nB  2'],
        normalizationPolicy: 'JAVA_OUTPUT',
        caseSensitive: true,
        preserveInternalWhitespace: true,
        trimLineEnds: true,
        normalizeLineEndings: true,
        multiline: true,
        inputMode: 'java_output',
      };
      const outQ = makeShortAnswerQuestion(outputConfig);

      // CRLF + trailing line spaces + leading/trailing blank lines normalize cleanly
      expect(normalizeShortAnswer('\r\nA  1   \r\nB  2\t \r\n', outputConfig)).toBe('A  1\nB  2');
      expect(gradeQuestion(outQ, { textAnswer: 'A  1   \r\nB  2  \n' }).outcome).toBe('CORRECT');

      // Significant internal whitespace must NOT collapse when preserveInternalWhitespace=true
      expect(gradeQuestion(outQ, { textAnswer: 'A 1\nB 2' }).outcome).toBe('INCORRECT');
      // Wrong case fails
      expect(gradeQuestion(outQ, { textAnswer: 'a  1\nb  2' }).outcome).toBe('INCORRECT');
      // Missing newline fails
      expect(gradeQuestion(outQ, { textAnswer: 'A  1 B  2' }).outcome).toBe('INCORRECT');

      // With preserveInternalWhitespace=false, internal spaces collapse
      const collapsedConfig: ShortAnswerConfig = {
        ...outputConfig,
        preserveInternalWhitespace: false,
      };
      expect(matchesShortAnswer('A 1\nB   2', collapsedConfig).isMatch).toBe(true);
    });

    it('supports CASE_INSENSITIVE and WHITESPACE_COLLAPSE when explicitly configured', () => {
      const ciQ = makeShortAnswerQuestion({
        acceptedAnswers: ['Polymorphism'],
        normalizationPolicy: 'CASE_INSENSITIVE',
        caseSensitive: false,
      });
      expect(gradeQuestion(ciQ, { textAnswer: '  polymorphism ' }).outcome).toBe('CORRECT');

      const wsQ = makeShortAnswerQuestion({
        acceptedAnswers: ['public static void main'],
        normalizationPolicy: 'WHITESPACE_COLLAPSE',
        caseSensitive: true,
      });
      expect(gradeQuestion(wsQ, { textAnswer: '  public   static\tvoid   main ' }).outcome).toBe(
        'CORRECT',
      );
      expect(gradeQuestion(wsQ, { textAnswer: 'Public static void main' }).outcome).toBe('INCORRECT');
    });
  });

  describe('4. Java Code Analysis (Compile-Error & Runtime-Error Questions)', () => {
    it('validates and grades compile-error and runtime-error Java code analysis questions', () => {
      const compileErrQ = makeOopQuestion({
        id: 'it3100-q-compile-01',
        stem: 'Đoạn mã sau khi biên dịch bằng javac sẽ xảy ra hiện tượng gì?',
        codeBlocks: [
          {
            language: 'java',
            filename: 'TestGenerics.java',
            code: [
              'import java.util.*;',
              'public class TestGenerics {',
              '    public static void main(String[] args) {',
              '        List<Object> list = new ArrayList<String>();',
              '        System.out.println(list.size());',
              '    }',
              '}',
            ].join('\n'),
            highlightLines: [4],
            showLineNumbers: true,
          },
        ],
        capabilities: ['CODE_ANALYSIS', 'COMPILE_ERROR_CHECK', 'java_code_analysis'],
        correctOptionIds: ['opt-c'],
      });
      expect(QuestionSchema.safeParse(compileErrQ).success).toBe(true);
      expect(gradeQuestion(compileErrQ, ['opt-c']).outcome).toBe('CORRECT');
      expect(gradeQuestion(compileErrQ, ['opt-a']).outcome).toBe('INCORRECT');

      const runtimeErrQ = makeShortAnswerQuestion(
        {
          acceptedAnswers: ['ClassCastException', 'java.lang.ClassCastException'],
          normalizationPolicy: 'JAVA_IDENTIFIER',
          caseSensitive: true,
          inputMode: 'java_code',
        },
        {
          id: 'it3100-q-runtime-01',
          stem: 'Ngoại lệ nào phát sinh tại thời điểm chạy khi ép kiểu sai lớp con?',
          codeBlocks: [
            {
              language: 'java',
              filename: 'Downcast.java',
              code: 'Animal a = new Dog();\nCat c = (Cat) a;',
              highlightLines: [2],
              showLineNumbers: true,
            },
          ],
          capabilities: ['CODE_ANALYSIS', 'JAVA_OUTPUT_TRACE'],
        },
      );
      expect(QuestionSchema.safeParse(runtimeErrQ).success).toBe(true);
      expect(gradeQuestion(runtimeErrQ, { textAnswer: 'ClassCastException' }).outcome).toBe('CORRECT');
      expect(gradeQuestion(runtimeErrQ, { textAnswer: 'classcastexception' }).outcome).toBe('INCORRECT');
    });
  });

  describe('5. Written / Code SELF_CHECK Isolation from Official MCQ Score', () => {
    it('always grades written_code as SELF_CHECK and never mixes it into official MCQ accuracy or mistakes', () => {
      const wrQ = makeWrittenQuestion();

      const pending = gradeQuestion(wrQ, { textAnswer: 'public class Rectangle extends Shape {}' });
      expect(pending.gradingMode).toBe('SELF_CHECK');
      expect(pending.outcome).toBe('SELF_CHECK');
      expect(pending.verdict).toBe('self_check_pending');
      expect(pending.isAnswered).toBe(true);
      expect(pending.countsTowardOfficialScore).toBe(false);
      expect(pending.countsTowardProvisionalScore).toBe(false);
      expect(pending.isOfficialPointAwarded).toBe(false);
      expect(pending.shouldRecordMistake).toBe(false);

      const blank = gradeQuestion(wrQ, { textAnswer: '   ' });
      expect(blank.isAnswered).toBe(false);
      expect(blank.verdict).toBe('self_check_pending');

      expect(gradeQuestion(wrQ, { textAnswer: 'code', selfCheckOutcome: 'correct' }).verdict).toBe(
        'self_checked_correct',
      );
      expect(gradeQuestion(wrQ, { textAnswer: 'code', selfCheckOutcome: 'partial' }).verdict).toBe(
        'self_checked_partial',
      );
      const selfWrong = gradeQuestion(wrQ, { textAnswer: 'code', selfCheckOutcome: 'incorrect' });
      expect(selfWrong.verdict).toBe('self_checked_incorrect');
      expect(selfWrong.shouldRecordMistake).toBe(false);
      expect(selfWrong.countsTowardOfficialScore).toBe(false);

      // Mixed scorecard: 1 correct MCQ, 1 wrong short_answer, 2 written SELF_CHECK
      const mcq = makeOopQuestion({ id: 'it3100-q-m-01' });
      const sa = makeShortAnswerQuestion(
        {
          acceptedAnswers: ['10'],
          normalizationPolicy: 'NUMERIC',
          caseSensitive: true,
        },
        { id: 'it3100-q-s-01' },
      );
      const wr2 = makeWrittenQuestion({ id: 'it3100-q-wr-002' });

      const scorecard = computeScorecard(
        [mcq, sa, wrQ, wr2],
        { 'it3100-q-m-01': ['opt-b'] },
        {
          'it3100-q-s-01': '99',
          'it3100-q-wr-001': 'public class Rectangle extends Shape {}',
          'it3100-q-wr-002': '',
        },
      );
      expect(scorecard.totalQuestions).toBe(4);
      expect(scorecard.verifiedTotal).toBe(2);
      expect(scorecard.verifiedCorrect).toBe(1);
      expect(scorecard.verifiedWrong).toBe(1);
      expect(scorecard.verifiedPercent).toBe(50);
      expect(scorecard.selfCheckCount).toBe(2);
      expect(scorecard.writtenAnsweredCount).toBe(1);
      expect(scorecard.simulatedScaleOfficial.score).toBe(5);
    });
  });

  describe('6. IT3100 Simulated Mock Exam Builder & Shortfall Refusal', () => {
    it('builds default 45 MCQ + 2 written / 70m simulated exam when pool is sufficient and clamps configurable bounds', () => {
      const chapters: Chapter[] = [
        {
          id: 'it3100-ch-01',
          subjectId: 'it3100',
          order: 1,
          code: 'C1',
          title: 'Tổng quan OOP',
          summary: 'Tổng quan',
          examWeightPercent: 50,
          estimatedMinutes: 60,
          topics: [],
          sourceRefs: [],
        },
        {
          id: 'it3100-ch-08',
          subjectId: 'it3100',
          order: 8,
          code: 'C8',
          title: 'Đa hình',
          summary: 'Đa hình',
          examWeightPercent: 50,
          estimatedMinutes: 60,
          topics: [],
          sourceRefs: [],
        },
      ];

      const pool: Question[] = [
        ...Array.from({ length: 50 }, (_, i) =>
          makeOopQuestion({
            id: `it3100-q-v-${String(i + 1).padStart(3, '0')}`,
            chapterId: i % 2 === 0 ? 'it3100-ch-01' : 'it3100-ch-08',
          }),
        ),
        makeWrittenQuestion({ id: 'it3100-q-wr-001', chapterId: 'it3100-ch-08' }),
        makeWrittenQuestion({ id: 'it3100-q-wr-002', chapterId: 'it3100-ch-08' }),
        makeWrittenQuestion({ id: 'it3100-q-wr-003', chapterId: 'it3100-ch-08' }),
      ];

      const builtDefault = buildSimulatedMockExam(pool, { subjectId: 'it3100', seed: 12345 });
      expect(builtDefault.isSimulatedConfig).toBe(true);
      expect(builtDefault.simulatedDisclaimerVi).toBeTruthy();
      expect(builtDefault.durationMinutes).toBe(70);
      expect(builtDefault.mcqQuestionIds).toHaveLength(45);
      expect(builtDefault.writtenQuestionIds).toHaveLength(2);
      expect(builtDefault.questionOrder).toHaveLength(47);
      expect(builtDefault.shortfallCount).toBe(0);

      // Deterministic for same seed
      const builtSameSeed = buildSimulatedMockExam(pool, { subjectId: 'it3100', seed: 12345 });
      expect(builtSameSeed.questionOrder).toEqual(builtDefault.questionOrder);

      // Custom configurable bounds (40 MCQ + 1 written / 60 min)
      const builtCustom = buildSimulatedMockExam(pool, {
        subjectId: 'it3100',
        mcqCount: 40,
        writtenCount: 1,
        durationMinutes: 60,
        seed: 77,
      });
      expect(builtCustom.mcqQuestionIds).toHaveLength(40);
      expect(builtCustom.writtenQuestionIds).toHaveLength(1);
      expect(builtCustom.durationMinutes).toBe(60);

      // Evaluate full attempt & confirm frozen snapshot separates written SELF_CHECK from official MCQ score
      const attempt = createExamAttemptRecord(builtCustom, {
        attemptId: 'att-it3100-sim-01',
        nowMs: 1_780_000_000_000,
      });
      attempt.answers = { [builtCustom.mcqQuestionIds![0]!]: ['opt-b'] };
      attempt.textAnswers = {
        [builtCustom.writtenQuestionIds![0]!]: 'public class Rectangle extends Shape {}',
      };
      const report = evaluateExamAttempt(attempt, pool, chapters, 1_780_001_000_000);
      expect(report.snapshot.verifiedTotal).toBe(40);
      expect(report.snapshot.verifiedCorrect).toBe(1);
      expect(report.snapshot.selfCheckCount).toBe(1);
      expect(report.snapshot.writtenAnsweredCount).toBe(1);
      expect(report.wrongQuestionIds).not.toContain(builtCustom.writtenQuestionIds![0]);
      expect(report.snapshot.perQuestion[builtCustom.writtenQuestionIds![0]!]?.verdict).toBe(
        'self_check_pending',
      );
    });

    it('strictly refuses to backfill shortfall with UNVERIFIED, CONFLICTING, or excluded PROVISIONAL questions', () => {
      const pool: Question[] = [
        ...Array.from({ length: 12 }, (_, i) =>
          makeOopQuestion({ id: `it3100-q-ver-${String(i + 1).padStart(2, '0')}` }),
        ),
        ...Array.from({ length: 10 }, (_, i) =>
          makeOopQuestion({
            id: `it3100-q-prov-${String(i + 1).padStart(2, '0')}`,
            verificationStatus: 'PROVISIONAL',
            answerProvenance: { basis: 'COMMUNITY_OR_STUDENT_KEY', verificationNotes: 'Provisional' },
          }),
        ),
        ...Array.from({ length: 10 }, (_, i) =>
          makeOopQuestion({
            id: `it3100-q-conf-${String(i + 1).padStart(2, '0')}`,
            verificationStatus: 'CONFLICTING',
            correctOptionIds: [],
            answerProvenance: { basis: 'CONFLICTING_SOURCES', verificationNotes: 'Conflicting' },
          }),
        ),
        ...Array.from({ length: 10 }, (_, i) =>
          makeOopQuestion({
            id: `it3100-q-unv-${String(i + 1).padStart(2, '0')}`,
            verificationStatus: 'UNVERIFIED',
            correctOptionIds: [],
            answerProvenance: { basis: 'NO_KEY_AVAILABLE', verificationNotes: 'Unverified' },
          }),
        ),
        makeWrittenQuestion({ id: 'it3100-q-wr-ver-01', verificationStatus: 'VERIFIED' }),
        makeWrittenQuestion({ id: 'it3100-q-wr-unv-01', verificationStatus: 'UNVERIFIED' }),
        makeWrittenQuestion({ id: 'it3100-q-wr-conf-01', verificationStatus: 'CONFLICTING' }),
      ];

      // Default (includeProvisional = false): ONLY 12 VERIFIED MCQ + 1 VERIFIED written
      const strictBuilt = buildSimulatedMockExam(pool, {
        subjectId: 'it3100',
        mcqCount: 45,
        writtenCount: 2,
        durationMinutes: 70,
        includeProvisional: false,
      });
      expect(strictBuilt.mcqQuestionIds).toHaveLength(12);
      expect(strictBuilt.writtenQuestionIds).toHaveLength(1);
      expect(strictBuilt.mcqShortfallCount).toBe(33);
      expect(strictBuilt.writtenShortfallCount).toBe(1);
      expect(strictBuilt.shortfallCount).toBe(34);
      for (const qid of strictBuilt.questionOrder) {
        expect(qid).not.toMatch(/-(prov|conf|unv)-/);
      }

      // With includeProvisional = true: 12 VERIFIED + 10 PROVISIONAL = 22 MCQ, STILL 0 CONFLICTING / UNVERIFIED
      const withProvBuilt = buildSimulatedMockExam(pool, {
        subjectId: 'it3100',
        mcqCount: 45,
        writtenCount: 2,
        includeProvisional: true,
      });
      expect(withProvBuilt.mcqQuestionIds).toHaveLength(22);
      expect(withProvBuilt.writtenQuestionIds).toHaveLength(1);
      expect(withProvBuilt.mcqShortfallCount).toBe(23);
      for (const qid of withProvBuilt.questionOrder) {
        expect(qid).not.toMatch(/-(conf|unv)-/);
      }
    });
  });
});
