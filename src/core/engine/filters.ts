import type {
  BookmarkRecord,
  Difficulty,
  MistakeRecord,
  OriginalExam,
  Question,
  QuestionProgressRecord,
  QuestionSourceType,
  QuestionType,
  SharedContext,
  SubjectId,
  VerificationStatus,
} from '../types';
import { matchesVietnameseSearch } from '../utils';

export type PracticeProgressFilter =
  | 'ALL'
  | 'UNSEEN'
  | 'CORRECT'
  | 'WRONG'
  | 'BOOKMARKED'
  | 'IN_MISTAKES';

export interface PracticeFilterCriteria {
  subjectId?: SubjectId;
  chapterIds?: readonly string[];
  topicIds?: readonly string[];
  questionTypes?: readonly QuestionType[];
  sourceTypes?: readonly QuestionSourceType[];
  examId?: string | null;
  semester?: string | null;
  difficulties?: readonly Difficulty[];
  verificationStatuses?: readonly VerificationStatus[];
  progressFilter?: PracticeProgressFilter;
  hasFigureOnly?: boolean;
  hasFormulaOnly?: boolean;
  hasCodeOnly?: boolean;
  tags?: readonly string[];
  searchQuery?: string;
}

export interface PracticeFilterContext {
  progressByQuestionId?: ReadonlyMap<string, QuestionProgressRecord>;
  bookmarkedIds?: ReadonlySet<string>;
  unresolvedMistakeIds?: ReadonlySet<string>;
  examsById?: ReadonlyMap<string, OriginalExam>;
  contextsById?: ReadonlyMap<string, SharedContext>;
}

export interface PracticeFacetCounts {
  totalMatching: number;
  byChapter: Record<string, number>;
  byTopic: Record<string, number>;
  byQuestionType: Record<QuestionType, number>;
  bySourceType: Record<QuestionSourceType, number>;
  byDifficulty: Record<Difficulty, number>;
  byVerificationStatus: Record<VerificationStatus, number>;
  byProgress: Record<PracticeProgressFilter, number>;
  byExamId: Record<string, number>;
  bySemester: Record<string, number>;
  withFigure: number;
  withFormula: number;
  withCode: number;
}

export function questionHasCode(
  question: Question,
  context?: PracticeFilterContext,
): boolean {
  if (question.codeBlock || (question.codeBlocks && question.codeBlocks.length > 0)) {
    return true;
  }
  if (
    question.capabilities?.includes('CODE_ANALYSIS') ||
    question.capabilities?.includes('java_code_analysis')
  ) {
    return true;
  }
  if (question.sharedContextId && context?.contextsById) {
    const shared = context.contextsById.get(question.sharedContextId);
    if (shared && (shared.codeBlock || (shared.codeBlocks && shared.codeBlocks.length > 0))) {
      return true;
    }
  }
  return false;
}

// Detects display math (`$$...$$`) or non-currency inline math (`$x$`).
const DISPLAY_MATH_RE = /\$\$[\s\S]+?\$\$/;
const INLINE_MATH_RE = /(^|[^\\$])\$(?!\s*\d+(?:[.,]\d+)?(?:\s|$|[.,;:!?)]))([^$\n]+?)\$(?!\$)/;

export function questionHasFormula(question: Question): boolean {
  const texts = [
    question.stem,
    ...question.options.map((o) => o.text),
    question.explanation.summary,
    question.explanation.correctReasoning,
    ...(question.explanation.calculationSteps ?? []),
  ];
  for (const t of texts) {
    if (DISPLAY_MATH_RE.test(t) || INLINE_MATH_RE.test(t)) {
      return true;
    }
  }
  return false;
}

export function questionHasFigure(
  question: Question,
  context?: PracticeFilterContext,
): boolean {
  if (question.figureRefs.length > 0) return true;
  if (question.sharedContextId && context?.contextsById) {
    const shared = context.contextsById.get(question.sharedContextId);
    if (shared && shared.figureRefs.length > 0) return true;
  }
  return false;
}

/**
 * Helper converting raw Dexie record arrays into O(1) lookup maps/sets for filtering.
 */
