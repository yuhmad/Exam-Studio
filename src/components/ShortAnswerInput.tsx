import { useId, type KeyboardEvent } from 'react';
import { CheckCircle2, HelpCircle, RotateCcw, Terminal, XCircle } from 'lucide-react';
import type { QuestionGradeResult } from '@/core/engine/grading';
import type { ShortAnswerConfig, VerificationStatus } from '@/core/types';

export interface ShortAnswerInputProps {
  readonly questionId: string;
  readonly config: ShortAnswerConfig;
  readonly value: string;
  readonly onChange?: (nextValue: string) => void;
  readonly onSubmit?: () => void;
  readonly disabled?: boolean;
  readonly mode: 'practice' | 'exam' | 'review';
  readonly gradeResult?: QuestionGradeResult | null;
  readonly showSolution?: boolean;
  readonly verificationStatus: VerificationStatus;
  readonly draftSavedState?: 'idle' | 'saving' | 'saved';
}

function getInputHintLabel(config: ShortAnswerConfig): string {
  const parts: string[] = [];
  if (config.inputMode === 'java_output') {
    parts.push('Nhập đúng kết quả in ra màn hình');
  } else if (config.inputMode === 'java_code') {
    parts.push('Nhập biểu thức / định danh Java');
  } else {
    parts.push('Nhập câu trả lời ngắn');
  }
  if (config.caseSensitive) {
    parts.push('phân biệt chữ hoa/thường');
  }
  if (config.multiline) {
    parts.push('hỗ trợ nhiều dòng (Enter để xuống dòng)');
  }
  return parts.join(' · ');
}

export function ShortAnswerInput({
  questionId,
  config,
  value,
  onChange,
  onSubmit,
  disabled = false,
  mode,
  gradeResult,
  showSolution = false,
  verificationStatus,
  draftSavedState = 'idle',
}: ShortAnswerInputProps) {
  const inputId = useId();
  const hintId = useId();

  const isExamMode = mode === 'exam';
  const isReviewMode = mode === 'review';
  const isInteractive = !disabled && !isReviewMode && Boolean(onChange);
  const revealAnswers =
    !isExamMode && (isReviewMode || showSolution || Boolean(gradeResult));
  const isCodeFont = config.inputMode === 'java_output' || config.inputMode === 'java_code';

  let stateClass = '';
  if (revealAnswers && gradeResult) {
    if (gradeResult.outcome === 'CORRECT') stateClass = 'is-correct';
    else if (gradeResult.outcome === 'INCORRECT') stateClass = 'is-incorrect';
    else if (
      gradeResult.outcome === 'PROVISIONAL_MATCH' ||
      gradeResult.outcome === 'PROVISIONAL_MISMATCH'
    ) {
      stateClass = 'is-provisional';
    }
  }

  const handleKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter' && !e.shiftKey && onSubmit && !isExamMode && !gradeResult) {
      e.preventDefault();
      onSubmit();
    }
  };

  const placeholder =
    config.placeholder ??
    (config.multiline
      ? 'Nhập kết quả (có thể xuống dòng)...'
      : config.inputMode === 'java_output'
        ? 'Ví dụ: 12 hoặc Compile error'
        : 'Nhập câu trả lời của bạn...');

  const acceptedAnswers = config.acceptedAnswers ?? [];

  return (
    <div
      className={`es-short-ans ${stateClass}`}
      data-short-answer={questionId}
    >
      <div className="es-short-ans__header">
        <label className="es-short-ans__label" htmlFor={inputId}>
          <Terminal size={14} aria-hidden="true" />
          <span>Câu trả lời ngắn</span>
        </label>
        <div className="es-short-ans__header-meta">
          {draftSavedState === 'saving' ? (
            <span className="es-draft-pill es-draft-pill--saving" role="status">
              Đang lưu nháp…
            </span>
          ) : draftSavedState === 'saved' ? (
            <span className="es-draft-pill es-draft-pill--saved" role="status">
              Đã lưu nháp
            </span>
          ) : null}
          {isInteractive && value.length > 0 ? (
            <button
              type="button"
              className="es-short-ans__clear"
              onClick={() => onChange?.('')}
              aria-label="Xóa câu trả lời"
            >
              <RotateCcw size={12} aria-hidden="true" />
              <span>Xóa</span>
            </button>
          ) : null}
        </div>
      </div>

      <p className="es-short-ans__hint" id={hintId}>
        {getInputHintLabel(config)}
        {!isExamMode && config.gradingHintVi ? ` — ${config.gradingHintVi}` : ''}
      </p>

      {config.multiline ? (
        <textarea
          id={inputId}
          className={`es-short-ans__textarea ${isCodeFont ? 'es-short-ans__input--mono' : ''}`}
          value={value}
          onChange={(e) => onChange?.(e.target.value)}
          disabled={!isInteractive}
          readOnly={isReviewMode}
          rows={4}
          placeholder={placeholder}
          aria-describedby={hintId}
          spellCheck={false}
          autoComplete="off"
          autoCorrect="off"
          autoCapitalize="off"
        />
      ) : (
        <input
          id={inputId}
          type="text"
          className={`es-short-ans__input ${isCodeFont ? 'es-short-ans__input--mono' : ''}`}
          value={value}
          onChange={(e) => onChange?.(e.target.value)}
          onKeyDown={handleKeyDown}
          disabled={!isInteractive}
          readOnly={isReviewMode}
          placeholder={placeholder}
          aria-describedby={hintId}
          spellCheck={false}
          autoComplete="off"
          autoCorrect="off"
          autoCapitalize="off"
        />
      )}

      {/* Reveal accepted variants ONLY in Practice (checked/revealed) or Review — NEVER in Exam mode */}
      {revealAnswers &&
      acceptedAnswers.length > 0 &&
      (verificationStatus === 'VERIFIED' || verificationStatus === 'PROVISIONAL') ? (
        <div
          className={`es-short-ans__accepted ${verificationStatus === 'PROVISIONAL' ? 'is-provisional' : ''}`}
        >
          <div className="es-short-ans__accepted-title">
            {verificationStatus === 'VERIFIED' ? (
              gradeResult?.outcome === 'INCORRECT' ? (
                <XCircle size={14} aria-hidden="true" />
              ) : (
                <CheckCircle2 size={14} aria-hidden="true" />
              )
            ) : (
              <HelpCircle size={14} aria-hidden="true" />
            )}
            <span>
              {verificationStatus === 'VERIFIED'
                ? acceptedAnswers.length > 1
                  ? 'Các đáp án được chấp nhận:'
                  : 'Đáp án đúng:'
                : 'Đáp án tham khảo:'}
            </span>
          </div>

          <div className="es-short-ans__variants">
            {acceptedAnswers.map((ans, idx) => (
              <pre key={idx} className="es-short-ans__variant-box">
                <code>{ans}</code>
              </pre>
            ))}
          </div>
        </div>
      ) : null}
    </div>
  );
}
