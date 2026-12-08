import type {
  BookmarkRecord,
  Chapter,
  ExamAttemptRecord,
  Flashcard,
  FlashcardProgressRecord,
  Lesson,
  LessonProgressRecord,
  MistakeRecord,
  PracticeSessionRecord,
  Question,
  QuestionProgressRecord,
  QuestionSourceType,
  SubjectId,
  VerificationStatus,
} from '../types';
import { getFlashcardMasteryLevel } from './flashcards';

export type RecommendationKind =
  | 'RESUME_SESSION'
  | 'WEAK_TOPIC'
  | 'UNRESOLVED_MISTAKES'
  | 'FLASHCARDS_DUE'
  | 'UNREAD_PRIORITY_CHAPTER'
  | 'START_FRESH';

export interface StudyRecommendation {
  id: string;
  subjectId: SubjectId;
  kind: RecommendationKind;
  priority: 'HIGH' | 'MEDIUM' | 'LOW';
  titleVi: string;
  rationaleVi: string;
  evidence: {
    chapterId?: string;
    topicId?: string;
    attemptCount?: number;
    wrongCount?: number;
    accuracyPercent?: number | null;
    dueCount?: number;
    unreadLessons?: number;
  };
  targetRoute: string;
}

export interface LatestMockExamSummary {
  attemptId: string;
  title: string;
  mode: ExamAttemptRecord['mode'];
  submittedAt: number;
  officialAccuracyPercent: number | null;
  verifiedCorrect: number;
  verifiedTotal: number;
  provisionalAccuracyPercent: number | null;
}

export interface ActiveSessionResumeMeta {
  kind: 'practice' | 'mock_exam';
  subjectId: SubjectId;
  id: string;
  titleVi: string;
  activeQuestionId: string | null;
  totalQuestions: number;
  answeredCount?: number;
  deadlineAt?: number;
  updatedAt: number;
  targetRoute: string;
}

export interface ChapterAnalyticsRow {
  chapterId: string;
  order: number;
  title: string;
  totalQuestions: number;
  verifiedQuestions: number;
  attemptedQuestions: number;
  verifiedCorrectLatest: number;
  verifiedWrongLatest: number;
  accuracyPercent: number | null;
  lessonsCompleted: number;
  lessonsTotal: number;
  unresolvedMistakes: number;
}

export interface SubjectAnalyticsSummary {
  subjectId: SubjectId;
  hasAnyActivity: boolean;
  totalQuestions: number;
  byVerification: Record<VerificationStatus, number>;
  bySourceType: Record<QuestionSourceType, number>;
  attemptedQuestions: number;
  /** Latest VERIFIED correct / wrong counts (strictly excludes UNVERIFIED/CONFLICTING). */
  verifiedAttempted: number;
  verifiedCorrect: number;
  verifiedWrong: number;
  /** Cumulative VERIFIED answer accuracy (null when 0 verified checks yet). */
  accuracyPercent: number | null;
  bookmarkedCount: number;
  unresolvedMistakeCount: number;
  resolvedMistakeCount: number;
  lessonsCompleted: number;
  lessonsTotal: number;
  lessonProgressPercent: number;
  flashcardsMastered: number;
  flashcardsDue: number;
  flashcardsTotal: number;
  flashcardMasteryPercent: number;
  completedExamCount: number;
  latestMockExam: LatestMockExamSummary | null;
  activePracticeSession: ActiveSessionResumeMeta | null;
  activeMockAttempt: ActiveSessionResumeMeta | null;
  lastActivityAt: number | null;
  chapterAccuracy: ChapterAnalyticsRow[];
  recommendations: StudyRecommendation[];
}

export interface CrossSubjectAnalyticsSummary {
  subjectCount: number;
  totalQuestions: number;
  byVerification: Record<VerificationStatus, number>;
  bySourceType: Record<QuestionSourceType, number>;
  attemptedQuestions: number;
  verifiedCorrect: number;
  verifiedWrong: number;
  overallAccuracyPercent: number | null;
  bookmarkedCount: number;
  unresolvedMistakeCount: number;
  lessonsCompleted: number;
  lessonsTotal: number;
  lessonProgressPercent: number;
  flashcardsMastered: number;
  flashcardsDue: number;
  flashcardsTotal: number;
  flashcardMasteryPercent: number;
  completedExamCount: number;
  /** Most recently updated unfinished practice or mock exam session across all 3 subjects. */
  lastActiveSession: ActiveSessionResumeMeta | null;
  subjects: SubjectAnalyticsSummary[];
}

