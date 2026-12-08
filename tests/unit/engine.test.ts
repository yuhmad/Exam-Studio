import { describe, expect, it, vi } from 'vitest';
import {
  PackLoadError,
  buildCustomMockExam,
  buildFlashcardQueue,
  buildMockExamFromOriginal,
  clearPackCache,
  compareExamAttempts,
  computeCrossSubjectAnalytics,
  computePracticeFacetCounts,
  computeScorecard,
  computeSubjectAnalytics,
  createExamAttemptRecord,
  createPracticeFilterContext,
  createStaleAsyncGuard,
  detectAnswerContractStaleness,
  evaluateExamAttempt,
  filterPracticeQuestions,
  findStaleDraftRecords,
  findStaleProgressRecords,
  generateStudyRoadmap,
  getExamCountdownState,
  getFlashcardMasteryLevel,
  gradeQuestion,
  loadAllSubjectManifests,
  loadFullSubjectPack,
  loadSubjectManifest,
  outcomeToVerdict,
  questionHasFormula,
  rateFlashcard,
  resolveMaterialAccess,
  summarizeFlashcardsByChapter,
} from '@/core/engine';
import { SMOKE_PACK_IT3190 } from '@/data/fixtures/smoke-pack';
import type {
  Chapter,
  ExamAttemptRecord,
  Flashcard,
  MaterialRecord,
  Question,
  QuestionDraftRecord,
  QuestionProgressRecord,
} from '@/core/types';

const smokeQ1 = SMOKE_PACK_IT3190.questions[0]!; // single_choice, VERIFIED, KaTeX, opt-c
const smokeQ2 = SMOKE_PACK_IT3190.questions[1]!; // multiple_choice, PROVISIONAL, [opt-a, opt-b]
const smokeQ3 = SMOKE_PACK_IT3190.questions[2]!; // true_false, CONFLICTING
const smokeQ4 = SMOKE_PACK_IT3190.questions[3]!; // single_choice, UNVERIFIED
const smokeExam = SMOKE_PACK_IT3190.exams[0]!;
const smokeChapter = SMOKE_PACK_IT3190.chapters[0]!;
const smokeLesson = SMOKE_PACK_IT3190.lessons[0]!;
const smokeCard = SMOKE_PACK_IT3190.flashcards[0]!;
const smokeMaterial = SMOKE_PACK_IT3190.materials[0]!;

function makeVerifiedMultiQuestion(id = 'it3190-q-multi-verified'): Question {
  return {
    ...smokeQ2,
    id,
    verificationStatus: 'VERIFIED',
    answerProvenance: {
      basis: 'OFFICIAL_KEY',
      verificationNotes: 'Verified multi-select test fixture.',
    },
    answerContractVersion: 2,
  };
}

function makeVerifiedTrueFalse(id = 'it3190-q-tf-verified'): Question {
  return {
    ...smokeQ3,
    id,
    correctOptionIds: ['opt-false'],
    verificationStatus: 'VERIFIED',
    answerProvenance: {
      basis: 'LECTURER_SLIDE_PROOF',
      verificationNotes: 'Verified true/false test fixture.',
    },
  };
}

