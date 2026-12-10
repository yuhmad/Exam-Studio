import {
  useCallback,
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
} from 'react';
import { createPortal } from 'react-dom';
import {
  Link,
  useLocation,
  useParams,
  useSearchParams,
} from 'react-router-dom';
import {
  AlertTriangle,
  ArrowLeft,
  Bookmark,
  BookmarkCheck,
  BookOpen,
  CalendarDays,
  Check,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Copy,
  Eye,
  EyeOff,
  Flag,
  HelpCircle,
  Info,
  Keyboard,
  LayoutGrid,
  Lightbulb,
  Maximize2,
  Minimize2,
  MoreHorizontal,
  NotebookPen,
  RotateCcw,
  Scale,
  Search,
  Shuffle,
  SlidersHorizontal,
  X,
  XCircle,
} from 'lucide-react';
import { useApp } from '@/app/AppContext';
import { parseSubjectId, routes } from '@/app/routes';
import { useSubjectPack } from '@/app/useSubjectPack';
import {
  CollapsiblePanel,
  CollapsiblePanelReopenButton,
  type CollapsiblePanelMode,
} from '@/components/CollapsiblePanel';
import { ConfirmModal } from '@/components/ConfirmModal';
import { EmptyState } from '@/components/EmptyState';
import { LoadingSkeleton } from '@/components/LoadingSkeleton';
import { MathText } from '@/components/MathText';
import { SourceLinkChip } from '@/components/SourceLinkChip';
import { SourceTriggerButton } from '@/components/SourceTriggerButton';
import {
  SourceViewerSplitLayout,
  useSourceViewer,
} from '@/components/SourceViewerSplitLayout';
import { resolveQuestionSources } from '@/core/engine/sourceViewer';
import {
  computePracticeFacetCounts,
  createPracticeFilterContext,
  filterPracticeQuestions,
  questionHasCode,
  type PracticeFacetCounts,
  type PracticeFilterCriteria,
  type PracticeProgressFilter,
} from '@/core/engine/filters';
import {
  detectAnswerContractStaleness,
  gradeQuestion,
  type QuestionGradeResult,
} from '@/core/engine/grading';
import {
  SUBJECT_REGISTRY,
  type AnswerBasis,
  type BookmarkRecord,
  type Chapter,
  type Difficulty,
  type Lesson,
  type MaterialRecord,
  type MistakeRecord,
  type OriginalExam,
  type PracticeSessionRecord,
  type Question,
  type QuestionCheckVerdict,
  type QuestionDraftRecord,
  type QuestionOption,
  type QuestionProgressRecord,
  type QuestionSourceType,
  type QuestionType,
  type SelfCheckOutcome,
  type SharedContext,
  type SourceReference,
  type SubjectId,
  type Topic,
  type VerificationStatus,
} from '@/core/types';
import {
  compareSemestersDesc,
  formatSemesterLabel,
  hashStringToSeed,
  isEditableTarget,
  seededShuffle,
} from '@/core/utils';
import {
  stripSubjectPrefix,
  UNCERTAIN_VERIFICATION_COPY,
  VERIFICATION_LABELS,
} from '@/core/utils/studentText';
import { db, makeScopedId, savePostExamSelfCheck } from '@/storage';
import { IssueReportModal } from './IssueReportModal';
import { QuestionCard, getDisplayOptionLetter } from './QuestionCard';
import './practice.css';

type HintLevel = 0 | 1 | 2 | 3;
type ContentFocusFilter = '' | 'code' | 'theory';
type InstitutionScopeFilter = '' | 'hust' | 'external';

interface PracticeFilterState {
  chapterId: string;
  topicId: string;
  questionType: QuestionType | '';
  sourceType: QuestionSourceType | '';
  examId: string;
  semester: string;
  difficulty: Difficulty | '';
  verificationStatus: VerificationStatus | '';
  progressFilter: PracticeProgressFilter;
  hasFigureOnly: boolean;
  hasFormulaOnly: boolean;
  contentFocus: ContentFocusFilter;
  institutionScope: InstitutionScopeFilter;
  searchQuery: string;
}

const DEFAULT_FILTERS: PracticeFilterState = {
  chapterId: '',
  topicId: '',
  questionType: '',
  sourceType: '',
  examId: '',
  semester: '',
  difficulty: '',
  verificationStatus: 'VERIFIED',
  progressFilter: 'ALL',
  hasFigureOnly: false,
  hasFormulaOnly: false,
  contentFocus: '',
  institutionScope: '',
  searchQuery: '',
};

const VALID_QUESTION_TYPES: ReadonlySet<string> = new Set<QuestionType>([
  'single_choice',
  'multiple_choice',
  'true_false',
  'short_answer',
  'written_code',
]);

const VALID_SOURCE_TYPES: ReadonlySet<string> = new Set<QuestionSourceType>([
  'ORIGINAL_FINAL_EXAM',
  'ORIGINAL_QUIZ',
  'ORIGINAL_OTHER_SOURCE',
  'ADAPTED_SOURCE',
  'GENERATED_PRACTICE',
]);

const VALID_DIFFICULTIES: ReadonlySet<string> = new Set<Difficulty>([
  'FOUNDATION',
  'STANDARD',
  'ADVANCED',
  'UNCLASSIFIED',
]);

const VALID_VERIFICATION_STATUSES: ReadonlySet<string> = new Set<VerificationStatus>([
  'VERIFIED',
  'PROVISIONAL',
  'CONFLICTING',
  'UNVERIFIED',
]);

const SOURCE_TYPE_OPTIONS: readonly { value: QuestionSourceType; label: string }[] = [
  { value: 'ORIGINAL_FINAL_EXAM', label: 'Đề thi cuối kỳ gốc' },
  { value: 'ORIGINAL_QUIZ', label: 'Quiz LMS gốc' },
  { value: 'ORIGINAL_OTHER_SOURCE', label: 'Tài liệu gốc khác' },
  { value: 'ADAPTED_SOURCE', label: 'Chuyển thể từ đề/slide' },
  { value: 'GENERATED_PRACTICE', label: 'Tự biên soạn bổ sung' },
];

const QUICK_SOURCE_CHIPS: readonly { value: QuestionSourceType; label: string }[] = [
  { value: 'ORIGINAL_FINAL_EXAM', label: 'Đề thi thật' },
  { value: 'ORIGINAL_QUIZ', label: 'Quiz LMS' },
  { value: 'ORIGINAL_OTHER_SOURCE', label: 'Tài liệu gốc khác' },
  { value: 'ADAPTED_SOURCE', label: 'Chuyển thể' },
  { value: 'GENERATED_PRACTICE', label: 'Tự biên soạn' },
];

const ANSWER_BASIS_INFO_LABEL: Readonly<Record<AnswerBasis, string>> = {
  OFFICIAL_KEY: 'Đáp án chính thức',
  LECTURER_SLIDE_PROOF: 'Chứng minh từ slide giảng viên',
  TEXTBOOK_OR_MATH_PROOF: 'Chứng minh từ giáo trình / toán học',
  EMBEDDED_LMS_KEY: 'Đáp án tích hợp trong quiz LMS',
  COMMUNITY_OR_STUDENT_KEY: 'Đáp án cộng đồng / sinh viên (tham khảo)',
  INDEPENDENT_SOLVE: 'Giải độc lập (chưa có đáp án chính thức)',
  CONFLICTING_SOURCES: 'Nhiều nguồn mâu thuẫn',
  NO_KEY_AVAILABLE: 'Chưa có đáp án xác nhận',
};

const VERIFICATION_OPTIONS: readonly { value: VerificationStatus; label: string }[] = [
  { value: 'VERIFIED', label: VERIFICATION_LABELS.VERIFIED },
  { value: 'PROVISIONAL', label: VERIFICATION_LABELS.PROVISIONAL },
  { value: 'CONFLICTING', label: VERIFICATION_LABELS.CONFLICTING },
  { value: 'UNVERIFIED', label: VERIFICATION_LABELS.UNVERIFIED },
];

const DIFFICULTY_OPTIONS: readonly { value: Difficulty; label: string }[] = [
  { value: 'FOUNDATION', label: 'Cơ bản' },
  { value: 'STANDARD', label: 'Trung bình' },
  { value: 'ADVANCED', label: 'Nâng cao' },
  { value: 'UNCLASSIFIED', label: 'Chưa phân loại' },
];

const QUESTION_TYPE_OPTIONS: readonly { value: QuestionType; label: string }[] = [
  { value: 'single_choice', label: 'Chọn một đáp án' },
  { value: 'multiple_choice', label: 'Chọn nhiều đáp án' },
  { value: 'true_false', label: 'Đúng / Sai' },
  { value: 'short_answer', label: 'Trả lời ngắn' },
  { value: 'written_code', label: 'Tự luận / Viết mã' },
];

const PROGRESS_OPTIONS: readonly { value: PracticeProgressFilter; label: string }[] = [
  { value: 'ALL', label: 'Tất cả trạng thái' },
  { value: 'UNSEEN', label: 'Chưa làm' },
  { value: 'CORRECT', label: 'Đã làm đúng / khớp' },
  { value: 'WRONG', label: 'Đã làm sai / lệch' },
  { value: 'IN_MISTAKES', label: 'Trong sổ tay lỗi sai' },
  { value: 'BOOKMARKED', label: 'Đã đánh dấu ôn lại' },
];

const VERDICT_SHORT_LABEL: Record<QuestionCheckVerdict, string> = {
  correct: 'Đúng',
  incorrect: 'Chưa đúng',
  provisional_match: 'Khớp tham khảo',
  provisional_mismatch: 'Khác tham khảo',
  ungraded_conflicting: `${VERIFICATION_LABELS.CONFLICTING} (không chấm)`,
  ungraded_unverified: `${VERIFICATION_LABELS.UNVERIFIED} (không chấm)`,
  invalid_input: 'Dữ liệu cũ không hợp lệ',
  self_check_pending: 'Tự đối chiếu barem',
  self_checked_correct: 'Tự chấm: Đạt',
  self_checked_partial: 'Tự chấm: Đạt một phần',
  self_checked_incorrect: 'Tự chấm: Cần ôn lại',
};

const MAX_MISTAKE_HISTORY = 30;
const SCRATCHPAD_DEBOUNCE_MS = 350;
const TEXT_DRAFT_DEBOUNCE_MS = 1000;

const EXTERNAL_SCHOOL_RE =
  /(?:^|[-_\s])(?:ext|uet|vnu|ptit|tdtu|hcmut|truong[-_\s]?ngoai|external)(?:$|[-_\s])/i;

function isExternalUniversityQuestion(
  question: Question,
  examsById: ReadonlyMap<string, OriginalExam>,
): boolean {
  if (question.id.includes('-q-ext-')) return true;
  if (question.tags.some((t) => EXTERNAL_SCHOOL_RE.test(t))) return true;
  for (const ref of question.originalExamRefs) {
    const exam = examsById.get(ref.examId);
    if (exam && EXTERNAL_SCHOOL_RE.test(`${exam.id} ${exam.title}`)) {
      return true;
    }
  }
  return false;
}

function makeActiveSessionId(subjectId: SubjectId): string {
  return `practice-active-${subjectId}`;
}

function acquireBodyScrollLock(): () => void {
  if (typeof document === 'undefined') return () => undefined;
  const body = document.body;
  const count = Number.parseInt(body.dataset.esScrollLocks ?? '0', 10) || 0;
  if (count === 0) {
    body.dataset.esPrevOverflow = body.style.overflow;
    body.style.overflow = 'hidden';
  }
  body.dataset.esScrollLocks = String(count + 1);

  let released = false;
  return () => {
    if (released) return;
    released = true;
    const current = Number.parseInt(body.dataset.esScrollLocks ?? '1', 10) || 1;
    const next = Math.max(0, current - 1);
    if (next === 0) {
      body.style.overflow = body.dataset.esPrevOverflow ?? '';
      delete body.dataset.esScrollLocks;
      delete body.dataset.esPrevOverflow;
    } else {
      body.dataset.esScrollLocks = String(next);
    }
  };
}

function parseProgressFromParams(params: URLSearchParams): PracticeProgressFilter {
  const mode = params.get('mode')?.trim().toLowerCase();
  if (mode === 'mistakes') return 'IN_MISTAKES';
  if (mode === 'bookmarks') return 'BOOKMARKED';

  const filter = params.get('filter')?.trim().toLowerCase();
  switch (filter) {
    case 'unanswered':
    case 'unseen':
      return 'UNSEEN';
    case 'correct':
      return 'CORRECT';
    case 'wrong':
      return 'WRONG';
    case 'bookmarked':
    case 'bookmarks':
      return 'BOOKMARKED';
    case 'mistakes':
    case 'in_mistakes':
      return 'IN_MISTAKES';
    default:
      return 'ALL';
  }
}

function parseRoadmapDay(raw: string | null): string | null {
  if (!raw) return null;
  const trimmed = raw.trim();
  if (!/^\d{1,3}$/.test(trimmed)) return null;
  const parsed = Number.parseInt(trimmed, 10);
  if (!Number.isFinite(parsed) || parsed < 1 || parsed > 365) return null;
  return String(parsed);
}

function parseUrlParams(
  params: URLSearchParams,
  questionIdSet: ReadonlySet<string>,
  subjectId: SubjectId,
  questionsById?: ReadonlyMap<string, Question>,
): {
  hasExplicitParams: boolean;
  filters: PracticeFilterState;
  targetQuestionId: string | null;
  roadmapDay: string | null;
} {
  const rawChapter = params.get('chapter')?.trim() ?? '';
  const rawTopic = params.get('topic')?.trim() ?? '';
  const rawExam = params.get('exam')?.trim() ?? '';
  const rawSemester = params.get('semester')?.trim() ?? '';
  const rawSource = params.get('source')?.trim().toUpperCase() ?? '';
  const rawStatus = params.get('status')?.trim().toUpperCase() ?? '';
  const rawDiff = params.get('difficulty')?.trim().toUpperCase() ?? '';
  const rawType = params.get('type')?.trim().toLowerCase() ?? '';
  const rawFigure = params.get('figure')?.trim() ?? '';
  const rawFormula = params.get('formula')?.trim() ?? '';
  const rawFocus = params.get('focus')?.trim().toLowerCase() ?? '';
  const rawCode = params.get('code')?.trim() ?? '';
  const rawInst = params.get('inst')?.trim().toLowerCase() ?? '';
  const rawQuestion = params.get('question')?.trim() ?? '';
  const rawQ = params.get('q')?.trim() ?? '';
  const rawSearch = params.get('search')?.trim() ?? '';
  const roadmapDay = parseRoadmapDay(params.get('roadmapDay'));
  const progressFilter = parseProgressFromParams(params);

  let targetQuestionId: string | null = null;
  let searchQuery = rawSearch;

  if (rawQuestion) {
    targetQuestionId = rawQuestion;
    if (!searchQuery && rawQ) {
      searchQuery = rawQ;
    }
  } else if (rawQ) {
    if (questionIdSet.has(rawQ) || rawQ.startsWith(`${subjectId}-q-`)) {
      targetQuestionId = rawQ;
    } else if (!searchQuery) {
      searchQuery = rawQ;
    }
  }

  let sourceType: QuestionSourceType | '' = '';
  if (VALID_SOURCE_TYPES.has(rawSource)) {
    sourceType = rawSource as QuestionSourceType;
  } else if (rawSource === 'EXAM') {
    sourceType = 'ORIGINAL_FINAL_EXAM';
  } else if (rawSource === 'QUIZ') {
    sourceType = 'ORIGINAL_QUIZ';
  } else if (rawSource === 'GENERATED') {
    sourceType = 'GENERATED_PRACTICE';
  }

  let verificationStatus: VerificationStatus | '' = 'VERIFIED';
  if (rawStatus === 'ALL') {
    verificationStatus = '';
  } else if (VALID_VERIFICATION_STATUSES.has(rawStatus)) {
    verificationStatus = rawStatus as VerificationStatus;
  } else {
    const targetQuestion = targetQuestionId ? questionsById?.get(targetQuestionId) : undefined;
    if (
      (targetQuestion && targetQuestion.verificationStatus !== 'VERIFIED') ||
      progressFilter === 'BOOKMARKED' ||
      progressFilter === 'IN_MISTAKES'
    ) {
      verificationStatus = '';
    }
  }

  const contentFocus: ContentFocusFilter =
    rawFocus === 'code' || rawCode === '1' || rawCode === 'true'
      ? 'code'
      : rawFocus === 'theory'
        ? 'theory'
        : '';
  const institutionScope: InstitutionScopeFilter =
    rawInst === 'hust' || rawInst === 'external' ? rawInst : '';

  const filters: PracticeFilterState = {
    chapterId: rawChapter,
    topicId: rawTopic,
    questionType: VALID_QUESTION_TYPES.has(rawType) ? (rawType as QuestionType) : '',
    sourceType,
    examId: rawExam,
    semester: rawSemester,
    difficulty: VALID_DIFFICULTIES.has(rawDiff) ? (rawDiff as Difficulty) : '',
    verificationStatus,
    progressFilter,
    hasFigureOnly: rawFigure === '1' || rawFigure === 'true',
    hasFormulaOnly: rawFormula === '1' || rawFormula === 'true',
    contentFocus,
    institutionScope,
    searchQuery,
  };

  const hasExplicitParams =
    Boolean(
      rawChapter ||
        rawTopic ||
        rawExam ||
        rawSemester ||
        rawSource ||
        rawStatus ||
        rawDiff ||
        rawType ||
        rawFigure ||
        rawFormula ||
        rawFocus ||
        rawCode ||
        rawInst ||
        rawQuestion ||
        rawQ ||
        rawSearch ||
        roadmapDay ||
        params.has('mode') ||
        params.has('filter'),
    );

  return { hasExplicitParams, filters, targetQuestionId, roadmapDay };
}

function restoreFiltersFromRecord(
  raw: Record<string, unknown> | undefined,
): PracticeFilterState {
  if (!raw) return DEFAULT_FILTERS;
  const str = (key: string): string => {
    const val = raw[key];
    return typeof val === 'string' ? val.trim() : '';
  };
  const bool = (key: string): boolean => raw[key] === true;

  const qType = str('questionType');
  const sType = str('sourceType');
  const diff = str('difficulty');
  const vStatus = str('verificationStatus');
  const pFilter = str('progressFilter');
  const validProgress: ReadonlySet<string> = new Set<PracticeProgressFilter>([
    'ALL',
    'UNSEEN',
    'CORRECT',
    'WRONG',
    'BOOKMARKED',
    'IN_MISTAKES',
  ]);

  return {
    chapterId: str('chapterId'),
    topicId: str('topicId'),
    questionType: VALID_QUESTION_TYPES.has(qType) ? (qType as QuestionType) : '',
    sourceType: VALID_SOURCE_TYPES.has(sType) ? (sType as QuestionSourceType) : '',
    examId: str('examId'),
    semester: str('semester'),
    difficulty: VALID_DIFFICULTIES.has(diff) ? (diff as Difficulty) : '',
    verificationStatus:
      vStatus === 'ALL'
        ? ''
        : VALID_VERIFICATION_STATUSES.has(vStatus)
          ? (vStatus as VerificationStatus)
          : 'VERIFIED',
    progressFilter: validProgress.has(pFilter)
      ? (pFilter as PracticeProgressFilter)
      : 'ALL',
    hasFigureOnly: bool('hasFigureOnly'),
    hasFormulaOnly: bool('hasFormulaOnly'),
    contentFocus:
      str('contentFocus') === 'code' || str('contentFocus') === 'theory'
        ? (str('contentFocus') as ContentFocusFilter)
        : '',
    institutionScope:
      str('institutionScope') === 'hust' || str('institutionScope') === 'external'
        ? (str('institutionScope') as InstitutionScopeFilter)
        : '',
    searchQuery: str('searchQuery'),
  };
}