export interface SubjectAnalyticsInput {
  subjectId: SubjectId;
  chapters: readonly Chapter[];
  lessons: readonly Lesson[];
  questions: readonly Question[];
  flashcards: readonly Flashcard[];
  questionProgress?: readonly QuestionProgressRecord[];
  lessonProgress?: readonly LessonProgressRecord[];
  flashcardProgress?: readonly FlashcardProgressRecord[];
  bookmarks?: readonly BookmarkRecord[];
  mistakes?: readonly MistakeRecord[];
  practiceSessions?: readonly PracticeSessionRecord[];
  examAttempts?: readonly ExamAttemptRecord[];
  nowMs?: number;
}

function roundOne(value: number): number {
  const rounded = Math.round(value * 10) / 10;
  return rounded === 0 ? 0 : rounded;
}

function emptyVerificationCounts(): Record<VerificationStatus, number> {
  return { VERIFIED: 0, PROVISIONAL: 0, CONFLICTING: 0, UNVERIFIED: 0 };
}

function emptySourceCounts(): Record<QuestionSourceType, number> {
  return {
    ORIGINAL_FINAL_EXAM: 0,
    ORIGINAL_QUIZ: 0,
    ORIGINAL_OTHER_SOURCE: 0,
    ADAPTED_SOURCE: 0,
    GENERATED_PRACTICE: 0,
  };
}

/**
 * Computes strictly evidence-based per-subject analytics from real pack data
 * and Dexie progress records. Never fabricates accuracy, mastery, or weak topics
 * when a user has not yet attempted questions.
 */