describe('grading engine', () => {
  it('grades VERIFIED single_choice correctly for match, wrong, and blank', () => {
    const ok = gradeQuestion(smokeQ1, ['opt-c']);
    expect(ok.outcome).toBe('CORRECT');
    expect(ok.verdict).toBe('correct');
    expect(ok.countsTowardOfficialScore).toBe(true);
    expect(ok.isOfficialPointAwarded).toBe(true);
    expect(ok.shouldRecordMistake).toBe(false);

    const wrong = gradeQuestion(smokeQ1, ['opt-b']);
    expect(wrong.outcome).toBe('INCORRECT');
    expect(wrong.verdict).toBe('incorrect');
    expect(wrong.countsTowardOfficialScore).toBe(true);
    expect(wrong.isOfficialPointAwarded).toBe(false);
    expect(wrong.shouldRecordMistake).toBe(true);

    const blank = gradeQuestion(smokeQ1, []);
    expect(blank.outcome).toBe('UNANSWERED');
    expect(blank.countsTowardOfficialScore).toBe(true);
    expect(blank.isOfficialPointAwarded).toBe(false);
    expect(blank.shouldRecordMistake).toBe(false);
  });

  it('rejects multiple selected options on VERIFIED single_choice and separates invalid IDs', () => {
    const multiPick = gradeQuestion(smokeQ1, ['opt-c', 'opt-b']);
    expect(multiPick.outcome).toBe('INCORRECT');
    expect(multiPick.isOfficialPointAwarded).toBe(false);

    const withInvalid = gradeQuestion(smokeQ1, ['opt-c', 'opt-ghost', 'opt-c']);
    expect(withInvalid.selectedOptionIds).toEqual(['opt-c']);
    expect(withInvalid.invalidOptionIds).toEqual(['opt-ghost']);
    expect(withInvalid.outcome).toBe('CORRECT');
  });

  it('grades VERIFIED multiple_choice strictly by exact set match with partial diagnostic', () => {
    const mq = makeVerifiedMultiQuestion();

    const exact = gradeQuestion(mq, ['opt-b', 'opt-a']);
    expect(exact.outcome).toBe('CORRECT');
    expect(exact.isOfficialPointAwarded).toBe(true);
    expect(exact.diagnostic).toEqual({
      matched: ['opt-a', 'opt-b'],
      missed: [],
      extra: [],
      isExactMatch: true,
      isPartial: false,
    });

    // Partial selection NEVER awards an official point!
    const partial = gradeQuestion(mq, ['opt-a']);
    expect(partial.outcome).toBe('INCORRECT');
    expect(partial.isOfficialPointAwarded).toBe(false);
    expect(partial.diagnostic).toEqual({
      matched: ['opt-a'],
      missed: ['opt-b'],
      extra: [],
      isExactMatch: false,
      isPartial: true,
    });

    const withExtra = gradeQuestion(mq, ['opt-a', 'opt-b', 'opt-c']);
    expect(withExtra.outcome).toBe('INCORRECT');
    expect(withExtra.diagnostic.extra).toEqual(['opt-c']);
    expect(withExtra.diagnostic.isPartial).toBe(true);
  });

  it('grades VERIFIED true_false accurately', () => {
    const tf = makeVerifiedTrueFalse();
    expect(gradeQuestion(tf, ['opt-false']).outcome).toBe('CORRECT');
    expect(gradeQuestion(tf, ['opt-true']).outcome).toBe('INCORRECT');
  });

  it('separates PROVISIONAL from official score and NEVER auto-grades CONFLICTING or UNVERIFIED', () => {
    const provMatch = gradeQuestion(smokeQ2, ['opt-a', 'opt-b']);
    expect(provMatch.outcome).toBe('PROVISIONAL_MATCH');
    expect(provMatch.countsTowardOfficialScore).toBe(false);
    expect(provMatch.countsTowardProvisionalScore).toBe(true);
    expect(provMatch.isOfficialPointAwarded).toBe(false);
    expect(provMatch.isProvisionalMatch).toBe(true);
    expect(provMatch.shouldRecordMistake).toBe(false);

    const provMiss = gradeQuestion(smokeQ2, ['opt-c']);
    expect(provMiss.outcome).toBe('PROVISIONAL_MISMATCH');
    expect(provMiss.countsTowardOfficialScore).toBe(false);
    expect(provMiss.shouldRecordMistake).toBe(false);

    const conflicting = gradeQuestion(smokeQ3, ['opt-true']);
    expect(conflicting.outcome).toBe('UNGRADED_CONFLICTING');
    expect(conflicting.countsTowardOfficialScore).toBe(false);
    expect(conflicting.countsTowardProvisionalScore).toBe(false);
    expect(conflicting.shouldRecordMistake).toBe(false);
    expect(conflicting.correctOptionIds).toEqual([]);

    const unverified = gradeQuestion(smokeQ4, ['opt-a']);
    expect(unverified.outcome).toBe('UNGRADED_UNVERIFIED');
    expect(unverified.countsTowardOfficialScore).toBe(false);
    expect(unverified.countsTowardProvisionalScore).toBe(false);
    expect(unverified.shouldRecordMistake).toBe(false);
    expect(unverified.correctOptionIds).toEqual([]);

    expect(outcomeToVerdict('UNGRADED_CONFLICTING')).toBe('ungraded_conflicting');
    expect(outcomeToVerdict('UNGRADED_UNVERIFIED')).toBe('ungraded_unverified');
  });

  it('computes honest separated scorecard with simulated 10-point scale flag', () => {
    const summary = computeScorecard(SMOKE_PACK_IT3190.questions, {
      [smokeQ1.id]: ['opt-c'],
      [smokeQ2.id]: ['opt-c'], // provisional mismatch
      [smokeQ3.id]: ['opt-true'], // conflicting — MUST NOT penalize
      [smokeQ4.id]: ['opt-a'], // unverified — MUST NOT penalize
    });

    expect(summary.totalQuestions).toBe(4);
    expect(summary.answeredCount).toBe(4);
    expect(summary.verifiedTotal).toBe(1);
    expect(summary.verifiedCorrect).toBe(1);
    expect(summary.verifiedWrong).toBe(0);
    expect(summary.verifiedPercent).toBe(100);
    expect(summary.provisionalTotal).toBe(1);
    expect(summary.provisionalMatched).toBe(0);
    expect(summary.provisionalMismatched).toBe(1);
    expect(summary.provisionalPercent).toBe(0);
    expect(summary.conflictingCount).toBe(1);
    expect(summary.unverifiedCount).toBe(1);
    expect(summary.ungradedTotal).toBe(2);
    expect(summary.simulatedScaleOfficial.isSimulatedScale).toBe(true);
    expect(summary.simulatedScaleOfficial.score).toBe(10);
    expect(summary.simulatedScaleIndicative?.isSimulatedScale).toBe(true);
    expect(summary.simulatedScaleIndicative?.score).toBe(5);
  });

  it('detects stale answerContractVersion across progress and draft records (REG-012)', () => {
    const mq = makeVerifiedMultiQuestion(); // answerContractVersion = 2
    expect(detectAnswerContractStaleness(mq, { answerContractVersion: 2 }).isStale).toBe(false);
    expect(detectAnswerContractStaleness(mq, { answerContractVersion: 1 }).isStale).toBe(true);
    expect(detectAnswerContractStaleness(mq, null).isStale).toBe(true);

    const progress: QuestionProgressRecord[] = [
      {
        id: `it3190:${mq.id}`,
        subjectId: 'it3190',
        questionId: mq.id,
        attemptCount: 1,
        correctCount: 1,
        wrongCount: 0,
        lastSelectedOptionIds: ['opt-a', 'opt-b'],
        lastVerdict: 'correct',
        answerContractVersion: 1,
        contentVersion: '1.0.0',
        firstAttemptAt: 1000,
        lastAttemptAt: 1000,
        updatedAt: 1000,
      },
    ];
    const drafts: QuestionDraftRecord[] = [
      {
        id: `it3190:${mq.id}`,
        subjectId: 'it3190',
        questionId: mq.id,
        selectedOptionIds: ['opt-a'],
        scratchpad: '',
        revealedHintLevel: 0,
        collapsedHintLevels: [],
        answerContractVersion: 1,
        contentVersion: '1.0.0',
        updatedAt: 1000,
      },
    ];
    expect(findStaleProgressRecords([mq], progress)).toHaveLength(1);
    expect(findStaleDraftRecords([mq], drafts)).toHaveLength(1);
  });
});

