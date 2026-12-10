import 'fake-indexeddb/auto';
import { describe, expect, it } from 'vitest';
import {
  SUBJECT_IDS,
  SUBJECT_REGISTRY,
  createDefaultDailyMinutes,
  createDefaultExamDates,
  isSubjectId,
  normalizeDailyMinutes,
  normalizeExamDates,
} from '@shared/subjects';
import {
  SYNC_CAPABILITIES_V13_VALUE,
  parseSyncClientCapabilities,
  preserveNonLegacyAppSettingsFields,
  projectAppSettingsForLegacyV12,
} from '@shared/sync-contract';
import {
  buildSimulatedMockExam,
  computeScorecard,
  evaluateExamAttempt,
  gradeQuestion,
  normalizeShortAnswer,
} from '@/core/engine';
import { QuestionSchema } from '@/core/schemas/content.schema';
import type { ExamAttemptRecord, Question } from '@/core/types';
import {
  ExamStudioDatabase,
  migrateBackup,
  savePostExamSelfCheck,
  computeDraftDivergence,
  mergeExamAttempt,
} from '@/storage';
import { sanitizeStudentText, stripSubjectPrefix } from '@/core/utils/studentText';

function makeBaseQuestion(overrides: Partial<Question>): Question {
  return {
    id: 'it3100-q-test-001',
    subjectId: 'it3100',
    chapterId: 'it3100-ch-08',
    topicId: 'it3100-tp-polymorphism',
    questionType: 'single_choice',
    stem: 'Đoạn mã Java sau in ra gì?',
    options: [
      { id: 'opt-a', label: 'A', text: 'Parent' },
      { id: 'opt-b', label: 'B', text: 'Child' },
    ],
    correctOptionIds: ['opt-b'],
    verificationStatus: 'VERIFIED',
    answerProvenance: {
      basis: 'LECTURER_SLIDE_PROOF',
      verificationNotes: 'Dynamic binding calls overridden method on runtime type Child.',
    },
    explanation: {
      summary: 'Đa hình động gọi phương thức override của lớp con.',
      correctReasoning: 'Kiểu động là Child nên phương thức của Child được thực thi.',
    },
    optionExplanations: {},
    hints: [],
    difficulty: 'STANDARD',
    sourceType: 'ORIGINAL_FINAL_EXAM',
    sourceRefs: [{ materialId: 'it3100-mat-001', pdfPage: 10, evidenceType: 'SLIDE' }],
    relatedLessonIds: [],
    figureRefs: [],
    originalExamRefs: [],
    tags: ['polymorphism', 'java'],
    contentVersion: '1.0.0',
    answerContractVersion: 1,
    ...overrides,
  };
}

