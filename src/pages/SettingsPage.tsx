import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type ChangeEvent,
} from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  Calendar,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Copy,
  Download,
  FileJson,
  FileText,
  Flag,
  HardDrive,
  Lock,
  Palette,
  RefreshCw,
  RotateCcw,
  Trash2,
  Upload,
  X,
} from 'lucide-react';
import { useApp } from '@/app/AppContext';
import { SUBJECT_IDS, routes } from '@/app/routes';
import { ConfirmModal } from '@/components/ConfirmModal';
import { SubjectBadge } from '@/components/SubjectBadge';
import { ThemeToggle } from '@/components/ThemeToggle';
import {
  SUBJECT_REGISTRY,
  type FontSizePreference,
  type IssueReportCategory,
  type IssueReportRecord,
  type SubjectId,
} from '@/core/types';
import {
  formatBytes,
  formatDateVi,
  formatRelativeDaysUntil,
} from '@/core/utils/format';
import {
  exportBackupJson,
  importBackup,
  inspectBackupFile,
  type BackupImportMode,
  type BackupInspectionResult,
} from '@/storage/backup';
import {
  countTotalLearningRecords,
  db,
  getCustomPdfUsage,
  resetSubjectData,
} from '@/storage/db';
import './home-settings.css';

/**
 * Hard 10 MiB limit checked BEFORE reading/parsing JSON backups
 * to mitigate Zod collection memory exhaustion (`GHSA-mrhx-c7xc-m3w5`).
 */
export const MAX_BACKUP_FILE_BYTES = 10 * 1024 * 1024;

const FONT_SIZE_OPTIONS: ReadonlyArray<{
  readonly value: FontSizePreference;
  readonly label: string;
  readonly sample: string;
}> = [
  { value: 'sm', label: 'Nhỏ', sample: '14.5px' },
  { value: 'md', label: 'Mặc định', sample: '16px' },
  { value: 'lg', label: 'Lớn', sample: '17.5px' },
];

const MINUTE_PRESETS = [30, 60, 90, 120] as const;

const ISSUE_CATEGORY_LABELS: Readonly<Record<IssueReportCategory, string>> = {
  WRONG_ANSWER: 'Sai đáp án',
  AMBIGUOUS_STEM: 'Đề bài mơ hồ',
  KATEX_OR_TYPO: 'Công thức / chính tả',
  MISSING_OR_BROKEN_FIGURE: 'Thiếu / lỗi hình',
  WRONG_SOURCE_PAGE: 'Sai nguồn / trang',
  OTHER: 'Khác',
};

const ISSUE_STATUS_LABELS: Readonly<Record<IssueReportRecord['status'], string>> = {
  open: 'Đang mở',
  exported: 'Đã xuất',
  resolved: 'Đã xử lý',
};

function formatIssueReportsMarkdown(reports: readonly IssueReportRecord[]): string {
  const lines: string[] = [
    `# Báo lỗi câu hỏi — Exam Studio (${formatLocalIsoDate()})`,
    '',
    `Tổng số báo lỗi: **${reports.length}**`,
    '',
  ];

  for (const r of reports) {
    const code = SUBJECT_REGISTRY[r.subjectId].courseCode;
    const cat = ISSUE_CATEGORY_LABELS[r.category];
    const status = ISSUE_STATUS_LABELS[r.status];
    const dateStr = formatDateVi(new Date(r.createdAt));
    lines.push(`## [${code}] ${cat} — ${r.questionId ?? r.lessonId ?? r.materialId ?? r.reportId}`);
    lines.push(`- **Mã báo lỗi:** \`${r.reportId}\``);
    lines.push(`- **Ngày ghi nhận:** ${dateStr} · **Trạng thái:** ${status}`);
    if (r.questionId) lines.push(`- **Câu hỏi:** \`${r.questionId}\``);
    if (r.lessonId) lines.push(`- **Bài học:** \`${r.lessonId}\``);
    if (r.materialId) lines.push(`- **Tài liệu:** \`${r.materialId}\``);
    lines.push(`- **Mô tả:** ${r.description}`);
    if (r.suggestedFix && r.suggestedFix.trim().length > 0) {
      lines.push(`- **Đề xuất sửa:** ${r.suggestedFix.trim()}`);
    }
    lines.push('');
  }

  return lines.join('\n');
}

async function copyTextSafe(text: string): Promise<boolean> {
  if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      // Fallback below when clipboard API is blocked.
    }
  }
  if (typeof document === 'undefined') return false;
  try {
    const area = document.createElement('textarea');
    area.value = text;
    area.setAttribute('readonly', 'true');
    area.style.position = 'fixed';
    area.style.left = '-9999px';
    document.body.appendChild(area);
    area.select();
    const ok = document.execCommand('copy');
    area.remove();
    return ok;
  } catch {
    return false;
  }
}

function formatLocalIsoDate(date = new Date()): string {
  const yyyy = date.getFullYear();
  const mm = String(date.getMonth() + 1).padStart(2, '0');
  const dd = String(date.getDate()).padStart(2, '0');
  return `${yyyy}-${mm}-${dd}`;
}

interface PdfUsageState {
  readonly totalCount: number;
  readonly totalBytes: number;
  readonly bySubject: Readonly<Record<SubjectId, { count: number; totalBytes: number }>>;
}

const EMPTY_PDF_USAGE: PdfUsageState = {
  totalCount: 0,
  totalBytes: 0,
  bySubject: {
    it3190: { count: 0, totalBytes: 0 },
    it3180: { count: 0, totalBytes: 0 },
    it3120: { count: 0, totalBytes: 0 },
  },
};

