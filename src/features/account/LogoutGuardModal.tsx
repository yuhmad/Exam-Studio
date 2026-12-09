import { useEffect, useId, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { AlertTriangle, LogOut, RefreshCw, Trash2, X } from 'lucide-react';
import { acquireBodyScrollLock, useAccountSync } from '@/app/AccountSyncContext';
import type { LogoutMode } from '@/storage';
import './account.css';

const FOCUSABLE_SELECTOR = [
  'a[href]',
  'button:not([disabled])',
  'input:not([disabled]):not([type="hidden"])',
  'select:not([disabled])',
  'textarea:not([disabled])',
  '[tabindex]:not([tabindex="-1"])',
].join(',');

export function LogoutGuardModal() {
  const { logoutModalOpen, closeLogoutModal, syncSnapshot, logout } = useAccountSync();

  const titleId = useId();
  const descId = useId();
  const dialogRef = useRef<HTMLDivElement | null>(null);
  const prevFocusRef = useRef<HTMLElement | null>(null);

  const [wipeConfirmed, setWipeConfirmed] = useState(false);
  const [submittingMode, setSubmittingMode] = useState<LogoutMode | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const submitting = submittingMode !== null;
  const pendingCount = syncSnapshot.pendingCount;
  const hasPending = pendingCount > 0;

  useEffect(() => {
    if (!logoutModalOpen) {
      setWipeConfirmed(false);
      setSubmittingMode(null);
      setErrorMessage(null);
    }
  }, [logoutModalOpen]);

  useEffect(() => {
    if (!logoutModalOpen) return;

    prevFocusRef.current =
      document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const releaseLock = acquireBodyScrollLock();

    const rafId = window.requestAnimationFrame(() => {
      const container = dialogRef.current;
      if (!container) return;
      const target = container.querySelector<HTMLElement>('[data-autofocus="true"]');
      if (target) {
        target.focus();
      } else {
        container.querySelector<HTMLElement>(FOCUSABLE_SELECTOR)?.focus();
      }
    });

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && !submitting) {
        event.preventDefault();
        closeLogoutModal();
        return;
      }
      if (event.key === 'Tab') {
        const container = dialogRef.current;
        if (!container) return;
        const focusables = Array.from(
          container.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR),
        ).filter((el) => el.offsetParent !== null || el === document.activeElement);
        if (focusables.length === 0) {
          event.preventDefault();
          return;
        }
        const first = focusables[0];
        const last = focusables[focusables.length - 1];
        if (!first || !last) return;
        if (event.shiftKey) {
          if (document.activeElement === first || !container.contains(document.activeElement)) {
            event.preventDefault();
            last.focus();
          }
        } else if (
          document.activeElement === last ||
          !container.contains(document.activeElement)
        ) {
          event.preventDefault();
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
  }, [logoutModalOpen, submitting, closeLogoutModal]);

  if (!logoutModalOpen || typeof document === 'undefined') {
    return null;
  }

  const handleAction = async (mode: LogoutMode) => {
    setSubmittingMode(mode);
    setErrorMessage(null);
    const result = await logout(mode);
    if (!result.ok) {
      setSubmittingMode(null);
      setErrorMessage(
        result.message ?? 'Chưa thể đăng xuất lúc này. Vui lòng thử lại sau ít giây.',
      );
    }
  };

  return createPortal(
    <div
      className="es-modal-backdrop"
      onClick={(event) => {
        if (event.target === event.currentTarget && !submitting) {
          closeLogoutModal();
        }
      }}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={descId}
        className={`es-modal ${hasPending ? 'es-modal--warning' : 'es-modal--default'} es-acct-modal`}
        data-testid="logout-modal"
      >
        <header className="es-modal__header">
          <div className="es-modal__title-wrap">
            <span
              className={`es-modal__tone-icon ${hasPending ? 'es-modal__tone-icon--warning' : 'es-modal__tone-icon--default'}`}
              aria-hidden="true"
            >
              {hasPending ? (
                <AlertTriangle size={18} strokeWidth={2} />
              ) : (
                <LogOut size={18} strokeWidth={2} />
              )}
            </span>
            <h2 id={titleId} className="es-modal__title">
              Đăng xuất khỏi tài khoản?
            </h2>
          </div>
          <button
            type="button"
            className="es-btn es-btn--ghost es-btn--sm es-btn--icon"
            onClick={closeLogoutModal}
            disabled={submitting}
            aria-label="Đóng hộp thoại"
            title="Đóng (Esc)"
          >
            <X size={16} strokeWidth={2} aria-hidden="true" />
          </button>
        </header>

        <div className="scroll-region es-modal__body es-acct-scroll-col">
          {hasPending ? (
            <>
              <div className="es-acct-callout es-acct-callout--warning">
                <AlertTriangle size={16} strokeWidth={2} aria-hidden="true" />
                <span>
                  <strong>Còn {pendingCount} thay đổi chưa đồng bộ</strong> lên máy chủ. Hãy chọn
                  cách xử lý dữ liệu trước khi rời khỏi tài khoản.
                </span>
              </div>

              <p id={descId} className="es-acct-caption">
                Nếu bạn đang dùng máy cá nhân, bạn có thể đồng bộ trước hoặc giữ bản cục bộ tách
                riêng để tự động gửi tiếp ở lần đăng nhập sau.
              </p>

              {errorMessage && (
                <p className="es-acct-inline-note es-acct-inline-note--error" role="alert">
                  {errorMessage}
                </p>
              )}

              <div className="es-acct-choice-stack">
                <button
                  type="button"
                  className="es-btn es-btn--primary es-btn--md es-acct-choice-btn"
                  data-testid="logout-sync-btn"
                  data-autofocus="true"
                  disabled={submitting}
                  onClick={() => {
                    void handleAction('sync_then_logout');
                  }}
                >
                  <RefreshCw
                    size={15}
                    strokeWidth={2}
                    className={submittingMode === 'sync_then_logout' ? 'es-acct-spin' : undefined}
                    aria-hidden="true"
                  />
                  <span>
                    {submittingMode === 'sync_then_logout'
                      ? 'Đang đồng bộ…'
                      : 'Đồng bộ rồi đăng xuất'}
                  </span>
                </button>

                <button
                  type="button"
                  className="es-btn es-btn--secondary es-btn--md es-acct-choice-btn"
                  data-testid="logout-keep-btn"
                  disabled={submitting}
                  onClick={() => {
                    void handleAction('keep_local');
                  }}
                >
                  <LogOut size={15} strokeWidth={1.9} aria-hidden="true" />
                  <span>
                    {submittingMode === 'keep_local'
                      ? 'Đang đăng xuất…'
                      : 'Đăng xuất và giữ trên máy này'}
                  </span>
                </button>

                <div className="es-acct-danger-box">
                  <label className="es-acct-checkbox">
                    <input
                      type="checkbox"
                      checked={wipeConfirmed}
                      disabled={submitting}
                      onChange={(event) => setWipeConfirmed(event.target.checked)}
                    />
                    <span className="es-acct-checkbox__text">
                      <span>
                        Tôi hiểu {pendingCount} thay đổi chưa đồng bộ sẽ bị xóa vĩnh viễn khỏi trình
                        duyệt này
                      </span>
                    </span>
                  </label>
                  <button
                    type="button"
                    className="es-btn es-btn--danger es-btn--md es-acct-choice-btn"
                    data-testid="logout-wipe-btn"
                    disabled={submitting || !wipeConfirmed}
                    onClick={() => {
                      void handleAction('wipe_local');
                    }}
                  >
                    <Trash2 size={15} strokeWidth={1.9} aria-hidden="true" />
                    <span>
                      {submittingMode === 'wipe_local'
                        ? 'Đang xóa và đăng xuất…'
                        : 'Đăng xuất và xóa khỏi máy này'}
                    </span>
                  </button>
                </div>
              </div>
            </>
          ) : (
            <>
              <p id={descId} className="es-modal__desc">
                Mọi thay đổi học tập đã được đồng bộ. Sau khi đăng xuất, ứng dụng sẽ quay lại chế độ
                Khách mà không trộn lẫn dữ liệu giữa hai chế độ.
              </p>

              <label className="es-acct-checkbox">
                <input
                  type="checkbox"
                  checked={wipeConfirmed}
                  disabled={submitting}
                  onChange={(event) => setWipeConfirmed(event.target.checked)}
                />
                <span className="es-acct-checkbox__text">
                  <span>
                    Xóa bản sao bộ nhớ tạm của tài khoản khỏi máy này (nên dùng trên máy công cộng)
                  </span>
                  <span className="es-acct-checkbox__hint">
                    Dữ liệu đã lưu trên đám mây và tiến độ ở chế độ Khách vẫn được giữ nguyên.
                  </span>
                </span>
              </label>

              {errorMessage && (
                <p className="es-acct-inline-note es-acct-inline-note--error" role="alert">
                  {errorMessage}
                </p>
              )}
            </>
          )}
        </div>

        <footer className="es-modal__footer">
          <button
            type="button"
            className="es-btn es-btn--secondary es-btn--md"
            data-autofocus={hasPending ? undefined : 'true'}
            disabled={submitting}
            onClick={closeLogoutModal}
          >
            Hủy
          </button>
          {!hasPending && (
            <button
              type="button"
              className={`es-btn ${wipeConfirmed ? 'es-btn--danger' : 'es-btn--primary'} es-btn--md`}
              data-testid={wipeConfirmed ? 'logout-wipe-btn' : 'logout-keep-btn'}
              disabled={submitting}
              onClick={() => {
                void handleAction(wipeConfirmed ? 'wipe_local' : 'keep_local');
              }}
            >
              {submitting ? 'Đang đăng xuất…' : 'Đăng xuất'}
            </button>
          )}
        </footer>
      </div>
    </div>,
    document.body,
  );
}