describe('mockExam engine', () => {
  it('builds mock exam from OriginalExam preserving order and flagging non-VERIFIED items', () => {
    const built = buildMockExamFromOriginal(smokeExam, SMOKE_PACK_IT3190.questions);
    expect(built.questionOrder).toEqual(smokeExam.questionOrder);
    expect(built.verifiedIds).toEqual([smokeQ1.id]);
    expect(built.provisionalIds).toEqual([smokeQ2.id]);
    expect(built.ungradedReviewOnlyIds).toEqual([smokeQ3.id, smokeQ4.id]);
    expect(built.bannerCounts).toEqual({
      total: 4,
      verified: 1,
      provisional: 1,
      conflicting: 1,
      unverified: 1,
      ungradedReviewOnly: 2,
    });
    expect(built.bannerNoticeVi).toContain('1/4');

    // Never injects GENERATED_PRACTICE even if referenced inside an exam
    const pollutedQuestions = SMOKE_PACK_IT3190.questions.map((q) =>
      q.id === smokeQ4.id ? { ...q, sourceType: 'GENERATED_PRACTICE' as const } : q,
    );
    const cleaned = buildMockExamFromOriginal(smokeExam, pollutedQuestions);
    expect(cleaned.questionOrder).not.toContain(smokeQ4.id);
    expect(cleaned.missingQuestionIds).toEqual([smokeQ4.id]);
  });

  it('excludes UNVERIFIED and CONFLICTING from custom mock pool and respects includeProvisional', () => {
    const otherSubjectQ: Question = {
      ...smokeQ1,
      id: 'it3180-q-foreign',
      subjectId: 'it3180',
    };
    const pool = [
      ...SMOKE_PACK_IT3190.questions,
      makeVerifiedMultiQuestion(),
      makeVerifiedTrueFalse(),
      otherSubjectQ,
    ];

    const strict = buildCustomMockExam(pool, {
      subjectId: 'it3190',
      count: 10,
      durationMinutes: 30,
      seed: 42,
    });
    expect(strict.actualCount).toBe(3);
    expect(strict.shortfallCount).toBe(7);
    expect(strict.provisionalIds).toEqual([]);
    expect(strict.ungradedReviewOnlyIds).toEqual([]);
    expect(strict.questionOrder).not.toContain('it3180-q-foreign');

    // Deterministic order with identical seed
    const strictAgain = buildCustomMockExam(pool, {
      subjectId: 'it3190',
      count: 10,
      durationMinutes: 30,
      seed: 42,
    });
    expect(strictAgain.questionOrder).toEqual(strict.questionOrder);

    // includeProvisional adds PROVISIONAL, still strictly rejects CONFLICTING/UNVERIFIED
    const withProv = buildCustomMockExam(pool, {
      subjectId: 'it3190',
      count: 10,
      durationMinutes: 30,
      includeProvisional: true,
      seed: 42,
    });
    expect(withProv.actualCount).toBe(4);
    expect(withProv.questionOrder).toContain(smokeQ2.id);
    expect(withProv.questionOrder).not.toContain(smokeQ3.id);
    expect(withProv.questionOrder).not.toContain(smokeQ4.id);
  });

  it('computes reload-safe wall-clock countdown and triggers auto-submit at zero', () => {
    const startMs = 1_700_000_000_000;
    const built = buildMockExamFromOriginal(smokeExam, SMOKE_PACK_IT3190.questions, {
      durationMinutesOverride: 10,
    });
    const attempt = createExamAttemptRecord(built, { nowMs: startMs });
    expect(attempt.deadlineAt).toBe(startMs + 600_000);

    // Reload after 6 minutes -> 4 minutes left (5m warning active)
    const after6m = getExamCountdownState(attempt.deadlineAt, startMs + 360_000);
    expect(after6m.remainingSeconds).toBe(240);
    expect(after6m.formatted).toBe('04:00');
    expect(after6m.isWarning5m).toBe(true);
    expect(after6m.isUrgent1m).toBe(false);
    expect(after6m.shouldAutoSubmit).toBe(false);

    // Reload with 30 seconds left -> urgent
    const urgent = getExamCountdownState(attempt.deadlineAt, startMs + 570_000);
    expect(urgent.isUrgent1m).toBe(true);
    expect(urgent.shouldAutoSubmit).toBe(false);

    // Reload past deadline -> auto-submit triggered
    const expired = getExamCountdownState(attempt.deadlineAt, startMs + 650_000);
    expect(expired.remainingSeconds).toBe(0);
    expect(expired.formatted).toBe('00:00');
    expect(expired.shouldAutoSubmit).toBe(true);
  });

  it('evaluates exam attempts, compares deltas, and detects snapshot contract drift', () => {
    const startMs = 1_700_000_000_000;
    const built = buildMockExamFromOriginal(smokeExam, SMOKE_PACK_IT3190.questions);
    const attempt1: ExamAttemptRecord = {
      ...createExamAttemptRecord(built, { attemptId: 'att-1', nowMs: startMs }),
      status: 'submitted',
      submittedAt: startMs + 300_000,
      answers: {
        [smokeQ1.id]: ['opt-a'], // wrong verified
        [smokeQ3.id]: ['opt-true'], // conflicting (ignored in official wrong list!)
      },
    };
    const r1 = evaluateExamAttempt(
      attempt1,
      SMOKE_PACK_IT3190.questions,
      SMOKE_PACK_IT3190.chapters,
    );
    expect(r1.snapshot.officialAccuracyPercent).toBe(0);
    expect(r1.wrongQuestionIds).toEqual([smokeQ1.id]);
    expect(r1.ungradedExcluded.totalExcluded).toBe(2);
    expect(r1.elapsedSeconds).toBe(300);

    const attempt2: ExamAttemptRecord = {
      ...createExamAttemptRecord(built, { attemptId: 'att-2', nowMs: startMs + 1_000_000 }),
      status: 'submitted',
      submittedAt: startMs + 1_240_000,
      answers: {
        [smokeQ1.id]: ['opt-c'], // correct verified
      },
      snapshot: r1.snapshot,
    };
    const bumpedQuestions = SMOKE_PACK_IT3190.questions.map((q) =>
      q.id === smokeQ1.id ? { ...q, answerContractVersion: 2 } : q,
    );
    const r2 = evaluateExamAttempt(
      attempt2,
      bumpedQuestions,
      SMOKE_PACK_IT3190.chapters,
    );
    expect(r2.snapshot.officialAccuracyPercent).toBe(100);
    expect(r2.staleContractQuestionIds).toEqual([smokeQ1.id]);

    const delta = compareExamAttempts(r2, r1);
    expect(delta.deltaOfficialPercent).toBe(100);
    expect(delta.deltaVerifiedCorrect).toBe(1);
    expect(delta.deltaElapsedSeconds).toBe(-60);
    expect(delta.improvedChapters.map((c) => c.chapterId)).toEqual(['it3190-ch-01']);
  });
});

