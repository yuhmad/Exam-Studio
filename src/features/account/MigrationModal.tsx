import { useEffect, useId, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { CircleCheck, CloudUpload, Download, FileText, ShieldCheck, X } from 'lucide-react';
import {
  acquireBodyScrollLock,
  formatByteSizeVi,
  getSubjectCodeLabel,
  useAccountSync,
} from '@/app/AccountSyncContext';
import type { GuestDataSummary } from '@/storage';
import './account.css';

const FOCUSABLE_SELECTOR = [
  'a[href]',
  'button:not([disabled])',
  'input:not([disabled]):not([type="hidden"])',
  'select:not([disabled])',
  'textarea:not([disabled])',
  '[tabindex]:not([tabindex="-1"])',
].join(',');

type SyncableCountKey = Exclude<
  keyof GuestDataSummary['counts'],
  'customPdfsLocalOnly' | 'customPdfsBytes'
>;

const COUNT_LABELS: ReadonlyArray<{ readonly key: SyncableCountKey; readonly label: string }> = [
  { key: 'questionProgress', label: 'Câu đã luyện' },
  { key: 'questionDrafts', label: 'Bài làm nháp' },
  { key: 'practiceSessions', label: 'Phiên luyện tập' },
  { key: 'examAttempts', label: 'Đề thi thử' },
  { key: 'mistakes', label: 'Sổ tay lỗi sai' },
  { key: 'bookmarks', label: 'Câu đánh dấu' },
  { key: 'lessonProgress', label: 'Tiến độ bài học' },
  { key: 'flashcardProgress', label: 'Thẻ flashcard' },
  { key: 'roadmapPlans', label: 'Kế hoạch ôn thi' },
  { key: 'readingProgressPublic', label: 'Tiến độ đọc học liệu' },
  { key: 'issueReports', label: 'Báo lỗi câu hỏi' },
  { key: 'appSettingsCustomized', label: 'Lịch thi & mục tiêu' },
];

export function MigrationModal() {
  const {
    migrationState,
    closeMigrationModal,
    submitMigration,
    downloadGuestBackup,
  } = useAccountSync();

  const { open, summary, existingCloudRecords, result, submitting, errorMessage } = migrationState;
  const titleId = useId();
  const descId = useId();
  const dialogRef = useRef<HTMLDivElement | null>(null);
  const prevFocusRef = useRef<HTMLElement | null>(null);
  const [clearGuestAfterMerge, setClearGuestAfterMerge] = useState(true);
  const [activeChoice, setActiveChoice] = useState<'merge' | 'keep_separate' | null>(null);

  useEffect(() => {
    if (!open) {
      setClearGuestAfterMerge(true);
      setActiveChoice(null);
    }
  }, [open]);

  useEffect(() => {
    if (!open) return;

    prevFocusRef.current =
      document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const releaseLock = acquireBodyScrollLock();

    const rafId = window.requestAnimationFrame(() => {
      const container = dialogRef.current;
      if (!container) return;
      const firstButton = container.querySelector<HTMLElement>('[data-autofocus="true"]');
      if (firstButton) {
        firstButton.focus();
      } else {
        container.querySelector<HTMLElement>(FOCUSABLE_SELECTOR)?.focus();
      }
    });

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && !submitting) {
        event.preventDefault();
        closeMigrationModal();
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
  }, [open, submitting, closeMigrationModal]);

  if (!open || !summary || typeof document === 'undefined') {
    return null;
  }

  const hasCloudData = existingCloudRecords > 0;
  const nonZeroCounts = COUNT_LABELS.filter((item) => summary.counts[item.key] > 0);
  const customPdfCount = summary.counts.customPdfsLocalOnly;

  const modalTitle = result
    ? result.mode === 'merge'
      ? result.alreadyCompleted
        ? 'Tiến độ này đã được gộp trước đó'
        : 'Đã hoàn tất gộp tiến độ'
      : 'Đang dùng dữ liệu tài khoản riêng biệt'
    : hasCloudData
      ? 'Phát hiện dữ liệu học ở cả máy này và đám mây'
      : 'Gộp tiến độ học hiện có vào tài khoản?';

  return createPortal(
    <div
      className="es-modal-backdrop"
      onClick={(event) => {
        if (event.target === event.currentTarget && !submitting) {
          closeMigrationModal();
        }
      }}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={descId}
        className="es-modal es-acct-modal"
        data-testid="migration-modal"
      >
        <header className="es-modal__header">
          <div className="es-modal__title-wrap">
            <span
              className={`es-modal__tone-icon ${result ? 'es-acct-tone-success' : 'es-modal__tone-icon--default'}`}
              aria-hidden="true"
            >
              {result ? (
                <CircleCheck size={18} strokeWidth={2} />
              ) : (
                <CloudUpload size={18} strokeWidth={2} />
              )}
            </span>
            <h2 id={titleId} className="es-modal__title">
              {modalTitle}
            </h2>
          </div>
          <button
            type="button"
            className="es-btn es-btn--ghost es-btn--sm es-btn--icon"
            onClick={closeMigrationModal}
            disabled={submitting}
            aria-label="Đóng hộp thoại"
            title="Đóng (Esc)"
          >
            <X size={16} strokeWidth={2} aria-hidden="true" />
          </button>
        </header>

        {result ? (
          <>
            <div className="scroll-region es-modal__body es-acct-scroll-col" data-testid="migration-result">
              {result.mode === 'merge' ? (
                <>
                  <p id={descId} className="es-modal__desc">
                    Tiến độ từ chế độ Khách đã được hợp nhất an toàn vào tài khoản Google của bạn mà
                    không làm mất điểm thi thử đã chốt hay sổ tay lỗi sai.
                  </p>

                  <div className="es-acct-stat-grid">
                    <div className="es-acct-stat-tile">
                      <span className="es-acct-stat-tile__value">{result.mergedRecords}</span>
                      <span className="es-acct-stat-tile__label">Mục đã gộp</span>
                    </div>
                    <div className="es-acct-stat-tile">
                      <span className="es-acct-stat-tile__value">
                        {result.preservedCloudRecords}
                      </span>
                      <span className="es-acct-stat-tile__label">Mục đám mây giữ nguyên</span>
                    </div>
                    <div className="es-acct-stat-tile">
                      <span className="es-acct-stat-tile__value">{result.enqueuedMutations}</span>
                      <span className="es-acct-stat-tile__label">Thay đổi chờ đồng bộ</span>
                    </div>
                  </div>

                  {result.backupSaved && (
                    <div className="es-acct-callout es-acct-callout--success">
                      <ShieldCheck size={16} strokeWidth={2} aria-hidden="true" />
                      <span>
                        Bản sao lưu an toàn đã được tạo cục bộ trên trình duyệt. Bạn có thể tải lại
                        bất cứ lúc nào trong phần Cài đặt.
                      </span>
                    </div>
                  )}

                  {result.localOnlyPdfsSkipped > 0 && (
                    <p className="es-acct-caption">
                      {result.localOnlyPdfsSkipped} tệp PDF cá nhân được giữ nguyên trên trình duyệt
                      này và không tải lên máy chủ.
                    </p>
                  )}

                  {result.guestCleared && (
                    <p className="es-acct-caption">
                      Bản sao tạm ở chế độ Khách đã được dọn gọn sau khi gộp xong.
                    </p>
                  )}
                </>
              ) : (
                <p id={descId} className="es-modal__desc">
                  Bạn đang sử dụng kho dữ liệu riêng của tài khoản Google. Tiến độ trước đó ở chế độ
                  Khách vẫn được giữ nguyên trên trình duyệt này và sẽ xuất hiện lại khi bạn đăng
                  xuất.
                </p>
              )}
            </div>

            <footer className="es-modal__footer">
              <button
                type="button"
                className="es-btn es-btn--primary es-btn--md"
                data-autofocus="true"
                onClick={closeMigrationModal}
              >
                Tiếp tục học
              </button>
            </footer>
          </>
        ) : (
          <>
            <div className="scroll-region es-modal__body es-acct-scroll-col">
              <p id={descId} className="es-modal__desc">
                {hasCloudData
                  ? 'Cả trình duyệt này (chế độ Khách) và tài khoản Google của bạn đều đang có tiến độ ôn tập. Khi chọn gộp, hệ thống sẽ hợp nhất thông minh, không ghi đè mất điểm thi thử hay lỗi sai.'
                  : 'Trình duyệt này đang lưu tiến độ ôn tập ở chế độ Khách. Bạn có thể gộp toàn bộ vào tài khoản Google để đồng bộ giữa các thiết bị.'}
              </p>

              {summary.subjectsPresent.length > 0 && (
                <div className="es-acct-subject-row" aria-label="Các môn có dữ liệu">
                  {summary.subjectsPresent.map((subjectId) => (
                    <span key={subjectId} className="es-acct-subject-chip">
                      <span
                        className={`es-acct-subject-chip__dot es-acct-subject-chip__dot--${subjectId}`}
                        aria-hidden="true"
                      />
                      <span>{getSubjectCodeLabel(subjectId)}</span>
                    </span>
                  ))}
                </div>
              )}

              <div className="es-acct-count-card">
                <div className="es-acct-count-grid">
                  {nonZeroCounts.map(({ key, label }) => (
                    <div key={key} className="es-acct-count-item">
                      <span className="es-acct-count-item__label">{label}</span>
                      <span className="es-acct-count-item__value">{summary.counts[key]}</span>
                    </div>
                  ))}
                </div>
                <div className="es-acct-count-total">
                  <span>Tổng mục đồng bộ</span>
                  <span className="es-acct-count-total__value">
                    {summary.totalSyncableRecords}
                  </span>
                </div>
              </div>

              {customPdfCount > 0 && (
                <div className="es-acct-callout es-acct-callout--info">
                  <FileText size={16} strokeWidth={1.9} aria-hidden="true" />
                  <span>
                    Phát hiện {customPdfCount} tệp PDF cá nhân (
                    {formatByteSizeVi(summary.counts.customPdfsBytes)}). Tệp PDF cá nhân chỉ lưu cục
                    bộ trên trình duyệt này, không tải lên máy chủ.
                  </span>
                </div>
              )}

              <div className="es-acct-backup-row">
                <span className="es-acct-caption">
                  Hệ thống tự động lưu một bản sao lưu dự phòng cục bộ trước khi bắt đầu gộp.
                </span>
                <button
                  type="button"
                  className="es-btn es-btn--ghost es-btn--sm"
                  data-testid="migration-backup-btn"
                  disabled={submitting}
                  onClick={() => {
                    void downloadGuestBackup();
                  }}
                >
                  <Download size={14} strokeWidth={1.9} aria-hidden="true" />
                  <span>Tải sao lưu JSON trước</span>
                </button>
              </div>

              <label className="es-acct-checkbox">
                <input
                  type="checkbox"
                  checked={clearGuestAfterMerge}
                  disabled={submitting}
                  onChange={(event) => setClearGuestAfterMerge(event.target.checked)}
                />
                <span className="es-acct-checkbox__text">
                  <span>Dọn bản sao tạm ở chế độ Khách sau khi gộp xong</span>
                  <span className="es-acct-checkbox__hint">
                    Không ảnh hưởng tới tệp PDF cá nhân đang lưu trên trình duyệt này.
                  </span>
                </span>
              </label>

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
                data-testid="migration-separate-btn"
                disabled={submitting}
                onClick={() => {
                  setActiveChoice('keep_separate');
                  void submitMigration({ mode: 'keep_separate' });
                }}
              >
                {submitting && activeChoice === 'keep_separate'
                  ? 'Đang xử lý…'
                  : 'Giữ dữ liệu riêng'}
              </button>
              <button
                type="button"
                className="es-btn es-btn--primary es-btn--md"
                data-testid="migration-merge-btn"
                data-autofocus="true"
                disabled={submitting}
                onClick={() => {
                  setActiveChoice('merge');
                  void submitMigration({ mode: 'merge', clearGuestAfterMerge });
                }}
              >
                {submitting && activeChoice === 'merge'
                  ? 'Đang gộp…'
                  : 'Gộp tiến độ vào tài khoản'}
              </button>
            </footer>
          </>
        )}
      </div>
    </div>,
    document.body,
  );
}