function serializeToSearchParams(
  filters: PracticeFilterState,
  activeQuestionId: string | null,
  roadmapDay: string | null,
): URLSearchParams {
  const next = new URLSearchParams();
  if (filters.chapterId) next.set('chapter', filters.chapterId);
  if (filters.topicId) next.set('topic', filters.topicId);
  if (filters.examId) next.set('exam', filters.examId);
  if (filters.semester) next.set('semester', filters.semester);
  if (filters.sourceType) next.set('source', filters.sourceType);
  if (filters.verificationStatus === '') {
    next.set('status', 'ALL');
  } else if (filters.verificationStatus !== 'VERIFIED') {
    next.set('status', filters.verificationStatus);
  }
  if (filters.difficulty) next.set('difficulty', filters.difficulty);
  if (filters.questionType) next.set('type', filters.questionType);
  if (filters.hasFigureOnly) next.set('figure', '1');
  if (filters.hasFormulaOnly) next.set('formula', '1');
  if (filters.contentFocus) next.set('focus', filters.contentFocus);
  if (filters.institutionScope) next.set('inst', filters.institutionScope);
  if (filters.searchQuery.trim()) next.set('search', filters.searchQuery.trim());

  if (filters.progressFilter === 'IN_MISTAKES') {
    next.set('mode', 'mistakes');
  } else if (filters.progressFilter === 'BOOKMARKED') {
    next.set('mode', 'bookmarks');
  } else if (filters.progressFilter === 'UNSEEN') {
    next.set('filter', 'unseen');
  } else if (filters.progressFilter === 'CORRECT') {
    next.set('filter', 'correct');
  } else if (filters.progressFilter === 'WRONG') {
    next.set('filter', 'wrong');
  }

  if (roadmapDay) {
    next.set('roadmapDay', roadmapDay);
  }
  if (activeQuestionId) {
    next.set('q', activeQuestionId);
  }
  return next;
}

function countActiveFilters(filters: PracticeFilterState): number {
  let count = 0;
  if (filters.chapterId) count += 1;
  if (filters.topicId) count += 1;
  if (filters.questionType) count += 1;
  if (filters.sourceType) count += 1;
  if (filters.examId) count += 1;
  if (filters.semester) count += 1;
  if (filters.difficulty) count += 1;
  if (filters.verificationStatus !== 'VERIFIED') count += 1;
  if (filters.progressFilter !== 'ALL') count += 1;
  if (filters.hasFigureOnly) count += 1;
  if (filters.hasFormulaOnly) count += 1;
  if (filters.contentFocus) count += 1;
  if (filters.institutionScope) count += 1;
  if (filters.searchQuery.trim()) count += 1;
  return count;
}

function formatChapterHeading(
  code: string | undefined,
  title: string,
  subjectId: SubjectId,
): string {
  const cleanTitle = stripSubjectPrefix(title, subjectId);
  if (!code) return cleanTitle;
  const match = /^(?:CH|C)0*(\d+)$/i.exec(code.trim());
  const prefix = match ? `Chương ${match[1]}` : code.trim();
  return cleanTitle ? `${prefix} · ${cleanTitle}` : prefix;
}

function isWideReadingQuestion(
  question: Question | null,
  sharedContext: SharedContext | null,
): boolean {
  if (!question) return false;
  if (question.options.some((opt) => Boolean(opt.figureId))) return true;
  if (question.figureRefs.length >= 2) return true;
  if (
    question.figureRefs.some(
      (fig) =>
        fig.kind === 'UML_DIAGRAM' ||
        fig.kind === 'TABLE_IMAGE' ||
        (fig.width !== undefined && fig.width >= 680),
    )
  ) {
    return true;
  }
  if (
    sharedContext &&
    (sharedContext.figureRefs.length >= 1 ||
      Boolean(sharedContext.tableData) ||
      Boolean(sharedContext.codeBlock) ||
      Boolean(sharedContext.codeBlocks && sharedContext.codeBlocks.length > 0))
  ) {
    return true;
  }
  if (
    question.tableData ||
    question.codeBlock ||
    (question.codeBlocks && question.codeBlocks.length > 0) ||
    question.questionType === 'written_code'
  ) {
    return true;
  }
  if (question.stem.includes('| ---') || question.stem.includes('|---')) return true;
  const displayMath = question.stem.match(/\$\$[\s\S]+?\$\$/g);
  if (displayMath?.some((block) => block.length > 72)) return true;
  if (question.options.some((opt) => opt.text.includes('$$') && opt.text.length > 80)) {
    return true;
  }
  return false;
}

const DIALOG_FOCUSABLE_SELECTOR = [
  'a[href]',
  'button:not([disabled])',
  'input:not([disabled]):not([type="hidden"])',
  'select:not([disabled])',
  'textarea:not([disabled])',
  '[tabindex]:not([tabindex="-1"])',
].join(',');

function toEngineCriteria(
  subjectId: SubjectId,
  filters: PracticeFilterState,
): PracticeFilterCriteria {
  return {
    subjectId,
    ...(filters.chapterId ? { chapterIds: [filters.chapterId] } : {}),
    ...(filters.topicId ? { topicIds: [filters.topicId] } : {}),
    ...(filters.questionType ? { questionTypes: [filters.questionType] } : {}),
    ...(filters.sourceType ? { sourceTypes: [filters.sourceType] } : {}),
    ...(filters.examId ? { examId: filters.examId } : {}),
    ...(filters.semester ? { semester: filters.semester } : {}),
    ...(filters.difficulty ? { difficulties: [filters.difficulty] } : {}),
    ...(filters.verificationStatus
      ? { verificationStatuses: [filters.verificationStatus] }
      : {}),
    progressFilter: filters.progressFilter,
    ...(filters.hasFigureOnly ? { hasFigureOnly: true } : {}),
    ...(filters.hasFormulaOnly ? { hasFormulaOnly: true } : {}),
    ...(filters.contentFocus === 'code' ? { hasCodeOnly: true } : {}),
    ...(filters.searchQuery.trim() ? { searchQuery: filters.searchQuery.trim() } : {}),
  };
}

function createEmptyDraft(
  subjectId: SubjectId,
  question: Question,
  now: number,
): QuestionDraftRecord {
  return {
    id: makeScopedId(subjectId, question.id),
    subjectId,
    questionId: question.id,
    selectedOptionIds: [],
    scratchpad: '',
    revealedHintLevel: 0,
    collapsedHintLevels: [],
    answerContractVersion: question.answerContractVersion,
    contentVersion: question.contentVersion,
    updatedAt: now,
  };
}

function getOrderedOptionsForQuestion(
  subjectId: SubjectId,
  question: Question,
  shuffleEnabled: boolean,
): { options: readonly QuestionOption[]; isShuffled: boolean } {
  if (!shuffleEnabled || question.disableOptionShuffle || question.options.length < 2) {
    return { options: question.options, isShuffled: false };
  }
  const seed = hashStringToSeed(`practice:${subjectId}:${question.id}`);
  const shuffled = seededShuffle(question.options, seed);
  const changed = shuffled.some((opt, idx) => opt.id !== question.options[idx]?.id);
  return { options: shuffled, isShuffled: changed };
}

interface JumpDrawerProps {
  open: boolean;
  questions: readonly Question[];
  activeQuestionId: string | null;
  progressByQ: Readonly<Record<string, QuestionProgressRecord>>;
  draftsByQ: Readonly<Record<string, QuestionDraftRecord>>;
  bookmarksByQ: Readonly<Record<string, BookmarkRecord>>;
  onSelect: (questionId: string) => void;
  onClose: () => void;
}

function QuestionJumpDrawer({
  open,
  questions,
  activeQuestionId,
  progressByQ,
  draftsByQ,
  bookmarksByQ,
  onSelect,
  onClose,
}: JumpDrawerProps) {
  const titleId = useId();
  const closeBtnRef = useRef<HTMLButtonElement | null>(null);
  const prevFocusRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!open) return undefined;
    prevFocusRef.current =
      document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const releaseLock = acquireBodyScrollLock();
    const rafId = window.requestAnimationFrame(() => {
      closeBtnRef.current?.focus();
    });

    const handleKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        e.stopPropagation();
        onClose();
      }
    };
    document.addEventListener('keydown', handleKey, true);

    return () => {
      window.cancelAnimationFrame(rafId);
      document.removeEventListener('keydown', handleKey, true);
      releaseLock();
      prevFocusRef.current?.focus?.();
    };
  }, [open, onClose]);

  if (!open || typeof document === 'undefined') {
    return null;
  }

  return createPortal(
    <div
      className="es-pr-drawer-backdrop"
      role="presentation"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <aside
        className="es-pr-drawer"
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
      >
        <div className="es-pr-drawer-header">
          <h2 className="es-pr-drawer-title" id={titleId}>
            Bảng câu hỏi ({questions.length})
          </h2>
          <button
            ref={closeBtnRef}
            type="button"
            className="es-pr-btn es-pr-btn--ghost es-pr-btn--icon"
            aria-label="Đóng bảng câu hỏi"
            onClick={onClose}
          >
            <X size={18} aria-hidden="true" />
          </button>
        </div>

        <div className="es-pr-drawer-legend" aria-label="Chú giải trạng thái">
          <span className="es-pr-legend-item">
            <span className="es-pr-legend-dot es-pr-legend-dot--correct" />
            Đúng
          </span>
          <span className="es-pr-legend-item">
            <span className="es-pr-legend-dot es-pr-legend-dot--wrong" />
            Sai
          </span>
          <span className="es-pr-legend-item">
            <span className="es-pr-legend-dot es-pr-legend-dot--provisional" />
            Tham khảo
          </span>
          <span className="es-pr-legend-item">
            <span className="es-pr-legend-dot es-pr-legend-dot--draft" />
            Đang chọn nháp
          </span>
          <span className="es-pr-legend-item">
            <Bookmark size={11} aria-hidden="true" />
            Đánh dấu
          </span>
        </div>

        <div className="es-pr-drawer-body">
          <div className="es-pr-jump-grid">
            {questions.map((q, idx) => {
              const prog = progressByQ[q.id];
              const draft = draftsByQ[q.id];
              const isBookmarked = Boolean(bookmarksByQ[q.id]);
              const isCurrent = q.id === activeQuestionId;
              const verdict = draft?.lastVerdict ?? prog?.lastVerdict;

              let tileClass = '';
              let statusText = 'Chưa làm';
              let icon = null;

              if (verdict === 'correct') {
                tileClass = 'is-correct';
                statusText = 'Đã làm đúng';
                icon = <CheckCircle2 size={11} aria-hidden="true" />;
              } else if (verdict === 'incorrect') {
                tileClass = 'is-wrong';
                statusText = 'Đã làm sai';
                icon = <XCircle size={11} aria-hidden="true" />;
              } else if (
                verdict === 'provisional_match' ||
                verdict === 'provisional_mismatch'
              ) {
                tileClass = 'is-provisional';
                statusText =
                  verdict === 'provisional_match'
                    ? 'Khớp tham khảo'
                    : 'Khác tham khảo';
                icon = <HelpCircle size={11} aria-hidden="true" />;
              } else if (verdict === 'ungraded_conflicting') {
                statusText = 'Mâu thuẫn (không chấm)';
                icon = <Scale size={11} aria-hidden="true" />;
              } else if (verdict === 'self_checked_correct') {
                tileClass = 'is-correct';
                statusText = 'Tự chấm: Đạt';
                icon = <CheckCircle2 size={11} aria-hidden="true" />;
              } else if (verdict === 'self_checked_partial') {
                tileClass = 'is-provisional';
                statusText = 'Tự chấm: Đạt một phần';
                icon = <HelpCircle size={11} aria-hidden="true" />;
              } else if (verdict === 'self_checked_incorrect') {
                tileClass = 'is-wrong';
                statusText = 'Tự chấm: Cần ôn lại';
                icon = <XCircle size={11} aria-hidden="true" />;
              } else if (
                draft &&
                (draft.selectedOptionIds.length > 0 ||
                  Boolean(draft.textAnswer && draft.textAnswer.trim().length > 0))
              ) {
                tileClass = 'is-draft';
                statusText = 'Đã nhập nháp';
              }

              return (
                <button
                  key={q.id}
                  type="button"
                  className={`es-pr-jump-tile ${tileClass} ${isCurrent ? 'is-current' : ''}`}
                  aria-current={isCurrent ? 'true' : undefined}
                  aria-label={`Câu ${idx + 1}: ${statusText}${isBookmarked ? ', đã đánh dấu' : ''}`}
                  onClick={() => {
                    onSelect(q.id);
                    onClose();
                  }}
                >
                  <span>{idx + 1}</span>
                  {icon}
                  {isBookmarked ? (
                    <Bookmark
                      size={10}
                      className="es-pr-jump-bookmark"
                      aria-hidden="true"
                    />
                  ) : null}
                </button>
              );
            })}
          </div>
        </div>
      </aside>
    </div>,
    document.body,
  );
}

interface FilterDrawerProps {
  open: boolean;
  subjectId: SubjectId;
  filters: PracticeFilterState;
  onChangeFilters: (updater: (prev: PracticeFilterState) => PracticeFilterState) => void;
  onClearRoadmapDay: () => void;
  onClearAll: () => void;
  activeFilterCount: number;
  hasRoadmapDay: boolean;
  totalBankCount: number;
  filteredCount: number;
  attemptedCount: number;
  facetCounts: PracticeFacetCounts | null;
  chapters: readonly Chapter[];
  availableTopics: readonly Topic[];
  exams: readonly OriginalExam[];
  semesters: readonly string[];
  topicsById: ReadonlyMap<string, { chapterId: string; title: string }>;
  shuffleOptions: boolean;
  onToggleShuffle: () => void;
  onClose: () => void;
}

