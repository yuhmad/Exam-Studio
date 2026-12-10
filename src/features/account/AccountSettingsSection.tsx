import { useEffect, useId, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  ArchiveRestore,
  Download,
  ExternalLink,
  GitCompareArrows,
  LogOut,
  RefreshCw,
  ShieldCheck,
  Trash2,
  X,
} from 'lucide-react';
import {
  ACCOUNT_DELETE_CONFIRMATION,
  DEFAULT_SESSION_IDLE_DAYS,
  DEFAULT_SESSION_TTL_DAYS,
} from '@shared/sync-contract';
import {
  acquireBodyScrollLock,
  formatSyncTimeVi,
  getSyncStatusLabel,
  getUserInitial,
  useAccountSync,
} from '@/app/AccountSyncContext';
import { routes } from '@/app/routes';
import type { SyncStatusCode } from '@/storage';
import './account.css';

const SUPPORT_ISSUES_URL = 'https://github.com/yuhmad/Exam-Studio/issues';

const FOCUSABLE_SELECTOR = [
  'a[href]',
  'button:not([disabled])',
  'input:not([disabled]):not([type="hidden"])',
  'select:not([disabled])',
  'textarea:not([disabled])',
  '[tabindex]:not([tabindex="-1"])',
].join(',');

const SYNC_SCOPE_ROWS: ReadonlyArray<{
  readonly category: string;
  readonly location: 'cloud' | 'local';
  readonly locationLabel: string;
  readonly detail: string;
}> = [
  {
    category: 'Tiến độ luyện tập & lịch sử làm bài',
    location: 'cloud',
    locationLabel: 'Đồng bộ đám mây',
    detail: 'Câu đã luyện, nháp, phiên luyện tập và kết quả thi thử đã chốt (4 môn)',
  },
  {
    category: 'Sổ tay ôn thi & kế hoạch học',
    location: 'cloud',
    locationLabel: 'Đồng bộ đám mây',
    detail: 'Lỗi sai, đánh dấu, ghi chú, bài học, flashcard, lộ trình, báo lỗi câu hỏi',
  },
  {
    category: 'Lịch thi & mục tiêu học hằng ngày',
    location: 'cloud',
    locationLabel: 'Đồng bộ đám mây',
    detail: 'Ngày thi dự kiến và số phút mục tiêu mỗi ngày cho IT3190, IT3180, IT3120, IT3100',
  },
  {
    category: 'Tiến độ đọc học liệu môn học chuẩn',
    location: 'cloud',
    locationLabel: 'Đồng bộ đám mây',
    detail: 'Trang đang đọc và đánh dấu trang của tài liệu có sẵn trong ứng dụng',
  },
  {
    category: 'Tệp PDF cá nhân bạn tự thêm',
    location: 'local',
    locationLabel: 'Chỉ trên máy này',
    detail: 'Tệp gốc và vị trí đọc của PDF cá nhân không bao giờ tải lên máy chủ',
  },
  {
    category: 'Tùy chọn hiển thị theo màn hình',
    location: 'local',
    locationLabel: 'Chỉ trên máy này',
    detail: 'Sáng / Tối, cỡ chữ, chế độ gọn, mức thu phóng PDF, chế độ tập trung, trang gần nhất',
  },
];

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

interface DeleteCloudAccountModalProps {
  open: boolean;
  deleting: boolean;
  onClose: () => void;
  onConfirm: (confirmation: string) => Promise<{ readonly ok: boolean; readonly message?: string }>;
}

