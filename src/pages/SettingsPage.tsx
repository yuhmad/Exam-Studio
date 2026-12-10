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
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Copy,
  Download,
  RefreshCw,
  Trash2,
  Upload,
  X,
} from 'lucide-react';
import { createSubjectRecord, isSubjectId } from '@shared/subjects';
import { useApp } from '@/app/AppContext';
import { SUBJECT_IDS, routes } from '@/app/routes';
import { ConfirmModal } from '@/components/ConfirmModal';
import { ThemeToggle } from '@/components/ThemeToggle';
import { AccountSettingsSection } from '@/features/account';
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
  STUDY_MINUTES_MAX,
  STUDY_MINUTES_MIN,
  STUDY_MINUTES_PRESETS,
} from '@/core/utils/studentText';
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
  resetAllData,
  resetSubjectData,
} from '@/storage/db';
import './home-settings.css';

/** Hard 10 MB upper bound verified before parsing user-selected backup files. */
export const MAX_BACKUP_FILE_BYTES = 10 * 1024 * 1024;

const RESET_ALL_CONFIRM_TEXT = 'XOA TAT CA';

const FONT_SIZE_OPTIONS: ReadonlyArray<{
  readonly value: FontSizePreference;
  readonly label: string;
}> = [
  { value: 'sm', label: 'Nhỏ' },
  { value: 'md', label: 'Vừa' },
  { value: 'lg', label: 'Lớn' },
];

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
  exported: 'Đã tải xuống',
  resolved: 'Đã xử lý',
};

function humanizeSystemText(raw: string): string {
  return raw
    .replace(/không phải JSON/gi, 'không đúng định dạng')
    .replace(/IndexedDB/gi, 'bộ nhớ trình duyệt')
    .replace(/tên miền\s*\(origin\)/gi, 'địa chỉ trang web')
    .replace(/\borigin\b/gi, 'trang web')
    .replace(/Cloudflare/gi, 'máy chủ bên ngoài')
    .replace(/JSON\s*schema/gi, 'cấu trúc tệp')
    .replace(/\bZod\b/g, 'định dạng')
    .replace(/\bschemaVersion\b/g, 'phiên bản tệp')
    .replace(/\bupdatedAt\b/g, 'thời điểm cập nhật')
    .replace(/\bMiB\b/g, 'MB')
    .replace(/\bKiB\b/g, 'KB')
    .replace(/\bGiB\b/g, 'GB')
    .replace(/binary\s+PDF/gi, 'tệp PDF')
    .replace(/\bmetadata\b/gi, 'thông tin tệp')
    .replace(/\blocalStorage\b/g, 'bộ nhớ trình duyệt')
    .replace(/\bKaTeX\b/gi, 'công thức')
    .replace(/\bPDF\.js\b/gi, 'trình đọc PDF')
    .replace(/\bOCR\b/g, 'nhận dạng chữ');
}

function formatPdfMb(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return '0 MB';
  const mb = bytes / (1024 * 1024);
  if (mb < 0.1) return '< 0.1 MB';
  return `${mb >= 100 ? Math.round(mb) : mb.toFixed(1).replace(/\.0$/, '')} MB`;
}

function formatLocalIsoDate(date = new Date()): string {
  const yyyy = date.getFullYear();
  const mm = String(date.getMonth() + 1).padStart(2, '0');
  const dd = String(date.getDate()).padStart(2, '0');
  return `${yyyy}-${mm}-${dd}`;
}

