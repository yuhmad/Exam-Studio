import {
  useEffect,
  useId,
  useRef,
  useState,
  type FormEvent,
} from 'react';
import { createPortal } from 'react-dom';
import { Check, Copy, Flag, X } from 'lucide-react';
import type {
  IssueReportCategory,
  IssueReportRecord,
  Question,
} from '@/core/types';
import { createRuntimeId } from '@/core/utils';
import { db } from '@/storage';
import './practice.css';

const MAX_DESCRIPTION_LEN = 2000;
const MAX_SUGGESTED_FIX_LEN = 1000;

const FOCUSABLE_SELECTOR = [
  'a[href]',
  'button:not([disabled])',
  'input:not([disabled]):not([type="hidden"])',
  'select:not([disabled])',
  'textarea:not([disabled])',
  '[tabindex]:not([tabindex="-1"])',
].join(',');

export interface IssueCategoryOption {
  readonly value: IssueReportCategory;
  readonly label: string;
  readonly helper: string;
}

export const ISSUE_CATEGORY_OPTIONS: readonly IssueCategoryOption[] = [
  {
    value: 'WRONG_ANSWER',
    label: 'Đáp án sai hoặc mâu thuẫn với slide/đề gốc',
    helper: 'Nêu rõ phương án đúng và trang tài liệu đối chiếu nếu có.',
  },
  {
    value: 'AMBIGUOUS_STEM',
    label: 'Đề bài / phương án mơ hồ, thiếu dữ kiện',
    helper: 'Chỉ rõ cụm từ gây hiểu nhầm hoặc dữ kiện bị thiếu.',
  },
  {
    value: 'KATEX_OR_TYPO',
    label: 'Lỗi công thức KaTeX, chính tả hoặc OCR',
    helper: 'Chép lại đoạn bị lỗi hiển thị hoặc ký hiệu toán học sai.',
  },
  {
    value: 'MISSING_OR_BROKEN_FIGURE',
    label: 'Thiếu hình ảnh / sơ đồ UML mờ hoặc sai hình',
    helper: 'Mô tả hình gốc cần bổ sung và số trang PDF.',
  },
  {
    value: 'WRONG_SOURCE_PAGE',
    label: 'Sai liên kết nguồn hoặc lệch số trang PDF',
    helper: 'Cho biết tên tài liệu và số trang PDF chính xác.',
  },
  {
    value: 'OTHER',
    label: 'Góp ý khác',
    helper: 'Mô tả vấn đề bạn gặp phải với câu hỏi này.',
  },
] as const;

/**
 * Shared ref-counted body scroll lock matching `ConfirmModal` & `FigureViewer` (`REG-004`).
 */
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

export interface IssueReportModalProps {
  open: boolean;
  question: Question | null;
  onClose: () => void;
  onSubmitted?: (record: IssueReportRecord) => void;
}