function FilterDrawer({
  open,
  subjectId,
  filters,
  onChangeFilters,
  onClearRoadmapDay,
  onClearAll,
  activeFilterCount,
  hasRoadmapDay,
  totalBankCount,
  filteredCount,
  attemptedCount,
  facetCounts,
  chapters,
  availableTopics,
  exams,
  semesters,
  topicsById,
  shuffleOptions,
  onToggleShuffle,
  onClose,
}: FilterDrawerProps) {
  const titleId = useId();
  const searchInputId = useId();
  const chapterSelectId = useId();
  const topicSelectId = useId();
  const progressSelectId = useId();
  const verificationSelectId = useId();
  const sourceSelectId = useId();
  const examSelectId = useId();
  const semesterSelectId = useId();
  const typeSelectId = useId();
  const difficultySelectId = useId();

  const drawerRef = useRef<HTMLElement | null>(null);
  const searchRef = useRef<HTMLInputElement | null>(null);
  const prevFocusRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!open) return undefined;
    prevFocusRef.current =
      document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const releaseLock = acquireBodyScrollLock();
    const rafId = window.requestAnimationFrame(() => {
      searchRef.current?.focus();
    });

    const handleKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        e.stopPropagation();
        onClose();
        return;
      }
      if (e.key === 'Tab' && drawerRef.current) {
        const focusables = Array.from(
          drawerRef.current.querySelectorAll<HTMLElement>(DIALOG_FOCUSABLE_SELECTOR),
        );
        if (focusables.length === 0) return;
        const first = focusables[0];
        const last = focusables[focusables.length - 1];
        if (!first || !last) return;
        if (e.shiftKey) {
          if (
            document.activeElement === first ||
            !drawerRef.current.contains(document.activeElement)
          ) {
            e.preventDefault();
            last.focus();
          }
        } else if (
          document.activeElement === last ||
          !drawerRef.current.contains(document.activeElement)
        ) {
          e.preventDefault();
          first.focus();
        }
      }
    };

    document.addEventListener('keydown', handleKey, true);
    return () => {
      window.cancelAnimationFrame(rafId);
      document.removeEventListener('keydown', handleKey, true);
      releaseLock();
      prevFocusRef.current?.focus?.();
    };
  }, [open, onClose]);

  if (!open || typeof document === 'undefined') {
    return null;
  }

  const allSourceTotal = facetCounts
    ? QUICK_SOURCE_CHIPS.reduce(
        (sum, chip) => sum + (facetCounts.bySourceType[chip.value] ?? 0),
        0,
      )
    : totalBankCount;

  const visibleSourceChips = QUICK_SOURCE_CHIPS.filter((chip) => {
    const count = facetCounts?.bySourceType[chip.value] ?? 0;
    return count > 0 || filters.sourceType === chip.value;
  });

  const visibleSourceOptions = SOURCE_TYPE_OPTIONS.filter((opt) => {
    const count = facetCounts?.bySourceType[opt.value] ?? 0;
    return count > 0 || filters.sourceType === opt.value;
  });

  const showFigureToggle = (facetCounts?.withFigure ?? 0) > 0 || filters.hasFigureOnly;
  const showFormulaToggle = (facetCounts?.withFormula ?? 0) > 0 || filters.hasFormulaOnly;

  return createPortal(
    <div
      className="es-pr-drawer-backdrop"
      role="presentation"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <aside
        ref={drawerRef}
        className="es-pr-drawer es-pr-drawer--filters"
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
      >
        <div className="es-pr-drawer-header">
          <h2 className="es-pr-drawer-title" id={titleId}>
            Bộ lọc câu hỏi
          </h2>
          <button
            type="button"
            className="es-pr-btn es-pr-btn--ghost es-pr-btn--icon"
            aria-label="Đóng bộ lọc"
            onClick={onClose}
          >
            <X size={18} aria-hidden="true" />
          </button>
        </div>

        <div className="es-pr-drawer-body es-pr-filter-drawer-body">
          {/* Search Input */}
          <div className="es-pr-filter-section">
            <label htmlFor={searchInputId} className="es-pr-facet-label">
              Tìm kiếm câu hỏi
            </label>
            <div className="es-pr-search-box">
              <Search size={15} className="es-pr-search-icon" aria-hidden="true" />
              <input
                ref={searchRef}
                id={searchInputId}
                type="search"
                className="es-pr-search-input"
                value={filters.searchQuery}
                onChange={(e) =>
                  onChangeFilters((prev) => ({ ...prev, searchQuery: e.target.value }))
                }
                placeholder="Tìm từ khóa, chủ đề, mã câu…"
              />
              {filters.searchQuery ? (
                <button
                  type="button"
                  className="es-pr-search-clear"
                  aria-label="Xóa từ khóa tìm kiếm"
                  onClick={() => onChangeFilters((prev) => ({ ...prev, searchQuery: '' }))}
                >
                  <X size={14} aria-hidden="true" />
                </button>
              ) : null}
            </div>
          </div>

          {/* Quick Source Chips — zero-count chips hidden; remaining chips always sum to Tất cả */}
          <div className="es-pr-filter-section">
            <span className="es-pr-facet-label">Nguồn câu hỏi</span>
            <div className="es-pr-filter-chips" role="group" aria-label="Lọc nhanh theo nguồn">
              <button
                type="button"
                className={`es-pr-filter-chip ${filters.sourceType === '' ? 'is-active' : ''}`}
                aria-pressed={filters.sourceType === ''}
                onClick={() => onChangeFilters((prev) => ({ ...prev, sourceType: '' }))}
              >
                <span>Tất cả</span>
                <span className="es-pr-filter-chip-count">{allSourceTotal}</span>
              </button>

              {visibleSourceChips.map((chip) => {
                const count = facetCounts?.bySourceType[chip.value] ?? 0;
                const isActive = filters.sourceType === chip.value;
                return (
                  <button
                    key={chip.value}
                    type="button"
                    className={`es-pr-filter-chip ${isActive ? 'is-active' : ''}`}
                    aria-pressed={isActive}
                    onClick={() =>
                      onChangeFilters((prev) => ({
                        ...prev,
                        sourceType: prev.sourceType === chip.value ? '' : chip.value,
                      }))
                    }
                  >
                    <span>{chip.label}</span>
                    <span className="es-pr-filter-chip-count">{count}</span>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Balanced 2-Column Facet Selects */}
          <div className="es-pr-facets">
            <div className="es-pr-facet-field">
              <label className="es-pr-facet-label" htmlFor={chapterSelectId}>
                Chương
              </label>
              <select
                id={chapterSelectId}
                className="es-pr-select"
                value={filters.chapterId}
                onChange={(e) => {
                  const nextChapter = e.target.value;
                  onClearRoadmapDay();
                  onChangeFilters((prev) => {
                    const topicStillValid =
                      !prev.topicId ||
                      !nextChapter ||
                      topicsById.get(prev.topicId)?.chapterId === nextChapter;
                    return {
                      ...prev,
                      chapterId: nextChapter,
                      topicId: topicStillValid ? prev.topicId : '',
                    };
                  });
                }}
              >
                <option value="">Tất cả chương</option>
                {chapters.map((ch) => (
                  <option key={ch.id} value={ch.id}>
                    {formatChapterHeading(ch.code, ch.title, subjectId)} (
                    {facetCounts?.byChapter[ch.id] ?? 0})
                  </option>
                ))}
              </select>
            </div>

            <div className="es-pr-facet-field">
              <label className="es-pr-facet-label" htmlFor={topicSelectId}>
                Chủ đề
              </label>
              <select
                id={topicSelectId}
                className="es-pr-select"
                value={filters.topicId}
                onChange={(e) =>
                  onChangeFilters((prev) => ({ ...prev, topicId: e.target.value }))
                }
              >
                <option value="">Tất cả chủ đề</option>
                {availableTopics.map((tp) => (
                  <option key={tp.id} value={tp.id}>
                    {stripSubjectPrefix(tp.title, subjectId)} (
                    {facetCounts?.byTopic[tp.id] ?? 0})
                  </option>
                ))}
              </select>
            </div>

            <div className="es-pr-facet-field">
              <label className="es-pr-facet-label" htmlFor={progressSelectId}>
                Trạng thái làm bài
              </label>
              <select
                id={progressSelectId}
                className="es-pr-select"
                value={filters.progressFilter}
                onChange={(e) =>
                  onChangeFilters((prev) => ({
                    ...prev,
                    progressFilter: e.target.value as PracticeProgressFilter,
                  }))
                }
              >
                {PROGRESS_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label} ({facetCounts?.byProgress[opt.value] ?? 0})
                  </option>
                ))}
              </select>
            </div>

            <div className="es-pr-facet-field">
              <label className="es-pr-facet-label" htmlFor={verificationSelectId}>
                Mức độ xác minh
              </label>
              <select
                id={verificationSelectId}
                className="es-pr-select"
                value={filters.verificationStatus}
                onChange={(e) =>
                  onChangeFilters((prev) => ({
                    ...prev,
                    verificationStatus: e.target.value as VerificationStatus | '',
                  }))
                }
              >
                <option value="">
                  Tất cả mức xác minh — gồm câu chưa xác minh (
                  {facetCounts
                    ? facetCounts.byVerificationStatus.VERIFIED +
                      facetCounts.byVerificationStatus.PROVISIONAL +
                      facetCounts.byVerificationStatus.CONFLICTING +
                      facetCounts.byVerificationStatus.UNVERIFIED
                    : 0}
                  )
                </option>
                {VERIFICATION_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label} ({facetCounts?.byVerificationStatus[opt.value] ?? 0})
                  </option>
                ))}
              </select>
            </div>

            <div className="es-pr-facet-field">
              <label className="es-pr-facet-label" htmlFor={sourceSelectId}>
                Nguồn chi tiết
              </label>
              <select
                id={sourceSelectId}
                className="es-pr-select"
                value={filters.sourceType}
                onChange={(e) =>
                  onChangeFilters((prev) => ({
                    ...prev,
                    sourceType: e.target.value as QuestionSourceType | '',
                  }))
                }
              >
                <option value="">Tất cả nguồn</option>
                {visibleSourceOptions.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label} ({facetCounts?.bySourceType[opt.value] ?? 0})
                  </option>
                ))}
              </select>
            </div>

            <div className="es-pr-facet-field">
              <label className="es-pr-facet-label" htmlFor={examSelectId}>
                Đề thi / Quiz gốc
              </label>
              <select
                id={examSelectId}
                className="es-pr-select"
                value={filters.examId}
                onChange={(e) => {
                  onClearRoadmapDay();
                  onChangeFilters((prev) => ({ ...prev, examId: e.target.value }));
                }}
              >
                <option value="">Tất cả đề gốc</option>
                {exams.map((ex) => (
                  <option key={ex.id} value={ex.id}>
                    {formatSemesterLabel(ex.semester)} · {stripSubjectPrefix(ex.title, subjectId)} (
                    {facetCounts?.byExamId[ex.id] ?? 0})
                  </option>
                ))}
              </select>
            </div>

            {semesters.length > 0 ? (
              <div className="es-pr-facet-field">
                <label className="es-pr-facet-label" htmlFor={semesterSelectId}>
                  Học kỳ
                </label>
                <select
                  id={semesterSelectId}
                  className="es-pr-select"
                  value={filters.semester}
                  onChange={(e) =>
                    onChangeFilters((prev) => ({ ...prev, semester: e.target.value }))
                  }
                >
                  <option value="">Tất cả học kỳ</option>
                  {semesters.map((sem) => (
                    <option key={sem} value={sem}>
                      {formatSemesterLabel(sem)} ({facetCounts?.bySemester[sem] ?? 0})
                    </option>
                  ))}
                </select>
              </div>
            ) : null}

            <div className="es-pr-facet-field">
              <label className="es-pr-facet-label" htmlFor={typeSelectId}>
                Dạng câu hỏi
              </label>
              <select
                id={typeSelectId}
                className="es-pr-select"
                value={filters.questionType}
                onChange={(e) =>
                  onChangeFilters((prev) => ({
                    ...prev,
                    questionType: e.target.value as QuestionType | '',
                  }))
                }
              >
                <option value="">Tất cả dạng</option>
                {QUESTION_TYPE_OPTIONS.filter((opt) =>
                  SUBJECT_REGISTRY[subjectId].supportedQuestionTypes.includes(opt.value),
                ).map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label} ({facetCounts?.byQuestionType[opt.value] ?? 0})
                  </option>
                ))}
              </select>
            </div>

            <div className="es-pr-facet-field">
              <label className="es-pr-facet-label" htmlFor={difficultySelectId}>
                Độ khó
              </label>
              <select
                id={difficultySelectId}
                className="es-pr-select"
                value={filters.difficulty}
                onChange={(e) =>
                  onChangeFilters((prev) => ({
                    ...prev,
                    difficulty: e.target.value as Difficulty | '',
                  }))
                }
              >
                <option value="">Tất cả mức độ</option>
                {DIFFICULTY_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label} ({facetCounts?.byDifficulty[opt.value] ?? 0})
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* IT3100 OOP Focus & Source Scope Filters */}
          {SUBJECT_REGISTRY[subjectId].capabilities.codeAnalysis ? (
            <>
              <div className="es-pr-filter-section">
                <span className="es-pr-facet-label">Lý thuyết &amp; Phân tích code Java</span>
                <div className="es-pr-filter-chips" role="group" aria-label="Lọc lý thuyết hoặc phân tích code">
                  <button
                    type="button"
                    className={`es-pr-filter-chip ${filters.contentFocus === '' ? 'is-active' : ''}`}
                    aria-pressed={filters.contentFocus === ''}
                    onClick={() => onChangeFilters((prev) => ({ ...prev, contentFocus: '' }))}
                  >
                    <span>Tất cả</span>
                  </button>
                  <button
                    type="button"
                    className={`es-pr-filter-chip ${filters.contentFocus === 'code' ? 'is-active' : ''}`}
                    aria-pressed={filters.contentFocus === 'code'}
                    onClick={() =>
                      onChangeFilters((prev) => ({
                        ...prev,
                        contentFocus: prev.contentFocus === 'code' ? '' : 'code',
                      }))
                    }
                  >
                    <span>Phân tích code Java</span>
                    <span className="es-pr-filter-chip-count">
                      {facetCounts?.withCode ?? 0}
                    </span>
                  </button>
                  <button
                    type="button"
                    className={`es-pr-filter-chip ${filters.contentFocus === 'theory' ? 'is-active' : ''}`}
                    aria-pressed={filters.contentFocus === 'theory'}
                    onClick={() =>
                      onChangeFilters((prev) => ({
                        ...prev,
                        contentFocus: prev.contentFocus === 'theory' ? '' : 'theory',
                      }))
                    }
                  >
                    <span>Lý thuyết</span>
                  </button>
                </div>
              </div>

              <div className="es-pr-filter-section">
                <span className="es-pr-facet-label">Nguồn trường (HUST vs Bổ sung)</span>
                <div className="es-pr-filter-chips" role="group" aria-label="Lọc nguồn trường">
                  <button
                    type="button"
                    className={`es-pr-filter-chip ${filters.institutionScope === '' ? 'is-active' : ''}`}
                    aria-pressed={filters.institutionScope === ''}
                    onClick={() => onChangeFilters((prev) => ({ ...prev, institutionScope: '' }))}
                  >
                    <span>Tất cả</span>
                  </button>
                  <button
                    type="button"
                    className={`es-pr-filter-chip ${filters.institutionScope === 'hust' ? 'is-active' : ''}`}
                    aria-pressed={filters.institutionScope === 'hust'}
                    onClick={() =>
                      onChangeFilters((prev) => ({
                        ...prev,
                        institutionScope: prev.institutionScope === 'hust' ? '' : 'hust',
                      }))
                    }
                  >
                    <span>Đề &amp; bài tập HUST</span>
                  </button>
                  <button
                    type="button"
                    className={`es-pr-filter-chip ${filters.institutionScope === 'external' ? 'is-active' : ''}`}
                    aria-pressed={filters.institutionScope === 'external'}
                    onClick={() =>
                      onChangeFilters((prev) => ({
                        ...prev,
                        institutionScope: prev.institutionScope === 'external' ? '' : 'external',
                      }))
                    }
                  >
                    <span>Đề bổ sung (trường ngoài)</span>
                  </button>
                </div>
              </div>
            </>
          ) : null}

          {/* Content Toggles */}
          {showFigureToggle || showFormulaToggle ? (
            <div className="es-pr-filter-section">
              <span className="es-pr-facet-label">Nội dung đính kèm</span>
              <div className="es-pr-filter-chips">
                {showFigureToggle ? (
                  <button
                    type="button"
                    className={`es-pr-filter-chip ${filters.hasFigureOnly ? 'is-active' : ''}`}
                    aria-pressed={filters.hasFigureOnly}
                    onClick={() =>
                      onChangeFilters((prev) => ({
                        ...prev,
                        hasFigureOnly: !prev.hasFigureOnly,
                      }))
                    }
                  >
                    <span>Có hình / sơ đồ</span>
                    <span className="es-pr-filter-chip-count">
                      {facetCounts?.withFigure ?? 0}
                    </span>
                  </button>
                ) : null}
                {showFormulaToggle ? (
                  <button
                    type="button"
                    className={`es-pr-filter-chip ${filters.hasFormulaOnly ? 'is-active' : ''}`}
                    aria-pressed={filters.hasFormulaOnly}
                    onClick={() =>
                      onChangeFilters((prev) => ({
                        ...prev,
                        hasFormulaOnly: !prev.hasFormulaOnly,
                      }))
                    }
                  >
                    <span>Có công thức toán</span>
                    <span className="es-pr-filter-chip-count">
                      {facetCounts?.withFormula ?? 0}
                    </span>
                  </button>
                ) : null}
              </div>
            </div>
          ) : null}

          {/* Option Shuffle Toggle */}
          <div className="es-pr-filter-section">
            <button
              type="button"
              role="switch"
              aria-checked={shuffleOptions}
              className="es-pr-switch-row"
              onClick={onToggleShuffle}
            >
              <span className="es-pr-switch-copy">
                <span className="es-pr-switch-title">Xáo thứ tự đáp án</span>
                <span className="es-pr-switch-desc">
                  Tự động bỏ qua các câu có phương án phụ thuộc thứ tự.
                </span>
              </span>
              <span className={`es-pr-switch-track ${shuffleOptions ? 'is-on' : ''}`} aria-hidden="true">
                <span className="es-pr-switch-thumb" />
              </span>
            </button>
          </div>

          <p className="es-pr-filter-summary">
            Khớp <strong>{filteredCount}</strong> / {totalBankCount} câu · Đã làm {attemptedCount}
          </p>
        </div>

        <div className="es-pr-drawer-footer">
          <button
            type="button"
            className="es-pr-btn es-pr-btn--ghost"
            onClick={onClearAll}
            disabled={activeFilterCount === 0 && !hasRoadmapDay}
          >
            Xóa toàn bộ bộ lọc
          </button>
          <button
            type="button"
            className="es-pr-btn es-pr-btn--primary"
            onClick={onClose}
          >
            Áp dụng ({filteredCount})
          </button>
        </div>
      </aside>
    </div>,
    document.body,
  );
}

interface QuestionInfoModalProps {
  open: boolean;
  question: Question | null;
  subjectId: SubjectId;
  chapterText?: string;
  topicText?: string;
  examsById: ReadonlyMap<string, OriginalExam>;
  materialsById: ReadonlyMap<string, MaterialRecord>;
  lessonsById: ReadonlyMap<string, Lesson>;
  returnTo: string;
  returnLabel: string;
  onOpenSource?: (ref: SourceReference) => void;
  onClose: () => void;
}

function QuestionInfoModal({
  open,
  question,
  subjectId,
  chapterText,
  topicText,
  examsById,
  materialsById,
  lessonsById,
  returnTo,
  returnLabel,
  onOpenSource,
  onClose,
}: QuestionInfoModalProps) {
  const titleId = useId();
  const closeBtnRef = useRef<HTMLButtonElement | null>(null);
  const prevFocusRef = useRef<HTMLElement | null>(null);
  const [copiedId, setCopiedId] = useState(false);

  useEffect(() => {
    if (!open) return undefined;
    setCopiedId(false);
    prevFocusRef.current =
      document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const releaseLock = acquireBodyScrollLock();
    const rafId = window.requestAnimationFrame(() => {
      closeBtnRef.current?.focus();
    });
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        e.stopPropagation();
        onClose();
      }
    };
    document.addEventListener('keydown', handleKey, true);
    return () => {
      window.cancelAnimationFrame(rafId);
      document.removeEventListener('keydown', handleKey, true);
      releaseLock();
      prevFocusRef.current?.focus?.();
    };
  }, [open, onClose]);

  if (!open || !question || typeof document === 'undefined') {
    return null;
  }

  const sourceLabel =
    SOURCE_TYPE_OPTIONS.find((item) => item.value === question.sourceType)?.label ??
    question.sourceType;
  const diffLabel =
    DIFFICULTY_OPTIONS.find((item) => item.value === question.difficulty)?.label ??
    question.difficulty;
  const uncertain =
    question.verificationStatus !== 'VERIFIED'
      ? UNCERTAIN_VERIFICATION_COPY[question.verificationStatus]
      : null;

  const seenRefs = new Set<string>();
  const sourceRefs: SourceReference[] = [];
  for (const ref of [...question.sourceRefs, question.answerProvenance.primarySource]) {
    if (!ref) continue;
    const key = `${ref.materialId}:${ref.pdfPage ?? ''}:${ref.printedPage ?? ''}:${ref.originalQuestionNumber ?? ''}`;
    if (!seenRefs.has(key)) {
      seenRefs.add(key);
      sourceRefs.push(ref);
    }
  }

  const notesText = question.answerProvenance.verificationNotes.trim();

  const handleCopyId = async () => {
    try {
      await navigator.clipboard.writeText(question.id);
      setCopiedId(true);
      window.setTimeout(() => setCopiedId(false), 1800);
    } catch {
      // Clipboard may be restricted in non-secure contexts.
    }
  };

  return createPortal(
    <div
      className="es-irm-backdrop"
      role="presentation"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        className="es-irm-dialog es-pr-info-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
      >
        <div className="es-irm-header">
          <div className="es-irm-title-wrap">
            <Info size={17} aria-hidden="true" />
            <h2 className="es-irm-title" id={titleId}>
              Nguồn và thông tin câu hỏi
            </h2>
          </div>
          <button
            ref={closeBtnRef}
            type="button"
            className="es-pr-btn es-pr-btn--ghost es-pr-btn--icon"
            aria-label="Đóng thông tin câu hỏi"
            onClick={onClose}
          >
            <X size={18} aria-hidden="true" />
          </button>
        </div>

        <div className="es-irm-body">
          <dl className="es-pr-info-list">
            {chapterText || topicText ? (
              <div className="es-pr-info-row">
                <dt>Chuyên mục</dt>
                <dd>
                  {chapterText}
                  {chapterText && topicText ? ' › ' : ''}
                  {topicText}
                </dd>
              </div>
            ) : null}

            <div className="es-pr-info-row">
              <dt>Phân loại nguồn</dt>
              <dd>{sourceLabel}</dd>
            </div>

            {question.originalExamRefs.length > 0 ? (
              <div className="es-pr-info-row">
                <dt>Xuất hiện trong đề</dt>
                <dd className="es-pr-info-stack">
                  {question.originalExamRefs.map((ref) => {
                    const exam = examsById.get(ref.examId);
                    const text = exam
                      ? `${exam.semester}${exam.examCode ? ` · Mã ${exam.examCode}` : ''} · Câu ${ref.questionNumber}`
                      : `${ref.examId} · Câu ${ref.questionNumber}`;
                    return <span key={`${ref.examId}-${ref.questionNumber}`}>{text}</span>;
                  })}
                </dd>
              </div>
            ) : null}

            <div className="es-pr-info-row">
              <dt>Độ tin cậy đáp án</dt>
              <dd className="es-pr-info-stack">
                <span>
                  <strong>{VERIFICATION_LABELS[question.verificationStatus]}</strong>
                  {' · '}
                  {ANSWER_BASIS_INFO_LABEL[question.answerProvenance.basis]}
                </span>
                {uncertain ? (
                  <span className="es-pr-info-muted">{uncertain.summary}</span>
                ) : null}
                {notesText ? (
                  <span className="es-pr-info-muted">
                    <MathText text={notesText} inline />
                  </span>
                ) : null}
              </dd>
            </div>

            {question.difficulty !== 'UNCLASSIFIED' ? (
              <div className="es-pr-info-row">
                <dt>Độ khó</dt>
                <dd>{diffLabel}</dd>
              </div>
            ) : null}

            {sourceRefs.length > 0 ? (
              <div className="es-pr-info-row">
                <dt>Học liệu tham chiếu</dt>
                <dd className="es-qc-chip-row">
                  {sourceRefs.map((ref, idx) => {
                    const mat = materialsById.get(ref.materialId);
                    const href = routes.subjectMaterial(subjectId, ref.materialId, {
                      page: ref.pdfPage,
                      returnTo,
                      returnLabel,
                    });
                    return (
                      <SourceLinkChip
                        key={`${ref.materialId}-${idx}`}
                        subjectId={subjectId}
                        materialId={ref.materialId}
                        title={mat?.displayTitle ?? ref.materialId}
                        page={ref.pdfPage}
                        printedPage={ref.printedPage}
                        questionNumber={ref.originalQuestionNumber}
                        section={ref.section}
                        returnTo={returnTo}
                        returnLabel={returnLabel}
                        to={href}
                        onClick={
                          onOpenSource
                            ? (e) => {
                                e.preventDefault();
                                onOpenSource(ref);
                              }
                            : undefined
                        }
                        size="sm"
                      />
                    );
                  })}
                </dd>
              </div>
            ) : null}

            {question.relatedLessonIds.length > 0 ? (
              <div className="es-pr-info-row">
                <dt>Bài học liên quan</dt>
                <dd className="es-qc-chip-row">
                  {question.relatedLessonIds.map((lessonId) => {
                    const lesson = lessonsById.get(lessonId);
                    const title = lesson
                      ? stripSubjectPrefix(lesson.title, subjectId)
                      : lessonId;
                    return (
                      <Link
                        key={lessonId}
                        className="es-qc-lesson-link"
                        to={routes.subjectLesson(subjectId, lessonId)}
                        onClick={onClose}
                      >
                        <BookOpen size={13} aria-hidden="true" />
                        <span>{title}</span>
                      </Link>
                    );
                  })}
                </dd>
              </div>
            ) : null}

            <div className="es-pr-info-row">
              <dt>Mã câu hỏi</dt>
              <dd className="es-pr-info-id-row">
                <code className="es-irm-code">{question.id}</code>
                <button
                  type="button"
                  className="es-pr-btn es-pr-btn--ghost es-pr-btn--sm"
                  onClick={() => void handleCopyId()}
                >
                  {copiedId ? (
                    <Check size={13} aria-hidden="true" />
                  ) : (
                    <Copy size={13} aria-hidden="true" />
                  )}
                  <span>{copiedId ? 'Đã chép' : 'Chép mã'}</span>
                </button>
              </dd>
            </div>
          </dl>
        </div>
      </div>
    </div>,
    document.body,
  );
}

