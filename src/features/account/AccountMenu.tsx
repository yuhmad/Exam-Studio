import {
  useCallback,
  useEffect,
  useId,
  useLayoutEffect,
  useRef,
  useState,
  type CSSProperties,
  type ReactNode,
} from 'react';
import { createPortal } from 'react-dom';
import { Link, useInRouterContext } from 'react-router-dom';
import {
  AlertTriangle,
  Check,
  Download,
  LogOut,
  RefreshCw,
  Settings,
  ShieldCheck,
  User,
} from 'lucide-react';
import {
  formatSyncTimeVi,
  getSyncStatusLabel,
  getUserInitial,
  useAccountSync,
} from '@/app/AccountSyncContext';
import type { SyncStatusCode } from '@/storage';
import './account.css';

export interface AccountMenuProps {
  variant?: 'icon' | 'sidebar' | 'compact';
  align?: 'left' | 'right';
  placement?: 'bottom' | 'top';
  className?: string;
  onNavigate?: (path: string) => void;
}

const POPOVER_MAX_WIDTH = 312;
const VIEWPORT_MARGIN = 8;
const POPOVER_GAP = 8;

const GUEST_BENEFITS: readonly string[] = [
  'Đồng bộ tiến độ 3 môn giữa điện thoại và máy tính',
  'Giữ nguyên sổ tay lỗi sai, flashcard và lịch sử thi thử',
  'Tệp PDF cá nhân luôn giữ riêng trên máy của bạn',
];

function GoogleMark() {
  return (
    <svg
      width="16"
      height="16"
      viewBox="0 0 18 18"
      aria-hidden="true"
      className="es-acct-google-mark"
    >
      <path
        fill="#4285F4"
        d="M17.64 9.2c0-.64-.06-1.25-.16-1.84H9v3.48h4.84a4.14 4.14 0 0 1-1.8 2.72v2.26h2.92c1.7-1.57 2.68-3.88 2.68-6.62Z"
      />
      <path
        fill="#34A853"
        d="M9 18c2.43 0 4.47-.8 5.96-2.18l-2.92-2.26c-.8.54-1.84.86-3.04.86-2.34 0-4.32-1.58-5.03-3.7H.96v2.33A9 9 0 0 0 9 18Z"
      />
      <path
        fill="#FBBC05"
        d="M3.97 10.72A5.41 5.41 0 0 1 3.69 9c0-.6.1-1.18.28-1.72V4.95H.96A9 9 0 0 0 0 9c0 1.45.35 2.82.96 4.05l3.01-2.33Z"
      />
      <path
        fill="#EA4335"
        d="M9 3.58c1.32 0 2.51.45 3.44 1.35l2.58-2.59C13.46.89 11.43 0 9 0A9 9 0 0 0 .96 4.95l3.01 2.33c.71-2.12 2.69-3.7 5.03-3.7Z"
      />
    </svg>
  );
}

function getStatusTone(status: SyncStatusCode): 'neutral' | 'success' | 'info' | 'warning' | 'error' {
  switch (status) {
    case 'synced':
      return 'success';
    case 'syncing':
      return 'info';
    case 'pending':
    case 'reauth_required':
      return 'warning';
    case 'error':
    case 'quota_limited':
      return 'error';
    case 'offline':
    case 'guest':
      return 'neutral';
  }
}

interface SafeNavLinkProps {
  to: string;
  className: string;
  testId?: string;
  onNavigate?: (path: string) => void;
  onAfterClick: () => void;
  children: ReactNode;
}

function SafeNavLink({
  to,
  className,
  testId,
  onNavigate,
  onAfterClick,
  children,
}: SafeNavLinkProps) {
  const inRouter = useInRouterContext();

  const handleClick = (e: React.MouseEvent<HTMLAnchorElement>) => {
    onAfterClick();
    if (onNavigate) {
      e.preventDefault();
      onNavigate(to);
    }
  };

  if (inRouter && !onNavigate) {
    return (
      <Link to={to} className={className} data-testid={testId} onClick={onAfterClick}>
        {children}
      </Link>
    );
  }

  return (
    <a href={to} className={className} data-testid={testId} onClick={handleClick}>
      {children}
    </a>
  );
}