export function createPracticeFilterContext(input: {
  subjectId?: SubjectId;
  progressRecords?: readonly QuestionProgressRecord[];
  bookmarks?: readonly BookmarkRecord[];
  mistakes?: readonly MistakeRecord[];
  exams?: readonly OriginalExam[];
  contexts?: readonly SharedContext[];
}): PracticeFilterContext {
  const progressByQuestionId = new Map<string, QuestionProgressRecord>();
  for (const rec of input.progressRecords ?? []) {
    if (input.subjectId && rec.subjectId !== input.subjectId) continue;
    progressByQuestionId.set(rec.questionId, rec);
  }

  const bookmarkedIds = new Set<string>();
  for (const bm of input.bookmarks ?? []) {
    if (input.subjectId && bm.subjectId !== input.subjectId) continue;
    bookmarkedIds.add(bm.questionId);
  }

  const unresolvedMistakeIds = new Set<string>();
  for (const m of input.mistakes ?? []) {
    if (input.subjectId && m.subjectId !== input.subjectId) continue;
    if (m.reviewStatus !== 'resolved') {
      unresolvedMistakeIds.add(m.questionId);
    }
  }

  const examsById = new Map<string, OriginalExam>();
  for (const ex of input.exams ?? []) {
    if (input.subjectId && ex.subjectId !== input.subjectId) continue;
    examsById.set(ex.id, ex);
  }

  const contextsById = new Map<string, SharedContext>();
  for (const ctx of input.contexts ?? []) {
    if (input.subjectId && ctx.subjectId !== input.subjectId) continue;
    contextsById.set(ctx.id, ctx);
  }

  return {
    progressByQuestionId,
    bookmarkedIds,
    unresolvedMistakeIds,
    examsById,
    contextsById,
  };
}

function getQuestionSemesters(
  question: Question,
  context?: PracticeFilterContext,
): string[] {
  if (!context?.examsById || question.originalExamRefs.length === 0) {
    return [];
  }
  const semesters = new Set<string>();
  for (const ref of question.originalExamRefs) {
    const exam = context.examsById.get(ref.examId);
    if (exam?.semester) {
      semesters.add(exam.semester);
    }
  }
  return Array.from(semesters);
}

function matchesProgress(
  question: Question,
  filter: PracticeProgressFilter,
  context?: PracticeFilterContext,
): boolean {
  if (filter === 'ALL') return true;
  const prog = context?.progressByQuestionId?.get(question.id);
  switch (filter) {
    case 'UNSEEN':
      return !prog || prog.attemptCount === 0;
    case 'CORRECT':
      return (
        prog !== undefined &&
        (prog.lastVerdict === 'correct' || prog.lastVerdict === 'provisional_match')
      );
    case 'WRONG':
      return (
        prog !== undefined &&
        (prog.lastVerdict === 'incorrect' || prog.lastVerdict === 'provisional_mismatch')
      );
    case 'BOOKMARKED':
      return context?.bookmarkedIds?.has(question.id) ?? false;
    case 'IN_MISTAKES':
      return context?.unresolvedMistakeIds?.has(question.id) ?? false;
  }
}

function buildSearchHaystack(
  question: Question,
  context?: PracticeFilterContext,
): string {
  const parts: string[] = [
    question.id,
    question.stem,
    ...question.options.map((o) => o.text),
    ...question.tags,
    ...question.originalExamRefs.map((r) => `${r.examId} ${r.questionNumber}`),
  ];
  if (question.sharedContextId && context?.contextsById) {
    const shared = context.contextsById.get(question.sharedContextId);
    if (shared) {
      parts.push(shared.title, shared.body);
    }
  }
  return parts.join(' ');
}

type FacetKey =
  | 'chapterIds'
  | 'topicIds'
  | 'questionTypes'
  | 'sourceTypes'
  | 'examId'
  | 'semester'
  | 'difficulties'
  | 'verificationStatuses'
  | 'progressFilter'
  | 'hasFigureOnly'
  | 'hasFormulaOnly'
  | 'hasCodeOnly';