export function PracticePage() {
  const { subjectId: rawSubjectId } = useParams<{ subjectId: string }>();
  const subjectId = parseSubjectId(rawSubjectId);
  const location = useLocation();
  const [searchParams, setSearchParams] = useSearchParams();
  const { pushToast, dataVersion, focusMode, toggleFocusMode, openShortcutsModal } =
    useApp();

  const { pack, loading: packLoading, error: packError, retry: retryPack } =
    useSubjectPack(subjectId);

  const scratchpadId = useId();
  const moreMenuRef = useRef<HTMLDivElement | null>(null);
  const moreTriggerRef = useRef<HTMLButtonElement | null>(null);

  // Per-subject Dexie records
  const [hydratedSubjectId, setHydratedSubjectId] = useState<SubjectId | null>(null);
  const [dbLoading, setDbLoading] = useState(false);
  const [progressByQ, setProgressByQ] = useState<Record<string, QuestionProgressRecord>>({});
  const [draftsByQ, setDraftsByQ] = useState<Record<string, QuestionDraftRecord>>({});
  const [mistakesByQ, setMistakesByQ] = useState<Record<string, MistakeRecord>>({});
  const [bookmarksByQ, setBookmarksByQ] = useState<Record<string, BookmarkRecord>>({});
  const [sessionStartedAt, setSessionStartedAt] = useState<number>(() => Date.now());

  // Filter & navigation state (reset on subjectId switch)
  const [filters, setFilters] = useState<PracticeFilterState>(DEFAULT_FILTERS);
  const [roadmapDay, setRoadmapDay] = useState<string | null>(null);
  const [activeQuestionId, setActiveQuestionId] = useState<string | null>(null);
  const [shuffleOptions, setShuffleOptions] = useState(false);
  const [sessionRestoreBanner, setSessionRestoreBanner] = useState(false);

  // Decoupled per-question interactive state (`REG-002`)
  const [gradeByQ, setGradeByQ] = useState<Record<string, QuestionGradeResult>>({});
  const [showSolutionByQ, setShowSolutionByQ] = useState<Record<string, boolean>>({});
  const [hintPanelModeByQ, setHintPanelModeByQ] = useState<
    Record<string, CollapsiblePanelMode>
  >({});
  const [explanationPanelModeByQ, setExplanationPanelModeByQ] = useState<
    Record<string, CollapsiblePanelMode>
  >({});
  const [scratchpadModeByQ, setScratchpadModeByQ] = useState<
    Record<string, CollapsiblePanelMode>
  >({});

  // Overlays & Menus
  const [filterDrawerOpen, setFilterDrawerOpen] = useState(false);
  const [moreMenuOpen, setMoreMenuOpen] = useState(false);
  const [infoModalOpen, setInfoModalOpen] = useState(false);
  const [jumpDrawerOpen, setJumpDrawerOpen] = useState(false);
  const [reportModalOpen, setReportModalOpen] = useState(false);
  const [confirmHint3Open, setConfirmHint3Open] = useState(false);

  // Stale async request guard (`REG-003`), URL sync refs & scratchpad debounce refs
  const dbRequestIdRef = useRef(0);
  const searchParamsSnapshotRef = useRef(searchParams.toString());
  searchParamsSnapshotRef.current = searchParams.toString();
  const prevUrlSearchRef = useRef(searchParams.toString());
  const pendingUrlSearchesRef = useRef<Set<string>>(new Set());

  const [savingSelfCheck, setSavingSelfCheck] = useState(false);
  const [textDraftSavedState, setTextDraftSavedState] = useState<'idle' | 'saving' | 'saved'>('idle');

  const pendingScratchpadRef = useRef<{
    draft: QuestionDraftRecord;
    timerId: number;
  } | null>(null);

  const pendingTextDraftRef = useRef<{
    draft: QuestionDraftRecord;
    timerId: number;
  } | null>(null);

  const flushPendingScratchpad = useCallback(() => {
    const pending = pendingScratchpadRef.current;
    if (!pending) return;
    window.clearTimeout(pending.timerId);
    pendingScratchpadRef.current = null;
    void db.questionDrafts.put(pending.draft).catch(() => undefined);
  }, []);

  const flushPendingTextDraft = useCallback(() => {
    const pending = pendingTextDraftRef.current;
    if (!pending) return;
    window.clearTimeout(pending.timerId);
    pendingTextDraftRef.current = null;
    void db.questionDrafts
      .put(pending.draft)
      .then(() => setTextDraftSavedState('saved'))
      .catch(() => undefined);
  }, []);

  // Flush scratchpad & text drafts on unmount
  useEffect(() => {
    return () => {
      flushPendingScratchpad();
      flushPendingTextDraft();
    };
  }, [flushPendingScratchpad, flushPendingTextDraft]);

  // Synchronous reset whenever `subjectId` changes — prevents cross-subject leakage
  useEffect(() => {
    flushPendingScratchpad();
    flushPendingTextDraft();
    setTextDraftSavedState('idle');
    setSavingSelfCheck(false);
    pendingUrlSearchesRef.current.clear();
    prevUrlSearchRef.current = searchParamsSnapshotRef.current;
    setHydratedSubjectId(null);
    setProgressByQ({});
    setDraftsByQ({});
    setMistakesByQ({});
    setBookmarksByQ({});
    setFilters(DEFAULT_FILTERS);
    setRoadmapDay(null);
    setActiveQuestionId(null);
    setFilterDrawerOpen(false);
    setMoreMenuOpen(false);
    setInfoModalOpen(false);
    setShuffleOptions(false);
    setSessionRestoreBanner(false);
    setGradeByQ({});
    setShowSolutionByQ({});
    setHintPanelModeByQ({});
    setExplanationPanelModeByQ({});
    setScratchpadModeByQ({});
    setJumpDrawerOpen(false);
    setReportModalOpen(false);
    setConfirmHint3Open(false);
    setSessionStartedAt(Date.now());
  }, [subjectId, flushPendingScratchpad, flushPendingTextDraft]);

  // Lookup maps scoped to current loaded subject pack
  const packLookups = useMemo(() => {
    const chaptersById = new Map<string, { code?: string; title: string }>();
    const topicsById = new Map<string, { chapterId: string; title: string }>();
    const materialsById = new Map<string, MaterialRecord>();
    const lessonsById = new Map<string, Lesson>();
    const examsById = new Map<string, OriginalExam>();
    const contextsById = new Map<string, SharedContext>();
    const questionsById = new Map<string, Question>();
    const semestersSet = new Set<string>();

    if (!pack || !subjectId || pack.manifest.subjectId !== subjectId) {
      return {
        chaptersById,
        topicsById,
        materialsById,
        lessonsById,
        examsById,
        contextsById,
        questionsById,
        questionIdSet: new Set<string>(),
        semesters: [] as string[],
      };
    }

    for (const ch of pack.chapters) {
      chaptersById.set(ch.id, { code: ch.code, title: ch.title });
      for (const tp of ch.topics) {
        topicsById.set(tp.id, { chapterId: ch.id, title: tp.title });
      }
    }
    for (const m of pack.materials) {
      materialsById.set(m.materialId, m);
    }
    for (const l of pack.lessons) {
      lessonsById.set(l.id, l);
    }
    for (const ex of pack.exams) {
      examsById.set(ex.id, ex);
      if (ex.semester) semestersSet.add(ex.semester);
    }
    for (const ctx of pack.contexts) {
      contextsById.set(ctx.id, ctx);
    }
    const questionIdSet = new Set<string>();
    for (const q of pack.questions) {
      questionsById.set(q.id, q);
      questionIdSet.add(q.id);
    }

    const semesters = Array.from(semestersSet).sort(compareSemestersDesc);

    return {
      chaptersById,
      topicsById,
      materialsById,
      lessonsById,
      examsById,
      contextsById,
      questionsById,
      questionIdSet,
      semesters,
    };
  }, [pack, subjectId]);

  // Hydrate Dexie state + restore active session once subject pack is ready
  useEffect(() => {
    if (!subjectId || !pack || pack.manifest.subjectId !== subjectId) {
      return undefined;
    }

    dbRequestIdRef.current += 1;
    const reqId = dbRequestIdRef.current;
    let cancelled = false;
    setDbLoading(true);

    const loadAll = async () => {
      const [progressRows, draftRows, mistakeRows, bookmarkRows, sessionRow] =
        await Promise.all([
          db.questionProgress.where('subjectId').equals(subjectId).toArray(),
          db.questionDrafts.where('subjectId').equals(subjectId).toArray(),
          db.mistakes.where('subjectId').equals(subjectId).toArray(),
          db.bookmarks.where('subjectId').equals(subjectId).toArray(),
          db.practiceSessions.get(makeActiveSessionId(subjectId)),
        ]);

      if (cancelled || dbRequestIdRef.current !== reqId) return;

      const nextProg: Record<string, QuestionProgressRecord> = {};
      for (const row of progressRows) {
        if (row.subjectId === subjectId) nextProg[row.questionId] = row;
      }

      const nextDrafts: Record<string, QuestionDraftRecord> = {};
      const nextGrades: Record<string, QuestionGradeResult> = {};
      const nextHintModes: Record<string, CollapsiblePanelMode> = {};

      for (const row of draftRows) {
        if (row.subjectId !== subjectId) continue;
        nextDrafts[row.questionId] = row;
        const q = packLookups.questionsById.get(row.questionId);
        if (q && row.lastVerdict && row.selectedOptionIds.length > 0) {
          const staleness = detectAnswerContractStaleness(q, row);
          if (!staleness.isStale) {
            nextGrades[row.questionId] = gradeQuestion(q, row.selectedOptionIds);
          }
        }
        if (row.revealedHintLevel > 0) {
          nextHintModes[row.questionId] = 'collapsed';
        }
      }

      const nextMistakes: Record<string, MistakeRecord> = {};
      for (const row of mistakeRows) {
        if (row.subjectId === subjectId) nextMistakes[row.questionId] = row;
      }

      const nextBookmarks: Record<string, BookmarkRecord> = {};
      for (const row of bookmarkRows) {
        if (row.subjectId === subjectId) nextBookmarks[row.questionId] = row;
      }

      const urlParams = new URLSearchParams(searchParamsSnapshotRef.current);
      const parsed = parseUrlParams(
        urlParams,
        packLookups.questionIdSet,
        subjectId,
        packLookups.questionsById,
      );

      let initialFilters = DEFAULT_FILTERS;
      let initialActiveId: string | null = null;
      let initialRoadmapDay: string | null = null;
      let restored = false;

      if (parsed.hasExplicitParams) {
        initialFilters = parsed.filters;
        initialActiveId = parsed.targetQuestionId;
        initialRoadmapDay = parsed.roadmapDay;
      } else if (sessionRow && sessionRow.subjectId === subjectId) {
        const restoredFilters = restoreFiltersFromRecord(sessionRow.filters);
        const hasMeaningfulRestore =
          countActiveFilters(restoredFilters) > 0 ||
          Boolean(
            sessionRow.activeQuestionId &&
              packLookups.questionIdSet.has(sessionRow.activeQuestionId) &&
              sessionRow.activeQuestionId !== pack.questions[0]?.id,
          );
        initialFilters = restoredFilters;
        initialActiveId = sessionRow.activeQuestionId;
        setSessionStartedAt(sessionRow.startedAt);
        if (hasMeaningfulRestore) {
          restored = true;
        }
      }

      setProgressByQ(nextProg);
      setDraftsByQ(nextDrafts);
      setMistakesByQ(nextMistakes);
      setBookmarksByQ(nextBookmarks);
      setGradeByQ(nextGrades);
      setHintPanelModeByQ(nextHintModes);
      setFilters(initialFilters);
      setRoadmapDay(initialRoadmapDay);
      setActiveQuestionId(initialActiveId);
      setSessionRestoreBanner(restored);
      prevUrlSearchRef.current = searchParamsSnapshotRef.current;
      pendingUrlSearchesRef.current.clear();
      setHydratedSubjectId(subjectId);
      setDbLoading(false);
    };

    void loadAll().catch((err: unknown) => {
      if (cancelled || dbRequestIdRef.current !== reqId) return;
      const detail = err instanceof Error ? err.message : String(err);
      pushToast({
        tone: 'error',
        title: 'Không thể đọc dữ liệu luyện tập cục bộ',
        description: detail,
      });
      setHydratedSubjectId(subjectId);
      setDbLoading(false);
    });

    return () => {
      cancelled = true;
    };
  }, [subjectId, pack, dataVersion, packLookups.questionIdSet, packLookups.questionsById, pushToast]);

  const isHydrated = Boolean(
    subjectId && pack && pack.manifest.subjectId === subjectId && hydratedSubjectId === subjectId,
  );

  // Build filter context & compute filtered questions + cross-filtered facet counts
  const filterContext = useMemo(
    () =>
      createPracticeFilterContext({
        subjectId: subjectId ?? undefined,
        progressRecords: Object.values(progressByQ),
        bookmarks: Object.values(bookmarksByQ),
        mistakes: Object.values(mistakesByQ),
        exams: pack?.exams,
        contexts: pack?.contexts,
      }),
    [subjectId, progressByQ, bookmarksByQ, mistakesByQ, pack?.exams, pack?.contexts],
  );

  const engineCriteria = useMemo<PracticeFilterCriteria>(
    () => (subjectId ? toEngineCriteria(subjectId, filters) : {}),
    [subjectId, filters],
  );

  const filteredQuestions = useMemo<Question[]>(() => {
    if (!pack || !subjectId || pack.manifest.subjectId !== subjectId) return [];
    let list = filterPracticeQuestions(pack.questions, engineCriteria, filterContext);
    if (filters.contentFocus === 'theory') {
      list = list.filter((q) => !questionHasCode(q, filterContext));
    }
    if (filters.institutionScope === 'hust') {
      list = list.filter((q) => !isExternalUniversityQuestion(q, packLookups.examsById));
    } else if (filters.institutionScope === 'external') {
      list = list.filter((q) => isExternalUniversityQuestion(q, packLookups.examsById));
    }
    return list;
  }, [
    pack,
    subjectId,
    engineCriteria,
    filterContext,
    filters.contentFocus,
    filters.institutionScope,
    packLookups.examsById,
  ]);

  const facetCounts = useMemo(() => {
    if (!pack || !subjectId || pack.manifest.subjectId !== subjectId) {
      return null;
    }
    return computePracticeFacetCounts(pack.questions, engineCriteria, filterContext);
  }, [pack, subjectId, engineCriteria, filterContext]);

  // Keep activeQuestionId valid within filteredQuestions
  useEffect(() => {
    if (!isHydrated) return;
    if (filteredQuestions.length === 0) {
      if (activeQuestionId !== null) setActiveQuestionId(null);
      return;
    }
    const exists =
      activeQuestionId !== null &&
      filteredQuestions.some((q) => q.id === activeQuestionId);
    if (!exists) {
      const first = filteredQuestions[0];
      if (first) setActiveQuestionId(first.id);
    }
  }, [isHydrated, filteredQuestions, activeQuestionId]);

  // Sync URL query params cleanly (`replace: true`) without redirect loops
  useEffect(() => {
    if (!isHydrated) return;
    const nextParams = serializeToSearchParams(filters, activeQuestionId, roadmapDay);
    const nextStr = nextParams.toString();
    if (nextStr !== searchParamsSnapshotRef.current) {
      pendingUrlSearchesRef.current.add(nextStr);
      if (pendingUrlSearchesRef.current.size > 16) {
        pendingUrlSearchesRef.current.clear();
        pendingUrlSearchesRef.current.add(nextStr);
      }
      setSearchParams(nextParams, { replace: true });
    }
  }, [isHydrated, filters, activeQuestionId, roadmapDay, setSearchParams]);

  // Honor external in-subject deep-link navigation (e.g. clicking ?mode=mistakes on same subject)
  const currentSearchStr = searchParams.toString();
  useEffect(() => {
    if (!isHydrated || !subjectId) return;
    if (currentSearchStr === prevUrlSearchRef.current) return;
    prevUrlSearchRef.current = currentSearchStr;
    if (pendingUrlSearchesRef.current.has(currentSearchStr)) {
      pendingUrlSearchesRef.current.delete(currentSearchStr);
      return;
    }
    pendingUrlSearchesRef.current.clear();
    const parsed = parseUrlParams(
      new URLSearchParams(currentSearchStr),
      packLookups.questionIdSet,
      subjectId,
      packLookups.questionsById,
    );
    setFilters(parsed.filters);
    setRoadmapDay(parsed.roadmapDay);
    setActiveQuestionId(parsed.targetQuestionId);
  }, [isHydrated, subjectId, currentSearchStr, packLookups.questionIdSet, packLookups.questionsById]);

  // Persist active practice session in Dexie (debounced slightly)
  useEffect(() => {
    if (!isHydrated || !subjectId) return undefined;
    const timer = window.setTimeout(() => {
      const scopeParts: string[] = [];
      if (roadmapDay) {
        scopeParts.push(`Lộ trình Ngày ${roadmapDay}`);
      }
      if (filters.chapterId) {
        const ch = packLookups.chaptersById.get(filters.chapterId);
        if (ch) scopeParts.push(ch.title);
      }
      if (filters.progressFilter === 'IN_MISTAKES') {
        scopeParts.push('Sổ tay lỗi sai');
      } else if (filters.progressFilter === 'BOOKMARKED') {
        scopeParts.push('Đã đánh dấu');
      } else if (filters.examId) {
        const ex = packLookups.examsById.get(filters.examId);
        if (ex) scopeParts.push(ex.title);
      }

      const record: PracticeSessionRecord = {
        sessionId: makeActiveSessionId(subjectId),
        subjectId,
        activeQuestionId,
        questionIds: filteredQuestions.map((q) => q.id),
        filters: {
          ...filters,
          verificationStatus: filters.verificationStatus || 'ALL',
        },
        scopeLabel: scopeParts.length > 0 ? scopeParts.join(' · ').slice(0, 200) : null,
        startedAt: sessionStartedAt,
        updatedAt: Date.now(),
      };
      void db.practiceSessions.put(record).catch(() => undefined);
    }, 220);

    return () => {
      window.clearTimeout(timer);
    };
  }, [
    isHydrated,
    subjectId,
    activeQuestionId,
    filteredQuestions,
    filters,
    roadmapDay,
    sessionStartedAt,
    packLookups.chaptersById,
    packLookups.examsById,
  ]);

  const activeIndex = useMemo(() => {
    if (!activeQuestionId) return -1;
    return filteredQuestions.findIndex((q) => q.id === activeQuestionId);
  }, [filteredQuestions, activeQuestionId]);

  const activeQuestion: Question | null =
    activeIndex >= 0 ? (filteredQuestions[activeIndex] ?? null) : null;

  const activeSharedContext: SharedContext | null = useMemo(() => {
    if (!activeQuestion?.sharedContextId) return null;
    return packLookups.contextsById.get(activeQuestion.sharedContextId) ?? null;
  }, [activeQuestion, packLookups.contextsById]);

  const activeDraft: QuestionDraftRecord | undefined = activeQuestion
    ? draftsByQ[activeQuestion.id]
    : undefined;

  const activeGrade: QuestionGradeResult | null = activeQuestion
    ? (gradeByQ[activeQuestion.id] ?? null)
    : null;

  const activeShowSolution = activeQuestion
    ? Boolean(showSolutionByQ[activeQuestion.id])
    : false;

  const activeIsBookmarked = activeQuestion
    ? Boolean(bookmarksByQ[activeQuestion.id])
    : false;

  const { options: activeRenderedOptions, isShuffled: activeOptionsShuffled } = useMemo(() => {
    if (!activeQuestion || !subjectId) {
      return { options: [] as readonly QuestionOption[], isShuffled: false };
    }
    return getOrderedOptionsForQuestion(subjectId, activeQuestion, shuffleOptions);
  }, [activeQuestion, subjectId, shuffleOptions]);

  const activeDisplayLetterById = useMemo(() => {
    const map = new Map<string, string>();
    activeRenderedOptions.forEach((opt, idx) => {
      map.set(opt.id, getDisplayOptionLetter(idx));
    });
    return map;
  }, [activeRenderedOptions]);

  const activeHintsSorted = useMemo(() => {
    if (!activeQuestion) return [];
    return [...activeQuestion.hints].sort((a, b) => a.level - b.level);
  }, [activeQuestion]);

  const revealedHintLevel: HintLevel = activeDraft?.revealedHintLevel ?? 0;
  const revealedHints = useMemo(
    () => activeHintsSorted.filter((h) => h.level <= revealedHintLevel),
    [activeHintsSorted, revealedHintLevel],
  );
  const nextHint = useMemo(
    () => activeHintsSorted.find((h) => h.level > revealedHintLevel) ?? null,
    [activeHintsSorted, revealedHintLevel],
  );

  const activeHintPanelMode: CollapsiblePanelMode = activeQuestion
    ? (hintPanelModeByQ[activeQuestion.id] ??
      (revealedHints.length > 0 ? 'expanded' : 'closed'))
    : 'closed';

  const activeExplPanelMode: CollapsiblePanelMode = activeQuestion
    ? (explanationPanelModeByQ[activeQuestion.id] ?? 'expanded')
    : 'expanded';

  const activeScratchpadMode: CollapsiblePanelMode = activeQuestion
    ? (scratchpadModeByQ[activeQuestion.id] ?? 'closed')
    : 'closed';

  // Detect stale answer contract (`REG-013`)
  const activeStaleness = useMemo(() => {
    if (!activeQuestion || !activeDraft) return null;
    const res = detectAnswerContractStaleness(activeQuestion, activeDraft);
    return res.isStale ? res : null;
  }, [activeQuestion, activeDraft]);

  // Previous check notice when selection changed after checking (`REG-008`)
  const previousCheckNote = useMemo(() => {
    if (!activeDraft?.previousCheck || activeGrade || activeShowSolution) return null;
    const prev = activeDraft.previousCheck;
    const letters = prev.selectedOptionIds
      .map((id) => activeDisplayLetterById.get(id) ?? id)
      .join(', ');
    const verdictLabel = VERDICT_SHORT_LABEL[prev.verdict];
    return `Bạn đã thay đổi lựa chọn — lần kiểm tra trước: ${verdictLabel}${letters ? ` (${letters})` : ''}. Nhấn "Kiểm tra đáp án" để chấm lại.`;
  }, [activeDraft?.previousCheck, activeGrade, activeShowSolution, activeDisplayLetterById]);

  // Topics dropdown options scoped to selected chapter
  const availableTopics = useMemo(() => {
    if (!pack || !subjectId || pack.manifest.subjectId !== subjectId) return [];
    if (filters.chapterId) {
      const ch = pack.chapters.find((c) => c.id === filters.chapterId);
      return ch ? ch.topics : [];
    }
    return pack.chapters.flatMap((c) => c.topics);
  }, [pack, subjectId, filters.chapterId]);

  // Queue mini summary stats
  const queueStats = useMemo(() => {
    let attempted = 0;
    let verifiedCorrect = 0;
    let verifiedWrong = 0;
    for (const q of filteredQuestions) {
      const prog = progressByQ[q.id];
      if (!prog || prog.attemptCount === 0) continue;
      attempted += 1;
      if (prog.lastVerdict === 'correct') verifiedCorrect += 1;
      else if (prog.lastVerdict === 'incorrect') verifiedWrong += 1;
    }
    return {
      total: filteredQuestions.length,
      attempted,
      verifiedCorrect,
      verifiedWrong,
    };
  }, [filteredQuestions, progressByQ]);

  const activeFilterCount = useMemo(() => countActiveFilters(filters), [filters]);
  const isWideQuestion = useMemo(
    () => isWideReadingQuestion(activeQuestion, activeSharedContext),
    [activeQuestion, activeSharedContext],
  );

  // Close overflow menu on outside pointer press or Escape / arrow keys
  useEffect(() => {
    if (!moreMenuOpen) return undefined;
    const handlePointerDown = (e: MouseEvent) => {
      if (moreMenuRef.current && !moreMenuRef.current.contains(e.target as Node)) {
        setMoreMenuOpen(false);
      }
    };
    const handleMenuKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        e.stopPropagation();
        setMoreMenuOpen(false);
        moreTriggerRef.current?.focus();
        return;
      }
      if (
        (e.key === 'ArrowDown' || e.key === 'ArrowUp' || e.key === 'Home' || e.key === 'End') &&
        moreMenuRef.current
      ) {
        const items = Array.from(
          moreMenuRef.current.querySelectorAll<HTMLButtonElement>(
            '[role="menuitem"]:not([disabled]), [role="menuitemcheckbox"]:not([disabled])',
          ),
        );
        if (items.length === 0) return;
        e.preventDefault();
        const cur = items.indexOf(document.activeElement as HTMLButtonElement);
        let nextIdx = 0;
        if (e.key === 'ArrowDown') nextIdx = cur >= 0 ? (cur + 1) % items.length : 0;
        else if (e.key === 'ArrowUp')
          nextIdx = cur >= 0 ? (cur - 1 + items.length) % items.length : items.length - 1;
        else if (e.key === 'End') nextIdx = items.length - 1;
        items[nextIdx]?.focus();
      }
    };
    document.addEventListener('mousedown', handlePointerDown);
    document.addEventListener('keydown', handleMenuKey, true);
    return () => {
      document.removeEventListener('mousedown', handlePointerDown);
      document.removeEventListener('keydown', handleMenuKey, true);
    };
  }, [moreMenuOpen]);

  const handleToggleScratchpad = useCallback(() => {
    if (!activeQuestion) return;
    const qId = activeQuestion.id;
    setScratchpadModeByQ((prev) => ({
      ...prev,
      [qId]: (prev[qId] ?? 'closed') === 'closed' ? 'expanded' : 'closed',
    }));
  }, [activeQuestion]);

  const stageTopRef = useRef<HTMLDivElement | null>(null);
  const checkingAnswerRef = useRef(false);

  // ---- Navigation & Filter Actions ----
  const handleSelectQuestion = useCallback(
    (questionId: string) => {
      flushPendingScratchpad();
      flushPendingTextDraft();
      setTextDraftSavedState('idle');
      setSessionRestoreBanner(false);
      setActiveQuestionId(questionId);
      if (typeof window !== 'undefined' && stageTopRef.current) {
        const rect = stageTopRef.current.getBoundingClientRect();
        if (rect.top < 0) {
          stageTopRef.current.scrollIntoView({ behavior: 'auto', block: 'start' });
        }
      }
    },
    [flushPendingScratchpad, flushPendingTextDraft],
  );

  const handlePrev = useCallback(() => {
    if (activeIndex <= 0) return;
    const prevQ = filteredQuestions[activeIndex - 1];
    if (prevQ) handleSelectQuestion(prevQ.id);
  }, [activeIndex, filteredQuestions, handleSelectQuestion]);

  const handleNext = useCallback(() => {
    if (activeIndex < 0 || activeIndex >= filteredQuestions.length - 1) return;
    const nextQ = filteredQuestions[activeIndex + 1];
    if (nextQ) handleSelectQuestion(nextQ.id);
  }, [activeIndex, filteredQuestions, handleSelectQuestion]);

  const handleClearFilters = useCallback(() => {
    setFilters(DEFAULT_FILTERS);
    setRoadmapDay(null);
  }, []);

  const handleDismissRoadmapScope = useCallback(() => {
    setRoadmapDay(null);
  }, []);

  const handleResetSession = useCallback(() => {
    if (!subjectId) return;
    setFilters(DEFAULT_FILTERS);
    setRoadmapDay(null);
    const firstId = pack?.questions[0]?.id ?? null;
    setActiveQuestionId(firstId);
    setSessionRestoreBanner(false);
    setSessionStartedAt(Date.now());
    void db.practiceSessions.delete(makeActiveSessionId(subjectId)).catch(() => undefined);
    pushToast({ tone: 'info', title: 'Đã bắt đầu phiên luyện tập mới' });
  }, [subjectId, pack?.questions, pushToast]);

  // ---- Selection Change with Immediate Draft Persistence + REG-008 ----
  const handleChangeSelection = useCallback(
    (nextOptionIds: string[]) => {
      if (!subjectId || !activeQuestion) return;
      const now = Date.now();
      const qId = activeQuestion.id;
      const existing = draftsByQ[qId] ?? createEmptyDraft(subjectId, activeQuestion, now);
      const isSameSelection =
        existing.selectedOptionIds.length === nextOptionIds.length &&
        existing.selectedOptionIds.every((id) => nextOptionIds.includes(id));
      if (isSameSelection) return;

      const currentGrade = gradeByQ[qId];

      const archivedLegacy =
        existing.answerContractVersion !== activeQuestion.answerContractVersion &&
        existing.selectedOptionIds.length > 0
          ? [
              ...(existing.legacyAnswers ?? []),
              {
                previousContractVersion: existing.answerContractVersion,
                selectedOptionIds: existing.selectedOptionIds,
                lastVerdict: existing.lastVerdict,
                archivedAt: now,
              },
            ]
          : existing.legacyAnswers;

      let nextPreviousCheck = existing.previousCheck;
      if (currentGrade && currentGrade.verdict !== 'unanswered') {
        nextPreviousCheck = {
          selectedOptionIds: existing.selectedOptionIds,
          verdict: currentGrade.verdict,
          message: currentGrade.messageVi,
          checkedAt: existing.updatedAt,
        };
      } else if (existing.lastVerdict) {
        nextPreviousCheck = {
          selectedOptionIds: existing.selectedOptionIds,
          verdict: existing.lastVerdict,
          message: existing.lastVerdictMessage ?? '',
          checkedAt: existing.updatedAt,
        };
      }

      const updatedDraft: QuestionDraftRecord = {
        ...existing,
        selectedOptionIds: nextOptionIds,
        lastVerdict: undefined,
        lastVerdictMessage: undefined,
        previousCheck: nextPreviousCheck,
        answerContractVersion: activeQuestion.answerContractVersion,
        contentVersion: activeQuestion.contentVersion,
        ...(archivedLegacy ? { legacyAnswers: archivedLegacy } : {}),
        updatedAt: now,
      };

      setDraftsByQ((prev) => ({ ...prev, [qId]: updatedDraft }));
      if (currentGrade) {
        setGradeByQ((prev) => {
          const copy = { ...prev };
          delete copy[qId];
          return copy;
        });
      }
      if (showSolutionByQ[qId]) {
        setShowSolutionByQ((prev) => ({ ...prev, [qId]: false }));
      }

      void db.questionDrafts.put(updatedDraft).catch(() => undefined);
    },
    [subjectId, activeQuestion, draftsByQ, gradeByQ, showSolutionByQ],
  );

  // ---- Text/Code Answer Change with >= 1s Debounced Draft Persistence ----
  const handleChangeTextAnswer = useCallback(
    (nextText: string) => {
      if (!subjectId || !activeQuestion) return;
      const now = Date.now();
      const qId = activeQuestion.id;
      const existing = draftsByQ[qId] ?? createEmptyDraft(subjectId, activeQuestion, now);
      if ((existing.textAnswer ?? '') === nextText) return;

      const updatedDraft: QuestionDraftRecord = {
        ...existing,
        textAnswer: nextText,
        lastVerdict:
          activeQuestion.questionType === 'short_answer' ? undefined : existing.lastVerdict,
        lastVerdictMessage:
          activeQuestion.questionType === 'short_answer'
            ? undefined
            : existing.lastVerdictMessage,
        answerContractVersion: activeQuestion.answerContractVersion,
        contentVersion: activeQuestion.contentVersion,
        updatedAt: now,
      };

      setDraftsByQ((prev) => ({ ...prev, [qId]: updatedDraft }));
      setTextDraftSavedState('saving');

      if (activeQuestion.questionType === 'short_answer' && gradeByQ[qId]) {
        setGradeByQ((prev) => {
          const copy = { ...prev };
          delete copy[qId];
          return copy;
        });
      }

      if (pendingTextDraftRef.current) {
        window.clearTimeout(pendingTextDraftRef.current.timerId);
      }
      const timerId = window.setTimeout(() => {
        pendingTextDraftRef.current = null;
        void db.questionDrafts
          .put(updatedDraft)
          .then(() => setTextDraftSavedState('saved'))
          .catch(() => undefined);
      }, TEXT_DRAFT_DEBOUNCE_MS);
      pendingTextDraftRef.current = { draft: updatedDraft, timerId };
    },
    [subjectId, activeQuestion, draftsByQ, gradeByQ],
  );

  // ---- Save Written/Code Self-Check Rubric Evaluation ----
  const handleSaveSelfCheck = useCallback(
    async (outcome: SelfCheckOutcome, rubricIds: string[]) => {
      if (!subjectId || !activeQuestion) return;
      flushPendingTextDraft();
      setSavingSelfCheck(true);
      try {
        const textAnswer = draftsByQ[activeQuestion.id]?.textAnswer ?? '';
        const { progress, draft } = await savePostExamSelfCheck({
          subjectId,
          questionId: activeQuestion.id,
          textAnswer,
          selfCheckOutcome: outcome,
          selfCheckRubricIds: rubricIds,
          verificationStatus: activeQuestion.verificationStatus,
          answerContractVersion: activeQuestion.answerContractVersion,
          contentVersion: activeQuestion.contentVersion,
        });
        setDraftsByQ((prev) => ({ ...prev, [activeQuestion.id]: draft }));
        setProgressByQ((prev) => ({ ...prev, [activeQuestion.id]: progress }));
        setTextDraftSavedState('saved');
        pushToast({
          tone: 'success',
          title: 'Đã lưu kết quả tự đối chiếu barem',
          description: 'Kết quả tự chấm được tách riêng khỏi điểm trắc nghiệm tự động.',
        });
      } catch (err) {
        const detail = err instanceof Error ? err.message : String(err);
        pushToast({
          tone: 'error',
          title: 'Không thể lưu kết quả tự chấm',
          description: detail,
        });
      } finally {
        setSavingSelfCheck(false);
      }
    },
    [subjectId, activeQuestion, draftsByQ, flushPendingTextDraft, pushToast],
  );

  // ---- Check Answer + Progress + Honest Mistake Logging ----
  const handleCheckAnswer = useCallback(async () => {
    if (!subjectId || !activeQuestion) return;
    flushPendingTextDraft();
    const q = activeQuestion;

    if (q.questionType === 'written_code') {
      setShowSolutionByQ((prev) => ({ ...prev, [q.id]: true }));
      setExplanationPanelModeByQ((prev) => ({ ...prev, [q.id]: 'expanded' }));
      return;
    }

    // Prevent duplicate submission / double mistake logging when already graded or in-flight (UX-003)
    if (gradeByQ[q.id] || checkingAnswerRef.current) {
      return;
    }

    const draft = draftsByQ[q.id];
    const selectedIds = draft?.selectedOptionIds ?? [];
    const textAnswer = draft?.textAnswer ?? '';

    if (q.questionType === 'short_answer') {
      if (textAnswer.trim().length === 0) {
        pushToast({
          id: 'es-practice-empty-answer',
          tone: 'warning',
          title: 'Chưa nhập đáp án',
          description: 'Hãy nhập câu trả lời ngắn trước khi kiểm tra.',
        });
        return;
      }
    } else if (selectedIds.length === 0) {
      pushToast({
        id: 'es-practice-empty-answer',
        tone: 'warning',
        title: 'Chưa chọn đáp án',
        description: 'Hãy chọn ít nhất một phương án trước khi kiểm tra.',
      });
      return;
    }

    checkingAnswerRef.current = true;
    const result =
      q.questionType === 'short_answer'
        ? gradeQuestion(q, { selectedOptionIds: [], textAnswer })
        : gradeQuestion(q, selectedIds);
    const now = Date.now();
    const persistedVerdict: QuestionCheckVerdict | undefined =
      result.verdict === 'unanswered' ? undefined : result.verdict;

    const existingDraft = draftsByQ[q.id] ?? createEmptyDraft(subjectId, q, now);
    const nextDraft: QuestionDraftRecord = {
      ...existingDraft,
      selectedOptionIds: result.selectedOptionIds,
      ...(q.questionType === 'short_answer' ? { textAnswer } : {}),
      lastVerdict: persistedVerdict,
      lastVerdictMessage: result.messageVi,
      previousCheck: undefined,
      answerContractVersion: q.answerContractVersion,
      contentVersion: q.contentVersion,
      updatedAt: now,
    };

    const existingProg = progressByQ[q.id];
    const nextProg: QuestionProgressRecord = {
      id: makeScopedId(subjectId, q.id),
      subjectId,
      questionId: q.id,
      attemptCount: (existingProg?.attemptCount ?? 0) + 1,
      correctCount:
        (existingProg?.correctCount ?? 0) + (result.isOfficialPointAwarded ? 1 : 0),
      wrongCount:
        (existingProg?.wrongCount ?? 0) + (result.shouldRecordMistake ? 1 : 0),
      lastSelectedOptionIds: result.selectedOptionIds,
      ...(q.questionType === 'short_answer' ? { lastTextAnswer: textAnswer } : {}),
      lastVerdict: persistedVerdict,
      lastVerificationStatus: q.verificationStatus,
      answerContractVersion: q.answerContractVersion,
      contentVersion: q.contentVersion,
      firstAttemptAt: existingProg?.firstAttemptAt ?? now,
      lastAttemptAt: now,
      updatedAt: now,
    };

    // Prepare honest mistake record update (STRICTLY only VERIFIED mistakes are logged)
    let nextMistake: MistakeRecord | null = null;
    const existingMistake = mistakesByQ[q.id];

    if (result.shouldRecordMistake) {
      const attemptKey = `practice:${subjectId}:${q.id}:${now}`;
      const prevHistory = existingMistake?.history ?? [];
      const alreadyLogged = prevHistory.some((h) => h.attemptKey === attemptKey);
      const nextHistory = alreadyLogged
        ? prevHistory
        : [
            ...prevHistory,
            {
              attemptKey,
              context: 'practice' as const,
              selectedOptionIds: result.selectedOptionIds,
              timestamp: now,
            },
          ].slice(-MAX_MISTAKE_HISTORY);

      nextMistake = {
        id: makeScopedId(subjectId, q.id),
        subjectId,
        questionId: q.id,
        chapterId: q.chapterId,
        topicId: q.topicId,
        wrongCount: (existingMistake?.wrongCount ?? 0) + (alreadyLogged ? 0 : 1),
        lastWrongAt: now,
        lastSelectedOptionIds: result.selectedOptionIds,
        history: nextHistory,
        reviewStatus: 'unresolved',
        personalNote: existingMistake?.personalNote ?? '',
        lastPracticedCorrectAt: existingMistake?.lastPracticedCorrectAt,
        lastReattemptedAt: now,
        updatedAt: now,
      };
    } else if (result.isOfficialPointAwarded && existingMistake) {
      nextMistake = {
        ...existingMistake,
        reviewStatus:
          existingMistake.reviewStatus === 'unresolved'
            ? 'reviewing'
            : existingMistake.reviewStatus,
        lastPracticedCorrectAt: now,
        lastReattemptedAt: now,
        updatedAt: now,
      };
    }

    setGradeByQ((prev) => ({ ...prev, [q.id]: result }));
    setExplanationPanelModeByQ((prev) => ({ ...prev, [q.id]: 'expanded' }));
    setDraftsByQ((prev) => ({ ...prev, [q.id]: nextDraft }));
    setProgressByQ((prev) => ({ ...prev, [q.id]: nextProg }));
    if (nextMistake) {
      const savedMistake = nextMistake;
      setMistakesByQ((prev) => ({ ...prev, [q.id]: savedMistake }));
    }

    try {
      await db.transaction(
        'rw',
        [db.questionDrafts, db.questionProgress, db.mistakes],
        async () => {
          await db.questionDrafts.put(nextDraft);
          await db.questionProgress.put(nextProg);
          if (nextMistake) {
            await db.mistakes.put(nextMistake);
          }
        },
      );
      if (result.shouldRecordMistake) {
        pushToast({
          id: 'es-practice-mistake-logged',
          tone: 'info',
          title: 'Đã ghi vào Sổ tay lỗi sai',
          description: 'Bạn có thể ôn lại câu này trong mục Sổ tay lỗi sai bất cứ lúc nào.',
        });
      }
    } catch (err) {
      const detail = err instanceof Error ? err.message : String(err);
      pushToast({
        tone: 'error',
        title: 'Không thể lưu kết quả vào trình duyệt',
        description: detail,
      });
    } finally {
      checkingAnswerRef.current = false;
    }
  }, [
    subjectId,
    activeQuestion,
    gradeByQ,
    draftsByQ,
    progressByQ,
    mistakesByQ,
    flushPendingTextDraft,
    pushToast,
  ]);

  // ---- Toggle Show Solution ----
  const handleToggleSolution = useCallback(() => {
    if (!activeQuestion) return;
    const qId = activeQuestion.id;
    const nextVal = !showSolutionByQ[qId];
    setShowSolutionByQ((prev) => ({ ...prev, [qId]: nextVal }));
    if (nextVal) {
      setExplanationPanelModeByQ((prev) => ({ ...prev, [qId]: 'expanded' }));
    }
  }, [activeQuestion, showSolutionByQ]);

  // ---- Incremental Hints (Level 1 -> 2 -> 3 with confirm on Level 3) ----
  const commitRevealHintLevel = useCallback(
    (level: 1 | 2 | 3) => {
      if (!subjectId || !activeQuestion) return;
      const now = Date.now();
      const qId = activeQuestion.id;
      const existing = draftsByQ[qId] ?? createEmptyDraft(subjectId, activeQuestion, now);
      const nextLevel = Math.max(existing.revealedHintLevel, level) as HintLevel;
      const nextDraft: QuestionDraftRecord = {
        ...existing,
        revealedHintLevel: nextLevel,
        updatedAt: now,
      };
      setDraftsByQ((prev) => ({ ...prev, [qId]: nextDraft }));
      setHintPanelModeByQ((prev) => ({ ...prev, [qId]: 'expanded' }));
      void db.questionDrafts.put(nextDraft).catch(() => undefined);
    },
    [subjectId, activeQuestion, draftsByQ],
  );

  const handleRequestNextHint = useCallback(() => {
    if (!activeQuestion || activeHintsSorted.length === 0) return;
    if (!nextHint) {
      setHintPanelModeByQ((prev) => ({ ...prev, [activeQuestion.id]: 'expanded' }));
      return;
    }
    if (nextHint.level === 3) {
      setConfirmHint3Open(true);
      return;
    }
    commitRevealHintLevel(nextHint.level);
  }, [activeQuestion, activeHintsSorted.length, nextHint, commitRevealHintLevel]);

  // ---- Bookmark Toggle ----
  const handleToggleBookmark = useCallback(async () => {
    if (!subjectId || !activeQuestion) return;
    const q = activeQuestion;
    const scopedId = makeScopedId(subjectId, q.id);
    const exists = Boolean(bookmarksByQ[q.id]);

    if (exists) {
      setBookmarksByQ((prev) => {
        const copy = { ...prev };
        delete copy[q.id];
        return copy;
      });
      try {
        await db.bookmarks.delete(scopedId);
        pushToast({ tone: 'info', title: 'Đã bỏ đánh dấu câu hỏi' });
      } catch {
        pushToast({ tone: 'error', title: 'Không thể cập nhật đánh dấu' });
      }
    } else {
      const now = Date.now();
      const rec: BookmarkRecord = {
        id: scopedId,
        subjectId,
        questionId: q.id,
        chapterId: q.chapterId,
        note: '',
        createdAt: now,
        updatedAt: now,
      };
      setBookmarksByQ((prev) => ({ ...prev, [q.id]: rec }));
      try {
        await db.bookmarks.put(rec);
        pushToast({ tone: 'success', title: 'Đã lưu vào mục Đánh dấu ôn lại' });
      } catch {
        pushToast({ tone: 'error', title: 'Không thể lưu đánh dấu' });
      }
    }
  }, [subjectId, activeQuestion, bookmarksByQ, pushToast]);

  // ---- Retry Question (preserves `mistakes` & `questionProgress` history) ----
  const handleRetryQuestion = useCallback(() => {
    if (!subjectId || !activeQuestion) return;
    const q = activeQuestion;
    const now = Date.now();
    const existing = draftsByQ[q.id];

    const archivedLegacy =
      existing &&
      existing.answerContractVersion !== q.answerContractVersion &&
      existing.selectedOptionIds.length > 0
        ? [
            ...(existing.legacyAnswers ?? []),
            {
              previousContractVersion: existing.answerContractVersion,
              selectedOptionIds: existing.selectedOptionIds,
              lastVerdict: existing.lastVerdict,
              archivedAt: now,
            },
          ]
        : existing?.legacyAnswers;

    const resetDraft: QuestionDraftRecord = {
      id: makeScopedId(subjectId, q.id),
      subjectId,
      questionId: q.id,
      selectedOptionIds: [],
      textAnswer: '',
      scratchpad: existing?.scratchpad ?? '',
      revealedHintLevel: 0,
      collapsedHintLevels: [],
      answerContractVersion: q.answerContractVersion,
      contentVersion: q.contentVersion,
      ...(archivedLegacy ? { legacyAnswers: archivedLegacy } : {}),
      updatedAt: now,
    };

    setDraftsByQ((prev) => ({ ...prev, [q.id]: resetDraft }));
    setGradeByQ((prev) => {
      const copy = { ...prev };
      delete copy[q.id];
      return copy;
    });
    setShowSolutionByQ((prev) => ({ ...prev, [q.id]: false }));
    setHintPanelModeByQ((prev) => ({ ...prev, [q.id]: 'closed' }));
    setExplanationPanelModeByQ((prev) => ({ ...prev, [q.id]: 'expanded' }));

    void db.questionDrafts.put(resetDraft).catch(() => undefined);
    pushToast({
      tone: 'info',
      title: 'Đã đặt lại câu hỏi hiện tại',
      description: 'Lịch sử Sổ tay lỗi sai và ghi chú nháp vẫn được giữ nguyên.',
    });
  }, [subjectId, activeQuestion, draftsByQ, pushToast]);

  // ---- Scratchpad Change (debounced Dexie write) ----
  const handleScratchpadChange = useCallback(
    (value: string) => {
      if (!subjectId || !activeQuestion) return;
      const now = Date.now();
      const qId = activeQuestion.id;
      const existing = draftsByQ[qId] ?? createEmptyDraft(subjectId, activeQuestion, now);
      const nextDraft: QuestionDraftRecord = {
        ...existing,
        scratchpad: value,
        updatedAt: now,
      };
      setDraftsByQ((prev) => ({ ...prev, [qId]: nextDraft }));

      if (pendingScratchpadRef.current) {
        window.clearTimeout(pendingScratchpadRef.current.timerId);
      }
      const timerId = window.setTimeout(() => {
        pendingScratchpadRef.current = null;
        void db.questionDrafts.put(nextDraft).catch(() => undefined);
      }, SCRATCHPAD_DEBOUNCE_MS);
      pendingScratchpadRef.current = { draft: nextDraft, timerId };
    },
    [subjectId, activeQuestion, draftsByQ],
  );

  // ---- Keyboard Shortcuts (A-F / 1-6, Enter, ArrowLeft/Right, H, B) ----
  useEffect(() => {
    if (!isHydrated || !activeQuestion) return undefined;

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.defaultPrevented) return;
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      if (
        reportModalOpen ||
        jumpDrawerOpen ||
        filterDrawerOpen ||
        infoModalOpen ||
        confirmHint3Open
      ) {
        return;
      }
      const bodyLockCount =
        Number.parseInt(document.body.dataset.esScrollLocks ?? '0', 10) || 0;
      if (bodyLockCount > 0) return;
      if (isEditableTarget(e.target)) return;

      const key = e.key;
      const upper = key.toUpperCase();

      // ArrowLeft / ArrowRight navigation
      if (key === 'ArrowLeft') {
        e.preventDefault();
        handlePrev();
        return;
      }
      if (key === 'ArrowRight') {
        e.preventDefault();
        handleNext();
        return;
      }

      // H = next hint (or reopen hints panel)
      if (upper === 'H' && activeHintsSorted.length > 0) {
        e.preventDefault();
        handleRequestNextHint();
        return;
      }

      // B = toggle bookmark
      if (upper === 'B') {
        e.preventDefault();
        void handleToggleBookmark();
        return;
      }

      // Z = toggle focus mode
      if (upper === 'Z') {
        e.preventDefault();
        setMoreMenuOpen(false);
        toggleFocusMode();
        return;
      }

      // Enter = check answer (skip when user explicitly focused a button/link)
      if (key === 'Enter') {
        const target = e.target as HTMLElement | null;
        if (target && (target.closest('button') || target.closest('a'))) {
          return;
        }
        e.preventDefault();
        void handleCheckAnswer();
        return;
      }

      // A-F or 1-9 -> toggle displayed option (choice questions only; 1-9 supports >6 options without colliding with H)
      if (
        activeQuestion.questionType === 'short_answer' ||
        activeQuestion.questionType === 'written_code'
      ) {
        return;
      }
      let optionIdx = -1;
      if (upper >= 'A' && upper <= 'F') {
        optionIdx = upper.charCodeAt(0) - 65;
      } else if (key >= '1' && key <= '9') {
        optionIdx = Number.parseInt(key, 10) - 1;
      }

      if (optionIdx >= 0 && optionIdx < activeRenderedOptions.length) {
        const targetOpt = activeRenderedOptions[optionIdx];
        if (!targetOpt) return;
        e.preventDefault();
        const currentSelected = activeDraft?.selectedOptionIds ?? [];
        if (activeQuestion.questionType === 'multiple_choice') {
          if (currentSelected.includes(targetOpt.id)) {
            handleChangeSelection(currentSelected.filter((id) => id !== targetOpt.id));
          } else {
            handleChangeSelection([...currentSelected, targetOpt.id]);
          }
        } else {
          handleChangeSelection([targetOpt.id]);
        }
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => {
      window.removeEventListener('keydown', handleKeyDown);
    };
  }, [
    isHydrated,
    activeQuestion,
    activeRenderedOptions,
    activeDraft?.selectedOptionIds,
    activeHintsSorted.length,
    reportModalOpen,
    jumpDrawerOpen,
    filterDrawerOpen,
    infoModalOpen,
    confirmHint3Open,
    handlePrev,
    handleNext,
    handleRequestNextHint,
    handleToggleBookmark,
    handleCheckAnswer,
    handleChangeSelection,
    toggleFocusMode,
  ]);

  const activeQuestionSources = useMemo(
    () =>
      resolveQuestionSources(activeQuestion, packLookups.materialsById, {
        includeAnswerProvenance: Boolean(activeGrade || activeShowSolution),
        questionLabel:
          activeQuestion && activeIndex >= 0
            ? `Câu ${activeIndex + 1} / ${filteredQuestions.length}`
            : undefined,
      }),
    [
      activeQuestion,
      packLookups.materialsById,
      activeGrade,
      activeShowSolution,
      activeIndex,
      filteredQuestions.length,
    ],
  );

  const sourceViewer = useSourceViewer({
    subjectId: subjectId ?? 'it3190',
    activeSources: activeQuestionSources,
    materialsById: packLookups.materialsById,
  });

  // ---- Invalid Subject Route ----
  if (!subjectId) {
    return (
      <div className="es-pr-page">
        <div className="es-pr-column">
          <EmptyState
            title="Không tìm thấy học phần"
            description="Mã học phần không hợp lệ. Exam Studio hỗ trợ IT3190, IT3180, IT3120 và IT3100."
            action={
              <Link className="es-pr-btn es-pr-btn--primary" to={routes.home()}>
                Về trang chủ
              </Link>
            }
          />
        </div>
      </div>
    );
  }

  const subjectMeta = SUBJECT_REGISTRY[subjectId];

  if (packLoading || (pack && !isHydrated && dbLoading)) {
    return (
      <div className="es-pr-page">
        <div className="es-pr-column">
          <h1 className="sr-only">Luyện trắc nghiệm · {subjectMeta.courseCode}</h1>
          <LoadingSkeleton variant="question" label="Đang tải câu hỏi luyện tập…" />
        </div>
      </div>
    );
  }

  if (packError || !pack) {
    return (
      <div className="es-pr-page">
        <div className="es-pr-column">
          <h1 className="sr-only">Luyện trắc nghiệm · {subjectMeta.courseCode}</h1>
          <EmptyState
            icon={<AlertTriangle size={28} aria-hidden="true" />}
            title="Chưa thể tải gói câu hỏi"
            description={
              packError ??
              `Gói dữ liệu cho ${subjectMeta.courseCode} chưa sẵn sàng hoặc đang được biên soạn.`
            }
            action={
              <button type="button" className="es-pr-btn es-pr-btn--primary" onClick={retryPack}>
                Thử tải lại
              </button>
            }
            secondaryAction={
              <Link className="es-pr-btn" to={routes.subjectOverview(subjectId)}>
                Về tổng quan môn
              </Link>
            }
          />
        </div>
      </div>
    );
  }

  const totalBankCount = pack.questions.length;
  const currentReturnTo = `${location.pathname}${location.search}`;
  const currentReturnLabel = activeQuestion
    ? `Quay lại Câu ${activeIndex + 1} (${subjectMeta.courseCode})`
    : `Quay lại Luyện tập (${subjectMeta.courseCode})`;

  const activeChapter = activeQuestion
    ? packLookups.chaptersById.get(activeQuestion.chapterId)
    : undefined;
  const activeTopic = activeQuestion
    ? packLookups.topicsById.get(activeQuestion.topicId)
    : undefined;

  const progressPercent =
    queueStats.total > 0 ? Math.round((queueStats.attempted / queueStats.total) * 100) : 0;

  const activeSelectedIds = activeDraft?.selectedOptionIds ?? [];
  const hasReveal = Boolean(activeGrade || activeShowSolution);
  const hasSavedScratchpad = Boolean(activeDraft?.scratchpad.trim());
  const activeChapterHeading = activeChapter
    ? formatChapterHeading(activeChapter.code, activeChapter.title, subjectId)
    : undefined;
  const activeTopicTitle = activeTopic
    ? stripSubjectPrefix(activeTopic.title, subjectId)
    : undefined;

  const activeFilterChips: Array<{ key: string; label: string; onRemove: () => void }> = [];
  if (filters.sourceType) {
    const label =
      QUICK_SOURCE_CHIPS.find((item) => item.value === filters.sourceType)?.label ??
      filters.sourceType;
    activeFilterChips.push({
      key: 'sourceType',
      label,
      onRemove: () => setFilters((prev) => ({ ...prev, sourceType: '' })),
    });
  }
  if (filters.chapterId) {
    const ch = packLookups.chaptersById.get(filters.chapterId);
    activeFilterChips.push({
      key: 'chapterId',
      label: ch ? formatChapterHeading(ch.code, ch.title, subjectId) : filters.chapterId,
      onRemove: () => {
        setRoadmapDay(null);
        setFilters((prev) => ({ ...prev, chapterId: '', topicId: '' }));
      },
    });
  }
  if (filters.topicId) {
    const tp = packLookups.topicsById.get(filters.topicId);
    activeFilterChips.push({
      key: 'topicId',
      label: tp ? stripSubjectPrefix(tp.title, subjectId) : filters.topicId,
      onRemove: () => setFilters((prev) => ({ ...prev, topicId: '' })),
    });
  }
  if (filters.progressFilter !== 'ALL') {
    const label =
      PROGRESS_OPTIONS.find((item) => item.value === filters.progressFilter)?.label ??
      filters.progressFilter;
    activeFilterChips.push({
      key: 'progressFilter',
      label,
      onRemove: () => setFilters((prev) => ({ ...prev, progressFilter: 'ALL' })),
    });
  }
  if (filters.verificationStatus !== 'VERIFIED') {
    activeFilterChips.push({
      key: 'verificationStatus',
      label: filters.verificationStatus
        ? VERIFICATION_LABELS[filters.verificationStatus]
        : 'Tất cả mức xác minh',
      onRemove: () => setFilters((prev) => ({ ...prev, verificationStatus: 'VERIFIED' })),
    });
  }
  if (filters.examId) {
    const ex = packLookups.examsById.get(filters.examId);
    activeFilterChips.push({
      key: 'examId',
      label: ex
        ? `${formatSemesterLabel(ex.semester)} · ${stripSubjectPrefix(ex.title, subjectId)}`
        : filters.examId,
      onRemove: () => {
        setRoadmapDay(null);
        setFilters((prev) => ({ ...prev, examId: '' }));
      },
    });
  }
  if (filters.semester) {
    activeFilterChips.push({
      key: 'semester',
      label: formatSemesterLabel(filters.semester),
      onRemove: () => setFilters((prev) => ({ ...prev, semester: '' })),
    });
  }
  if (filters.questionType) {
    const label =
      QUESTION_TYPE_OPTIONS.find((item) => item.value === filters.questionType)?.label ??
      filters.questionType;
    activeFilterChips.push({
      key: 'questionType',
      label,
      onRemove: () => setFilters((prev) => ({ ...prev, questionType: '' })),
    });
  }
  if (filters.difficulty) {
    const label =
      DIFFICULTY_OPTIONS.find((item) => item.value === filters.difficulty)?.label ??
      filters.difficulty;
    activeFilterChips.push({
      key: 'difficulty',
      label,
      onRemove: () => setFilters((prev) => ({ ...prev, difficulty: '' })),
    });
  }
  if (filters.hasFigureOnly) {
    activeFilterChips.push({
      key: 'hasFigureOnly',
      label: 'Có hình / sơ đồ',
      onRemove: () => setFilters((prev) => ({ ...prev, hasFigureOnly: false })),
    });
  }
  if (filters.hasFormulaOnly) {
    activeFilterChips.push({
      key: 'hasFormulaOnly',
      label: 'Có công thức toán',
      onRemove: () => setFilters((prev) => ({ ...prev, hasFormulaOnly: false })),
    });
  }
  if (filters.contentFocus) {
    activeFilterChips.push({
      key: 'contentFocus',
      label: filters.contentFocus === 'code' ? 'Phân tích code Java' : 'Lý thuyết',
      onRemove: () => setFilters((prev) => ({ ...prev, contentFocus: '' })),
    });
  }
  if (filters.institutionScope) {
    activeFilterChips.push({
      key: 'institutionScope',
      label:
        filters.institutionScope === 'hust'
          ? 'Đề & bài tập HUST'
          : 'Đề bổ sung (trường ngoài)',
      onRemove: () => setFilters((prev) => ({ ...prev, institutionScope: '' })),
    });
  }
  if (filters.searchQuery.trim()) {
    const trimmed = filters.searchQuery.trim();
    activeFilterChips.push({
      key: 'searchQuery',
      label: `“${trimmed.length > 26 ? `${trimmed.slice(0, 25)}…` : trimmed}”`,
      onRemove: () => setFilters((prev) => ({ ...prev, searchQuery: '' })),
    });
  }

  // Keep uniform column width across all question types so buttons never jump horizontally (UX-001)
  const columnClassName = isWideQuestion ? 'es-pr-column es-pr-column--wide' : 'es-pr-column';
  const isLastQuestion = activeIndex >= filteredQuestions.length - 1;
  const promoteNextAction = hasReveal && !isLastQuestion;

  const hintAccessibleLabel = nextHint
    ? `Gợi ý tiếp theo (${revealedHints.length}/${activeHintsSorted.length})`
    : `Xem gợi ý (${activeHintsSorted.length}/${activeHintsSorted.length})`;

  const practiceActionRow = activeQuestion ? (
    <div
      className="es-pr-actions"
      role="toolbar"
      aria-label="Thao tác luyện tập"
      data-testid="practice-action-bar"
    >
      <div className="es-pr-actions-group">
        <button
          type="button"
          className="es-pr-btn es-pr-btn--nav"
          aria-label="Câu trước"
          onClick={handlePrev}
          disabled={activeIndex <= 0}
          title="Câu trước (←)"
        >
          <ChevronLeft size={16} aria-hidden="true" />
          <span className="es-pr-btn-label-full">Câu trước</span>
        </button>

        {activeHintsSorted.length > 0 ? (
          <button
            type="button"
            className="es-pr-btn es-pr-btn--hint"
            aria-label={hintAccessibleLabel}
            onClick={handleRequestNextHint}
            title="Mở gợi ý tiếp theo (phím H)"
          >
            <Lightbulb size={15} aria-hidden="true" />
            <span>
              Gợi ý ({revealedHints.length}/{activeHintsSorted.length})
            </span>
          </button>
        ) : null}

        <div className="es-pr-actions__desktop-only">
          <SourceTriggerButton
            label={activeQuestionSources.triggerLabel}
            active={sourceViewer.isQuestionOpen(activeQuestion.id)}
            title={activeQuestionSources.targets[0]?.optionLabel}
            onClick={() => sourceViewer.toggleForQuestion(activeQuestionSources)}
          />
          <button
            type="button"
            className={`es-pr-bookmark-btn ${activeIsBookmarked ? 'is-bookmarked' : ''}`}
            aria-pressed={activeIsBookmarked}
            aria-label={activeIsBookmarked ? 'Bỏ đánh dấu câu hỏi' : 'Đánh dấu ôn lại'}
            onClick={() => void handleToggleBookmark()}
            title="Đánh dấu ôn lại (phím B)"
          >
            {activeIsBookmarked ? (
              <BookmarkCheck size={14} aria-hidden="true" />
            ) : (
              <Bookmark size={14} aria-hidden="true" />
            )}
            <span className="es-pr-bookmark-label">
              {activeIsBookmarked ? 'Đã lưu' : 'Đánh dấu'}
            </span>
          </button>
        </div>
      </div>

      <div className="es-pr-actions-group es-pr-actions-group--end">
        <button
          type="button"
          className={`es-pr-btn es-pr-btn--next ${promoteNextAction ? 'es-pr-btn--primary' : ''}`}
          aria-label="Câu tiếp"
          onClick={handleNext}
          disabled={isLastQuestion}
          title="Câu tiếp (→)"
        >
          <span>Câu tiếp</span>
          <ChevronRight size={16} aria-hidden="true" />
        </button>

        <button
          type="button"
          className={`es-pr-btn es-pr-btn--primary-check ${!promoteNextAction ? 'es-pr-btn--primary' : ''}`}
          aria-label={
            activeQuestion.questionType === 'written_code'
              ? 'Đối chiếu barem & lời giải mẫu'
              : 'Kiểm tra đáp án'
          }
          onClick={() => void handleCheckAnswer()}
          disabled={
            activeQuestion.questionType === 'written_code'
              ? activeShowSolution
              : activeQuestion.questionType === 'short_answer'
                ? (activeDraft?.textAnswer ?? '').trim().length === 0 || Boolean(activeGrade)
                : activeSelectedIds.length === 0 || Boolean(activeGrade)
          }
          title={
            activeQuestion.questionType === 'written_code'
              ? 'Mở lời giải mẫu và barem tự chấm'
              : 'Kiểm tra đáp án (phím Enter)'
          }
        >
          <CheckCircle2 size={15} aria-hidden="true" />
          <span className="es-pr-btn-label-full">
            {activeQuestion.questionType === 'written_code'
              ? 'Đối chiếu barem'
              : 'Kiểm tra đáp án'}
          </span>
          <span className="es-pr-btn-label-short" aria-hidden="true">
            {activeQuestion.questionType === 'written_code' ? 'Barem' : 'Kiểm tra'}
          </span>
        </button>
      </div>
    </div>
  ) : null;

  const practiceAboveFeedback =
    activeQuestion &&
    ((revealedHints.length > 0 && activeHintPanelMode !== 'closed') ||
      (revealedHints.length > 0 && activeHintPanelMode === 'closed') ||
      (hasReveal && activeExplPanelMode === 'closed')) ? (
      <>
        {(revealedHints.length > 0 && activeHintPanelMode === 'closed') ||
        (hasReveal && activeExplPanelMode === 'closed') ? (
          <div className="es-pr-reopen-bar">
            {revealedHints.length > 0 && activeHintPanelMode === 'closed' ? (
              <CollapsiblePanelReopenButton
                label={`Mở lại gợi ý (${revealedHints.length}/${activeHintsSorted.length})`}
                onReopen={() =>
                  setHintPanelModeByQ((prev) => ({
                    ...prev,
                    [activeQuestion.id]: 'expanded',
                  }))
                }
              />
            ) : null}
            {hasReveal && activeExplPanelMode === 'closed' ? (
              <CollapsiblePanelReopenButton
                label="Mở lại lời giải & nguồn đối chiếu"
                onReopen={() =>
                  setExplanationPanelModeByQ((prev) => ({
                    ...prev,
                    [activeQuestion.id]: 'expanded',
                  }))
                }
              />
            ) : null}
          </div>
        ) : null}

        {revealedHints.length > 0 && activeHintPanelMode !== 'closed' ? (
          <CollapsiblePanel
            mode={activeHintPanelMode}
            onModeChange={(next) =>
              setHintPanelModeByQ((prev) => ({
                ...prev,
                [activeQuestion.id]: next,
              }))
            }
            headingLevel="h2"
            title={`Gợi ý từng bước (${revealedHints.length}/${activeHintsSorted.length})`}
            subtitle="Mở tăng dần để tự suy luận trước khi xem đáp án"
            icon={<Lightbulb size={16} aria-hidden="true" />}
            tone="info"
            collapsible
            closable
            collapseLabel="Thu gọn gợi ý"
            expandLabel="Mở rộng gợi ý"
            closeLabel="Đóng panel gợi ý"
            headerActions={
              nextHint ? (
                <button
                  type="button"
                  className="es-pr-btn es-pr-btn--sm es-pr-btn--tint"
                  onClick={handleRequestNextHint}
                >
                  Mở mức {nextHint.level}
                </button>
              ) : undefined
            }
          >
            <ol className="es-pr-hints-list">
              {revealedHints.map((hint) => (
                <li key={hint.level} className="es-pr-hint-item">
                  <div className="es-pr-hint-meta">
                    <span className="es-pr-hint-level">Mức {hint.level}</span>
                    <span>{hint.title}</span>
                  </div>
                  <MathText text={hint.content} />
                </li>
              ))}
            </ol>
          </CollapsiblePanel>
        ) : null}
      </>
    ) : null;

  return (
    <div
      className={`es-pr-page ${focusMode ? 'es-pr-page--focus' : ''} ${sourceViewer.isOpen ? 'es-pr-page--split-open' : ''}`.trim()}
      data-subject-scope={subjectId}
    >
      <h1 className="sr-only">Luyện trắc nghiệm · {subjectMeta.courseCode}</h1>

      {/* Slim Single-Row Practice Topbar */}
      <header className={`es-pr-topbar ${columnClassName}`}>
        <span className="es-pr-counter">
          {filteredQuestions.length > 0 && activeIndex >= 0
            ? `Câu ${activeIndex + 1} / ${filteredQuestions.length}`
            : `0 / ${totalBankCount}`}
        </span>

        <div
          className="es-pr-progress-track"
          role="progressbar"
          aria-valuenow={progressPercent}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-label="Tiến độ số câu đã làm trong bộ lọc hiện tại"
        >
          <div className="es-pr-progress-fill" style={{ width: `${progressPercent}%` }} />
        </div>

        <div className="es-pr-topbar-actions">
          <button
            type="button"
            className={`es-pr-btn es-pr-btn--sm es-pr-topbar-btn ${activeFilterCount > 0 ? 'es-pr-btn--tint' : ''}`}
            aria-haspopup="dialog"
            aria-expanded={filterDrawerOpen}
            onClick={() => {
              setMoreMenuOpen(false);
              setFilterDrawerOpen(true);
            }}
          >
            <SlidersHorizontal size={14} aria-hidden="true" />
            <span>Bộ lọc</span>
            {activeFilterCount > 0 ? (
              <span className="es-pr-filter-count">({activeFilterCount})</span>
            ) : null}
          </button>

          <div className="es-pr-menu-wrap" ref={moreMenuRef}>
            <button
              ref={moreTriggerRef}
              type="button"
              className={`es-pr-btn es-pr-btn--sm es-pr-btn--icon es-pr-topbar-btn ${moreMenuOpen ? 'es-pr-btn--tint' : ''}`}
              aria-label="Công cụ khác"
              aria-haspopup="menu"
              aria-expanded={moreMenuOpen}
              onClick={() => setMoreMenuOpen((prev) => !prev)}
            >
              <MoreHorizontal size={16} aria-hidden="true" />
            </button>

            {moreMenuOpen ? (
              <div className="es-pr-menu" role="menu" aria-label="Công cụ khác">
                <button
                  type="button"
                  role="menuitem"
                  className="es-pr-menu-item"
                  disabled={filteredQuestions.length === 0}
                  onClick={() => {
                    setMoreMenuOpen(false);
                    setJumpDrawerOpen(true);
                  }}
                >
                  <LayoutGrid size={15} aria-hidden="true" />
                  <span className="es-pr-menu-label">
                    Bảng câu hỏi ({filteredQuestions.length})
                  </span>
                </button>

                <button
                  type="button"
                  role="menuitem"
                  className="es-pr-menu-item"
                  disabled={!activeQuestion || Boolean(activeGrade)}
                  onClick={() => {
                    setMoreMenuOpen(false);
                    handleToggleSolution();
                  }}
                >
                  {activeShowSolution ? (
                    <EyeOff size={15} aria-hidden="true" />
                  ) : (
                    <Eye size={15} aria-hidden="true" />
                  )}
                  <span className="es-pr-menu-label">
                    {activeShowSolution ? 'Ẩn lời giải' : 'Xem lời giải'}
                  </span>
                </button>

                <button
                  type="button"
                  role="menuitemcheckbox"
                  aria-checked={shuffleOptions}
                  className="es-pr-menu-item"
                  onClick={() => {
                    setShuffleOptions((prev) => !prev);
                    setMoreMenuOpen(false);
                  }}
                >
                  <Shuffle size={15} aria-hidden="true" />
                  <span className="es-pr-menu-label">Xáo thứ tự đáp án</span>
                  {shuffleOptions ? (
                    <Check size={14} className="es-pr-menu-check" aria-hidden="true" />
                  ) : null}
                </button>

                <button
                  type="button"
                  role="menuitem"
                  className="es-pr-menu-item"
                  disabled={!activeQuestion}
                  onClick={() => {
                    handleToggleScratchpad();
                    setMoreMenuOpen(false);
                  }}
                >
                  <NotebookPen size={15} aria-hidden="true" />
                  <span className="es-pr-menu-label">Nháp tính tay</span>
                  {hasSavedScratchpad ? (
                    <span
                      className="es-pr-menu-dot"
                      aria-label="Đã có ghi chú nháp"
                      title="Đã có ghi chú nháp"
                    />
                  ) : null}
                </button>

                <button
                  type="button"
                  role="menuitemcheckbox"
                  aria-checked={focusMode}
                  className="es-pr-menu-item"
                  onClick={() => {
                    setMoreMenuOpen(false);
                    toggleFocusMode();
                  }}
                >
                  {focusMode ? (
                    <Minimize2 size={15} aria-hidden="true" />
                  ) : (
                    <Maximize2 size={15} aria-hidden="true" />
                  )}
                  <span className="es-pr-menu-label">Chế độ tập trung</span>
                  <kbd className="es-pr-menu-kbd">Z</kbd>
                </button>

                <div className="es-pr-menu-sep" role="separator" />

                <button
                  type="button"
                  role="menuitem"
                  className="es-pr-menu-item"
                  disabled={!activeQuestion}
                  onClick={() => {
                    setMoreMenuOpen(false);
                    handleRetryQuestion();
                  }}
                >
                  <RotateCcw size={15} aria-hidden="true" />
                  <span className="es-pr-menu-label">Làm lại câu này</span>
                </button>

                <button
                  type="button"
                  role="menuitem"
                  className="es-pr-menu-item"
                  disabled={!activeQuestion}
                  onClick={() => {
                    setMoreMenuOpen(false);
                    setReportModalOpen(true);
                  }}
                >
                  <Flag size={15} aria-hidden="true" />
                  <span className="es-pr-menu-label">Báo lỗi</span>
                </button>

                <button
                  type="button"
                  role="menuitem"
                  className="es-pr-menu-item"
                  disabled={!activeQuestion}
                  onClick={() => {
                    setMoreMenuOpen(false);
                    setInfoModalOpen(true);
                  }}
                >
                  <Info size={15} aria-hidden="true" />
                  <span className="es-pr-menu-label">Nguồn & thông tin câu hỏi</span>
                </button>

                <div className="es-pr-menu-sep" role="separator" />

                <button
                  type="button"
                  role="menuitem"
                  className="es-pr-menu-item"
                  onClick={() => {
                    setMoreMenuOpen(false);
                    openShortcutsModal();
                  }}
                >
                  <Keyboard size={15} aria-hidden="true" />
                  <span className="es-pr-menu-label">Phím tắt</span>
                  <kbd className="es-pr-menu-kbd">?</kbd>
                </button>
              </div>
            ) : null}
          </div>
        </div>
      </header>

      {/* IT3100 OOP Quick Filter Bar (surfaced cleanly only for code-analysis subjects) */}
      {subjectMeta.capabilities.codeAnalysis && !focusMode ? (
        <div
          className={`es-pr-oop-quickbar ${columnClassName}`}
          role="group"
          aria-label="Bộ lọc nhanh IT3100 OOP"
        >
          <button
            type="button"
            className={`es-pr-oop-quickchip ${filters.contentFocus === 'theory' ? 'is-active' : ''}`}
            aria-pressed={filters.contentFocus === 'theory'}
            onClick={() =>
              setFilters((prev) => ({
                ...prev,
                contentFocus: prev.contentFocus === 'theory' ? '' : 'theory',
              }))
            }
          >
            Lý thuyết
          </button>
          <button
            type="button"
            className={`es-pr-oop-quickchip ${filters.contentFocus === 'code' ? 'is-active' : ''}`}
            aria-pressed={filters.contentFocus === 'code'}
            onClick={() =>
              setFilters((prev) => ({
                ...prev,
                contentFocus: prev.contentFocus === 'code' ? '' : 'code',
              }))
            }
          >
            Phân tích code Java
          </button>
          <button
            type="button"
            className={`es-pr-oop-quickchip ${filters.questionType === 'single_choice' ? 'is-active' : ''}`}
            aria-pressed={filters.questionType === 'single_choice'}
            onClick={() =>
              setFilters((prev) => ({
                ...prev,
                questionType: prev.questionType === 'single_choice' ? '' : 'single_choice',
              }))
            }
          >
            Một đáp án
          </button>
          <button
            type="button"
            className={`es-pr-oop-quickchip ${filters.questionType === 'multiple_choice' ? 'is-active' : ''}`}
            aria-pressed={filters.questionType === 'multiple_choice'}
            onClick={() =>
              setFilters((prev) => ({
                ...prev,
                questionType: prev.questionType === 'multiple_choice' ? '' : 'multiple_choice',
              }))
            }
          >
            Nhiều đáp án
          </button>
          <button
            type="button"
            className={`es-pr-oop-quickchip ${filters.questionType === 'short_answer' ? 'is-active' : ''}`}
            aria-pressed={filters.questionType === 'short_answer'}
            onClick={() =>
              setFilters((prev) => ({
                ...prev,
                questionType: prev.questionType === 'short_answer' ? '' : 'short_answer',
              }))
            }
          >
            Trả lời ngắn
          </button>
          <button
            type="button"
            className={`es-pr-oop-quickchip ${filters.questionType === 'written_code' ? 'is-active' : ''}`}
            aria-pressed={filters.questionType === 'written_code'}
            onClick={() =>
              setFilters((prev) => ({
                ...prev,
                questionType: prev.questionType === 'written_code' ? '' : 'written_code',
              }))
            }
          >
            Tự luận
          </button>
          <button
            type="button"
            className={`es-pr-oop-quickchip ${filters.institutionScope === 'hust' ? 'is-active' : ''}`}
            aria-pressed={filters.institutionScope === 'hust'}
            onClick={() =>
              setFilters((prev) => ({
                ...prev,
                institutionScope: prev.institutionScope === 'hust' ? '' : 'hust',
              }))
            }
          >
            Đề HUST
          </button>
          <button
            type="button"
            className={`es-pr-oop-quickchip ${filters.institutionScope === 'external' ? 'is-active' : ''}`}
            aria-pressed={filters.institutionScope === 'external'}
            onClick={() =>
              setFilters((prev) => ({
                ...prev,
                institutionScope: prev.institutionScope === 'external' ? '' : 'external',
              }))
            }
          >
            Đề bổ sung
          </button>
          <button
            type="button"
            className={`es-pr-oop-quickchip ${filters.progressFilter === 'WRONG' ? 'is-active' : ''}`}
            aria-pressed={filters.progressFilter === 'WRONG'}
            onClick={() =>
              setFilters((prev) => ({
                ...prev,
                progressFilter: prev.progressFilter === 'WRONG' ? 'ALL' : 'WRONG',
              }))
            }
          >
            Câu sai
          </button>
          <button
            type="button"
            className={`es-pr-oop-quickchip ${filters.progressFilter === 'UNSEEN' ? 'is-active' : ''}`}
            aria-pressed={filters.progressFilter === 'UNSEEN'}
            onClick={() =>
              setFilters((prev) => ({
                ...prev,
                progressFilter: prev.progressFilter === 'UNSEEN' ? 'ALL' : 'UNSEEN',
              }))
            }
          >
            Câu chưa làm
          </button>
        </div>
      ) : null}

      {/* Active Removable Filter Chips Strip (only mounted when filters active) */}
      {activeFilterChips.length > 0 ? (
        <div
          className={`es-pr-active-filters ${columnClassName}`}
          aria-label="Bộ lọc đang áp dụng"
        >
          {activeFilterChips.map((chip) => (
            <button
              key={chip.key}
              type="button"
              className="es-pr-active-chip"
              onClick={chip.onRemove}
              aria-label={`Bỏ lọc ${chip.label}`}
            >
              <span className="es-pr-active-chip-text">{chip.label}</span>
              <X size={12} aria-hidden="true" />
            </button>
          ))}
          {activeFilterChips.length >= 2 ? (
            <button
              type="button"
              className="es-pr-active-clear"
              onClick={handleClearFilters}
            >
              Xóa hết
            </button>
          ) : null}
        </div>
      ) : null}

      {/* Main Full-Width Stable Stage (`width: 100%` never shrinks on 0 matches — REG-004/005) */}
      <div className="es-pr-stage" ref={stageTopRef}>
        <SourceViewerSplitLayout
          subjectId={subjectId}
          controller={sourceViewer}
          showPreCheckAnswerNotice={!hasReveal}
        >
        <div className={columnClassName}>
          {totalBankCount === 0 ? (
            <EmptyState
              title={`Ngân hàng câu hỏi ${subjectMeta.courseCode} chưa có dữ liệu`}
              description="Nội dung môn học đang được trích xuất và xác minh từ học liệu gốc."
              action={
                <Link className="es-pr-btn es-pr-btn--primary" to={routes.subjectLibrary(subjectId)}>
                  Mở học liệu gốc
                </Link>
              }
            />
          ) : !activeQuestion ? (
            <EmptyState
              icon={<Search size={28} aria-hidden="true" />}
              title="Không có câu hỏi nào khớp bộ lọc"
              description="Hãy nới lỏng tiêu chí lọc hoặc xóa bộ lọc để xem lại toàn bộ ngân hàng câu hỏi."
              action={
                <button
                  type="button"
                  className="es-pr-btn es-pr-btn--primary"
                  onClick={handleClearFilters}
                >
                  Xóa toàn bộ bộ lọc
                </button>
              }
            />
          ) : (
            <>
              {/* Single-source action bar: Sticky TOP directly above question content on Desktop (>=960px); Fixed bottom on Mobile (<960px) */}
              {practiceActionRow}

              {/* Conditional banners placed BELOW sticky top action bar so they never shift its Y coordinate */}
              {roadmapDay ? (
                <div
                  className="es-pr-banner es-pr-banner--roadmap"
                  role="status"
                  data-roadmap-day={roadmapDay}
                >
                  <span className="es-pr-banner-text">
                    <CalendarDays size={14} aria-hidden="true" />
                    <span>
                      Lộ trình — <strong>Ngày {roadmapDay}</strong>
                      {filters.chapterId && packLookups.chaptersById.get(filters.chapterId)
                        ? ` · ${stripSubjectPrefix(packLookups.chaptersById.get(filters.chapterId)?.title ?? '', subjectId)}`
                        : ''}
                    </span>
                  </span>
                  <span className="es-pr-banner-actions">
                    <Link
                      className="es-pr-banner-action"
                      to={routes.subjectRoadmap(subjectId)}
                    >
                      <ArrowLeft size={12} aria-hidden="true" />
                      <span>Lộ trình</span>
                    </Link>
                    <button
                      type="button"
                      className="es-pr-banner-close"
                      aria-label={`Xóa phạm vi Lộ trình Ngày ${roadmapDay}`}
                      onClick={handleDismissRoadmapScope}
                    >
                      <X size={14} aria-hidden="true" />
                    </button>
                  </span>
                </div>
              ) : null}

              {sessionRestoreBanner ? (
                <div className="es-pr-banner es-pr-banner--restore" role="status">
                  <span className="es-pr-banner-text">Đã khôi phục câu trước</span>
                  <span className="es-pr-banner-actions">
                    <button
                      type="button"
                      className="es-pr-banner-action"
                      onClick={handleResetSession}
                    >
                      Về câu đầu
                    </button>
                    <button
                      type="button"
                      className="es-pr-banner-close"
                      aria-label="Đóng thông báo khôi phục phiên"
                      onClick={() => setSessionRestoreBanner(false)}
                    >
                      <X size={14} aria-hidden="true" />
                    </button>
                  </span>
                </div>
              ) : null}

              {/* Calm Focused QuestionCard */}
              <QuestionCard
                question={activeQuestion}
                sharedContext={activeSharedContext}
                mode="practice"
                compactHeader
                collapseOptionAnalysisByDefault
                studentClean
                explanationHeadingLevel="h2"
                selectedOptionIds={activeSelectedIds}
                onChangeSelection={handleChangeSelection}
                textAnswer={activeDraft?.textAnswer ?? ''}
                onChangeTextAnswer={handleChangeTextAnswer}
                onSubmitShortAnswer={() => void handleCheckAnswer()}
                selfCheckOutcome={activeDraft?.selfCheckOutcome ?? progressByQ[activeQuestion.id]?.lastSelfCheckOutcome}
                selfCheckRubricIds={activeDraft?.selfCheckRubricIds}
                onSaveSelfCheck={handleSaveSelfCheck}
                savingSelfCheck={savingSelfCheck}
                draftSavedState={textDraftSavedState}
                gradeResult={activeGrade}
                showSolution={activeShowSolution}
                displayOptions={activeRenderedOptions}
                optionsShuffled={activeOptionsShuffled}
                questionNumberLabel={`Câu ${activeIndex + 1} / ${filteredQuestions.length}`}
                chapterLabel={activeChapterHeading}
                topicLabel={activeTopicTitle}
                materialsById={packLookups.materialsById}
                lessonsById={packLookups.lessonsById}
                examsById={packLookups.examsById}
                returnTo={currentReturnTo}
                returnLabel={currentReturnLabel}
                onOpenSource={(ref) => sourceViewer.openForQuestion(activeQuestionSources, ref)}
                isBookmarked={activeIsBookmarked}
                staleContractNote={
                  activeStaleness
                    ? `${activeStaleness.reasonVi} Chọn "Làm lại câu này" trong menu công cụ để làm lại theo phiên bản mới.`
                    : null
                }
                previousCheckNote={previousCheckNote}
                explanationPanelMode={activeExplPanelMode}
                onExplanationPanelModeChange={(next) => {
                  setExplanationPanelModeByQ((prev) => ({
                    ...prev,
                    [activeQuestion.id]: next,
                  }));
                }}
                headerActions={
                  <div className="es-pr-header-actions--mobile">
                    <SourceTriggerButton
                      label={activeQuestionSources.triggerLabel}
                      active={sourceViewer.isQuestionOpen(activeQuestion.id)}
                      title={activeQuestionSources.targets[0]?.optionLabel}
                      onClick={() => sourceViewer.toggleForQuestion(activeQuestionSources)}
                    />
                    <button
                      type="button"
                      className={`es-pr-bookmark-btn ${activeIsBookmarked ? 'is-bookmarked' : ''}`}
                      aria-pressed={activeIsBookmarked}
                      aria-label={activeIsBookmarked ? 'Bỏ đánh dấu câu hỏi' : 'Đánh dấu ôn lại'}
                      onClick={() => void handleToggleBookmark()}
                      title="Đánh dấu ôn lại (phím B)"
                    >
                      {activeIsBookmarked ? (
                        <BookmarkCheck size={14} aria-hidden="true" />
                      ) : (
                        <Bookmark size={14} aria-hidden="true" />
                      )}
                      <span className="es-pr-bookmark-label">
                        {activeIsBookmarked ? 'Đã lưu' : 'Đánh dấu'}
                      </span>
                    </button>
                  </div>
                }
                aboveFeedbackSlot={practiceAboveFeedback}
              />

              {/* Personal Scratchpad — mounted only when opened via `⋯` overflow menu */}
              {activeScratchpadMode !== 'closed' ? (
                <CollapsiblePanel
                  mode={activeScratchpadMode}
                  onModeChange={(next) =>
                    setScratchpadModeByQ((prev) => ({
                      ...prev,
                      [activeQuestion.id]: next,
                    }))
                  }
                  headingLevel="h2"
                  title="Nháp tính tay"
                  subtitle={
                    hasSavedScratchpad
                      ? `Đã lưu (${activeDraft?.scratchpad.length ?? 0} ký tự)`
                      : 'Tự động lưu theo từng câu'
                  }
                  icon={<NotebookPen size={16} aria-hidden="true" />}
                  tone="default"
                  collapsible
                  closable
                  collapseLabel="Thu gọn nháp"
                  expandLabel="Mở rộng nháp"
                  closeLabel="Đóng nháp tính tay"
                >
                  <label htmlFor={scratchpadId} className="sr-only">
                    Nháp tính tay cho câu hỏi hiện tại
                  </label>
                  <textarea
                    id={scratchpadId}
                    className="es-pr-scratchpad"
                    value={activeDraft?.scratchpad ?? ''}
                    onChange={(e) => handleScratchpadChange(e.target.value)}
                    onBlur={flushPendingScratchpad}
                    placeholder="Ghi lại các bước tính toán, loại trừ phương án hoặc mẹo nhớ của riêng bạn…"
                  />
                  <div className="es-pr-scratchpad-foot">
                    <span>Nháp được giữ nguyên khi chuyển câu hoặc tải lại trang.</span>
                    <span>{activeDraft?.scratchpad.length ?? 0} ký tự</span>
                  </div>
                </CollapsiblePanel>
              ) : null}

              {/* Quiet Non-Interactive Desktop Keyboard Hint Line (UX-010: accurate per question type) */}
              <div className="es-pr-shortcuts-bar" aria-label="Phím tắt bàn phím">
                {activeQuestion.questionType === 'written_code' ? (
                  <span>
                    <kbd className="es-pr-kbd">Tab</kbd> thụt lề · <kbd className="es-pr-kbd">Esc</kbd>{' '}
                    thoát ô nhập
                  </span>
                ) : activeQuestion.questionType === 'short_answer' ? (
                  <span>
                    <kbd className="es-pr-kbd">Enter</kbd> kiểm tra đáp án
                  </span>
                ) : activeRenderedOptions.length >= 2 ? (
                  <>
                    {activeRenderedOptions.length > 6 ? (
                      <span>
                        <kbd className="es-pr-kbd">1</kbd>–
                        <kbd className="es-pr-kbd">
                          {Math.min(9, activeRenderedOptions.length)}
                        </kbd>{' '}
                        chọn đáp án
                      </span>
                    ) : (
                      <span>
                        <kbd className="es-pr-kbd">A</kbd>–
                        <kbd className="es-pr-kbd">
                          {getDisplayOptionLetter(activeRenderedOptions.length - 1)}
                        </kbd>{' '}
                        chọn đáp án
                      </span>
                    )}
                    <span>
                      <kbd className="es-pr-kbd">Enter</kbd> kiểm tra
                    </span>
                  </>
                ) : null}
                <span>
                  <kbd className="es-pr-kbd">←</kbd> <kbd className="es-pr-kbd">→</kbd> chuyển câu
                </span>
                {activeHintsSorted.length > 0 ? (
                  <span>
                    <kbd className="es-pr-kbd">H</kbd> gợi ý
                  </span>
                ) : null}
                <span>
                  <kbd className="es-pr-kbd">B</kbd> đánh dấu
                </span>
                <span>
                  <kbd className="es-pr-kbd">Z</kbd> tập trung
                </span>
              </div>
            </>
          )}
        </div>
        </SourceViewerSplitLayout>
      </div>

      {/* Slide-Over Filter Drawer */}
      <FilterDrawer
        open={filterDrawerOpen}
        subjectId={subjectId}
        filters={filters}
        onChangeFilters={setFilters}
        onClearRoadmapDay={handleDismissRoadmapScope}
        onClearAll={handleClearFilters}
        activeFilterCount={activeFilterCount}
        hasRoadmapDay={Boolean(roadmapDay)}
        totalBankCount={totalBankCount}
        filteredCount={filteredQuestions.length}
        attemptedCount={queueStats.attempted}
        facetCounts={facetCounts}
        chapters={pack.chapters}
        availableTopics={availableTopics}
        exams={pack.exams}
        semesters={packLookups.semesters}
        topicsById={packLookups.topicsById}
        shuffleOptions={shuffleOptions}
        onToggleShuffle={() => setShuffleOptions((prev) => !prev)}
        onClose={() => setFilterDrawerOpen(false)}
      />

      {/* Compact Source & Question Info Dialog */}
      <QuestionInfoModal
        open={infoModalOpen}
        question={activeQuestion}
        subjectId={subjectId}
        chapterText={activeChapterHeading}
        topicText={activeTopicTitle}
        examsById={packLookups.examsById}
        materialsById={packLookups.materialsById}
        lessonsById={packLookups.lessonsById}
        returnTo={currentReturnTo}
        returnLabel={currentReturnLabel}
        onOpenSource={(ref) => {
          setInfoModalOpen(false);
          sourceViewer.openForQuestion(activeQuestionSources, ref);
        }}
        onClose={() => setInfoModalOpen(false)}
      />

      {/* Question Jump Drawer */}
      <QuestionJumpDrawer
        open={jumpDrawerOpen}
        questions={filteredQuestions}
        activeQuestionId={activeQuestionId}
        progressByQ={progressByQ}
        draftsByQ={draftsByQ}
        bookmarksByQ={bookmarksByQ}
        onSelect={handleSelectQuestion}
        onClose={() => setJumpDrawerOpen(false)}
      />

      {/* Confirm before revealing Level 3 deep hint */}
      <ConfirmModal
        open={confirmHint3Open}
        title="Mở gợi ý mức 3 (chuyên sâu)?"
        description="Gợi ý mức 3 đi rất sát hướng giải và có thể làm lộ đáp án. Bạn có muốn mở ngay không?"
        confirmLabel="Mở gợi ý mức 3"
        cancelLabel="Tự suy nghĩ thêm"
        tone="default"
        onConfirm={() => {
          setConfirmHint3Open(false);
          commitRevealHintLevel(3);
        }}
        onCancel={() => setConfirmHint3Open(false)}
      />

      {/* Local Issue Report Modal */}
      <IssueReportModal
        open={reportModalOpen}
        question={activeQuestion}
        onClose={() => setReportModalOpen(false)}
        onSubmitted={() => {
          pushToast({
            tone: 'success',
            title: 'Đã lưu báo cáo lỗi cục bộ',
            description: 'Báo cáo được lưu trên trình duyệt và đi kèm khi xuất sao lưu trong Cài đặt.',
          });
        }}
      />
    </div>
  );
}