export function SettingsPage() {
  const {
    theme,
    setTheme,
    fontSize,
    setFontSize,
    compactMode,
    setCompactMode,
    examDates,
    setExamDate,
    dailyMinutes,
    setDailyMinutes,
    storageHealth,
    refreshStorageHealth,
    reloadSettings,
    bumpDataVersion,
    dataVersion,
    pushToast,
  } = useApp();

  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [recordCounts, setRecordCounts] = useState<Record<SubjectId, number>>({
    it3190: 0,
    it3180: 0,
    it3120: 0,
  });
  const [pdfUsage, setPdfUsage] = useState<PdfUsageState>(EMPTY_PDF_USAGE);
  const [refreshingQuota, setRefreshingQuota] = useState(false);

  // Export state
  const [exportScope, setExportScope] = useState<'all' | SubjectId>('all');
  const [exporting, setExporting] = useState(false);

  // Import state
  const [selectedFileMeta, setSelectedFileMeta] = useState<{
    name: string;
    size: number;
  } | null>(null);
  const [fileSizeError, setFileSizeError] = useState<string | null>(null);
  const [inspection, setInspection] = useState<BackupInspectionResult | null>(null);
  const [inspecting, setInspecting] = useState(false);
  const [importMode, setImportMode] = useState<BackupImportMode>('merge');
  const [importConfirmOpen, setImportConfirmOpen] = useState(false);
  const [importing, setImporting] = useState(false);

  // Local PDFs clear modal
  const [clearPdfsOpen, setClearPdfsOpen] = useState(false);
  const [clearingPdfs, setClearingPdfs] = useState(false);

  // Issue reports (FP-028 / NEW-010)
  const [issueReports, setIssueReports] = useState<IssueReportRecord[]>([]);
  const [issueSubjectFilter, setIssueSubjectFilter] = useState<'all' | SubjectId>('all');
  const [issuesExpanded, setIssuesExpanded] = useState(false);
  const [deleteIssueTarget, setDeleteIssueTarget] = useState<IssueReportRecord | null>(null);
  const [clearIssuesOpen, setClearIssuesOpen] = useState(false);
  const [deletingIssues, setDeletingIssues] = useState(false);

  // Per-subject reset modal
  const [resetTarget, setResetTarget] = useState<SubjectId | null>(null);
  const [resetIncludePdfs, setResetIncludePdfs] = useState(false);
  const [resetting, setResetting] = useState(false);

  const loadStorageCounts = useCallback(async (isCancelled: () => boolean) => {
    try {
      const [c3190, c3180, c3120, pAll, p3190, p3180, p3120, reports] = await Promise.all([
        countTotalLearningRecords('it3190'),
        countTotalLearningRecords('it3180'),
        countTotalLearningRecords('it3120'),
        getCustomPdfUsage(),
        getCustomPdfUsage('it3190'),
        getCustomPdfUsage('it3180'),
        getCustomPdfUsage('it3120'),
        db.issueReports.toArray(),
      ]);
      if (isCancelled()) return;
      setRecordCounts({ it3190: c3190, it3180: c3180, it3120: c3120 });
      setPdfUsage({
        totalCount: pAll.count,
        totalBytes: pAll.totalBytes,
        bySubject: {
          it3190: p3190,
          it3180: p3180,
          it3120: p3120,
        },
      });
      setIssueReports(reports.sort((a, b) => b.createdAt - a.createdAt));
    } catch {
      if (isCancelled()) return;
      setRecordCounts({ it3190: 0, it3180: 0, it3120: 0 });
      setPdfUsage(EMPTY_PDF_USAGE);
      setIssueReports([]);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    void loadStorageCounts(() => cancelled);
    return () => {
      cancelled = true;
    };
  }, [dataVersion, loadStorageCounts]);

  const handleRefreshStorage = async () => {
    setRefreshingQuota(true);
    try {
      await Promise.all([
        refreshStorageHealth(),
        loadStorageCounts(() => false),
      ]);
    } finally {
      setRefreshingQuota(false);
    }
  };

  const handleExportBackup = async () => {
    setExporting(true);
    try {
      const subjectId = exportScope === 'all' ? undefined : exportScope;
      const json = await exportBackupJson({ subjectId });
      const blob = new Blob([json], { type: 'application/json;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      const dateStr = formatLocalIsoDate();
      const filename = subjectId
        ? `exam-studio-backup-${subjectId}-${dateStr}.json`
        : `exam-studio-backup-${dateStr}.json`;

      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = filename;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);

      pushToast({
        tone: 'success',
        title: 'Đã xuất tệp sao lưu JSON',
        description: `${filename} (${formatBytes(blob.size)})`,
      });
    } catch (err) {
      pushToast({
        tone: 'error',
        title: 'Xuất sao lưu thất bại',
        description: err instanceof Error ? err.message : 'Không thể đọc IndexedDB.',
      });
    } finally {
      setExporting(false);
    }
  };

  const clearImportSelection = () => {
    setSelectedFileMeta(null);
    setFileSizeError(null);
    setInspection(null);
    setImportConfirmOpen(false);
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  const handleFileChange = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;

    setFileSizeError(null);
    setInspection(null);
    setSelectedFileMeta({ name: file.name, size: file.size });

    // Strict pre-parse size gate (<= 10 MiB) mitigating GHSA-mrhx-c7xc-m3w5
    if (file.size > MAX_BACKUP_FILE_BYTES) {
      const msg = `Tệp "${file.name}" có dung lượng ${formatBytes(file.size)}, vượt quá giới hạn tối đa ${formatBytes(MAX_BACKUP_FILE_BYTES)}. Hệ thống từ chối đọc để bảo vệ bộ nhớ trình duyệt.`;
      setFileSizeError(msg);
      pushToast({
        tone: 'error',
        title: 'Tệp sao lưu quá lớn (> 10 MiB)',
        description: 'Chỉ chấp nhận tệp JSON sao lưu từ Exam Studio tối đa 10 MiB.',
      });
      return;
    }

    setInspecting(true);
    try {
      const rawText = await file.text();
      const utf8Bytes = new TextEncoder().encode(rawText).byteLength;
      if (utf8Bytes > MAX_BACKUP_FILE_BYTES) {
        const msg = `Nội dung tệp (${formatBytes(utf8Bytes)}) vượt quá giới hạn 10 MiB và đã bị từ chối trước khi phân tích.`;
        setFileSizeError(msg);
        return;
      }

      const result = await inspectBackupFile(rawText);
      setInspection(result);
      if (result.valid) {
        setImportMode(result.existingRecordsInScope > 0 ? 'merge' : 'replace');
      }
    } catch (err) {
      setFileSizeError(
        err instanceof Error ? err.message : 'Không thể đọc tệp sao lưu đã chọn.',
      );
    } finally {
      setInspecting(false);
    }
  };

  const handleConfirmImport = async () => {
    if (!inspection?.valid || !inspection.payload) return;
    setImporting(true);
    try {
      const result = await importBackup(inspection.payload, importMode);
      // Immediately re-hydrate React context & stats without requiring reload (REG-014)
      await reloadSettings();
      bumpDataVersion();
      await Promise.all([
        refreshStorageHealth(),
        loadStorageCounts(() => false),
      ]);

      const modeLabel = importMode === 'replace' ? 'ghi đè' : 'gộp thêm';
      const missingNote =
        result.missingCustomPdfs.length > 0
          ? ` (${result.missingCustomPdfs.length} PDF cá nhân cần nạp lại thủ công trong Học liệu gốc).`
          : '';

      pushToast({
        tone: 'success',
        title: `Đã nhập sao lưu (${modeLabel})`,
        description: `Đã xử lý ${result.importedRecords} bản ghi học tập${missingNote}`,
      });
      clearImportSelection();
    } catch (err) {
      pushToast({
        tone: 'error',
        title: 'Nhập sao lưu thất bại',
        description:
          err instanceof Error ? err.message : 'Dữ liệu hiện tại không bị thay đổi.',
      });
    } finally {
      setImporting(false);
      setImportConfirmOpen(false);
    }
  };

  const handleClearAllCustomPdfs = async () => {
    setClearingPdfs(true);
    try {
      await db.transaction('rw', db.customPdfs, db.readingProgress, async () => {
        await db.customPdfs.clear();
        await db.readingProgress.filter((r) => r.isCustomPdf).delete();
      });
      bumpDataVersion();
      await Promise.all([
        refreshStorageHealth(),
        loadStorageCounts(() => false),
      ]);
      pushToast({
        tone: 'success',
        title: 'Đã xóa toàn bộ PDF cá nhân cục bộ',
        description: 'Tiến độ câu hỏi, bài học và thi thử vẫn được giữ nguyên.',
      });
    } catch (err) {
      pushToast({
        tone: 'error',
        title: 'Không thể xóa PDF cá nhân',
        description: err instanceof Error ? err.message : 'Lỗi IndexedDB.',
      });
    } finally {
      setClearingPdfs(false);
      setClearPdfsOpen(false);
    }
  };

  const handleCopyIssuesMarkdown = async (targetReports: readonly IssueReportRecord[]) => {
    if (targetReports.length === 0) return;
    const md = formatIssueReportsMarkdown(targetReports);
    const copied = await copyTextSafe(md);
    if (copied) {
      pushToast({
        tone: 'success',
        title: `Đã sao chép ${targetReports.length} báo lỗi (Markdown)`,
        description: 'Bạn có thể dán trực tiếp vào GitHub Issue hoặc ghi chú rà soát.',
      });
    } else {
      pushToast({
        tone: 'warning',
        title: 'Không thể truy cập clipboard',
        description: 'Hãy dùng nút "Xuất JSON" để lưu danh sách báo lỗi.',
      });
    }
  };

  const handleExportIssuesJson = async (targetReports: readonly IssueReportRecord[]) => {
    if (targetReports.length === 0) return;
    try {
      const payload = {
        format: 'exam-studio-issue-reports',
        exportedAt: new Date().toISOString(),
        scope: issueSubjectFilter,
        count: targetReports.length,
        reports: targetReports,
      };
      const json = JSON.stringify(payload, null, 2);
      const blob = new Blob([json], { type: 'application/json;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      const filename =
        issueSubjectFilter === 'all'
          ? `exam-studio-issue-reports-${formatLocalIsoDate()}.json`
          : `exam-studio-issue-reports-${issueSubjectFilter}-${formatLocalIsoDate()}.json`;

      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = filename;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);

      const now = Date.now();
      const toMark = targetReports.filter((r) => r.status === 'open');
      if (toMark.length > 0) {
        await db.issueReports.bulkPut(
          toMark.map((r) => ({ ...r, status: 'exported' as const, updatedAt: now })),
        );
        await loadStorageCounts(() => false);
      }

      pushToast({
        tone: 'success',
        title: 'Đã xuất tệp báo lỗi JSON',
        description: `${filename} (${targetReports.length} mục)`,
      });
    } catch (err) {
      pushToast({
        tone: 'error',
        title: 'Xuất báo lỗi thất bại',
        description: err instanceof Error ? err.message : 'Lỗi IndexedDB.',
      });
    }
  };

  const handleConfirmDeleteIssue = async () => {
    if (!deleteIssueTarget) return;
    setDeletingIssues(true);
    try {
      await db.issueReports.delete(deleteIssueTarget.reportId);
      bumpDataVersion();
      await loadStorageCounts(() => false);
      pushToast({
        tone: 'info',
        title: 'Đã xóa 1 báo lỗi',
      });
    } catch (err) {
      pushToast({
        tone: 'error',
        title: 'Không thể xóa báo lỗi',
        description: err instanceof Error ? err.message : 'Lỗi IndexedDB.',
      });
    } finally {
      setDeletingIssues(false);
      setDeleteIssueTarget(null);
    }
  };

  const handleConfirmClearIssues = async () => {
    setDeletingIssues(true);
    try {
      if (issueSubjectFilter === 'all') {
        await db.issueReports.clear();
      } else {
        await db.issueReports.where('subjectId').equals(issueSubjectFilter).delete();
      }
      bumpDataVersion();
      await loadStorageCounts(() => false);
      pushToast({
        tone: 'success',
        title:
          issueSubjectFilter === 'all'
            ? 'Đã xóa toàn bộ báo lỗi đã ghi nhận'
            : `Đã xóa báo lỗi môn ${SUBJECT_REGISTRY[issueSubjectFilter].courseCode}`,
      });
    } catch (err) {
      pushToast({
        tone: 'error',
        title: 'Không thể xóa danh sách báo lỗi',
        description: err instanceof Error ? err.message : 'Lỗi IndexedDB.',
      });
    } finally {
      setDeletingIssues(false);
      setClearIssuesOpen(false);
    }
  };

  const handleConfirmResetSubject = async () => {
    if (!resetTarget) return;
    const subjectId = resetTarget;
    const meta = SUBJECT_REGISTRY[subjectId];
    setResetting(true);
    try {
      const result = await resetSubjectData(subjectId, {
        includeCustomPdfs: resetIncludePdfs,
      });
      await reloadSettings();
      bumpDataVersion();
      await Promise.all([
        refreshStorageHealth(),
        loadStorageCounts(() => false),
      ]);
      pushToast({
        tone: 'success',
        title: `Đã đặt lại tiến độ ${meta.courseCode}`,
        description: `Đã xóa ${result.deletedRecords} bản ghi. Các học phần khác hoàn toàn không bị ảnh hưởng.`,
      });
    } catch (err) {
      pushToast({
        tone: 'error',
        title: `Không thể đặt lại ${meta.courseCode}`,
        description: err instanceof Error ? err.message : 'Lỗi IndexedDB.',
      });
    } finally {
      setResetting(false);
      setResetTarget(null);
      setResetIncludePdfs(false);
    }
  };

  const totalAllRecords =
    recordCounts.it3190 + recordCounts.it3180 + recordCounts.it3120;
  const quotaPct =
    storageHealth?.usagePercent !== null && storageHealth?.usagePercent !== undefined
      ? Math.min(100, Math.max(0, storageHealth.usagePercent))
      : null;

  const filteredIssues =
    issueSubjectFilter === 'all'
      ? issueReports
      : issueReports.filter((r) => r.subjectId === issueSubjectFilter);

  const issueCountsBySubject: Record<SubjectId, number> = {
    it3190: 0,
    it3180: 0,
    it3120: 0,
  };
  for (const r of issueReports) {
    issueCountsBySubject[r.subjectId] += 1;
  }

  const summary = inspection?.summary;
  const counts = summary?.countsByTable;
  const resetMeta = resetTarget ? SUBJECT_REGISTRY[resetTarget] : null;

  return (
    <div className="page-container es-hs-page es-settings-page">
      <header className="es-page-header">
        <span className="es-hs-eyebrow">Quản lý cục bộ · IndexedDB</span>
        <h1>Cài đặt &amp; Sao lưu</h1>
        <p className="es-page-header__lead">
          Tùy chỉnh giao diện, đặt ngày thi cho từng học phần, theo dõi dung lượng trình
          duyệt và xuất/nhập bản sao lưu JSON an toàn.
        </p>
      </header>

      {/* 1. Appearance */}
      <section className="es-card" aria-labelledby="set-appearance-title">
        <div className="es-card__head">
          <div className="es-card__title-wrap">
            <Palette size={18} strokeWidth={1.9} className="es-card__icon" aria-hidden="true" />
            <div>
              <h2 id="set-appearance-title" className="es-card__title">
                Giao diện &amp; Hiển thị
              </h2>
              <p className="es-card__sub">
                Đồng bộ tức thì, lưu cục bộ trên trình duyệt này.
              </p>
            </div>
          </div>
        </div>

        <div className="es-setting-rows">
          <div className="es-setting-row">
            <div className="es-setting-row__info">
              <span className="es-setting-row__label">Chế độ màu</span>
              <span className="es-setting-row__hint">
                Bảng màu giấy Ivory Light / Ivory Dark dịu mắt cho đọc dài.
              </span>
            </div>
            <div className="es-setting-row__control">
              <ThemeToggle
                value={theme}
                onChange={(next) => {
                  void setTheme(next);
                }}
                mode="segmented"
                size="sm"
              />
            </div>
          </div>

          <div className="es-setting-row">
            <div className="es-setting-row__info">
              <span className="es-setting-row__label" id="font-size-group-label">
                Cỡ chữ cơ bản
              </span>
              <span className="es-setting-row__hint">
                Điều chỉnh tỉ lệ văn bản, câu hỏi và công thức toán học.
              </span>
            </div>
            <div
              className="es-seg-group"
              role="radiogroup"
              aria-labelledby="font-size-group-label"
            >
              {FONT_SIZE_OPTIONS.map((opt) => {
                const selected = fontSize === opt.value;
                return (
                  <button
                    key={opt.value}
                    type="button"
                    role="radio"
                    aria-checked={selected}
                    className={`es-seg-btn${selected ? ' is-active' : ''}`}
                    onClick={() => {
                      void setFontSize(opt.value);
                    }}
                  >
                    <span>{opt.label}</span>
                    <span className="es-seg-btn__meta font-mono">{opt.sample}</span>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="es-setting-row">
            <div className="es-setting-row__info">
              <label htmlFor="compact-mode-toggle" className="es-setting-row__label">
                Mật độ hiển thị gọn
              </label>
              <span className="es-setting-row__hint">
                Giảm khoảng đệm khung trang để xem được nhiều nội dung hơn trên màn hình nhỏ.
              </span>
            </div>
            <label className="es-checkbox-pill" htmlFor="compact-mode-toggle">
              <input
                id="compact-mode-toggle"
                type="checkbox"
                checked={compactMode}
                onChange={(event) => {
                  void setCompactMode(event.target.checked);
                }}
              />
              <span>{compactMode ? 'Đang bật' : 'Mặc định'}</span>
            </label>
          </div>
        </div>
      </section>

      {/* 2. Per-subject exam dates & daily target minutes */}
      <section className="es-card" aria-labelledby="set-schedule-title">
        <div className="es-card__head">
          <div className="es-card__title-wrap">
            <Calendar size={18} strokeWidth={1.9} className="es-card__icon" aria-hidden="true" />
            <div>
              <h2 id="set-schedule-title" className="es-card__title">
                Lịch thi &amp; Mục tiêu hàng ngày
              </h2>
              <p className="es-card__sub">
                Ngày thi hoàn toàn tùy chọn — dùng để tính đếm ngược và chia lộ trình ôn tập
                cho từng môn (10–720 phút/ngày).
              </p>
            </div>
          </div>
        </div>

        <div className="es-schedule-list">
          {SUBJECT_IDS.map((subjectId) => {
            const meta = SUBJECT_REGISTRY[subjectId];
            const dateVal = examDates[subjectId] ?? '';
            const countdown = formatRelativeDaysUntil(examDates[subjectId]);
            const mins = dailyMinutes[subjectId];

            return (
              <div key={subjectId} className="es-schedule-item">
                <div className="es-schedule-item__head">
                  <SubjectBadge subjectId={subjectId} variant="short" size="md" />
                  {countdown && (
                    <span
                      className={`es-countdown-chip${
                        countdown.isToday
                          ? ' es-countdown-chip--today'
                          : countdown.isPast
                            ? ' es-countdown-chip--past'
                            : ''
                      }`}
                    >
                      {countdown.label}
                    </span>
                  )}
                </div>

                <div className="es-schedule-item__controls">
                  <div className="es-field">
                    <label htmlFor={`settings-date-${subjectId}`} className="es-field__label">
                      Ngày thi {meta.courseCode}
                    </label>
                    <div className="es-field__inline">
                      <input
                        id={`settings-date-${subjectId}`}
                        type="date"
                        className="es-input"
                        value={dateVal}
                        onChange={(event) => {
                          const raw = event.target.value.trim();
                          void setExamDate(subjectId, raw.length > 0 ? raw : null);
                        }}
                      />
                      {dateVal && (
                        <button
                          type="button"
                          className="es-hs-btn es-hs-btn--ghost es-hs-btn--sm"
                          aria-label={`Xóa ngày thi ${meta.courseCode}`}
                          onClick={() => {
                            void setExamDate(subjectId, null);
                          }}
                        >
                          <X size={14} strokeWidth={2} aria-hidden="true" />
                        </button>
                      )}
                    </div>
                  </div>

                  <div className="es-field">
                    <label htmlFor={`settings-min-${subjectId}`} className="es-field__label">
                      Mục tiêu (phút/ngày)
                    </label>
                    <div className="es-field__inline es-field__inline--wrap">
                      <input
                        id={`settings-min-${subjectId}`}
                        type="number"
                        min={10}
                        max={720}
                        step={5}
                        className="es-input es-input--num font-mono"
                        value={mins}
                        onChange={(event) => {
                          const parsed = Number.parseInt(event.target.value, 10);
                          if (Number.isFinite(parsed) && parsed >= 10 && parsed <= 720) {
                            void setDailyMinutes(subjectId, parsed);
                          }
                        }}
                        onBlur={(event) => {
                          const parsed = Number.parseInt(event.target.value, 10);
                          void setDailyMinutes(
                            subjectId,
                            Number.isFinite(parsed) ? parsed : 60,
                          );
                        }}
                      />
                      <div className="es-preset-chips">
                        {MINUTE_PRESETS.map((preset) => (
                          <button
                            key={preset}
                            type="button"
                            className={`es-chip-btn${mins === preset ? ' is-active' : ''}`}
                            onClick={() => {
                              void setDailyMinutes(subjectId, preset);
                            }}
                          >
                            {preset}p
                          </button>
                        ))}
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* 3. Storage Availability & Quota */}
      <section className="es-card" aria-labelledby="set-storage-title">
        <div className="es-card__head">
          <div className="es-card__title-wrap">
            <HardDrive size={18} strokeWidth={1.9} className="es-card__icon" aria-hidden="true" />
            <div>
              <h2 id="set-storage-title" className="es-card__title">
                Tình trạng lưu trữ trình duyệt
              </h2>
              <p className="es-card__sub">
                Dữ liệu gắn với trình duyệt và tên miền (origin) hiện tại, không tự đồng bộ
                đám mây.
              </p>
            </div>
          </div>
          <button
            type="button"
            className="es-hs-btn es-hs-btn--ghost es-hs-btn--sm"
            disabled={refreshingQuota}
            onClick={() => {
              void handleRefreshStorage();
            }}
          >
            <RefreshCw size={14} strokeWidth={2} aria-hidden="true" />
            <span>{refreshingQuota ? 'Đang kiểm tra…' : 'Cập nhật'}</span>
          </button>
        </div>

        <div className="es-storage-summary">
          <div className="es-storage-badges">
            <span
              className={`es-pill ${
                storageHealth?.available === false ? 'es-pill--error' : 'es-pill--verified'
              }`}
            >
              {storageHealth?.available === false ? (
                <>
                  <AlertTriangle size={12} strokeWidth={2.2} aria-hidden="true" />
                  IndexedDB bị hạn chế
                </>
              ) : (
                <>
                  <CheckCircle2 size={12} strokeWidth={2.2} aria-hidden="true" />
                  IndexedDB sẵn sàng
                </>
              )}
            </span>
            <span className="es-pill es-pill--neutral">
              <strong className="font-mono">{totalAllRecords}</strong> bản ghi học tập
            </span>
            {storageHealth?.persisted !== null && storageHealth?.persisted !== undefined && (
              <span className="es-pill es-pill--muted">
                {storageHealth.persisted ? 'Lưu trữ bền vững (Persisted)' : 'Lưu trữ tiêu chuẩn'}
              </span>
            )}
          </div>

          {storageHealth &&
          storageHealth.usageBytes !== null &&
          storageHealth.quotaBytes !== null &&
          quotaPct !== null ? (
            <div className="es-progress-block">
              <div className="es-progress-block__head">
                <span className="es-progress-block__label">Hạn mức ước tính</span>
                <span className="es-progress-block__value font-mono">
                  {formatBytes(storageHealth.usageBytes)} /{' '}
                  {formatBytes(storageHealth.quotaBytes)} ({quotaPct.toFixed(1)}%)
                </span>
              </div>
              <div
                className={`es-progress-bar${
                  storageHealth.lowQuotaWarning ? ' es-progress-bar--warn' : ''
                }`}
                role="progressbar"
                aria-label="Tỉ lệ dung lượng lưu trữ đã dùng"
                aria-valuenow={Math.round(quotaPct)}
                aria-valuemin={0}
                aria-valuemax={100}
              >
                <div
                  className="es-progress-bar__fill"
                  style={{ width: `${Math.max(quotaPct, storageHealth.usageBytes > 0 ? 1 : 0)}%` }}
                />
              </div>
            </div>
          ) : (
            <p className="es-muted-note">
              Trình duyệt không cung cấp thông số <code>navigator.storage.estimate()</code>.
            </p>
          )}

          {storageHealth?.warningMessage && (
            <div className="es-alert es-alert--warning" role="alert">
              <AlertTriangle size={16} strokeWidth={2} aria-hidden="true" />
              <span>{storageHealth.warningMessage}</span>
            </div>
          )}
        </div>
      </section>

      {/* 4. JSON Backup Export & Import */}
      <section className="es-card" aria-labelledby="set-backup-title">
        <div className="es-card__head">
          <div className="es-card__title-wrap">
            <FileJson size={18} strokeWidth={1.9} className="es-card__icon" aria-hidden="true" />
            <div>
              <h2 id="set-backup-title" className="es-card__title">
                Sao lưu &amp; Khôi phục JSON
              </h2>
              <p className="es-card__sub">
                Xuất định dạng có phiên bản (<code>schemaVersion: 1</code>) để chuyển thiết bị
                hoặc dự phòng trước khi xóa dữ liệu trình duyệt. Không đính kèm binary PDF.
              </p>
            </div>
          </div>
        </div>

        <div className="es-backup-grid">
          {/* Export */}
          <div className="es-backup-box">
            <h3 className="es-backup-box__title">Xuất sao lưu</h3>
            <p className="es-backup-box__desc">
              Tải về tệp <code>exam-studio-backup-{formatLocalIsoDate()}.json</code> chứa tiến
              độ câu hỏi, lần thi thử, sổ lỗi sai, đánh dấu, bài học, flashcard và cài đặt.
            </p>
            <div className="es-field">
              <label htmlFor="export-scope-select" className="es-field__label">
                Phạm vi xuất
              </label>
              <select
                id="export-scope-select"
                className="es-input"
                value={exportScope}
                onChange={(event) => {
                  const val = event.target.value;
                  setExportScope(
                    val === 'it3190' || val === 'it3180' || val === 'it3120' ? val : 'all',
                  );
                }}
              >
                <option value="all">
                  Tất cả 3 học phần ({totalAllRecords} bản ghi)
                </option>
                {SUBJECT_IDS.map((id) => (
                  <option key={id} value={id}>
                    Chỉ {SUBJECT_REGISTRY[id].courseCode} — {SUBJECT_REGISTRY[id].shortName} (
                    {recordCounts[id]} bản ghi)
                  </option>
                ))}
              </select>
            </div>
            <button
              type="button"
              className="es-hs-btn es-hs-btn--primary"
              disabled={exporting}
              onClick={() => {
                void handleExportBackup();
              }}
            >
              <Download size={16} strokeWidth={2} aria-hidden="true" />
              <span>{exporting ? 'Đang xuất tệp…' : 'Tải xuống sao lưu JSON'}</span>
            </button>
          </div>

          {/* Import */}
          <div className="es-backup-box">
            <h3 className="es-backup-box__title">Nhập sao lưu</h3>
            <p className="es-backup-box__desc">
              Kiểm tra schema bằng Zod và hiển thị bản xem trước số lượng bản ghi trước khi
              thay đổi dữ liệu. <strong>Giới hạn tối đa 10 MiB</strong> mỗi tệp.
            </p>
            <div className="es-upload-row">
              <input
                ref={fileInputRef}
                id="backup-file-input"
                type="file"
                accept=".json,application/json"
                className="sr-only"
                onChange={(event) => {
                  void handleFileChange(event);
                }}
              />
              <label
                htmlFor="backup-file-input"
                className="es-hs-btn es-hs-btn--secondary es-upload-trigger"
              >
                <Upload size={16} strokeWidth={2} aria-hidden="true" />
                <span>{inspecting ? 'Đang kiểm tra tệp…' : 'Chọn tệp JSON…'}</span>
              </label>
              {selectedFileMeta && (
                <button
                  type="button"
                  className="es-hs-btn es-hs-btn--ghost es-hs-btn--sm"
                  onClick={clearImportSelection}
                >
                  Hủy chọn
                </button>
              )}
            </div>
            {selectedFileMeta && (
              <p className="es-muted-note font-mono">
                {selectedFileMeta.name} · {formatBytes(selectedFileMeta.size)}
              </p>
            )}
          </div>
        </div>

        {/* Size Gate Error */}
        {fileSizeError && (
          <div className="es-alert es-alert--error" role="alert">
            <AlertTriangle size={16} strokeWidth={2} aria-hidden="true" />
            <span>{fileSizeError}</span>
          </div>
        )}

        {/* Validation Error */}
        {inspection && !inspection.valid && (
          <div className="es-alert es-alert--error es-alert--stack" role="alert">
            <div className="es-alert__head">
              <AlertTriangle size={16} strokeWidth={2} aria-hidden="true" />
              <strong>{inspection.errorMessage ?? 'Tệp sao lưu không hợp lệ.'}</strong>
            </div>
            {inspection.errors.length > 0 && (
              <ul className="es-alert__list">
                {inspection.errors.slice(0, 8).map((err, idx) => (
                  <li key={idx} className="font-mono">
                    {err}
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}

        {/* Valid Backup Preview + Mode Selection */}
        {inspection?.valid && summary && counts && (
          <div className="es-import-preview" aria-live="polite">
            <div className="es-import-preview__head">
              <div>
                <span className="es-pill es-pill--verified">
                  <CheckCircle2 size={12} strokeWidth={2.2} aria-hidden="true" />
                  Tệp hợp lệ · v{summary.schemaVersion} (app {summary.appVersion})
                </span>
                <h3 className="es-import-preview__title">
                  Xem trước: {summary.totalRecords} bản ghi học tập
                </h3>
                <p className="es-muted-note">
                  Xuất ngày {formatDateVi(summary.exportedAt)} · Phạm vi:{' '}
                  <strong>
                    {summary.scope === 'single_subject' && summary.subjectId
                      ? `Chỉ ${summary.subjectId.toUpperCase()}`
                      : 'Tất cả 3 môn'}
                  </strong>
                </p>
              </div>
              {summary.subjectsPresent.length > 0 && (
                <div className="es-import-preview__subjects">
                  {summary.subjectsPresent.map((id) => (
                    <SubjectBadge key={id} subjectId={id} variant="code" size="sm" />
                  ))}
                </div>
              )}
            </div>

            <dl className="es-preview-counts">
              <div className="es-preview-count">
                <dt>Tiến độ câu hỏi</dt>
                <dd className="font-mono">{counts.questionProgress}</dd>
              </div>
              <div className="es-preview-count">
                <dt>Lần thi thử</dt>
                <dd className="font-mono">{counts.examAttempts}</dd>
              </div>
              <div className="es-preview-count">
                <dt>Sổ tay lỗi sai</dt>
                <dd className="font-mono">{counts.mistakes}</dd>
              </div>
              <div className="es-preview-count">
                <dt>Đánh dấu</dt>
                <dd className="font-mono">{counts.bookmarks}</dd>
              </div>
              <div className="es-preview-count">
                <dt>Tiến độ bài học</dt>
                <dd className="font-mono">{counts.lessonProgress}</dd>
              </div>
              <div className="es-preview-count">
                <dt>Flashcard</dt>
                <dd className="font-mono">{counts.flashcardProgress}</dd>
              </div>
              <div className="es-preview-count">
                <dt>Nháp / Phiên</dt>
                <dd className="font-mono">
                  {counts.questionDrafts + counts.practiceSessions}
                </dd>
              </div>
              <div className="es-preview-count">
                <dt>PDF cá nhân (meta)</dt>
                <dd className="font-mono">{counts.customPdfsMeta}</dd>
              </div>
            </dl>

            {inspection.warnings.length > 0 && (
              <div className="es-alert es-alert--warning es-alert--stack">
                <div className="es-alert__head">
                  <AlertTriangle size={15} strokeWidth={2} aria-hidden="true" />
                  <strong>Lưu ý trước khi nhập</strong>
                </div>
                <ul className="es-alert__list">
                  {inspection.warnings.map((w, idx) => (
                    <li key={idx}>{w}</li>
                  ))}
                </ul>
              </div>
            )}

            <fieldset className="es-mode-fieldset">
              <legend className="es-field__label">Chọn chế độ nhập</legend>
              <label
                className={`es-mode-option${importMode === 'merge' ? ' is-selected' : ''}`}
              >
                <input
                  type="radio"
                  name="backup-import-mode"
                  value="merge"
                  checked={importMode === 'merge'}
                  onChange={() => setImportMode('merge')}
                />
                <span>
                  <strong>Gộp thêm (merge)</strong>
                  <small>
                    Giữ dữ liệu hiện có, giữ bản ghi mới hơn theo <code>updatedAt</code> và
                    gộp ghi chú/lỗi sai.
                  </small>
                </span>
              </label>

              <label
                className={`es-mode-option es-mode-option--danger${
                  importMode === 'replace' ? ' is-selected' : ''
                }`}
              >
                <input
                  type="radio"
                  name="backup-import-mode"
                  value="replace"
                  checked={importMode === 'replace'}
                  onChange={() => setImportMode('replace')}
                />
                <span>
                  <strong>Ghi đè toàn bộ (replace)</strong>
                  <small>
                    Xóa toàn bộ {inspection.existingRecordsInScope} bản ghi hiện có trong phạm
                    vi tương ứng trước khi khôi phục. PDF cá nhân vẫn được giữ lại.
                  </small>
                </span>
              </label>
            </fieldset>

            <div className="es-import-preview__actions">
              <button
                type="button"
                className={`es-hs-btn ${
                  importMode === 'replace' ? 'es-hs-btn--danger' : 'es-hs-btn--primary'
                }`}
                onClick={() => setImportConfirmOpen(true)}
              >
                {importMode === 'replace'
                  ? 'Tiếp tục ghi đè toàn bộ…'
                  : 'Tiếp tục gộp bản sao lưu…'}
              </button>
              <button
                type="button"
                className="es-hs-btn es-hs-btn--ghost"
                onClick={clearImportSelection}
              >
                Hủy bỏ
              </button>
            </div>
          </div>
        )}
      </section>

      {/* 5. Local Custom PDFs */}
      <section className="es-card" aria-labelledby="set-pdfs-title">
        <div className="es-card__head">
          <div className="es-card__title-wrap">
            <FileText size={18} strokeWidth={1.9} className="es-card__icon" aria-hidden="true" />
            <div>
              <h2 id="set-pdfs-title" className="es-card__title">
                PDF cá nhân cục bộ
              </h2>
              <p className="es-card__sub">
                Hiện lưu <strong className="font-mono">{pdfUsage.totalCount}</strong> tệp (
                <strong className="font-mono">{formatBytes(pdfUsage.totalBytes)}</strong>).
              </p>
            </div>
          </div>
          <button
            type="button"
            className="es-hs-btn es-hs-btn--danger-outline es-hs-btn--sm"
            disabled={pdfUsage.totalCount === 0}
            onClick={() => setClearPdfsOpen(true)}
          >
            <Trash2 size={14} strokeWidth={2} aria-hidden="true" />
            <span>Xóa toàn bộ PDF cá nhân</span>
          </button>
        </div>

        <div className="es-privacy-note">
          <Lock size={14} strokeWidth={2} aria-hidden="true" />
          <span>
            Mọi tệp PDF bạn tự nạp chỉ được lưu trong <strong>IndexedDB của trình duyệt</strong>{' '}
            — tuyệt đối không tải lên Cloudflare hay bất kỳ máy chủ bên ngoài nào.
          </span>
        </div>

        <div className="es-pdf-subject-row">
          {SUBJECT_IDS.map((id) => {
            const sub = pdfUsage.bySubject[id];
            return (
              <div key={id} className="es-pdf-subject-chip">
                <SubjectBadge subjectId={id} variant="code" size="sm" />
                <span className="font-mono es-muted">
                  {sub.count} tệp · {formatBytes(sub.totalBytes)}
                </span>
                <Link to={routes.subjectLibrary(id)} className="es-inline-link">
                  Quản lý
                </Link>
              </div>
            );
          })}
        </div>
      </section>

      {/* 6. Recorded Question Issue Reports (FP-028 / NEW-010) */}
      <section className="es-card" aria-labelledby="set-issues-title">
        <div className="es-card__head">
          <div className="es-card__title-wrap">
            <Flag size={18} strokeWidth={1.9} className="es-card__icon" aria-hidden="true" />
            <div>
              <div className="es-card__title-line">
                <h2 id="set-issues-title" className="es-card__title">
                  Báo lỗi câu hỏi đã ghi nhận
                </h2>
                <span className="es-pill es-pill--neutral font-mono">
                  {issueReports.length}
                </span>
              </div>
              <p className="es-card__sub">
                Lưu cục bộ trong IndexedDB khi bạn báo lỗi sai đáp án, công thức KaTeX, hình
                ảnh hoặc số trang nguồn.
              </p>
            </div>
          </div>

          {issueReports.length > 0 && (
            <button
              type="button"
              className="es-hs-btn es-hs-btn--ghost es-hs-btn--sm"
              aria-expanded={issuesExpanded}
              aria-controls="issue-reports-list-region"
              onClick={() => setIssuesExpanded((prev) => !prev)}
            >
              {issuesExpanded ? (
                <>
                  <ChevronUp size={14} strokeWidth={2} aria-hidden="true" />
                  <span>Thu gọn danh sách</span>
                </>
              ) : (
                <>
                  <ChevronDown size={14} strokeWidth={2} aria-hidden="true" />
                  <span>Xem danh sách ({filteredIssues.length})</span>
                </>
              )}
            </button>
          )}
        </div>

        {issueReports.length === 0 ? (
          <p className="es-muted-note">
            Chưa có báo lỗi nào được ghi nhận. Khi phát hiện câu hỏi sai sót trong lúc làm
            bài, nhấn <strong>Báo lỗi câu hỏi</strong> để lưu lại và xuất báo cáo tại đây.
          </p>
        ) : (
          <>
            <div className="es-issues-toolbar">
              <div className="es-preset-chips" role="group" aria-label="Lọc báo lỗi theo môn">
                <button
                  type="button"
                  className={`es-chip-btn${issueSubjectFilter === 'all' ? ' is-active' : ''}`}
                  onClick={() => setIssueSubjectFilter('all')}
                >
                  Tất cả ({issueReports.length})
                </button>
                {SUBJECT_IDS.map((id) => (
                  <button
                    key={id}
                    type="button"
                    className={`es-chip-btn${issueSubjectFilter === id ? ' is-active' : ''}`}
                    onClick={() => setIssueSubjectFilter(id)}
                  >
                    {SUBJECT_REGISTRY[id].courseCode} ({issueCountsBySubject[id]})
                  </button>
                ))}
              </div>

              <div className="es-issues-toolbar__actions">
                <button
                  type="button"
                  className="es-hs-btn es-hs-btn--secondary es-hs-btn--sm"
                  disabled={filteredIssues.length === 0}
                  onClick={() => {
                    void handleCopyIssuesMarkdown(filteredIssues);
                  }}
                >
                  <Copy size={13} strokeWidth={2} aria-hidden="true" />
                  <span>Sao chép Markdown</span>
                </button>
                <button
                  type="button"
                  className="es-hs-btn es-hs-btn--secondary es-hs-btn--sm"
                  disabled={filteredIssues.length === 0}
                  onClick={() => {
                    void handleExportIssuesJson(filteredIssues);
                  }}
                >
                  <Download size={13} strokeWidth={2} aria-hidden="true" />
                  <span>Xuất JSON</span>
                </button>
                <button
                  type="button"
                  className="es-hs-btn es-hs-btn--danger-outline es-hs-btn--sm"
                  disabled={filteredIssues.length === 0}
                  onClick={() => setClearIssuesOpen(true)}
                >
                  <Trash2 size={13} strokeWidth={2} aria-hidden="true" />
                  <span>Xóa tất cả</span>
                </button>
              </div>
            </div>

            {issuesExpanded && (
              <div id="issue-reports-list-region" className="es-issue-list">
                {filteredIssues.length === 0 ? (
                  <p className="es-muted-note">
                    Không có báo lỗi nào cho bộ lọc môn học đã chọn.
                  </p>
                ) : (
                  filteredIssues.map((report) => (
                    <article key={report.reportId} className="es-issue-item">
                      <div className="es-issue-item__head">
                        <div className="es-issue-item__tags">
                          <SubjectBadge
                            subjectId={report.subjectId}
                            variant="code"
                            size="sm"
                          />
                          <span className="es-pill es-pill--neutral">
                            {ISSUE_CATEGORY_LABELS[report.category]}
                          </span>
                          <span
                            className={`es-pill ${
                              report.status === 'exported'
                                ? 'es-pill--verified'
                                : 'es-pill--muted'
                            }`}
                          >
                            {ISSUE_STATUS_LABELS[report.status]}
                          </span>
                          <span className="es-muted-note font-mono">
                            {formatDateVi(new Date(report.createdAt))}
                          </span>
                        </div>
                        <div className="es-issue-item__actions">
                          <button
                            type="button"
                            className="es-hs-btn es-hs-btn--ghost es-hs-btn--xs"
                            title="Sao chép báo lỗi dạng Markdown"
                            onClick={() => {
                              void handleCopyIssuesMarkdown([report]);
                            }}
                          >
                            <Copy size={12} strokeWidth={2} aria-hidden="true" />
                            <span>MD</span>
                          </button>
                          <button
                            type="button"
                            className="es-hs-btn es-hs-btn--danger-outline es-hs-btn--xs"
                            aria-label={`Xóa báo lỗi ${report.questionId ?? report.reportId}`}
                            onClick={() => setDeleteIssueTarget(report)}
                          >
                            <Trash2 size={12} strokeWidth={2} aria-hidden="true" />
                            <span>Xóa mục</span>
                          </button>
                        </div>
                      </div>

                      <div className="es-issue-item__refs">
                        {report.questionId && (
                          <Link
                            to={routes.subjectPractice(report.subjectId, {
                              question: report.questionId,
                            })}
                            className="es-inline-link font-mono"
                          >
                            {report.questionId}
                          </Link>
                        )}
                        {report.lessonId && (
                          <Link
                            to={routes.subjectLesson(report.subjectId, report.lessonId)}
                            className="es-inline-link font-mono"
                          >
                            {report.lessonId}
                          </Link>
                        )}
                        {report.materialId && (
                          <Link
                            to={routes.subjectMaterial(report.subjectId, report.materialId)}
                            className="es-inline-link font-mono"
                          >
                            {report.materialId}
                          </Link>
                        )}
                      </div>

                      <p className="es-issue-item__desc prose-safe">{report.description}</p>
                      {report.suggestedFix && report.suggestedFix.trim().length > 0 && (
                        <p className="es-issue-item__fix prose-safe">
                          <strong>Đề xuất sửa:</strong> {report.suggestedFix.trim()}
                        </p>
                      )}
                    </article>
                  ))
                )}
              </div>
            )}
          </>
        )}
      </section>

      {/* 7. Per-Subject Isolated Reset */}
      <section className="es-card es-card--danger" aria-labelledby="set-reset-title">
        <div className="es-card__head">
          <div className="es-card__title-wrap">
            <RotateCcw
              size={18}
              strokeWidth={1.9}
              className="es-card__icon es-card__icon--danger"
              aria-hidden="true"
            />
            <div>
              <h2 id="set-reset-title" className="es-card__title">
                Đặt lại tiến độ theo từng học phần
              </h2>
              <p className="es-card__sub">
                Chỉ xóa dữ liệu của đúng học phần bạn chọn; hai học phần còn lại được giữ
                nguyên tuyệt đối. Nên xuất sao lưu JSON trước khi thực hiện.
              </p>
            </div>
          </div>
        </div>

        <div className="es-reset-list">
          {SUBJECT_IDS.map((subjectId) => {
            const meta = SUBJECT_REGISTRY[subjectId];
            const count = recordCounts[subjectId];
            const pdfCount = pdfUsage.bySubject[subjectId].count;
            const hasAnything = count > 0 || pdfCount > 0 || examDates[subjectId] !== null;

            return (
              <div key={subjectId} className="es-reset-row">
                <div className="es-reset-row__info">
                  <SubjectBadge subjectId={subjectId} variant="full" size="sm" />
                  <span className="es-muted-note">
                    <strong className="font-mono">{count}</strong> bản ghi học tập
                    {pdfCount > 0 ? ` · ${pdfCount} PDF cá nhân` : ''}
                  </span>
                </div>
                <button
                  type="button"
                  className="es-hs-btn es-hs-btn--danger-outline es-hs-btn--sm"
                  disabled={!hasAnything}
                  onClick={() => {
                    setResetIncludePdfs(false);
                    setResetTarget(subjectId);
                  }}
                >
                  <Trash2 size={14} strokeWidth={2} aria-hidden="true" />
                  <span>Đặt lại {meta.courseCode}</span>
                </button>
              </div>
            );
          })}
        </div>
      </section>

      {/* Mandatory Confirm Modal for Backup Import (REG-014) */}
      <ConfirmModal
        open={importConfirmOpen && Boolean(summary)}
        tone={importMode === 'replace' ? 'danger' : 'default'}
        initialFocus={importMode === 'replace' ? 'cancel' : 'confirm'}
        loading={importing}
        title={
          importMode === 'replace'
            ? 'Xác nhận ghi đè toàn bộ tiến độ hiện tại?'
            : 'Xác nhận gộp bản sao lưu JSON?'
        }
        description={
          importMode === 'replace'
            ? `Thao tác này sẽ xóa ${inspection?.existingRecordsInScope ?? 0} bản ghi hiện có${
                summary?.scope === 'single_subject' && summary.subjectId
                  ? ` của môn ${summary.subjectId.toUpperCase()}`
                  : ' trên cả 3 học phần'
              } và thay thế bằng ${summary?.totalRecords ?? 0} bản ghi từ tệp sao lưu. Hành động không thể hoàn tác.`
            : `Hệ thống sẽ gộp ${summary?.totalRecords ?? 0} bản ghi vào dữ liệu hiện có, ưu tiên bản ghi mới hơn theo updatedAt.`
        }
        confirmLabel={
          importMode === 'replace' ? 'Ghi đè dữ liệu' : 'Xác nhận gộp dữ liệu'
        }
        cancelLabel="Hủy"
        onConfirm={() => {
          void handleConfirmImport();
        }}
        onCancel={() => {
          if (!importing) setImportConfirmOpen(false);
        }}
      />

      {/* Confirm Modal for Clearing All Custom PDFs */}
      <ConfirmModal
        open={clearPdfsOpen}
        tone="danger"
        initialFocus="cancel"
        loading={clearingPdfs}
        title="Xóa toàn bộ PDF cá nhân đã lưu?"
        description={`Bạn sắp xóa ${pdfUsage.totalCount} tệp PDF (${formatBytes(pdfUsage.totalBytes)}) và dấu trang đọc tương ứng khỏi IndexedDB. Tiến độ câu hỏi, bài học và thi thử sẽ KHÔNG bị xóa.`}
        confirmLabel="Xóa toàn bộ PDF"
        cancelLabel="Giữ lại"
        onConfirm={() => {
          void handleClearAllCustomPdfs();
        }}
        onCancel={() => {
          if (!clearingPdfs) setClearPdfsOpen(false);
        }}
      />

      {/* Confirm Modal for Deleting a Single Issue Report */}
      <ConfirmModal
        open={deleteIssueTarget !== null}
        tone="danger"
        initialFocus="cancel"
        loading={deletingIssues}
        title="Xóa báo lỗi này?"
        description={
          deleteIssueTarget
            ? `Bạn sắp xóa báo lỗi "${ISSUE_CATEGORY_LABELS[deleteIssueTarget.category]}" (${deleteIssueTarget.questionId ?? deleteIssueTarget.reportId}) khỏi IndexedDB.`
            : undefined
        }
        confirmLabel="Xóa mục"
        cancelLabel="Giữ lại"
        onConfirm={() => {
          void handleConfirmDeleteIssue();
        }}
        onCancel={() => {
          if (!deletingIssues) setDeleteIssueTarget(null);
        }}
      />

      {/* Confirm Modal for Clearing Issue Reports */}
      <ConfirmModal
        open={clearIssuesOpen}
        tone="danger"
        initialFocus="cancel"
        loading={deletingIssues}
        title={
          issueSubjectFilter === 'all'
            ? 'Xóa toàn bộ báo lỗi đã ghi nhận?'
            : `Xóa báo lỗi môn ${SUBJECT_REGISTRY[issueSubjectFilter].courseCode}?`
        }
        description={`Thao tác này sẽ xóa ${filteredIssues.length} báo lỗi khỏi trình duyệt. Nên nhấn "Sao chép Markdown" hoặc "Xuất JSON" trước khi xóa.`}
        confirmLabel="Xóa tất cả"
        cancelLabel="Hủy"
        onConfirm={() => {
          void handleConfirmClearIssues();
        }}
        onCancel={() => {
          if (!deletingIssues) setClearIssuesOpen(false);
        }}
      />

      {/* Confirm Modal for Single-Subject Reset */}
      <ConfirmModal
        open={resetTarget !== null && resetMeta !== null}
        tone="danger"
        initialFocus="cancel"
        loading={resetting}
        title={resetMeta ? `Đặt lại tiến độ ${resetMeta.courseCode}?` : 'Đặt lại tiến độ?'}
        description={
          resetMeta && resetTarget
            ? `Toàn bộ ${recordCounts[resetTarget]} bản ghi (câu hỏi đã làm, nháp, phiên luyện tập, lần thi thử, sổ lỗi sai, đánh dấu, tiến độ bài học, flashcard, lộ trình và ngày thi) của ${resetMeta.courseCode} — ${resetMeta.nameVi} sẽ bị xóa vĩnh viễn. Hai môn còn lại được giữ nguyên.`
            : undefined
        }
        requireConfirmText={resetMeta?.courseCode}
        requireConfirmHint={
          resetMeta ? `Nhập chính xác "${resetMeta.courseCode}" để xác nhận` : undefined
        }
        confirmLabel={resetMeta ? `Xóa dữ liệu ${resetMeta.courseCode}` : 'Xác nhận xóa'}
        cancelLabel="Hủy"
        onConfirm={() => {
          void handleConfirmResetSubject();
        }}
        onCancel={() => {
          if (!resetting) {
            setResetTarget(null);
            setResetIncludePdfs(false);
          }
        }}
      >
        {resetTarget && pdfUsage.bySubject[resetTarget].count > 0 && (
          <label className="es-modal-checkbox">
            <input
              type="checkbox"
              checked={resetIncludePdfs}
              onChange={(event) => setResetIncludePdfs(event.target.checked)}
            />
            <span>
              Xóa kèm{' '}
              <strong>
                {pdfUsage.bySubject[resetTarget].count} PDF cá nhân (
                {formatBytes(pdfUsage.bySubject[resetTarget].totalBytes)})
              </strong>{' '}
              của môn {SUBJECT_REGISTRY[resetTarget].courseCode}
            </span>
          </label>
        )}
      </ConfirmModal>
    </div>
  );
}