function matchesCriteria(
  question: Question,
  criteria: PracticeFilterCriteria,
  context: PracticeFilterContext | undefined,
  omitFacet?: FacetKey,
): boolean {
  if (criteria.subjectId && question.subjectId !== criteria.subjectId) {
    return false;
  }
  if (
    omitFacet !== 'chapterIds' &&
    criteria.chapterIds &&
    criteria.chapterIds.length > 0 &&
    !criteria.chapterIds.includes(question.chapterId)
  ) {
    return false;
  }
  if (
    omitFacet !== 'topicIds' &&
    criteria.topicIds &&
    criteria.topicIds.length > 0 &&
    !criteria.topicIds.includes(question.topicId)
  ) {
    return false;
  }
  if (
    omitFacet !== 'questionTypes' &&
    criteria.questionTypes &&
    criteria.questionTypes.length > 0 &&
    !criteria.questionTypes.includes(question.questionType)
  ) {
    return false;
  }
  if (
    omitFacet !== 'sourceTypes' &&
    criteria.sourceTypes &&
    criteria.sourceTypes.length > 0 &&
    !criteria.sourceTypes.includes(question.sourceType)
  ) {
    return false;
  }
  if (
    omitFacet !== 'examId' &&
    criteria.examId &&
    !question.originalExamRefs.some((r) => r.examId === criteria.examId)
  ) {
    return false;
  }
  if (omitFacet !== 'semester' && criteria.semester) {
    const semesters = getQuestionSemesters(question, context);
    if (!semesters.includes(criteria.semester)) {
      return false;
    }
  }
  if (
    omitFacet !== 'difficulties' &&
    criteria.difficulties &&
    criteria.difficulties.length > 0 &&
    !criteria.difficulties.includes(question.difficulty)
  ) {
    return false;
  }
  if (
    omitFacet !== 'verificationStatuses' &&
    criteria.verificationStatuses &&
    criteria.verificationStatuses.length > 0 &&
    !criteria.verificationStatuses.includes(question.verificationStatus)
  ) {
    return false;
  }
  if (omitFacet !== 'progressFilter' && criteria.progressFilter) {
    if (!matchesProgress(question, criteria.progressFilter, context)) {
      return false;
    }
  }
  if (omitFacet !== 'hasFigureOnly' && criteria.hasFigureOnly) {
    if (!questionHasFigure(question, context)) {
      return false;
    }
  }
  if (omitFacet !== 'hasFormulaOnly' && criteria.hasFormulaOnly) {
    if (!questionHasFormula(question)) {
      return false;
    }
  }
  if (omitFacet !== 'hasCodeOnly' && criteria.hasCodeOnly) {
    if (!questionHasCode(question, context)) {
      return false;
    }
  }
  if (criteria.tags && criteria.tags.length > 0) {
    const qTags = new Set(question.tags.map((t) => t.toLowerCase()));
    const hasMatch = criteria.tags.some((t) => qTags.has(t.toLowerCase()));
    if (!hasMatch) return false;
  }
  if (criteria.searchQuery && criteria.searchQuery.trim().length > 0) {
    const haystack = buildSearchHaystack(question, context);
    if (!matchesVietnameseSearch(haystack, criteria.searchQuery)) {
      return false;
    }
  }
  return true;
}

/**
 * Filters practice questions across all supported multi-facet criteria,
 * including Vietnamese diacritic-insensitive search (`đ`/`Đ`, NFC/NFD).
 */
export function filterPracticeQuestions(
  questions: readonly Question[],
  criteria: PracticeFilterCriteria,
  context?: PracticeFilterContext,
): Question[] {
  return questions.filter((q) => matchesCriteria(q, criteria, context));
}

/**
 * Computes live cross-filtered facet counts for Practice Bank UI pills.
 * Each facet excludes its own active filter when counting options so users can
 * see real counts for sibling choices before toggling them.
 */