function DeleteCloudAccountModal({
  open,
  deleting,
  onClose,
  onConfirm,
}: DeleteCloudAccountModalProps) {
  const titleId = useId();
  const descId = useId();
  const inputId = useId();
  const dialogRef = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);
  const prevFocusRef = useRef<HTMLElement | null>(null);
  const [typedText, setTypedText] = useState('');
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    if (!open) {
      setTypedText('');
      setErrorMessage(null);
    }
  }, [open]);

  useEffect(() => {
    if (!open) return;

    prevFocusRef.current =
      document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const releaseLock = acquireBodyScrollLock();

    const rafId = window.requestAnimationFrame(() => {
      inputRef.current?.focus();
    });

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && !deleting) {
        event.preventDefault();
        onClose();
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
  }, [open, deleting, onClose]);

  if (!open || typeof document === 'undefined') {
    return null;
  }

  const exactMatch = typedText.trim() === ACCOUNT_DELETE_CONFIRMATION;

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!exactMatch || deleting) return;
    setErrorMessage(null);
    const result = await onConfirm(typedText.trim());
    if (result.ok) {
      onClose();
    } else {
      setErrorMessage(
        result.message ?? 'Chưa thể xóa dữ liệu đám mây lúc này. Vui lòng thử lại sau.',
      );
    }
  };

  return createPortal(
    <div
      className="es-modal-backdrop"
      onClick={(event) => {
        if (event.target === event.currentTarget && !deleting) {
          onClose();
        }
      }}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={descId}
        className="es-modal es-modal--danger es-acct-modal"
        data-testid="delete-account-modal"
      >
        <header className="es-modal__header">
          <div className="es-modal__title-wrap">
            <span className="es-modal__tone-icon es-modal__tone-icon--danger" aria-hidden="true">
              <AlertTriangle size={18} strokeWidth={2} />
            </span>
            <h2 id={titleId} className="es-modal__title">
              Xóa vĩnh viễn dữ liệu đám mây?
            </h2>
          </div>
          <button
            type="button"
            className="es-btn es-btn--ghost es-btn--sm es-btn--icon"
            onClick={onClose}
            disabled={deleting}
            aria-label="Đóng hộp thoại"
            title="Đóng (Esc)"
          >
            <X size={16} strokeWidth={2} aria-hidden="true" />
          </button>
        </header>

        <form onSubmit={(event) => void handleSubmit(event)} className="es-acct-modal-form">
          <div className="scroll-region es-modal__body es-acct-scroll-col">
            <p id={descId} className="es-modal__desc">
              Thao tác này không thể hoàn tác. Nếu bạn muốn giữ bản lưu riêng, hãy chọn{' '}
              <strong>Xuất dữ liệu đám mây</strong> trước khi tiếp tục.
            </p>

            <ul className="es-acct-bullet-plain">
              <li>Xóa vĩnh viễn hồ sơ tài khoản, danh sách thiết bị và toàn bộ phiên đăng nhập.</li>
              <li>Xóa toàn bộ tiến độ, nháp, thi thử, lỗi sai và flashcard đã đồng bộ trên máy chủ.</li>
              <li>Xóa bản sao cục bộ của tài khoản này trên trình duyệt và chuyển về chế độ Khách.</li>
              <li>Không xóa dữ liệu riêng ở chế độ Khách và các tệp PDF cá nhân cục bộ.</li>
            </ul>

            <div className="es-modal__confirm-input-group">
              <label htmlFor={inputId} className="es-modal__confirm-label">
                Nhập chính xác chuỗi{' '}
                <code className="es-acct-inline-code">{ACCOUNT_DELETE_CONFIRMATION}</code> (phân
                biệt chữ hoa) để xác nhận:
              </label>
              <input
                ref={inputRef}
                id={inputId}
                type="text"
                className="es-input"
                data-testid="delete-account-confirm-input"
                value={typedText}
                onChange={(event) => setTypedText(event.target.value)}
                placeholder={ACCOUNT_DELETE_CONFIRMATION}
                disabled={deleting}
                autoComplete="off"
                autoCapitalize="characters"
                spellCheck={false}
              />
            </div>

            {errorMessage && (
              <p className="es-acct-inline-note es-acct-inline-note--error" role="alert">
                {errorMessage}
              </p>
            )}
          </div>

          <footer className="es-modal__footer">
            <button
              type="button"
              className="es-btn es-btn--secondary es-btn--md"
              onClick={onClose}
              disabled={deleting}
            >
              Hủy
            </button>
            <button
              type="submit"
              className="es-btn es-btn--danger es-btn--md"
              data-testid="delete-account-submit-btn"
              disabled={!exactMatch || deleting}
            >
              {deleting ? 'Đang xóa dữ liệu…' : 'Xóa vĩnh viễn'}
            </button>
          </footer>
        </form>
      </div>
    </div>,
    document.body,
  );
}

