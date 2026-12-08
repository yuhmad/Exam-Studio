import {
  useEffect,
  useId,
  useRef,
  useState,
  type ReactNode,
} from 'react';
import { createPortal } from 'react-dom';
import { AlertTriangle, CircleAlert, Info, X } from 'lucide-react';

const FOCUSABLE_SELECTOR = [
  'a[href]',
  'button:not([disabled])',
  'input:not([disabled]):not([type="hidden"])',
  'select:not([disabled])',
  'textarea:not([disabled])',
  '[tabindex]:not([tabindex="-1"])',
].join(',');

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

export interface ConfirmModalProps {
  open: boolean;
  title: string;
  description?: ReactNode;
  /** Optional rich details (e.g. backup record diff preview or unanswered exam summary). */
  children?: ReactNode;
  confirmLabel?: string;
  cancelLabel?: string;
  tone?: 'default' | 'danger' | 'warning';
  closeOnBackdrop?: boolean;
  closeOnEscape?: boolean;
  confirmDisabled?: boolean;
  loading?: boolean;
  /** Optional phrase the user must type before confirm activates (e.g. subject code on reset). */
  requireConfirmText?: string;
  requireConfirmHint?: string;
  /** Defaults to `'cancel'` for `'danger'` tone to avoid accidental data loss. */
  initialFocus?: 'cancel' | 'confirm';
  onConfirm: () => void;
  onCancel: () => void;
  className?: string;
}

export function ConfirmModal({
  open,
  title,
  description,
  children,
  confirmLabel = 'Xác nhận',
  cancelLabel = 'Hủy',
  tone = 'default',
  closeOnBackdrop = true,
  closeOnEscape = true,
  confirmDisabled = false,
  loading = false,
  requireConfirmText,
  requireConfirmHint,
  initialFocus,
  onConfirm,
  onCancel,
  className,
}: ConfirmModalProps) {
  const titleId = useId();
  const descId = useId();
  const inputId = useId();

  const dialogRef = useRef<HTMLDivElement | null>(null);
  const cancelBtnRef = useRef<HTMLButtonElement | null>(null);
  const confirmBtnRef = useRef<HTMLButtonElement | null>(null);
  const confirmInputRef = useRef<HTMLInputElement | null>(null);
  const prevFocusRef = useRef<HTMLElement | null>(null);
  const [typedText, setTypedText] = useState('');

  useEffect(() => {
    if (!open) {
      setTypedText('');
    }
  }, [open]);

  // Manage body scroll lock, Escape dismiss, Tab focus trap, and focus restore
  useEffect(() => {
    if (!open) return;

    prevFocusRef.current =
      document.activeElement instanceof HTMLElement ? document.activeElement : null;

    const releaseLock = acquireBodyScrollLock();

    const rafId = window.requestAnimationFrame(() => {
      if (requireConfirmText && confirmInputRef.current) {
        confirmInputRef.current.focus();
        return;
      }
      const prefer = initialFocus ?? (tone === 'danger' ? 'cancel' : 'confirm');
      const preferredBtn =
        prefer === 'cancel' ? cancelBtnRef.current : confirmBtnRef.current;
      if (preferredBtn && !preferredBtn.disabled) {
        preferredBtn.focus();
      } else {
        cancelBtnRef.current?.focus();
      }
    });

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && closeOnEscape && !loading) {
        e.preventDefault();
        onCancel();
        return;
      }

      if (e.key === 'Tab') {
        const container = dialogRef.current;
        if (!container) return;
        const focusables = Array.from(
          container.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR),
        ).filter((el) => el.offsetParent !== null || el === document.activeElement);

        if (focusables.length === 0) {
          e.preventDefault();
          return;
        }
        const first = focusables[0]!;
        const last = focusables[focusables.length - 1]!;
        if (e.shiftKey) {
          if (document.activeElement === first || !container.contains(document.activeElement)) {
            e.preventDefault();
            last.focus();
          }
        } else if (
          document.activeElement === last ||
          !container.contains(document.activeElement)
        ) {
          e.preventDefault();
          first.focus();
        }
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => {
      window.cancelAnimationFrame(rafId);
      window.removeEventListener('keydown', handleKeyDown);
      releaseLock();
      const target = prevFocusRef.current;
      if (target && target.isConnected) {
        target.focus();
      }
    };
  }, [open, closeOnEscape, loading, onCancel, initialFocus, tone, requireConfirmText]);

  if (!open || typeof document === 'undefined') {
    return null;
  }

  const textMatches =
    !requireConfirmText ||
    typedText.trim().toLowerCase() === requireConfirmText.trim().toLowerCase();
  const isConfirmDisabled = confirmDisabled || loading || !textMatches;

  const ToneIcon =
    tone === 'danger' ? AlertTriangle : tone === 'warning' ? CircleAlert : Info;

  const confirmBtnVariant =
    tone === 'danger'
      ? 'es-btn--danger'
      : tone === 'warning'
        ? 'es-btn--warning'
        : 'es-btn--primary';

  return createPortal(
    <div
      className="es-modal-backdrop"
      onClick={(e) => {
        if (e.target === e.currentTarget && closeOnBackdrop && !loading) {
          onCancel();
        }
      }}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={description ? descId : undefined}
        className={['es-modal', `es-modal--${tone}`, className ?? '']
          .filter(Boolean)
          .join(' ')}
      >
        <header className="es-modal__header">
          <div className="es-modal__title-wrap">
            <span className={`es-modal__tone-icon es-modal__tone-icon--${tone}`} aria-hidden="true">
              <ToneIcon size={18} strokeWidth={2} />
            </span>
            <h2 id={titleId} className="es-modal__title">
              {title}
            </h2>
          </div>
          <button
            type="button"
            className="es-btn es-btn--ghost es-btn--sm es-btn--icon"
            onClick={onCancel}
            disabled={loading}
            aria-label="Đóng hộp thoại"
            title="Đóng (Esc)"
          >
            <X size={16} strokeWidth={2} aria-hidden="true" />
          </button>
        </header>

        <div className="scroll-region es-modal__body">
          {description && (
            <div id={descId} className="es-modal__desc">
              {description}
            </div>
          )}
          {children}
          {requireConfirmText && (
            <div className="es-modal__confirm-input-group">
              <label htmlFor={inputId} className="es-modal__confirm-label">
                {requireConfirmHint ?? (
                  <>
                    Nhập <code className="es-inline-code">{requireConfirmText}</code> để xác nhận:
                  </>
                )}
              </label>
              <input
                ref={confirmInputRef}
                id={inputId}
                type="text"
                className="es-input"
                value={typedText}
                onChange={(e) => setTypedText(e.target.value)}
                placeholder={requireConfirmText}
                autoComplete="off"
                spellCheck={false}
              />
            </div>
          )}
        </div>

        <footer className="es-modal__footer">
          <button
            ref={cancelBtnRef}
            type="button"
            className="es-btn es-btn--secondary es-btn--md"
            onClick={onCancel}
            disabled={loading}
          >
            {cancelLabel}
          </button>
          <button
            ref={confirmBtnRef}
            type="button"
            className={`es-btn ${confirmBtnVariant} es-btn--md`}
            onClick={onConfirm}
            disabled={isConfirmDisabled}
          >
            {loading ? 'Đang xử lý…' : confirmLabel}
          </button>
        </footer>
      </div>
    </div>,
    document.body,
  );
}
