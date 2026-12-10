import { useEffect, useId, useMemo, useState, type ReactNode } from 'react';
import { Link, useInRouterContext } from 'react-router-dom';
import {
  AlertCircle,
  AlertTriangle,
  Bookmark,
  BookOpen,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Flag,
  HelpCircle,
  Info,
  Lightbulb,
  RotateCcw,
  Scale,
  Shuffle,
  XCircle,
} from 'lucide-react';
import { routes } from '@/app/routes';
import { CodeBlockView } from '@/components/CodeBlockView';
import { collectCodeBlocks } from '@/components/javaSyntax';
import {
  CollapsiblePanel,
  CollapsiblePanelReopenButton,
  type CollapsiblePanelMode,
} from '@/components/CollapsiblePanel';
import { FigureViewer } from '@/components/FigureViewer';
import { MathText } from '@/components/MathText';
import { ShortAnswerInput } from '@/components/ShortAnswerInput';
import { SourceLinkChip } from '@/components/SourceLinkChip';
import {
  DifficultyBadge,
  SourceTypeBadge,
  VerificationBadge,
} from '@/components/StatusBadge';
import { WrittenAnswerPanel } from '@/components/WrittenAnswerPanel';
import type { QuestionGradeResult } from '@/core/engine/grading';
import type {
  AnswerBasis,
  CodeBlock,
  FigureRef,
  Lesson,
  MaterialRecord,
  OriginalExam,
  Question,
  QuestionOption,
  QuestionSourceType,
  SelfCheckOutcome,
  SharedContext,
  SourceReference,
  TableData,
} from '@/core/types';
import {
  sanitizeStudentText,
  stripSubjectPrefix,
  UNCERTAIN_VERIFICATION_COPY,
} from '@/core/utils/studentText';
import './practice.css';

export type QuestionCardMode = 'practice' | 'exam' | 'review';

type LookupCollection<T> = Readonly<Record<string, T>> | ReadonlyMap<string, T>;

export interface QuestionCardProps {
  question: Question;
  sharedContext?: SharedContext | null;
  mode: QuestionCardMode;
  selectedOptionIds: readonly string[];
  onChangeSelection?: (nextOptionIds: string[]) => void;
  /** Raw text/code response for `short_answer` or `written_code` questions. */
  textAnswer?: string;
  onChangeTextAnswer?: (nextText: string) => void;
  /** Optional Enter-key submit handler for single-line `short_answer` in practice mode. */
  onSubmitShortAnswer?: () => void;
  /** Persisted self-check outcome & checked rubric IDs for `written_code` questions. */
  selfCheckOutcome?: SelfCheckOutcome;
  selfCheckRubricIds?: readonly string[];
  onSaveSelfCheck?: (outcome: SelfCheckOutcome, rubricIds: string[]) => void | Promise<void>;
  savingSelfCheck?: boolean;
  /** Autosave indicator for debounced text/code drafts. */
  draftSavedState?: 'idle' | 'saving' | 'saved';
  disabled?: boolean;
  /** Grade result from `gradeQuestion()`. Strictly ignored when `mode === 'exam'`. */
  gradeResult?: QuestionGradeResult | null;
  /** Reveals answer indicators and explanation panel in `practice` mode. Ignored in `exam`. */
  showSolution?: boolean;
  /** Optional option order (e.g. deterministic shuffle). Always graded strictly by `option.id`. */
  displayOptions?: readonly QuestionOption[];
  /** Indicates that `displayOptions` is currently shuffled relative to source order. */
  optionsShuffled?: boolean;
  /** Header prefix label, e.g. `"Câu 12"` or `"Câu 12 / 40"`. */
  questionNumberLabel?: string;
  /** Optional chapter/topic context labels rendered subtly in header. */
  chapterLabel?: string;
  topicLabel?: string;
  /** Optional lookup collections for materials, lessons, and original exams. */
  materialsById?: LookupCollection<MaterialRecord>;
  lessonsById?: LookupCollection<Lesson>;
  examsById?: LookupCollection<OriginalExam>;
  /** Safe in-app return path passed into `SourceLinkChip` `?returnTo=`. */
  returnTo?: string;
  returnLabel?: string;
  /** Optional click interceptor for opening a source reference inline (e.g. split PDF view). */
  onOpenSource?: (ref: SourceReference) => void;
  isBookmarked?: boolean;
  isFlagged?: boolean;
  /** Warning rendered when saved draft/progress uses an older `answerContractVersion` (`REG-013`). */
  staleContractNote?: string | null;
  /** Subtle notice rendered when options were modified after a previous check (`REG-008`). */
  previousCheckNote?: string | null;
  /** Controlled mode for the explanation `CollapsiblePanel` (`REG-002`). */
  explanationPanelMode?: CollapsiblePanelMode;
  onExplanationPanelModeChange?: (
    next: CollapsiblePanelMode,
    meta: { byKeyboard: boolean },
  ) => void;
  /** Default expanded state for attached `SharedContext` passage. */
  defaultContextExpanded?: boolean;
  /** Render a single-line quiet header optimized for focused practice (no badge row for VERIFIED). */
  compactHeader?: boolean;
  /** Collapse per-option breakdown behind a toggle button until requested. */
  collapseOptionAnalysisByDefault?: boolean;
  /** Sanitize internal QA/script audit tokens and hide script-audit chips in student views. */
  studentClean?: boolean;
  /** Semantic heading level for the explanation panel header (`h2` avoids heading skips under sr-only `h1`). */
  explanationHeadingLevel?: 'h2' | 'h3' | 'h4';
  /** Extra action controls rendered on the right side of the card header. */
  headerActions?: ReactNode;
  /** Primary action bar rendered directly below options and above hint/verdict/explanation panels. */
  actionSlot?: ReactNode;
  /** Secondary learning panels (e.g. reopen chips, hints) placed below `actionSlot` and above verdict/explanation. */
  aboveFeedbackSlot?: ReactNode;
  /** Optional slot rendered at the bottom of the card. */
  footerSlot?: ReactNode;
  className?: string;
}

const ANSWER_BASIS_LABEL: Record<AnswerBasis, string> = {
  OFFICIAL_KEY: 'Đáp án chính thức',
  LECTURER_SLIDE_PROOF: 'Chứng minh từ slide giảng viên',
  TEXTBOOK_OR_MATH_PROOF: 'Chứng minh từ giáo trình / toán học',
  EMBEDDED_LMS_KEY: 'Đáp án tích hợp trong quiz LMS',
  COMMUNITY_OR_STUDENT_KEY: 'Đáp án cộng đồng / sinh viên (tham khảo)',
  INDEPENDENT_SOLVE: 'Giải độc lập (chưa có đáp án chính thức)',
  CONFLICTING_SOURCES: 'Nhiều nguồn mâu thuẫn',
  NO_KEY_AVAILABLE: 'Chưa có đáp án xác nhận',
};

const QUESTION_TYPE_LABEL: Record<Question['questionType'], string> = {
  single_choice: 'Chọn một đáp án',
  multiple_choice: 'Chọn tất cả đáp án đúng',
  true_false: 'Đúng / Sai',
  short_answer: 'Trả lời ngắn',
  written_code: 'Tự luận / Viết mã (Tự chấm)',
};