describe('roadmap engine', () => {
  it('never fabricates exam dates or completion when untouched, then tracks real progress', () => {
    const fresh = generateStudyRoadmap({
      subjectId: 'it3190',
      chapters: SMOKE_PACK_IT3190.chapters,
      lessons: SMOKE_PACK_IT3190.lessons,
      questions: SMOKE_PACK_IT3190.questions,
      exams: SMOKE_PACK_IT3190.exams,
      materials: SMOKE_PACK_IT3190.materials,
      mode: 'STANDARD',
      dailyMinutes: 60,
    });

    expect(fresh.hasExamSchedule).toBe(false);
    expect(fresh.daysRemaining).toBeNull();
    expect(fresh.overallCompletion.completionPercent).toBe(0);
    expect(fresh.overallCompletion.completedLessons).toBe(0);
    expect(fresh.overallCompletion.attemptedQuestions).toBe(0);
    // Links to original PDF pages included
    const lessonTask = fresh.days
      .flatMap((d) => d.tasks)
      .find((t) => t.kind === 'LESSON');
    expect(lessonTask?.materialRefs[0]).toMatchObject({
      materialId: 'it3190-mat-001',
      pdfPage: 1,
    });

    // Mark lesson completed + 2 questions attempted
    const updated = generateStudyRoadmap({
      subjectId: 'it3190',
      chapters: SMOKE_PACK_IT3190.chapters,
      lessons: SMOKE_PACK_IT3190.lessons,
      questions: SMOKE_PACK_IT3190.questions,
      exams: SMOKE_PACK_IT3190.exams,
      materials: SMOKE_PACK_IT3190.materials,
      lessonProgress: [
        {
          id: `it3190:${smokeLesson.id}`,
          subjectId: 'it3190',
          lessonId: smokeLesson.id,
          openedAt: 100,
          lastViewedAt: 200,
          completedAt: 200,
          updatedAt: 200,
        },
      ],
      questionProgress: [
        {
          id: `it3190:${smokeQ1.id}`,
          subjectId: 'it3190',
          questionId: smokeQ1.id,
          attemptCount: 1,
          correctCount: 1,
          wrongCount: 0,
          lastSelectedOptionIds: ['opt-c'],
          lastVerdict: 'correct',
          answerContractVersion: 1,
          contentVersion: '1.0.0',
          firstAttemptAt: 200,
          lastAttemptAt: 200,
          updatedAt: 200,
        },
      ],
      daysRemaining: 5,
      mode: 'INTENSIVE',
      dailyMinutes: 90,
    });

    expect(updated.hasExamSchedule).toBe(true);
    expect(updated.daysRemaining).toBe(5);
    expect(updated.overallCompletion.completedLessons).toBe(1);
    expect(updated.overallCompletion.attemptedQuestions).toBe(1);
    // (1 lesson + 1 question) / (1 lesson + 4 questions) = 40%
    expect(updated.overallCompletion.completionPercent).toBe(40);
  });
});