describe('v1.3.0 Configuration-Driven Subject Registry & IT3100 Core Architecture', () => {
  it('registers all 4 subjects including IT3100 with simulated mock profile and helpers', () => {
    expect(SUBJECT_IDS).toEqual(['it3190', 'it3180', 'it3120', 'it3100']);
    expect(isSubjectId('it3100')).toBe(true);
    expect(isSubjectId('csdl')).toBe(false);

    const oop = SUBJECT_REGISTRY.it3100;
    expect(oop.courseCode).toBe('IT3100');
    expect(oop.capabilities.codeAnalysis).toBe(true);
    expect(oop.capabilities.hasShortAnswer).toBe(true);
    expect(oop.capabilities.hasWrittenSelfCheck).toBe(true);
    expect(oop.mockExamProfile?.isSimulatedConfig).toBe(true);
    expect(oop.mockExamProfile?.defaultMcqCount).toBe(45);
    expect(oop.mockExamProfile?.defaultWrittenCount).toBe(2);
    expect(oop.mockExamProfile?.defaultDurationMinutes).toBe(70);

    expect(createDefaultExamDates()).toEqual({
      it3190: null,
      it3180: null,
      it3120: null,
      it3100: null,
    });
    expect(createDefaultDailyMinutes()).toEqual({
      it3190: 60,
      it3180: 60,
      it3120: 60,
      it3100: 60,
    });
    expect(normalizeExamDates({ it3190: '2026-06-15' })).toEqual({
      it3190: '2026-06-15',
      it3180: null,
      it3120: null,
      it3100: null,
    });
    expect(normalizeDailyMinutes({ it3180: 90 })).toEqual({
      it3190: 60,
      it3180: 90,
      it3120: 60,
      it3100: 60,
    });

    expect(stripSubjectPrefix('IT3100 — Đa hình trong Java', 'it3100')).toBe('Đa hình trong Java');
    expect(sanitizeStudentText('Xem slide it3100-mat-008 trang 12 (it3100-q-ck241-005).')).not.toContain(
      'it3100-mat-008',
    );
  });

  it('validates short_answer, written_code, and multi-file Java CodeBlocks in QuestionSchema', () => {
    const shortQ = makeBaseQuestion({
      id: 'it3100-q-sa-001',
      questionType: 'short_answer',
      options: [],
      correctOptionIds: [],
      shortAnswerConfig: {
        acceptedAnswers: ['Child\nDone'],
        normalizationPolicy: 'JAVA_OUTPUT',
        caseSensitive: true,
        preserveInternalWhitespace: true,
        trimLineEnds: true,
        normalizeLineEndings: true,
        multiline: true,
        inputMode: 'java_output',
      },
      codeBlocks: [
        {
          language: 'java',
          filename: 'Main.java',
          code: 'System.out.println("Child");\nSystem.out.println("Done");',
          highlightLines: [1],
          showLineNumbers: true,
        },
      ],
      capabilities: ['CODE_ANALYSIS', 'JAVA_OUTPUT_TRACE'],
    });
    expect(QuestionSchema.safeParse(shortQ).success).toBe(true);

    const writtenQ = makeBaseQuestion({
      id: 'it3100-q-wr-001',
      questionType: 'written_code',
      options: [],
      correctOptionIds: [],
      writtenConfig: {
        responseFormat: 'java_code',
        modelSolution: 'public class Circle extends Shape { ... }',
        rubric: [
          { id: 'rub-1', criterion: 'Khai báo kế thừa extends Shape', required: true },
          { id: 'rub-2', criterion: 'Ghi đè @Override double area()', required: true },
        ],
      },
    });
    expect(QuestionSchema.safeParse(writtenQ).success).toBe(true);

    // Rejects short_answer missing shortAnswerConfig
    const badShort = makeBaseQuestion({
      id: 'it3100-q-sa-bad',
      questionType: 'short_answer',
      options: [],
      correctOptionIds: [],
    });
    expect(QuestionSchema.safeParse(badShort).success).toBe(false);
  });

  it('grades multiple_choice order-independently, short_answer with Java case/whitespace policies, and separates written_code SELF_CHECK', () => {
    const mcQ = makeBaseQuestion({
      id: 'it3100-q-mc-001',
      questionType: 'multiple_choice',
      options: [
        { id: 'opt-a', label: 'A', text: 'public' },
        { id: 'opt-b', label: 'B', text: 'protected' },
        { id: 'opt-c', label: 'C', text: 'private' },
      ],
      correctOptionIds: ['opt-a', 'opt-b'],
    });
    expect(gradeQuestion(mcQ, ['opt-b', 'opt-a']).outcome).toBe('CORRECT');
    const partialRes = gradeQuestion(mcQ, ['opt-a']);
    expect(partialRes.outcome).toBe('INCORRECT');
    expect(partialRes.diagnostic.isPartial).toBe(true);
    expect(partialRes.isOfficialPointAwarded).toBe(false);

    const javaOutQ = makeBaseQuestion({
      id: 'it3100-q-sa-002',
      questionType: 'short_answer',
      options: [],
      correctOptionIds: [],
      shortAnswerConfig: {
        acceptedAnswers: ['Hello\nWorld'],
        normalizationPolicy: 'JAVA_OUTPUT',
        caseSensitive: true,
        preserveInternalWhitespace: true,
        trimLineEnds: true,
        normalizeLineEndings: true,
        multiline: true,
        inputMode: 'java_output',
      },
    });
    expect(
      normalizeShortAnswer('Hello  \r\nWorld   \n', javaOutQ.shortAnswerConfig!),
    ).toBe('Hello\nWorld');
    expect(gradeQuestion(javaOutQ, { textAnswer: 'Hello  \r\nWorld  ' }).outcome).toBe('CORRECT');
    expect(gradeQuestion(javaOutQ, { textAnswer: 'hello\nworld' }).outcome).toBe('INCORRECT');
    expect(gradeQuestion(javaOutQ, { textAnswer: 'Hello World' }).outcome).toBe('INCORRECT');

    const writtenQ = makeBaseQuestion({
      id: 'it3100-q-wr-002',
      questionType: 'written_code',
      options: [],
      correctOptionIds: [],
      writtenConfig: {
        responseFormat: 'java_code',
        modelSolution: 'class A {}',
        rubric: [{ id: 'rub-1', criterion: 'Đúng cú pháp', required: true }],
      },
    });
    const wrRes = gradeQuestion(writtenQ, {
      textAnswer: 'class A { int x; }',
      selfCheckOutcome: 'correct',
    });
    expect(wrRes.gradingMode).toBe('SELF_CHECK');
    expect(wrRes.outcome).toBe('SELF_CHECK');
    expect(wrRes.verdict).toBe('self_checked_correct');
    expect(wrRes.countsTowardOfficialScore).toBe(false);
    expect(wrRes.shouldRecordMistake).toBe(false);

    const scorecard = computeScorecard(
      [mcQ, javaOutQ, writtenQ],
      { 'it3100-q-mc-001': ['opt-b', 'opt-a'] },
      { 'it3100-q-sa-002': 'Hello\nWorld', 'it3100-q-wr-002': 'class A {}' },
    );
    expect(scorecard.verifiedTotal).toBe(2);
    expect(scorecard.verifiedCorrect).toBe(2);
    expect(scorecard.selfCheckCount).toBe(1);
    expect(scorecard.writtenAnsweredCount).toBe(1);
    expect(scorecard.simulatedScaleOfficial.score).toBe(10);
  });

  it('builds IT3100 simulated mock exams and strictly refuses to fill with UNVERIFIED/CONFLICTING questions', () => {
    const pool: Question[] = [
      ...Array.from({ length: 10 }, (_, i) =>
        makeBaseQuestion({ id: `it3100-q-v-${String(i + 1).padStart(2, '0')}` }),
      ),
      makeBaseQuestion({
        id: 'it3100-q-unv-01',
        verificationStatus: 'UNVERIFIED',
        correctOptionIds: [],
        answerProvenance: { basis: 'NO_KEY_AVAILABLE', verificationNotes: 'Unverified' },
      }),
      makeBaseQuestion({
        id: 'it3100-q-wr-01',
        questionType: 'written_code',
        options: [],
        correctOptionIds: [],
        writtenConfig: {
          responseFormat: 'java_code',
          modelSolution: 'class Foo {}',
          rubric: [{ id: 'r-1', criterion: 'Valid class', required: true }],
        },
      }),
    ];

    const built = buildSimulatedMockExam(pool, {
      subjectId: 'it3100',
      mcqCount: 45,
      writtenCount: 2,
      durationMinutes: 70,
    });
    expect(built.isSimulatedConfig).toBe(true);
    expect(built.mcqQuestionIds).toHaveLength(10);
    expect(built.writtenQuestionIds).toHaveLength(1);
    expect(built.questionOrder).not.toContain('it3100-q-unv-01');
    expect(built.mcqShortfallCount).toBe(35);
    expect(built.writtenShortfallCount).toBe(1);
    expect(built.shortfallCount).toBe(36);

    const attempt: ExamAttemptRecord = {
      attemptId: 'att-it3100-1',
      subjectId: 'it3100',
      revision: 1,
      mistakesSynced: false,
      mode: 'blueprint',
      examId: null,
      title: built.title,
      accessMode: 'strict_exam',
      status: 'submitted',
      includeProvisional: false,
      durationMinutes: 70,
      startedAt: 1000,
      deadlineAt: 4201000,
      submittedAt: 10000,
      questionOrder: built.questionOrder,
      activeQuestionId: built.questionOrder[0] ?? null,
      flaggedQuestionIds: [],
      answers: { 'it3100-q-v-01': ['opt-b'] },
      textAnswers: { 'it3100-q-wr-01': 'class Foo { int a; }' },
      updatedAt: 10000,
    };
    const report = evaluateExamAttempt(attempt, pool, [], 10000);
    expect(report.scorecard.verifiedTotal).toBe(10);
    expect(report.scorecard.verifiedCorrect).toBe(1);
    expect(report.scorecard.selfCheckCount).toBe(1);
    expect(report.scorecard.writtenAnsweredCount).toBe(1);
    expect(report.wrongQuestionIds).not.toContain('it3100-q-wr-01');
  });

  it('preserves v1.2 <-> v1.3 Cloud Sync, backup v1->v2 upgrade, textAnswer conflict detection, and immutable closed exam post-self-check', async () => {
    const legacyCaps = parseSyncClientCapabilities(null);
    expect(legacyCaps.isLegacyV12).toBe(true);
    expect(legacyCaps.supportsIt3100).toBe(false);

    const v13Caps = parseSyncClientCapabilities(SYNC_CAPABILITIES_V13_VALUE);
    expect(v13Caps.isLegacyV12).toBe(false);
    expect(v13Caps.supportsIt3100).toBe(true);
    expect(v13Caps.supportsAnswersV2).toBe(true);

    const v13Settings = {
      id: 'singleton',
      examDates: { it3190: '2026-07-01', it3180: null, it3120: null, it3100: '2026-07-10' },
      dailyMinutes: { it3190: 60, it3180: 60, it3120: 60, it3100: 90 },
      fieldClocks: {
        examDates: { it3100: '1780000000000:0001:dev12345' },
        dailyMinutes: { it3100: '1780000000000:0001:dev12345' },
      },
      updatedAt: 1780000000000,
    };
    const projectedLegacy = projectAppSettingsForLegacyV12(v13Settings);
    expect((projectedLegacy.examDates as Record<string, unknown>).it3100).toBeUndefined();
    expect(
      ((projectedLegacy.fieldClocks as Record<string, Record<string, unknown>>).examDates).it3100,
    ).toBeUndefined();

    const mergedPush = preserveNonLegacyAppSettingsFields(
      {
        id: 'singleton',
        examDates: { it3190: '2026-07-05', it3180: null, it3120: null },
        dailyMinutes: { it3190: 75, it3180: 60, it3120: 60 },
        fieldClocks: { examDates: { it3190: '1780000001000:0001:dev99999' }, dailyMinutes: {} },
        updatedAt: 1780000001000,
      },
      v13Settings,
    );
    expect((mergedPush.examDates as Record<string, unknown>).it3100).toBe('2026-07-10');
    expect((mergedPush.dailyMinutes as Record<string, unknown>).it3100).toBe(90);

    // Backup v1 -> v2 upgrade
    const migrated = migrateBackup({
      format: 'exam-studio-backup',
      schemaVersion: 1,
      appVersion: '1.2.0',
      exportedAt: '2026-12-09T00:00:00Z',
      scope: 'all',
      subjectId: null,
      tables: {
        appSettings: [
          {
            id: 'singleton',
            theme: 'dark',
            fontSize: 'md',
            compactMode: false,
            examDates: { it3190: '2026-07-01', it3180: null, it3120: null },
            dailyMinutes: { it3190: 90, it3180: 60, it3120: 60 },
            lastVisitedRoute: null,
            lastSubjectId: 'it3190',
            schemaNoticeDismissed: false,
            updatedAt: 1000,
          },
        ],
      },
    });
    expect(migrated.migratedFromVersion).toBe(1);
    expect(migrated.payload.schemaVersion).toBe(2);
    expect(migrated.payload.tables.appSettings[0]?.examDates.it3100).toBeNull();
    expect(migrated.payload.tables.appSettings[0]?.dailyMinutes.it3100).toBe(60);

    // Draft divergence detects conflicting Java textAnswer edits
    const div = computeDraftDivergence(
      { selectedOptionIds: [], textAnswer: 'class A {}', scratchpad: '', answerContractVersion: 1 },
      { selectedOptionIds: [], textAnswer: 'class B {}', scratchpad: '', answerContractVersion: 1 },
    );
    expect(div.textAnswerDiffers).toBe(true);
    expect(div.needsUserResolution).toBe(true);

    // mergeExamAttempt merges disjoint textAnswers for in_progress attempts
    const baseAttempt = {
      attemptId: 'att-merge-1',
      subjectId: 'it3100' as const,
      revision: 1,
      mistakesSynced: false,
      mode: 'blueprint' as const,
      examId: null,
      title: 'IT3100 Mock',
      accessMode: 'strict_exam' as const,
      status: 'in_progress' as const,
      includeProvisional: false,
      durationMinutes: 70,
      startedAt: 1000,
      deadlineAt: 4201000,
      questionOrder: ['it3100-q-wr-01', 'it3100-q-wr-02'],
      activeQuestionId: 'it3100-q-wr-01',
      flaggedQuestionIds: [],
      answers: {},
      updatedAt: 2000,
    };
    const mergedExam = mergeExamAttempt(
      { ...baseAttempt, textAnswers: { 'it3100-q-wr-01': 'class One {}' } },
      { ...baseAttempt, textAnswers: { 'it3100-q-wr-02': 'class Two {}' } },
      '1780000000001:0000:devaaaaa',
      '1780000000002:0000:devbbbbb',
    );
    expect(mergedExam.payload.textAnswers).toEqual({
      'it3100-q-wr-01': 'class One {}',
      'it3100-q-wr-02': 'class Two {}',
    });

    // savePostExamSelfCheck persists without mutating closed exam_attempt
    const testDb = new ExamStudioDatabase(`test_self_check_${Date.now()}`);
    try {
      const saved = await savePostExamSelfCheck(
        {
          subjectId: 'it3100',
          questionId: 'it3100-q-wr-01',
          examAttemptId: 'att-closed-1',
          textAnswer: 'public class Dog extends Animal {}',
          selfCheckOutcome: 'partial',
          selfCheckRubricIds: ['rub-1'],
          verificationStatus: 'VERIFIED',
          answerContractVersion: 1,
          contentVersion: '1.0.0',
        },
        testDb,
      );
      expect(saved.progress.correctCount).toBe(0);
      expect(saved.progress.wrongCount).toBe(0);
      expect(saved.progress.lastSelfCheckOutcome).toBe('partial');
      expect(await testDb.practiceAttempts.count()).toBe(1);
    } finally {
      testDb.close();
      await testDb.delete();
    }
  });
});
