import type {
  Chapter,
  EvidenceType,
  ExamPriority,
  Lesson,
  LessonProgressRecord,
  MaterialRecord,
  OriginalExam,
  Question,
  QuestionProgressRecord,
  SourceReference,
  SubjectId,
} from '../types';
import { formatRelativeDaysUntil } from '../utils';

export type RoadmapMode = 'STANDARD' | 'INTENSIVE';

export type RoadmapPhaseId =
  | 'FOUNDATION_AND_THEORY'
  | 'CORE_PRACTICE'
  | 'FINAL_MOCK_AND_REVIEW';

export type RoadmapTaskKind =
  | 'LESSON'
  | 'MATERIAL_READING'
  | 'PRACTICE_QUEUE'
  | 'CHECKPOINT_QUIZ'
  | 'MOCK_EXAM'
  | 'MISTAKE_REVIEW';

export interface RoadmapMaterialLink {
  materialId: string;
  displayTitle: string;
  pdfPage?: number;
  section?: string;
  evidenceType: EvidenceType;
}

export interface RoadmapCheckpointConfig {
  chapterId: string;
  topicId?: string;
  count: number;
  durationMinutes: number;
  includeProvisional: false;
}

export interface RoadmapTask {
  id: string;
  kind: RoadmapTaskKind;
  title: string;
  descriptionVi: string;
  chapterId?: string;
  topicId?: string;
  lessonId?: string;
  examId?: string;
  priority: ExamPriority;
  estimatedMinutes: number;
  materialRefs: RoadmapMaterialLink[];
  practiceFilter?: {
    chapterId?: string;
    topicId?: string;
    questionIds?: string[];
  };
  checkpointConfig?: RoadmapCheckpointConfig;
  completedCount: number;
  totalCount: number;
  completionPercent: number;
  isCompleted: boolean;
}

export interface RoadmapDayBlock {
  dayIndex: number;
  phaseId: RoadmapPhaseId;
  labelVi: string;
  estimatedMinutes: number;
  tasks: RoadmapTask[];
  completedTasks: number;
  totalTasks: number;
  completionPercent: number;
}

export interface RoadmapPhase {
  id: RoadmapPhaseId;
  titleVi: string;
  descriptionVi: string;
  startDay: number;
  endDay: number;
  dayCount: number;
}

export interface RoadmapChapterSummary {
  chapterId: string;
  order: number;
  title: string;
  examWeightPercent: number | null;
  lessonsCompleted: number;
  lessonsTotal: number;
  questionsAttempted: number;
  verifiedCorrectOnce: number;
  questionsTotal: number;
  verifiedTotal: number;
  completionPercent: number;
  materialRefs: RoadmapMaterialLink[];
}

export interface RoadmapOverallCompletion {
  completedLessons: number;
  totalLessons: number;
  attemptedQuestions: number;
  masteredVerifiedQuestions: number;
  totalQuestions: number;
  verifiedQuestions: number;
  completedTasks: number;
  totalTasks: number;
  /** Strictly computed from real lessonProgress + questionProgress (0 when untouched). */
  completionPercent: number;
}

export interface GeneratedRoadmap {
  subjectId: SubjectId;
  mode: RoadmapMode;
  dailyMinutes: number;
  /** Explicitly null when user has not entered an exam date or day count. */
  daysRemaining: number | null;
  plannedDays: number;
  hasExamSchedule: boolean;
  isExamPast: boolean;
  scheduleNoteVi: string;
  phases: RoadmapPhase[];
  days: RoadmapDayBlock[];
  chapterProgress: RoadmapChapterSummary[];
  overallCompletion: RoadmapOverallCompletion;
}

export interface RoadmapInput {
  subjectId: SubjectId;
  chapters: readonly Chapter[];
  lessons: readonly Lesson[];
  questions: readonly Question[];
  exams?: readonly OriginalExam[];
  materials?: readonly MaterialRecord[];
  lessonProgress?: readonly LessonProgressRecord[];
  questionProgress?: readonly QuestionProgressRecord[];
  /** Explicit user-selected integer days remaining (never fabricated). */
  daysRemaining?: number | null;
  /** Optional ISO `YYYY-MM-DD` exam date entered by the user. */
  targetExamDate?: string | null;
  mode: RoadmapMode;
  dailyMinutes: number;
  now?: Date;
}

function roundPercent(numerator: number, denominator: number): number {
  if (denominator <= 0 || numerator <= 0) return 0;
  return Math.min(100, Math.round((numerator / denominator) * 100));
}