describe('flashcards engine', () => {
  it('updates mastery levels across AGAIN/HARD/GOOD/EASY and prioritizes overdue weak cards', () => {
    const now = 1_700_000_000_000;
    const card2: Flashcard = { ...smokeCard, id: 'it3190-fc-01-002' };
    const card3: Flashcard = { ...smokeCard, id: 'it3190-fc-01-003' };

    expect(getFlashcardMasteryLevel(null)).toBe('NEW');

    // Rate card1 AGAIN -> learning, due in 10 minutes
    const rAgain = rateFlashcard(smokeCard, 'AGAIN', null, now - 3_600_000);
    expect(rAgain.masteryLevel).toBe('LEARNING');
    expect(rAgain.record.againCount).toBe(1);
    expect(rAgain.record.streak).toBe(0);

    // Rate card2 GOOD three times until mastered
    let prog2 = rateFlashcard(card2, 'GOOD', null, now - 30 * 86_400_000).record;
    prog2 = rateFlashcard(card2, 'GOOD', prog2, now - 25 * 86_400_000).record;
    prog2 = rateFlashcard(card2, 'EASY', prog2, now - 20 * 86_400_000).record;
    const prog2Outcome = rateFlashcard(card2, 'EASY', prog2, now - 16 * 86_400_000);
    expect(prog2Outcome.masteryLevel).toBe('MASTERED');

    // Force card2 overdue so queue order compares overdue-weak (card1) > overdue-regular (card2) > new (card3)
    const overdueCard2 = { ...prog2Outcome.record, nextDueAt: now - 1_000 };
    const queue = buildFlashcardQueue(
      [card3, card2, smokeCard],
      [overdueCard2, rAgain.record],
      { nowMs: now },
    );
    expect(queue.items.map((i) => i.card.id)).toEqual([
      smokeCard.id,
      card2.id,
      card3.id,
    ]);
    expect(queue.overdueWeakCount).toBe(1);
    expect(queue.newCount).toBe(1);

    const summary = summarizeFlashcardsByChapter(
      [smokeCard, card2, card3],
      SMOKE_PACK_IT3190.chapters,
      [overdueCard2, rAgain.record],
      now,
    );
    expect(summary.total).toBe(3);
    expect(summary.masteredCount).toBe(1);
    expect(summary.learningCount).toBe(1);
    expect(summary.newCount).toBe(1);
    expect(summary.dueCount).toBe(2);
  });
});