export function computeSubjectAnalytics(
  input: SubjectAnalyticsInput,
): SubjectAnalyticsSummary {
  const { subjectId } = input;
  const nowMs = input.nowMs ?? Date.now();

  const chapters = input.chapters
    .filter((c) => c.subjectId === subjectId)
    .slice()
    .sort((a, b) => a.order - b.order);
  const lessons = input.lessons.filter((l) => l.subjectId === subjectId);
  const questions = input.questions.filter((q) => q.subjectId === subjectId);
  const flashcards = input.flashcards.filter((f) => f.subjectId === subjectId);

  const qProgressList = (input.questionProgress ?? []).filter(
    (r) => r.subjectId === subjectId,
  );
  const lProgressList = (input.lessonProgress ?? []).filter(
    (r) => r.subjectId === subjectId,
  );
  const fProgressList = (input.flashcardProgress ?? []).filter(
    (r) => r.subjectId === subjectId,
  );
  const bookmarks = (input.bookmarks ?? []).filter((r) => r.subjectId === subjectId);
  const mistakes = (input.mistakes ?? []).filter((r) => r.subjectId === subjectId);
  const practiceSessions = (input.practiceSessions ?? []).filter(
    (r) => r.subjectId === subjectId,
  );
  const examAttempts = (input.examAttempts ?? []).filter(
    (r) => r.subjectId === subjectId,
  );

  const byVerification = emptyVerificationCounts();
  const bySourceType = emptySourceCounts();
  const questionById = new Map<string, Question>();
  for (const q of questions) {
    byVerification[q.verificationStatus] += 1;
    bySourceType[q.sourceType] += 1;
    questionById.set(q.id, q);
  }

  const progressByQ = new Map(qProgressList.map((r) => [r.questionId, r]));
  const completedLessonsSet = new Set(
    lProgressList.filter((r) => r.completedAt !== undefined).map((r) => r.lessonId),
  );
  const fProgressByCard = new Map(fProgressList.map((r) => [r.flashcardId, r]));

  let attemptedQuestions = 0;
  let verifiedAttempted = 0;
  let verifiedCorrect = 0;
  let verifiedWrong = 0;

  for (const q of questions) {
    const rec = progressByQ.get(q.id);
    if (!rec || rec.attemptCount === 0) continue;
    attemptedQuestions += 1;
    if (q.verificationStatus === 'VERIFIED') {
      if (rec.lastVerdict === 'correct') {
        verifiedAttempted += 1;
        verifiedCorrect += 1;
      } else if (rec.lastVerdict === 'incorrect') {
        verifiedAttempted += 1;
        verifiedWrong += 1;
      }
    }
  }

  const accuracyPercent =
    verifiedAttempted > 0
      ? roundOne((verifiedCorrect / verifiedAttempted) * 100)
      : null;

  const unresolvedMistakes = mistakes.filter((m) => m.reviewStatus !== 'resolved');
  const resolvedMistakeCount = mistakes.length - unresolvedMistakes.length;

  const lessonsTotal = lessons.length;
  const lessonsCompleted = lessons.filter((l) => completedLessonsSet.has(l.id)).length;
  const lessonProgressPercent =
    lessonsTotal > 0 ? Math.round((lessonsCompleted / lessonsTotal) * 100) : 0;

  const flashcardsTotal = flashcards.length;
  let flashcardsMastered = 0;
  let flashcardsDue = 0;
  for (const fc of flashcards) {
    const rec = fProgressByCard.get(fc.id);
    if (!rec) continue;
    if (getFlashcardMasteryLevel(rec) === 'MASTERED') {
      flashcardsMastered += 1;
    }
    if (rec.nextDueAt <= nowMs) {
      flashcardsDue += 1;
    }
  }
  const flashcardMasteryPercent =
    flashcardsTotal > 0 ? Math.round((flashcardsMastered / flashcardsTotal) * 100) : 0;

  // Completed & in-progress exam attempts
  const completedExams = examAttempts
    .filter((a) => a.status === 'submitted' || a.status === 'expired')
    .sort((a, b) => (b.submittedAt ?? b.updatedAt) - (a.submittedAt ?? a.updatedAt));

  const newestCompleted = completedExams[0];
  const latestMockExam: LatestMockExamSummary | null =
    newestCompleted && newestCompleted.snapshot
      ? {
          attemptId: newestCompleted.attemptId,
          title: newestCompleted.title,
          mode: newestCompleted.mode,
          submittedAt: newestCompleted.submittedAt ?? newestCompleted.updatedAt,
          officialAccuracyPercent: newestCompleted.snapshot.officialAccuracyPercent,
          verifiedCorrect: newestCompleted.snapshot.verifiedCorrect,
          verifiedTotal: newestCompleted.snapshot.verifiedTotal,
          provisionalAccuracyPercent: newestCompleted.snapshot.provisionalAccuracyPercent,
        }
      : null;

  const activeMock = examAttempts
    .filter((a) => a.status === 'in_progress')
    .sort((a, b) => b.updatedAt - a.updatedAt)[0];

  const activeMockAttempt: ActiveSessionResumeMeta | null = activeMock
    ? {
        kind: 'mock_exam',
        subjectId,
        id: activeMock.attemptId,
        titleVi: activeMock.title,
        activeQuestionId: activeMock.activeQuestionId,
        totalQuestions: activeMock.questionOrder.length,
        answeredCount: Object.values(activeMock.answers).filter((ids) => ids.length > 0)
          .length,
        deadlineAt: activeMock.deadlineAt,
        updatedAt: activeMock.updatedAt,
        targetRoute: `/subject/${subjectId}/mock/${activeMock.attemptId}?mode=take`,
      }
    : null;

  const latestPractice = practiceSessions
    .filter((s) => s.questionIds.length > 0)
    .sort((a, b) => b.updatedAt - a.updatedAt)[0];

  const activePracticeSession: ActiveSessionResumeMeta | null = latestPractice
    ? {
        kind: 'practice',
        subjectId,
        id: latestPractice.sessionId,
        titleVi: latestPractice.scopeLabel?.trim() || 'Phiên luyện tập gần nhất',
        activeQuestionId: latestPractice.activeQuestionId,
        totalQuestions: latestPractice.questionIds.length,
        updatedAt: latestPractice.updatedAt,
        targetRoute: latestPractice.activeQuestionId
          ? `/subject/${subjectId}/practice?q=${encodeURIComponent(latestPractice.activeQuestionId)}`
          : `/subject/${subjectId}/practice`,
      }
    : null;

  // Chapter-level breakdown
  const chapterAccuracy: ChapterAnalyticsRow[] = chapters.map((ch) => {
    const chQs = questions.filter((q) => q.chapterId === ch.id);
    const chLessons = lessons.filter((l) => l.chapterId === ch.id);
    let chAttempted = 0;
    let chVerifiedCorrect = 0;
    let chVerifiedWrong = 0;
    for (const q of chQs) {
      const rec = progressByQ.get(q.id);
      if (!rec || rec.attemptCount === 0) continue;
      chAttempted += 1;
      if (q.verificationStatus === 'VERIFIED') {
        if (rec.lastVerdict === 'correct') chVerifiedCorrect += 1;
        else if (rec.lastVerdict === 'incorrect') chVerifiedWrong += 1;
      }
    }
    const chVerifiedEval = chVerifiedCorrect + chVerifiedWrong;
    return {
      chapterId: ch.id,
      order: ch.order,
      title: ch.title,
      totalQuestions: chQs.length,
      verifiedQuestions: chQs.filter((q) => q.verificationStatus === 'VERIFIED').length,
      attemptedQuestions: chAttempted,
      verifiedCorrectLatest: chVerifiedCorrect,
      verifiedWrongLatest: chVerifiedWrong,
      accuracyPercent:
        chVerifiedEval > 0 ? roundOne((chVerifiedCorrect / chVerifiedEval) * 100) : null,
      lessonsCompleted: chLessons.filter((l) => completedLessonsSet.has(l.id)).length,
      lessonsTotal: chLessons.length,
      unresolvedMistakes: unresolvedMistakes.filter((m) => m.chapterId === ch.id).length,
    };
  });

  // Compute last real timestamp across all subject activity
  const timestamps: number[] = [
    ...qProgressList.map((r) => r.updatedAt),
    ...lProgressList.map((r) => r.updatedAt),
    ...fProgressList.map((r) => r.updatedAt),
    ...examAttempts.map((r) => r.updatedAt),
    ...practiceSessions.map((r) => r.updatedAt),
    ...bookmarks.map((r) => r.updatedAt),
  ];
  const lastActivityAt = timestamps.length > 0 ? Math.max(...timestamps) : null;
  const hasAnyActivity =
    attemptedQuestions > 0 ||
    lessonsCompleted > 0 ||
    fProgressList.length > 0 ||
    examAttempts.length > 0;

  // Build strictly evidence-based recommendations
  const recommendations: StudyRecommendation[] = [];

  if (activeMockAttempt) {
    recommendations.push({
      id: `${subjectId}-rec-resume-mock`,
      subjectId,
      kind: 'RESUME_SESSION',
      priority: 'HIGH',
      titleVi: `Tiếp tục bài thi thử: ${activeMockAttempt.titleVi}`,
      rationaleVi: `Đã trả lời ${activeMockAttempt.answeredCount ?? 0}/${activeMockAttempt.totalQuestions} câu — đồng hồ vẫn đang chạy theo thời gian thực.`,
      evidence: {},
      targetRoute: activeMockAttempt.targetRoute,
    });
  }

  if (unresolvedMistakes.length > 0) {
    recommendations.push({
      id: `${subjectId}-rec-mistakes`,
      subjectId,
      kind: 'UNRESOLVED_MISTAKES',
      priority: 'HIGH',
      titleVi: `Ôn lại ${unresolvedMistakes.length} câu trong sổ tay lỗi sai`,
      rationaleVi:
        'Đây là các câu đã xác minh từng làm sai và chưa được đánh dấu đã khắc phục.',
      evidence: { wrongCount: unresolvedMistakes.length },
      targetRoute: `/subject/${subjectId}/mistakes`,
    });
  }

  // Topic-level real error analysis (only topics with actual wrong verified attempts!)
  const topicMeta = new Map<string, { title: string; chapterId: string }>();
  for (const ch of chapters) {
    for (const tp of ch.topics) {
      topicMeta.set(tp.id, { title: tp.title, chapterId: ch.id });
    }
  }
  const topicStats = new Map<
    string,
    { chapterId: string; correct: number; wrong: number; totalAttempts: number }
  >();
  for (const rec of qProgressList) {
    const q = questionById.get(rec.questionId);
    if (!q || q.verificationStatus !== 'VERIFIED' || rec.attemptCount === 0) continue;
    const stat = topicStats.get(q.topicId) ?? {
      chapterId: q.chapterId,
      correct: 0,
      wrong: 0,
      totalAttempts: 0,
    };
    stat.correct += rec.correctCount;
    stat.wrong += rec.wrongCount;
    stat.totalAttempts += rec.attemptCount;
    topicStats.set(q.topicId, stat);
  }

  const weakTopics = Array.from(topicStats.entries())
    .map(([topicId, st]) => {
      const denom = st.correct + st.wrong;
      const pct = denom > 0 ? roundOne((st.correct / denom) * 100) : null;
      return { topicId, ...st, accuracyPercent: pct };
    })
    .filter((t) => t.wrong > 0 && t.accuracyPercent !== null && t.accuracyPercent < 75)
    .sort(
      (a, b) =>
        (a.accuracyPercent ?? 100) - (b.accuracyPercent ?? 100) || b.wrong - a.wrong,
    )
    .slice(0, 3);

  for (const wt of weakTopics) {
    const meta = topicMeta.get(wt.topicId);
    recommendations.push({
      id: `${subjectId}-rec-weak-${wt.topicId}`,
      subjectId,
      kind: 'WEAK_TOPIC',
      priority: (wt.accuracyPercent ?? 100) < 50 ? 'HIGH' : 'MEDIUM',
      titleVi: `Củng cố chủ đề: ${meta?.title ?? wt.topicId}`,
      rationaleVi: `Tỷ lệ đúng thực tế ${wt.accuracyPercent}% (${wt.wrong} lượt sai trên ${wt.correct + wt.wrong} lượt chấm xác minh).`,
      evidence: {
        chapterId: wt.chapterId,
        topicId: wt.topicId,
        attemptCount: wt.totalAttempts,
        wrongCount: wt.wrong,
        accuracyPercent: wt.accuracyPercent,
      },
      targetRoute: `/subject/${subjectId}/practice?chapter=${encodeURIComponent(wt.chapterId)}&topic=${encodeURIComponent(wt.topicId)}`,
    });
  }

  if (flashcardsDue > 0) {
    recommendations.push({
      id: `${subjectId}-rec-fc-due`,
      subjectId,
      kind: 'FLASHCARDS_DUE',
      priority: 'MEDIUM',
      titleVi: `${flashcardsDue} flashcard đến hạn ôn lại`,
      rationaleVi: 'Ôn nhắc chủ động đúng hạn giúp giữ nhớ công thức và khái niệm lâu hơn.',
      evidence: { dueCount: flashcardsDue },
      targetRoute: `/subject/${subjectId}/flashcards`,
    });
  }

  // Unread high-priority chapters (real unread lesson counts)
  const unreadCoreChapters = chapters
    .filter((ch) => ch.topics.some((t) => t.examPriority === 'CORE'))
    .map((ch) => {
      const chLessons = lessons.filter((l) => l.chapterId === ch.id);
      const unread = chLessons.filter((l) => !completedLessonsSet.has(l.id)).length;
      return { ch, unread };
    })
    .filter((item) => item.unread > 0)
    .sort(
      (a, b) =>
        (b.ch.examWeightPercent ?? 0) - (a.ch.examWeightPercent ?? 0) ||
        a.ch.order - b.ch.order,
    )
    .slice(0, 2);

  if (hasAnyActivity) {
    for (const item of unreadCoreChapters) {
      recommendations.push({
        id: `${subjectId}-rec-unread-${item.ch.id}`,
        subjectId,
        kind: 'UNREAD_PRIORITY_CHAPTER',
        priority: 'LOW',
        titleVi: `Đọc chương trọng tâm: ${item.ch.title}`,
        rationaleVi: `Còn ${item.unread} bài học chưa hoàn thành trong chương có chủ đề trọng tâm cuối kỳ.`,
        evidence: { chapterId: item.ch.id, unreadLessons: item.unread },
        targetRoute: `/subject/${subjectId}/knowledge`,
      });
    }
  } else if (chapters.length > 0 || questions.length > 0) {
    // Neutral fresh-start guidance (NEVER fabricate weak topics before any attempt!).
    const firstChapter = unreadCoreChapters[0]?.ch ?? chapters[0];
    recommendations.push({
      id: `${subjectId}-rec-start-fresh`,
      subjectId,
      kind: 'START_FRESH',
      priority: 'LOW',
      titleVi: 'Chưa có dữ liệu luyện tập — bắt đầu từ lộ trình hoặc chương đầu tiên',
      rationaleVi: firstChapter
        ? `Hệ thống sẽ tự động phân tích điểm yếu sau khi bạn làm các câu hỏi đã xác minh. Gợi ý bắt đầu với "${firstChapter.title}".`
        : 'Hệ thống sẽ tự động gợi ý chủ đề yếu sau khi bạn hoàn thành những câu hỏi đầu tiên.',
      evidence: firstChapter ? { chapterId: firstChapter.id } : {},
      targetRoute: `/subject/${subjectId}/roadmap`,
    });
  }

  return {
    subjectId,
    hasAnyActivity,
    totalQuestions: questions.length,
    byVerification,
    bySourceType,
    attemptedQuestions,
    verifiedAttempted,
    verifiedCorrect,
    verifiedWrong,
    accuracyPercent,
    bookmarkedCount: bookmarks.length,
    unresolvedMistakeCount: unresolvedMistakes.length,
    resolvedMistakeCount,
    lessonsCompleted,
    lessonsTotal,
    lessonProgressPercent,
    flashcardsMastered,
    flashcardsDue,
    flashcardsTotal,
    flashcardMasteryPercent,
    completedExamCount: completedExams.length,
    latestMockExam,
    activePracticeSession,
    activeMockAttempt,
    lastActivityAt,
    chapterAccuracy,
    recommendations,
  };
}

