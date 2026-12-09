import { useEffect, useId, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { CircleCheck, CopyCheck, GitCompareArrows, X } from 'lucide-react';
import {
  acquireBodyScrollLock,
  formatSyncTimeVi,
  getSubjectCodeLabel,
  useAccountSync,
  type DraftConflictChoice,
} from '@/app/AccountSyncContext';
import type { SyncConflictEntry } from '@/storage';
import './account.css';

const FOCUSABLE_SELECTOR = [
  'a[href]',
  'button:not([disabled])',
  'input:not([disabled]):not([type="hidden"])',
  'select:not([disabled])',
  'textarea:not([disabled])',
  '[tabindex]:not([tabindex="-1"])',
].join(',');

const SCRATCHPAD_EXCERPT_LIMIT = 280;

function readStringField(record: Record<string, unknown>, key: string): string | null {
  const value = record[key];
  return typeof value === 'string' && value.trim().length > 0 ? value.trim() : null;
}

function readNumberField(record: Record<string, unknown>, key: string): number | null {
  const value = record[key];
  return typeof value === 'number' && Number.isFinite(value) ? value : null;
}

function readStringArray(record: Record<string, unknown>, key: string): string[] {
  const value = record[key];
  if (!Array.isArray(value)) return [];
  return value.filter((item): item is string => typeof item === 'string' && item.trim().length > 0);
}

function formatOptionLabel(optionId: string): string {
  const parts = optionId.split('-');
  const tail = parts[parts.length - 1];
  if (tail && /^[a-z0-9]{1,3}$/i.test(tail)) {
    return tail.toUpperCase();
  }
  return optionId;
}

function formatScratchpadExcerpt(record: Record<string, unknown>): string | null {
  const raw = readStringField(record, 'scratchpad');
  if (!raw) return null;
  if (raw.length <= SCRATCHPAD_EXCERPT_LIMIT) return raw;
  return `${raw.slice(0, SCRATCHPAD_EXCERPT_LIMIT).trimEnd()}…`;
}

function formatExamScoreSummary(record: Record<string, unknown>): string {
  const snapshotRaw = record.snapshot;
  if (!snapshotRaw || typeof snapshotRaw !== 'object') {
    return 'Đã lưu nguyên trạng bài nộp';
  }
  const snapshot = snapshotRaw as Record<string, unknown>;
  const verifiedCorrect = readNumberField(snapshot, 'verifiedCorrect');
  const verifiedTotal = readNumberField(snapshot, 'verifiedTotal');
  const accuracy = readNumberField(snapshot, 'officialAccuracyPercent');
  if (verifiedCorrect !== null && verifiedTotal !== null && verifiedTotal > 0) {
    const pct = accuracy !== null ? ` (${Math.round(accuracy)}%)` : '';
    return `${verifiedCorrect}/${verifiedTotal} câu chính thức${pct}`;
  }
  const answeredCount = readNumberField(snapshot, 'answeredCount');
  const totalQuestions = readNumberField(snapshot, 'totalQuestions');
  if (answeredCount !== null && totalQuestions !== null) {
    return `Đã trả lời ${answeredCount}/${totalQuestions} câu`;
  }
  return 'Đã lưu nguyên trạng bài nộp';
}

function DraftConflictCard({
  conflict,
  busy,
  onResolve,
}: {
  conflict: SyncConflictEntry;
  busy: boolean;
  onResolve: (conflictId: string, choice: DraftConflictChoice) => void;
}) {
  const questionId =
    readStringField(conflict.localPayload, 'questionId') ??
    readStringField(conflict.remotePayload, 'questionId') ??
    conflict.entityKey;
  const localChoices = readStringArray(conflict.localPayload, 'selectedOptionIds');
  const remoteChoices = readStringArray(conflict.remotePayload, 'selectedOptionIds');
  const localScratchpad = formatScratchpadExcerpt(conflict.localPayload);
  const remoteScratchpad = formatScratchpadExcerpt(conflict.remotePayload);
  const localUpdatedAt = readNumberField(conflict.localPayload, 'updatedAt');
  const remoteUpdatedAt = readNumberField(conflict.remotePayload, 'updatedAt');
  const remoteTag = conflict.remoteDeviceId.slice(0, 8);

  return (
    <article className="es-acct-conflict-card" data-testid={`draft-conflict-${conflict.conflictId}`}>
      <header className="es-acct-conflict-card__head">
        <div className="es-acct-conflict-card__id">
          <span className="es-acct-subject-chip">
            <span
              className={`es-acct-subject-chip__dot es-acct-subject-chip__dot--${conflict.subjectId}`}
              aria-hidden="true"
            />
            <span>{getSubjectCodeLabel(conflict.subjectId)}</span>
          </span>
          <code className="es-acct-code-id">{questionId}</code>
        </div>
        <span className="es-acct-caption">{formatSyncTimeVi(conflict.createdAt)}</span>
      </header>

      <div className="es-acct-diff-grid">
        <div className="es-acct-diff-pane">
          <div className="es-acct-diff-pane__head">
            <span className="es-acct-diff-pane__title">Bản trên máy này</span>
            {localUpdatedAt !== null && (
              <span className="es-acct-diff-pane__time">{formatSyncTimeVi(localUpdatedAt)}</span>
            )}
          </div>
          <div className="es-acct-diff-field">
            <span className="es-acct-diff-field__label">Phương án đã chọn</span>
            {localChoices.length > 0 ? (
              <div className="es-acct-option-chips">
                {localChoices.map((id) => (
                  <span key={id} className="es-acct-option-chip" title={id}>
                    {formatOptionLabel(id)}
                  </span>
                ))}
              </div>
            ) : (
              <span className="es-acct-diff-empty">Chưa chọn phương án</span>
            )}
          </div>
          <div className="es-acct-diff-field">
            <span className="es-acct-diff-field__label">Ghi chú nháp</span>
            {localScratchpad ? (
              <p className="es-acct-diff-note">{localScratchpad}</p>
            ) : (
              <span className="es-acct-diff-empty">Không có ghi chú nháp</span>
            )}
          </div>
        </div>

        <div className="es-acct-diff-pane">
          <div className="es-acct-diff-pane__head">
            <span className="es-acct-diff-pane__title">
              Bản thiết bị khác{remoteTag ? ` (${remoteTag})` : ''}
            </span>
            {remoteUpdatedAt !== null && (
              <span className="es-acct-diff-pane__time">{formatSyncTimeVi(remoteUpdatedAt)}</span>
            )}
          </div>
          <div className="es-acct-diff-field">
            <span className="es-acct-diff-field__label">Phương án đã chọn</span>
            {remoteChoices.length > 0 ? (
              <div className="es-acct-option-chips">
                {remoteChoices.map((id) => (
                  <span key={id} className="es-acct-option-chip" title={id}>
                    {formatOptionLabel(id)}
                  </span>
                ))}
              </div>
            ) : (
              <span className="es-acct-diff-empty">Chưa chọn phương án</span>
            )}
          </div>
          <div className="es-acct-diff-field">
            <span className="es-acct-diff-field__label">Ghi chú nháp</span>
            {remoteScratchpad ? (
              <p className="es-acct-diff-note">{remoteScratchpad}</p>
            ) : (
              <span className="es-acct-diff-empty">Không có ghi chú nháp</span>
            )}
          </div>
        </div>
      </div>

      <div className="es-acct-conflict-card__actions">
        <button
          type="button"
          className="es-btn es-btn--secondary es-btn--sm"
          disabled={busy}
          onClick={() => onResolve(conflict.conflictId, 'keep_local')}
        >
          Giữ bản trên máy
        </button>
        <button
          type="button"
          className="es-btn es-btn--secondary es-btn--sm"
          disabled={busy}
          onClick={() => onResolve(conflict.conflictId, 'use_remote')}
        >
          Dùng bản thiết bị khác
        </button>
        <button
          type="button"
          className="es-btn es-btn--primary es-btn--sm"
          disabled={busy}
          onClick={() => onResolve(conflict.conflictId, 'combine_notes')}
        >
          Gộp ghi chú
        </button>
      </div>
    </article>
  );
}

function ExamCloneNoticeCard({
  conflict,
  busy,
  onDismiss,
}: {
  conflict: SyncConflictEntry;
  busy: boolean;
  onDismiss: (conflictId: string) => void;
}) {
  const title =
    readStringField(conflict.localPayload, 'title') ??
    readStringField(conflict.remotePayload, 'title') ??
    'Bài thi thử';
  const localSubmittedAt = readNumberField(conflict.localPayload, 'submittedAt');
  const remoteSubmittedAt = readNumberField(conflict.remotePayload, 'submittedAt');

  return (
    <article
      className="es-acct-conflict-card es-acct-conflict-card--info"
      data-testid={`exam-conflict-${conflict.conflictId}`}
    >
      <header className="es-acct-conflict-card__head">
        <div className="es-acct-conflict-card__id">
          <span className="es-acct-subject-chip">
            <span
              className={`es-acct-subject-chip__dot es-acct-subject-chip__dot--${conflict.subjectId}`}
              aria-hidden="true"
            />
            <span>{getSubjectCodeLabel(conflict.subjectId)}</span>
          </span>
          <strong className="es-acct-conflict-card__title">{title}</strong>
        </div>
        <span className="es-acct-badge es-acct-badge--info">
          <CopyCheck size={12} strokeWidth={2} aria-hidden="true" />
          <span>Đã giữ cả hai bản</span>
        </span>
      </header>

      <p className="es-acct-conflict-card__copy">
        Bài thi thử này được nộp khi hai thiết bị cùng ngoại tuyến với nội dung khác nhau. Hệ thống
        đã giữ nguyên vẹn <strong>cả hai bản nộp cùng điểm số đã chốt</strong> trong lịch sử thi
        thử, không ghi đè hay xóa bản nào.
      </p>

      <div className="es-acct-diff-grid">
        <div className="es-acct-diff-pane">
          <span className="es-acct-diff-pane__title">Bản nộp trên máy này</span>
          <span className="es-acct-exam-score">{formatExamScoreSummary(conflict.localPayload)}</span>
          {localSubmittedAt !== null && (
            <span className="es-acct-diff-pane__time">
              Nộp lúc {formatSyncTimeVi(localSubmittedAt)}
            </span>
          )}
        </div>
        <div className="es-acct-diff-pane">
          <span className="es-acct-diff-pane__title">Bản nộp từ thiết bị khác</span>
          <span className="es-acct-exam-score">
            {formatExamScoreSummary(conflict.remotePayload)}
          </span>
          {remoteSubmittedAt !== null && (
            <span className="es-acct-diff-pane__time">
              Nộp lúc {formatSyncTimeVi(remoteSubmittedAt)}
            </span>
          )}
        </div>
      </div>

      <div className="es-acct-conflict-card__actions">
        <button
          type="button"
          className="es-btn es-btn--secondary es-btn--sm"
          disabled={busy}
          onClick={() => onDismiss(conflict.conflictId)}
        >
          Đã hiểu
        </button>
      </div>
    </article>
  );
}

export function SyncConflictModal() {
  const {
    conflictModalOpen,
    closeConflictModal,
    openConflicts,
    resolveDraftConflict,
    dismissConflict,
  } = useAccountSync();

  const titleId = useId();
  const dialogRef = useRef<HTMLDivElement | null>(null);
  const prevFocusRef = useRef<HTMLElement | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  useEffect(() => {
    if (!conflictModalOpen) {
      setBusyId(null);
      return;
    }

    prevFocusRef.current =
      document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const releaseLock = acquireBodyScrollLock();

    const rafId = window.requestAnimationFrame(() => {
      dialogRef.current?.querySelector<HTMLElement>(FOCUSABLE_SELECTOR)?.focus();
    });

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && busyId === null) {
        event.preventDefault();
        closeConflictModal();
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
  }, [conflictModalOpen, busyId, closeConflictModal]);

  if (!conflictModalOpen || typeof document === 'undefined') {
    return null;
  }

  const draftConflicts = openConflicts.filter((entry) => entry.entityType === 'question_draft');
  const examNotices = openConflicts.filter((entry) => entry.entityType === 'exam_attempt');

  const handleResolveDraft = async (conflictId: string, choice: DraftConflictChoice) => {
    setBusyId(conflictId);
    try {
      await resolveDraftConflict(conflictId, choice);
    } finally {
      setBusyId(null);
    }
  };

  const handleDismissExam = async (conflictId: string) => {
    setBusyId(conflictId);
    try {
      await dismissConflict(conflictId);
    } finally {
      setBusyId(null);
    }
  };

  return createPortal(
    <div
      className="es-modal-backdrop"
      onClick={(event) => {
        if (event.target === event.currentTarget && busyId === null) {
          closeConflictModal();
        }
      }}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        className="es-modal es-acct-modal es-acct-modal--wide"
        data-testid="sync-conflict-modal"
      >
        <header className="es-modal__header">
          <div className="es-modal__title-wrap">
            <span className="es-modal__tone-icon es-modal__tone-icon--warning" aria-hidden="true">
              <GitCompareArrows size={18} strokeWidth={2} />
            </span>
            <h2 id={titleId} className="es-modal__title">
              Xung đột đồng bộ{openConflicts.length > 0 ? ` (${openConflicts.length})` : ''}
            </h2>
          </div>
          <button
            type="button"
            className="es-btn es-btn--ghost es-btn--sm es-btn--icon"
            onClick={closeConflictModal}
            disabled={busyId !== null}
            aria-label="Đóng hộp thoại"
            title="Đóng (Esc)"
          >
            <X size={16} strokeWidth={2} aria-hidden="true" />
          </button>
        </header>

        <div className="scroll-region es-modal__body es-acct-scroll-col">
          {openConflicts.length === 0 ? (
            <div className="es-acct-empty">
              <CircleCheck size={24} strokeWidth={1.8} aria-hidden="true" />
              <p className="es-acct-empty__title">Không còn xung đột dữ liệu nào</p>
              <p className="es-acct-caption">
                Bài làm nháp và lịch sử thi thử giữa các thiết bị đã được thống nhất.
              </p>
            </div>
          ) : (
            <>
              {draftConflicts.length > 0 && (
                <section className="es-acct-conflict-group" aria-label="Xung đột bài làm nháp">
                  <h3 className="es-acct-conflict-group__heading">
                    Bài làm nháp chỉnh sửa đồng thời ({draftConflicts.length})
                  </h3>
                  {draftConflicts.map((conflict) => (
                    <DraftConflictCard
                      key={conflict.conflictId}
                      conflict={conflict}
                      busy={busyId === conflict.conflictId}
                      onResolve={(id, choice) => {
                        void handleResolveDraft(id, choice);
                      }}
                    />
                  ))}
                </section>
              )}

              {examNotices.length > 0 && (
                <section className="es-acct-conflict-group" aria-label="Thông báo bản nộp thi thử">
                  <h3 className="es-acct-conflict-group__heading">
                    Thông báo bản nộp thi thử ngoại tuyến ({examNotices.length})
                  </h3>
                  {examNotices.map((conflict) => (
                    <ExamCloneNoticeCard
                      key={conflict.conflictId}
                      conflict={conflict}
                      busy={busyId === conflict.conflictId}
                      onDismiss={(id) => {
                        void handleDismissExam(id);
                      }}
                    />
                  ))}
                </section>
              )}
            </>
          )}
        </div>

        <footer className="es-modal__footer">
          <button
            type="button"
            className="es-btn es-btn--primary es-btn--md"
            disabled={busyId !== null}
            onClick={closeConflictModal}
          >
            Đóng
          </button>
        </footer>
      </div>
    </div>,
    document.body,
  );
}