describe('filters engine', () => {
  it('filters with Vietnamese diacritic-insensitive search, formula flag, semester, and cross-filtered facet counts', () => {
    const ctx = createPracticeFilterContext({
      subjectId: 'it3190',
      exams: SMOKE_PACK_IT3190.exams,
      contexts: SMOKE_PACK_IT3190.contexts,
      bookmarks: [
        {
          id: `it3190:${smokeQ2.id}`,
          subjectId: 'it3190',
          questionId: smokeQ2.id,
          chapterId: smokeChapter.id,
          note: 'Xem lại pruning',
          createdAt: 1,
          updatedAt: 1,
        },
      ],
    });

    // Diacritic-insensitive search for "độ sâu" -> "do sau" matches smokeQ2
    const foundVi = filterPracticeQuestions(
      SMOKE_PACK_IT3190.questions,
      { subjectId: 'it3190', searchQuery: 'do sau cat tia' },
      ctx,
    );
    expect(foundVi.map((q) => q.id)).toEqual([smokeQ2.id]);

    // Formula filter matches KaTeX question smokeQ1
    expect(questionHasFormula(smokeQ1)).toBe(true);
    expect(questionHasFormula(smokeQ4)).toBe(false);
    const formulaOnly = filterPracticeQuestions(
      SMOKE_PACK_IT3190.questions,
      { hasFormulaOnly: true },
      ctx,
    );
    expect(formulaOnly.map((q) => q.id)).toEqual([smokeQ1.id]);

    // Semester filter resolves via OriginalExam
    const sem20241 = filterPracticeQuestions(
      SMOKE_PACK_IT3190.questions,
      { semester: '20241' },
      ctx,
    );
    expect(sem20241).toHaveLength(4);

    // Cross-filtered facet counts keep sibling verification status counts visible
    const facets = computePracticeFacetCounts(
      SMOKE_PACK_IT3190.questions,
      { subjectId: 'it3190', verificationStatuses: ['VERIFIED'] },
      ctx,
    );
    expect(facets.totalMatching).toBe(1);
    expect(facets.byVerificationStatus).toEqual({
      VERIFIED: 1,
      PROVISIONAL: 1,
      CONFLICTING: 1,
      UNVERIFIED: 1,
    });
    expect(facets.byProgress.BOOKMARKED).toBe(0); // Q2 is PROVISIONAL, excluded by VERIFIED filter
  });
});