export function computePracticeFacetCounts(
  questions: readonly Question[],
  criteria: PracticeFilterCriteria,
  context?: PracticeFilterContext,
): PracticeFacetCounts {
  const byChapter: Record<string, number> = {};
  const byTopic: Record<string, number> = {};
  const byQuestionType: Record<QuestionType, number> = {
    single_choice: 0,
    multiple_choice: 0,
    true_false: 0,
    short_answer: 0,
    written_code: 0,
  };
  const bySourceType: Record<QuestionSourceType, number> = {
    ORIGINAL_FINAL_EXAM: 0,
    ORIGINAL_QUIZ: 0,
    ORIGINAL_OTHER_SOURCE: 0,
    ADAPTED_SOURCE: 0,
    GENERATED_PRACTICE: 0,
  };
  const byDifficulty: Record<Difficulty, number> = {
    FOUNDATION: 0,
    STANDARD: 0,
    ADVANCED: 0,
    UNCLASSIFIED: 0,
  };
  const byVerificationStatus: Record<VerificationStatus, number> = {
    VERIFIED: 0,
    PROVISIONAL: 0,
    CONFLICTING: 0,
    UNVERIFIED: 0,
  };
  const byProgress: Record<PracticeProgressFilter, number> = {
    ALL: 0,
    UNSEEN: 0,
    CORRECT: 0,
    WRONG: 0,
    BOOKMARKED: 0,
    IN_MISTAKES: 0,
  };
  const byExamId: Record<string, number> = {};
  const bySemester: Record<string, number> = {};

  let totalMatching = 0;
  let withFigure = 0;
  let withFormula = 0;
  let withCode = 0;

  for (const q of questions) {
    if (criteria.subjectId && q.subjectId !== criteria.subjectId) continue;

    if (matchesCriteria(q, criteria, context)) {
      totalMatching += 1;
    }
    if (matchesCriteria(q, criteria, context, 'chapterIds')) {
      byChapter[q.chapterId] = (byChapter[q.chapterId] ?? 0) + 1;
    }
    if (matchesCriteria(q, criteria, context, 'topicIds')) {
      byTopic[q.topicId] = (byTopic[q.topicId] ?? 0) + 1;
    }
    if (matchesCriteria(q, criteria, context, 'questionTypes')) {
      byQuestionType[q.questionType] += 1;
    }
    if (matchesCriteria(q, criteria, context, 'sourceTypes')) {
      bySourceType[q.sourceType] += 1;
    }
    if (matchesCriteria(q, criteria, context, 'difficulties')) {
      byDifficulty[q.difficulty] += 1;
    }
    if (matchesCriteria(q, criteria, context, 'verificationStatuses')) {
      byVerificationStatus[q.verificationStatus] += 1;
    }
    if (matchesCriteria(q, criteria, context, 'progressFilter')) {
      byProgress.ALL += 1;
      if (matchesProgress(q, 'UNSEEN', context)) byProgress.UNSEEN += 1;
      if (matchesProgress(q, 'CORRECT', context)) byProgress.CORRECT += 1;
      if (matchesProgress(q, 'WRONG', context)) byProgress.WRONG += 1;
      if (matchesProgress(q, 'BOOKMARKED', context)) byProgress.BOOKMARKED += 1;
      if (matchesProgress(q, 'IN_MISTAKES', context)) byProgress.IN_MISTAKES += 1;
    }
    if (matchesCriteria(q, criteria, context, 'examId')) {
      const seenExams = new Set<string>();
      for (const ref of q.originalExamRefs) {
        if (!seenExams.has(ref.examId)) {
          seenExams.add(ref.examId);
          byExamId[ref.examId] = (byExamId[ref.examId] ?? 0) + 1;
        }
      }
    }
    if (matchesCriteria(q, criteria, context, 'semester')) {
      for (const sem of getQuestionSemesters(q, context)) {
        bySemester[sem] = (bySemester[sem] ?? 0) + 1;
      }
    }
    if (matchesCriteria(q, criteria, context, 'hasFigureOnly') && questionHasFigure(q, context)) {
      withFigure += 1;
    }
    if (matchesCriteria(q, criteria, context, 'hasFormulaOnly') && questionHasFormula(q)) {
      withFormula += 1;
    }
    if (matchesCriteria(q, criteria, context, 'hasCodeOnly') && questionHasCode(q, context)) {
      withCode += 1;
    }
  }

  return {
    totalMatching,
    byChapter,
    byTopic,
    byQuestionType,
    bySourceType,
    byDifficulty,
    byVerificationStatus,
    byProgress,
    byExamId,
    bySemester,
    withFigure,
    withFormula,
    withCode,
  };
}