function dedupeMaterialRefs(
  refs: readonly SourceReference[],
  materialById: ReadonlyMap<string, MaterialRecord>,
  maxCount = 4,
): RoadmapMaterialLink[] {
  const seen = new Set<string>();
  const out: RoadmapMaterialLink[] = [];
  for (const ref of refs) {
    const key = `${ref.materialId}:${ref.pdfPage ?? ''}`;
    if (seen.has(key)) continue;
    seen.add(key);
    const mat = materialById.get(ref.materialId);
    out.push({
      materialId: ref.materialId,
      displayTitle: mat?.displayTitle ?? ref.materialId,
      pdfPage: ref.pdfPage,
      section: ref.section,
      evidenceType: ref.evidenceType,
    });
    if (out.length >= maxCount) break;
  }
  return out;
}

function chapterPriorityScore(
  chapter: Chapter,
  wrongCount: number,
  mode: RoadmapMode,
): number {
  const coreTopics = chapter.topics.filter((t) => t.examPriority === 'CORE').length;
  const weight = chapter.examWeightPercent ?? 10;
  if (mode === 'INTENSIVE') {
    return wrongCount * 25 + weight * 3 + coreTopics * 15 - chapter.order;
  }
  return -chapter.order;
}

/**
 * Generates an adaptive, honest study roadmap tied to real chapters, lessons,
 * original PDF page links, practice queues, and checkpoint quizzes.
 *
 * Completion is derived STRICTLY from Dexie `lessonProgress` & `questionProgress`.
 * Never fabricates exam dates or artificial completion progress.
 */