const SHORT_SOURCE_TYPE_LABEL: Record<QuestionSourceType, string> = {
  ORIGINAL_FINAL_EXAM: 'Đề thi thật',
  ORIGINAL_QUIZ: 'Quiz LMS',
  ORIGINAL_OTHER_SOURCE: 'Tài liệu gốc khác',
  ADAPTED_SOURCE: 'Chuyển thể',
  GENERATED_PRACTICE: 'Tự biên soạn',
};

const BOILERPLATE_OPT_FIG_RE =
  /^(?:phương án minh họa(?:\s*\([\s\S]*\)|\s+theo hình đính kèm)?|sơ đồ phương án\s+[a-z0-9]+(?:\s*(?:\([\s\S]*\)|—[\s\S]*))?)\.?$/i;

function isBoilerplateOptionFigureText(raw: string): boolean {
  const trimmed = raw.trim();
  return trimmed.length === 0 || BOILERPLATE_OPT_FIG_RE.test(trimmed);
}

/**
 * Extends shared `sanitizeStudentText` to strip backtick-wrapped hex hashes
 * (e.g. `` `#8d15ad` ``) and internal Python/OCR/vector audit sentences from
 * default student-facing explanation views without altering stored pack records.
 */
function cleanStudentExplanationText(raw: string): string {
  let text = sanitizeStudentText(raw);
  if (!text) return '';
  text = text.replace(/\s*\(\s*`?#?[0-9a-f]{5,8}`?\s*\)/gi, '');
  text = text.replace(/\s*`#[0-9a-f]{5,8}`/gi, '');
  text = text.replace(
    /(?:^|(?<=[.!?]\s+))[^.!?\n]*(?:Kiểm chứng[^.!?\n]*Python|math-verification\.py|scriptVerified|Apple Vision OCR|PyMuPDF|vector-keys\.json|vector-outlined|vector nút|fill\s*=\s*#[0-9a-f]{3,8})[^.!?\n]*[.!?]?\s*/gi,
    '',
  );
  text = text.replace(/`?#[0-9a-f]{5,8}`?/gi, '');
  return text
    .replace(/\(\s*[,;·–—-]?\s*\)/g, '')
    .replace(/\s+([,.;:!?])/g, '$1')
    .replace(/([,(])\s*[,;]\s*/g, '$1')
    .replace(/[ \t]{2,}/g, ' ')
    .replace(/\n{3,}/g, '\n\n')
    .trim();
}

/**
 * Returns sequential uppercase display letter (`A`, `B`, `C`, ...) for rendered option index.
 */
// eslint-disable-next-line react-refresh/only-export-components
export function getDisplayOptionLetter(index: number): string {
  if (index >= 0 && index < 26) {
    return String.fromCharCode(65 + index);
  }
  return String(index + 1);
}

function lookupItem<T>(
  collection: LookupCollection<T> | undefined,
  key: string | undefined,
): T | undefined {
  if (!collection || !key) return undefined;
  if (collection instanceof Map) {
    return collection.get(key);
  }
  return (collection as Readonly<Record<string, T>>)[key];
}

function formatFigureSourceText(
  sourceRef: SourceReference | undefined,
  materialsById: LookupCollection<MaterialRecord> | undefined,
): string | undefined {
  if (!sourceRef) return undefined;
  const mat = lookupItem(materialsById, sourceRef.materialId);
  const title = mat?.displayTitle ?? sourceRef.materialId;
  const parts: string[] = [title];
  if (sourceRef.pdfPage !== undefined) {
    parts.push(`tr. ${sourceRef.pdfPage}`);
  } else if (sourceRef.printedPage) {
    parts.push(`tr. ${sourceRef.printedPage}`);
  }
  if (sourceRef.originalQuestionNumber) {
    const qn = sourceRef.originalQuestionNumber.trim();
    parts.push(/^(câu|q|bài)\b/i.test(qn) ? qn : `Câu ${qn}`);
  }
  return parts.join(' · ');
}

function StructuredTable({ tableData }: { tableData: TableData }) {
  return (
    <div className="es-qc-table-card">
      {tableData.title ? (
        <div className="es-qc-table-title">
          <MathText text={tableData.title} inline />
        </div>
      ) : null}
      <div className="es-qc-table-wrap table-scroll" role="region" aria-label={tableData.title ?? 'Bảng dữ liệu'}>
        <table className="es-qc-table">
          <thead>
            <tr>
              {tableData.headers.map((header, idx) => (
                <th key={`h-${idx}`} scope="col">
                  <MathText text={header} inline />
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {tableData.rows.map((row, rIdx) => (
              <tr key={`r-${rIdx}`}>
                {row.map((cell, cIdx) => (
                  <td key={`c-${rIdx}-${cIdx}`}>
                    {cell === null ? '—' : <MathText text={String(cell)} inline />}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {tableData.caption ? (
        <div className="es-qc-table-caption">
          <MathText text={tableData.caption} inline />
        </div>
      ) : null}
    </div>
  );
}

function StructuredCodeBlock({ codeBlock }: { codeBlock: CodeBlock }) {
  return (
    <CodeBlockView
      code={codeBlock.code}
      language={codeBlock.language}
      caption={codeBlock.caption}
      filename={codeBlock.filename}
      highlightLines={codeBlock.highlightLines}
      showLineNumbers={codeBlock.showLineNumbers}
    />
  );
}

function renderSourceChip(
  question: Question,
  ref: SourceReference,
  indexKey: string,
  materialsById: LookupCollection<MaterialRecord> | undefined,
  returnTo: string | undefined,
  returnLabel: string | undefined,
  onOpenSource: ((r: SourceReference) => void) | undefined,
) {
  const mat = lookupItem(materialsById, ref.materialId);
  const title = mat?.displayTitle ?? ref.materialId;
  const href = routes.subjectMaterial(question.subjectId, ref.materialId, {
    page: ref.pdfPage,
    returnTo,
    returnLabel,
  });

  return (
    <SourceLinkChip
      key={indexKey}
      subjectId={question.subjectId}
      materialId={ref.materialId}
      title={title}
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
}

interface LessonChipProps {
  subjectId: Question['subjectId'];
  lessonId: string;
  title: string;
}

function RelatedLessonChip({ subjectId, lessonId, title }: LessonChipProps) {
  const inRouter = useInRouterContext();
  const to = routes.subjectLesson(subjectId, lessonId);
  if (inRouter) {
    return (
      <Link className="es-qc-lesson-link" to={to}>
        <BookOpen size={13} aria-hidden="true" />
        <span>{title}</span>
      </Link>
    );
  }
  return (
    <a className="es-qc-lesson-link" href={to}>
      <BookOpen size={13} aria-hidden="true" />
      <span>{title}</span>
    </a>
  );
}

interface VerdictDisplay {
  tone: 'success' | 'error' | 'provisional' | 'conflicting' | 'unverified';
  title: string;
  detail: string;
}

function buildVerdictDisplay(
  question: Question,
  gradeResult: QuestionGradeResult | null | undefined,
  displayLetterById: ReadonlyMap<string, string>,
  isReviewMode: boolean,
): VerdictDisplay {
  if (question.questionType === 'written_code') {
    return {
      tone: 'unverified',
      title: 'Câu tự luận / viết mã — tự đối chiếu barem (không tự động cộng vào điểm trắc nghiệm)',
      detail:
        'Hãy so sánh bài làm của bạn với lời giải mẫu và đánh dấu các tiêu chí đạt được trong bảng barem phía trên.',
    };
  }

  if (question.questionType === 'short_answer') {
    if (question.verificationStatus === 'CONFLICTING') {
      return {
        tone: 'conflicting',
        title: 'Nhiều nguồn đáp án mâu thuẫn (không chấm trừ điểm)',
        detail:
          'Hệ thống không tự chọn một đáp án duy nhất. Vui lòng đối chiếu các nguồn bên dưới.',
      };
    }
    if (question.verificationStatus === 'UNVERIFIED') {
      return {
        tone: 'unverified',
        title: 'Chưa có đáp án xác minh (không chấm trừ điểm)',
        detail:
          'Tài liệu gốc chưa có đáp án chính thức hoặc đang chờ đối chiếu. Bạn có thể xem phần phân tích tham khảo bên dưới.',
      };
    }
    if (question.verificationStatus === 'PROVISIONAL') {
      if (gradeResult?.isAnswered) {
        if (gradeResult.outcome === 'PROVISIONAL_MATCH') {
          return {
            tone: 'provisional',
            title: 'Khớp đáp án tham khảo',
            detail:
              'Đây là đáp án tham khảo chưa xác minh chính thức — nên đối chiếu thêm với slide hoặc giáo trình gốc.',
          };
        }
        return {
          tone: 'provisional',
          title: 'Khác đáp án tham khảo',
          detail:
            'Đối chiếu với các biến thể đáp án tham khảo ở trên. Câu tham khảo không tính điểm trừ chính thức.',
        };
      }
      return {
        tone: 'provisional',
        title: isReviewMode ? 'Chưa nhập câu trả lời (đáp án tham khảo)' : 'Đã mở đáp án tham khảo',
        detail: 'Xem các đáp án tham khảo ở khung phía trên.',
      };
    }
    // VERIFIED short_answer
    if (gradeResult?.isAnswered) {
      if (gradeResult.outcome === 'CORRECT') {
        return {
          tone: 'success',
          title: 'Chính xác!',
          detail: '',
        };
      }
      return {
        tone: 'error',
        title: 'Chưa chính xác',
        detail: gradeResult.messageVi,
      };
    }
    return {
      tone: isReviewMode ? 'error' : 'success',
      title: isReviewMode ? 'Chưa nhập câu trả lời' : 'Đã mở đáp án xác minh',
      detail: isReviewMode
        ? 'Bạn đã bỏ trống câu trả lời ngắn này trong bài thi.'
        : 'Đối chiếu với các đáp án được chấp nhận ở khung phía trên.',
    };
  }

  const refLetters = question.correctOptionIds
    .map((id) => displayLetterById.get(id) ?? id)
    .join(', ');

  if (question.verificationStatus === 'CONFLICTING') {
    return {
      tone: 'conflicting',
      title: 'Nhiều nguồn đáp án mâu thuẫn (không chấm trừ điểm)',
      detail:
        'Hệ thống không tự chọn một đáp án duy nhất. Vui lòng đối chiếu các nguồn bên dưới.',
    };
  }

  if (question.verificationStatus === 'UNVERIFIED') {
    return {
      tone: 'unverified',
      title: 'Chưa có đáp án xác minh (không chấm trừ điểm)',
      detail:
        'Tài liệu gốc chưa có đáp án chính thức hoặc đang chờ đối chiếu. Bạn có thể xem phần phân tích tham khảo bên dưới.',
    };
  }

  if (question.verificationStatus === 'PROVISIONAL') {
    if (gradeResult?.isAnswered) {
      if (gradeResult.outcome === 'PROVISIONAL_MATCH') {
        return {
          tone: 'provisional',
          title: 'Khớp đáp án tham khảo',
          detail:
            'Đây là đáp án tham khảo chưa xác minh chính thức — nên đối chiếu thêm với slide hoặc giáo trình gốc.',
        };
      }
      const provParts: string[] = [];
      if (question.questionType === 'multiple_choice') {
        if (gradeResult.diagnostic.missed.length > 0) {
          const missedLetters = gradeResult.diagnostic.missed
            .map((id) => displayLetterById.get(id) ?? id)
            .join(', ');
          provParts.push(`Bỏ sót: ${missedLetters}.`);
        }
        if (gradeResult.diagnostic.extra.length > 0) {
          const extraLetters = gradeResult.diagnostic.extra
            .map((id) => displayLetterById.get(id) ?? id)
            .join(', ');
          provParts.push(`Chọn thừa/sai: ${extraLetters}.`);
        }
      }
      provParts.push('Câu đáp án tham khảo không tính điểm trừ chính thức.');
      return {
        tone: 'provisional',
        title: `Khác đáp án tham khảo — gợi ý tham khảo là ${refLetters || '—'}.`,
        detail: provParts.join(' '),
      };
    }
    return {
      tone: 'provisional',
      title: `Đáp án tham khảo: ${refLetters || '—'}`,
      detail:
        'Nguồn cộng đồng hoặc giải độc lập — nên kiểm chứng lại với slide hoặc giáo trình gốc trước khi học thuộc.',
    };
  }

  // VERIFIED
  if (gradeResult?.isAnswered) {
    if (gradeResult.outcome === 'CORRECT') {
      return {
        tone: 'success',
        title: 'Chính xác!',
        detail: '',
      };
    }
    if (question.questionType !== 'multiple_choice') {
      return {
        tone: 'error',
        title: `Chưa đúng — đáp án đúng là ${refLetters || '—'}.`,
        detail: '',
      };
    }
    const parts: string[] = [];
    if (gradeResult.diagnostic.isPartial) {
      parts.push(
        'Đúng một phần nhưng chưa đủ hoặc thừa lựa chọn (câu nhiều đáp án chỉ tính đúng khi khớp hoàn toàn).',
      );
    }
    if (gradeResult.diagnostic.missed.length > 0) {
      const missedLetters = gradeResult.diagnostic.missed
        .map((id) => displayLetterById.get(id) ?? id)
        .join(', ');
      parts.push(`Bỏ sót: ${missedLetters}.`);
    }
    if (gradeResult.diagnostic.extra.length > 0) {
      const extraLetters = gradeResult.diagnostic.extra
        .map((id) => displayLetterById.get(id) ?? id)
        .join(', ');
      parts.push(`Chọn thừa/sai: ${extraLetters}.`);
    }
    return {
      tone: 'error',
      title: `Chưa đúng — đáp án đúng là ${refLetters || '—'}.`,
      detail: parts.join(' '),
    };
  }

  return {
    tone: isReviewMode ? 'error' : 'success',
    title: isReviewMode
      ? `Chưa trả lời — đáp án đúng là ${refLetters || '—'}.`
      : `Đáp án đúng: ${refLetters || '—'}`,
    detail: isReviewMode ? 'Bạn đã bỏ trống câu hỏi này trong bài thi.' : '',
  };
}

export function QuestionCard({
  question,
  sharedContext,
  mode,
  selectedOptionIds,
  onChangeSelection,
  textAnswer = '',
  onChangeTextAnswer,
  onSubmitShortAnswer,
  selfCheckOutcome,
  selfCheckRubricIds,
  onSaveSelfCheck,
  savingSelfCheck = false,
  draftSavedState = 'idle',
  disabled = false,
  gradeResult,
  showSolution = false,
  displayOptions,
  optionsShuffled = false,
  questionNumberLabel,
  chapterLabel,
  topicLabel,
  materialsById,
  lessonsById,
  examsById,
  returnTo,
  returnLabel,
  onOpenSource,
  isBookmarked = false,
  isFlagged = false,
  staleContractNote,
  previousCheckNote,
  explanationPanelMode,
  onExplanationPanelModeChange,
  defaultContextExpanded = true,
  compactHeader = false,
  collapseOptionAnalysisByDefault = true,
  studentClean = true,
  explanationHeadingLevel = 'h3',
  headerActions,
  actionSlot,
  aboveFeedbackSlot,
  footerSlot,
  className,
}: QuestionCardProps) {
  const stemHeadingId = useId();
  const contextBodyId = useId();
  const optionAnalysisId = useId();
  const [contextExpanded, setContextExpanded] = useState(defaultContextExpanded);
  const [uncontrolledExplMode, setUncontrolledExplMode] =
    useState<CollapsiblePanelMode>('expanded');
  const [optionAnalysisExpanded, setOptionAnalysisExpanded] = useState(
    !collapseOptionAnalysisByDefault,
  );

  useEffect(() => {
    setOptionAnalysisExpanded(!collapseOptionAnalysisByDefault);
  }, [question.id, collapseOptionAnalysisByDefault]);

  const formatProse = (raw: string): string =>
    studentClean ? cleanStudentExplanationText(raw) : raw;

  const isExamMode = mode === 'exam';
  const isReviewMode = mode === 'review';
  const effectiveGrade = isExamMode ? null : (gradeResult ?? null);
  const revealAnswers =
    !isExamMode && (isReviewMode || showSolution || effectiveGrade !== null);
  const isInteractive = !disabled && !isReviewMode && Boolean(onChangeSelection);
  const isMultiple = question.questionType === 'multiple_choice';
  const isShortAnswer = question.questionType === 'short_answer';
  const isWrittenCode = question.questionType === 'written_code';
  const isChoiceQuestion = !isShortAnswer && !isWrittenCode;

  const contextCodeBlocks = useMemo(
    () => collectCodeBlocks(sharedContext?.codeBlock, sharedContext?.codeBlocks),
    [sharedContext?.codeBlock, sharedContext?.codeBlocks],
  );

  const questionCodeBlocks = useMemo(
    () => collectCodeBlocks(question.codeBlock, question.codeBlocks),
    [question.codeBlock, question.codeBlocks],
  );

  const renderedOptions = useMemo<readonly QuestionOption[]>(
    () => (displayOptions && displayOptions.length > 0 ? displayOptions : question.options),
    [displayOptions, question.options],
  );

  const displayLetterById = useMemo(() => {
    const map = new Map<string, string>();
    renderedOptions.forEach((opt, idx) => {
      map.set(opt.id, getDisplayOptionLetter(idx));
    });
    return map;
  }, [renderedOptions]);

  const selectedSet = useMemo(() => new Set(selectedOptionIds), [selectedOptionIds]);
  const correctSet = useMemo(
    () =>
      revealAnswers &&
      (question.verificationStatus === 'VERIFIED' ||
        question.verificationStatus === 'PROVISIONAL')
        ? new Set(question.correctOptionIds)
        : new Set<string>(),
    [revealAnswers, question.verificationStatus, question.correctOptionIds],
  );

  // Build deduplicated figure map across sharedContext & question.figureRefs
  const { allFiguresById, contextFigures, stemFigures } = useMemo(() => {
    const byId = new Map<string, FigureRef>();
    const ctxIds = new Set<string>();
    const optFigIds = new Set<string>();

    for (const opt of renderedOptions) {
      if (opt.figureId) optFigIds.add(opt.figureId);
    }

    const ctxList: FigureRef[] = [];
    if (sharedContext) {
      for (const fig of sharedContext.figureRefs) {
        if (!byId.has(fig.id)) {
          byId.set(fig.id, fig);
        }
        ctxIds.add(fig.id);
        if (!optFigIds.has(fig.id)) {
          ctxList.push(fig);
        }
      }
    }

    const stemList: FigureRef[] = [];
    for (const fig of question.figureRefs) {
      byId.set(fig.id, fig);
      if (!ctxIds.has(fig.id) && !optFigIds.has(fig.id)) {
        stemList.push(fig);
      }
    }

    return {
      allFiguresById: byId,
      contextFigures: ctxList,
      stemFigures: stemList,
    };
  }, [sharedContext, question.figureRefs, renderedOptions]);

  // Competing source labels mapped by optionId for CONFLICTING badges
  const conflictingSourcesByOptionId = useMemo(() => {
    const map = new Map<string, number[]>();
    if (!revealAnswers || question.verificationStatus !== 'CONFLICTING') {
      return map;
    }
    const competing = question.answerProvenance.competingAnswers ?? [];
    competing.forEach((entry, idx) => {
      for (const optId of entry.optionIds) {
        const list = map.get(optId) ?? [];
        list.push(idx + 1);
        map.set(optId, list);
      }
    });
    return map;
  }, [revealAnswers, question.verificationStatus, question.answerProvenance.competingAnswers]);

  const activeExplMode = explanationPanelMode ?? uncontrolledExplMode;
  const handleExplModeChange = (
    next: CollapsiblePanelMode,
    meta: { byKeyboard: boolean },
  ) => {
    if (onExplanationPanelModeChange) {
      onExplanationPanelModeChange(next, meta);
    } else {
      setUncontrolledExplMode(next);
    }
  };

  const handleToggleOption = (optionId: string) => {
    if (!isInteractive || !onChangeSelection) return;
    if (isMultiple) {
      if (selectedSet.has(optionId)) {
        onChangeSelection(selectedOptionIds.filter((id) => id !== optionId));
      } else {
        onChangeSelection([...selectedOptionIds, optionId]);
      }
    } else {
      onChangeSelection([optionId]);
    }
  };

  const verdictDisplay = useMemo(
    () =>
      revealAnswers
        ? buildVerdictDisplay(question, effectiveGrade, displayLetterById, isReviewMode)
        : null,
    [revealAnswers, question, effectiveGrade, displayLetterById, isReviewMode],
  );

  // Deduplicate sourceRefs with answerProvenance.primarySource for clean footer display
  const combinedSourceRefs = useMemo(() => {
    const seen = new Set<string>();
    const list: SourceReference[] = [];
    const pushUnique = (ref: SourceReference | undefined) => {
      if (!ref) return;
      const key = `${ref.materialId}:${ref.pdfPage ?? ''}:${ref.printedPage ?? ''}:${ref.originalQuestionNumber ?? ''}`;
      if (!seen.has(key)) {
        seen.add(key);
        list.push(ref);
      }
    };
    for (const ref of question.sourceRefs) {
      pushUnique(ref);
    }
    pushUnique(question.answerProvenance.primarySource);
    return list;
  }, [question.sourceRefs, question.answerProvenance.primarySource]);

  const hasOptionExplanations = useMemo(
    () => renderedOptions.some((opt) => Boolean(question.optionExplanations[opt.id]?.trim())),
    [renderedOptions, question.optionExplanations],
  );

  const hasOptionFigures = useMemo(
    () => renderedOptions.some((opt) => Boolean(opt.figureId)),
    [renderedOptions],
  );

  const competingAnswers = question.answerProvenance.competingAnswers ?? [];
  const cleanChapterLabel = chapterLabel
    ? stripSubjectPrefix(chapterLabel, question.subjectId)
    : undefined;
  const cleanTopicLabel = topicLabel
    ? stripSubjectPrefix(topicLabel, question.subjectId)
    : undefined;
  const uncertainNotice =
    !isExamMode && question.verificationStatus !== 'VERIFIED'
      ? UNCERTAIN_VERIFICATION_COPY[question.verificationStatus]
      : null;

  const compactMetaParts: string[] = [];
  if (isExamMode) {
    if (questionNumberLabel) compactMetaParts.push(questionNumberLabel);
  } else {
    compactMetaParts.push(SHORT_SOURCE_TYPE_LABEL[question.sourceType]);
    if (cleanChapterLabel) compactMetaParts.push(cleanChapterLabel);
  }
  if (optionsShuffled) {
    compactMetaParts.push('Đã xáo đáp án');
  }
  const compactMetaText = compactMetaParts.join(' · ');

  const summaryText = formatProse(question.explanation.summary);
  const reasoningText = formatProse(question.explanation.correctReasoning);
  const showReasoningSection =
    reasoningText.length > 0 && reasoningText !== summaryText;
  const showVerificationNoteInFooter =
    !studentClean ||
    question.verificationStatus === 'CONFLICTING' ||
    question.verificationStatus === 'UNVERIFIED';
  const verificationNotesText = showVerificationNoteInFooter
    ? formatProse(question.answerProvenance.verificationNotes)
    : '';
  const SubHeadingTag = explanationHeadingLevel === 'h2' ? 'h3' : 'h4';

  const rootClassName = [
    'es-qc',
    compactHeader ? 'es-qc--compact' : '',
    isExamMode ? 'es-qc--exam' : '',
    isReviewMode ? 'es-qc--review' : '',
    className ?? '',
  ]
    .filter(Boolean)
    .join(' ');

  return (
    <article
      className={rootClassName}
      aria-labelledby={stemHeadingId}
      data-question-id={question.id}
      data-mode={mode}
    >
      {/* Card Header */}
      {compactHeader ? (
        <header className="es-qc-header es-qc-header--compact">
          <div className="es-qc-compact-lead">
            <span className="sr-only" id={stemHeadingId}>
              {questionNumberLabel ?? 'Câu hỏi'}
            </span>
            {compactMetaText ? (
              <span className="es-qc-compact-meta" title={compactMetaText}>
                {compactMetaText}
              </span>
            ) : null}
            {isMultiple || isShortAnswer || isWrittenCode ? (
              <span
                className={`es-qc-type-pill ${isMultiple ? 'es-qc-type-pill--multi' : 'es-qc-type-pill--special'}`}
              >
                {QUESTION_TYPE_LABEL[question.questionType]}
              </span>
            ) : null}
            {uncertainNotice ? (
              <span
                className={`es-qc-verify-tag es-qc-verify-tag--${question.verificationStatus.toLowerCase()}`}
                title={uncertainNotice.summary}
              >
                {uncertainNotice.label}
              </span>
            ) : null}
            {isFlagged ? (
              <span className="es-qc-compact-flag">
                <Flag size={12} aria-hidden="true" />
                Cần xem lại
              </span>
            ) : null}
          </div>

          {headerActions ? (
            <div className="es-qc-header-actions">{headerActions}</div>
          ) : null}
        </header>
      ) : (
        <header className="es-qc-header">
          <div className="es-qc-header-left">
            <div className="es-qc-title-row">
              {questionNumberLabel ? (
                <span className="es-qc-number" id={stemHeadingId}>
                  {questionNumberLabel}
                </span>
              ) : (
                <span className="es-qc-number" id={stemHeadingId}>
                  Câu hỏi
                </span>
              )}

              <span
                className={`es-qc-type-pill ${isMultiple ? 'es-qc-type-pill--multi' : ''}`}
              >
                {QUESTION_TYPE_LABEL[question.questionType]}
              </span>

              {isFlagged ? (
                <span className="es-qc-state-pill">
                  <Flag size={12} aria-hidden="true" />
                  Cần xem lại
                </span>
              ) : null}

              {isBookmarked ? (
                <span className="es-qc-state-pill">
                  <Bookmark size={12} aria-hidden="true" />
                  Đã đánh dấu
                </span>
              ) : null}

              {optionsShuffled ? (
                <span
                  className="es-qc-shuffle-pill"
                  title="Thứ tự phương án đang được xáo trộn tất định; chấm điểm theo ID phương án."
                >
                  <Shuffle size={11} aria-hidden="true" />
                  Đã xáo thứ tự
                </span>
              ) : null}
            </div>

            {/* Badges & Provenance refs — strictly suppressed in timed exam mode (REG-009/015) */}
            {!isExamMode ? (
              <div className="es-qc-meta-row">
                <VerificationBadge value={question.verificationStatus} size="sm" />
                <SourceTypeBadge value={question.sourceType} size="sm" />
                {question.difficulty !== 'UNCLASSIFIED' ? (
                  <DifficultyBadge value={question.difficulty} size="sm" />
                ) : null}
                {question.originalExamRefs.map((ref) => {
                  const exam = lookupItem(examsById, ref.examId);
                  const label = exam
                    ? `${exam.semester}${exam.examCode ? ` · Mã ${exam.examCode}` : ''} · Câu ${ref.questionNumber}`
                    : `${ref.examId} · Câu ${ref.questionNumber}`;
                  return (
                    <span
                      key={`${ref.examId}-${ref.questionNumber}`}
                      className="es-qc-exam-ref"
                      title={exam?.title ?? ref.examId}
                    >
                      {label}
                    </span>
                  );
                })}
              </div>
            ) : null}

            {cleanChapterLabel || cleanTopicLabel ? (
              <div className="es-qc-crumb">
                {cleanChapterLabel ? <span>{cleanChapterLabel}</span> : null}
                {cleanChapterLabel && cleanTopicLabel ? <span aria-hidden="true">›</span> : null}
                {cleanTopicLabel ? <span>{cleanTopicLabel}</span> : null}
              </div>
            ) : null}
          </div>

          {headerActions ? (
            <div className="es-qc-header-actions">{headerActions}</div>
          ) : null}
        </header>
      )}

      {/* Stale Answer Contract Notice (REG-013) */}
      {staleContractNote && !isExamMode ? (
        <div className="es-qc-notice es-qc-notice--warning" role="status">
          <AlertTriangle size={15} aria-hidden="true" />
          <span>{staleContractNote}</span>
        </div>
      ) : null}

      {/* Shared Context Passage (deduplicated figures) */}
      {sharedContext ? (
        <section className="es-qc-context" aria-label={`Ngữ cảnh chung: ${sharedContext.title}`}>
          <button
            type="button"
            className="es-qc-context-toggle"
            aria-expanded={contextExpanded}
            aria-controls={contextBodyId}
            onClick={() => setContextExpanded((prev) => !prev)}
          >
            <span className="es-qc-context-heading">
              <BookOpen size={14} aria-hidden="true" />
              <span>
                Ngữ cảnh chung · <MathText text={sharedContext.title} inline />
              </span>
            </span>
            {contextExpanded ? (
              <ChevronUp size={15} aria-hidden="true" />
            ) : (
              <ChevronDown size={15} aria-hidden="true" />
            )}
          </button>

          {contextExpanded ? (
            <div className="es-qc-context-body" id={contextBodyId}>
              <MathText text={sharedContext.body} />
              {sharedContext.tableData ? (
                <StructuredTable tableData={sharedContext.tableData} />
              ) : null}
              {contextCodeBlocks.map((cb, cbIdx) => (
                <StructuredCodeBlock key={`ctx-cb-${cbIdx}`} codeBlock={cb} />
              ))}
              {contextFigures.length > 0 ? (
                <div className="es-qc-figures">
                  {contextFigures.map((fig) => (
                    <FigureViewer
                      key={fig.id}
                      src={fig.src}
                      alt={fig.alt}
                      caption={fig.caption}
                      kind={fig.kind}
                      isDerivative={fig.isDerivative}
                      sourceRef={
                        isExamMode
                          ? undefined
                          : formatFigureSourceText(fig.sourceRef, materialsById)
                      }
                      onOpenSource={
                        !isExamMode && onOpenSource && fig.sourceRef
                          ? () => {
                              if (fig.sourceRef) onOpenSource(fig.sourceRef);
                            }
                          : undefined
                      }
                      size="default"
                    />
                  ))}
                </div>
              ) : null}
            </div>
          ) : null}
        </section>
      ) : null}

      {/* Question Stem */}
      <div className="es-qc-stem">
        <MathText text={question.stem} />
      </div>

      {/* Optional Table Data */}
      {question.tableData ? <StructuredTable tableData={question.tableData} /> : null}

      {/* Optional Code Block(s) */}
      {questionCodeBlocks.map((cb, cbIdx) => (
        <StructuredCodeBlock key={`q-cb-${cbIdx}`} codeBlock={cb} />
      ))}

      {/* Deduplicated Stem Figures */}
      {stemFigures.length > 0 ? (
        <div className="es-qc-figures">
          {stemFigures.map((fig) => (
            <div key={fig.id}>
              <FigureViewer
                src={fig.src}
                alt={fig.alt}
                caption={fig.caption}
                kind={fig.kind}
                isDerivative={fig.isDerivative}
                sourceRef={
                  isExamMode
                    ? undefined
                    : formatFigureSourceText(fig.sourceRef, materialsById)
                }
                onOpenSource={
                  !isExamMode && onOpenSource && fig.sourceRef
                    ? () => {
                        if (fig.sourceRef) onOpenSource(fig.sourceRef);
                      }
                    : undefined
                }
                size="default"
              />
              {isExamMode && fig.hasOriginalAnswerMarkings ? (
                <p className="es-qc-figure-marking-note">
                  Lưu ý: ảnh scan gốc có thể chứa dấu ghi chú cũ của sinh viên (không phải đáp án chính thức).
                </p>
              ) : null}
            </div>
          ))}
        </div>
      ) : null}

      {/* Answer Area: Short Answer, Written Code, or Choice Options */}
      {isShortAnswer && question.shortAnswerConfig ? (
        <ShortAnswerInput
          questionId={question.id}
          config={question.shortAnswerConfig}
          value={textAnswer}
          onChange={onChangeTextAnswer}
          onSubmit={onSubmitShortAnswer}
          disabled={disabled}
          mode={mode}
          gradeResult={effectiveGrade}
          showSolution={showSolution}
          verificationStatus={question.verificationStatus}
          draftSavedState={draftSavedState}
        />
      ) : isWrittenCode && question.writtenConfig ? (
        <WrittenAnswerPanel
          questionId={question.id}
          config={question.writtenConfig}
          value={textAnswer}
          onChange={onChangeTextAnswer}
          disabled={disabled}
          mode={mode}
          showSolution={showSolution}
          selfCheckOutcome={selfCheckOutcome}
          selfCheckRubricIds={selfCheckRubricIds}
          onSaveSelfCheck={onSaveSelfCheck}
          savingSelfCheck={savingSelfCheck}
          draftSavedState={draftSavedState}
        />
      ) : isChoiceQuestion ? (
        <>
          <div className="es-qc-choice-bar">
            <span
              className={`es-qc-choice-instruction ${isMultiple ? 'es-qc-choice-instruction--multi' : ''}`}
            >
              {QUESTION_TYPE_LABEL[question.questionType]}
            </span>
            {isInteractive && selectedOptionIds.length > 0 ? (
              <button
                type="button"
                className="es-qc-choice-reset"
                onClick={() => onChangeSelection?.([])}
                aria-label="Đặt lại lựa chọn"
              >
                <RotateCcw size={12} aria-hidden="true" />
                <span>Bỏ chọn</span>
              </button>
            ) : null}
          </div>

          <div
            className={`es-qc-options ${hasOptionFigures ? 'es-qc-options--grid' : ''}`}
            role={isMultiple ? 'group' : 'radiogroup'}
            aria-label={isMultiple ? 'Chọn tất cả đáp án đúng' : 'Chọn một đáp án'}
          >
        {renderedOptions.map((opt, idx) => {
          const displayLetter = getDisplayOptionLetter(idx);
          const isSelected = selectedSet.has(opt.id);
          const isRefCorrect = correctSet.has(opt.id);
          const optFigure = opt.figureId ? allFiguresById.get(opt.figureId) : undefined;
          const conflictNums = conflictingSourcesByOptionId.get(opt.id);

          let optionStateClass = '';
          let statusBadge: ReactNode = null;

          if (!revealAnswers) {
            if (isSelected) {
              optionStateClass = 'is-selected';
            }
          } else if (question.verificationStatus === 'VERIFIED') {
            if (isSelected && isRefCorrect) {
              optionStateClass = 'is-correct';
              statusBadge = (
                <span className="es-qc-option-status es-qc-option-status--correct">
                  <CheckCircle2 size={13} aria-hidden="true" />
                  Đúng
                </span>
              );
            } else if (isSelected && !isRefCorrect) {
              optionStateClass = 'is-incorrect';
              statusBadge = (
                <span className="es-qc-option-status es-qc-option-status--incorrect">
                  <XCircle size={13} aria-hidden="true" />
                  Sai
                </span>
              );
            } else if (!isSelected && isRefCorrect) {
              optionStateClass = 'is-missed';
              statusBadge = (
                <span className="es-qc-option-status es-qc-option-status--missed">
                  <CheckCircle2 size={13} aria-hidden="true" />
                  Đáp án đúng
                </span>
              );
            }
          } else if (question.verificationStatus === 'PROVISIONAL') {
            if (isSelected && isRefCorrect) {
              optionStateClass = 'is-provisional-match';
              statusBadge = (
                <span className="es-qc-option-status es-qc-option-status--provisional">
                  <HelpCircle size={13} aria-hidden="true" />
                  Khớp tham khảo
                </span>
              );
            } else if (isSelected && !isRefCorrect) {
              optionStateClass = 'is-provisional-mismatch';
              statusBadge = (
                <span className="es-qc-option-status es-qc-option-status--provisional">
                  <AlertCircle size={13} aria-hidden="true" />
                  Khác tham khảo
                </span>
              );
            } else if (!isSelected && isRefCorrect) {
              optionStateClass = 'is-provisional-ref';
              statusBadge = (
                <span className="es-qc-option-status es-qc-option-status--provisional">
                  <HelpCircle size={13} aria-hidden="true" />
                  Gợi ý tham khảo
                </span>
              );
            }
          } else if (question.verificationStatus === 'CONFLICTING') {
            if (isSelected) {
              optionStateClass = 'is-selected-neutral';
            }
            if (conflictNums && conflictNums.length > 0) {
              statusBadge = (
                <span className="es-qc-option-status es-qc-option-status--conflict">
                  <Scale size={12} aria-hidden="true" />
                  Nguồn {conflictNums.join(', ')}
                </span>
              );
            } else if (isSelected) {
              statusBadge = (
                <span className="es-qc-option-status es-qc-option-status--neutral">
                  Bạn đã chọn
                </span>
              );
            }
          } else {
            // UNVERIFIED
            if (isSelected) {
              optionStateClass = 'is-selected-neutral';
              statusBadge = (
                <span className="es-qc-option-status es-qc-option-status--neutral">
                  Bạn đã chọn
                </span>
              );
            }
          }

          const showOriginalLabel =
            optionsShuffled && opt.label !== displayLetter && !isExamMode;
          const suppressOptionText =
            Boolean(optFigure) && isBoilerplateOptionFigureText(opt.text);
          const optFigureCaption =
            optFigure?.caption && !isBoilerplateOptionFigureText(optFigure.caption)
              ? optFigure.caption
              : undefined;

          return (
            <div
              key={opt.id}
              className={`es-qc-option ${optionStateClass} ${optFigure ? 'es-qc-option--has-figure' : ''} ${isInteractive ? '' : 'is-disabled'}`}
            >
              <button
                type="button"
                role={isMultiple ? 'checkbox' : 'radio'}
                aria-checked={isSelected}
                disabled={!isInteractive}
                className="es-qc-option-trigger"
                onClick={() => handleToggleOption(opt.id)}
              >
                <span
                  className={`es-qc-option-marker ${isMultiple ? 'es-qc-option-marker--multi' : ''}`}
                  aria-hidden="true"
                >
                  {displayLetter}
                </span>

                <span
                  className={`es-qc-option-content ${suppressOptionText ? 'es-qc-option-content--compact' : ''}`}
                >
                  {suppressOptionText ? (
                    <span className="sr-only">Phương án {displayLetter}</span>
                  ) : (
                    <MathText text={opt.text} inline />
                  )}
                  {showOriginalLabel ? (
                    <span className="es-qc-option-orig-label">(gốc {opt.label})</span>
                  ) : null}
                </span>

                {statusBadge}
              </button>

              {optFigure ? (
                <div className="es-qc-option-figure">
                  <FigureViewer
                    src={optFigure.src}
                    alt={optFigure.alt}
                    caption={optFigureCaption}
                    kind={optFigure.kind}
                    isDerivative={optFigure.isDerivative}
                    size="option"
                  />
                </div>
              ) : null}
            </div>
          );
        })}
      </div>
        </>
      ) : null}

      {/* Primary Action Row directly beneath options (above hint / verdict / explanation) */}
      {actionSlot ? <div className="es-qc-action-slot">{actionSlot}</div> : null}

      {/* Previous Check Notice after option change (REG-008) */}
      {previousCheckNote && !revealAnswers && !isExamMode ? (
        <div className="es-qc-notice es-qc-notice--info" role="status">
          <Info size={15} aria-hidden="true" />
          <span>{previousCheckNote}</span>
        </div>
      ) : null}

      {/* Secondary Panels (e.g. reopen chips, hints) placed above verdict/explanation */}
      {aboveFeedbackSlot}

      {/* Verdict Banner + Explanation Panel (never shown in `exam` mode) */}
      {revealAnswers && verdictDisplay ? (
        <>
          <div
            className={`es-qc-verdict es-qc-verdict--${verdictDisplay.tone}`}
            role="status"
            aria-live="polite"
          >
            {verdictDisplay.tone === 'success' ? (
              <CheckCircle2 size={18} aria-hidden="true" />
            ) : verdictDisplay.tone === 'error' ? (
              <XCircle size={18} aria-hidden="true" />
            ) : verdictDisplay.tone === 'conflicting' ? (
              <Scale size={18} aria-hidden="true" />
            ) : verdictDisplay.tone === 'provisional' ? (
              <AlertTriangle size={18} aria-hidden="true" />
            ) : (
              <HelpCircle size={18} aria-hidden="true" />
            )}
            <div className="es-qc-verdict-body">
              <span className="es-qc-verdict-title">{verdictDisplay.title}</span>
              {verdictDisplay.detail ? (
                <span className="es-qc-verdict-detail">{verdictDisplay.detail}</span>
              ) : null}
            </div>
          </div>

          {activeExplMode === 'closed' ? (
            !onExplanationPanelModeChange ? (
              <div className="es-qc-reopen-row">
                <CollapsiblePanelReopenButton
                  label="Mở lại lời giải & nguồn đối chiếu"
                  onReopen={(meta) => handleExplModeChange('expanded', meta)}
                />
              </div>
            ) : null
          ) : (
            <CollapsiblePanel
              mode={activeExplMode}
              onModeChange={handleExplModeChange}
              headingLevel={explanationHeadingLevel}
              title={
                question.verificationStatus === 'CONFLICTING'
                  ? 'Đối chiếu các nguồn mâu thuẫn và giải thích'
                  : question.verificationStatus === 'UNVERIFIED'
                    ? 'Phân tích tham khảo'
                    : 'Lời giải chi tiết'
              }
              subtitle={ANSWER_BASIS_LABEL[question.answerProvenance.basis]}
              tone="default"
              collapsible
              closable={!isReviewMode}
              collapseLabel="Thu gọn lời giải"
              expandLabel="Mở rộng lời giải"
              closeLabel="Đóng panel lời giải"
            >
              <div className="es-qc-expl">
                {/* Side-by-side competing answers for CONFLICTING */}
                {question.verificationStatus === 'CONFLICTING' &&
                competingAnswers.length > 0 ? (
                  <div className="es-qc-expl-section">
                    <SubHeadingTag className="es-qc-expl-heading">
                      Các nguồn đáp án đang mâu thuẫn ({competingAnswers.length})
                    </SubHeadingTag>
                    <div className="es-qc-conflict-grid">
                      {competingAnswers.map((entry, cIdx) => {
                        const chosenLabels = entry.optionIds.map((oid) => {
                          const letter = displayLetterById.get(oid);
                          const optObj = renderedOptions.find((o) => o.id === oid);
                          if (letter && optObj) {
                            const short =
                              optObj.text.length > 80
                                ? `${optObj.text.slice(0, 77)}…`
                                : optObj.text;
                            return `${letter}. ${short}`;
                          }
                          return letter ?? oid;
                        });
                        const conflictRef: SourceReference | undefined = entry.materialId
                          ? {
                              materialId: entry.materialId,
                              pdfPage: entry.pdfPage,
                              evidenceType: 'ANSWER_KEY',
                            }
                          : undefined;

                        return (
                          <div key={`conflict-${cIdx}`} className="es-qc-conflict-card">
                            <span className="es-qc-conflict-source">
                              Nguồn {cIdx + 1}: {formatProse(entry.sourceLabel)}
                            </span>
                            <div className="es-qc-conflict-choice">
                              <span>
                                Đáp án đề xuất:{' '}
                                <MathText text={chosenLabels.join(' · ')} inline />
                              </span>
                            </div>
                            <div className="es-qc-conflict-rationale">
                              <MathText text={formatProse(entry.rationale)} />
                            </div>
                            {conflictRef ? (
                              <div>
                                {renderSourceChip(
                                  question,
                                  conflictRef,
                                  `conflict-src-${cIdx}`,
                                  materialsById,
                                  returnTo,
                                  returnLabel,
                                  onOpenSource,
                                )}
                              </div>
                            ) : null}
                          </div>
                        );
                      })}
                    </div>
                  </div>
                ) : null}

                {/* Summary */}
                {summaryText ? (
                  <div className="es-qc-expl-section">
                    <SubHeadingTag className="es-qc-expl-heading">Tóm tắt</SubHeadingTag>
                    <div className="es-qc-expl-summary">
                      <MathText text={summaryText} />
                    </div>
                  </div>
                ) : null}

                {/* Correct reasoning */}
                {showReasoningSection ? (
                  <div className="es-qc-expl-section">
                    <SubHeadingTag className="es-qc-expl-heading">
                      Lập luận chi tiết
                    </SubHeadingTag>
                    <MathText text={reasoningText} />
                  </div>
                ) : null}

                {/* Calculation steps */}
                {question.explanation.calculationSteps &&
                question.explanation.calculationSteps.length > 0 ? (
                  <div className="es-qc-expl-section">
                    <SubHeadingTag className="es-qc-expl-heading">
                      Các bước tính toán
                    </SubHeadingTag>
                    <ol className="es-qc-steps">
                      {question.explanation.calculationSteps.map((step, sIdx) => {
                        const cleanStep = formatProse(step);
                        if (!cleanStep) return null;
                        return (
                          <li key={`step-${sIdx}`}>
                            <MathText text={cleanStep} />
                          </li>
                        );
                      })}
                    </ol>
                  </div>
                ) : null}

                {/* Common pitfalls */}
                {question.explanation.commonPitfalls &&
                question.explanation.commonPitfalls.length > 0 ? (
                  <div className="es-qc-expl-section">
                    <SubHeadingTag className="es-qc-expl-heading">
                      Bẫy thường gặp
                    </SubHeadingTag>
                    <ul className="es-qc-pitfalls">
                      {question.explanation.commonPitfalls.map((pitfall, pIdx) => {
                        const cleanPitfall = formatProse(pitfall);
                        if (!cleanPitfall) return null;
                        return (
                          <li key={`pit-${pIdx}`}>
                            <MathText text={cleanPitfall} inline />
                          </li>
                        );
                      })}
                    </ul>
                  </div>
                ) : null}

                {/* Key takeaway */}
                {question.explanation.keyTakeaway ? (
                  <div className="es-qc-takeaway">
                    <Lightbulb size={16} aria-hidden="true" />
                    <div>
                      <strong>Điểm cốt lõi cần nhớ: </strong>
                      <MathText text={formatProse(question.explanation.keyTakeaway)} inline />
                    </div>
                  </div>
                ) : null}

                {/* Per-option explanations collapsed behind quiet toggle */}
                {hasOptionExplanations ? (
                  <div className="es-qc-expl-section">
                    <button
                      type="button"
                      className="es-qc-opt-expl-toggle"
                      aria-expanded={optionAnalysisExpanded}
                      aria-controls={optionAnalysisId}
                      onClick={() => setOptionAnalysisExpanded((prev) => !prev)}
                    >
                      <span>
                        {optionAnalysisExpanded
                          ? 'Ẩn phân tích từng phương án'
                          : 'Xem phân tích từng phương án'}
                      </span>
                      {optionAnalysisExpanded ? (
                        <ChevronUp size={15} aria-hidden="true" />
                      ) : (
                        <ChevronDown size={15} aria-hidden="true" />
                      )}
                    </button>
                    {optionAnalysisExpanded ? (
                      <ul id={optionAnalysisId} className="es-qc-opt-expl-list">
                        {renderedOptions.map((opt, oIdx) => {
                          const rawExpl = question.optionExplanations[opt.id]?.trim();
                          if (!rawExpl) return null;
                          const explText = formatProse(rawExpl);
                          if (!explText) return null;
                          const letter = getDisplayOptionLetter(oIdx);
                          const isRef = correctSet.has(opt.id);
                          const itemToneClass = isRef
                            ? question.verificationStatus === 'VERIFIED'
                              ? 'is-ref-verified'
                              : question.verificationStatus === 'PROVISIONAL'
                                ? 'is-ref-provisional'
                                : ''
                            : '';
                          return (
                            <li
                              key={`oe-${opt.id}`}
                              className={`es-qc-opt-expl-item ${itemToneClass}`}
                            >
                              <span className="es-qc-opt-expl-letter">{letter}</span>
                              <div className="es-qc-opt-expl-text">
                                <MathText text={explText} />
                                {optionsShuffled && opt.label !== letter ? (
                                  <span className="es-qc-option-orig-label">
                                    (nhãn gốc {opt.label})
                                  </span>
                                ) : null}
                              </div>
                            </li>
                          );
                        })}
                      </ul>
                    ) : null}
                  </div>
                ) : null}

                {/* Neat provenance & related lesson footer line */}
                {verificationNotesText ||
                !studentClean ||
                combinedSourceRefs.length > 0 ||
                question.relatedLessonIds.length > 0 ? (
                  <div className="es-qc-provenance">
                    {verificationNotesText ? (
                      <div className="es-qc-provenance-note">
                        <MathText text={verificationNotesText} inline />
                      </div>
                    ) : null}
                    {!studentClean ? (
                      <div className="es-qc-provenance-row">
                        <strong>Cơ sở xác minh:</strong>
                        <span>{ANSWER_BASIS_LABEL[question.answerProvenance.basis]}</span>
                        {question.answerProvenance.scriptVerified ? (
                          <span className="es-qc-exam-ref">Đã kiểm toán bằng script</span>
                        ) : null}
                      </div>
                    ) : null}

                    {combinedSourceRefs.length > 0 || question.relatedLessonIds.length > 0 ? (
                      <div className="es-qc-chip-row" aria-label="Nguồn học liệu và bài học liên quan">
                        {combinedSourceRefs.map((ref, rIdx) =>
                          renderSourceChip(
                            question,
                            ref,
                            `src-${ref.materialId}-${rIdx}`,
                            materialsById,
                            returnTo,
                            returnLabel,
                            onOpenSource,
                          ),
                        )}
                        {question.relatedLessonIds.map((lessonId) => {
                          const lesson = lookupItem(lessonsById, lessonId);
                          const lessonTitle = lesson
                            ? stripSubjectPrefix(lesson.title, question.subjectId)
                            : lessonId;
                          return (
                            <RelatedLessonChip
                              key={lessonId}
                              subjectId={question.subjectId}
                              lessonId={lessonId}
                              title={`Bài học: ${lessonTitle}`}
                            />
                          );
                        })}
                      </div>
                    ) : null}
                  </div>
                ) : null}
              </div>
            </CollapsiblePanel>
          )}
        </>
      ) : null}

      {footerSlot ? <footer className="es-qc-footer">{footerSlot}</footer> : null}
    </article>
  );
}
