import {
  useCallback,
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent,
} from 'react';
import {
  CheckCircle2,
  ClipboardCheck,
  Clock,
  Code2,
  AlertTriangle,
  RotateCcw,
  Save,
  Sparkles,
} from 'lucide-react';
import type { SelfCheckOutcome, WrittenAnswerConfig } from '@/core/types';
import { CodeBlockView } from './CodeBlockView';
import { MathText } from './MathText';

export interface WrittenAnswerPanelProps {
  readonly questionId: string;
  readonly config: WrittenAnswerConfig;
  readonly value: string;
  readonly onChange?: (nextValue: string) => void;
  readonly disabled?: boolean;
  readonly mode: 'practice' | 'exam' | 'review';
  /** Reveals model solution + self-check rubric in `practice` mode. Strictly ignored in `exam` mode. */
  readonly showSolution?: boolean;
  readonly selfCheckOutcome?: SelfCheckOutcome;
  readonly selfCheckRubricIds?: readonly string[];
  readonly onSaveSelfCheck?: (
    outcome: SelfCheckOutcome,
    rubricIds: string[],
  ) => void | Promise<void>;
  readonly savingSelfCheck?: boolean;
  readonly draftSavedState?: 'idle' | 'saving' | 'saved';
}

const OUTCOME_OPTIONS: ReadonlyArray<{
  readonly value: SelfCheckOutcome;
  readonly label: string;
  readonly tone: 'success' | 'warning' | 'error';
}> = [
  { value: 'correct', label: 'Đạt đầy đủ', tone: 'success' },
  { value: 'partial', label: 'Đạt một phần', tone: 'warning' },
  { value: 'incorrect', label: 'Chưa đạt / Cần ôn lại', tone: 'error' },
];

const RESPONSE_FORMAT_LABEL: Record<WrittenAnswerConfig['responseFormat'], string> = {
  java_code: 'Viết mã Java',
  explanation: 'Giải thích / Tự luận',
  uml_text: 'Thiết kế / UML',
  mixed: 'Tự luận & Mã Java',
};

function suggestOutcomeFromRubric(
  rubric: WrittenAnswerConfig['rubric'],
  checkedSet: ReadonlySet<string>,
): SelfCheckOutcome {
  if (rubric.length === 0 || checkedSet.size === 0) return 'incorrect';
  if (checkedSet.size === rubric.length) return 'correct';
  const allRequiredMet = rubric
    .filter((item) => item.required)
    .every((item) => checkedSet.has(item.id));
  if (allRequiredMet && checkedSet.size >= Math.ceil(rubric.length * 0.8)) {
    return 'correct';
  }
  return 'partial';
}