export function IssueReportModal({
  open,
  question,
  onClose,
  onSubmitted,
}: IssueReportModalProps) {
  const titleId = useId();
  const categoryId = useId();
  const descId = useId();
  const fixId = useId();

  const dialogRef = useRef<HTMLDivElement | null>(null);
  const selectRef = useRef<HTMLSelectElement | null>(null);
  const prevFocusRef = useRef<HTMLElement | null>(null);

  const [category, setCategory] = useState<IssueReportCategory>('WRONG_ANSWER');
  const [description, setDescription] = useState('');
  const [suggestedFix, setSuggestedFix] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  // Reset form each time modal opens for a question
  useEffect(() => {
    if (!open) return;
    setCategory('WRONG_ANSWER');
    setDescription('');
    setSuggestedFix('');
    setErrorMsg(null);
    setSubmitting(false);
    setCopied(false);
  }, [open, question?.id]);

  // Ref-counted scroll lock + focus restore + Escape & focus trap
  useEffect(() => {
    if (!open || !question) return undefined;

    prevFocusRef.current =
      document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const releaseLock = acquireBodyScrollLock();

    const rafId = window.requestAnimationFrame(() => {
      selectRef.current?.focus();
    });

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !submitting) {
        e.preventDefault();
        e.stopPropagation();
        onClose();
        return;
      }

      if (e.key === 'Tab' && dialogRef.current) {
        const focusables = Array.from(
          dialogRef.current.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR),
        );
        if (focusables.length === 0) return;
        const first = focusables[0];
        const last = focusables[focusables.length - 1];
        if (!first || !last) return;

        if (e.shiftKey) {
          if (document.activeElement === first || !dialogRef.current.contains(document.activeElement)) {
            e.preventDefault();
            last.focus();
          }
        } else if (
          document.activeElement === last ||
          !dialogRef.current.contains(document.activeElement)
        ) {
          e.preventDefault();
          first.focus();
        }
      }
    };

    document.addEventListener('keydown', handleKeyDown, true);

    return () => {
      window.cancelAnimationFrame(rafId);
      document.removeEventListener('keydown', handleKeyDown, true);
      releaseLock();
      prevFocusRef.current?.focus?.();
    };
  }, [open, question, submitting, onClose]);

  if (!open || !question || typeof document === 'undefined') {
    return null;
  }

  const primarySource = question.sourceRefs[0] ?? question.answerProvenance.primarySource;
  const activeOption =
    ISSUE_CATEGORY_OPTIONS.find((item) => item.value === category) ?? ISSUE_CATEGORY_OPTIONS[0];

  const buildMarkdownSummary = (): string => {
    const lines = [
      `### Báo lỗi câu hỏi \`${question.id}\``,
      `- **Môn học:** \`${question.subjectId.toUpperCase()}\``,
      `- **Trạng thái xác minh hiện tại:** \`${question.verificationStatus}\``,
      `- **Phiên bản nội dung / đáp án:** \`${question.contentVersion}\` (contract v${question.answerContractVersion})`,
      primarySource
        ? `- **Nguồn tham chiếu:** \`${primarySource.materialId}\`${primarySource.pdfPage ? ` (tr. ${primarySource.pdfPage})` : ''}`
        : '- **Nguồn tham chiếu:** (không có)',
      `- **Loại lỗi:** ${activeOption?.label ?? category} (\`${category}\`)`,
      '',
      '**Mô tả vấn đề:**',
      description.trim() || '_(chưa nhập)_',
    ];
    if (suggestedFix.trim()) {
      lines.push('', '**Đề xuất chỉnh sửa:**', suggestedFix.trim());
    }
    return lines.join('\n');
  };

  const handleCopyMarkdown = async () => {
    try {
      await navigator.clipboard.writeText(buildMarkdownSummary());
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      setErrorMsg('Trình duyệt không cho phép sao chép tự động. Bạn vẫn có thể lưu báo cáo cục bộ.');
    }
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const cleanDesc = description.trim();
    const cleanFix = suggestedFix.trim();

    if (cleanDesc.length < 5) {
      setErrorMsg('Vui lòng mô tả lỗi tối thiểu 5 ký tự để dễ đối chiếu sau này.');
      return;
    }

    setSubmitting(true);
    setErrorMsg(null);

    const now = Date.now();
    const record: IssueReportRecord = {
      reportId: createRuntimeId('rep'),
      subjectId: question.subjectId,
      questionId: question.id,
      lessonId: question.relatedLessonIds[0] ?? null,
      materialId: primarySource?.materialId ?? null,
      category,
      description: cleanDesc.slice(0, MAX_DESCRIPTION_LEN),
      ...(cleanFix.length > 0 ? { suggestedFix: cleanFix.slice(0, MAX_SUGGESTED_FIX_LEN) } : {}),
      status: 'open',
      createdAt: now,
      updatedAt: now,
    };

    try {
      await db.issueReports.put(record);
      onSubmitted?.(record);
      onClose();
    } catch (err) {
      const detail = err instanceof Error ? err.message : String(err);
      setErrorMsg(`Không thể lưu báo cáo vào IndexedDB (${detail}).`);
      setSubmitting(false);
    }
  };

  return createPortal(
    <div
      className="es-irm-backdrop"
      role="presentation"
      onClick={(e) => {
        if (e.target === e.currentTarget && !submitting) {
          onClose();
        }
      }}
    >
      <div
        ref={dialogRef}
        className="es-irm-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
      >
        <div className="es-irm-header">
          <div className="es-irm-title-wrap">
            <Flag size={18} aria-hidden="true" />
            <h2 className="es-irm-title" id={titleId}>
              Báo lỗi câu hỏi
            </h2>
          </div>
          <button
            type="button"
            className="es-pr-btn es-pr-btn--ghost es-pr-btn--icon"
            aria-label="Đóng hộp thoại báo lỗi"
            disabled={submitting}
            onClick={onClose}
          >
            <X size={18} aria-hidden="true" />
          </button>
        </div>

        <form onSubmit={(e) => void handleSubmit(e)}>
          <div className="es-irm-body">
            <div className="es-irm-context">
              <span>Môn:</span>
              <span className="es-irm-code">{question.subjectId.toUpperCase()}</span>
              <span aria-hidden="true">·</span>
              <span>Mã câu:</span>
              <span className="es-irm-code">{question.id}</span>
              {primarySource ? (
                <>
                  <span aria-hidden="true">·</span>
                  <span>
                    Nguồn: <span className="es-irm-code">{primarySource.materialId}</span>
                    {primarySource.pdfPage ? ` (tr. ${primarySource.pdfPage})` : ''}
                  </span>
                </>
              ) : null}
            </div>

            <div className="es-irm-field">
              <label className="es-irm-label" htmlFor={categoryId}>
                Loại vấn đề <span className="es-irm-required">*</span>
              </label>
              <select
                ref={selectRef}
                id={categoryId}
                className="es-pr-select"
                value={category}
                onChange={(e) => setCategory(e.target.value as IssueReportCategory)}
                disabled={submitting}
              >
                {ISSUE_CATEGORY_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
              {activeOption ? (
                <div className="es-irm-field-foot">
                  <span>{activeOption.helper}</span>
                </div>
              ) : null}
            </div>

            <div className="es-irm-field">
              <label className="es-irm-label" htmlFor={descId}>
                Mô tả chi tiết <span className="es-irm-required">*</span>
              </label>
              <textarea
                id={descId}
                className="es-irm-textarea"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                maxLength={MAX_DESCRIPTION_LEN}
                placeholder="Ví dụ: Ở slide Chương 4 trang 18, công thức margin là 2/||w|| chứ không phải 1/||w||..."
                required
                disabled={submitting}
              />
              <div className="es-irm-field-foot">
                <span>Tối thiểu 5 ký tự</span>
                <span>
                  {description.length} / {MAX_DESCRIPTION_LEN}
                </span>
              </div>
            </div>

            <div className="es-irm-field">
              <label className="es-irm-label" htmlFor={fixId}>
                Đề xuất sửa (tùy chọn)
              </label>
              <textarea
                id={fixId}
                className="es-irm-textarea es-irm-textarea--short"
                value={suggestedFix}
                onChange={(e) => setSuggestedFix(e.target.value)}
                maxLength={MAX_SUGGESTED_FIX_LEN}
                placeholder="Đáp án đề xuất, trang PDF đúng hoặc đoạn nội dung sửa..."
                disabled={submitting}
              />
              <div className="es-irm-field-foot">
                <span>Không bắt buộc</span>
                <span>
                  {suggestedFix.length} / {MAX_SUGGESTED_FIX_LEN}
                </span>
              </div>
            </div>

            {errorMsg ? (
              <div className="es-irm-error" role="alert">
                {errorMsg}
              </div>
            ) : null}

            <p className="es-irm-note">
              Báo cáo được lưu cục bộ trong trình duyệt (IndexedDB) và đi kèm khi bạn xuất bản sao lưu JSON trong mục Cài đặt. Không có dữ liệu nào bị gửi ra máy chủ bên ngoài.
            </p>
          </div>

          <div className="es-irm-footer">
            <button
              type="button"
              className="es-pr-btn es-pr-btn--sm"
              onClick={() => void handleCopyMarkdown()}
              disabled={submitting}
            >
              {copied ? <Check size={14} aria-hidden="true" /> : <Copy size={14} aria-hidden="true" />}
              <span>{copied ? 'Đã sao chép' : 'Sao chép Markdown'}</span>
            </button>

            <div className="es-irm-footer-right">
              <button
                type="button"
                className="es-pr-btn"
                onClick={onClose}
                disabled={submitting}
              >
                Hủy
              </button>
              <button
                type="submit"
                className="es-pr-btn es-pr-btn--primary"
                disabled={submitting || description.trim().length === 0}
              >
                {submitting ? 'Đang lưu...' : 'Lưu báo cáo'}
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>,
    document.body,
  );
}
