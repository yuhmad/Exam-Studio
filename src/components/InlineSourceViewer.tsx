import { useCallback, useEffect, useId, useMemo, useRef, useState, type ChangeEvent } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  CornerUpLeft,
  ExternalLink,
  FileWarning,
  Info,
  Upload,
  X,
} from 'lucide-react';
import { routes } from '@/app/routes';
import { createStaleAsyncGuard, type MaterialAccessResult } from '@/core/engine/packLoader';
import {
  resolveGuardedMaterialAccess,
  type ResolvedQuestionSources,
} from '@/core/engine/sourceViewer';
import type { CustomPdfRecord, SubjectId } from '@/core/types';
import { createRuntimeId, formatBytes, normalizeNfc } from '@/core/utils';
import { db, saveCustomPdf } from '@/storage/db';
import { PdfViewer } from './PdfViewer';
import './sourceViewer.css';

const MAX_LOCAL_PDF_BYTES = 100 * 1024 * 1024;
const PDF_HEADER_SCAN_BYTES = 1024;

interface PendingMismatchFile {
  readonly fileName: string;
  readonly sizeBytes: number;
  readonly sha256: string;
  readonly blob: Blob;
  readonly materialId: string;
}

export interface InlineSourceViewerProps {
  subjectId: SubjectId;
  sources: ResolvedQuestionSources | null;
  targetIndex: number;
  onSelectTargetIndex: (index: number) => void;
  pageJumpNonce: number;
  onJumpBackToSourcePage: () => void;
  onClose: () => void;
  isOverlay: boolean;
  /** Strictly blocks resolving URLs or loading PDF bytes (used in active closed-book Mock exam). */
  locked?: boolean;
  /** Show calm non-spoiler reminder when opening an answer-bearing source before checking. */
  showPreCheckAnswerNotice?: boolean;
}

async function hasPdfMagicHeader(file: Blob): Promise<boolean> {
  try {
    const slice = await file.slice(0, PDF_HEADER_SCAN_BYTES).arrayBuffer();
    const bytes = new Uint8Array(slice);
    // Search for ASCII `%PDF-` (0x25 0x50 0x44 0x46 0x2D)
    for (let i = 0; i <= bytes.length - 5; i += 1) {
      if (
        bytes[i] === 0x25 &&
        bytes[i + 1] === 0x50 &&
        bytes[i + 2] === 0x44 &&
        bytes[i + 3] === 0x46 &&
        bytes[i + 4] === 0x2d
      ) {
        return true;
      }
    }
    return false;
  } catch {
    return false;
  }
}

async function computeBlobSha256(file: Blob): Promise<string | undefined> {
  if (typeof crypto === 'undefined' || !crypto.subtle?.digest) {
    return undefined;
  }
  try {
    const buffer = await file.arrayBuffer();
    const hash = await crypto.subtle.digest('SHA-256', buffer);
    return Array.from(new Uint8Array(hash))
      .map((b) => b.toString(16).padStart(2, '0'))
      .join('');
  } catch {
    return undefined;
  }
}

function getRestrictedCopy(reason: Extract<MaterialAccessResult, { viewable: false }>['reason']): {
  title: string;
  body: string;
  allowLocalPicker: boolean;
} {
  if (reason === 'HOLD_PRIVACY' || reason === 'REDACTION_REQUIRED') {
    return {
      title: 'Tài liệu đang tạm ẩn trực tuyến',
      body: 'Tệp này tạm thời không hiển thị trực tuyến để bảo vệ thông tin cá nhân. Bạn vẫn có thể ôn qua câu hỏi và bài học đã số hóa.',
      allowLocalPicker: false,
    };
  }
  if (reason === 'DUPLICATE_ALIAS') {
    return {
      title: 'Bản sao trùng nội dung',
      body: 'Tệp này trùng nội dung với một tài liệu chính chưa được mở trực tuyến.',
      allowLocalPicker: true,
    };
  }
  return {
    title: 'Tài liệu chưa mở trực tuyến',
    body: 'Tệp PDF gốc hiện chưa được công khai trên bản web này. Bạn có thể chọn bản PDF có sẵn trên máy để đọc ngay trên trình duyệt của bạn (chỉ lưu cục bộ trong trình duyệt này, không tải lên mạng).',
    allowLocalPicker: true,
  };
}

