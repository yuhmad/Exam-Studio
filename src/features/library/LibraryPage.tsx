import {
  useCallback,
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
  type ChangeEvent,
  type DragEvent,
} from 'react';
import { Link, useLocation, useParams, useSearchParams } from 'react-router-dom';
import {
  AlertTriangle,
  BookOpen,
  Check,
  Copy,
  Download,
  ExternalLink,
  FileText,
  FolderOpen,
  HardDrive,
  Info,
  Lock,
  RefreshCw,
  RotateCcw,
  ScanText,
  Search,
  ShieldAlert,
  ShieldCheck,
  Trash2,
  Upload,
  X,
} from 'lucide-react';
import { useApp } from '@/app/AppContext';
import { parseSubjectId, routes } from '@/app/routes';
import { useSubjectPack } from '@/app/useSubjectPack';
import { ConfirmModal } from '@/components/ConfirmModal';
import { EmptyState } from '@/components/EmptyState';
import { LoadingSkeleton } from '@/components/LoadingSkeleton';
import { PublicationBadge } from '@/components/StatusBadge';
import { SubjectBadge } from '@/components/SubjectBadge';
import { resolveMaterialAccess } from '@/core/engine/packLoader';
import {
  SUBJECT_REGISTRY,
  type CustomPdfMetadata,
  type MaterialClassification,
  type MaterialHasAnswers,
  type MaterialRecord,
  type PiiStatus,
  type PublicationStatus,
  type ReadingProgressRecord,
  type SubjectId,
  type SubjectPack,
  type TextLayerStatus,
} from '@/core/types';
import {
  createRuntimeId,
  formatBytes,
  formatDateVi,
  matchesVietnameseSearch,
  normalizeNfc,
} from '@/core/utils';
import {
  checkStorageHealth,
  db,
  deleteCustomPdf,
  saveCustomPdf,
  toCustomPdfMetadata,
  type StorageHealthReport,
} from '@/storage/db';
import '../library-notes.css';

const LARGE_PDF_WARNING_BYTES = 50 * 1024 * 1024; // 50 MiB
const PDF_MAGIC = [0x25, 0x50, 0x44, 0x46, 0x2d] as const; // %PDF-

type LibraryViewTab = 'all' | 'official' | 'local';

type CategoryFilterKey =
  | 'ALL'
  | 'ORIGINAL_FINAL_EXAM'
  | 'SAMPLE_EXAM'
  | 'MIDTERM_EXAM'
  | 'LMS_QUIZ'
  | 'ANSWERS'
  | 'SLIDE'
  | 'EXERCISE_OR_LAB'
  | 'SUMMARY_NOTES'
  | 'OTHER';

type AnswersFilterKey = 'ALL' | 'HAS_ANY' | MaterialHasAnswers;
type TextLayerFilterKey = 'ALL' | 'HAS_TEXT' | TextLayerStatus;
type PublicationFilterKey = 'ALL' | PublicationStatus;

const CATEGORY_OPTIONS: readonly { key: CategoryFilterKey; label: string }[] = [
  { key: 'ALL', label: 'Tất cả' },
  { key: 'ORIGINAL_FINAL_EXAM', label: 'Đề thi cuối kỳ' },
  { key: 'SAMPLE_EXAM', label: 'Đề mẫu' },
  { key: 'MIDTERM_EXAM', label: 'Giữa kỳ' },
  { key: 'LMS_QUIZ', label: 'Quiz LMS' },
  { key: 'ANSWERS', label: 'Đáp án' },
  { key: 'SLIDE', label: 'Slide bài giảng' },
  { key: 'EXERCISE_OR_LAB', label: 'Bài tập/Lab' },
  { key: 'SUMMARY_NOTES', label: 'Tổng ôn' },
  { key: 'OTHER', label: 'Khác' },
];

const CLASSIFICATION_LABELS: Record<MaterialClassification, string> = {
  ORIGINAL_FINAL_EXAM: 'Đề thi cuối kỳ',
  SAMPLE_EXAM: 'Đề mẫu',
  MIDTERM_EXAM: 'Giữa kỳ',
  LMS_QUIZ: 'Quiz LMS',
  QUIZ_ANSWER_KEY: 'Đáp án quiz',
  ANSWER_KEY: 'Đáp án',
  SLIDE: 'Slide bài giảng',
  EXERCISE_OR_LAB: 'Bài tập/Lab',
  SUMMARY_NOTES: 'Tổng ôn',
  TEXTBOOK_OR_CHAPTER: 'Giáo trình / Chương sách',
  SYLLABUS_OR_ADMIN: 'Đề cương / Hành chính',
  LOCAL_USER_PDF: 'PDF cá nhân',
};

const HAS_ANSWERS_META: Record<
  MaterialHasAnswers,
  { label: string; chipClass: string }
> = {
  OFFICIAL: { label: 'Đáp án chính thức', chipClass: 'ln-chip--success' },
  EMBEDDED_IN_QUIZ: { label: 'Kèm đáp án quiz', chipClass: 'ln-chip--info' },
  COMMUNITY_OR_STUDENT: {
    label: 'Đáp án sinh viên / cộng đồng',
    chipClass: 'ln-chip--warning',
  },
  NONE: { label: 'Không kèm đáp án', chipClass: 'ln-chip--neutral' },
  UNKNOWN: { label: 'Chưa xác định đáp án', chipClass: 'ln-chip--neutral' },
};

const TEXT_LAYER_META: Record<
  TextLayerStatus,
  { label: string; chipClass: string }
> = {
  FULL_TEXT: { label: 'Có text layer', chipClass: 'ln-chip--success' },
  PARTIAL_TEXT: { label: 'Text layer một phần', chipClass: 'ln-chip--info' },
  SCANNED_IMAGE_ONLY: { label: 'Bản scan (ảnh)', chipClass: 'ln-chip--warning' },
  NON_PDF: { label: 'Không phải PDF', chipClass: 'ln-chip--infra' },
};

const PII_META: Record<PiiStatus, { label: string; chipClass: string; isAlert: boolean }> = {
  CLEAN: { label: 'PII: Sạch', chipClass: 'ln-chip--success', isAlert: false },
  NEEDS_MANUAL_REVIEW: {
    label: 'PII: Cần rà soát',
    chipClass: 'ln-chip--warning',
    isAlert: true,
  },
  REDACTION_REQUIRED: {
    label: 'PII: Cần che mờ',
    chipClass: 'ln-chip--error',
    isAlert: true,
  },
};

function mapClassificationToCategory(cls: MaterialClassification): CategoryFilterKey {
  switch (cls) {
    case 'ORIGINAL_FINAL_EXAM':
      return 'ORIGINAL_FINAL_EXAM';
    case 'SAMPLE_EXAM':
      return 'SAMPLE_EXAM';
    case 'MIDTERM_EXAM':
      return 'MIDTERM_EXAM';
    case 'LMS_QUIZ':
      return 'LMS_QUIZ';
    case 'ANSWER_KEY':
    case 'QUIZ_ANSWER_KEY':
      return 'ANSWERS';
    case 'SLIDE':
      return 'SLIDE';
    case 'EXERCISE_OR_LAB':
      return 'EXERCISE_OR_LAB';
    case 'SUMMARY_NOTES':
      return 'SUMMARY_NOTES';
    case 'TEXTBOOK_OR_CHAPTER':
    case 'SYLLABUS_OR_ADMIN':
    case 'LOCAL_USER_PDF':
      return 'OTHER';
  }
}

function formatSemesterLabel(semester: string | null | undefined): string {
  if (!semester) return 'Không gắn học kỳ';
  const trimmed = semester.trim();
  if (/^\d{5}$/.test(trimmed)) {
    return `HK ${trimmed.slice(0, 4)}.${trimmed.slice(4)}`;
  }
  return `HK ${trimmed}`;
}

async function hasPdfMagicHeader(file: File): Promise<boolean> {
  if (file.size < PDF_MAGIC.length) return false;
  const slice = file.slice(0, PDF_MAGIC.length);
  const buf = await slice.arrayBuffer();
  const bytes = new Uint8Array(buf);
  for (let i = 0; i < PDF_MAGIC.length; i += 1) {
    if (bytes[i] !== PDF_MAGIC[i]) return false;
  }
  return true;
}