function formatIssueReportsText(reports: readonly IssueReportRecord[]): string {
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
      // Fallback below when clipboard access is blocked.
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

interface PdfUsageState {
  readonly totalCount: number;
  readonly totalBytes: number;
  readonly bySubject: Readonly<Record<SubjectId, { count: number; totalBytes: number }>>;
}

const EMPTY_PDF_USAGE: PdfUsageState = {
  totalCount: 0,
  totalBytes: 0,
  bySubject: createSubjectRecord(() => ({ count: 0, totalBytes: 0 })),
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
  const mountedRef = useRef(true);
  const inspectSeqRef = useRef(0);

  const [minuteDrafts, setMinuteDrafts] = useState<Partial<Record<SubjectId, string>>>({});
  const [recordCounts, setRecordCounts] = useState<Record<SubjectId, number>>(() =>
    createSubjectRecord(() => 0),
  );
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

  // Custom PDFs modal
  const [clearPdfsOpen, setClearPdfsOpen] = useState(false);
  const [clearingPdfs, setClearingPdfs] = useState(false);

  // Issue reports
  const [issueReports, setIssueReports] = useState<IssueReportRecord[]>([]);
  const [issueSubjectFilter, setIssueSubjectFilter] = useState<'all' | SubjectId>('all');
  const [issuesExpanded, setIssuesExpanded] = useState(false);
  const [deleteIssueTarget, setDeleteIssueTarget] = useState<IssueReportRecord | null>(null);
  const [clearIssuesOpen, setClearIssuesOpen] = useState(false);
  const [deletingIssues, setDeletingIssues] = useState(false);

  // Safe reset modals
  const [resetTarget, setResetTarget] = useState<SubjectId | null>(null);
  const [resetIncludePdfs, setResetIncludePdfs] = useState(false);
  const [resetAllOpen, setResetAllOpen] = useState(false);
  const [resetAllIncludePdfs, setResetAllIncludePdfs] = useState(false);
  const [resetting, setResetting] = useState(false);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  useEffect(() => {
    setMinuteDrafts({});
  }, [dataVersion]);

  const loadStorageCounts = useCallback(async (isCancelled: () => boolean) => {
    try {
      const [subjectCounts, pAll, subjectPdfUsages, reports] = await Promise.all([
        Promise.all(SUBJECT_IDS.map((sid) => countTotalLearningRecords(sid))),
        getCustomPdfUsage(),
        Promise.all(SUBJECT_IDS.map((sid) => getCustomPdfUsage(sid))),
        db.issueReports.toArray(),
      ]);
      if (isCancelled()) return;
      const nextCounts = createSubjectRecord(() => 0);
      const nextBySubject = createSubjectRecord(() => ({ count: 0, totalBytes: 0 }));
      SUBJECT_IDS.forEach((sid, idx) => {
        nextCounts[sid] = subjectCounts[idx] ?? 0;
        nextBySubject[sid] = subjectPdfUsages[idx] ?? { count: 0, totalBytes: 0 };
      });
      setRecordCounts(nextCounts);
      setPdfUsage({
        totalCount: pAll.count,
        totalBytes: pAll.totalBytes,
        bySubject: nextBySubject,
      });
      setIssueReports(reports.sort((a, b) => b.createdAt - a.createdAt));
    } catch {
      if (isCancelled()) return;
      setRecordCounts(createSubjectRecord(() => 0));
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
        loadStorageCounts(() => !mountedRef.current),
      ]);
    } finally {
      if (mountedRef.current) setRefreshingQuota(false);
    }
  };

  const handleMinuteChange = (subjectId: SubjectId, raw: string) => {
    setMinuteDrafts((prev) => ({ ...prev, [subjectId]: raw }));
    const parsed = Number.parseInt(raw, 10);
    if (
      Number.isFinite(parsed) &&
      parsed >= STUDY_MINUTES_MIN &&
      parsed <= STUDY_MINUTES_MAX
    ) {
      void setDailyMinutes(subjectId, parsed);
    }
  };

  const handleMinuteBlur = (subjectId: SubjectId, raw: string) => {
    const parsed = Number.parseInt(raw, 10);
    const next = Number.isFinite(parsed)
      ? Math.min(STUDY_MINUTES_MAX, Math.max(STUDY_MINUTES_MIN, parsed))
      : 60;
    setMinuteDrafts((prev) => {
      const copy = { ...prev };
      delete copy[subjectId];
      return copy;
    });
    void setDailyMinutes(subjectId, next);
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
        title: 'Đã tải xuống tệp sao lưu',
        description: `${filename} (${formatBytes(blob.size)})`,
      });
    } catch (err) {
      pushToast({
        tone: 'error',
        title: 'Không thể tạo tệp sao lưu',
        description:
          err instanceof Error
            ? humanizeSystemText(err.message)
            : 'Không thể đọc dữ liệu trên trình duyệt.',
      });
    } finally {
      if (mountedRef.current) setExporting(false);
    }
  };

  const clearImportSelection = () => {
    inspectSeqRef.current += 1;
    setSelectedFileMeta(null);
    setFileSizeError(null);
    setInspection(null);
    setInspecting(false);
    setImportConfirmOpen(false);
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  const handleFileChange = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;

    const seq = ++inspectSeqRef.current;
    setFileSizeError(null);
    setInspection(null);
    setSelectedFileMeta({ name: file.name, size: file.size });

    if (file.size > MAX_BACKUP_FILE_BYTES) {
      setFileSizeError(
        `Tệp "${file.name}" nặng ${formatBytes(file.size)}, vượt giới hạn tối đa 10 MB nên không thể mở.`,
      );
      pushToast({
        tone: 'error',
        title: 'Tệp sao lưu quá lớn',
        description: 'Vui lòng chọn tệp sao lưu từ Exam Studio tối đa 10 MB.',
      });
      return;
    }

    setInspecting(true);
    try {
      const rawText = await file.text();
      if (seq !== inspectSeqRef.current || !mountedRef.current) return;

      const utf8Bytes = new TextEncoder().encode(rawText).byteLength;
      if (utf8Bytes > MAX_BACKUP_FILE_BYTES) {
        setFileSizeError(
          `Nội dung tệp (${formatBytes(utf8Bytes)}) vượt giới hạn tối đa 10 MB.`,
        );
        return;
      }

      const result = await inspectBackupFile(rawText);
      if (seq !== inspectSeqRef.current || !mountedRef.current) return;

      setInspection(result);
      if (result.valid) {
        setImportMode(result.existingRecordsInScope > 0 ? 'merge' : 'replace');
      }
    } catch (err) {
      if (seq !== inspectSeqRef.current || !mountedRef.current) return;
      setFileSizeError(
        err instanceof Error
          ? humanizeSystemText(err.message)
          : 'Không thể đọc tệp sao lưu đã chọn.',
      );
    } finally {
      if (seq === inspectSeqRef.current && mountedRef.current) {
        setInspecting(false);
      }
    }
  };

  const handleConfirmImport = async () => {
    if (!inspection?.valid || !inspection.payload) return;
    setImporting(true);
    try {
      const result = await importBackup(inspection.payload, importMode);
      await reloadSettings();
      bumpDataVersion();
      await Promise.all([
        refreshStorageHealth(),
        loadStorageCounts(() => !mountedRef.current),
      ]);

      const modeLabel =
        importMode === 'replace' ? 'thay thế toàn bộ' : 'gộp với dữ liệu hiện tại';
      const missingNote =
        result.missingCustomPdfs.length > 0
          ? ` (${result.missingCustomPdfs.length} tệp PDF cá nhân cần thêm lại trong Học liệu).`
          : '';

      pushToast({
        tone: 'success',
        title: `Đã khôi phục dữ liệu (${modeLabel})`,
        description: `Đã cập nhật ${result.importedRecords} mục học tập${missingNote}`,
      });
      if (mountedRef.current) clearImportSelection();
    } catch (err) {
      pushToast({
        tone: 'error',
        title: 'Khôi phục thất bại',
        description:
          err instanceof Error
            ? humanizeSystemText(err.message)
            : 'Dữ liệu hiện tại không bị thay đổi.',
      });
    } finally {
      if (mountedRef.current) {
        setImporting(false);
        setImportConfirmOpen(false);
      }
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
        loadStorageCounts(() => !mountedRef.current),
      ]);
      pushToast({
        tone: 'success',
        title: 'Đã xóa toàn bộ PDF cá nhân',
        description: 'Tiến độ câu hỏi, bài học và thi thử vẫn được giữ nguyên.',
      });
    } catch (err) {
      pushToast({
        tone: 'error',
        title: 'Không thể xóa tệp PDF cá nhân',
        description:
          err instanceof Error
            ? humanizeSystemText(err.message)
            : 'Không thể cập nhật dữ liệu trên trình duyệt.',
      });
    } finally {
      if (mountedRef.current) {
        setClearingPdfs(false);
        setClearPdfsOpen(false);
      }
    }
  };

  const handleCopyIssues = async (targetReports: readonly IssueReportRecord[]) => {
    if (targetReports.length === 0) return;
    const text = formatIssueReportsText(targetReports);
    const copied = await copyTextSafe(text);
    if (copied) {
      pushToast({
        tone: 'success',
        title: `Đã sao chép ${targetReports.length} báo lỗi`,
        description: 'Bạn có thể dán vào tin nhắn hoặc ghi chú để gửi góp ý.',
      });
    } else {
      pushToast({
        tone: 'warning',
        title: 'Không thể sao chép tự động',
        description: 'Hãy dùng nút Tải xuống tệp để lưu danh sách báo lỗi.',
      });
    }
  };

  const handleExportIssues = async (targetReports: readonly IssueReportRecord[]) => {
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
        await loadStorageCounts(() => !mountedRef.current);
      }

      pushToast({
        tone: 'success',
        title: 'Đã tải xuống danh sách báo lỗi',
        description: `${filename} (${targetReports.length} mục)`,
      });
    } catch (err) {
      pushToast({
        tone: 'error',
        title: 'Không thể tải xuống báo lỗi',
        description:
          err instanceof Error
            ? humanizeSystemText(err.message)
            : 'Không thể đọc dữ liệu trên trình duyệt.',
      });
    }
  };

  const handleConfirmDeleteIssue = async () => {
    if (!deleteIssueTarget) return;
    setDeletingIssues(true);
    try {
      await db.issueReports.delete(deleteIssueTarget.reportId);
      bumpDataVersion();
      await loadStorageCounts(() => !mountedRef.current);
      pushToast({
        tone: 'info',
        title: 'Đã xóa 1 báo lỗi',
      });
    } catch (err) {
      pushToast({
        tone: 'error',
        title: 'Không thể xóa báo lỗi',
        description:
          err instanceof Error
            ? humanizeSystemText(err.message)
            : 'Không thể cập nhật dữ liệu trên trình duyệt.',
      });
    } finally {
      if (mountedRef.current) {
        setDeletingIssues(false);
        setDeleteIssueTarget(null);
      }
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
      await loadStorageCounts(() => !mountedRef.current);
      pushToast({
        tone: 'success',
        title:
          issueSubjectFilter === 'all'
            ? 'Đã xóa toàn bộ báo lỗi'
            : `Đã xóa báo lỗi môn ${SUBJECT_REGISTRY[issueSubjectFilter].courseCode}`,
      });
    } catch (err) {
      pushToast({
        tone: 'error',
        title: 'Không thể xóa danh sách báo lỗi',
        description:
          err instanceof Error
            ? humanizeSystemText(err.message)
            : 'Không thể cập nhật dữ liệu trên trình duyệt.',
      });
    } finally {
      if (mountedRef.current) {
        setDeletingIssues(false);
        setClearIssuesOpen(false);
      }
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
        loadStorageCounts(() => !mountedRef.current),
      ]);
      pushToast({
        tone: 'success',
        title: `Đã đặt lại môn ${meta.courseCode}`,
        description: `Đã xóa ${result.deletedRecords} mục dữ liệu. Hai môn còn lại không bị ảnh hưởng.`,
      });
    } catch (err) {
      pushToast({
        tone: 'error',
        title: `Không thể đặt lại ${meta.courseCode}`,
        description:
          err instanceof Error
            ? humanizeSystemText(err.message)
            : 'Không thể cập nhật dữ liệu trên trình duyệt.',
      });
    } finally {
      if (mountedRef.current) {
        setResetting(false);
        setResetTarget(null);
        setResetIncludePdfs(false);
      }
    }
  };

  const handleConfirmResetAll = async () => {
    setResetting(true);
    try {
      await resetAllData({ includeCustomPdfs: resetAllIncludePdfs });
      await reloadSettings();
      bumpDataVersion();
      await Promise.all([
        refreshStorageHealth(),
        loadStorageCounts(() => !mountedRef.current),
      ]);
      pushToast({
        tone: 'success',
        title: 'Đã đặt lại toàn bộ dữ liệu',
        description: resetAllIncludePdfs
          ? 'Tất cả tiến độ, cài đặt và tệp PDF cá nhân đã được xóa.'
          : 'Tất cả tiến độ và cài đặt đã trở về mặc định.',
      });
    } catch (err) {
      pushToast({
        tone: 'error',
        title: 'Không thể đặt lại toàn bộ dữ liệu',
        description:
          err instanceof Error
            ? humanizeSystemText(err.message)
            : 'Không thể cập nhật dữ liệu trên trình duyệt.',
      });
    } finally {
      if (mountedRef.current) {
        setResetting(false);
        setResetAllOpen(false);
        setResetAllIncludePdfs(false);
      }
    }
  };

  const totalAllRecords = SUBJECT_IDS.reduce((sum, id) => sum + recordCounts[id], 0);
  const hasAnyExamDate = SUBJECT_IDS.some((id) => examDates[id] !== null);
  const hasAnyData =
    totalAllRecords > 0 ||
    pdfUsage.totalCount > 0 ||
    issueReports.length > 0 ||
    hasAnyExamDate;

  const quotaPct =
    storageHealth?.usagePercent !== null && storageHealth?.usagePercent !== undefined
      ? Math.min(100, Math.max(0, storageHealth.usagePercent))
      : null;

  const filteredIssues =
    issueSubjectFilter === 'all'
      ? issueReports
      : issueReports.filter((r) => r.subjectId === issueSubjectFilter);

  const issueCountsBySubject: Record<SubjectId, number> = createSubjectRecord(() => 0);
  for (const r of issueReports) {
    issueCountsBySubject[r.subjectId] += 1;
  }

  const summary = inspection?.summary;
  const counts = summary?.countsByTable;
  const resetMeta = resetTarget ? SUBJECT_REGISTRY[resetTarget] : null;
  const friendlyStorageWarning = storageHealth?.warningMessage
    ? humanizeSystemText(storageHealth.warningMessage)
    : null;

  return (
    <div className="es-doc-page">
      <header className="es-doc-header">
        <h1>Cài đặt</h1>
        <p className="es-doc-lead">
          Tùy chỉnh giao diện, lịch thi và quản lý dữ liệu ôn tập trên thiết bị này.
        </p>
      </header>

      {/* 0. Account, Cloud Sync & Privacy */}
      <AccountSettingsSection />

      {/* 1. Appearance */}
      <section className="es-doc-section" aria-labelledby="set-appearance-title">
        <div className="es-doc-section__head">
          <div className="es-doc-section__heading">
            <h2 id="set-appearance-title" className="es-doc-section__title">
              Giao diện
            </h2>
          </div>
        </div>

        <div className="es-setting-list">
          <div className="es-setting-row">
            <div className="es-setting-row__info">
              <span className="es-setting-row__label">Chế độ màu</span>
              <span className="es-setting-row__hint">
                Chọn nền sáng, nền tối hoặc tự động theo thiết bị.
              </span>
            </div>
            <div className="es-setting-row__control">
              <ThemeToggle
                value={theme}
                onChange={(next) => {
                  void setTheme(next);
                }}
                mode="segmented"
                includeSystem={true}
              />
            </div>
          </div>

          <div className="es-setting-row">
            <div className="es-setting-row__info">
              <span className="es-setting-row__label" id="font-size-group-label">
                Cỡ chữ
              </span>
              <span className="es-setting-row__hint">
                Áp dụng cho bài học, câu hỏi và công thức.
              </span>
            </div>
            <div className="es-setting-row__control">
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
                      {opt.label}
                    </button>
                  );
                })}
              </div>
            </div>
          </div>

          <div className="es-setting-row">
            <div className="es-setting-row__info">
              <label htmlFor="compact-mode-toggle" className="es-setting-row__label">
                Bố cục gọn
              </label>
              <span className="es-setting-row__hint">
                Giảm khoảng trống giữa các khối để xem được nhiều nội dung hơn.
              </span>
            </div>
            <div className="es-setting-row__control">
              <label className="es-switch" htmlFor="compact-mode-toggle">
                <input
                  id="compact-mode-toggle"
                  type="checkbox"
                  className="es-switch__input"
                  checked={compactMode}
                  onChange={(event) => {
                    void setCompactMode(event.target.checked);
                  }}
                />
                <span className="es-switch__track" aria-hidden="true" />
                <span className="es-switch__state">{compactMode ? 'Bật' : 'Tắt'}</span>
              </label>
            </div>
          </div>
        </div>
      </section>

      {/* 2. Exam dates & daily study target */}
      <section className="es-doc-section" aria-labelledby="set-schedule-title">
        <div className="es-doc-section__head">
          <div className="es-doc-section__heading">
            <h2 id="set-schedule-title" className="es-doc-section__title">
              Lịch thi &amp; mục tiêu học mỗi ngày
            </h2>
            <p className="es-doc-section__desc">
              Dùng để đếm ngược ngày thi và chia lộ trình ôn tập cho từng môn (
              {STUDY_MINUTES_MIN}–{STUDY_MINUTES_MAX} phút/ngày).
            </p>
          </div>
        </div>

        <div className="es-schedule-list">
          {SUBJECT_IDS.map((subjectId) => {
            const meta = SUBJECT_REGISTRY[subjectId];
            const dateVal = examDates[subjectId] ?? '';
            const countdown = formatRelativeDaysUntil(examDates[subjectId]);
            const mins = dailyMinutes[subjectId];
            const inputValue = minuteDrafts[subjectId] ?? String(mins);

            return (
              <div key={subjectId} className="es-schedule-item">
                <div className="es-schedule-item__head">
                  <div className="es-subj-label">
                    <span
                      className={`es-subj-dot es-subj-dot--${subjectId}`}
                      aria-hidden="true"
                    />
                    <span className="es-subj-code">{meta.courseCode}</span>
                    <span className="es-subj-name">{meta.nameVi}</span>
                  </div>
                  {countdown && (
                    <span
                      className={`es-countdown-text${
                        countdown.isToday
                          ? ' es-countdown-text--today'
                          : countdown.isPast
                            ? ' es-countdown-text--past'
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
                      Ngày thi <span className="sr-only">{meta.courseCode}</span>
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
                          className="es-hs-btn es-hs-btn--ghost es-hs-btn--icon"
                          aria-label={`Xóa ngày thi ${meta.courseCode}`}
                          onClick={() => {
                            void setExamDate(subjectId, null);
                          }}
                        >
                          <X size={15} strokeWidth={2} aria-hidden="true" />
                        </button>
                      )}
                    </div>
                  </div>

                  <div className="es-field">
                    <label htmlFor={`settings-min-${subjectId}`} className="es-field__label">
                      Mục tiêu (phút/ngày) <span className="sr-only">{meta.courseCode}</span>
                    </label>
                    <div className="es-field__inline es-field__inline--wrap">
                      <input
                        id={`settings-min-${subjectId}`}
                        type="number"
                        min={STUDY_MINUTES_MIN}
                        max={STUDY_MINUTES_MAX}
                        step={5}
                        className="es-input es-input--num"
                        value={inputValue}
                        onChange={(event) => {
                          handleMinuteChange(subjectId, event.target.value);
                        }}
                        onBlur={(event) => {
                          handleMinuteBlur(subjectId, event.target.value);
                        }}
                      />
                      <div
                        className="es-preset-chips"
                        role="group"
                        aria-label={`Mức gợi ý phút mỗi ngày cho ${meta.courseCode}`}
                      >
                        {STUDY_MINUTES_PRESETS.map((preset) => (
                          <button
                            key={preset}
                            type="button"
                            aria-pressed={mins === preset}
                            className={`es-chip-btn${mins === preset ? ' is-active' : ''}`}
                            onClick={() => {
                              setMinuteDrafts((prev) => {
                                const copy = { ...prev };
                                delete copy[subjectId];
                                return copy;
                              });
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

      {/* 3. Backup & restore */}
      <section className="es-doc-section" aria-labelledby="set-backup-title">
        <div className="es-doc-section__head">
          <div className="es-doc-section__heading">
            <h2 id="set-backup-title" className="es-doc-section__title">
              Sao lưu &amp; khôi phục dữ liệu
            </h2>
            <p className="es-doc-section__desc">
              Lưu toàn bộ tiến độ, lỗi sai, đánh dấu và lịch thi về máy (tối đa 10 MB). Tệp
              PDF cá nhân không đi kèm bản sao lưu.
            </p>
          </div>
        </div>

        <div className="es-storage-strip">
          <div className="es-storage-strip__row">
            <div className="es-storage-strip__metrics">
              <span>
                Đang lưu <strong>{totalAllRecords}</strong> mục học tập trên trình duyệt này
              </span>
              {storageHealth &&
                storageHealth.usageBytes !== null &&
                storageHealth.quotaBytes !== null &&
                quotaPct !== null && (
                  <span className="es-muted">
                    · {formatBytes(storageHealth.usageBytes)} /{' '}
                    {formatBytes(storageHealth.quotaBytes)}
                  </span>
                )}
            </div>
            <button
              type="button"
              className="es-hs-btn es-hs-btn--text"
              disabled={refreshingQuota}
              onClick={() => {
                void handleRefreshStorage();
              }}
            >
              <RefreshCw size={13} strokeWidth={2} aria-hidden="true" />
              <span>{refreshingQuota ? 'Đang kiểm tra…' : 'Cập nhật'}</span>
            </button>
          </div>
          {storageHealth &&
            storageHealth.usageBytes !== null &&
            storageHealth.quotaBytes !== null &&
            quotaPct !== null && (
              <div
                className={`es-meter${storageHealth.lowQuotaWarning ? ' es-meter--warn' : ''}`}
                role="progressbar"
                aria-label="Tỉ lệ dung lượng lưu trữ đã dùng"
                aria-valuenow={Math.round(quotaPct)}
                aria-valuemin={0}
                aria-valuemax={100}
              >
                <div
                  className="es-meter__fill"
                  style={{
                    width: `${Math.max(quotaPct, storageHealth.usageBytes > 0 ? 1 : 0)}%`,
                  }}
                />
              </div>
            )}
        </div>

        {friendlyStorageWarning && (
          <div className="es-alert es-alert--warning" role="alert">
            <AlertTriangle size={16} strokeWidth={2} aria-hidden="true" />
            <span>{friendlyStorageWarning}</span>
          </div>
        )}

        <div className="es-backup-rows">
          <div className="es-backup-row">
            <div className="es-field es-backup-row__lead">
              <label htmlFor="export-scope-select" className="es-setting-row__label">
                Phạm vi sao lưu
              </label>
              <select
                id="export-scope-select"
                className="es-input es-input--select"
                value={exportScope}
                onChange={(event) => {
                  const val = event.target.value;
                  setExportScope(
                    isSubjectId(val) ? val : 'all',
                  );
                }}
              >
                <option value="all">Tất cả 3 môn ({totalAllRecords} mục)</option>
                {SUBJECT_IDS.map((id) => (
                  <option key={id} value={id}>
                    Chỉ {SUBJECT_REGISTRY[id].courseCode} — {SUBJECT_REGISTRY[id].shortName} (
                    {recordCounts[id]} mục)
                  </option>
                ))}
              </select>
            </div>

            <div className="es-backup-row__controls">
              <button
                type="button"
                className="es-hs-btn es-hs-btn--primary"
                disabled={exporting}
                onClick={() => {
                  void handleExportBackup();
                }}
              >
                <Download size={16} strokeWidth={2} aria-hidden="true" />
                <span>{exporting ? 'Đang tạo tệp…' : 'Tải xuống tệp sao lưu'}</span>
              </button>
            </div>
          </div>

          <div className="es-backup-row">
            <div className="es-backup-row__lead">
              <span className="es-setting-row__label">Khôi phục từ tệp đã lưu</span>
              <span className="es-setting-row__hint">
                {selectedFileMeta
                  ? `${selectedFileMeta.name} · ${formatBytes(selectedFileMeta.size)}`
                  : 'Hệ thống sẽ cho xem trước dữ liệu trước khi áp dụng.'}
              </span>
            </div>

            <div className="es-backup-row__controls">
              <div className="es-upload-wrap">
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
                  <span>{inspecting ? 'Đang kiểm tra tệp…' : 'Chọn tệp sao lưu'}</span>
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
            </div>
          </div>
        </div>

        {fileSizeError && (
          <div className="es-alert es-alert--error" role="alert">
            <AlertTriangle size={16} strokeWidth={2} aria-hidden="true" />
            <span>{fileSizeError}</span>
          </div>
        )}

        {inspection && !inspection.valid && (
          <div className="es-alert es-alert--error es-alert--stack" role="alert">
            <div className="es-alert__head">
              <AlertTriangle size={16} strokeWidth={2} aria-hidden="true" />
              <strong>
                {inspection.errorMessage
                  ? humanizeSystemText(inspection.errorMessage)
                  : 'Tệp sao lưu không hợp lệ.'}
              </strong>
            </div>
            {inspection.errors.length > 0 && (
              <ul className="es-alert__list">
                {inspection.errors.slice(0, 6).map((err, idx) => (
                  <li key={idx}>{humanizeSystemText(err)}</li>
                ))}
              </ul>
            )}
          </div>
        )}

        {inspection?.valid && summary && counts && (
          <div className="es-import-preview" aria-live="polite">
            <div className="es-import-preview__head">
              <span className="es-import-preview__status">
                <CheckCircle2 size={14} strokeWidth={2.2} aria-hidden="true" />
                Tệp sao lưu hợp lệ
              </span>
              <h3 className="es-import-preview__title">
                Xem trước: {summary.totalRecords} mục học tập
              </h3>
              <p className="es-muted-note">
                Lưu ngày {formatDateVi(summary.exportedAt)} · Phạm vi:{' '}
                <strong>
                  {summary.scope === 'single_subject' && summary.subjectId
                    ? `Chỉ ${summary.subjectId.toUpperCase()}`
                    : 'Tất cả 3 môn'}
                </strong>
              </p>
            </div>

            <dl className="es-preview-counts">
              <div className="es-preview-count">
                <dt>Câu hỏi đã làm</dt>
                <dd>{counts.questionProgress}</dd>
              </div>
              <div className="es-preview-count">
                <dt>Lần thi thử</dt>
                <dd>{counts.examAttempts}</dd>
              </div>
              <div className="es-preview-count">
                <dt>Lỗi sai</dt>
                <dd>{counts.mistakes}</dd>
              </div>
              <div className="es-preview-count">
                <dt>Câu đã lưu</dt>
                <dd>{counts.bookmarks}</dd>
              </div>
              <div className="es-preview-count">
                <dt>Bài học đã đọc</dt>
                <dd>{counts.lessonProgress}</dd>
              </div>
              <div className="es-preview-count">
                <dt>Thẻ ghi nhớ</dt>
                <dd>{counts.flashcardProgress}</dd>
              </div>
              <div className="es-preview-count">
                <dt>Nháp &amp; phiên học</dt>
                <dd>{counts.questionDrafts + counts.practiceSessions}</dd>
              </div>
              <div className="es-preview-count">
                <dt>Danh sách PDF</dt>
                <dd>{counts.customPdfsMeta}</dd>
              </div>
            </dl>

            {inspection.warnings.length > 0 && (
              <div className="es-alert es-alert--warning es-alert--stack">
                <div className="es-alert__head">
                  <AlertTriangle size={15} strokeWidth={2} aria-hidden="true" />
                  <strong>Lưu ý trước khi khôi phục</strong>
                </div>
                <ul className="es-alert__list">
                  {inspection.warnings.map((w, idx) => (
                    <li key={idx}>{humanizeSystemText(w)}</li>
                  ))}
                </ul>
              </div>
            )}

            <fieldset className="es-mode-fieldset">
              <legend className="es-field__label">Cách khôi phục</legend>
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
                <span className="es-mode-option__copy">
                  <strong>Gộp với dữ liệu hiện tại</strong>
                  <small>
                    Giữ lại tiến độ đang có, tự động ưu tiên bản cập nhật mới hơn và gộp thêm
                    ghi chú, lỗi sai.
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
                <span className="es-mode-option__copy">
                  <strong>Thay thế toàn bộ dữ liệu</strong>
                  <small>
                    Xóa {inspection.existingRecordsInScope} mục hiện có trong phạm vi tương
                    ứng trước khi khôi phục. Tệp PDF cá nhân vẫn được giữ lại.
                  </small>
                </span>
              </label>
            </fieldset>

            <div className="es-action-row">
              <button
                type="button"
                className={`es-hs-btn ${
                  importMode === 'replace' ? 'es-hs-btn--danger' : 'es-hs-btn--primary'
                }`}
                onClick={() => setImportConfirmOpen(true)}
              >
                {importMode === 'replace'
                  ? 'Tiếp tục ghi đè toàn bộ'
                  : 'Tiếp tục gộp dữ liệu'}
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

      {/* 4. Personal saved PDFs */}
      <section className="es-doc-section" aria-labelledby="set-pdfs-title">
        <div className="es-doc-section__head">
          <div className="es-doc-section__heading">
            <h2 id="set-pdfs-title" className="es-doc-section__title">
              Tài liệu cá nhân đã lưu
            </h2>
            <p className="es-doc-section__desc">
              Chỉ lưu trên trình duyệt của thiết bị này, không gửi lên mạng. Hiện có{' '}
              <strong>{pdfUsage.totalCount} tệp</strong> ({formatPdfMb(pdfUsage.totalBytes)}).
            </p>
          </div>
          {pdfUsage.totalCount > 0 && (
            <button
              type="button"
              className="es-hs-btn es-hs-btn--danger-outline es-hs-btn--sm"
              onClick={() => setClearPdfsOpen(true)}
            >
              <Trash2 size={14} strokeWidth={2} aria-hidden="true" />
              <span>Xóa toàn bộ PDF</span>
            </button>
          )}
        </div>

        <div className="es-flat-list">
          {SUBJECT_IDS.map((id) => {
            const sub = pdfUsage.bySubject[id];
            const meta = SUBJECT_REGISTRY[id];
            return (
              <div key={id} className="es-flat-row">
                <div className="es-flat-row__info">
                  <div className="es-subj-label">
                    <span className={`es-subj-dot es-subj-dot--${id}`} aria-hidden="true" />
                    <span className="es-subj-code">{meta.courseCode}</span>
                    <span className="es-subj-name">{meta.shortName}</span>
                  </div>
                  <span className="es-flat-row__meta">
                    {sub.count} tệp PDF · {formatPdfMb(sub.totalBytes)}
                  </span>
                </div>
                <Link to={routes.subjectLibrary(id)} className="es-flat-row__link">
                  Mở học liệu
                </Link>
              </div>
            );
          })}
        </div>
      </section>

      {/* 5. Feedback & question issue reports (collapsed quietly when empty) */}
      <section
        className={`es-doc-section${issueReports.length === 0 ? ' es-doc-section--quiet' : ''}`}
        aria-labelledby="set-issues-title"
      >
        {issueReports.length === 0 ? (
          <>
            <h2 id="set-issues-title" className="es-doc-section__title">
              <button
                type="button"
                className="es-quiet-toggle"
                aria-expanded={issuesExpanded}
                aria-controls={issuesExpanded ? 'issue-reports-empty-region' : undefined}
                onClick={() => setIssuesExpanded((prev) => !prev)}
              >
                <span>Góp ý &amp; báo lỗi câu hỏi</span>
                <span className="es-quiet-toggle__meta">
                  <span>Chưa có mục nào</span>
                  {issuesExpanded ? (
                    <ChevronUp size={15} strokeWidth={2} aria-hidden="true" />
                  ) : (
                    <ChevronDown size={15} strokeWidth={2} aria-hidden="true" />
                  )}
                </span>
              </button>
            </h2>
            {issuesExpanded && (
              <p id="issue-reports-empty-region" className="es-doc-section__desc">
                Khi gặp câu hỏi có sai sót về đáp án, công thức, hình ảnh hoặc số trang trong
                lúc làm bài, hãy chọn <strong>Báo lỗi câu hỏi</strong> để lưu lại và chia sẻ
                từ đây.
              </p>
            )}
          </>
        ) : (
          <>
            <div className="es-doc-section__head">
              <div className="es-doc-section__heading">
                <h2 id="set-issues-title" className="es-doc-section__title">
                  Góp ý &amp; báo lỗi câu hỏi
                  <span className="es-doc-section__count">{issueReports.length}</span>
                </h2>
                <p className="es-doc-section__desc">
                  Các góp ý bạn đã ghi lại khi gặp câu hỏi cần kiểm tra thêm.
                </p>
              </div>
              <button
                type="button"
                className="es-hs-btn es-hs-btn--ghost es-hs-btn--sm"
                aria-expanded={issuesExpanded}
                aria-controls={issuesExpanded ? 'issue-reports-list-region' : undefined}
                onClick={() => setIssuesExpanded((prev) => !prev)}
              >
                {issuesExpanded ? (
                  <>
                    <ChevronUp size={14} strokeWidth={2} aria-hidden="true" />
                    <span>Thu gọn</span>
                  </>
                ) : (
                  <>
                    <ChevronDown size={14} strokeWidth={2} aria-hidden="true" />
                    <span>Xem danh sách ({filteredIssues.length})</span>
                  </>
                )}
              </button>
            </div>

            <div className="es-issues-toolbar">
              <div className="es-preset-chips" role="group" aria-label="Lọc báo lỗi theo môn">
                <button
                  type="button"
                  aria-pressed={issueSubjectFilter === 'all'}
                  className={`es-chip-btn${issueSubjectFilter === 'all' ? ' is-active' : ''}`}
                  onClick={() => setIssueSubjectFilter('all')}
                >
                  Tất cả ({issueReports.length})
                </button>
                {SUBJECT_IDS.map((id) => (
                  <button
                    key={id}
                    type="button"
                    aria-pressed={issueSubjectFilter === id}
                    className={`es-chip-btn${issueSubjectFilter === id ? ' is-active' : ''}`}
                    onClick={() => setIssueSubjectFilter(id)}
                  >
                    {SUBJECT_REGISTRY[id].courseCode} ({issueCountsBySubject[id]})
                  </button>
                ))}
              </div>

              <div className="es-action-row">
                <button
                  type="button"
                  className="es-hs-btn es-hs-btn--secondary es-hs-btn--sm"
                  disabled={filteredIssues.length === 0}
                  onClick={() => {
                    void handleCopyIssues(filteredIssues);
                  }}
                >
                  <Copy size={13} strokeWidth={2} aria-hidden="true" />
                  <span>Sao chép</span>
                </button>
                <button
                  type="button"
                  className="es-hs-btn es-hs-btn--secondary es-hs-btn--sm"
                  disabled={filteredIssues.length === 0}
                  onClick={() => {
                    void handleExportIssues(filteredIssues);
                  }}
                >
                  <Download size={13} strokeWidth={2} aria-hidden="true" />
                  <span>Tải xuống tệp</span>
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
                  <p className="es-muted-note">Không có mục nào cho môn học đang chọn.</p>
                ) : (
                  filteredIssues.map((report) => (
                    <article key={report.reportId} className="es-issue-item">
                      <div className="es-issue-item__head">
                        <div className="es-issue-item__meta">
                          <span className="es-subj-label">
                            <span
                              className={`es-subj-dot es-subj-dot--${report.subjectId}`}
                              aria-hidden="true"
                            />
                            <span className="es-subj-code">
                              {SUBJECT_REGISTRY[report.subjectId].courseCode}
                            </span>
                          </span>
                          <span>· {ISSUE_CATEGORY_LABELS[report.category]}</span>
                          <span>· {ISSUE_STATUS_LABELS[report.status]}</span>
                          <span className="es-muted">
                            · {formatDateVi(new Date(report.createdAt))}
                          </span>
                        </div>

                        <div className="es-action-row">
                          <button
                            type="button"
                            className="es-hs-btn es-hs-btn--text"
                            onClick={() => {
                              void handleCopyIssues([report]);
                            }}
                          >
                            <Copy size={12} strokeWidth={2} aria-hidden="true" />
                            <span>Sao chép</span>
                          </button>
                          <button
                            type="button"
                            className="es-hs-btn es-hs-btn--text"
                            aria-label={`Xóa báo lỗi ${report.questionId ?? report.reportId}`}
                            onClick={() => setDeleteIssueTarget(report)}
                          >
                            <Trash2 size={12} strokeWidth={2} aria-hidden="true" />
                            <span>Xóa</span>
                          </button>
                        </div>
                      </div>

                      <div className="es-action-row">
                        {report.questionId && (
                          <Link
                            to={routes.subjectPractice(report.subjectId, {
                              question: report.questionId,
                            })}
                            className="es-inline-link"
                          >
                            Mở câu hỏi
                          </Link>
                        )}
                        {report.lessonId && (
                          <Link
                            to={routes.subjectLesson(report.subjectId, report.lessonId)}
                            className="es-inline-link"
                          >
                            Mở bài học
                          </Link>
                        )}
                        {report.materialId && (
                          <Link
                            to={routes.subjectMaterial(report.subjectId, report.materialId)}
                            className="es-inline-link"
                          >
                            Mở tài liệu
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

      {/* 6. Safe data reset */}
      <section className="es-doc-section" aria-labelledby="set-reset-title">
        <div className="es-doc-section__head">
          <div className="es-doc-section__heading">
            <h2
              id="set-reset-title"
              className="es-doc-section__title es-doc-section__title--danger"
            >
              Đặt lại dữ liệu
            </h2>
            <p className="es-doc-section__desc">
              Xóa riêng từng môn hoặc đưa toàn bộ dữ liệu về trạng thái ban đầu. Nên tải xuống
              tệp sao lưu trước khi thực hiện.
            </p>
          </div>
        </div>

        <div className="es-flat-list">
          {SUBJECT_IDS.map((subjectId) => {
            const meta = SUBJECT_REGISTRY[subjectId];
            const count = recordCounts[subjectId];
            const pdfCount = pdfUsage.bySubject[subjectId].count;
            const hasAnything = count > 0 || pdfCount > 0 || examDates[subjectId] !== null;

            return (
              <div key={subjectId} className="es-flat-row">
                <div className="es-flat-row__info">
                  <div className="es-subj-label">
                    <span
                      className={`es-subj-dot es-subj-dot--${subjectId}`}
                      aria-hidden="true"
                    />
                    <span className="es-subj-code">{meta.courseCode}</span>
                    <span className="es-subj-name">{meta.nameVi}</span>
                  </div>
                  <span className="es-flat-row__meta">
                    {count} mục học tập
                    {pdfCount > 0 ? ` · ${pdfCount} tệp PDF cá nhân` : ''}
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
                  Đặt lại {meta.courseCode}
                </button>
              </div>
            );
          })}

          <div className="es-flat-row es-flat-row--spaced">
            <div className="es-flat-row__info">
              <span className="es-setting-row__label">Đặt lại toàn bộ dữ liệu</span>
              <span className="es-flat-row__meta">
                Xóa tiến độ cả 3 môn, lịch thi, báo lỗi và đưa cài đặt về mặc định.
              </span>
            </div>
            <button
              type="button"
              className="es-hs-btn es-hs-btn--danger-outline es-hs-btn--sm"
              disabled={!hasAnyData}
              onClick={() => {
                setResetAllIncludePdfs(false);
                setResetAllOpen(true);
              }}
            >
              Đặt lại tất cả
            </button>
          </div>
        </div>
      </section>

      {/* Confirm modal: backup import */}
      <ConfirmModal
        open={importConfirmOpen && Boolean(summary)}
        tone={importMode === 'replace' ? 'danger' : 'default'}
        initialFocus={importMode === 'replace' ? 'cancel' : 'confirm'}
        loading={importing}
        title={
          importMode === 'replace'
            ? 'Xác nhận ghi đè toàn bộ dữ liệu?'
            : 'Xác nhận gộp với dữ liệu hiện tại?'
        }
        description={
          importMode === 'replace'
            ? `Thao tác này sẽ xóa ${inspection?.existingRecordsInScope ?? 0} mục hiện có${
                summary?.scope === 'single_subject' && summary.subjectId
                  ? ` của môn ${summary.subjectId.toUpperCase()}`
                  : ' trên cả 3 môn'
              } và thay bằng ${summary?.totalRecords ?? 0} mục từ tệp sao lưu. Không thể hoàn tác.`
            : `Hệ thống sẽ gộp ${summary?.totalRecords ?? 0} mục vào dữ liệu hiện có, tự động ưu tiên bản cập nhật mới hơn.`
        }
        confirmLabel={importMode === 'replace' ? 'Ghi đè dữ liệu' : 'Xác nhận gộp'}
        cancelLabel="Hủy"
        onConfirm={() => {
          void handleConfirmImport();
        }}
        onCancel={() => {
          if (!importing) setImportConfirmOpen(false);
        }}
      />

      {/* Confirm modal: clear all custom PDFs */}
      <ConfirmModal
        open={clearPdfsOpen}
        tone="danger"
        initialFocus="cancel"
        loading={clearingPdfs}
        title="Xóa toàn bộ tài liệu cá nhân?"
        description={`Bạn sắp xóa ${pdfUsage.totalCount} tệp PDF (${formatPdfMb(pdfUsage.totalBytes)}) và vị trí trang đang đọc khỏi trình duyệt này. Tiến độ câu hỏi, bài học và thi thử vẫn được giữ nguyên.`}
        confirmLabel="Xóa toàn bộ PDF"
        cancelLabel="Giữ lại"
        onConfirm={() => {
          void handleClearAllCustomPdfs();
        }}
        onCancel={() => {
          if (!clearingPdfs) setClearPdfsOpen(false);
        }}
      />

      {/* Confirm modal: delete single issue report */}
      <ConfirmModal
        open={deleteIssueTarget !== null}
        tone="danger"
        initialFocus="cancel"
        loading={deletingIssues}
        title="Xóa báo lỗi này?"
        description={
          deleteIssueTarget
            ? `Báo lỗi "${ISSUE_CATEGORY_LABELS[deleteIssueTarget.category]}" sẽ bị xóa khỏi thiết bị này.`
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

      {/* Confirm modal: clear issue reports */}
      <ConfirmModal
        open={clearIssuesOpen}
        tone="danger"
        initialFocus="cancel"
        loading={deletingIssues}
        title={
          issueSubjectFilter === 'all'
            ? 'Xóa toàn bộ báo lỗi đã lưu?'
            : `Xóa báo lỗi môn ${SUBJECT_REGISTRY[issueSubjectFilter].courseCode}?`
        }
        description={`Thao tác này sẽ xóa ${filteredIssues.length} báo lỗi khỏi trình duyệt. Bạn nên sao chép hoặc tải xuống trước khi xóa.`}
        confirmLabel="Xóa tất cả"
        cancelLabel="Hủy"
        onConfirm={() => {
          void handleConfirmClearIssues();
        }}
        onCancel={() => {
          if (!deletingIssues) setClearIssuesOpen(false);
        }}
      />

      {/* Confirm modal: per-subject reset */}
      <ConfirmModal
        open={resetTarget !== null && resetMeta !== null}
        tone="danger"
        initialFocus="cancel"
        loading={resetting}
        title={resetMeta ? `Đặt lại môn ${resetMeta.courseCode}?` : 'Đặt lại môn học?'}
        description={
          resetMeta && resetTarget
            ? `Toàn bộ ${recordCounts[resetTarget]} mục dữ liệu (câu đã làm, bài nháp, bài thi thử, lỗi sai, câu đã lưu, bài học, thẻ ghi nhớ và ngày thi) của ${resetMeta.courseCode} — ${resetMeta.nameVi} sẽ bị xóa vĩnh viễn. Hai môn còn lại được giữ nguyên.`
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
                {pdfUsage.bySubject[resetTarget].count} tệp PDF cá nhân (
                {formatPdfMb(pdfUsage.bySubject[resetTarget].totalBytes)})
              </strong>{' '}
              của môn {SUBJECT_REGISTRY[resetTarget].courseCode}
            </span>
          </label>
        )}
      </ConfirmModal>

      {/* Confirm modal: reset all data */}
      <ConfirmModal
        open={resetAllOpen}
        tone="danger"
        initialFocus="cancel"
        loading={resetting}
        title="Đặt lại toàn bộ dữ liệu?"
        description={`Toàn bộ ${totalAllRecords} mục học tập của cả 3 môn, lịch thi, báo lỗi và các tùy chọn hiển thị sẽ bị xóa khỏi trình duyệt này và không thể hoàn tác.`}
        requireConfirmText={RESET_ALL_CONFIRM_TEXT}
        requireConfirmHint={`Nhập chính xác "${RESET_ALL_CONFIRM_TEXT}" để xác nhận`}
        confirmLabel="Xóa toàn bộ dữ liệu"
        cancelLabel="Hủy"
        onConfirm={() => {
          void handleConfirmResetAll();
        }}
        onCancel={() => {
          if (!resetting) {
            setResetAllOpen(false);
            setResetAllIncludePdfs(false);
          }
        }}
      >
        {pdfUsage.totalCount > 0 && (
          <label className="es-modal-checkbox">
            <input
              type="checkbox"
              checked={resetAllIncludePdfs}
              onChange={(event) => setResetAllIncludePdfs(event.target.checked)}
            />
            <span>
              Xóa kèm{' '}
              <strong>
                {pdfUsage.totalCount} tệp PDF cá nhân ({formatPdfMb(pdfUsage.totalBytes)})
              </strong>
            </span>
          </label>
        )}
      </ConfirmModal>
    </div>
  );
}