/**
 * Aggregates real analytics across all 3 subjects (`it3190`, `it3180`, `it3120`).
 */
export function computeCrossSubjectAnalytics(
  subjects: readonly SubjectAnalyticsSummary[],
): CrossSubjectAnalyticsSummary {
  const byVerification = emptyVerificationCounts();
  const bySourceType = emptySourceCounts();

  let totalQuestions = 0;
  let attemptedQuestions = 0;
  let verifiedCorrect = 0;
  let verifiedWrong = 0;
  let bookmarkedCount = 0;
  let unresolvedMistakeCount = 0;
  let lessonsCompleted = 0;
  let lessonsTotal = 0;
  let flashcardsMastered = 0;
  let flashcardsDue = 0;
  let flashcardsTotal = 0;
  let completedExamCount = 0;

  const activeCandidates: ActiveSessionResumeMeta[] = [];

  for (const s of subjects) {
    totalQuestions += s.totalQuestions;
    attemptedQuestions += s.attemptedQuestions;
    verifiedCorrect += s.verifiedCorrect;
    verifiedWrong += s.verifiedWrong;
    bookmarkedCount += s.bookmarkedCount;
    unresolvedMistakeCount += s.unresolvedMistakeCount;
    lessonsCompleted += s.lessonsCompleted;
    lessonsTotal += s.lessonsTotal;
    flashcardsMastered += s.flashcardsMastered;
    flashcardsDue += s.flashcardsDue;
    flashcardsTotal += s.flashcardsTotal;
    completedExamCount += s.completedExamCount;

    byVerification.VERIFIED += s.byVerification.VERIFIED;
    byVerification.PROVISIONAL += s.byVerification.PROVISIONAL;
    byVerification.CONFLICTING += s.byVerification.CONFLICTING;
    byVerification.UNVERIFIED += s.byVerification.UNVERIFIED;

    bySourceType.ORIGINAL_FINAL_EXAM += s.bySourceType.ORIGINAL_FINAL_EXAM;
    bySourceType.ORIGINAL_QUIZ += s.bySourceType.ORIGINAL_QUIZ;
    bySourceType.ORIGINAL_OTHER_SOURCE += s.bySourceType.ORIGINAL_OTHER_SOURCE;
    bySourceType.ADAPTED_SOURCE += s.bySourceType.ADAPTED_SOURCE;
    bySourceType.GENERATED_PRACTICE += s.bySourceType.GENERATED_PRACTICE;

    if (s.activeMockAttempt) activeCandidates.push(s.activeMockAttempt);
    if (s.activePracticeSession) activeCandidates.push(s.activePracticeSession);
  }

  activeCandidates.sort((a, b) => b.updatedAt - a.updatedAt);

  const verifiedEval = verifiedCorrect + verifiedWrong;
  return {
    subjectCount: subjects.length,
    totalQuestions,
    byVerification,
    bySourceType,
    attemptedQuestions,
    verifiedCorrect,
    verifiedWrong,
    overallAccuracyPercent:
      verifiedEval > 0 ? roundOne((verifiedCorrect / verifiedEval) * 100) : null,
    bookmarkedCount,
    unresolvedMistakeCount,
    lessonsCompleted,
    lessonsTotal,
    lessonProgressPercent:
      lessonsTotal > 0 ? Math.round((lessonsCompleted / lessonsTotal) * 100) : 0,
    flashcardsMastered,
    flashcardsDue,
    flashcardsTotal,
    flashcardMasteryPercent:
      flashcardsTotal > 0 ? Math.round((flashcardsMastered / flashcardsTotal) * 100) : 0,
    completedExamCount,
    lastActiveSession: activeCandidates[0] ?? null,
    subjects: subjects.slice(),
  };
}