describe('analytics engine', () => {
  it('returns neutral starter recommendation with zero fabricated stats before any attempt', () => {
    const empty = computeSubjectAnalytics({
      subjectId: 'it3190',
      chapters: SMOKE_PACK_IT3190.chapters,
      lessons: SMOKE_PACK_IT3190.lessons,
      questions: SMOKE_PACK_IT3190.questions,
      flashcards: SMOKE_PACK_IT3190.flashcards,
    });

    expect(empty.hasAnyActivity).toBe(false);
    expect(empty.accuracyPercent).toBeNull();
    expect(empty.lessonProgressPercent).toBe(0);
    expect(empty.latestMockExam).toBeNull();
    expect(empty.recommendations.map((r) => r.kind)).toEqual(['START_FRESH']);
  });

  it('produces evidence-based weak-topic recommendation and picks latest active session across subjects', () => {
    const mlAnalytics = computeSubjectAnalytics({
      subjectId: 'it3190',
      chapters: SMOKE_PACK_IT3190.chapters,
      lessons: SMOKE_PACK_IT3190.lessons,
      questions: SMOKE_PACK_IT3190.questions,
      flashcards: SMOKE_PACK_IT3190.flashcards,
      questionProgress: [
        {
          id: `it3190:${smokeQ1.id}`,
          subjectId: 'it3190',
          questionId: smokeQ1.id,
          attemptCount: 2,
          correctCount: 0,
          wrongCount: 2,
          lastSelectedOptionIds: ['opt-a'],
          lastVerdict: 'incorrect',
          answerContractVersion: 1,
          contentVersion: '1.0.0',
          firstAttemptAt: 100,
          lastAttemptAt: 200,
          updatedAt: 200,
        },
      ],
      practiceSessions: [
        {
          sessionId: 'ps-ml',
          subjectId: 'it3190',
          activeQuestionId: smokeQ1.id,
          questionIds: [smokeQ1.id],
          filters: {},
          scopeLabel: 'Ôn Entropy',
          startedAt: 100,
          updatedAt: 500,
        },
      ],
    });

    expect(mlAnalytics.accuracyPercent).toBe(0);
    expect(mlAnalytics.recommendations.some((r) => r.kind === 'WEAK_TOPIC')).toBe(true);

    const seChapter: Chapter = {
      ...smokeChapter,
      id: 'it3180-ch-01',
      subjectId: 'it3180',
      topics: [
        {
          ...smokeChapter.topics[0]!,
          id: 'it3180-tp-agile',
          subjectId: 'it3180',
          chapterId: 'it3180-ch-01',
        },
      ],
    };
    const seAnalytics = computeSubjectAnalytics({
      subjectId: 'it3180',
      chapters: [seChapter],
      lessons: [],
      questions: [],
      flashcards: [],
      practiceSessions: [
        {
          sessionId: 'ps-se',
          subjectId: 'it3180',
          activeQuestionId: null,
          questionIds: ['it3180-q-1'],
          filters: {},
          scopeLabel: 'Luyện Agile',
          startedAt: 900,
          updatedAt: 950,
        },
      ],
    });

    const cross = computeCrossSubjectAnalytics([mlAnalytics, seAnalytics]);
    expect(cross.totalQuestions).toBe(4);
    expect(cross.lastActiveSession?.id).toBe('ps-se');
    expect(cross.lastActiveSession?.subjectId).toBe('it3180');
  });
});