async function computeSha256Hex(file: File): Promise<string | undefined> {
  if (typeof crypto === 'undefined' || !crypto.subtle) {
    return undefined;
  }
  try {
    const buffer = await file.arrayBuffer();
    const digest = await crypto.subtle.digest('SHA-256', buffer);
    const view = new Uint8Array(digest);
    let hex = '';
    for (let i = 0; i < view.length; i += 1) {
      hex += (view[i] ?? 0).toString(16).padStart(2, '0');
    }
    return hex;
  } catch {
    return undefined;
  }
}

async function copyTextSafe(text: string): Promise<boolean> {
  if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      // Fallback below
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
    document.body.removeChild(area);
    return ok;
  } catch {
    return false;
  }
}

interface PendingLargePdf {
  readonly file: File;
  readonly normalizedName: string;
  readonly reasons: readonly string[];
}

export interface LibraryPageProps {
  subjectId?: SubjectId;
  pack?: SubjectPack | null;
}

export function LibraryPage({
  subjectId: injectedSubjectId,
  pack: injectedPack,
}: LibraryPageProps = {}) {
  const params = useParams<{ subjectId: string }>();
  const location = useLocation();
  const [searchParams, setSearchParams] = useSearchParams();
  const { pushToast, refreshStorageHealth, dataVersion, bumpDataVersion } = useApp();

  const subjectId = injectedSubjectId ?? parseSubjectId(params.subjectId);
  const packResult = useSubjectPack(subjectId, {
    enabled: injectedPack === undefined,
  });
  const pack = injectedPack !== undefined ? injectedPack : packResult.pack;
  const loading = injectedPack !== undefined ? false : packResult.loading;
  const error = injectedPack !== undefined ? null : packResult.error;

  const searchInputId = useId();
  const semesterSelectId = useId();
  const answersSelectId = useId();
  const textLayerSelectId = useId();
  const pubSelectId = useId();
  const fileInputId = useId();

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const localSectionRef = useRef<HTMLElement | null>(null);
  const localLoadReqRef = useRef(0);
  const copyTimerRef = useRef<number | null>(null);

  const initialTab = searchParams.get('tab');
  const [viewTab, setViewTab] = useState<LibraryViewTab>(() =>
    initialTab === 'local' ? 'local' : initialTab === 'official' ? 'official' : 'all',
  );
  const [searchQuery, setSearchQuery] = useState('');
  const [categoryFilter, setCategoryFilter] = useState<CategoryFilterKey>('ALL');
  const [semesterFilter, setSemesterFilter] = useState<string>('ALL');
  const [answersFilter, setAnswersFilter] = useState<AnswersFilterKey>('ALL');
  const [textLayerFilter, setTextLayerFilter] = useState<TextLayerFilterKey>('ALL');
  const [publicationFilter, setPublicationFilter] = useState<PublicationFilterKey>('ALL');

  const [copiedKey, setCopiedKey] = useState<string | null>(null);
  const [readingMap, setReadingMap] = useState<Record<string, ReadingProgressRecord>>({});
  const [localPdfs, setLocalPdfs] = useState<CustomPdfMetadata[]>([]);
  const [localLoading, setLocalLoading] = useState(false);
  const [storageReport, setStorageReport] = useState<StorageHealthReport | null>(null);

  const [dragActive, setDragActive] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploadNotice, setUploadNotice] = useState<string | null>(null);
  const [pendingLargePdf, setPendingLargePdf] = useState<PendingLargePdf | null>(null);
  const [pendingDeletePdf, setPendingDeletePdf] = useState<CustomPdfMetadata | null>(null);
  const [deletingPdf, setDeletingPdf] = useState(false);

  // Sync tab query param when navigated directly (e.g. ?tab=local from MaterialViewerPage)
  useEffect(() => {
    const tabParam = searchParams.get('tab');
    if (tabParam === 'local') {
      setViewTab('local');
    } else if (tabParam === 'official') {
      setViewTab('official');
    }
  }, [searchParams]);

  // Strict subject isolation: reset all filters & transient UI states on subject switch
  useEffect(() => {
    setSearchQuery('');
    setCategoryFilter('ALL');
    setSemesterFilter('ALL');
    setAnswersFilter('ALL');
    setTextLayerFilter('ALL');
    setPublicationFilter('ALL');
    setUploadError(null);
    setUploadNotice(null);
    setPendingLargePdf(null);
    setPendingDeletePdf(null);
    setReadingMap({});
    setLocalPdfs([]);
  }, [subjectId]);

  // Clear copy feedback timer on unmount
  useEffect(() => {
    return () => {
      if (copyTimerRef.current !== null) {
        window.clearTimeout(copyTimerRef.current);
      }
    };
  }, []);

  // Load Dexie readingProgress, customPdfs (strictly scoped to subjectId), and storage health
  const loadLocalRecords = useCallback(async () => {
    localLoadReqRef.current += 1;
    const reqId = localLoadReqRef.current;

    if (!subjectId) {
      setReadingMap({});
      setLocalPdfs([]);
      setLocalLoading(false);
      return;
    }

    setLocalLoading(true);
    try {
      const [progressRows, pdfRows, health] = await Promise.all([
        db.readingProgress.where('subjectId').equals(subjectId).toArray(),
        db.customPdfs.where('subjectId').equals(subjectId).toArray(),
        checkStorageHealth(),
      ]);

      if (localLoadReqRef.current !== reqId) return;

      const nextReading: Record<string, ReadingProgressRecord> = {};
      for (const row of progressRows) {
        if (row.subjectId === subjectId) {
          nextReading[row.materialId] = row;
        }
      }
      const nextPdfs = pdfRows
        .filter((row) => row.subjectId === subjectId)
        .map(toCustomPdfMetadata)
        .sort((a, b) => b.importedAt - a.importedAt);

      setReadingMap(nextReading);
      setLocalPdfs(nextPdfs);
      setStorageReport(health);
    } catch {
      if (localLoadReqRef.current !== reqId) return;
      const health = await checkStorageHealth();
      if (localLoadReqRef.current !== reqId) return;
      setStorageReport(health);
    } finally {
      if (localLoadReqRef.current === reqId) {
        setLocalLoading(false);
      }
    }
  }, [subjectId]);

  useEffect(() => {
    void loadLocalRecords();
  }, [loadLocalRecords, dataVersion]);

  const materials = useMemo<readonly MaterialRecord[]>(() => {
    if (!pack || !subjectId) return [];
    return pack.materials.filter((m) => m.subjectId === subjectId);
  }, [pack, subjectId]);

  const materialById = useMemo(() => {
    const map = new Map<string, MaterialRecord>();
    for (const m of materials) {
      map.set(m.materialId, m);
    }
    return map;
  }, [materials]);

  // Distinct semesters for filter dropdown
  const semesterOptions = useMemo(() => {
    const set = new Set<string>();
    let hasNone = false;
    for (const m of materials) {
      if (m.semester && m.semester.trim().length > 0) {
        set.add(m.semester.trim());
      } else {
        hasNone = true;
      }
    }
    return {
      values: Array.from(set).sort((a, b) => b.localeCompare(a)),
      hasNone,
    };
  }, [materials]);

  // Category counts across full subject material inventory
  const categoryCounts = useMemo(() => {
    const counts: Record<CategoryFilterKey, number> = {
      ALL: materials.length,
      ORIGINAL_FINAL_EXAM: 0,
      SAMPLE_EXAM: 0,
      MIDTERM_EXAM: 0,
      LMS_QUIZ: 0,
      ANSWERS: 0,
      SLIDE: 0,
      EXERCISE_OR_LAB: 0,
      SUMMARY_NOTES: 0,
      OTHER: 0,
    };
    for (const m of materials) {
      const cat = mapClassificationToCategory(m.contentClassification);
      counts[cat] += 1;
    }
    return counts;
  }, [materials]);

  const filteredMaterials = useMemo(() => {
    return materials.filter((m) => {
      if (categoryFilter !== 'ALL') {
        if (mapClassificationToCategory(m.contentClassification) !== categoryFilter) {
          return false;
        }
      }
      if (semesterFilter !== 'ALL') {
        if (semesterFilter === '__NONE__') {
          if (m.semester && m.semester.trim().length > 0) return false;
        } else if ((m.semester ?? '').trim() !== semesterFilter) {
          return false;
        }
      }
      if (answersFilter !== 'ALL') {
        if (answersFilter === 'HAS_ANY') {
          if (
            m.hasAnswers !== 'OFFICIAL' &&
            m.hasAnswers !== 'EMBEDDED_IN_QUIZ' &&
            m.hasAnswers !== 'COMMUNITY_OR_STUDENT'
          ) {
            return false;
          }
        } else if (m.hasAnswers !== answersFilter) {
          return false;
        }
      }
      if (textLayerFilter !== 'ALL') {
        if (textLayerFilter === 'HAS_TEXT') {
          if (
            m.textLayerStatus !== 'FULL_TEXT' &&
            m.textLayerStatus !== 'PARTIAL_TEXT'
          ) {
            return false;
          }
        } else if (m.textLayerStatus !== textLayerFilter) {
          return false;
        }
      }
      if (publicationFilter !== 'ALL' && m.publicationStatus !== publicationFilter) {
        return false;
      }
      if (searchQuery.trim().length > 0) {
        const haystack = [
          m.materialId,
          normalizeNfc(m.displayTitle),
          normalizeNfc(m.originalFilename),
          m.sha256,
          m.sourceOrigin ?? '',
          m.semester ?? '',
          m.contentNotes ?? '',
          m.duplicateOf ?? '',
          ...(m.duplicateAliases ?? []),
        ].join(' ');
        if (!matchesVietnameseSearch(haystack, searchQuery)) {
          return false;
        }
      }
      return true;
    });
  }, [
    materials,
    categoryFilter,
    semesterFilter,
    answersFilter,
    textLayerFilter,
    publicationFilter,
    searchQuery,
  ]);

  const summaryStats = useMemo(() => {
    let scannedCount = 0;
    let withAnswersCount = 0;
    let dupCount = 0;
    let docxCount = 0;
    let totalBytes = 0;
    for (const m of materials) {
      totalBytes += m.sizeBytes;
      if (m.textLayerStatus === 'SCANNED_IMAGE_ONLY') scannedCount += 1;
      if (
        m.hasAnswers === 'OFFICIAL' ||
        m.hasAnswers === 'EMBEDDED_IN_QUIZ' ||
        m.hasAnswers === 'COMMUNITY_OR_STUDENT'
      ) {
        withAnswersCount += 1;
      }
      if (m.publicationStatus === 'DUPLICATE_ALIAS' || m.duplicateOf) dupCount += 1;
      if (m.extension.toLowerCase() !== 'pdf') docxCount += 1;
    }
    return { scannedCount, withAnswersCount, dupCount, docxCount, totalBytes };
  }, [materials]);

  const hasActiveFilters =
    categoryFilter !== 'ALL' ||
    semesterFilter !== 'ALL' ||
    answersFilter !== 'ALL' ||
    textLayerFilter !== 'ALL' ||
    publicationFilter !== 'ALL' ||
    searchQuery.trim().length > 0;

  const resetFilters = useCallback(() => {
    setSearchQuery('');
    setCategoryFilter('ALL');
    setSemesterFilter('ALL');
    setAnswersFilter('ALL');
    setTextLayerFilter('ALL');
    setPublicationFilter('ALL');
  }, []);

  const handleTabChange = useCallback(
    (next: LibraryViewTab) => {
      setViewTab(next);
      const nextParams = new URLSearchParams(searchParams);
      if (next === 'all') {
        nextParams.delete('tab');
      } else {
        nextParams.set('tab', next);
      }
      setSearchParams(nextParams, { replace: true });
    },
    [searchParams, setSearchParams],
  );

  const handleCopySha = useCallback(
    async (key: string, sha256: string, label: string) => {
      const ok = await copyTextSafe(sha256);
      if (ok) {
        setCopiedKey(key);
        if (copyTimerRef.current !== null) {
          window.clearTimeout(copyTimerRef.current);
        }
        copyTimerRef.current = window.setTimeout(() => {
          setCopiedKey(null);
        }, 1800);
        pushToast({
          tone: 'success',
          title: 'Đã sao chép SHA-256',
          description: `${label}: ${sha256.slice(0, 16)}…`,
          durationMs: 2400,
        });
      } else {
        pushToast({
          tone: 'warning',
          title: 'Không thể tự động sao chép',
          description: 'Trình duyệt chặn quyền clipboard; bạn có thể bôi đen mã SHA-256 để sao chép thủ công.',
        });
      }
    },
    [pushToast],
  );

  const persistValidatedPdf = useCallback(
    async (file: File, normalizedName: string) => {
      if (!subjectId) return;
      setUploading(true);
      setUploadError(null);
      setUploadNotice(null);
      try {
        const sha256 = await computeSha256Hex(file);
        const existingForSubject = await db.customPdfs
          .where('subjectId')
          .equals(subjectId)
          .toArray();

        if (sha256) {
          const sameHash = existingForSubject.find((r) => r.sha256 === sha256);
          if (sameHash) {
            setUploadNotice(
              `Tệp "${normalizedName}" trùng mã SHA-256 (${sha256.slice(0, 12)}) với tệp đã nạp "${sameHash.fileName}". Không lưu bản trùng lặp.`,
            );
            pushToast({
              tone: 'info',
              title: 'PDF đã tồn tại trong thư viện cục bộ',
              description: `Trùng nội dung với "${sameHash.fileName}".`,
            });
            return;
          }
        }

        const sameNameDiffHash = existingForSubject.find(
          (r) =>
            normalizeNfc(r.fileName).toLowerCase() === normalizedName.toLowerCase() &&
            (!sha256 || !r.sha256 || r.sha256 !== sha256),
        );

        const now = Date.now();
        const typedBlob = new Blob([file], { type: 'application/pdf' });
        const pdfId = createRuntimeId('local');
        await saveCustomPdf({
          pdfId,
          subjectId,
          fileName: normalizedName,
          mimeType: 'application/pdf',
          sizeBytes: typedBlob.size,
          ...(sha256 ? { sha256 } : {}),
          pageCount: null,
          blob: typedBlob,
          importedAt: now,
          updatedAt: now,
        });

        await Promise.all([loadLocalRecords(), refreshStorageHealth()]);
        bumpDataVersion();

        if (sameNameDiffHash) {
          setUploadNotice(
            `Đã lưu "${normalizedName}" (${formatBytes(typedBlob.size)}) dưới ID riêng ${pdfId}. Lưu ý: tên tệp trùng với bản cũ nhưng nội dung SHA-256 khác nhau.`,
          );
        } else {
          setUploadNotice(
            `Đã nạp "${normalizedName}" (${formatBytes(typedBlob.size)}) vào IndexedDB cục bộ trên trình duyệt này.`,
          );
        }
        pushToast({
          tone: 'success',
          title: 'Đã nạp PDF cá nhân',
          description: `"${normalizedName}" chỉ lưu trên trình duyệt của bạn.`,
        });
      } catch (err) {
        const message =
          err instanceof Error ? err.message : 'Lỗi không xác định khi ghi IndexedDB.';
        const isQuota =
          /quota|storage|disk|space/i.test(message) ||
          (err instanceof DOMException && err.name === 'QuotaExceededError');
        setUploadError(
          isQuota
            ? 'Không đủ dung lượng lưu trữ trình duyệt (IndexedDB QuotaExceededError). Hãy xóa bớt PDF cá nhân cũ trước khi nạp thêm.'
            : `Không thể lưu PDF vào IndexedDB: ${message}`,
        );
      } finally {
        setUploading(false);
      }
    },
    [subjectId, loadLocalRecords, refreshStorageHealth, bumpDataVersion, pushToast],
  );

  const inspectAndImportPdf = useCallback(
    async (file: File) => {
      if (!subjectId) return;
      setUploadError(null);
      setUploadNotice(null);

      const normalizedName = normalizeNfc(file.name.trim() || 'tai-lieu.pdf');
      const isPdfExt = normalizedName.toLowerCase().endsWith('.pdf');
      if (!isPdfExt && file.type !== 'application/pdf') {
        setUploadError(
          `Tệp "${normalizedName}" không có định dạng .pdf. Trình nạp cá nhân chỉ hỗ trợ tệp PDF.`,
        );
        return;
      }

      if (file.size === 0) {
        setUploadError(`Tệp "${normalizedName}" rỗng (0 byte).`);
        return;
      }

      const validHeader = await hasPdfMagicHeader(file);
      if (!validHeader) {
        setUploadError(
          `Tệp "${normalizedName}" không có chữ ký đầu tệp chuẩn PDF (%PDF-). Có thể tệp bị hỏng hoặc được đổi đuôi từ định dạng khác.`,
        );
        return;
      }

      const health = await checkStorageHealth();
      setStorageReport(health);

      if (!health.available) {
        setUploadError(
          health.warningMessage ??
            'Trình duyệt hiện không cho phép ghi IndexedDB (có thể đang ở chế độ riêng tư).',
        );
        return;
      }

      const warnings: string[] = [];
      if (file.size > LARGE_PDF_WARNING_BYTES) {
        warnings.push(
          `Tệp có dung lượng ${formatBytes(file.size)} (vượt ngưỡng khuyến nghị 50 MB), có thể làm chậm thiết bị di động hoặc tốn nhiều bộ nhớ trình duyệt.`,
        );
      }
      if (health.lowQuotaWarning) {
        warnings.push(
          `Dung lượng trình duyệt hiện đã dùng ${health.usagePercent?.toFixed(1) ?? '>85'}% hạn mức.`,
        );
      } else if (
        health.usageBytes !== null &&
        health.quotaBytes !== null &&
        (health.usageBytes + file.size) / health.quotaBytes >= 0.85
      ) {
        const projected = Math.round(
          ((health.usageBytes + file.size) / health.quotaBytes) * 1000,
        ) / 10;
        warnings.push(
          `Sau khi lưu tệp này, mức sử dụng lưu trữ trình duyệt ước tính khoảng ${projected}% hạn mức.`,
        );
      }

      if (warnings.length > 0) {
        setPendingLargePdf({ file, normalizedName, reasons: warnings });
        return;
      }

      await persistValidatedPdf(file, normalizedName);
    },
    [subjectId, persistValidatedPdf],
  );

  const handleFileInputChange = useCallback(
    (e: ChangeEvent<HTMLInputElement>) => {
      const files = e.target.files;
      const first = files && files.length > 0 ? files[0] : undefined;
      e.target.value = '';
      if (first) {
        void inspectAndImportPdf(first);
      }
    },
    [inspectAndImportPdf],
  );

  const handleDrop = useCallback(
    (e: DragEvent<HTMLDivElement>) => {
      e.preventDefault();
      e.stopPropagation();
      setDragActive(false);
      if (uploading) return;
      const file = e.dataTransfer.files[0];
      if (file) {
        void inspectAndImportPdf(file);
      }
    },
    [uploading, inspectAndImportPdf],
  );

  const handleConfirmLargePdf = useCallback(async () => {
    if (!pendingLargePdf) return;
    const target = pendingLargePdf;
    setPendingLargePdf(null);
    await persistValidatedPdf(target.file, target.normalizedName);
  }, [pendingLargePdf, persistValidatedPdf]);

  const handleConfirmDeletePdf = useCallback(async () => {
    if (!pendingDeletePdf) return;
    setDeletingPdf(true);
    try {
      await deleteCustomPdf(pendingDeletePdf.pdfId);
      await Promise.all([loadLocalRecords(), refreshStorageHealth()]);
      bumpDataVersion();
      pushToast({
        tone: 'success',
        title: 'Đã xóa PDF cá nhân',
        description: `Đã gỡ "${pendingDeletePdf.fileName}" khỏi IndexedDB cục bộ.`,
      });
      setPendingDeletePdf(null);
    } catch (err) {
      pushToast({
        tone: 'error',
        title: 'Không thể xóa PDF',
        description: err instanceof Error ? err.message : 'Vui lòng thử lại.',
      });
    } finally {
      setDeletingPdf(false);
    }
  }, [
    pendingDeletePdf,
    loadLocalRecords,
    refreshStorageHealth,
    bumpDataVersion,
    pushToast,
  ]);

  const jumpToLocalUploader = useCallback(() => {
    if (viewTab === 'official') {
      handleTabChange('local');
    }
    window.requestAnimationFrame(() => {
      localSectionRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
  }, [viewTab, handleTabChange]);

  if (!subjectId) {
    return (
      <div className="ln-page">
        <EmptyState
          title="Không tìm thấy học phần"
          description="Mã học phần không hợp lệ. Vui lòng quay về trang chủ để chọn IT3190, IT3180 hoặc IT3120."
          action={
            <Link to={routes.home()} className="ln-btn ln-btn--primary">
              Về trang chủ
            </Link>
          }
        />
      </div>
    );
  }

  const subjectMeta = SUBJECT_REGISTRY[subjectId];
  const currentReturnTo = `${location.pathname}${location.search}`;
  const showOfficial = viewTab === 'all' || viewTab === 'official';
  const showLocal = viewTab === 'all' || viewTab === 'local';
  const localTotalBytes = localPdfs.reduce((acc, item) => acc + item.sizeBytes, 0);

  return (
    <div className="ln-page">
      {/* Header */}
      <header className="ln-header">
        <div className="ln-header__main">
          <div className="ln-header__eyebrow">
            <SubjectBadge subjectId={subjectId} variant="code" size="sm" />
            <span>Học liệu gốc &amp; trình xem PDF</span>
          </div>
          <h1 className="ln-header__title">
            Thư viện học liệu {subjectMeta.courseCode}
          </h1>
          <p className="ln-header__desc">
            Danh mục đầy đủ đề thi, quiz LMS, đáp án, slide bài giảng và tài liệu tham chiếu của môn{' '}
            <strong>{subjectMeta.nameVi}</strong>. Mọi tệp đều giữ nguyên mã định danh bất biến, mã băm
            SHA-256 và trạng thái kiểm duyệt bản quyền / PII minh bạch.
          </p>
        </div>
        <div className="ln-header__actions">
          <button
            type="button"
            className="ln-btn ln-btn--tint"
            onClick={jumpToLocalUploader}
          >
            <Upload size={15} aria-hidden="true" />
            <span>Nạp PDF cá nhân</span>
          </button>
        </div>
      </header>

      {/* Summary KPIs */}
      <section className="ln-kpi-grid" aria-label="Tổng quan thư viện học liệu">
        <div className="ln-kpi ln-kpi--accent">
          <span className="ln-kpi__label">
            <FolderOpen size={14} aria-hidden="true" />
            Tổng học liệu môn
          </span>
          <span className="ln-kpi__value">{materials.length}</span>
          <span className="ln-kpi__sub">
            {formatBytes(summaryStats.totalBytes)}
            {summaryStats.dupCount > 0 ? ` · ${summaryStats.dupCount} bản trùng byte` : ''}
            {summaryStats.docxCount > 0 ? ` · ${summaryStats.docxCount} tệp không phải PDF` : ''}
          </span>
        </div>
        <div className="ln-kpi ln-kpi--success">
          <span className="ln-kpi__label">
            <FileText size={14} aria-hidden="true" />
            Có đáp án đi kèm
          </span>
          <span className="ln-kpi__value">{summaryStats.withAnswersCount}</span>
          <span className="ln-kpi__sub">Chính thức, quiz hoặc nguồn cộng đồng</span>
        </div>
        <div className="ln-kpi ln-kpi--warning">
          <span className="ln-kpi__label">
            <ScanText size={14} aria-hidden="true" />
            Bản scan (ảnh)
          </span>
          <span className="ln-kpi__value">{summaryStats.scannedCount}</span>
          <span className="ln-kpi__sub">Không có text layer trực tiếp trong PDF</span>
        </div>
        <div className="ln-kpi">
          <span className="ln-kpi__label">
            <HardDrive size={14} aria-hidden="true" />
            PDF cá nhân (cục bộ)
          </span>
          <span className="ln-kpi__value">{localPdfs.length}</span>
          <span className="ln-kpi__sub">
            {localPdfs.length > 0 ? `${formatBytes(localTotalBytes)} trong IndexedDB` : 'Chưa nạp tệp nào'}
          </span>
        </div>
      </section>

      {/* View Switch Tabs */}
      <div className="ln-tabs" role="tablist" aria-label="Chế độ xem thư viện">
        <button
          type="button"
          role="tab"
          aria-selected={viewTab === 'all'}
          className={`ln-tab ${viewTab === 'all' ? 'ln-tab--active' : ''}`}
          onClick={() => handleTabChange('all')}
        >
          <span>Tất cả</span>
          <span className="ln-tab__count">{materials.length + localPdfs.length}</span>
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={viewTab === 'official'}
          className={`ln-tab ${viewTab === 'official' ? 'ln-tab--active' : ''}`}
          onClick={() => handleTabChange('official')}
        >
          <span>Học liệu môn học</span>
          <span className="ln-tab__count">{materials.length}</span>
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={viewTab === 'local'}
          className={`ln-tab ${viewTab === 'local' ? 'ln-tab--active' : ''}`}
          onClick={() => handleTabChange('local')}
        >
          <span>PDF cá nhân</span>
          <span className="ln-tab__count">{localPdfs.length}</span>
        </button>
      </div>

      {/* Official Materials Inventory */}
      {showOfficial && (
        <>
          {loading ? (
            <div className="ln-mat-list" aria-label="Đang tải danh mục học liệu">
              <LoadingSkeleton variant="card" lines={4} />
              <LoadingSkeleton variant="card" lines={4} />
              <LoadingSkeleton variant="card" lines={4} />
            </div>
          ) : error ? (
            <EmptyState
              icon={<AlertTriangle size={28} />}
              title="Chưa thể tải danh mục học liệu"
              description={error}
              action={
                <button
                  type="button"
                  className="ln-btn ln-btn--primary"
                  onClick={packResult.retry}
                >
                  <RefreshCw size={15} aria-hidden="true" />
                  <span>Thử lại</span>
                </button>
              }
            />
          ) : (
            <>
              {/* Search & Multi-facet Filter Toolbar */}
              <section className="ln-toolbar" aria-label="Bộ lọc học liệu">
                <div className="ln-toolbar__row">
                  <div className="ln-search-wrap">
                    <Search
                      size={16}
                      className="ln-search-icon"
                      aria-hidden="true"
                    />
                    <label htmlFor={searchInputId} className="sr-only">
                      Tìm kiếm học liệu
                    </label>
                    <input
                      id={searchInputId}
                      type="search"
                      className="ln-search-input"
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      placeholder="Tìm theo tên tài liệu, tên tệp gốc, mã ID (vd it3180-mat-076) hoặc SHA-256…"
                    />
                    {searchQuery.length > 0 && (
                      <button
                        type="button"
                        className="ln-search-clear"
                        onClick={() => setSearchQuery('')}
                        aria-label="Xóa từ khóa tìm kiếm"
                      >
                        <X size={15} aria-hidden="true" />
                      </button>
                    )}
                  </div>
                  {hasActiveFilters && (
                    <button
                      type="button"
                      className="ln-btn ln-btn--ghost ln-btn--sm"
                      onClick={resetFilters}
                    >
                      <RotateCcw size={14} aria-hidden="true" />
                      <span>Xóa bộ lọc</span>
                    </button>
                  )}
                </div>

                {/* Category Quick Pills */}
                <div className="ln-pills" role="group" aria-label="Lọc theo phân loại học liệu">
                  {CATEGORY_OPTIONS.map((opt) => {
                    const count = categoryCounts[opt.key];
                    const active = categoryFilter === opt.key;
                    return (
                      <button
                        key={opt.key}
                        type="button"
                        aria-pressed={active}
                        className={`ln-pill ${active ? 'ln-pill--active' : ''}`}
                        onClick={() => setCategoryFilter(opt.key)}
                      >
                        <span>{opt.label}</span>
                        <span className="ln-pill__count">{count}</span>
                      </button>
                    );
                  })}
                </div>

                {/* Secondary Select Filters */}
                <div className="ln-filter-grid">
                  <div className="ln-field">
                    <label htmlFor={semesterSelectId} className="ln-label">
                      Học kỳ
                    </label>
                    <select
                      id={semesterSelectId}
                      className="ln-select"
                      value={semesterFilter}
                      onChange={(e) => setSemesterFilter(e.target.value)}
                    >
                      <option value="ALL">Tất cả học kỳ</option>
                      {semesterOptions.values.map((sem) => (
                        <option key={sem} value={sem}>
                          {formatSemesterLabel(sem)}
                        </option>
                      ))}
                      {semesterOptions.hasNone && (
                        <option value="__NONE__">Không gắn học kỳ</option>
                      )}
                    </select>
                  </div>

                  <div className="ln-field">
                    <label htmlFor={answersSelectId} className="ln-label">
                      Trạng thái đáp án
                    </label>
                    <select
                      id={answersSelectId}
                      className="ln-select"
                      value={answersFilter}
                      onChange={(e) =>
                        setAnswersFilter(e.target.value as AnswersFilterKey)
                      }
                    >
                      <option value="ALL">Tất cả</option>
                      <option value="HAS_ANY">Có đáp án (mọi nguồn)</option>
                      <option value="OFFICIAL">Đáp án chính thức</option>
                      <option value="EMBEDDED_IN_QUIZ">Kèm đáp án trong quiz</option>
                      <option value="COMMUNITY_OR_STUDENT">Cộng đồng / sinh viên</option>
                      <option value="NONE">Không kèm đáp án</option>
                      <option value="UNKNOWN">Chưa xác định</option>
                    </select>
                  </div>

                  <div className="ln-field">
                    <label htmlFor={textLayerSelectId} className="ln-label">
                      Lớp văn bản (Text layer)
                    </label>
                    <select
                      id={textLayerSelectId}
                      className="ln-select"
                      value={textLayerFilter}
                      onChange={(e) =>
                        setTextLayerFilter(e.target.value as TextLayerFilterKey)
                      }
                    >
                      <option value="ALL">Tất cả</option>
                      <option value="HAS_TEXT">Có text layer (đầy đủ / một phần)</option>
                      <option value="FULL_TEXT">Text layer đầy đủ</option>
                      <option value="PARTIAL_TEXT">Text layer một phần</option>
                      <option value="SCANNED_IMAGE_ONLY">Bản scan (ảnh)</option>
                      <option value="NON_PDF">Không phải PDF (DOCX…)</option>
                    </select>
                  </div>

                  <div className="ln-field">
                    <label htmlFor={pubSelectId} className="ln-label">
                      Trạng thái công bố
                    </label>
                    <select
                      id={pubSelectId}
                      className="ln-select"
                      value={publicationFilter}
                      onChange={(e) =>
                        setPublicationFilter(e.target.value as PublicationFilterKey)
                      }
                    >
                      <option value="ALL">Tất cả</option>
                      <option value="APPROVED_PUBLIC">Công khai</option>
                      <option value="APPROVED_OPEN_LICENSE">Giấy phép mở</option>
                      <option value="PENDING_OWNER_REVIEW">Chờ duyệt quyền</option>
                      <option value="HOLD_PRIVACY">Tạm giữ (riêng tư)</option>
                      <option value="REDACTION_REQUIRED">Cần che thông tin</option>
                      <option value="DUPLICATE_ALIAS">Bản trùng lặp</option>
                    </select>
                  </div>
                </div>
              </section>

              {/* Results Bar */}
              <div className="ln-results-bar" role="status" aria-live="polite">
                <span>
                  Hiển thị <strong>{filteredMaterials.length}</strong> /{' '}
                  <strong>{materials.length}</strong> học liệu của{' '}
                  <strong>{subjectMeta.courseCode}</strong>
                </span>
                {import.meta.env.DEV && (
                  <span className="ln-chip ln-chip--infra">
                    Local dev: phục vụ trực tiếp qua /local-materials/
                  </span>
                )}
              </div>

              {/* Material Cards */}
              {filteredMaterials.length === 0 ? (
                <EmptyState
                  icon={<Search size={26} />}
                  title={
                    materials.length === 0
                      ? 'Chưa có học liệu nào trong gói dữ liệu'
                      : 'Không tìm thấy học liệu phù hợp'
                  }
                  description={
                    materials.length === 0
                      ? 'Bạn có thể nạp PDF cá nhân ngay bên dưới để đọc trực tiếp trên trình duyệt.'
                      : 'Thử nới lỏng bộ lọc phân loại, học kỳ hoặc xóa từ khóa tìm kiếm.'
                  }
                  action={
                    hasActiveFilters ? (
                      <button
                        type="button"
                        className="ln-btn ln-btn--primary"
                        onClick={resetFilters}
                      >
                        <RotateCcw size={14} aria-hidden="true" />
                        <span>Xóa toàn bộ bộ lọc</span>
                      </button>
                    ) : undefined
                  }
                />
              ) : (
                <div className="ln-mat-list">
                  {filteredMaterials.map((mat) => {
                    const extLower = mat.extension.toLowerCase();
                    const isPdf = extLower === 'pdf';
                    const extUpper = extLower.toUpperCase();
                    const access = resolveMaterialAccess(mat);
                    const reading = readingMap[mat.materialId];
                    const answersMeta = HAS_ANSWERS_META[mat.hasAnswers];
                    const textMeta = TEXT_LAYER_META[mat.textLayerStatus];
                    const piiMeta = PII_META[mat.piiStatus];
                    const shortSha = mat.sha256.slice(0, 12);
                    const isDuplicate =
                      mat.publicationStatus === 'DUPLICATE_ALIAS' ||
                      Boolean(mat.duplicateOf);
                    const isPrivacyHold =
                      mat.publicationStatus === 'HOLD_PRIVACY' ||
                      mat.publicationStatus === 'REDACTION_REQUIRED';
                    const canonicalMat = mat.duplicateOf
                      ? materialById.get(mat.duplicateOf)
                      : undefined;
                    const displayTitle = normalizeNfc(mat.displayTitle);
                    const originalFilename = normalizeNfc(mat.originalFilename);
                    const viewerHref = routes.subjectMaterial(
                      subjectId,
                      mat.materialId,
                      {
                        page: reading?.lastPage,
                        returnTo: currentReturnTo,
                        returnLabel: 'Thư viện học liệu',
                      },
                    );
                    const copyKey = `mat:${mat.materialId}`;
                    const isCopied = copiedKey === copyKey;

                    const cardClasses = [
                      'ln-mat-card',
                      isDuplicate
                        ? 'ln-mat-card--duplicate'
                        : isPrivacyHold
                          ? 'ln-mat-card--privacy'
                          : !isPdf
                            ? 'ln-mat-card--docx'
                            : !access.viewable
                              ? 'ln-mat-card--restricted'
                              : '',
                    ]
                      .filter(Boolean)
                      .join(' ');

                    return (
                      <article key={mat.materialId} className={cardClasses}>
                        <div className="ln-mat-head">
                          <div className="ln-mat-title-group">
                            <div className="ln-mat-title-row">
                              <span className="ln-chip ln-chip--mono ln-chip--accent">
                                {mat.materialId}
                              </span>
                              <span className="ln-chip ln-chip--mono">
                                {extUpper}
                              </span>
                              <span className="ln-chip">
                                {CLASSIFICATION_LABELS[mat.contentClassification]}
                              </span>
                              {mat.semester && (
                                <span className="ln-chip ln-chip--info">
                                  {formatSemesterLabel(mat.semester)}
                                </span>
                              )}
                            </div>
                            <h2 className="ln-mat-title">{displayTitle}</h2>
                            <div className="ln-mat-filename">
                              <span>Tệp gốc: {originalFilename}</span>
                            </div>
                          </div>

                          <div className="ln-mat-badges">
                            <PublicationBadge value={mat.publicationStatus} size="sm" />
                            <span
                              className={`ln-chip ${piiMeta.chipClass}`}
                              title={mat.piiNote ?? piiMeta.label}
                            >
                              {piiMeta.isAlert ? (
                                <ShieldAlert size={12} aria-hidden="true" />
                              ) : (
                                <ShieldCheck size={12} aria-hidden="true" />
                              )}
                              <span>{piiMeta.label}</span>
                            </span>
                          </div>
                        </div>

                        {/* Metadata Grid */}
                        <div className="ln-mat-meta-grid">
                          <div className="ln-mat-meta-item">
                            <span className="ln-mat-meta-label">Nguồn tài liệu</span>
                            <span className="ln-mat-meta-value">
                              {mat.sourceOrigin ?? 'Chưa ghi nguồn cụ thể'}
                            </span>
                          </div>
                          <div className="ln-mat-meta-item">
                            <span className="ln-mat-meta-label">Học kỳ</span>
                            <span className="ln-mat-meta-value">
                              {formatSemesterLabel(mat.semester)}
                            </span>
                          </div>
                          <div className="ln-mat-meta-item">
                            <span className="ln-mat-meta-label">Dung lượng &amp; Số trang</span>
                            <span className="ln-mat-meta-value ln-num">
                              {formatBytes(mat.sizeBytes)} ·{' '}
                              {mat.pageCount !== null
                                ? `${mat.pageCount} trang`
                                : 'Chưa rõ số trang'}
                            </span>
                          </div>
                          <div className="ln-mat-meta-item">
                            <span className="ln-mat-meta-label">SHA-256 (rút gọn)</span>
                            <span className="ln-mat-meta-value">
                              <button
                                type="button"
                                className="ln-copy-btn"
                                onClick={() => {
                                  void handleCopySha(copyKey, mat.sha256, mat.materialId);
                                }}
                                title={`Sao chép đầy đủ SHA-256: ${mat.sha256}`}
                                aria-label={`Sao chép mã SHA-256 của ${mat.materialId}`}
                              >
                                <span>{shortSha}</span>
                                {isCopied ? (
                                  <Check size={12} aria-hidden="true" />
                                ) : (
                                  <Copy size={12} aria-hidden="true" />
                                )}
                              </button>
                            </span>
                          </div>
                          <div className="ln-mat-meta-item">
                            <span className="ln-mat-meta-label">Đáp án</span>
                            <span className="ln-mat-meta-value">
                              <span className={`ln-chip ${answersMeta.chipClass}`}>
                                {answersMeta.label}
                              </span>
                            </span>
                          </div>
                          <div className="ln-mat-meta-item">
                            <span className="ln-mat-meta-label">Text layer</span>
                            <span className="ln-mat-meta-value">
                              <span className={`ln-chip ${textMeta.chipClass}`}>
                                {textMeta.label}
                              </span>
                            </span>
                          </div>
                        </div>

                        {/* Duplicate Alias Indicators */}
                        {(mat.duplicateOf || mat.duplicateAliases.length > 0 || mat.nearDuplicateNote) && (
                          <div className="ln-mat-badges">
                            {mat.duplicateOf && (
                              <Link
                                to={routes.subjectMaterial(subjectId, mat.duplicateOf, {
                                  returnTo: currentReturnTo,
                                  returnLabel: 'Thư viện học liệu',
                                })}
                                className="ln-chip ln-chip--warning ln-chip--link"
                              >
                                <Copy size={12} aria-hidden="true" />
                                <span>
                                  Trùng byte (SHA-256) với bản chính {mat.duplicateOf}
                                  {canonicalMat
                                    ? ` (${normalizeNfc(canonicalMat.originalFilename)})`
                                    : ''}
                                </span>
                              </Link>
                            )}
                            {mat.duplicateAliases.length > 0 && (
                              <span className="ln-chip ln-chip--info">
                                <Copy size={12} aria-hidden="true" />
                                <span>
                                  Có {mat.duplicateAliases.length} bản sao trùng byte:{' '}
                                  {mat.duplicateAliases.join(', ')}
                                </span>
                              </span>
                            )}
                            {mat.nearDuplicateNote && (
                              <span className="ln-chip ln-chip--neutral">
                                <Info size={12} aria-hidden="true" />
                                <span>Gần trùng: {mat.nearDuplicateNote}</span>
                              </span>
                            )}
                          </div>
                        )}

                        {mat.contentNotes && (
                          <p className="ln-mat-note">{mat.contentNotes}</p>
                        )}

                        {/* Footer: Resume reading + Actions */}
                        <div className="ln-mat-footer">
                          <div className="ln-mat-footer__left">
                            {isPdf && reading && (
                              <Link
                                to={viewerHref}
                                className="ln-chip ln-chip--accent ln-chip--link"
                                title={`Mở lại trang ${reading.lastPage} (cập nhật ${formatDateVi(new Date(reading.updatedAt))})`}
                              >
                                <BookOpen size={12} aria-hidden="true" />
                                <span>
                                  Đọc tiếp trang {reading.lastPage}
                                  {reading.totalPages
                                    ? ` / ${reading.totalPages}`
                                    : mat.pageCount
                                      ? ` / ${mat.pageCount}`
                                      : ''}
                                </span>
                              </Link>
                            )}

                            {!isPdf && (
                              <span className="ln-docx-notice">
                                <Info size={13} aria-hidden="true" />
                                <span>
                                  Xem trực tiếp trên trình duyệt chỉ hỗ trợ PDF — hãy tải tệp{' '}
                                  {extUpper} về máy để mở.
                                </span>
                              </span>
                            )}

                            {!access.viewable && (
                              <span
                                className={`ln-lock-hint ${isPrivacyHold ? 'ln-lock-hint--privacy' : ''}`}
                              >
                                <Lock size={13} aria-hidden="true" />
                                <span>{access.noteVi}</span>
                              </span>
                            )}
                          </div>

                          <div className="ln-mat-actions">
                            {isPdf ? (
                              access.viewable && access.url ? (
                                <>
                                  <Link
                                    to={viewerHref}
                                    className="ln-btn ln-btn--primary ln-btn--sm"
                                  >
                                    <BookOpen size={14} aria-hidden="true" />
                                    <span>
                                      {reading ? `Xem PDF (tr. ${reading.lastPage})` : 'Xem PDF'}
                                    </span>
                                  </Link>
                                  <a
                                    href={access.url}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    className="ln-btn ln-btn--sm"
                                  >
                                    <ExternalLink size={14} aria-hidden="true" />
                                    <span>Mở tab mới</span>
                                  </a>
                                  <a
                                    href={access.downloadUrl}
                                    download={originalFilename}
                                    className="ln-btn ln-btn--sm"
                                  >
                                    <Download size={14} aria-hidden="true" />
                                    <span>Tải xuống</span>
                                  </a>
                                </>
                              ) : (
                                <>
                                  <Link to={viewerHref} className="ln-btn ln-btn--sm">
                                    <Info size={14} aria-hidden="true" />
                                    <span>Chi tiết nguồn</span>
                                  </Link>
                                  {access.mode === 'RESTRICTED' &&
                                    access.canonicalMaterialId && (
                                      <Link
                                        to={routes.subjectMaterial(
                                          subjectId,
                                          access.canonicalMaterialId,
                                          {
                                            returnTo: currentReturnTo,
                                            returnLabel: 'Thư viện học liệu',
                                          },
                                        )}
                                        className="ln-btn ln-btn--tint ln-btn--sm"
                                      >
                                        <span>Mở bản chính</span>
                                      </Link>
                                    )}
                                </>
                              )
                            ) : (
                              <>
                                {access.viewable && access.downloadUrl ? (
                                  <a
                                    href={access.downloadUrl}
                                    download={originalFilename}
                                    className="ln-btn ln-btn--primary ln-btn--sm"
                                  >
                                    <Download size={14} aria-hidden="true" />
                                    <span>Tải {extUpper}</span>
                                  </a>
                                ) : (
                                  <span className="ln-btn ln-btn--sm" aria-disabled="true">
                                    <Lock size={14} aria-hidden="true" />
                                    <span>Chưa mở tải {extUpper}</span>
                                  </span>
                                )}
                                <Link to={viewerHref} className="ln-btn ln-btn--sm">
                                  <Info size={14} aria-hidden="true" />
                                  <span>Thông tin nguồn</span>
                                </Link>
                              </>
                            )}
                          </div>
                        </div>
                      </article>
                    );
                  })}
                </div>
              )}
            </>
          )}
        </>
      )}

      {/* Local Custom PDF Loader Section */}
      {showLocal && (
        <section
          id="local-pdf-loader"
          ref={localSectionRef}
          className="ln-local-section"
          aria-labelledby="local-pdf-heading"
        >
          <div className="ln-section__head">
            <h2 id="local-pdf-heading" className="ln-section__title">
              <HardDrive size={18} aria-hidden="true" />
              <span>Nạp PDF cá nhân — chỉ lưu trên trình duyệt</span>
            </h2>
            <span className="ln-section__sub">
              Gắn riêng cho học phần {subjectMeta.courseCode}
            </span>
          </div>

          <div className="ln-banner ln-banner--infra" role="note">
            <div className="ln-banner__body">
              <ShieldCheck
                size={18}
                className="ln-banner__icon"
                aria-hidden="true"
              />
              <div className="ln-banner__text">
                <span className="ln-banner__title">
                  Bảo mật &amp; lưu trữ hoàn toàn cục bộ
                </span>
                <span>
                  Tài liệu cá nhân chỉ lưu cục bộ trong IndexedDB của trình duyệt này — tuyệt đối
                  KHÔNG tải lên Cloudflare hay bất kỳ máy chủ nào. File sao lưu JSON cũng không đính
                  kèm nội dung nhị phân PDF để giữ dung lượng nhẹ.
                </span>
              </div>
            </div>
          </div>

          {storageReport && !storageReport.available && (
            <div className="ln-banner ln-banner--error" role="alert">
              <div className="ln-banner__body">
                <AlertTriangle
                  size={18}
                  className="ln-banner__icon"
                  aria-hidden="true"
                />
                <div className="ln-banner__text">
                  <span className="ln-banner__title">IndexedDB không khả dụng</span>
                  <span>
                    {storageReport.warningMessage ??
                      'Không thể lưu PDF cá nhân trong phiên duyệt web hiện tại.'}
                  </span>
                </div>
              </div>
            </div>
          )}

          {storageReport &&
            storageReport.available &&
            storageReport.usageBytes !== null &&
            storageReport.quotaBytes !== null && (
              <div className="ln-quota-row">
                <div className="ln-quota-row__top">
                  <span>
                    Dung lượng lưu trữ trình duyệt đã dùng:{' '}
                    <strong>{formatBytes(storageReport.usageBytes)}</strong> /{' '}
                    {formatBytes(storageReport.quotaBytes)} (
                    {(storageReport.usagePercent ?? 0).toFixed(1)}%)
                  </span>
                  <span>
                    PDF cá nhân (cả 3 môn): {storageReport.customPdfCount} tệp ·{' '}
                    {formatBytes(storageReport.customPdfBytes)}
                  </span>
                </div>
                <div
                  className="ln-quota-track"
                  role="progressbar"
                  aria-valuenow={Math.min(100, Math.round(storageReport.usagePercent ?? 0))}
                  aria-valuemin={0}
                  aria-valuemax={100}
                  aria-label="Mức sử dụng dung lượng trình duyệt"
                >
                  <div
                    className={`ln-quota-fill ${storageReport.lowQuotaWarning ? 'ln-quota-fill--warn' : ''}`}
                    style={{
                      width: `${Math.min(100, Math.max(1, storageReport.usagePercent ?? 0))}%`,
                    }}
                  />
                </div>
                {storageReport.lowQuotaWarning && storageReport.warningMessage && (
                  <div className="ln-banner ln-banner--warning" role="alert">
                    <div className="ln-banner__body">
                      <AlertTriangle
                        size={16}
                        className="ln-banner__icon"
                        aria-hidden="true"
                      />
                      <span>{storageReport.warningMessage}</span>
                    </div>
                  </div>
                )}
              </div>
            )}

          {/* Drag & Drop Zone */}
          <div
            className={[
              'ln-dropzone',
              dragActive ? 'ln-dropzone--active' : '',
              uploading ? 'ln-dropzone--busy' : '',
            ]
              .filter(Boolean)
              .join(' ')}
            role="button"
            tabIndex={0}
            aria-label="Chọn hoặc kéo thả tệp PDF cá nhân để nạp vào trình duyệt"
            onClick={() => {
              if (!uploading) fileInputRef.current?.click();
            }}
            onKeyDown={(e) => {
              if ((e.key === 'Enter' || e.key === ' ') && !uploading) {
                e.preventDefault();
                fileInputRef.current?.click();
              }
            }}
            onDragEnter={(e) => {
              e.preventDefault();
              e.stopPropagation();
              setDragActive(true);
            }}
            onDragOver={(e) => {
              e.preventDefault();
              e.stopPropagation();
              setDragActive(true);
            }}
            onDragLeave={(e) => {
              e.preventDefault();
              e.stopPropagation();
              setDragActive(false);
            }}
            onDrop={handleDrop}
          >
            <input
              id={fileInputId}
              ref={fileInputRef}
              type="file"
              accept=".pdf,application/pdf"
              className="sr-only"
              onChange={handleFileInputChange}
              disabled={uploading}
            />
            <Upload size={28} className="ln-dropzone__icon" aria-hidden="true" />
            <div className="ln-dropzone__title">
              {uploading
                ? 'Đang kiểm tra chữ ký PDF & lưu vào IndexedDB…'
                : 'Kéo thả tệp PDF vào đây hoặc nhấn để chọn từ máy'}
            </div>
            <p className="ln-dropzone__hint">
              Chỉ chấp nhận tệp <code>.pdf</code> hợp lệ (kiểm tra magic header <code>%PDF-</code>).
              Khuyến nghị &le; 50 MB mỗi tệp để đọc mượt trên mọi thiết bị.
            </p>
          </div>

          {uploadError && (
            <div className="ln-banner ln-banner--error" role="alert">
              <div className="ln-banner__body">
                <AlertTriangle
                  size={16}
                  className="ln-banner__icon"
                  aria-hidden="true"
                />
                <span>{uploadError}</span>
              </div>
              <button
                type="button"
                className="ln-btn ln-btn--ghost ln-btn--sm"
                onClick={() => setUploadError(null)}
                aria-label="Đóng thông báo lỗi"
              >
                <X size={14} aria-hidden="true" />
              </button>
            </div>
          )}

          {uploadNotice && (
            <div className="ln-banner ln-banner--success" role="status">
              <div className="ln-banner__body">
                <Check size={16} className="ln-banner__icon" aria-hidden="true" />
                <span>{uploadNotice}</span>
              </div>
              <button
                type="button"
                className="ln-btn ln-btn--ghost ln-btn--sm"
                onClick={() => setUploadNotice(null)}
                aria-label="Đóng thông báo"
              >
                <X size={14} aria-hidden="true" />
              </button>
            </div>
          )}

          {/* Stored Local PDFs List */}
          {localLoading ? (
            <LoadingSkeleton variant="block" height={72} />
          ) : localPdfs.length === 0 ? (
            <EmptyState
              compact
              icon={<FileText size={22} />}
              title={`Chưa có PDF cá nhân cho ${subjectMeta.courseCode}`}
              description="Khi bạn nạp bản slide, giáo trình hoặc đề thi riêng của môn này, tệp sẽ xuất hiện tại đây và mở được bằng trình xem PDF.js có ghi nhớ trang đang đọc."
            />
          ) : (
            <div className="ln-local-list">
              {localPdfs.map((pdf) => {
                const reading = readingMap[pdf.pdfId];
                const openHref = routes.subjectMaterial(subjectId, pdf.pdfId, {
                  custom: true,
                  page: reading?.lastPage,
                  returnTo: currentReturnTo,
                  returnLabel: 'Thư viện học liệu',
                });
                const copyKey = `local:${pdf.pdfId}`;
                return (
                  <div key={pdf.pdfId} className="ln-local-item">
                    <div className="ln-local-item__info">
                      <div className="ln-mat-title-row">
                        <PublicationBadge value="LOCAL_ONLY" size="sm" compact />
                        <span className="ln-local-item__name">
                          {normalizeNfc(pdf.fileName)}
                        </span>
                      </div>
                      <div className="ln-local-item__meta">
                        <span>{formatBytes(pdf.sizeBytes)}</span>
                        <span aria-hidden="true">·</span>
                        <span>Thêm ngày {formatDateVi(new Date(pdf.importedAt))}</span>
                        {pdf.pageCount && (
                          <>
                            <span aria-hidden="true">·</span>
                            <span>{pdf.pageCount} trang</span>
                          </>
                        )}
                        {pdf.sha256 && (
                          <>
                            <span aria-hidden="true">·</span>
                            <button
                              type="button"
                              className="ln-copy-btn"
                              onClick={() => {
                                if (pdf.sha256) {
                                  void handleCopySha(copyKey, pdf.sha256, pdf.fileName);
                                }
                              }}
                              title={`Sao chép SHA-256: ${pdf.sha256}`}
                            >
                              <span>{pdf.sha256.slice(0, 12)}</span>
                              {copiedKey === copyKey ? (
                                <Check size={11} aria-hidden="true" />
                              ) : (
                                <Copy size={11} aria-hidden="true" />
                              )}
                            </button>
                          </>
                        )}
                        {reading && (
                          <span className="ln-chip ln-chip--accent">
                            Đang đọc tr. {reading.lastPage}
                            {reading.totalPages ? `/${reading.totalPages}` : ''}
                          </span>
                        )}
                      </div>
                    </div>
                    <div className="ln-mat-actions">
                      <Link
                        to={openHref}
                        className="ln-btn ln-btn--primary ln-btn--sm"
                      >
                        <BookOpen size={14} aria-hidden="true" />
                        <span>
                          {reading ? `Mở xem (tr. ${reading.lastPage})` : 'Mở xem'}
                        </span>
                      </Link>
                      <button
                        type="button"
                        className="ln-btn ln-btn--danger ln-btn--sm"
                        onClick={() => setPendingDeletePdf(pdf)}
                      >
                        <Trash2 size={14} aria-hidden="true" />
                        <span>Xóa</span>
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </section>
      )}

      {/* Large PDF / Tight Quota Confirmation Modal */}
      <ConfirmModal
        open={pendingLargePdf !== null}
        title="Cảnh báo dung lượng PDF cá nhân"
        tone="warning"
        confirmLabel="Vẫn lưu vào trình duyệt"
        cancelLabel="Hủy"
        initialFocus="cancel"
        description={
          pendingLargePdf
            ? `Bạn sắp lưu tệp "${pendingLargePdf.normalizedName}" (${formatBytes(pendingLargePdf.file.size)}) vào IndexedDB cục bộ.`
            : undefined
        }
        onConfirm={() => {
          void handleConfirmLargePdf();
        }}
        onCancel={() => setPendingLargePdf(null)}
      >
        {pendingLargePdf && (
          <ul className="ln-option-list">
            {pendingLargePdf.reasons.map((reason, idx) => (
              <li key={idx} className="ln-option-item">
                <AlertTriangle size={15} aria-hidden="true" />
                <span>{reason}</span>
              </li>
            ))}
          </ul>
        )}
      </ConfirmModal>

      {/* Delete Local PDF Confirmation Modal */}
      <ConfirmModal
        open={pendingDeletePdf !== null}
        title="Xóa PDF cá nhân khỏi trình duyệt?"
        tone="danger"
        confirmLabel="Xóa tệp này"
        cancelLabel="Giữ lại"
        initialFocus="cancel"
        loading={deletingPdf}
        description={
          pendingDeletePdf
            ? `Tệp "${pendingDeletePdf.fileName}" (${formatBytes(pendingDeletePdf.sizeBytes)}) và tiến độ đọc của tệp này sẽ bị xóa khỏi IndexedDB trên trình duyệt này. Tệp gốc trên máy tính của bạn không bị ảnh hưởng.`
            : undefined
        }
        onConfirm={() => {
          void handleConfirmDeletePdf();
        }}
        onCancel={() => {
          if (!deletingPdf) setPendingDeletePdf(null);
        }}
      />
    </div>
  );
}
