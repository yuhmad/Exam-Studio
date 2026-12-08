import { useId, useMemo, useState, type ReactNode } from 'react';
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
  Scale,
  Shuffle,
  XCircle,
} from 'lucide-react';
import { routes } from '@/app/routes';
import {
  CollapsiblePanel,
  CollapsiblePanelReopenButton,
  type CollapsiblePanelMode,
  type CollapsiblePanelTone,
} from '@/components/CollapsiblePanel';
import { FigureViewer } from '@/components/FigureViewer';
import { MathText } from '@/components/MathText';
import { SourceLinkChip } from '@/components/SourceLinkChip';
import {
  DifficultyBadge,
  SourceTypeBadge,
  VerificationBadge,
} from '@/components/StatusBadge';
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
  SharedContext,
  SourceReference,
  TableData,
} from '@/core/types';
import './practice.css';

export type QuestionCardMode = 'practice' | 'exam' | 'review';

type LookupCollection<T> = Readonly<Record<string, T>> | ReadonlyMap<string, T>;

export interface QuestionCardProps {
  question: Question;
  sharedContext?: SharedContext | null;
  mode: QuestionCardMode;
  selectedOptionIds: readonly string[];
  onChangeSelection?: (nextOptionIds: string[]) => void;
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
  /** Extra action controls rendered on the right side of the card header. */
  headerActions?: ReactNode;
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
  single_choice: 'Chọn 1 đáp án',
  multiple_choice: 'Chọn nhiều đáp án',
  true_false: 'Đúng / Sai',
};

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
      {tableData.title ? <div className="es-qc-table-title">{tableData.title}</div> : null}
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
    <div className="es-qc-code-card">
      <div className="es-qc-code-header">
        <span>{codeBlock.language}</span>
        {codeBlock.caption ? <span>{codeBlock.caption}</span> : null}
      </div>
      <pre className="es-qc-code-pre">
        <code>{codeBlock.code}</code>
      </pre>
    </div>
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
  panelTone: CollapsiblePanelTone;
  title: string;
  detail: string;
}

function buildVerdictDisplay(
  question: Question,
  gradeResult: QuestionGradeResult | null | undefined,
  displayLetterById: ReadonlyMap<string, string>,
  isReviewMode: boolean,
): VerdictDisplay {
  const refLetters = question.correctOptionIds
    .map((id) => displayLetterById.get(id) ?? id)
    .join(', ');

  if (question.verificationStatus === 'CONFLICTING') {
    return {
      tone: 'conflicting',
      panelTone: 'conflicting',
      title: 'Câu hỏi có nhiều nguồn đáp án mâu thuẫn (không chấm điểm trừ)',
      detail:
        gradeResult?.messageVi ??
        'Hệ thống không tự chọn một đáp án duy nhất. Vui lòng đối chiếu các nguồn bên dưới.',
    };
  }

  if (question.verificationStatus === 'UNVERIFIED') {
    return {
      tone: 'unverified',
      panelTone: 'default',
      title: 'Chưa có đáp án xác minh (không chấm điểm trừ tự động)',
      detail:
        gradeResult?.messageVi ??
        'Tài liệu gốc chưa có đáp án chính thức hoặc đang chờ đối chiếu. Bạn có thể xem phần phân tích tham khảo bên dưới.',
    };
  }

  if (question.verificationStatus === 'PROVISIONAL') {
    if (gradeResult?.isAnswered) {
      if (gradeResult.outcome === 'PROVISIONAL_MATCH') {
        return {
          tone: 'provisional',
          panelTone: 'warning',
          title: 'Khớp đáp án tham khảo (chưa xác minh chính thức)',
          detail: gradeResult.messageVi,
        };
      }
      return {
        tone: 'provisional',
        panelTone: 'warning',
        title: `Khác đáp án tham khảo (gợi ý: ${refLetters || '—'})`,
        detail: `${gradeResult.messageVi} Lưu ý: câu Tạm thời không tính điểm trừ chính thức.`,
      };
    }
    return {
      tone: 'provisional',
      panelTone: 'warning',
      title: `Đáp án tham khảo (tạm thời): ${refLetters || '—'}`,
      detail:
        'Nguồn cộng đồng hoặc giải độc lập — nên kiểm chứng lại với slide/giáo trình gốc trước khi học thuộc.',
    };
  }

  // VERIFIED
  if (gradeResult?.isAnswered) {
    if (gradeResult.outcome === 'CORRECT') {
      return {
        tone: 'success',
        panelTone: 'success',
        title: 'Chính xác!',
        detail: gradeResult.messageVi,
      };
    }
    const parts: string[] = [];
    if (question.questionType === 'multiple_choice' && gradeResult.diagnostic.isPartial) {
      parts.push('Đúng một phần nhưng chưa đủ/thừa lựa chọn (câu nhiều đáp án chỉ tính đúng khi khớp hoàn toàn).');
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
      panelTone: 'error',
      title: `Chưa chính xác · Đáp án đúng: ${refLetters || '—'}`,
      detail: parts.length > 0 ? parts.join(' ') : gradeResult.messageVi,
    };
  }

  return {
    tone: isReviewMode ? 'error' : 'success',
    panelTone: isReviewMode ? 'default' : 'accent',
    title: isReviewMode
      ? `Chưa trả lời · Đáp án đúng: ${refLetters || '—'}`
      : `Đáp án đã xác minh: ${refLetters || '—'}`,
    detail: isReviewMode
      ? 'Bạn đã bỏ trống câu hỏi này trong bài thi.'
      : 'Xem phân tích chi tiết và nguồn chứng minh bên dưới.',
  };
}