describe('packLoader & publicationStatus runtime gate', () => {
  it('loads manifest & full pack with Zod validation and respects AbortSignal & stale guard', async () => {
    clearPackCache();
    const map: Record<string, unknown> = {
      '/packs/it3190/manifest.json': SMOKE_PACK_IT3190.manifest,
      '/packs/it3190/chapters.json': SMOKE_PACK_IT3190.chapters,
      '/packs/it3190/lessons.json': SMOKE_PACK_IT3190.lessons,
      '/packs/it3190/questions.json': SMOKE_PACK_IT3190.questions,
      '/packs/it3190/exams.json': SMOKE_PACK_IT3190.exams,
      '/packs/it3190/cheatsheets.json': SMOKE_PACK_IT3190.cheatsheets,
      '/packs/it3190/flashcards.json': SMOKE_PACK_IT3190.flashcards,
      '/packs/it3190/materials.json': SMOKE_PACK_IT3190.materials,
      '/packs/it3190/contexts.json': SMOKE_PACK_IT3190.contexts,
    };

    const mockFetch = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      const data = map[url];
      if (!data) {
        return new Response('Not Found', { status: 404 });
      }
      return new Response(JSON.stringify(data), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      });
    }) as unknown as typeof fetch;

    const manifest = await loadSubjectManifest('it3190', { fetchImpl: mockFetch });
    expect(manifest.courseCode).toBe('IT3190');

    const full = await loadFullSubjectPack('it3190', { fetchImpl: mockFetch });
    expect(full.questions).toHaveLength(4);
    expect(full.materials).toHaveLength(1);

    // Partial manifest load does not throw when other subjects return 404
    const all = await loadAllSubjectManifests({ fetchImpl: mockFetch });
    expect(all.manifests.it3190?.courseCode).toBe('IT3190');
    expect(all.errors.it3180?.code).toBe('HTTP_ERROR');

    // Aborted signal fails cleanly with ABORTED code
    const ac = new AbortController();
    ac.abort();
    await expect(
      loadSubjectManifest('it3190', { signal: ac.signal, fetchImpl: mockFetch }),
    ).rejects.toMatchObject({ code: 'ABORTED' } satisfies Partial<PackLoadError>);

    // Monotonic request token guard (REG-003)
    const guard = createStaleAsyncGuard();
    const t1 = guard.next();
    const t2 = guard.next();
    expect(guard.isCurrent(t1)).toBe(false);
    expect(guard.isCurrent(t2)).toBe(true);
    guard.invalidate();
    expect(guard.isCurrent(t2)).toBe(false);
  });

  it('enforces publicationStatus gate in production while serving /local-materials in dev', () => {
    const devAccess = resolveMaterialAccess(smokeMaterial, { isDev: true });
    expect(devAccess).toMatchObject({
      viewable: true,
      mode: 'LOCAL_DEV',
      url: '/local-materials/it3190-mat-001',
      downloadUrl: '/local-materials/it3190-mat-001?download=1',
    });

    // In production, PENDING_OWNER_REVIEW is NEVER linked
    const prodPending = resolveMaterialAccess(smokeMaterial, {
      isDev: false,
      materialsBaseUrl: 'https://materials.example.com',
    });
    expect(prodPending.viewable).toBe(false);
    expect(prodPending.url).toBeNull();
    expect(prodPending.reason).toBe('PENDING_OWNER_REVIEW');

    // HOLD_PRIVACY is strictly blocked in production
    const holdMat: MaterialRecord = {
      ...smokeMaterial,
      publicationStatus: 'HOLD_PRIVACY',
      r2ObjectKey: 'materials/it3190/abc-secret.pdf',
    };
    expect(
      resolveMaterialAccess(holdMat, {
        isDev: false,
        materialsBaseUrl: 'https://materials.example.com',
      }),
    ).toMatchObject({ viewable: false, reason: 'HOLD_PRIVACY', url: null });

    // APPROVED_PUBLIC with configured R2 host succeeds
    const approvedMat: MaterialRecord = {
      ...smokeMaterial,
      publicationStatus: 'APPROVED_PUBLIC',
      r2ObjectKey: 'materials/it3190/46da039a459e-smoke.pdf',
    };
    expect(
      resolveMaterialAccess(approvedMat, {
        isDev: false,
        materialsBaseUrl: 'https://materials.example.com/',
      }),
    ).toMatchObject({
      viewable: true,
      mode: 'PUBLIC_R2',
      url: 'https://materials.example.com/materials/it3190/46da039a459e-smoke.pdf',
    });

    // APPROVED_PUBLIC without configured host fails closed without fake 404 link
    expect(
      resolveMaterialAccess(approvedMat, { isDev: false, materialsBaseUrl: '' }),
    ).toMatchObject({
      viewable: false,
      reason: 'MATERIALS_HOST_NOT_CONFIGURED',
      url: null,
    });

    // LOCAL_ONLY custom PDF is handled via IndexedDB
    const localMat: MaterialRecord = {
      ...smokeMaterial,
      publicationStatus: 'LOCAL_ONLY',
    };
    expect(resolveMaterialAccess(localMat, { isDev: false })).toMatchObject({
      viewable: true,
      mode: 'LOCAL_CUSTOM_PDF',
      url: null,
    });
  });
});