export function AccountSettingsSection() {
  const {
    sessionLoading,
    authenticated,
    authConfigured,
    user,
    syncSnapshot,
    displayStatusMessage,
    openConflicts,
    preMigrationBackup,
    tombstoneRetentionDays,
    syncingNow,
    exportingCloud,
    deletingCloud,
    examLockActive,
    startGoogleSignIn,
    syncNow,
    downloadPreMigrationBackup,
    openConflictModal,
    openLogoutModal,
    exportCloudData,
    deleteCloudAccount,
  } = useAccountSync();

  const [avatarBroken, setAvatarBroken] = useState(false);
  const [deleteModalOpen, setDeleteModalOpen] = useState(false);

  useEffect(() => {
    setAvatarBroken(false);
  }, [user?.avatarUrl]);

  const statusLabel = getSyncStatusLabel(syncSnapshot.status);
  const statusTone = getStatusTone(syncSnapshot.status);
  const isSyncBusy = syncingNow || syncSnapshot.status === 'syncing';
  const conflictCount = Math.max(syncSnapshot.openConflictCount, openConflicts.length);
  const displayName = user ? (user.displayName ?? '').trim() || 'Tài khoản Google' : '';
  const showAvatarImage = Boolean(user?.avatarUrl && !avatarBroken);
  const showStatusNotice =
    Boolean(displayStatusMessage) &&
    (syncSnapshot.status === 'offline' ||
      syncSnapshot.status === 'reauth_required' ||
      syncSnapshot.status === 'error' ||
      syncSnapshot.status === 'quota_limited');

  return (
    <div className="es-acct-settings">
      <section
        id="account-sync"
        className="es-acct-card"
        aria-labelledby="es-acct-sync-heading"
        data-testid="settings-account-section"
      >
        <header className="es-acct-card__head">
          <div className="es-acct-card__heading">
            <h2 id="es-acct-sync-heading" className="es-acct-card__title">
              Tài khoản &amp; Đồng bộ đám mây
            </h2>
            <p className="es-acct-card__desc">
              Đồng bộ tùy chọn giúp giữ liền mạch tiến độ ôn thi cuối kỳ giữa máy tính và điện
              thoại. Bạn luôn có thể sử dụng đầy đủ Exam Studio ở chế độ Khách.
            </p>
          </div>
          <span className={`es-acct-badge es-acct-badge--${statusTone}`}>{statusLabel}</span>
        </header>

        {authenticated && user ? (
          <>
            <div className="es-acct-profile-strip">
              {showAvatarImage ? (
                <img
                  src={user.avatarUrl ?? undefined}
                  alt=""
                  width={40}
                  height={40}
                  className="es-acct-avatar-img es-acct-avatar-img--xl"
                  referrerPolicy="no-referrer"
                  onError={() => setAvatarBroken(true)}
                />
              ) : (
                <span
                  className="es-acct-avatar-fallback es-acct-avatar-fallback--xl"
                  aria-hidden="true"
                >
                  {getUserInitial(user)}
                </span>
              )}
              <div className="es-acct-profile-strip__info">
                <div className="es-acct-profile-strip__name">{displayName}</div>
                <div className="es-acct-profile-strip__email">{user.email}</div>
              </div>
            </div>

            <dl className="es-acct-meta-grid">
              <div className="es-acct-meta-item">
                <dt>Trạng thái</dt>
                <dd>{statusLabel}</dd>
              </div>
              <div className="es-acct-meta-item">
                <dt>Đồng bộ gần nhất</dt>
                <dd>{formatSyncTimeVi(syncSnapshot.lastSyncedAt)}</dd>
              </div>
              <div className="es-acct-meta-item">
                <dt>Thay đổi chờ gửi</dt>
                <dd>{syncSnapshot.pendingCount}</dd>
              </div>
            </dl>

            {showStatusNotice && (
              <p
                className={`es-acct-inline-note es-acct-inline-note--${statusTone}`}
                role={syncSnapshot.status === 'error' ? 'alert' : 'status'}
              >
                {displayStatusMessage}
              </p>
            )}

            <div className="es-acct-toolbar">
              {syncSnapshot.status === 'reauth_required' ? (
                <button
                  type="button"
                  className="es-acct-google-btn es-acct-google-btn--inline"
                  disabled={examLockActive}
                  onClick={() => startGoogleSignIn('/settings#account-sync')}
                >
                  <GoogleMark />
                  <span>Đăng nhập lại với Google</span>
                </button>
              ) : (
                <button
                  type="button"
                  className="es-btn es-btn--primary es-btn--sm"
                  disabled={isSyncBusy || !syncSnapshot.isOnline}
                  onClick={() => {
                    void syncNow('manual');
                  }}
                >
                  <RefreshCw
                    size={14}
                    strokeWidth={2}
                    className={isSyncBusy ? 'es-acct-spin' : undefined}
                    aria-hidden="true"
                  />
                  <span>{isSyncBusy ? 'Đang đồng bộ…' : 'Đồng bộ ngay'}</span>
                </button>
              )}

              {preMigrationBackup && (
                <button
                  type="button"
                  className="es-btn es-btn--secondary es-btn--sm"
                  onClick={() => {
                    void downloadPreMigrationBackup();
                  }}
                >
                  <ArchiveRestore size={14} strokeWidth={1.9} aria-hidden="true" />
                  <span>Tải bản sao lưu trước khi gộp</span>
                </button>
              )}

              {conflictCount > 0 && (
                <button
                  type="button"
                  className="es-btn es-btn--warning es-btn--sm"
                  onClick={openConflictModal}
                >
                  <GitCompareArrows size={14} strokeWidth={1.9} aria-hidden="true" />
                  <span>Xem xung đột nháp ({conflictCount})</span>
                </button>
              )}

              <button
                type="button"
                className="es-btn es-btn--secondary es-btn--sm"
                data-testid="settings-export-cloud-btn"
                disabled={exportingCloud}
                onClick={() => {
                  void exportCloudData();
                }}
              >
                <Download size={14} strokeWidth={1.9} aria-hidden="true" />
                <span>{exportingCloud ? 'Đang xuất…' : 'Xuất dữ liệu đám mây'}</span>
              </button>

              <button
                type="button"
                className="es-btn es-btn--ghost es-btn--sm"
                onClick={openLogoutModal}
              >
                <LogOut size={14} strokeWidth={1.9} aria-hidden="true" />
                <span>Đăng xuất</span>
              </button>
            </div>
          </>
        ) : (
          <div className="es-acct-guest-panel">
            <p className="es-acct-guest-panel__copy">
              Hiện tại toàn bộ tiến độ ôn tập đang được lưu cục bộ ngay trên trình duyệt này. Khi
              đăng nhập Google lần đầu, bạn sẽ có thể xem trước và quyết định gộp tiến độ hiện có
              hoặc giữ riêng.
            </p>
            <div className="es-acct-toolbar">
              <button
                type="button"
                className="es-acct-google-btn es-acct-google-btn--inline"
                disabled={sessionLoading || !authConfigured || examLockActive}
                onClick={() => startGoogleSignIn('/settings#account-sync')}
              >
                <GoogleMark />
                <span>{sessionLoading ? 'Đang kiểm tra…' : 'Đăng nhập với Google'}</span>
              </button>
            </div>
            {!sessionLoading && !authConfigured && (
              <p className="es-acct-caption">
                Đăng nhập Google hiện chưa được bật trên môi trường này. Bạn vẫn có thể sao lưu và
                khôi phục thủ công bằng tệp JSON bên dưới.
              </p>
            )}
          </div>
        )}

        <div className="es-acct-subblock">
          <h3 className="es-acct-subblock__title">Phạm vi đồng bộ theo loại dữ liệu</h3>
          <div className="es-acct-table-wrap">
            <table className="es-acct-table">
              <thead>
                <tr>
                  <th scope="col">Loại dữ liệu</th>
                  <th scope="col">Nơi lưu trữ</th>
                  <th scope="col">Chi tiết</th>
                </tr>
              </thead>
              <tbody>
                {SYNC_SCOPE_ROWS.map((row) => (
                  <tr key={row.category}>
                    <td className="es-acct-table__name">{row.category}</td>
                    <td>
                      <span
                        className={`es-acct-scope-tag es-acct-scope-tag--${row.location}`}
                      >
                        {row.locationLabel}
                      </span>
                    </td>
                    <td>{row.detail}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {authenticated && user && (
          <div className="es-acct-danger-row">
            <div className="es-acct-danger-row__info">
              <h3 className="es-acct-danger-row__title">Xóa dữ liệu đám mây</h3>
              <p className="es-acct-caption">
                Xóa vĩnh viễn tài khoản, phiên đăng nhập và toàn bộ bản ghi đồng bộ trên máy chủ
                cùng bản sao của tài khoản trên trình duyệt này. Không ảnh hưởng tới chế độ Khách.
              </p>
            </div>
            <button
              type="button"
              className="es-btn es-btn--danger es-btn--sm"
              data-testid="settings-delete-cloud-btn"
              disabled={examLockActive || deletingCloud}
              onClick={() => setDeleteModalOpen(true)}
            >
              <Trash2 size={14} strokeWidth={1.9} aria-hidden="true" />
              <span>Xóa dữ liệu đám mây</span>
            </button>
          </div>
        )}
      </section>

      <section
        id="account-privacy"
        className="es-acct-card"
        aria-labelledby="es-acct-privacy-heading"
        data-testid="settings-privacy-section"
      >
        <header className="es-acct-card__head">
          <div className="es-acct-card__heading">
            <h2 id="es-acct-privacy-heading" className="es-acct-card__title es-acct-card__title--icon">
              <ShieldCheck size={18} strokeWidth={1.9} aria-hidden="true" />
              <span>Quyền riêng tư &amp; Quyền sở hữu dữ liệu</span>
            </h2>
            <p className="es-acct-card__desc">
              Exam Studio ưu tiên lưu cục bộ, minh bạch phạm vi dữ liệu và không theo dõi hành vi
              học tập của bạn cho mục đích quảng cáo. Xem bản đầy đủ tại{' '}
              <Link to={routes.privacy()} className="es-inline-link">
                Chính sách quyền riêng tư
              </Link>{' '}
              và{' '}
              <Link to={routes.terms()} className="es-inline-link">
                Điều khoản sử dụng
              </Link>
              .
            </p>
          </div>
        </header>

        <ol className="es-acct-privacy-list">
          <li className="es-acct-privacy-item">
            <h3 className="es-acct-privacy-item__title">1. Dữ liệu được lưu trên đám mây</h3>
            <p className="es-acct-privacy-item__body">
              Chỉ phát sinh khi bạn chủ động đăng nhập Google: thông tin hồ sơ cơ bản (tên hiển
              thị, ảnh đại diện, địa chỉ email đã xác minh, mã định danh tài khoản nội bộ), mã
              thiết bị ngẫu nhiên ẩn danh để tránh ghi đè xung đột, và tiến độ học tập 4 môn{' '}
              <code>IT3190</code>, <code>IT3180</code>, <code>IT3120</code>, <code>IT3100</code>{' '}
              (tiến độ câu hỏi, nháp
              bài làm, phiên luyện tập, lịch sử thi thử đã chốt, sổ tay lỗi sai, câu đánh dấu, ghi
              chú, tiến độ bài học, lịch lặp lại flashcard, kế hoạch ôn thi, tiến độ đọc học liệu
              chuẩn, báo lỗi câu hỏi, lịch thi dự kiến và mục tiêu phút học mỗi ngày).
            </p>
          </li>

          <li className="es-acct-privacy-item">
            <h3 className="es-acct-privacy-item__title">2. Dữ liệu chỉ lưu cục bộ trên trình duyệt</h3>
            <p className="es-acct-privacy-item__body">
              Mọi tệp PDF cá nhân bạn tự thêm vào và vị trí đọc của các tệp đó chỉ nằm trong bộ nhớ
              trình duyệt và không bao giờ được tải lên máy chủ. Các tùy chọn hiển thị gắn với từng
              màn hình (giao diện Sáng/Tối/Theo hệ thống, cỡ chữ, chế độ gọn, mức thu phóng PDF, chế
              độ tập trung, trang và môn mở gần nhất) cùng hàng đợi ngoại tuyến cũng chỉ lưu cục
              bộ. Khi dùng ở chế độ Khách, toàn bộ dữ liệu không rời khỏi thiết bị của bạn.
            </p>
          </li>

          <li className="es-acct-privacy-item">
            <h3 className="es-acct-privacy-item__title">
              3. Mục đích xử lý &amp; giới hạn quyền truy cập
            </h3>
            <p className="es-acct-privacy-item__body">
              Dữ liệu chỉ phục vụ duy nhất việc xác thực đăng nhập và đồng bộ tiến độ ôn tập giữa
              các thiết bị của chính bạn. Khi xác thực Google, ứng dụng chỉ yêu cầu quyền cơ bản tối
              thiểu (<code>openid</code>, <code>email</code>, <code>profile</code>), không truy cập
              Google Drive, Gmail hay dữ liệu cá nhân khác. Ứng dụng không cài công cụ phân tích
              hành vi (analytics), không pixel theo dõi, không quảng cáo và không bán hoặc chia sẻ
              dữ liệu cho bên thứ ba.
            </p>
          </li>

          <li className="es-acct-privacy-item">
            <h3 className="es-acct-privacy-item__title">4. Cách xuất dữ liệu của bạn</h3>
            <p className="es-acct-privacy-item__body">
              Khi đang đăng nhập, bạn có thể tải về toàn bộ dữ liệu đám mây dưới định dạng tệp JSON
              chuẩn bất cứ lúc nào bằng nút <strong>Xuất dữ liệu đám mây</strong> trong mục tài
              khoản phía trên hoặc trong menu tài khoản. Với chế độ Khách, bạn có thể dùng công cụ
              sao lưu cục bộ ngay trên trang Cài đặt này.
            </p>
          </li>

          <li className="es-acct-privacy-item">
            <h3 className="es-acct-privacy-item__title">
              5. Cách xóa tài khoản &amp; dữ liệu đám mây
            </h3>
            <p className="es-acct-privacy-item__body">
              Bạn có thể xóa vĩnh viễn tài khoản và toàn bộ dữ liệu đồng bộ bất cứ lúc nào bằng nút{' '}
              <strong>Xóa dữ liệu đám mây</strong> ở mục phía trên và nhập xác nhận{' '}
              <code className="es-acct-inline-code">{ACCOUNT_DELETE_CONFIRMATION}</code>. Máy chủ
              xóa ngay hồ sơ, thiết bị, phiên đăng nhập và toàn bộ bản ghi đồng bộ của bạn; đồng
              thời trình duyệt dọn sạch kho dữ liệu cục bộ của tài khoản đó.
            </p>
          </li>

          <li className="es-acct-privacy-item">
            <h3 className="es-acct-privacy-item__title">6. Thời gian lưu giữ dữ liệu</h3>
            <p className="es-acct-privacy-item__body">
              Tiến độ học tập được lưu cho tới khi bạn tự xóa từng mục hoặc xóa tài khoản. Dấu vết
              bản ghi đã xóa (tombstone — không chứa nội dung gốc, chỉ để truyền thao tác xóa tới
              thiết bị ngoại tuyến) được tự động dọn sau{' '}
              <strong>{tombstoneRetentionDays} ngày</strong>. Phiên đăng nhập có thời hạn tối đa{' '}
              <strong>{DEFAULT_SESSION_TTL_DAYS} ngày</strong> và tự hết hạn sau{' '}
              <strong>{DEFAULT_SESSION_IDLE_DAYS} ngày</strong> không hoạt động. Bản sao lưu dự
              phòng trước khi gộp dữ liệu Khách chỉ được lưu cục bộ trên trình duyệt của bạn.
            </p>
          </li>

          <li className="es-acct-privacy-item">
            <h3 className="es-acct-privacy-item__title">7. Liên hệ hỗ trợ &amp; góp ý</h3>
            <p className="es-acct-privacy-item__body">
              Nếu bạn có câu hỏi về quyền riêng tư, phát hiện lỗi đồng bộ hoặc cần hỗ trợ liên quan
              đến dữ liệu, vui lòng gửi phản hồi qua kênh hỗ trợ chính thức tại{' '}
              <a
                href={SUPPORT_ISSUES_URL}
                target="_blank"
                rel="noopener noreferrer"
                className="es-acct-ext-link"
              >
                <span>github.com/yuhmad/Exam-Studio/issues</span>
                <ExternalLink size={12} strokeWidth={2} aria-hidden="true" />
              </a>
              .
            </p>
          </li>
        </ol>
      </section>

      <DeleteCloudAccountModal
        open={deleteModalOpen}
        deleting={deletingCloud}
        onClose={() => setDeleteModalOpen(false)}
        onConfirm={deleteCloudAccount}
      />
    </div>
  );
}