export function QuestionCard({
  question,
  sharedContext,
  mode,
  selectedOptionIds,
  onChangeSelection,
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
  headerActions,
  footerSlot,
  className,
}: QuestionCardProps) {
  const stemHeadingId = useId();
  const contextBodyId = useId();
  const [contextExpanded, setContextExpanded] = useState(defaultContextExpanded);
  const [uncontrolledExplMode, setUncontrolledExplMode] =
    useState<CollapsiblePanelMode>('expanded');

  const isExamMode = mode === 'exam';
  const isReviewMode = mode === 'review';
  const effectiveGrade = isExamMode ? null : (gradeResult ?? null);
  const revealAnswers =
    !isExamMode && (isReviewMode || showSolution || effectiveGrade !== null);
  const isInteractive = !disabled && !isReviewMode && Boolean(onChangeSelection);
  const isMultiple = question.questionType === 'multiple_choice';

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
      const key = `${ref.materialId}:${ref.pdfPage ?? ''}:${ref.originalQuestionNumber ?? ''}:${ref.evidenceType}`;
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

  const competingAnswers = question.answerProvenance.competingAnswers ?? [];

  const rootClassName = [
    'es-qc',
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

          {chapterLabel || topicLabel ? (
            <div className="es-qc-crumb">
              {chapterLabel ? <span>{chapterLabel}</span> : null}
              {chapterLabel && topicLabel ? <span aria-hidden="true">›</span> : null}
              {topicLabel ? <span>{topicLabel}</span> : null}
            </div>
          ) : null}
        </div>

        {headerActions ? (
          <div className="es-qc-header-actions">{headerActions}</div>
        ) : null}
      </header>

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
              <span>Ngữ cảnh chung · {sharedContext.title}</span>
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
              {sharedContext.codeBlock ? (
                <StructuredCodeBlock codeBlock={sharedContext.codeBlock} />
              ) : null}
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

      {/* Optional Code Block */}
      {question.codeBlock ? <StructuredCodeBlock codeBlock={question.codeBlock} /> : null}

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

      {/* Answer Options */}
      <div
        className="es-qc-options"
        role={isMultiple ? 'group' : 'radiogroup'}
        aria-label={isMultiple ? 'Chọn một hoặc nhiều phương án' : 'Chọn một phương án'}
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
              const missedLabel =
                isMultiple && selectedOptionIds.length > 0 ? 'Bỏ sót' : 'Đáp án đúng';
              statusBadge = (
                <span className="es-qc-option-status es-qc-option-status--missed">
                  <CheckCircle2 size={13} aria-hidden="true" />
                  {missedLabel}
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

          return (
            <div
              key={opt.id}
              className={`es-qc-option ${optionStateClass} ${isInteractive ? '' : 'is-disabled'}`}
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

                <span className="es-qc-option-content">
                  <MathText text={opt.text} inline />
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
                    caption={optFigure.caption}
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

      {/* Previous Check Notice after option change (REG-008) */}
      {previousCheckNote && !revealAnswers && !isExamMode ? (
        <div className="es-qc-notice es-qc-notice--info" role="status">
          <Info size={15} aria-hidden="true" />
          <span>{previousCheckNote}</span>
        </div>
      ) : null}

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
              <span className="es-qc-verdict-detail">{verdictDisplay.detail}</span>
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
              title={
                question.verificationStatus === 'CONFLICTING'
                  ? 'Đối chiếu các nguồn mâu thuẫn & giải thích'
                  : question.verificationStatus === 'UNVERIFIED'
                    ? 'Phân tích tham khảo & nguồn gốc'
                    : 'Giải thích chi tiết & chứng minh nguồn'
              }
              subtitle={ANSWER_BASIS_LABEL[question.answerProvenance.basis]}
              tone={verdictDisplay.panelTone}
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
                    <h4 className="es-qc-expl-heading">
                      Các nguồn đáp án đang mâu thuẫn ({competingAnswers.length})
                    </h4>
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
                              Nguồn {cIdx + 1}: {entry.sourceLabel}
                            </span>
                            <div className="es-qc-conflict-choice">
                              <span>
                                Đáp án đề xuất:{' '}
                                <MathText text={chosenLabels.join(' · ')} inline />
                              </span>
                            </div>
                            <div className="es-qc-conflict-rationale">
                              <MathText text={entry.rationale} />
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
                <div className="es-qc-expl-section">
                  <h4 className="es-qc-expl-heading">Tóm tắt</h4>
                  <div className="es-qc-expl-summary">
                    <MathText text={question.explanation.summary} />
                  </div>
                </div>

                {/* Correct reasoning */}
                <div className="es-qc-expl-section">
                  <h4 className="es-qc-expl-heading">Lập luận chi tiết</h4>
                  <MathText text={question.explanation.correctReasoning} />
                </div>

                {/* Calculation steps */}
                {question.explanation.calculationSteps &&
                question.explanation.calculationSteps.length > 0 ? (
                  <div className="es-qc-expl-section">
                    <h4 className="es-qc-expl-heading">Các bước tính toán</h4>
                    <ol className="es-qc-steps">
                      {question.explanation.calculationSteps.map((step, sIdx) => (
                        <li key={`step-${sIdx}`}>
                          <MathText text={step} />
                        </li>
                      ))}
                    </ol>
                  </div>
                ) : null}

                {/* Per-option explanations aligned with rendered letter */}
                {hasOptionExplanations ? (
                  <div className="es-qc-expl-section">
                    <h4 className="es-qc-expl-heading">Phân tích từng phương án</h4>
                    <ul className="es-qc-opt-expl-list">
                      {renderedOptions.map((opt, oIdx) => {
                        const explText = question.optionExplanations[opt.id]?.trim();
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
                  </div>
                ) : null}

                {/* Common pitfalls */}
                {question.explanation.commonPitfalls &&
                question.explanation.commonPitfalls.length > 0 ? (
                  <div className="es-qc-expl-section">
                    <h4 className="es-qc-expl-heading">Bẫy thường gặp</h4>
                    <ul className="es-qc-pitfalls">
                      {question.explanation.commonPitfalls.map((pitfall, pIdx) => (
                        <li key={`pit-${pIdx}`}>
                          <MathText text={pitfall} inline />
                        </li>
                      ))}
                    </ul>
                  </div>
                ) : null}

                {/* Key takeaway */}
                {question.explanation.keyTakeaway ? (
                  <div className="es-qc-takeaway">
                    <Lightbulb size={16} aria-hidden="true" />
                    <div>
                      <strong>Điểm cốt lõi cần nhớ: </strong>
                      <MathText text={question.explanation.keyTakeaway} inline />
                    </div>
                  </div>
                ) : null}

                {/* Provenance note + SourceLinkChips + Related Lessons */}
                <div className="es-qc-provenance">
                  <div className="es-qc-provenance-row">
                    <strong>Cơ sở xác minh:</strong>
                    <span>{ANSWER_BASIS_LABEL[question.answerProvenance.basis]}</span>
                    {question.answerProvenance.scriptVerified ? (
                      <span className="es-qc-exam-ref">Đã kiểm toán bằng script</span>
                    ) : null}
                  </div>
                  <div>
                    <MathText text={question.answerProvenance.verificationNotes} inline />
                  </div>

                  {combinedSourceRefs.length > 0 ? (
                    <div className="es-qc-chip-row" aria-label="Nguồn học liệu gốc">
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
                    </div>
                  ) : null}

                  {question.relatedLessonIds.length > 0 ? (
                    <div className="es-qc-chip-row" aria-label="Bài học liên quan">
                      {question.relatedLessonIds.map((lessonId) => {
                        const lesson = lookupItem(lessonsById, lessonId);
                        return (
                          <RelatedLessonChip
                            key={lessonId}
                            subjectId={question.subjectId}
                            lessonId={lessonId}
                            title={lesson ? `Bài học: ${lesson.title}` : lessonId}
                          />
                        );
                      })}
                    </div>
                  ) : null}
                </div>
              </div>
            </CollapsiblePanel>
          )}
        </>
      ) : null}

      {footerSlot ? <footer className="es-qc-footer">{footerSlot}</footer> : null}
    </article>
  );
}