export function generateStudyRoadmap(input: RoadmapInput): GeneratedRoadmap {
  const dailyMinutes = Math.max(
    15,
    Math.min(720, Math.round(Number.isFinite(input.dailyMinutes) ? input.dailyMinutes : 60)),
  );
  const now = input.now ?? new Date();

  // Resolve real schedule from explicit user inputs ONLY (never fabricate an exam date).
  let daysRemaining: number | null = null;
  let hasExamSchedule = false;
  let isExamPast = false;
  let scheduleNoteVi =
    'Chưa đặt ngày thi — lộ trình được chia tự nhiên theo thời lượng học mỗi ngày của bạn.';

  if (
    typeof input.daysRemaining === 'number' &&
    Number.isFinite(input.daysRemaining) &&
    input.daysRemaining >= 0
  ) {
    daysRemaining = Math.floor(input.daysRemaining);
    hasExamSchedule = true;
    scheduleNoteVi =
      daysRemaining === 0
        ? 'Thi hôm nay — ưu tiên rà soát công thức trọng tâm và câu dễ sai.'
        : `Lộ trình ${daysRemaining} ngày theo số ngày còn lại bạn đã chọn (${dailyMinutes} phút/ngày).`;
  } else if (input.targetExamDate) {
    const rel = formatRelativeDaysUntil(input.targetExamDate, now);
    if (rel) {
      hasExamSchedule = true;
      isExamPast = rel.isPast;
      daysRemaining = rel.isPast ? 0 : rel.daysLeft;
      scheduleNoteVi = rel.isPast
        ? `Ngày thi đã qua (${input.targetExamDate}). Đang hiển thị chế độ rà soát nhanh.`
        : rel.isToday
          ? `Hôm nay là ngày thi (${input.targetExamDate}) — chỉ rà soát nhanh trọng tâm.`
          : `Còn ${rel.daysLeft} ngày đến kỳ thi (${input.targetExamDate}) · mục tiêu ${dailyMinutes} phút/ngày.`;
    }
  }

  const subjectChapters = input.chapters
    .filter((ch) => ch.subjectId === input.subjectId)
    .slice();
  const subjectLessons = input.lessons.filter((l) => l.subjectId === input.subjectId);
  const subjectQuestions = input.questions.filter((q) => q.subjectId === input.subjectId);
  const subjectExams = (input.exams ?? []).filter((e) => e.subjectId === input.subjectId);

  const materialById = new Map<string, MaterialRecord>();
  for (const m of input.materials ?? []) {
    if (m.subjectId === input.subjectId) {
      materialById.set(m.materialId, m);
    }
  }

  const completedLessonIds = new Set<string>();
  for (const lp of input.lessonProgress ?? []) {
    if (lp.subjectId === input.subjectId && lp.completedAt !== undefined) {
      completedLessonIds.add(lp.lessonId);
    }
  }

  const progressByQ = new Map<string, QuestionProgressRecord>();
  for (const qp of input.questionProgress ?? []) {
    if (qp.subjectId === input.subjectId) {
      progressByQ.set(qp.questionId, qp);
    }
  }

  const lessonsByChapter = new Map<string, Lesson[]>();
  for (const lesson of subjectLessons) {
    const arr = lessonsByChapter.get(lesson.chapterId) ?? [];
    arr.push(lesson);
    lessonsByChapter.set(lesson.chapterId, arr);
  }
  for (const arr of lessonsByChapter.values()) {
    arr.sort((a, b) => a.order - b.order);
  }

  const questionsByChapter = new Map<string, Question[]>();
  const wrongCountByChapter = new Map<string, number>();
  for (const q of subjectQuestions) {
    const arr = questionsByChapter.get(q.chapterId) ?? [];
    arr.push(q);
    questionsByChapter.set(q.chapterId, arr);
    const prog = progressByQ.get(q.id);
    if (prog && prog.wrongCount > 0 && prog.lastVerdict === 'incorrect') {
      wrongCountByChapter.set(
        q.chapterId,
        (wrongCountByChapter.get(q.chapterId) ?? 0) + 1,
      );
    }
  }

  // Real chapter progress summaries (always sorted in syllabus order).
  const chapterProgress: RoadmapChapterSummary[] = subjectChapters
    .slice()
    .sort((a, b) => a.order - b.order)
    .map((ch) => {
      const chLessons = lessonsByChapter.get(ch.id) ?? [];
      const chQuestions = questionsByChapter.get(ch.id) ?? [];
      const chVerified = chQuestions.filter((q) => q.verificationStatus === 'VERIFIED');

      const lessonsCompleted = chLessons.filter((l) => completedLessonIds.has(l.id)).length;
      const questionsAttempted = chQuestions.filter((q) => {
        const p = progressByQ.get(q.id);
        return p !== undefined && p.attemptCount > 0;
      }).length;
      const verifiedCorrectOnce = chVerified.filter((q) => {
        const p = progressByQ.get(q.id);
        return p !== undefined && p.correctCount > 0;
      }).length;

      const denom = chLessons.length + chQuestions.length;
      const numer = lessonsCompleted + questionsAttempted;
      const sourcePool = [
        ...ch.sourceRefs,
        ...chLessons.flatMap((l) => l.sourceRefs),
      ];

      return {
        chapterId: ch.id,
        order: ch.order,
        title: ch.title,
        examWeightPercent: ch.examWeightPercent ?? null,
        lessonsCompleted,
        lessonsTotal: chLessons.length,
        questionsAttempted,
        verifiedCorrectOnce,
        questionsTotal: chQuestions.length,
        verifiedTotal: chVerified.length,
        completionPercent: roundPercent(numer, denom),
        materialRefs: dedupeMaterialRefs(sourcePool, materialById, 3),
      };
    });

  // Order chapters for day task scheduling (STANDARD = syllabus order; INTENSIVE = impact first).
  const scheduledChapters = subjectChapters.slice().sort((a, b) => {
    const scoreDiff =
      chapterPriorityScore(b, wrongCountByChapter.get(b.id) ?? 0, input.mode) -
      chapterPriorityScore(a, wrongCountByChapter.get(a.id) ?? 0, input.mode);
    return scoreDiff !== 0 ? scoreDiff : a.order - b.order;
  });

  const orderedTasks: RoadmapTask[] = [];

  for (const ch of scheduledChapters) {
    const chLessons = lessonsByChapter.get(ch.id) ?? [];
    const chQuestions = questionsByChapter.get(ch.id) ?? [];
    const chVerified = chQuestions.filter((q) => q.verificationStatus === 'VERIFIED');

    // 1. Lessons (in INTENSIVE mode, keep all CORE/IMPORTANT lessons first, compress minutes slightly)
    const prioritizedLessons =
      input.mode === 'INTENSIVE'
        ? chLessons.slice().sort((a, b) => {
            const rank = (p?: ExamPriority) =>
              p === 'CORE' ? 0 : p === 'IMPORTANT' ? 1 : 2;
            return rank(a.examPriority) - rank(b.examPriority) || a.order - b.order;
          })
        : chLessons;

    for (const lesson of prioritizedLessons) {
      const done = completedLessonIds.has(lesson.id);
      const mins =
        input.mode === 'INTENSIVE'
          ? Math.max(10, Math.round(lesson.estimatedMinutes * 0.7))
          : lesson.estimatedMinutes;
      orderedTasks.push({
        id: `${input.subjectId}-rm-lesson-${lesson.id}`,
        kind: 'LESSON',
        title: `Học bài: ${lesson.title}`,
        descriptionVi: lesson.summary,
        chapterId: ch.id,
        topicId: lesson.topicId,
        lessonId: lesson.id,
        priority: lesson.examPriority ?? 'IMPORTANT',
        estimatedMinutes: mins,
        materialRefs: dedupeMaterialRefs(lesson.sourceRefs, materialById, 3),
        completedCount: done ? 1 : 0,
        totalCount: 1,
        completionPercent: done ? 100 : 0,
        isCompleted: done,
      });
    }

    // 2. Original slide/material reading task if chapter has source refs & no lessons covered it
    const chapterMaterialRefs = dedupeMaterialRefs(ch.sourceRefs, materialById, 4);
    if (chapterMaterialRefs.length > 0 && chLessons.length === 0) {
      orderedTasks.push({
        id: `${input.subjectId}-rm-read-${ch.id}`,
        kind: 'MATERIAL_READING',
        title: `Đọc tài liệu gốc: ${ch.title}`,
        descriptionVi: `Rà soát ${chapterMaterialRefs.length} nguồn slide/tài liệu tham chiếu của chương.`,
        chapterId: ch.id,
        priority: 'IMPORTANT',
        estimatedMinutes: Math.max(15, Math.min(45, ch.estimatedMinutes ?? 25)),
        materialRefs: chapterMaterialRefs,
        completedCount: 0,
        totalCount: 1,
        completionPercent: 0,
        isCompleted: false,
      });
    }

    // 3. Practice queue for chapter
    if (chQuestions.length > 0) {
      const targetQuestions =
        input.mode === 'INTENSIVE' && chVerified.length > 0 ? chVerified : chQuestions;
      const attempted = targetQuestions.filter((q) => {
        const p = progressByQ.get(q.id);
        return p !== undefined && p.attemptCount > 0;
      }).length;
      const mins = Math.max(10, Math.min(60, Math.ceil(targetQuestions.length * 1.5)));
      orderedTasks.push({
        id: `${input.subjectId}-rm-practice-${ch.id}`,
        kind: 'PRACTICE_QUEUE',
        title: `Luyện trắc nghiệm: ${ch.title} (${targetQuestions.length} câu)`,
        descriptionVi:
          input.mode === 'INTENSIVE' && chVerified.length > 0
            ? `Ưu tiên ${targetQuestions.length} câu đã xác minh trong chương.`
            : `Luyện tập ${targetQuestions.length} câu hỏi thuộc chương (có ${chVerified.length} câu đã xác minh).`,
        chapterId: ch.id,
        priority: 'CORE',
        estimatedMinutes: mins,
        materialRefs: chapterMaterialRefs,
        practiceFilter: {
          chapterId: ch.id,
          questionIds: targetQuestions.map((q) => q.id),
        },
        completedCount: attempted,
        totalCount: targetQuestions.length,
        completionPercent: roundPercent(attempted, targetQuestions.length),
        isCompleted: attempted === targetQuestions.length && targetQuestions.length > 0,
      });
    }

    // 4. End-of-chapter checkpoint quiz (verified items only)
    if (chVerified.length > 0) {
      const checkpointSize = Math.min(10, chVerified.length);
      const passedCount = chVerified.filter((q) => {
        const p = progressByQ.get(q.id);
        return p !== undefined && p.correctCount > 0;
      }).length;
      const cappedDone = Math.min(passedCount, checkpointSize);
      orderedTasks.push({
        id: `${input.subjectId}-rm-checkpoint-${ch.id}`,
        kind: 'CHECKPOINT_QUIZ',
        title: `Checkpoint chương: ${ch.title} (${checkpointSize} câu)`,
        descriptionVi:
          'Bài kiểm tra nhanh các câu đã xác minh cuối chương để chốt kiến thức.',
        chapterId: ch.id,
        priority: 'CORE',
        estimatedMinutes: Math.max(10, Math.ceil(checkpointSize * 1.5)),
        materialRefs: [],
        checkpointConfig: {
          chapterId: ch.id,
          count: checkpointSize,
          durationMinutes: Math.max(10, Math.ceil(checkpointSize * 1.5)),
          includeProvisional: false,
        },
        completedCount: cappedDone,
        totalCount: checkpointSize,
        completionPercent: roundPercent(cappedDone, checkpointSize),
        isCompleted: cappedDone >= checkpointSize,
      });
    }
  }

  // 5. Final review: wrong questions + original exams
  const wrongIds = subjectQuestions
    .filter((q) => {
      const p = progressByQ.get(q.id);
      return p !== undefined && p.lastVerdict === 'incorrect';
    })
    .map((q) => q.id);

  if (wrongIds.length > 0) {
    orderedTasks.push({
      id: `${input.subjectId}-rm-mistakes`,
      kind: 'MISTAKE_REVIEW',
      title: `Ôn lại sổ tay lỗi sai (${wrongIds.length} câu)`,
      descriptionVi: 'Làm lại các câu đã xác minh bị sai trong các phiên luyện tập trước.',
      priority: 'CORE',
      estimatedMinutes: Math.max(10, Math.min(45, wrongIds.length * 2)),
      materialRefs: [],
      practiceFilter: {
        questionIds: wrongIds,
      },
      completedCount: 0,
      totalCount: wrongIds.length,
      completionPercent: 0,
      isCompleted: false,
    });
  }

  const finalExamsToSchedule = subjectExams
    .filter((e) => e.sourceType === 'ORIGINAL_FINAL_EXAM' || e.sourceType === 'SAMPLE_EXAM')
    .slice(0, input.mode === 'INTENSIVE' ? 2 : 3);

  for (const exam of finalExamsToSchedule) {
    const examQs = exam.questionOrder;
    const attemptedExamQs = examQs.filter((qid) => {
      const p = progressByQ.get(qid);
      return p !== undefined && p.attemptCount > 0;
    }).length;
    const mat = materialById.get(exam.sourceMaterialId);
    orderedTasks.push({
      id: `${input.subjectId}-rm-exam-${exam.id}`,
      kind: 'MOCK_EXAM',
      title: `Thi thử đề gốc: ${exam.title}`,
      descriptionVi: `Học kỳ ${exam.semester} · ${exam.actualQuestionCount} câu.`,
      examId: exam.id,
      priority: 'CORE',
      estimatedMinutes: exam.durationMinutes ?? 60,
      materialRefs: [
        {
          materialId: exam.sourceMaterialId,
          displayTitle: mat?.displayTitle ?? exam.sourceMaterialId,
          pdfPage: exam.pdfPageStart,
          evidenceType: 'EXAM_PAPER',
        },
      ],
      completedCount: attemptedExamQs,
      totalCount: examQs.length,
      completionPercent: roundPercent(attemptedExamQs, examQs.length),
      isCompleted: examQs.length > 0 && attemptedExamQs === examQs.length,
    });
  }

  // Pack tasks into day blocks.
  const totalMinutes = orderedTasks.reduce((sum, t) => sum + t.estimatedMinutes, 0);
  const naturalDays = Math.max(1, Math.ceil(totalMinutes / dailyMinutes));
  const targetDays =
    daysRemaining !== null
      ? Math.max(1, Math.min(daysRemaining === 0 ? 1 : daysRemaining, Math.max(1, orderedTasks.length)))
      : Math.min(60, Math.max(1, Math.min(naturalDays, Math.max(1, orderedTasks.length))));

  const dayBuckets: RoadmapTask[][] = Array.from({ length: targetDays }, () => []);
  if (orderedTasks.length > 0) {
    const targetMinsPerDay = Math.max(15, Math.ceil(totalMinutes / targetDays));
    let currentDay = 0;
    let currentLoad = 0;

    for (let i = 0; i < orderedTasks.length; i += 1) {
      const task = orderedTasks[i];
      if (!task) continue;
      const remainingTasks = orderedTasks.length - i;
      const remainingDays = targetDays - currentDay;

      if (
        currentDay < targetDays - 1 &&
        currentLoad > 0 &&
        (currentLoad + task.estimatedMinutes > targetMinsPerDay * 1.15 ||
          remainingTasks === remainingDays)
      ) {
        currentDay += 1;
        currentLoad = 0;
      }

      const bucket = dayBuckets[currentDay];
      if (bucket) {
        bucket.push(task);
      }
      currentLoad += task.estimatedMinutes;
    }
  }

  const nonEmptyBuckets = dayBuckets.filter((b) => b.length > 0);
  const plannedDays = nonEmptyBuckets.length;

  const phaseForDay = (dayIndex: number, total: number): RoadmapPhaseId => {
    if (total <= 1) return 'FINAL_MOCK_AND_REVIEW';
    if (total === 2) return dayIndex === 1 ? 'FOUNDATION_AND_THEORY' : 'FINAL_MOCK_AND_REVIEW';
    const ratio = dayIndex / total;
    if (ratio <= 0.45) return 'FOUNDATION_AND_THEORY';
    if (ratio <= 0.8) return 'CORE_PRACTICE';
    return 'FINAL_MOCK_AND_REVIEW';
  };

  const days: RoadmapDayBlock[] = nonEmptyBuckets.map((tasks, idx) => {
    const dayIndex = idx + 1;
    const estMins = tasks.reduce((sum, t) => sum + t.estimatedMinutes, 0);
    const completedTasks = tasks.filter((t) => t.isCompleted).length;
    return {
      dayIndex,
      phaseId: phaseForDay(dayIndex, plannedDays),
      labelVi: `Ngày ${dayIndex}`,
      estimatedMinutes: estMins,
      tasks,
      completedTasks,
      totalTasks: tasks.length,
      completionPercent: roundPercent(completedTasks, tasks.length),
    };
  });

  const phaseMeta: Record<RoadmapPhaseId, { titleVi: string; descriptionVi: string }> = {
    FOUNDATION_AND_THEORY: {
      titleVi: 'Giai đoạn 1 · Hệ thống hóa lý thuyết',
      descriptionVi: 'Nắm chắc khái niệm, công thức, sơ đồ và tài liệu slide gốc.',
    },
    CORE_PRACTICE: {
      titleVi: 'Giai đoạn 2 · Luyện trắc nghiệm & Checkpoint',
      descriptionVi: 'Tăng tốc giải câu hỏi trọng tâm và kiểm tra chốt từng chương.',
    },
    FINAL_MOCK_AND_REVIEW: {
      titleVi: 'Giai đoạn 3 · Thi thử cuối kỳ & Vá lỗ hổng',
      descriptionVi: 'Làm đề thi thật bấm giờ và rà soát sổ tay lỗi sai.',
    },
  };

  const phaseMap = new Map<RoadmapPhaseId, { startDay: number; endDay: number }>();
  for (const d of days) {
    const existing = phaseMap.get(d.phaseId);
    if (!existing) {
      phaseMap.set(d.phaseId, { startDay: d.dayIndex, endDay: d.dayIndex });
    } else {
      existing.endDay = d.dayIndex;
    }
  }

  const phaseOrder: RoadmapPhaseId[] = [
    'FOUNDATION_AND_THEORY',
    'CORE_PRACTICE',
    'FINAL_MOCK_AND_REVIEW',
  ];
  const phases: RoadmapPhase[] = phaseOrder
    .filter((id) => phaseMap.has(id))
    .map((id) => {
      const span = phaseMap.get(id)!;
      return {
        id,
        titleVi: phaseMeta[id].titleVi,
        descriptionVi: phaseMeta[id].descriptionVi,
        startDay: span.startDay,
        endDay: span.endDay,
        dayCount: span.endDay - span.startDay + 1,
      };
    });

  const completedLessons = subjectLessons.filter((l) => completedLessonIds.has(l.id)).length;
  const totalLessons = subjectLessons.length;
  const verifiedQuestions = subjectQuestions.filter(
    (q) => q.verificationStatus === 'VERIFIED',
  );
  const attemptedQuestions = subjectQuestions.filter((q) => {
    const p = progressByQ.get(q.id);
    return p !== undefined && p.attemptCount > 0;
  }).length;
  const masteredVerifiedQuestions = verifiedQuestions.filter((q) => {
    const p = progressByQ.get(q.id);
    return p !== undefined && p.correctCount > 0;
  }).length;
  const completedTasks = orderedTasks.filter((t) => t.isCompleted).length;
  const totalTasks = orderedTasks.length;

  const realCompletionPercent = roundPercent(
    completedLessons + attemptedQuestions,
    totalLessons + subjectQuestions.length,
  );

  return {
    subjectId: input.subjectId,
    mode: input.mode,
    dailyMinutes,
    daysRemaining,
    plannedDays,
    hasExamSchedule,
    isExamPast,
    scheduleNoteVi,
    phases,
    days,
    chapterProgress,
    overallCompletion: {
      completedLessons,
      totalLessons,
      attemptedQuestions,
      masteredVerifiedQuestions,
      totalQuestions: subjectQuestions.length,
      verifiedQuestions: verifiedQuestions.length,
      completedTasks,
      totalTasks,
      completionPercent: realCompletionPercent,
    },
  };
}