export function AccountMenu({
  variant = 'icon',
  align = 'right',
  placement = 'bottom',
  className,
  onNavigate,
}: AccountMenuProps) {
  const {
    sessionLoading,
    authenticated,
    authConfigured,
    user,
    syncSnapshot,
    displayStatusMessage,
    openConflicts,
    syncingNow,
    exportingCloud,
    examLockActive,
    startGoogleSignIn,
    syncNow,
    exportCloudData,
    openLogoutModal,
    openConflictModal,
  } = useAccountSync();

  const panelId = useId();
  const triggerRef = useRef<HTMLButtonElement | null>(null);
  const panelRef = useRef<HTMLDivElement | null>(null);

  const [open, setOpen] = useState(false);
  const [avatarBroken, setAvatarBroken] = useState(false);
  const [panelStyle, setPanelStyle] = useState<CSSProperties | null>(null);

  useEffect(() => {
    setAvatarBroken(false);
  }, [user?.avatarUrl]);

  const closeAndRestoreFocus = useCallback(() => {
    setOpen(false);
    window.requestAnimationFrame(() => {
      if (triggerRef.current?.isConnected) {
        triggerRef.current.focus();
      }
    });
  }, []);

  const updatePanelPosition = useCallback(() => {
    const trigger = triggerRef.current;
    if (!trigger || typeof window === 'undefined') return;

    const rect = trigger.getBoundingClientRect();
    const viewportW = window.innerWidth;
    const viewportH = window.innerHeight;
    const width = Math.min(POPOVER_MAX_WIDTH, Math.max(240, viewportW - VIEWPORT_MARGIN * 2));
    const measuredHeight = panelRef.current?.offsetHeight ?? 320;

    let left = align === 'left' ? rect.left : rect.right - width;
    left = Math.max(VIEWPORT_MARGIN, Math.min(left, viewportW - width - VIEWPORT_MARGIN));

    const spaceAbove = rect.top - VIEWPORT_MARGIN - POPOVER_GAP;
    const spaceBelow = viewportH - rect.bottom - VIEWPORT_MARGIN - POPOVER_GAP;
    const openUpward =
      placement === 'top'
        ? spaceAbove >= Math.min(measuredHeight, 220) || spaceAbove > spaceBelow
        : spaceBelow < Math.min(measuredHeight, 220) && spaceAbove > spaceBelow;

    if (openUpward) {
      const bottom = Math.max(VIEWPORT_MARGIN, viewportH - rect.top + POPOVER_GAP);
      const maxHeight = Math.max(180, Math.min(520, spaceAbove));
      setPanelStyle({
        position: 'fixed',
        left: `${Math.round(left)}px`,
        bottom: `${Math.round(bottom)}px`,
        width: `${Math.round(width)}px`,
        maxHeight: `${Math.round(maxHeight)}px`,
      });
    } else {
      const top = Math.max(VIEWPORT_MARGIN, rect.bottom + POPOVER_GAP);
      const maxHeight = Math.max(180, Math.min(520, spaceBelow));
      setPanelStyle({
        position: 'fixed',
        left: `${Math.round(left)}px`,
        top: `${Math.round(top)}px`,
        width: `${Math.round(width)}px`,
        maxHeight: `${Math.round(maxHeight)}px`,
      });
    }
  }, [align, placement]);

  useLayoutEffect(() => {
    if (!open) return;
    updatePanelPosition();
    const rafId = window.requestAnimationFrame(updatePanelPosition);
    return () => window.cancelAnimationFrame(rafId);
  }, [open, authenticated, syncSnapshot.status, syncSnapshot.pendingCount, openConflicts.length, updatePanelPosition]);

  useEffect(() => {
    if (!open) return;

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.preventDefault();
        closeAndRestoreFocus();
      }
    };

    const handlePointerDown = (event: PointerEvent) => {
      const target = event.target as Node | null;
      if (!target) return;
      if (triggerRef.current?.contains(target) || panelRef.current?.contains(target)) {
        return;
      }
      setOpen(false);
    };

    const handleViewportChange = () => {
      updatePanelPosition();
    };

    window.addEventListener('keydown', handleKeyDown);
    document.addEventListener('pointerdown', handlePointerDown);
    window.addEventListener('resize', handleViewportChange, { passive: true });
    window.addEventListener('scroll', handleViewportChange, { passive: true, capture: true });

    return () => {
      window.removeEventListener('keydown', handleKeyDown);
      document.removeEventListener('pointerdown', handlePointerDown);
      window.removeEventListener('resize', handleViewportChange);
      window.removeEventListener('scroll', handleViewportChange, true);
    };
  }, [open, closeAndRestoreFocus, updatePanelPosition]);

  const statusLabel = getSyncStatusLabel(syncSnapshot.status);
  const statusTone = getStatusTone(syncSnapshot.status);
  const showStatusDot =
    authenticated && syncSnapshot.status !== 'synced' && syncSnapshot.status !== 'guest';
  const conflictCount = Math.max(syncSnapshot.openConflictCount, openConflicts.length);
  const displayName = user ? (user.displayName ?? '').trim() || 'Tài khoản Google' : 'Khách';
  const showAvatarImage = Boolean(user?.avatarUrl && !avatarBroken);

  const triggerAriaLabel = authenticated
    ? `Tài khoản ${displayName} — ${statusLabel}`
    : 'Tài khoản và đồng bộ đám mây (Chế độ Khách)';

  const triggerClasses = [
    'es-acct-trigger',
    `es-acct-trigger--${variant}`,
    open ? 'is-open' : '',
    className ?? '',
  ]
    .filter(Boolean)
    .join(' ');

  const isSyncBusy = syncingNow || syncSnapshot.status === 'syncing';
  const showStatusNotice =
    Boolean(displayStatusMessage) &&
    (syncSnapshot.status === 'offline' ||
      syncSnapshot.status === 'reauth_required' ||
      syncSnapshot.status === 'error' ||
      syncSnapshot.status === 'quota_limited');

  return (
    <div className="es-acct-menu-anchor">
      <button
        ref={triggerRef}
        type="button"
        className={triggerClasses}
        data-account-trigger="true"
        data-testid="account-menu-trigger"
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-controls={open ? panelId : undefined}
        aria-label={triggerAriaLabel}
        title={triggerAriaLabel}
        onClick={() => setOpen((prev) => !prev)}
      >
        <span className="es-acct-avatar-wrap">
          {authenticated && user ? (
            showAvatarImage ? (
              <img
                src={user.avatarUrl ?? undefined}
                alt=""
                width={24}
                height={24}
                className="es-acct-avatar-img"
                referrerPolicy="no-referrer"
                onError={() => setAvatarBroken(true)}
              />
            ) : (
              <span className="es-acct-avatar-fallback" aria-hidden="true">
                {getUserInitial(user)}
              </span>
            )
          ) : (
            <User size={16} strokeWidth={1.9} aria-hidden="true" />
          )}
          {showStatusDot && (
            <span
              className={`es-acct-dot es-acct-dot--${syncSnapshot.status}`}
              aria-hidden="true"
            />
          )}
        </span>

        {variant === 'sidebar' && (
          <span className="es-acct-trigger__label">
            {authenticated ? displayName : 'Đăng nhập'}
          </span>
        )}
        {variant === 'compact' && (
          <span className="es-acct-trigger__label es-acct-trigger__label--compact">
            {authenticated ? displayName : 'Khách'}
          </span>
        )}
      </button>

      {open &&
        typeof document !== 'undefined' &&
        createPortal(
          <div
            ref={panelRef}
            id={panelId}
            role="dialog"
            aria-label="Tài khoản và đồng bộ đám mây"
            className="es-acct-popover"
            data-testid="account-menu-panel"
            style={
              panelStyle ?? {
                position: 'fixed',
                top: '56px',
                right: '8px',
                width: `${POPOVER_MAX_WIDTH}px`,
                visibility: 'hidden',
              }
            }
          >
            {authenticated && user ? (
              <>
                <div className="es-acct-popover__profile">
                  {showAvatarImage ? (
                    <img
                      src={user.avatarUrl ?? undefined}
                      alt=""
                      width={36}
                      height={36}
                      className="es-acct-avatar-img es-acct-avatar-img--lg"
                      referrerPolicy="no-referrer"
                      onError={() => setAvatarBroken(true)}
                    />
                  ) : (
                    <span
                      className="es-acct-avatar-fallback es-acct-avatar-fallback--lg"
                      aria-hidden="true"
                    >
                      {getUserInitial(user)}
                    </span>
                  )}
                  <div className="es-acct-popover__identity">
                    <div className="es-acct-popover__name">{displayName}</div>
                    <div className="es-acct-popover__email">{user.email}</div>
                  </div>
                </div>

                <div className="es-acct-status-box">
                  <div className="es-acct-status-box__row">
                    <span
                      className={`es-acct-badge es-acct-badge--${statusTone}`}
                      data-testid="account-sync-status"
                    >
                      {statusLabel}
                    </span>
                    {syncSnapshot.pendingCount > 0 && (
                      <span className="es-acct-pending-count">
                        {syncSnapshot.pendingCount} chờ gửi
                      </span>
                    )}
                  </div>
                  <div className="es-acct-status-box__meta">
                    Cập nhật: {formatSyncTimeVi(syncSnapshot.lastSyncedAt)}
                  </div>
                  {showStatusNotice && (
                    <p
                      className={`es-acct-inline-note es-acct-inline-note--${statusTone}`}
                      role={syncSnapshot.status === 'error' ? 'alert' : 'status'}
                    >
                      {displayStatusMessage}
                    </p>
                  )}
                  {syncSnapshot.status === 'reauth_required' && (
                    <button
                      type="button"
                      className="es-acct-google-btn"
                      data-testid="account-google-signin-btn"
                      disabled={examLockActive}
                      onClick={() => {
                        setOpen(false);
                        startGoogleSignIn();
                      }}
                    >
                      <GoogleMark />
                      <span>Đăng nhập lại với Google</span>
                    </button>
                  )}
                </div>

                {conflictCount > 0 && (
                  <button
                    type="button"
                    className="es-acct-conflict-banner"
                    data-testid="account-conflicts-btn"
                    onClick={() => {
                      setOpen(false);
                      openConflictModal();
                    }}
                  >
                    <AlertTriangle size={15} strokeWidth={2} aria-hidden="true" />
                    <span>Xem {conflictCount} xung đột dữ liệu</span>
                  </button>
                )}

                <div className="es-acct-popover__actions">
                  <button
                    type="button"
                    className="es-acct-menu-item"
                    data-testid="account-sync-now-btn"
                    disabled={
                      isSyncBusy ||
                      syncSnapshot.status === 'reauth_required' ||
                      !syncSnapshot.isOnline
                    }
                    onClick={() => {
                      void syncNow('manual');
                    }}
                  >
                    <RefreshCw
                      size={15}
                      strokeWidth={1.9}
                      className={isSyncBusy ? 'es-acct-spin' : undefined}
                      aria-hidden="true"
                    />
                    <span>{isSyncBusy ? 'Đang đồng bộ…' : 'Đồng bộ ngay'}</span>
                  </button>

                  <SafeNavLink
                    to="/settings#account-sync"
                    className="es-acct-menu-item"
                    testId="account-settings-link"
                    onNavigate={onNavigate}
                    onAfterClick={() => setOpen(false)}
                  >
                    <Settings size={15} strokeWidth={1.9} aria-hidden="true" />
                    <span>Cài đặt tài khoản</span>
                  </SafeNavLink>

                  <button
                    type="button"
                    className="es-acct-menu-item"
                    data-testid="account-export-btn"
                    disabled={exportingCloud}
                    onClick={() => {
                      setOpen(false);
                      void exportCloudData();
                    }}
                  >
                    <Download size={15} strokeWidth={1.9} aria-hidden="true" />
                    <span>{exportingCloud ? 'Đang chuẩn bị…' : 'Xuất dữ liệu đám mây'}</span>
                  </button>

                  <div className="es-acct-popover__divider" role="separator" />

                  <button
                    type="button"
                    className="es-acct-menu-item es-acct-menu-item--danger"
                    data-testid="account-logout-btn"
                    onClick={() => {
                      setOpen(false);
                      openLogoutModal();
                    }}
                  >
                    <LogOut size={15} strokeWidth={1.9} aria-hidden="true" />
                    <span>Đăng xuất</span>
                  </button>
                </div>
              </>
            ) : (
              <>
                <div className="es-acct-guest-head">
                  <span
                    className="es-acct-badge es-acct-badge--neutral"
                    data-testid="account-sync-status"
                  >
                    {statusLabel}
                  </span>
                  <p className="es-acct-guest-lead">
                    Bạn không cần tài khoản để ôn tập. Đăng nhập khi muốn giữ tiến độ xuyên suốt các
                    thiết bị:
                  </p>
                </div>

                <ul className="es-acct-benefit-list">
                  {GUEST_BENEFITS.map((item) => (
                    <li key={item} className="es-acct-benefit-list__item">
                      <Check size={14} strokeWidth={2.2} aria-hidden="true" />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>

                <button
                  type="button"
                  className="es-acct-google-btn"
                  data-testid="account-google-signin-btn"
                  disabled={sessionLoading || !authConfigured || examLockActive}
                  onClick={() => {
                    setOpen(false);
                    startGoogleSignIn();
                  }}
                >
                  <GoogleMark />
                  <span>
                    {sessionLoading ? 'Đang kiểm tra…' : 'Đăng nhập với Google'}
                  </span>
                </button>

                {!sessionLoading && !authConfigured && (
                  <p className="es-acct-inline-note es-acct-inline-note--neutral">
                    Đăng nhập Google hiện chưa được bật trên môi trường này. Tiến độ vẫn được lưu
                    cục bộ trên trình duyệt của bạn.
                  </p>
                )}

                {examLockActive && authConfigured && (
                  <p className="es-acct-inline-note es-acct-inline-note--warning">
                    Vui lòng nộp hoặc rời bài thi thử hiện tại trước khi đăng nhập.
                  </p>
                )}

                <div className="es-acct-popover__divider" role="separator" />

                <SafeNavLink
                  to="/settings#account-privacy"
                  className="es-acct-menu-item"
                  testId="account-settings-link"
                  onNavigate={onNavigate}
                  onAfterClick={() => setOpen(false)}
                >
                  <ShieldCheck size={15} strokeWidth={1.9} aria-hidden="true" />
                  <span>Quyền riêng tư &amp; dữ liệu</span>
                </SafeNavLink>
              </>
            )}
          </div>,
          document.body,
        )}
    </div>
  );
}
