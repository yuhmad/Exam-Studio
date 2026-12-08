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
  CalendarDays,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Eye,
  EyeOff,
  Flag,
  HelpCircle,
  LayoutGrid,
  Lightbulb,
  NotebookPen,
  RotateCcw,
  Scale,
  Search,
  Shuffle,
  SlidersHorizontal,
  Sparkles,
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
import {
  computePracticeFacetCounts,
  createPracticeFilterContext,
  filterPracticeQuestions,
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
  type BookmarkRecord,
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
  type SharedContext,
  type SubjectId,
  type VerificationStatus,
} from '@/core/types';
import {
  hashStringToSeed,
  isEditableTarget,
  seededShuffle,
} from '@/core/utils';
import { db, makeScopedId } from '@/storage';
import { IssueReportModal } from './IssueReportModal';
import { QuestionCard, getDisplayOptionLetter } from './QuestionCard';
import './practice.css';

type HintLevel = 0 | 1 | 2 | 3;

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
  verificationStatus: '',
  progressFilter: 'ALL',
  hasFigureOnly: false,
  hasFormulaOnly: false,
  searchQuery: '',
};

const VALID_QUESTION_TYPES: ReadonlySet<string> = new Set<QuestionType>([
  'single_choice',
  'multiple_choice',
  'true_false',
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

const VERIFICATION_OPTIONS: readonly { value: VerificationStatus; label: string }[] = [
  { value: 'VERIFIED', label: 'Đã xác minh (VERIFIED)' },
  { value: 'PROVISIONAL', label: 'Tạm thời (PROVISIONAL)' },
  { value: 'CONFLICTING', label: 'Mâu thuẫn (CONFLICTING)' },
  { value: 'UNVERIFIED', label: 'Chưa xác minh (UNVERIFIED)' },
];

const DIFFICULTY_OPTIONS: readonly { value: Difficulty; label: string }[] = [
  { value: 'FOUNDATION', label: 'Cơ bản' },
  { value: 'STANDARD', label: 'Trung bình' },
  { value: 'ADVANCED', label: 'Nâng cao' },
  { value: 'UNCLASSIFIED', label: 'Chưa phân loại' },
];

const QUESTION_TYPE_OPTIONS: readonly { value: QuestionType; label: string }[] = [
  { value: 'single_choice', label: 'Chọn 1 đáp án' },
  { value: 'multiple_choice', label: 'Chọn nhiều đáp án' },
  { value: 'true_false', label: 'Đúng / Sai' },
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
  ungraded_conflicting: 'Nguồn mâu thuẫn (không chấm)',
  ungraded_unverified: 'Chưa xác minh (không chấm)',
  invalid_input: 'Dữ liệu cũ không hợp lệ',
};

const MAX_MISTAKE_HISTORY = 30;
const SCRATCHPAD_DEBOUNCE_MS = 350;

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

  const filters: PracticeFilterState = {
    chapterId: rawChapter,
    topicId: rawTopic,
    questionType: VALID_QUESTION_TYPES.has(rawType) ? (rawType as QuestionType) : '',
    sourceType,
    examId: rawExam,
    semester: rawSemester,
    difficulty: VALID_DIFFICULTIES.has(rawDiff) ? (rawDiff as Difficulty) : '',
    verificationStatus: VALID_VERIFICATION_STATUSES.has(rawStatus)
      ? (rawStatus as VerificationStatus)
      : '',
    progressFilter,
    hasFigureOnly: rawFigure === '1' || rawFigure === 'true',
    hasFormulaOnly: rawFormula === '1' || rawFormula === 'true',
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
    verificationStatus: VALID_VERIFICATION_STATUSES.has(vStatus)
      ? (vStatus as VerificationStatus)
      : '',
    progressFilter: validProgress.has(pFilter)
      ? (pFilter as PracticeProgressFilter)
      : 'ALL',
    hasFigureOnly: bool('hasFigureOnly'),
    hasFormulaOnly: bool('hasFormulaOnly'),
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
  if (filters.verificationStatus) next.set('status', filters.verificationStatus);
  if (filters.difficulty) next.set('difficulty', filters.difficulty);
  if (filters.questionType) next.set('type', filters.questionType);
  if (filters.hasFigureOnly) next.set('figure', '1');
  if (filters.hasFormulaOnly) next.set('formula', '1');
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
  if (filters.verificationStatus) count += 1;
  if (filters.progressFilter !== 'ALL') count += 1;
  if (filters.hasFigureOnly) count += 1;
  if (filters.hasFormulaOnly) count += 1;
  if (filters.searchQuery.trim()) count += 1;
  return count;
}

function countAdvancedFilters(filters: PracticeFilterState): number {
  let count = 0;
  if (filters.chapterId) count += 1;
  if (filters.topicId) count += 1;
  if (filters.questionType) count += 1;
  if (filters.examId) count += 1;
  if (filters.semester) count += 1;
  if (filters.difficulty) count += 1;
  if (filters.verificationStatus) count += 1;
  if (filters.progressFilter !== 'ALL') count += 1;
  if (filters.hasFigureOnly) count += 1;
  if (filters.hasFormulaOnly) count += 1;
  if (
    filters.sourceType === 'ORIGINAL_OTHER_SOURCE' ||
    filters.sourceType === 'ADAPTED_SOURCE'
  ) {
    count += 1;
  }
  return count;
}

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
              } else if (draft && draft.selectedOptionIds.length > 0) {
                tileClass = 'is-draft';
                statusText = 'Đã chọn nháp';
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

export function PracticePage() {
  const { subjectId: rawSubjectId } = useParams<{ subjectId: string }>();
  const subjectId = parseSubjectId(rawSubjectId);
  const location = useLocation();
  const [searchParams, setSearchParams] = useSearchParams();
  const { pushToast, dataVersion } = useApp();

  const { pack, loading: packLoading, error: packError, retry: retryPack } =
    useSubjectPack(subjectId);

  const searchInputId = useId();
  const chapterSelectId = useId();
  const topicSelectId = useId();
  const sourceSelectId = useId();
  const examSelectId = useId();
  const semesterSelectId = useId();
  const typeSelectId = useId();
  const difficultySelectId = useId();
  const progressSelectId = useId();
  const verificationSelectId = useId();
  const scratchpadId = useId();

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
  const [advancedOpen, setAdvancedOpen] = useState(false);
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

  // Overlays
  const [jumpDrawerOpen, setJumpDrawerOpen] = useState(false);
  const [reportModalOpen, setReportModalOpen] = useState(false);
  const [confirmHint3Open, setConfirmHint3Open] = useState(false);

  // Stale async request guard (`REG-003`), URL sync refs & scratchpad debounce refs
  const dbRequestIdRef = useRef(0);
  const searchParamsSnapshotRef = useRef(searchParams.toString());
  searchParamsSnapshotRef.current = searchParams.toString();
  const prevUrlSearchRef = useRef(searchParams.toString());
  const pendingUrlSearchesRef = useRef<Set<string>>(new Set());

  const pendingScratchpadRef = useRef<{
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

  // Flush scratchpad on unmount
  useEffect(() => {
    return () => {
      flushPendingScratchpad();
    };
  }, [flushPendingScratchpad]);

  // Synchronous reset whenever `subjectId` changes — prevents cross-subject leakage
  useEffect(() => {
    flushPendingScratchpad();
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
    setAdvancedOpen(false);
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
  }, [subjectId, flushPendingScratchpad]);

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

    const semesters = Array.from(semestersSet).sort((a, b) => b.localeCompare(a));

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
      const parsed = parseUrlParams(urlParams, packLookups.questionIdSet, subjectId);

      let initialFilters = DEFAULT_FILTERS;
      let initialActiveId: string | null = null;
      let initialRoadmapDay: string | null = null;
      let restored = false;

      if (parsed.hasExplicitParams) {
        initialFilters = parsed.filters;
        initialActiveId = parsed.targetQuestionId;
        initialRoadmapDay = parsed.roadmapDay;
        if (countAdvancedFilters(initialFilters) > 0) {
          setAdvancedOpen(true);
        }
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
        if (countAdvancedFilters(restoredFilters) > 0) {
          setAdvancedOpen(true);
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
    return filterPracticeQuestions(pack.questions, engineCriteria, filterContext);
  }, [pack, subjectId, engineCriteria, filterContext]);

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
    );
    setFilters(parsed.filters);
    setRoadmapDay(parsed.roadmapDay);
    setActiveQuestionId(parsed.targetQuestionId);
    if (countAdvancedFilters(parsed.filters) > 0) {
      setAdvancedOpen(true);
    }
  }, [isHydrated, subjectId, currentSearchStr, packLookups.questionIdSet]);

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
        filters: { ...filters },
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
    ? (scratchpadModeByQ[activeQuestion.id] ?? 'collapsed')
    : 'collapsed';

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
  const advancedFilterCount = useMemo(() => countAdvancedFilters(filters), [filters]);

  // ---- Navigation & Filter Actions ----
  const handleSelectQuestion = useCallback(
    (questionId: string) => {
      flushPendingScratchpad();
      setActiveQuestionId(questionId);
    },
    [flushPendingScratchpad],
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

  // ---- Check Answer + Progress + Honest Mistake Logging ----
  const handleCheckAnswer = useCallback(async () => {
    if (!subjectId || !activeQuestion) return;
    const q = activeQuestion;
    const selectedIds = draftsByQ[q.id]?.selectedOptionIds ?? [];

    if (selectedIds.length === 0) {
      pushToast({
        tone: 'warning',
        title: 'Chưa chọn đáp án',
        description: 'Hãy chọn ít nhất một phương án trước khi kiểm tra.',
      });
      return;
    }

    const result = gradeQuestion(q, selectedIds);
    const now = Date.now();
    const persistedVerdict: QuestionCheckVerdict | undefined =
      result.verdict === 'unanswered' ? undefined : result.verdict;

    const existingDraft = draftsByQ[q.id] ?? createEmptyDraft(subjectId, q, now);
    const nextDraft: QuestionDraftRecord = {
      ...existingDraft,
      selectedOptionIds: result.selectedOptionIds,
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
    }
  }, [subjectId, activeQuestion, draftsByQ, progressByQ, mistakesByQ, pushToast]);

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
      if (reportModalOpen || jumpDrawerOpen || confirmHint3Open) return;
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

      // A-F or 1-6 -> toggle displayed option at index 0..5
      let optionIdx = -1;
      if (upper >= 'A' && upper <= 'F') {
        optionIdx = upper.charCodeAt(0) - 65;
      } else if (key >= '1' && key <= '6') {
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
    confirmHint3Open,
    handlePrev,
    handleNext,
    handleRequestNextHint,
    handleToggleBookmark,
    handleCheckAnswer,
    handleChangeSelection,
  ]);

  // ---- Invalid Subject Route ----
  if (!subjectId) {
    return (
      <div className="es-pr-page">
        <EmptyState
          title="Không tìm thấy học phần"
          description="Mã học phần không hợp lệ. Exam Studio v1.0.0 hỗ trợ IT3190, IT3180 và IT3120."
          action={
            <Link className="es-pr-btn es-pr-btn--primary" to={routes.home()}>
              Về trang chủ
            </Link>
          }
        />
      </div>
    );
  }

  const subjectMeta = SUBJECT_REGISTRY[subjectId];

  if (packLoading || (pack && !isHydrated && dbLoading)) {
    return (
      <div className="es-pr-page">
        <div className="es-pr-topbar">
          <div className="es-pr-heading-group">
            <h1 className="es-pr-title">Luyện trắc nghiệm · {subjectMeta.courseCode}</h1>
            <p className="es-pr-subtitle">Đang tải ngân hàng câu hỏi và khôi phục tiến độ cục bộ...</p>
          </div>
        </div>
        <LoadingSkeleton variant="question" label="Đang tải câu hỏi luyện tập" />
      </div>
    );
  }

  if (packError || !pack) {
    return (
      <div className="es-pr-page">
        <div className="es-pr-topbar">
          <div className="es-pr-heading-group">
            <h1 className="es-pr-title">Luyện trắc nghiệm · {subjectMeta.courseCode}</h1>
            <p className="es-pr-subtitle">{subjectMeta.nameVi}</p>
          </div>
        </div>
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

  return (
    <div className="es-pr-page" data-subject-scope={subjectId}>
      {/* Top Heading Bar */}
      <header className="es-pr-topbar">
        <div className="es-pr-heading-group">
          <h1 className="es-pr-title">Luyện trắc nghiệm · {subjectMeta.courseCode}</h1>
          <p className="es-pr-subtitle">
            {subjectMeta.nameVi} — tự động lưu nháp cục bộ, chấm điểm trung thực theo 4 mức xác minh.
          </p>
        </div>

        <div className="es-pr-topbar-actions">
          <button
            type="button"
            className={`es-pr-btn ${shuffleOptions ? 'es-pr-btn--tint' : ''}`}
            aria-pressed={shuffleOptions}
            onClick={() => setShuffleOptions((prev) => !prev)}
            title="Xáo thứ tự phương án A–D tất định theo mã câu (tự bỏ qua câu cấm xáo trộn)"
          >
            <Shuffle size={15} aria-hidden="true" />
            <span>{shuffleOptions ? 'Đang xáo A–D' : 'Xáo thứ tự A–D'}</span>
          </button>

          <button
            type="button"
            className="es-pr-btn"
            onClick={() => setJumpDrawerOpen(true)}
            disabled={filteredQuestions.length === 0}
          >
            <LayoutGrid size={15} aria-hidden="true" />
            <span>Bảng câu hỏi ({filteredQuestions.length})</span>
          </button>
        </div>
      </header>

      {/* Roadmap Day Scope Banner (FP-054 / REG-011) */}
      {roadmapDay ? (
        <div
          className="es-pr-banner es-pr-banner--roadmap"
          role="status"
          data-roadmap-day={roadmapDay}
        >
          <span className="es-pr-banner-text">
            <CalendarDays size={15} aria-hidden="true" />
            <span>
              Đang luyện theo Lộ trình — <strong>Ngày {roadmapDay}</strong>
              {filters.chapterId && packLookups.chaptersById.get(filters.chapterId)
                ? ` · ${packLookups.chaptersById.get(filters.chapterId)?.title}`
                : ''}
              {filters.topicId && packLookups.topicsById.get(filters.topicId)
                ? ` › ${packLookups.topicsById.get(filters.topicId)?.title}`
                : ''}
            </span>
          </span>
          <span className="es-pr-banner-actions">
            <Link
              className="es-pr-btn es-pr-btn--sm es-pr-banner-link"
              to={routes.subjectRoadmap(subjectId)}
            >
              <ArrowLeft size={13} aria-hidden="true" />
              <span>Quay về Lộ trình</span>
            </Link>
            <button
              type="button"
              className="es-pr-btn es-pr-btn--ghost es-pr-btn--sm"
              aria-label={`Xóa phạm vi Lộ trình Ngày ${roadmapDay}`}
              title="Bỏ nhãn ngày lộ trình khỏi URL (giữ nguyên bộ lọc và câu hiện tại)"
              onClick={handleDismissRoadmapScope}
            >
              <X size={14} aria-hidden="true" />
            </button>
          </span>
        </div>
      ) : null}

      {/* Session Restored Banner */}
      {sessionRestoreBanner ? (
        <div className="es-pr-banner" role="status">
          <span className="es-pr-banner-text">
            <Sparkles size={15} aria-hidden="true" />
            <span>
              Đã khôi phục phiên luyện tập trước đó ({subjectMeta.courseCode}).
            </span>
          </span>
          <span className="es-pr-banner-actions">
            <button
              type="button"
              className="es-pr-btn es-pr-btn--sm"
              onClick={handleResetSession}
            >
              Bắt đầu lại
            </button>
            <button
              type="button"
              className="es-pr-btn es-pr-btn--ghost es-pr-btn--sm"
              aria-label="Đóng thông báo khôi phục phiên"
              onClick={() => setSessionRestoreBanner(false)}
            >
              <X size={14} aria-hidden="true" />
            </button>
          </span>
        </div>
      ) : null}

      {/* Multi-Facet Collapsible Filter Bar */}
      <section className="es-pr-filters" aria-label="Bộ lọc câu hỏi luyện tập">
        <div className="es-pr-quick-row">
          <div className="es-pr-pills" role="group" aria-label="Lọc nhanh theo nguồn">
            <button
              type="button"
              className={`es-pr-pill ${filters.sourceType === '' ? 'is-active' : ''}`}
              aria-pressed={filters.sourceType === ''}
              onClick={() => setFilters((prev) => ({ ...prev, sourceType: '' }))}
            >
              <span>Tất cả</span>
              <span className="es-pr-pill-count">
                {facetCounts
                  ? Object.values(facetCounts.bySourceType).reduce((a, b) => a + b, 0)
                  : totalBankCount}
              </span>
            </button>

            <button
              type="button"
              className={`es-pr-pill ${filters.sourceType === 'ORIGINAL_FINAL_EXAM' ? 'is-active' : ''}`}
              aria-pressed={filters.sourceType === 'ORIGINAL_FINAL_EXAM'}
              onClick={() =>
                setFilters((prev) => ({
                  ...prev,
                  sourceType:
                    prev.sourceType === 'ORIGINAL_FINAL_EXAM' ? '' : 'ORIGINAL_FINAL_EXAM',
                }))
              }
            >
              <span>Đề thi thật</span>
              <span className="es-pr-pill-count">
                {facetCounts?.bySourceType.ORIGINAL_FINAL_EXAM ?? 0}
              </span>
            </button>

            <button
              type="button"
              className={`es-pr-pill ${filters.sourceType === 'ORIGINAL_QUIZ' ? 'is-active' : ''}`}
              aria-pressed={filters.sourceType === 'ORIGINAL_QUIZ'}
              onClick={() =>
                setFilters((prev) => ({
                  ...prev,
                  sourceType: prev.sourceType === 'ORIGINAL_QUIZ' ? '' : 'ORIGINAL_QUIZ',
                }))
              }
            >
              <span>Quiz LMS</span>
              <span className="es-pr-pill-count">
                {facetCounts?.bySourceType.ORIGINAL_QUIZ ?? 0}
              </span>
            </button>

            <button
              type="button"
              className={`es-pr-pill ${filters.sourceType === 'GENERATED_PRACTICE' ? 'is-active' : ''}`}
              aria-pressed={filters.sourceType === 'GENERATED_PRACTICE'}
              onClick={() =>
                setFilters((prev) => ({
                  ...prev,
                  sourceType:
                    prev.sourceType === 'GENERATED_PRACTICE' ? '' : 'GENERATED_PRACTICE',
                }))
              }
            >
              <span>Tự biên soạn</span>
              <span className="es-pr-pill-count">
                {facetCounts?.bySourceType.GENERATED_PRACTICE ?? 0}
              </span>
            </button>
          </div>

          <div className="es-pr-search-group">
            <div className="es-pr-search-box">
              <Search size={15} className="es-pr-search-icon" aria-hidden="true" />
              <label htmlFor={searchInputId} className="sr-only">
                Tìm kiếm câu hỏi (hỗ trợ không dấu tiếng Việt)
              </label>
              <input
                id={searchInputId}
                type="search"
                className="es-pr-search-input"
                value={filters.searchQuery}
                onChange={(e) =>
                  setFilters((prev) => ({ ...prev, searchQuery: e.target.value }))
                }
                placeholder="Tìm từ khóa, thẻ, mã câu..."
              />
              {filters.searchQuery ? (
                <button
                  type="button"
                  className="es-pr-search-clear"
                  aria-label="Xóa từ khóa tìm kiếm"
                  onClick={() => setFilters((prev) => ({ ...prev, searchQuery: '' }))}
                >
                  <X size={14} aria-hidden="true" />
                </button>
              ) : null}
            </div>

            <button
              type="button"
              className={`es-pr-btn es-pr-btn--sm ${advancedOpen ? 'es-pr-btn--tint' : ''}`}
              aria-expanded={advancedOpen}
              onClick={() => setAdvancedOpen((prev) => !prev)}
            >
              <SlidersHorizontal size={14} aria-hidden="true" />
              <span>Bộ lọc</span>
              {advancedFilterCount > 0 ? (
                <span className="es-pr-filter-badge">{advancedFilterCount}</span>
              ) : null}
            </button>

            {activeFilterCount > 0 ? (
              <button
                type="button"
                className="es-pr-btn es-pr-btn--ghost es-pr-btn--sm"
                onClick={handleClearFilters}
              >
                <X size={14} aria-hidden="true" />
                <span>Xóa bộ lọc</span>
              </button>
            ) : null}
          </div>
        </div>

        {/* Collapsible Advanced Facets */}
        {advancedOpen ? (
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
                  setRoadmapDay(null);
                  setFilters((prev) => {
                    const topicStillValid =
                      !prev.topicId ||
                      !nextChapter ||
                      packLookups.topicsById.get(prev.topicId)?.chapterId === nextChapter;
                    return {
                      ...prev,
                      chapterId: nextChapter,
                      topicId: topicStillValid ? prev.topicId : '',
                    };
                  });
                }}
              >
                <option value="">Tất cả chương</option>
                {pack.chapters.map((ch) => (
                  <option key={ch.id} value={ch.id}>
                    {ch.code ? `${ch.code} · ` : ''}
                    {ch.title} ({facetCounts?.byChapter[ch.id] ?? 0})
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
                  setFilters((prev) => ({ ...prev, topicId: e.target.value }))
                }
              >
                <option value="">Tất cả chủ đề</option>
                {availableTopics.map((tp) => (
                  <option key={tp.id} value={tp.id}>
                    {tp.title} ({facetCounts?.byTopic[tp.id] ?? 0})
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
                  setFilters((prev) => ({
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
                Mức độ xác minh đáp án
              </label>
              <select
                id={verificationSelectId}
                className="es-pr-select"
                value={filters.verificationStatus}
                onChange={(e) =>
                  setFilters((prev) => ({
                    ...prev,
                    verificationStatus: e.target.value as VerificationStatus | '',
                  }))
                }
              >
                <option value="">Tất cả mức xác minh</option>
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
                  setFilters((prev) => ({
                    ...prev,
                    sourceType: e.target.value as QuestionSourceType | '',
                  }))
                }
              >
                <option value="">Tất cả nguồn</option>
                {SOURCE_TYPE_OPTIONS.map((opt) => (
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
                  setRoadmapDay(null);
                  setFilters((prev) => ({ ...prev, examId: e.target.value }));
                }}
              >
                <option value="">Tất cả đề gốc</option>
                {pack.exams.map((ex) => (
                  <option key={ex.id} value={ex.id}>
                    {ex.semester} · {ex.title} ({facetCounts?.byExamId[ex.id] ?? 0})
                  </option>
                ))}
              </select>
            </div>

            {packLookups.semesters.length > 0 ? (
              <div className="es-pr-facet-field">
                <label className="es-pr-facet-label" htmlFor={semesterSelectId}>
                  Học kỳ
                </label>
                <select
                  id={semesterSelectId}
                  className="es-pr-select"
                  value={filters.semester}
                  onChange={(e) =>
                    setFilters((prev) => ({ ...prev, semester: e.target.value }))
                  }
                >
                  <option value="">Tất cả học kỳ</option>
                  {packLookups.semesters.map((sem) => (
                    <option key={sem} value={sem}>
                      {sem} ({facetCounts?.bySemester[sem] ?? 0})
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
                  setFilters((prev) => ({
                    ...prev,
                    questionType: e.target.value as QuestionType | '',
                  }))
                }
              >
                <option value="">Tất cả dạng</option>
                {QUESTION_TYPE_OPTIONS.map((opt) => (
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
                  setFilters((prev) => ({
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

            <div className="es-pr-facet-field es-pr-facet-field--wide">
              <span className="es-pr-facet-label">Thuộc tính nội dung</span>
              <div className="es-pr-pills">
                <button
                  type="button"
                  className={`es-pr-pill ${filters.hasFigureOnly ? 'is-active' : ''}`}
                  aria-pressed={filters.hasFigureOnly}
                  onClick={() =>
                    setFilters((prev) => ({
                      ...prev,
                      hasFigureOnly: !prev.hasFigureOnly,
                    }))
                  }
                >
                  <span>Có hình / UML</span>
                  <span className="es-pr-pill-count">{facetCounts?.withFigure ?? 0}</span>
                </button>

                <button
                  type="button"
                  className={`es-pr-pill ${filters.hasFormulaOnly ? 'is-active' : ''}`}
                  aria-pressed={filters.hasFormulaOnly}
                  onClick={() =>
                    setFilters((prev) => ({
                      ...prev,
                      hasFormulaOnly: !prev.hasFormulaOnly,
                    }))
                  }
                >
                  <span>Có công thức toán</span>
                  <span className="es-pr-pill-count">{facetCounts?.withFormula ?? 0}</span>
                </button>
              </div>
            </div>
          </div>
        ) : null}

        {/* Summary & Thin Progress Bar */}
        <div className="es-pr-summary-strip">
          <span>
            Hiển thị <strong>{filteredQuestions.length}</strong> / {totalBankCount} câu hỏi
            {activeIndex >= 0 ? ` · Đang xem câu ${activeIndex + 1}` : ''}
          </span>
          <div className="es-pr-summary-stats">
            <span>
              Đã làm: <strong>{queueStats.attempted}</strong>/{queueStats.total} ({progressPercent}%)
            </span>
            <span>
              Đúng (xác minh): <strong>{queueStats.verifiedCorrect}</strong>
            </span>
            <span>
              Sai (xác minh): <strong>{queueStats.verifiedWrong}</strong>
            </span>
          </div>
        </div>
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
      </section>

      {/* Main Full-Width Stage (zero shrink on 0 results — REG-005) */}
      <div className="es-pr-stage">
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
            description="Hãy nới lỏng tiêu chí lọc hoặc xóa bộ lọc để xem lại toàn bộ ngân hàng câu hỏi của môn học."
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
            {/* Reusable QuestionCard */}
            <QuestionCard
              question={activeQuestion}
              sharedContext={activeSharedContext}
              mode="practice"
              selectedOptionIds={activeSelectedIds}
              onChangeSelection={handleChangeSelection}
              gradeResult={activeGrade}
              showSolution={activeShowSolution}
              displayOptions={activeRenderedOptions}
              optionsShuffled={activeOptionsShuffled}
              questionNumberLabel={`Câu ${activeIndex + 1} / ${filteredQuestions.length}`}
              chapterLabel={
                activeChapter
                  ? `${activeChapter.code ? `${activeChapter.code} · ` : ''}${activeChapter.title}`
                  : undefined
              }
              topicLabel={activeTopic?.title}
              materialsById={packLookups.materialsById}
              lessonsById={packLookups.lessonsById}
              examsById={packLookups.examsById}
              returnTo={currentReturnTo}
              returnLabel={currentReturnLabel}
              isBookmarked={activeIsBookmarked}
              staleContractNote={
                activeStaleness
                  ? `${activeStaleness.reasonVi} Nhấn "Làm lại câu này" để lưu trữ đáp án cũ và làm lại theo phiên bản mới.`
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
                <>
                  <button
                    type="button"
                    className={`es-pr-btn es-pr-btn--sm ${activeIsBookmarked ? 'es-pr-btn--bookmarked' : ''}`}
                    aria-pressed={activeIsBookmarked}
                    onClick={() => void handleToggleBookmark()}
                    title="Đánh dấu ôn lại (phím B)"
                  >
                    {activeIsBookmarked ? (
                      <BookmarkCheck size={14} aria-hidden="true" />
                    ) : (
                      <Bookmark size={14} aria-hidden="true" />
                    )}
                    <span>{activeIsBookmarked ? 'Đã lưu' : 'Đánh dấu'}</span>
                  </button>

                  <button
                    type="button"
                    className="es-pr-btn es-pr-btn--sm"
                    onClick={handleRetryQuestion}
                    title="Đặt lại lựa chọn và gợi ý của câu này (giữ lịch sử sổ lỗi)"
                  >
                    <RotateCcw size={14} aria-hidden="true" />
                    <span>Làm lại</span>
                  </button>

                  <button
                    type="button"
                    className="es-pr-btn es-pr-btn--ghost es-pr-btn--sm"
                    onClick={() => setReportModalOpen(true)}
                    title="Gửi báo cáo lỗi nội dung/đáp án (lưu cục bộ)"
                  >
                    <Flag size={14} aria-hidden="true" />
                    <span>Báo lỗi</span>
                  </button>
                </>
              }
            />

            {/* Reopen buttons when decoupled panels were closed (`REG-002`) */}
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

            {/* Incremental Hints CollapsiblePanel (decoupled from revealedHintLevel — REG-002) */}
            {revealedHints.length > 0 && activeHintPanelMode !== 'closed' ? (
              <CollapsiblePanel
                mode={activeHintPanelMode}
                onModeChange={(next) =>
                  setHintPanelModeByQ((prev) => ({
                    ...prev,
                    [activeQuestion.id]: next,
                  }))
                }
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

            {/* Optional Personal Scratchpad (saved to Dexie draft) */}
            <CollapsiblePanel
              mode={activeScratchpadMode === 'closed' ? 'collapsed' : activeScratchpadMode}
              onModeChange={(next) =>
                setScratchpadModeByQ((prev) => ({
                  ...prev,
                  [activeQuestion.id]: next === 'closed' ? 'collapsed' : next,
                }))
              }
              title="Nháp & ghi chú tính tay"
              subtitle={
                activeDraft?.scratchpad.trim()
                  ? `Đã lưu nháp (${activeDraft.scratchpad.length} ký tự)`
                  : 'Tự động lưu cục bộ theo từng câu'
              }
              icon={<NotebookPen size={16} aria-hidden="true" />}
              tone="default"
              collapsible
              closable={false}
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
                placeholder="Ghi lại các bước tính toán, loại trừ phương án hoặc mẹo nhớ của riêng bạn..."
              />
              <div className="es-pr-scratchpad-foot">
                <span>Nháp được giữ nguyên khi chuyển câu hoặc tải lại trang.</span>
                <span>{activeDraft?.scratchpad.length ?? 0} ký tự</span>
              </div>
            </CollapsiblePanel>

            {/* Primary Practice Action Bar */}
            <div className="es-pr-actions" role="toolbar" aria-label="Thao tác luyện tập">
              <div className="es-pr-actions-group">
                <button
                  type="button"
                  className="es-pr-btn"
                  onClick={handlePrev}
                  disabled={activeIndex <= 0}
                  title="Câu trước (←)"
                >
                  <ChevronLeft size={16} aria-hidden="true" />
                  <span>Câu trước</span>
                </button>
                <button
                  type="button"
                  className="es-pr-btn"
                  onClick={handleNext}
                  disabled={activeIndex >= filteredQuestions.length - 1}
                  title="Câu tiếp (→)"
                >
                  <span>Câu tiếp</span>
                  <ChevronRight size={16} aria-hidden="true" />
                </button>
              </div>

              <div className="es-pr-actions-group">
                {activeHintsSorted.length > 0 ? (
                  <button
                    type="button"
                    className="es-pr-btn"
                    onClick={handleRequestNextHint}
                    title="Mở gợi ý tiếp theo (phím H)"
                  >
                    <Lightbulb size={15} aria-hidden="true" />
                    <span>
                      {nextHint
                        ? `Gợi ý tiếp theo (${revealedHints.length}/${activeHintsSorted.length})`
                        : `Xem gợi ý (${activeHintsSorted.length}/${activeHintsSorted.length})`}
                    </span>
                  </button>
                ) : null}

                <button
                  type="button"
                  className="es-pr-btn"
                  onClick={handleToggleSolution}
                  disabled={Boolean(activeGrade)}
                  title={
                    activeGrade
                      ? 'Đã hiển thị lời giải sau khi kiểm tra đáp án'
                      : 'Xem đáp án và lời giải mà không ghi điểm sai'
                  }
                >
                  {activeShowSolution ? (
                    <EyeOff size={15} aria-hidden="true" />
                  ) : (
                    <Eye size={15} aria-hidden="true" />
                  )}
                  <span>{activeShowSolution ? 'Ẩn lời giải' : 'Xem lời giải'}</span>
                </button>

                <button
                  type="button"
                  className="es-pr-btn es-pr-btn--primary"
                  onClick={() => void handleCheckAnswer()}
                  disabled={activeSelectedIds.length === 0}
                  title="Kiểm tra đáp án (phím Enter)"
                >
                  <CheckCircle2 size={15} aria-hidden="true" />
                  <span>Kiểm tra đáp án</span>
                </button>
              </div>
            </div>

            {/* Subtle Desktop Keyboard Shortcuts Legend */}
            <div className="es-pr-shortcuts-bar" aria-label="Phím tắt bàn phím">
              <span>
                <kbd className="es-pr-kbd">A</kbd>–<kbd className="es-pr-kbd">
                  {getDisplayOptionLetter(Math.max(1, Math.min(5, activeRenderedOptions.length - 1)))}
                </kbd>{' '}
                hoặc <kbd className="es-pr-kbd">1</kbd>–
                <kbd className="es-pr-kbd">{Math.min(6, activeRenderedOptions.length)}</kbd> chọn đáp án
              </span>
              <span>
                <kbd className="es-pr-kbd">Enter</kbd> kiểm tra
              </span>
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
            </div>
          </>
        )}
      </div>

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
            description: 'Báo cáo được lưu trong IndexedDB và xuất kèm khi sao lưu JSON.',
          });
        }}
      />
    </div>
  );
}