function formatQuestionNumberShort(raw: string | undefined): string {
  if (!raw) return '';
  const trimmed = raw.trim();
  if (!trimmed) return '';
  return /^(câu|q|bài)\b/i.test(trimmed) ? trimmed : `Câu ${trimmed}`;
}

export function InlineSourceViewer({
  subjectId,
  sources,
  targetIndex,
  onSelectTargetIndex,
  pageJumpNonce,
  onJumpBackToSourcePage,
  onClose,
  isOverlay,
  locked = false,
  showPreCheckAnswerNotice = false,
}: InlineSourceViewerProps) {
  const selectId = useId();
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const customLookupGuardRef = useRef(createStaleAsyncGuard());

  const targets = sources?.targets ?? [];
  const safeIndex = targets.length > 0 ? Math.min(Math.max(0, targetIndex), targets.length - 1) : 0;
  const activeTarget = targets[safeIndex] ?? null;

  const [viewingPage, setViewingPage] = useState<number>(activeTarget?.pdfPage ?? 1);
  const [totalPages, setTotalPages] = useState<number>(0);

  // Subject-scoped IndexedDB custom PDF matched strictly by SHA-256 (stable reference avoids PDF reload)
  const [matchedCustomRecord, setMatchedCustomRecord] = useState<{
    readonly subjectId: SubjectId;
    readonly materialId: string;
    readonly record: CustomPdfRecord;
  } | null>(null);

  // Explicit session-only override when a learner confirms opening a hash-mismatched local PDF
  const [sessionBlobs, setSessionBlobs] = useState<Record<string, { fileName: string; blob: Blob }>>(
    {},
  );
  const [importing, setImporting] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploadSuccess, setUploadSuccess] = useState<string | null>(null);
  const [pendingMismatch, setPendingMismatch] = useState<PendingMismatchFile | null>(null);

  // Reset subject-scoped local state strictly on subject switch
  useEffect(() => {
    customLookupGuardRef.current.invalidate();
    setMatchedCustomRecord(null);
    setSessionBlobs({});
    setUploadError(null);
    setUploadSuccess(null);
    setPendingMismatch(null);
    setTotalPages(0);
  }, [subjectId]);

  const guarded = useMemo(() => {
    if (!activeTarget) return null;
    return resolveGuardedMaterialAccess({
      material: activeTarget.material,
      locked,
    });
  }, [activeTarget, locked]);

  const isRestricted = Boolean(guarded?.allowed && guarded.access.mode === 'RESTRICTED');
  const activeMaterialId = activeTarget?.effectiveMaterialId ?? '';
  const activeMaterialSha = activeTarget?.material.sha256;
  const activeMaterialAllowsCustom =
    activeTarget !== null &&
    activeTarget.material.publicationStatus !== 'HOLD_PRIVACY' &&
    activeTarget.material.publicationStatus !== 'REDACTION_REQUIRED';

  // Clear per-material upload transient messages when switching material
  useEffect(() => {
    setUploadError(null);
    setUploadSuccess(null);
    setPendingMismatch(null);
  }, [activeMaterialId]);

  // Keep local page indicator aligned when external target or jump nonce changes
  useEffect(() => {
    setViewingPage(activeTarget?.pdfPage ?? 1);
  }, [activeMaterialId, activeTarget?.pdfPage, pageJumpNonce]);

  // Auto-match existing subject-scoped IndexedDB PDF strictly by exact SHA-256
  useEffect(() => {
    const guard = customLookupGuardRef.current;
    if (locked || !isRestricted || !activeMaterialId || !activeMaterialSha || !activeMaterialAllowsCustom) {
      guard.invalidate();
      setMatchedCustomRecord(null);
      return;
    }

    const token = guard.next();
    void db.customPdfs
      .where('subjectId')
      .equals(subjectId)
      .toArray()
      .then((rows) => {
        if (!guard.isCurrent(token)) return;
        const match = rows.find((row) => row.sha256 === activeMaterialSha);
        if (!match) {
          setMatchedCustomRecord(null);
          return;
        }
        setMatchedCustomRecord((prev) => {
          if (
            prev &&
            prev.subjectId === subjectId &&
            prev.materialId === activeMaterialId &&
            prev.record.pdfId === match.pdfId &&
            prev.record.updatedAt === match.updatedAt
          ) {
            return prev;
          }
          return { subjectId, materialId: activeMaterialId, record: match };
        });
      })
      .catch(() => {
        if (guard.isCurrent(token)) {
          setMatchedCustomRecord(null);
        }
      });

    return () => {
      guard.invalidate();
    };
  }, [locked, isRestricted, subjectId, activeMaterialId, activeMaterialSha, activeMaterialAllowsCustom]);

  const handlePageChange = useCallback((page: number, total: number) => {
    setViewingPage(page);
    setTotalPages(total);
  }, []);

  const handlePickFileClick = useCallback(() => {
    setUploadError(null);
    setUploadSuccess(null);
    fileInputRef.current?.click();
  }, []);

  const handleFileSelected = useCallback(
    async (e: ChangeEvent<HTMLInputElement>) => {
      const file = e.target.files?.[0];
      e.target.value = '';
      if (!file || !activeTarget || locked || !activeMaterialAllowsCustom) return;

      const normalizedName = normalizeNfc(file.name.trim() || 'document.pdf');
      setUploadError(null);
      setUploadSuccess(null);
      setPendingMismatch(null);

      if (file.size <= 0) {
        setUploadError('Tệp được chọn đang trống.');
        return;
      }
      if (file.size > MAX_LOCAL_PDF_BYTES) {
        setUploadError(
          `Tệp quá lớn (${formatBytes(file.size)}). Giới hạn nhập PDF cục bộ là ${formatBytes(MAX_LOCAL_PDF_BYTES)}.`,
        );
        return;
      }

      setImporting(true);
      try {
        const isValidHeader = await hasPdfMagicHeader(file);
        if (!isValidHeader) {
          setUploadError('Tệp không có phần đầu %PDF- hợp lệ. Vui lòng chọn đúng định dạng PDF.');
          return;
        }

        const digest = await computeBlobSha256(file);
        const typedBlob = new Blob([file], { type: 'application/pdf' });
        const expectedSha = activeTarget.material.sha256;

        if (expectedSha && digest && digest !== expectedSha) {
          setPendingMismatch({
            fileName: normalizedName,
            sizeBytes: typedBlob.size,
            sha256: digest,
            blob: typedBlob,
            materialId: activeTarget.effectiveMaterialId,
          });
          return;
        }

        const existingRows = await db.customPdfs.where('subjectId').equals(subjectId).toArray();
        const existingMatch = digest ? existingRows.find((r) => r.sha256 === digest) : undefined;
        if (existingMatch) {
          setMatchedCustomRecord({
            subjectId,
            materialId: activeTarget.effectiveMaterialId,
            record: existingMatch,
          });
          setUploadSuccess('Đã mở bản PDF trùng khớp đã lưu sẵn trên trình duyệt.');
          return;
        }

        const now = Date.now();
        const saved: CustomPdfRecord = {
          pdfId: createRuntimeId('local'),
          subjectId,
          fileName: normalizedName,
          mimeType: 'application/pdf',
          sizeBytes: typedBlob.size,
          ...(digest ? { sha256: digest } : {}),
          pageCount: null,
          blob: typedBlob,
          localOnly: true,
          importedAt: now,
          updatedAt: now,
        };
        await saveCustomPdf(saved);
        setMatchedCustomRecord({
          subjectId,
          materialId: activeTarget.effectiveMaterialId,
          record: saved,
        });
        setUploadSuccess('Đã khớp và lưu PDF cục bộ trên trình duyệt (không tải lên mạng).');
      } catch {
        setUploadError('Không thể đọc hoặc lưu tệp PDF trong trình duyệt. Hãy thử lại hoặc kiểm tra bộ nhớ.');
      } finally {
        setImporting(false);
      }
    },
    [activeTarget, locked, activeMaterialAllowsCustom, subjectId],
  );

  const handleConfirmMismatchSessionOpen = useCallback(() => {
    if (!pendingMismatch) return;
    const scopeKey = `${subjectId}:${pendingMismatch.materialId}`;
    setSessionBlobs((prev) => ({
      ...prev,
      [scopeKey]: { fileName: pendingMismatch.fileName, blob: pendingMismatch.blob },
    }));
    setPendingMismatch(null);
  }, [pendingMismatch, subjectId]);

  if (locked) return null;

  // Truthful empty state when switching to a question without any usable PDF source
  if (!activeTarget || !guarded) {
    return (
      <div className="es-sv-card" data-source-viewer-state="empty">
        <header className="es-sv-empty-header">
          {isOverlay ? (
            <button
              type="button"
              className="es-btn es-btn--secondary es-btn--sm"
              onClick={onClose}
            >
              <ArrowLeft size={15} strokeWidth={2} aria-hidden="true" />
              <span>Quay lại câu hỏi</span>
            </button>
          ) : (
            <h2 className="es-sv-empty-title">
              {sources?.questionLabel ? `Tài liệu gốc · ${sources.questionLabel}` : 'Tài liệu gốc'}
            </h2>
          )}
          {!isOverlay && (
            <button
              type="button"
              className="es-btn es-btn--ghost es-btn--sm es-btn--icon"
              onClick={onClose}
              aria-label="Đóng khung tài liệu gốc"
              title="Đóng (Esc)"
            >
              <X size={16} strokeWidth={2} aria-hidden="true" />
            </button>
          )}
        </header>
        <div className="es-sv-empty-body" role="status">
          <FileWarning size={30} strokeWidth={1.6} aria-hidden="true" />
          <h3 className="es-sv-empty-heading">Không có tài liệu PDF gốc cho câu này</h3>
          <p>
            {sources?.hasNonPdfOnly
              ? 'Nguồn đính kèm của câu hỏi này không phải định dạng PDF nên chưa thể hiển thị trực tiếp.'
              : 'Câu hỏi hiện tại chưa có tệp PDF gốc gắn kèm. Chọn câu khác có nguồn để tiếp tục đối chiếu.'}
          </p>
        </div>
      </div>
    );
  }

  const sessionScopeKey = `${subjectId}:${activeTarget.effectiveMaterialId}`;
  const sessionOverride = activeMaterialAllowsCustom ? sessionBlobs[sessionScopeKey] : undefined;
  const activeCustomMatch =
    activeMaterialAllowsCustom &&
    matchedCustomRecord &&
    matchedCustomRecord.subjectId === subjectId &&
    matchedCustomRecord.materialId === activeTarget.effectiveMaterialId
      ? matchedCustomRecord.record
      : null;

  let pdfSource: string | Blob | null = null;
  let unavailableTitle: string | undefined;
  let unavailableReason: string | undefined;
  let downloadUrl: string | undefined;
  let openNewTabUrl: string | undefined;
  let allowDownload = true;
  let allowLocalPicker = false;
  let usingLocalMode: 'matched' | 'session' | null = null;

  if (!guarded.allowed) {
    unavailableTitle = 'Định dạng không hỗ trợ xem trực tiếp';
    unavailableReason = 'Tài liệu này không phải tệp PDF nên chưa thể hiển thị trong trình xem.';
    allowDownload = false;
  } else if (guarded.access.viewable && guarded.access.url) {
    pdfSource = guarded.access.url;
    downloadUrl = guarded.access.downloadUrl;
    openNewTabUrl = guarded.access.url;
  } else if (activeCustomMatch) {
    pdfSource = activeCustomMatch.blob;
    allowDownload = false;
    usingLocalMode = 'matched';
  } else if (sessionOverride) {
    pdfSource = sessionOverride.blob;
    allowDownload = false;
    usingLocalMode = 'session';
  } else if (!guarded.access.viewable) {
    const copy = getRestrictedCopy(guarded.access.reason);
    unavailableTitle = copy.title;
    unavailableReason = copy.body;
    allowLocalPicker = copy.allowLocalPicker;
    allowDownload = false;
  }

  const subtitleParts: string[] = [];
  if (sources?.questionLabel) subtitleParts.push(sources.questionLabel);
  if (activeTarget.hasExplicitPage) {
    subtitleParts.push(`Trang nguồn ${activeTarget.pdfPage}`);
  } else if (activeTarget.printedPage) {
    subtitleParts.push(`Tr. ${activeTarget.printedPage}`);
  }
  const qTag = formatQuestionNumberShort(activeTarget.originalQuestionNumber);
  if (qTag) subtitleParts.push(qTag);
  if (activeTarget.section) subtitleParts.push(activeTarget.section);
  const subtitle = subtitleParts.join(' · ');

  const isOffSourcePage =
    activeTarget.hasExplicitPage && totalPages > 0 && viewingPage !== activeTarget.pdfPage;
  const showAnswerWarning = showPreCheckAnswerNotice && activeTarget.mayContainAnswers;
  const showOverlaySelector = isOverlay && targets.length > 1;
  const showStrip =
    showOverlaySelector || showAnswerWarning || usingLocalMode !== null || Boolean(uploadSuccess);
  const desktopBarLabel = sources?.questionLabel
    ? `${activeTarget.kindBadge} · ${sources.questionLabel}`
    : activeTarget.kindBadge;

  const toolbarExtra =
    activeTarget.hasExplicitPage && pdfSource !== null ? (
      <button
        type="button"
        className={[
          'es-btn',
          'es-btn--sm',
          'es-sv-jump-btn',
          isOffSourcePage ? 'es-btn--tint' : 'es-btn--ghost',
        ].join(' ')}
        onClick={onJumpBackToSourcePage}
        disabled={totalPages > 0 && viewingPage === activeTarget.pdfPage}
        title={`Quay lại trang ${activeTarget.pdfPage} của câu hỏi hiện tại`}
      >
        <CornerUpLeft size={14} strokeWidth={2} aria-hidden="true" />
        <span>Về tr. {activeTarget.pdfPage}</span>
      </button>
    ) : undefined;

  const unavailableAction =
    pdfSource === null && guarded.allowed && !guarded.access.viewable ? (
      <div className="es-sv-upload-box">
        {allowLocalPicker && (
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,application/pdf"
            className="es-sv-file-input"
            onChange={(e) => void handleFileSelected(e)}
            disabled={importing}
          />
        )}
        <div className="es-sv-upload-actions">
          {allowLocalPicker && (
            <button
              type="button"
              className="es-btn es-btn--primary es-btn--sm"
              onClick={handlePickFileClick}
              disabled={importing}
            >
              <Upload size={14} strokeWidth={2} aria-hidden="true" />
              <span>{importing ? 'Đang kiểm tra…' : 'Chọn PDF trên máy'}</span>
            </button>
          )}
          <Link to={routes.subjectLibrary(subjectId)} className="es-btn es-btn--secondary es-btn--sm">
            <ExternalLink size={14} strokeWidth={2} aria-hidden="true" />
            <span>Mở thư viện học liệu</span>
          </Link>
        </div>

        {uploadError && (
          <div className="es-sv-upload-feedback es-sv-upload-feedback--error" role="alert">
            {uploadError}
          </div>
        )}

        {pendingMismatch && (
          <div className="es-sv-upload-feedback es-sv-upload-feedback--warning" role="alert">
            <div>
              Tệp <strong>{pendingMismatch.fileName}</strong> ({formatBytes(pendingMismatch.sizeBytes)}
              ) có mã băm SHA-256 khác với tài liệu gốc tham chiếu. Số trang có thể lệch so với câu
              hỏi.
            </div>
            <div className="es-sv-mismatch-actions">
              <button
                type="button"
                className="es-btn es-btn--secondary es-btn--sm"
                onClick={handleConfirmMismatchSessionOpen}
              >
                Vẫn mở tạm trong phiên này
              </button>
              <button
                type="button"
                className="es-btn es-btn--ghost es-btn--sm"
                onClick={() => setPendingMismatch(null)}
              >
                Hủy
              </button>
            </div>
          </div>
        )}
      </div>
    ) : undefined;

  return (
    <div
      className="es-sv-card"
      data-source-viewer-state={pdfSource ? 'active' : 'restricted'}
      data-source-material-id={activeTarget.effectiveMaterialId}
      data-source-page={activeTarget.pdfPage}
    >
      {!isOverlay && (
        <div className="es-sv-pane-bar no-print">
          {targets.length > 1 ? (
            <div className="es-sv-selector-row">
              <label htmlFor={selectId} className="es-sv-selector-label">
                Nguồn ({targets.length})
              </label>
              <select
                id={selectId}
                className="es-sv-selector"
                value={safeIndex}
                onChange={(e) => {
                  const next = Number.parseInt(e.target.value, 10);
                  if (Number.isFinite(next)) onSelectTargetIndex(next);
                }}
              >
                {targets.map((item, idx) => (
                  <option key={item.key} value={idx}>
                    {item.optionLabel}
                  </option>
                ))}
              </select>
            </div>
          ) : (
            <span className="es-sv-pane-bar__label" title={desktopBarLabel}>
              {desktopBarLabel}
            </span>
          )}
          <button
            type="button"
            data-source-close=""
            className="es-btn es-btn--ghost es-btn--sm es-btn--icon es-sv-pane-bar__close"
            onClick={onClose}
            aria-label="Đóng khung tài liệu gốc"
            title="Đóng (Esc)"
          >
            <X size={16} strokeWidth={2} aria-hidden="true" />
          </button>
        </div>
      )}

      {showStrip && (
        <div className="es-sv-strip no-print">
          {showOverlaySelector && (
            <div className="es-sv-selector-row">
              <label htmlFor={selectId} className="es-sv-selector-label">
                Nguồn ({targets.length})
              </label>
              <select
                id={selectId}
                className="es-sv-selector"
                value={safeIndex}
                onChange={(e) => {
                  const next = Number.parseInt(e.target.value, 10);
                  if (Number.isFinite(next)) onSelectTargetIndex(next);
                }}
              >
                {targets.map((item, idx) => (
                  <option key={item.key} value={idx}>
                    {item.optionLabel}
                  </option>
                ))}
              </select>
            </div>
          )}

          {showAnswerWarning && (
            <div className="es-sv-notice es-sv-notice--warning" role="note">
              <AlertTriangle size={13} strokeWidth={2} aria-hidden="true" />
              <span>Tài liệu này có thể chứa đáp án — chỉ đối chiếu đề bài khi đang tự làm.</span>
            </div>
          )}

          {usingLocalMode === 'matched' && (
            <div className="es-sv-notice es-sv-notice--success" role="status">
              <CheckCircle2 size={13} strokeWidth={2} aria-hidden="true" />
              <span>{uploadSuccess ?? 'Đang mở bản PDF cá nhân khớp mã băm (lưu cục bộ trên trình duyệt).'}</span>
            </div>
          )}

          {usingLocalMode === 'session' && sessionOverride && (
            <div className="es-sv-notice es-sv-notice--info" role="status">
              <Info size={13} strokeWidth={2} aria-hidden="true" />
              <span>
                Đang mở tạm tệp cục bộ “{sessionOverride.fileName}” (khác mã băm tài liệu gốc — số
                trang có thể chênh lệch).
              </span>
            </div>
          )}
        </div>
      )}

      <PdfViewer
        source={pdfSource}
        title={activeTarget.displayTitle}
        titleAs="h2"
        subtitle={subtitle || undefined}
        initialPage={activeTarget.pdfPage}
        pageJumpNonce={pageJumpNonce}
        onPageChange={handlePageChange}
        highlightBox={activeTarget.bbox}
        highlightPage={activeTarget.bbox ? activeTarget.pdfPage : undefined}
        downloadUrl={downloadUrl}
        openNewTabUrl={openNewTabUrl}
        allowDownload={allowDownload}
        filename={activeTarget.displayTitle}
        returnLabel="Quay lại câu hỏi"
        returnAriaLabel="Đóng trình xem và quay lại câu hỏi"
        onReturn={isOverlay ? onClose : undefined}
        toolbarExtra={toolbarExtra}
        unavailableTitle={unavailableTitle}
        unavailableReason={unavailableReason}
        unavailableAction={unavailableAction}
        publicationStatus={
          pdfSource === null ? activeTarget.material.publicationStatus : undefined
        }
        compact
        className="es-sv-pdf"
      />
    </div>
  );
}