export function WrittenAnswerPanel({
  questionId,
  config,
  value,
  onChange,
  disabled = false,
  mode,
  showSolution = false,
  selfCheckOutcome,
  selfCheckRubricIds,
  onSaveSelfCheck,
  savingSelfCheck = false,
  draftSavedState = 'idle',
}: WrittenAnswerPanelProps) {
  const textareaId = useId();
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);
  const [tabIndentEnabled, setTabIndentEnabled] = useState(
    config.responseFormat === 'java_code' || config.responseFormat === 'mixed',
  );
  const [checkedRubricIds, setCheckedRubricIds] = useState<string[]>(
    () => [...(selfCheckRubricIds ?? [])],
  );
  const [selectedOutcome, setSelectedOutcome] = useState<SelfCheckOutcome | ''>(
    selfCheckOutcome ?? '',
  );
  const [justSaved, setJustSaved] = useState(false);

  // Sync local self-check state when switching questions or when persisted props load
  useEffect(() => {
    setCheckedRubricIds([...(selfCheckRubricIds ?? [])]);
    setSelectedOutcome(selfCheckOutcome ?? '');
    setJustSaved(false);
  }, [questionId, selfCheckOutcome, selfCheckRubricIds]);

  const isExamMode = mode === 'exam';
  const isReviewMode = mode === 'review';
  const isInteractive = !disabled && !isReviewMode && Boolean(onChange);
  const revealSelfCheck = !isExamMode && (isReviewMode || showSolution);

  const checkedSet = useMemo(() => new Set(checkedRubricIds), [checkedRubricIds]);
  const lineCount = useMemo(
    () => (value.length === 0 ? 0 : value.replace(/\r\n?/g, '\n').split('\n').length),
    [value],
  );

  const handleToggleRubricItem = useCallback(
    (rubricId: string) => {
      setJustSaved(false);
      setCheckedRubricIds((prev) => {
        const next = prev.includes(rubricId)
          ? prev.filter((id) => id !== rubricId)
          : [...prev, rubricId];
        setSelectedOutcome(suggestOutcomeFromRubric(config.rubric, new Set(next)));
        return next;
      });
    },
    [config.rubric],
  );

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (!isInteractive || !onChange) return;
    if (e.key === 'Escape') {
      e.currentTarget.blur();
      return;
    }
    if (e.key === 'Tab' && tabIndentEnabled) {
      e.preventDefault();
      const el = e.currentTarget;
      const start = el.selectionStart;
      const end = el.selectionEnd;

      if (e.shiftKey) {
        // Outdent up to 4 spaces at start of the current line
        const lineStart = value.lastIndexOf('\n', start - 1) + 1;
        const linePrefix = value.slice(lineStart, lineStart + 4);
        let removeCount = 0;
        if (linePrefix.startsWith('\t')) {
          removeCount = 1;
        } else {
          while (removeCount < 4 && linePrefix[removeCount] === ' ') {
            removeCount += 1;
          }
        }
        if (removeCount > 0) {
          const next = value.slice(0, lineStart) + value.slice(lineStart + removeCount);
          onChange(next);
          window.requestAnimationFrame(() => {
            if (textareaRef.current) {
              const nextStart = Math.max(lineStart, start - removeCount);
              const nextEnd = Math.max(lineStart, end - removeCount);
              textareaRef.current.setSelectionRange(nextStart, nextEnd);
            }
          });
        }
        return;
      }

      const indent = '    ';
      const next = value.slice(0, start) + indent + value.slice(end);
      onChange(next);
      window.requestAnimationFrame(() => {
        if (textareaRef.current) {
          const pos = start + indent.length;
          textareaRef.current.setSelectionRange(pos, pos);
        }
      });
    }
  };

  const handleInsertIndent = () => {
    if (!isInteractive || !onChange) return;
    const el = textareaRef.current;
    if (!el) {
      onChange(`${value}    `);
      return;
    }
    const start = el.selectionStart;
    const end = el.selectionEnd;
    const next = `${value.slice(0, start)}    ${value.slice(end)}`;
    onChange(next);
    window.requestAnimationFrame(() => {
      if (textareaRef.current) {
        textareaRef.current.focus();
        textareaRef.current.setSelectionRange(start + 4, start + 4);
      }
    });
  };

  const handleRestoreStarter = () => {
    if (!isInteractive || !onChange || !config.starterCode) return;
    onChange(config.starterCode);
  };

  const handleSave = async () => {
    if (!onSaveSelfCheck) return;
    const outcomeToSave: SelfCheckOutcome =
      selectedOutcome || suggestOutcomeFromRubric(config.rubric, checkedSet);
    setSelectedOutcome(outcomeToSave);
    await onSaveSelfCheck(outcomeToSave, checkedRubricIds);
    setJustSaved(true);
  };

  const hasSavedState = Boolean(selfCheckOutcome);

  return (
    <div className="es-written" data-written-answer={questionId}>
      {/* Editor Header */}
      <div className="es-written__header">
        <label className="es-written__label" htmlFor={textareaId}>
          <Code2 size={15} aria-hidden="true" />
          <span>{RESPONSE_FORMAT_LABEL[config.responseFormat]}</span>
          {config.suggestedMinutes ? (
            <span className="es-written__meta-pill">
              <Clock size={12} aria-hidden="true" />
              Gợi ý ~{config.suggestedMinutes} phút
            </span>
          ) : null}
        </label>

        <div className="es-written__status">
          {draftSavedState === 'saving' ? (
            <span className="es-draft-pill es-draft-pill--saving" role="status">
              Đang lưu nháp…
            </span>
          ) : draftSavedState === 'saved' ? (
            <span className="es-draft-pill es-draft-pill--saved" role="status">
              Đã lưu nháp
            </span>
          ) : null}
          <span className="es-written__counts">
            {lineCount} dòng · {value.length.toLocaleString('vi-VN')} ký tự
          </span>
        </div>
      </div>

      {/* Editor Helper Bar */}
      {isInteractive ? (
        <div className="es-written__toolbar">
          <div className="es-written__toolbar-left">
            <label className="es-written__tab-toggle">
              <input
                type="checkbox"
                checked={tabIndentEnabled}
                onChange={(e) => setTabIndentEnabled(e.target.checked)}
              />
              <span>Tab chèn 4 dấu cách (Esc để rời ô)</span>
            </label>
          </div>
          <div className="es-written__toolbar-right">
            <button
              type="button"
              className="es-written__tool-btn"
              onClick={handleInsertIndent}
            >
              + Thụt lề
            </button>
            {config.starterCode ? (
              <button
                type="button"
                className="es-written__tool-btn"
                onClick={handleRestoreStarter}
              >
                <Sparkles size={12} aria-hidden="true" />
                <span>Chèn khung mẫu</span>
              </button>
            ) : null}
            {value.length > 0 ? (
              <button
                type="button"
                className="es-written__tool-btn"
                onClick={() => onChange?.('')}
              >
                <RotateCcw size={12} aria-hidden="true" />
                <span>Xóa nháp</span>
              </button>
            ) : null}
          </div>
        </div>
      ) : null}

      {/* Monospace Written / Code Textarea */}
      <textarea
        ref={textareaRef}
        id={textareaId}
        className="es-written__textarea"
        value={value}
        onChange={(e) => onChange?.(e.target.value)}
        onKeyDown={handleKeyDown}
        disabled={!isInteractive}
        readOnly={isReviewMode}
        rows={isReviewMode ? Math.min(16, Math.max(5, lineCount + 1)) : 10}
        placeholder={
          config.placeholder ??
          (config.responseFormat === 'java_code'
            ? '// Viết lời giải Java của bạn tại đây...\n// Nháp tự động lưu sau mỗi 1 giây.'
            : 'Trình bày lời giải của bạn tại đây...')
        }
        spellCheck={false}
        autoComplete="off"
        autoCorrect="off"
        autoCapitalize="off"
      />

      {isExamMode ? (
        <p className="es-written__exam-note">
          Câu tự luận/viết mã không chấm tự động trong lúc làm bài. Sau khi nộp bài, hệ thống sẽ
          mở lời giải mẫu và barem để bạn tự đối chiếu.
        </p>
      ) : null}

      {/* Post-check / Post-submit Model Solution + Interactive Self-Check Rubric */}
      {revealSelfCheck ? (
        <div className="es-written__solution-wrap" data-written-self-check={questionId}>
          <div className="es-written__selfcheck-banner">
            <ClipboardCheck size={16} aria-hidden="true" />
            <div>
              <strong>Lời giải mẫu &amp; Barem tự đối chiếu (Tự chấm)</strong>
              <p>
                Phần tự luận được tách riêng khỏi điểm trắc nghiệm tự động. Hãy tick từng tiêu chí
                đạt được bên dưới để lưu tiến độ ôn tập.
              </p>
            </div>
          </div>

          {/* Model Solution */}
          <div className="es-written__model">
            <h4 className="es-written__subheading">Lời giải mẫu tham khảo</h4>
            {config.modelCodeBlock ? (
              <CodeBlockView
                code={config.modelCodeBlock.code}
                language={config.modelCodeBlock.language}
                caption={config.modelCodeBlock.caption}
                filename={config.modelCodeBlock.filename}
                highlightLines={config.modelCodeBlock.highlightLines}
                showLineNumbers={config.modelCodeBlock.showLineNumbers ?? true}
              />
            ) : null}
            {config.responseFormat === 'java_code' &&
            !config.modelSolution.includes('```') ? (
              <CodeBlockView
                code={config.modelSolution}
                language="java"
                showLineNumbers
              />
            ) : (
              <div className="es-written__model-prose">
                <MathText text={config.modelSolution} />
              </div>
            )}
          </div>

          {/* Common Errors */}
          {config.commonErrors && config.commonErrors.length > 0 ? (
            <div className="es-written__errors">
              <h4 className="es-written__subheading">
                <AlertTriangle size={14} aria-hidden="true" />
                <span>Lỗi thường gặp cần tránh</span>
              </h4>
              <ul className="es-written__error-list">
                {config.commonErrors.map((err, idx) => (
                  <li key={idx}>
                    <MathText text={err} inline />
                  </li>
                ))}
              </ul>
            </div>
          ) : null}

          {/* Interactive Rubric Checklist */}
          <div className="es-written__rubric">
            <div className="es-written__rubric-head">
              <h4 className="es-written__subheading">
                Barem tự đối chiếu ({checkedRubricIds.length}/{config.rubric.length} tiêu chí)
              </h4>
              {hasSavedState ? (
                <span className="es-written__saved-badge">
                  <CheckCircle2 size={13} aria-hidden="true" />
                  <span>
                    Đã lưu:{' '}
                    {OUTCOME_OPTIONS.find((o) => o.value === selfCheckOutcome)?.label ??
                      selfCheckOutcome}
                  </span>
                </span>
              ) : null}
            </div>

            <ul className="es-written__rubric-list">
              {config.rubric.map((item) => {
                const isChecked = checkedSet.has(item.id);
                return (
                  <li
                    key={item.id}
                    className={`es-written__rubric-item ${isChecked ? 'is-checked' : ''}`}
                  >
                    <label className="es-written__rubric-label">
                      <input
                        type="checkbox"
                        checked={isChecked}
                        onChange={() => handleToggleRubricItem(item.id)}
                        disabled={!onSaveSelfCheck || savingSelfCheck}
                      />
                      <span className="es-written__rubric-text">
                        <span className="es-written__rubric-criterion">
                          <MathText text={item.criterion} inline />
                          {item.pointsWeight !== undefined ? (
                            <span className="es-written__rubric-weight">
                              ({item.pointsWeight}đ tham khảo)
                            </span>
                          ) : null}
                          {!item.required ? (
                            <span className="es-written__rubric-opt">tùy chọn</span>
                          ) : null}
                        </span>
                        {item.detail ? (
                          <span className="es-written__rubric-detail">
                            <MathText text={item.detail} inline />
                          </span>
                        ) : null}
                      </span>
                    </label>
                  </li>
                );
              })}
            </ul>

            {onSaveSelfCheck ? (
              <div className="es-written__outcome-row">
                <div
                  className="es-written__outcome-choices"
                  role="radiogroup"
                  aria-label="Kết quả tự đối chiếu"
                >
                  {OUTCOME_OPTIONS.map((opt) => {
                    const active = selectedOutcome === opt.value;
                    return (
                      <button
                        key={opt.value}
                        type="button"
                        role="radio"
                        aria-checked={active}
                        className={`es-written__outcome-btn es-written__outcome-btn--${opt.tone} ${active ? 'is-active' : ''}`}
                        onClick={() => {
                          setSelectedOutcome(opt.value);
                          setJustSaved(false);
                        }}
                        disabled={savingSelfCheck}
                      >
                        {opt.label}
                      </button>
                    );
                  })}
                </div>

                <button
                  type="button"
                  className="es-written__save-btn"
                  onClick={() => void handleSave()}
                  disabled={savingSelfCheck}
                >
                  <Save size={14} aria-hidden="true" />
                  <span>
                    {savingSelfCheck
                      ? 'Đang lưu...'
                      : justSaved
                        ? 'Đã lưu tự chấm'
                        : hasSavedState
                          ? 'Cập nhật tự chấm'
                          : 'Lưu kết quả tự chấm'}
                  </span>
                </button>
              </div>
            ) : null}
          </div>
        </div>
      ) : null}
    </div>
  );
}
