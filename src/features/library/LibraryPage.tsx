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
  Check,
  FileText,
  RefreshCw,
  Search,
  SlidersHorizontal,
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
import { SectionTabs, type SectionTabItem } from '@/components/SectionTabs';
import { resolveMaterialAccess } from '@/core/engine/packLoader';
import {
  SUBJECT_REGISTRY,
  type Chapter,
  type CustomPdfMetadata,
  type MaterialClassification,
  type MaterialHasAnswers,
  type MaterialRecord,
  type ReadingProgressRecord,
  type SubjectId,
  type SubjectPack,
} from '@/core/types';
import {
  createRuntimeId,
  formatBytes,
  formatDateVi,
  matchesVietnameseSearch,
  normalizeNfc,
} from '@/core/utils';
import { stripSubjectPrefix } from '@/core/utils/studentText';
import {
  checkStorageHealth,
  db,
  deleteCustomPdf,
  saveCustomPdf,
  toCustomPdfMetadata,
  type StorageHealthReport,
} from '@/storage/db';
import '../library-notes.css';

const PAGE_SIZE = 20;
const LARGE_PDF_WARNING_BYTES = 50 * 1024 * 1024;
const PDF_MAGIC = [0x25, 0x50, 0x44, 0x46, 0x2d] as const;

type LibraryViewTab = 'official' | 'local';

type CategoryFilterKey =
  | 'ALL'
  | 'SLIDE'
  | 'ORIGINAL_FINAL_EXAM'
  | 'SAMPLE_EXAM'
  | 'MIDTERM_EXAM'
  | 'LMS_QUIZ'
  | 'ANSWERS'
  | 'EXERCISE_OR_LAB'
  | 'TEXTBOOK_OR_CHAPTER'
  | 'SUMMARY_NOTES'
  | 'OTHER';

type AnswersFilterKey = 'ALL' | 'HAS_ANY' | MaterialHasAnswers;
type AvailabilityFilterKey = 'ALL' | 'VIEWABLE' | 'RESTRICTED';

const CATEGORY_OPTIONS: readonly { key: CategoryFilterKey; label: string }[] = [
  { key: 'ALL', label: 'Tất cả' },
  { key: 'SLIDE', label: 'Slide' },
  { key: 'ORIGINAL_FINAL_EXAM', label: 'Đề thi' },
  { key: 'SAMPLE_EXAM', label: 'Đề mẫu' },
  { key: 'MIDTERM_EXAM', label: 'Giữa kỳ' },
  { key: 'LMS_QUIZ', label: 'Quiz LMS' },
  { key: 'ANSWERS', label: 'Đáp án' },
  { key: 'EXERCISE_OR_LAB', label: 'Bài tập' },
  { key: 'TEXTBOOK_OR_CHAPTER', label: 'Giáo trình' },
  { key: 'SUMMARY_NOTES', label: 'Tóm tắt' },
  { key: 'OTHER', label: 'Khác' },
];

const TYPE_SHORT_LABELS: Record<MaterialClassification, string> = {
  SLIDE: 'Slide',
  ORIGINAL_FINAL_EXAM: 'Đề thi',
  SAMPLE_EXAM: 'Đề mẫu',
  MIDTERM_EXAM: 'Giữa kỳ',
  LMS_QUIZ: 'Quiz LMS',
  QUIZ_ANSWER_KEY: 'Đáp án',
  ANSWER_KEY: 'Đáp án',
  EXERCISE_OR_LAB: 'Bài tập',
  TEXTBOOK_OR_CHAPTER: 'Giáo trình',
  SUMMARY_NOTES: 'Tóm tắt',
  SYLLABUS_OR_ADMIN: 'Đề cương',
  LOCAL_USER_PDF: 'PDF cá nhân',
};

function mapClassificationToCategory(cls: MaterialClassification): CategoryFilterKey {
  switch (cls) {
    case 'SLIDE':
      return 'SLIDE';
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
    case 'EXERCISE_OR_LAB':
      return 'EXERCISE_OR_LAB';
    case 'TEXTBOOK_OR_CHAPTER':
      return 'TEXTBOOK_OR_CHAPTER';
    case 'SUMMARY_NOTES':
      return 'SUMMARY_NOTES';
    case 'SYLLABUS_OR_ADMIN':
    case 'LOCAL_USER_PDF':
      return 'OTHER';
  }
}

function formatSemesterLabel(semester: string | null | undefined): string {
  if (!semester) return 'Chưa gắn học kỳ';
  const trimmed = semester.trim();
  if (/^\d{5}$/.test(trimmed)) {
    return `HK ${trimmed.slice(0, 4)}.${trimmed.slice(4)}`;
  }
  return `HK ${trimmed}`;
}

function formatStudentStorageMessage(message: string): string {
  return message
    .replace(/\bIndexedDB\b/gi, 'bộ nhớ trình duyệt')
    .replace(/\bKiB\b/g, 'KB')
    .replace(/\bMiB\b/g, 'MB')
    .replace(/\bGiB\b/g, 'GB')
    .replace(/\bbinary PDF\b/gi, 'tệp PDF')
    .replace(/nhị phân PDF/gi, 'tệp PDF');
}

function formatChapterSummary(chapters: readonly Chapter[]): string | null {
  if (chapters.length === 0) return null;
  if (chapters.length === 1) {
    const first = chapters[0]!;
    return `${first.code}: ${first.title}`;
  }
  if (chapters.length === 2) {
    return `${chapters[0]!.code}, ${chapters[1]!.code}`;
  }
  return `${chapters[0]!.code}, ${chapters[1]!.code} +${chapters.length - 2}`;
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

async function computeFileDigest(file: File): Promise<string | undefined> {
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
  const filterPanelId = useId();
  const chapterSelectId = useId();
  const semesterSelectId = useId();
  const answersSelectId = useId();
  const availabilitySelectId = useId();
  const fileInputId = useId();

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const localLoadReqRef = useRef(0);

  const [viewTab, setViewTab] = useState<LibraryViewTab>(() =>
    searchParams.get('tab') === 'local' ? 'local' : 'official',
  );
  const [searchQuery, setSearchQuery] = useState('');
  const [categoryFilter, setCategoryFilter] = useState<CategoryFilterKey>('ALL');
  const [chapterFilter, setChapterFilter] = useState<string>('ALL');
  const [semesterFilter, setSemesterFilter] = useState<string>('ALL');
  const [answersFilter, setAnswersFilter] = useState<AnswersFilterKey>('ALL');
  const [availabilityFilter, setAvailabilityFilter] = useState<AvailabilityFilterKey>('ALL');
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [visibleCount, setVisibleCount] = useState(PAGE_SIZE);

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

  // Strict subject isolation: reset all filters & transient states on subject switch
  useEffect(() => {
    setSearchQuery('');
    setCategoryFilter('ALL');
    setChapterFilter('ALL');
    setSemesterFilter('ALL');
    setAnswersFilter('ALL');
    setAvailabilityFilter('ALL');
    setFiltersOpen(false);
    setVisibleCount(PAGE_SIZE);
    setUploadError(null);
    setUploadNotice(null);
    setPendingLargePdf(null);
    setPendingDeletePdf(null);
    setReadingMap({});
    setLocalPdfs([]);
  }, [subjectId]);

  // Reset pagination whenever filters or query change
  useEffect(() => {
    setVisibleCount(PAGE_SIZE);
  }, [searchQuery, categoryFilter, chapterFilter, semesterFilter, answersFilter, availabilityFilter]);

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
    const classificationRank: Partial<Record<MaterialRecord['contentClassification'], number>> = {
      SLIDE: 0,
      TEXTBOOK_OR_CHAPTER: 1,
      SUMMARY_NOTES: 2,
      ORIGINAL_FINAL_EXAM: 3,
      SAMPLE_EXAM: 4,
      LMS_QUIZ: 5,
      EXERCISE_OR_LAB: 6,
      ANSWER_KEY: 7,
      QUIZ_ANSWER_KEY: 7,
    };
    const isExternalMaterial = (m: MaterialRecord, cleanTitle: string): boolean =>
      /^\[external\b/i.test(cleanTitle.trim()) ||
      /\b(external|uet-vnu|ptit|tdtu|hcmut|trường ngoài)\b/i.test(m.displayTitle);

    return pack.materials
      .filter((m) => m.subjectId === subjectId)
      .slice()
      .sort((a, b) => {
        const titleA = stripSubjectPrefix(normalizeNfc(a.displayTitle), subjectId);
        const titleB = stripSubjectPrefix(normalizeNfc(b.displayTitle), subjectId);
        const extA = isExternalMaterial(a, titleA) ? 1 : 0;
        const extB = isExternalMaterial(b, titleB) ? 1 : 0;
        if (extA !== extB) return extA - extB;

        const rankA = classificationRank[a.contentClassification] ?? 9;
        const rankB = classificationRank[b.contentClassification] ?? 9;
        if (rankA !== rankB) return rankA - rankB;

        const cmp = titleA.localeCompare(titleB, 'vi', {
          numeric: true,
          sensitivity: 'base',
        });
        return cmp !== 0 ? cmp : a.materialId.localeCompare(b.materialId);
      });
  }, [pack, subjectId]);

  // Map each materialId to its sorted related chapters using chapter, topic, lesson, and material links
  const { materialChaptersMap, chapterOptions } = useMemo(() => {
    const chaptersMap = new Map<string, Chapter[]>();
    if (!pack || !subjectId) {
      return { materialChaptersMap: chaptersMap, chapterOptions: [] as Chapter[] };
    }

    const orderedChapters = pack.chapters
      .filter((ch) => ch.subjectId === subjectId)
      .slice()
      .sort((a, b) => a.order - b.order);
    const chapterById = new Map<string, Chapter>(orderedChapters.map((ch) => [ch.id, ch]));
    const idsByMaterial = new Map<string, Set<string>>();

    const link = (matId: string, chId: string) => {
      if (!chapterById.has(chId)) return;
      let set = idsByMaterial.get(matId);
      if (!set) {
        set = new Set<string>();
        idsByMaterial.set(matId, set);
      }
      set.add(chId);
    };

    for (const m of materials) {
      for (const chId of m.chapterIds ?? []) {
        link(m.materialId, chId);
      }
    }
    for (const ch of orderedChapters) {
      for (const ref of ch.sourceRefs ?? []) {
        link(ref.materialId, ch.id);
      }
      for (const topic of ch.topics ?? []) {
        for (const ref of topic.sourceRefs ?? []) {
          link(ref.materialId, ch.id);
        }
      }
    }
    for (const les of pack.lessons) {
      if (les.subjectId !== subjectId) continue;
      for (const ref of les.sourceRefs) {
        link(ref.materialId, les.chapterId);
      }
    }

    const usedChapterIds = new Set<string>();
    for (const [matId, chIds] of idsByMaterial.entries()) {
      const resolved = Array.from(chIds)
        .map((id) => chapterById.get(id)!)
        .sort((a, b) => a.order - b.order);
      chaptersMap.set(matId, resolved);
      for (const ch of resolved) {
        usedChapterIds.add(ch.id);
      }
    }

    return {
      materialChaptersMap: chaptersMap,
      chapterOptions: orderedChapters.filter((ch) => usedChapterIds.has(ch.id)),
    };
  }, [pack, subjectId, materials]);

  // Precompute publication-gate access state for every material without relaxing restrictions
  const accessByMaterialId = useMemo(() => {
    const byId = new Map(materials.map((m) => [m.materialId, m]));
    const map = new Map<string, ReturnType<typeof resolveMaterialAccess>>();
    for (const m of materials) {
      map.set(m.materialId, resolveMaterialAccess(m, { materialsById: byId }));
    }
    return map;
  }, [materials]);

  const semesterOptions = useMemo(() => {
    const set = new Set<string>();
    for (const m of materials) {
      if (m.semester && m.semester.trim().length > 0) {
        set.add(m.semester.trim());
      }
    }
    return Array.from(set).sort((a, b) => b.localeCompare(a));
  }, [materials]);

  const visibleCategoryOptions = useMemo(() => {
    const counts: Record<CategoryFilterKey, number> = {
      ALL: materials.length,
      SLIDE: 0,
      ORIGINAL_FINAL_EXAM: 0,
      SAMPLE_EXAM: 0,
      MIDTERM_EXAM: 0,
      LMS_QUIZ: 0,
      ANSWERS: 0,
      EXERCISE_OR_LAB: 0,
      TEXTBOOK_OR_CHAPTER: 0,
      SUMMARY_NOTES: 0,
      OTHER: 0,
    };
    for (const m of materials) {
      counts[mapClassificationToCategory(m.contentClassification)] += 1;
    }
    return CATEGORY_OPTIONS.filter((opt) => counts[opt.key] > 0).map((opt) => ({
      ...opt,
      count: counts[opt.key],
    }));
  }, [materials]);

  const filteredMaterials = useMemo(() => {
    const query = searchQuery.trim();
    return materials.filter((m) => {
      if (
        categoryFilter !== 'ALL' &&
        mapClassificationToCategory(m.contentClassification) !== categoryFilter
      ) {
        return false;
      }
      const linkedChapters = materialChaptersMap.get(m.materialId) ?? [];
      if (chapterFilter !== 'ALL' && !linkedChapters.some((ch) => ch.id === chapterFilter)) {
        return false;
      }
      if (semesterFilter !== 'ALL' && (m.semester ?? '').trim() !== semesterFilter) {
        return false;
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
      if (availabilityFilter !== 'ALL') {
        const viewable = accessByMaterialId.get(m.materialId)?.viewable ?? false;
        if (availabilityFilter === 'VIEWABLE' && !viewable) return false;
        if (availabilityFilter === 'RESTRICTED' && viewable) return false;
      }
      if (query.length > 0) {
        const cleanTitle = stripSubjectPrefix(normalizeNfc(m.displayTitle), subjectId);
        const haystack = [
          cleanTitle,
          normalizeNfc(m.originalFilename),
          TYPE_SHORT_LABELS[m.contentClassification],
          m.semester ? formatSemesterLabel(m.semester) : '',
          ...linkedChapters.map((ch) => `${ch.code} ${ch.title}`),
        ].join(' ');
        if (!matchesVietnameseSearch(haystack, query)) {
          return false;
        }
      }
      return true;
    });
  }, [
    materials,
    categoryFilter,
    chapterFilter,
    semesterFilter,
    answersFilter,
    availabilityFilter,
    searchQuery,
    materialChaptersMap,
    accessByMaterialId,
    subjectId,
  ]);

  const activeAdvancedCount =
    (chapterFilter !== 'ALL' ? 1 : 0) +
    (semesterFilter !== 'ALL' ? 1 : 0) +
    (answersFilter !== 'ALL' ? 1 : 0) +
    (availabilityFilter !== 'ALL' ? 1 : 0);

  const hasAnyFilter =
    activeAdvancedCount > 0 || categoryFilter !== 'ALL' || searchQuery.trim().length > 0;

  const resetAdvancedFilters = useCallback(() => {
    setChapterFilter('ALL');
    setSemesterFilter('ALL');
    setAnswersFilter('ALL');
    setAvailabilityFilter('ALL');
  }, []);

  const resetAllFilters = useCallback(() => {
    setSearchQuery('');
    setCategoryFilter('ALL');
    resetAdvancedFilters();
  }, [resetAdvancedFilters]);

  const handleTabChange = useCallback(
    (next: LibraryViewTab) => {
      setViewTab(next);
      const nextParams = new URLSearchParams(searchParams);
      if (next === 'official') {
        nextParams.delete('tab');
      } else {
        nextParams.set('tab', 'local');
      }
      setSearchParams(nextParams, { replace: true });
    },
    [searchParams, setSearchParams],
  );

  const persistValidatedPdf = useCallback(
    async (file: File, normalizedName: string) => {
      if (!subjectId) return;
      setUploading(true);
      setUploadError(null);
      setUploadNotice(null);
      try {
        const digest = await computeFileDigest(file);
        const existingForSubject = await db.customPdfs
          .where('subjectId')
          .equals(subjectId)
          .toArray();

        if (digest) {
          const sameContent = existingForSubject.find((r) => r.sha256 === digest);
          if (sameContent) {
            setUploadNotice(
              `Tệp "${normalizedName}" đã có sẵn trong danh sách với tên "${sameContent.fileName}".`,
            );
            pushToast({
              tone: 'info',
              title: 'Tệp PDF đã tồn tại',
              description: `Trùng nội dung với "${sameContent.fileName}".`,
            });
            return;
          }
        }

        const sameNameDiffContent = existingForSubject.find(
          (r) =>
            normalizeNfc(r.fileName).toLowerCase() === normalizedName.toLowerCase() &&
            (!digest || !r.sha256 || r.sha256 !== digest),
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
          ...(digest ? { sha256: digest } : {}),
          pageCount: null,
          blob: typedBlob,
          importedAt: now,
          updatedAt: now,
        });

        await Promise.all([loadLocalRecords(), refreshStorageHealth()]);
        bumpDataVersion();

        setUploadNotice(
          sameNameDiffContent
            ? `Đã lưu "${normalizedName}" (${formatBytes(typedBlob.size)}). Nội dung khác với tệp cùng tên trước đó nên cả hai bản đều được giữ lại.`
            : `Đã thêm "${normalizedName}" (${formatBytes(typedBlob.size)}) vào trình duyệt.`,
        );
        pushToast({
          tone: 'success',
          title: 'Đã thêm PDF cá nhân',
          description: `"${normalizedName}" chỉ lưu trên trình duyệt của bạn.`,
        });
      } catch (err) {
        const message = err instanceof Error ? err.message : '';
        const isQuota =
          /quota|storage|disk|space/i.test(message) ||
          (err instanceof DOMException && err.name === 'QuotaExceededError');
        setUploadError(
          isQuota
            ? 'Bộ nhớ trình duyệt không đủ chỗ. Hãy xóa bớt tệp PDF cá nhân cũ rồi thử lại.'
            : 'Không thể lưu tệp PDF lúc này. Vui lòng thử lại.',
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
        setUploadError(`Tệp "${normalizedName}" không phải định dạng PDF.`);
        return;
      }

      if (file.size === 0) {
        setUploadError(`Tệp "${normalizedName}" đang trống (0 byte).`);
        return;
      }

      const validHeader = await hasPdfMagicHeader(file);
      if (!validHeader) {
        setUploadError(
          `Tệp "${normalizedName}" không phải tệp PDF hợp lệ hoặc đang bị hỏng.`,
        );
        return;
      }

      const health = await checkStorageHealth();
      setStorageReport(health);

      if (!health.available) {
        setUploadError(
          'Trình duyệt hiện không cho phép lưu tài liệu (có thể bạn đang mở chế độ ẩn danh).',
        );
        return;
      }

      const warnings: string[] = [];
      if (file.size > LARGE_PDF_WARNING_BYTES) {
        warnings.push(
          `Tệp có dung lượng ${formatBytes(file.size)} (lớn hơn 50 MB), có thể mở chậm trên điện thoại.`,
        );
      }
      if (health.lowQuotaWarning) {
        warnings.push(
          `Bộ nhớ trình duyệt hiện đã dùng ${health.usagePercent?.toFixed(1) ?? '>85'}% dung lượng cho phép.`,
        );
      } else if (
        health.usageBytes !== null &&
        health.quotaBytes !== null &&
        (health.usageBytes + file.size) / health.quotaBytes >= 0.85
      ) {
        const projected =
          Math.round(((health.usageBytes + file.size) / health.quotaBytes) * 1000) / 10;
        warnings.push(
          `Sau khi thêm tệp này, bộ nhớ trình duyệt sẽ dùng khoảng ${projected}% dung lượng cho phép.`,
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
    (e: DragEvent<HTMLLabelElement>) => {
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
        description: `Đã gỡ "${pendingDeletePdf.fileName}" khỏi trình duyệt.`,
      });
      setPendingDeletePdf(null);
    } catch {
      pushToast({
        tone: 'error',
        title: 'Không thể xóa tệp PDF',
        description: 'Vui lòng thử lại.',
      });
    } finally {
      setDeletingPdf(false);
    }
  }, [pendingDeletePdf, loadLocalRecords, refreshStorageHealth, bumpDataVersion, pushToast]);

  if (!subjectId) {
    return (
      <div className="ln-page ln-lib-page">
        <div className="ln-viewer-centered">
          <h1 className="ln-lib-title">Không tìm thấy học phần</h1>
          <p className="ln-lib-subtitle">
            Mã học phần không hợp lệ. Vui lòng quay về trang chủ để chọn IT3190, IT3180, IT3120 hoặc IT3100.
          </p>
          <div>
            <Link to={routes.home()} className="ln-btn ln-btn--primary">
              Về trang chủ
            </Link>
          </div>
        </div>
      </div>
    );
  }

  const subjectMeta = SUBJECT_REGISTRY[subjectId];
  const currentReturnTo = `${location.pathname}${location.search}`;
  const visibleMaterials = filteredMaterials.slice(0, visibleCount);
  const remainingCount = filteredMaterials.length - visibleMaterials.length;

  const mobileSectionItems: readonly SectionTabItem[] = [
    {
      id: 'knowledge',
      label: 'Bài học',
      to: routes.subjectKnowledge(subjectId),
      active: false,
      mobileOnly: true,
    },
    {
      id: 'cheatsheet',
      label: 'Tóm tắt in',
      to: routes.subjectCheatsheet(subjectId),
      active: false,
      mobileOnly: true,
    },
    {
      id: 'library',
      label: 'Học liệu',
      to: routes.subjectLibrary(subjectId),
      active: true,
      mobileOnly: true,
    },
  ];

  return (
    <div className="ln-page ln-lib-page">
      <SectionTabs
        className="ln-mobile-tabs"
        ariaLabel="Điều hướng mục học kiến thức"
        items={mobileSectionItems}
      />

      <header className="ln-lib-header">
        <h1 className="ln-lib-title">Học liệu</h1>
        <p className="ln-lib-subtitle">
          {subjectMeta.courseCode} · {subjectMeta.nameVi}
        </p>
      </header>

      <div className="ln-lib-tabs" role="tablist" aria-label="Nguồn tài liệu">
        <button
          type="button"
          role="tab"
          aria-selected={viewTab === 'official'}
          className={`ln-lib-tab ${viewTab === 'official' ? 'is-active' : ''}`}
          onClick={() => handleTabChange('official')}
        >
          <span>Tài liệu môn học</span>
          <span className="ln-lib-tab__count">{materials.length}</span>
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={viewTab === 'local'}
          className={`ln-lib-tab ${viewTab === 'local' ? 'is-active' : ''}`}
          onClick={() => handleTabChange('local')}
        >
          <span>PDF cá nhân</span>
          <span className="ln-lib-tab__count">{localPdfs.length}</span>
        </button>
      </div>

      {viewTab === 'official' ? (
        <section className="ln-lib-panel" role="tabpanel" aria-label="Tài liệu môn học">
          {loading ? (
            <div className="ln-lib-skeleton" aria-label="Đang tải danh sách tài liệu">
              <LoadingSkeleton variant="block" height={52} />
              <LoadingSkeleton variant="block" height={52} />
              <LoadingSkeleton variant="block" height={52} />
              <LoadingSkeleton variant="block" height={52} />
            </div>
          ) : error ? (
            <EmptyState
              icon={<AlertTriangle size={24} />}
              title="Chưa thể tải danh sách tài liệu"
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
              <div className="ln-lib-controls">
                <div className="ln-lib-search-row">
                  <div className="ln-search-wrap">
                    <Search size={16} className="ln-search-icon" aria-hidden="true" />
                    <label htmlFor={searchInputId} className="sr-only">
                      Tìm tài liệu
                    </label>
                    <input
                      id={searchInputId}
                      type="search"
                      className="ln-search-input"
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      placeholder="Tìm tên slide, đề thi hoặc chương…"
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

                  <button
                    type="button"
                    className={`ln-btn ln-lib-filter-btn ${filtersOpen || activeAdvancedCount > 0 ? 'ln-btn--tint' : ''}`}
                    aria-expanded={filtersOpen}
                    aria-controls={filterPanelId}
                    onClick={() => setFiltersOpen((prev) => !prev)}
                  >
                    <SlidersHorizontal size={15} aria-hidden="true" />
                    <span>
                      Bộ lọc{activeAdvancedCount > 0 ? ` (${activeAdvancedCount})` : ''}
                    </span>
                  </button>
                </div>

                {visibleCategoryOptions.length > 1 && (
                  <div className="ln-lib-chips" role="group" aria-label="Loại tài liệu">
                    {visibleCategoryOptions.map((opt) => {
                      const active = categoryFilter === opt.key;
                      return (
                        <button
                          key={opt.key}
                          type="button"
                          aria-pressed={active}
                          className={`ln-lib-chip ${active ? 'is-active' : ''}`}
                          onClick={() => setCategoryFilter(opt.key)}
                        >
                          <span>{opt.label}</span>
                          <span className="ln-lib-chip__count">{opt.count}</span>
                        </button>
                      );
                    })}
                  </div>
                )}

                {filtersOpen && (
                  <div id={filterPanelId} className="ln-lib-filters">
                    <div className="ln-lib-filters__grid">
                      {chapterOptions.length > 0 && (
                        <div className="ln-field">
                          <label htmlFor={chapterSelectId} className="ln-label">
                            Chương
                          </label>
                          <select
                            id={chapterSelectId}
                            className="ln-select"
                            value={chapterFilter}
                            onChange={(e) => setChapterFilter(e.target.value)}
                          >
                            <option value="ALL">Tất cả chương</option>
                            {chapterOptions.map((ch) => (
                              <option key={ch.id} value={ch.id}>
                                {ch.code}: {ch.title}
                              </option>
                            ))}
                          </select>
                        </div>
                      )}

                      {semesterOptions.length > 0 && (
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
                            {semesterOptions.map((sem) => (
                              <option key={sem} value={sem}>
                                {formatSemesterLabel(sem)}
                              </option>
                            ))}
                          </select>
                        </div>
                      )}

                      <div className="ln-field">
                        <label htmlFor={answersSelectId} className="ln-label">
                          Đáp án
                        </label>
                        <select
                          id={answersSelectId}
                          className="ln-select"
                          value={answersFilter}
                          onChange={(e) => setAnswersFilter(e.target.value as AnswersFilterKey)}
                        >
                          <option value="ALL">Tất cả</option>
                          <option value="HAS_ANY">Có đáp án</option>
                          <option value="OFFICIAL">Đáp án chính thức</option>
                          <option value="EMBEDDED_IN_QUIZ">Kèm trong quiz</option>
                          <option value="COMMUNITY_OR_STUDENT">Đáp án tham khảo</option>
                          <option value="NONE">Không kèm đáp án</option>
                        </select>
                      </div>

                      <div className="ln-field">
                        <label htmlFor={availabilitySelectId} className="ln-label">
                          Trạng thái mở
                        </label>
                        <select
                          id={availabilitySelectId}
                          className="ln-select"
                          value={availabilityFilter}
                          onChange={(e) =>
                            setAvailabilityFilter(e.target.value as AvailabilityFilterKey)
                          }
                        >
                          <option value="ALL">Tất cả</option>
                          <option value="VIEWABLE">Mở trực tuyến</option>
                          <option value="RESTRICTED">Chưa mở trực tuyến</option>
                        </select>
                      </div>
                    </div>

                    {activeAdvancedCount > 0 && (
                      <div className="ln-lib-filters__foot">
                        <button
                          type="button"
                          className="ln-btn ln-btn--ghost ln-btn--sm"
                          onClick={resetAdvancedFilters}
                        >
                          Đặt lại bộ lọc
                        </button>
                      </div>
                    )}
                  </div>
                )}
              </div>

              {filteredMaterials.length === 0 ? (
                <EmptyState
                  compact
                  icon={<FileText size={22} />}
                  title="Không có tài liệu phù hợp"
                  description={
                    hasAnyFilter
                      ? 'Thử đổi từ khóa hoặc xóa bớt bộ lọc đang chọn.'
                      : 'Học phần này chưa có tài liệu nào.'
                  }
                  action={
                    hasAnyFilter ? (
                      <button
                        type="button"
                        className="ln-btn ln-btn--sm"
                        onClick={resetAllFilters}
                      >
                        Xóa bộ lọc
                      </button>
                    ) : undefined
                  }
                />
              ) : (
                <>
                  <ul className="ln-lib-list" aria-label="Danh sách tài liệu môn học">
                    {visibleMaterials.map((m) => {
                      const cleanTitle = stripSubjectPrefix(normalizeNfc(m.displayTitle), subjectId);
                      const typeLabel = TYPE_SHORT_LABELS[m.contentClassification];
                      const chapterSummary = formatChapterSummary(
                        materialChaptersMap.get(m.materialId) ?? [],
                      );
                      const pageText =
                        m.pageCount !== null && m.pageCount > 0 ? `${m.pageCount} trang` : null;
                      const viewable = accessByMaterialId.get(m.materialId)?.viewable ?? false;
                      const reading = readingMap[m.materialId];
                      const openHref = routes.subjectMaterial(subjectId, m.materialId, {
                        page: reading?.lastPage,
                        returnTo: currentReturnTo,
                        returnLabel: 'Học liệu',
                      });

                      const metaParts = [typeLabel, chapterSummary, pageText].filter(
                        (part): part is string => Boolean(part),
                      );

                      return (
                        <li key={m.materialId} className="ln-lib-row">
                          <div className="ln-lib-row__main">
                            <span className="ln-lib-row__title">{cleanTitle}</span>
                            <span className="ln-lib-row__meta">
                              {metaParts.join(' · ')}
                            </span>
                          </div>
                          <div className="ln-lib-row__aside">
                            {!viewable && (
                              <span className="ln-lib-row__status">Chưa mở trực tuyến</span>
                            )}
                            <Link
                              to={openHref}
                              className="ln-lib-open"
                              aria-label={`Mở ${cleanTitle}`}
                            >
                              Mở
                            </Link>
                          </div>
                        </li>
                      );
                    })}
                  </ul>

                  {remainingCount > 0 && (
                    <div className="ln-lib-more">
                      <span className="ln-lib-more__count">
                        Hiển thị {visibleMaterials.length} / {filteredMaterials.length} tài liệu
                      </span>
                      <button
                        type="button"
                        className="ln-btn ln-btn--sm"
                        onClick={() => setVisibleCount((prev) => prev + PAGE_SIZE)}
                      >
                        Xem thêm tài liệu
                      </button>
                    </div>
                  )}
                </>
              )}
            </>
          )}
        </section>
      ) : (
        <section className="ln-lib-panel ln-lib-local" role="tabpanel" aria-label="PDF cá nhân">
          <p className="ln-lib-local__note">
            Tài liệu cá nhân chỉ lưu trên trình duyệt của bạn, không tải lên mạng. Tệp không tự
            đồng bộ sang thiết bị khác và không nằm trong tệp sao lưu tiến độ học.
          </p>

          {storageReport && !storageReport.available && (
            <div className="ln-banner ln-banner--error" role="alert">
              <div className="ln-banner__body">
                <AlertTriangle size={16} className="ln-banner__icon" aria-hidden="true" />
                <span>
                  Trình duyệt hiện không cho phép lưu tài liệu (có thể bạn đang dùng chế độ ẩn
                  danh).
                </span>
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
                    Bộ nhớ trình duyệt đã dùng:{' '}
                    <strong>{formatBytes(storageReport.usageBytes)}</strong> /{' '}
                    {formatBytes(storageReport.quotaBytes)} (
                    {(storageReport.usagePercent ?? 0).toFixed(1)}%)
                  </span>
                  <span>
                    PDF cá nhân: {storageReport.customPdfCount} tệp ·{' '}
                    {formatBytes(storageReport.customPdfBytes)}
                  </span>
                </div>
                <div
                  className="ln-quota-track"
                  role="progressbar"
                  aria-valuenow={Math.min(100, Math.round(storageReport.usagePercent ?? 0))}
                  aria-valuemin={0}
                  aria-valuemax={100}
                  aria-label="Mức sử dụng bộ nhớ trình duyệt"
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
                      <AlertTriangle size={16} className="ln-banner__icon" aria-hidden="true" />
                      <span>{formatStudentStorageMessage(storageReport.warningMessage)}</span>
                    </div>
                  </div>
                )}
              </div>
            )}

          <label
            htmlFor={fileInputId}
            className={[
              'ln-lib-dropzone',
              dragActive ? 'is-active' : '',
              uploading ? 'is-busy' : '',
            ]
              .filter(Boolean)
              .join(' ')}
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
              aria-label="Chọn tệp PDF cá nhân từ máy"
              className="sr-only"
              onChange={handleFileInputChange}
              disabled={uploading}
            />
            <Upload size={22} className="ln-lib-dropzone__icon" aria-hidden="true" />
            <span className="ln-lib-dropzone__title">
              {uploading
                ? 'Đang kiểm tra và lưu tệp PDF…'
                : 'Kéo thả tệp PDF vào đây hoặc nhấn để chọn từ máy'}
            </span>
            <span className="ln-lib-dropzone__hint">
              Chỉ nhận tệp PDF hợp lệ. Nên dùng tệp tối đa 50 MB để đọc mượt hơn.
            </span>
          </label>

          {uploadError && (
            <div className="ln-banner ln-banner--error" role="alert">
              <div className="ln-banner__body">
                <AlertTriangle size={16} className="ln-banner__icon" aria-hidden="true" />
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

          {localLoading ? (
            <LoadingSkeleton variant="block" height={60} />
          ) : localPdfs.length === 0 ? (
            <EmptyState
              compact
              icon={<FileText size={22} />}
              title={`Chưa có PDF cá nhân cho ${subjectMeta.courseCode}`}
              description="Thêm slide, giáo trình hoặc đề riêng của bạn để đọc trực tiếp và tự động ghi nhớ trang."
            />
          ) : (
            <ul className="ln-lib-list" aria-label="Danh sách PDF cá nhân">
              {localPdfs.map((pdf) => {
                const fileName = normalizeNfc(pdf.fileName);
                const reading = readingMap[pdf.pdfId];
                const openHref = routes.subjectMaterial(subjectId, pdf.pdfId, {
                  custom: true,
                  page: reading?.lastPage,
                  returnTo: `${routes.subjectLibrary(subjectId)}?tab=local`,
                  returnLabel: 'Học liệu',
                });
                const metaParts = [
                  formatBytes(pdf.sizeBytes),
                  pdf.pageCount ? `${pdf.pageCount} trang` : null,
                  `Thêm ${formatDateVi(new Date(pdf.importedAt))}`,
                  reading ? `Đang đọc tr. ${reading.lastPage}` : null,
                ].filter((part): part is string => Boolean(part));

                return (
                  <li key={pdf.pdfId} className="ln-lib-row">
                    <div className="ln-lib-row__main">
                      <span className="ln-lib-row__title">{fileName}</span>
                      <span className="ln-lib-row__meta">{metaParts.join(' · ')}</span>
                    </div>
                    <div className="ln-lib-row__aside">
                      <Link
                        to={openHref}
                        className="ln-lib-open"
                        aria-label={`Mở ${fileName}`}
                      >
                        Mở
                      </Link>
                      <button
                        type="button"
                        className="ln-btn ln-btn--ghost ln-btn--sm ln-lib-delete"
                        onClick={() => setPendingDeletePdf(pdf)}
                        aria-label={`Xóa ${fileName}`}
                        title="Xóa tệp khỏi trình duyệt"
                      >
                        <Trash2 size={15} aria-hidden="true" />
                      </button>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </section>
      )}

      <ConfirmModal
        open={pendingLargePdf !== null}
        title="Dung lượng tệp khá lớn"
        tone="warning"
        confirmLabel="Vẫn lưu"
        cancelLabel="Hủy"
        initialFocus="cancel"
        description={
          pendingLargePdf
            ? `Bạn sắp lưu tệp "${pendingLargePdf.normalizedName}" (${formatBytes(pendingLargePdf.file.size)}) vào trình duyệt.`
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

      <ConfirmModal
        open={pendingDeletePdf !== null}
        title="Xóa tệp PDF cá nhân?"
        tone="danger"
        confirmLabel="Xóa"
        cancelLabel="Giữ lại"
        initialFocus="cancel"
        loading={deletingPdf}
        description={
          pendingDeletePdf
            ? `Tệp "${pendingDeletePdf.fileName}" (${formatBytes(pendingDeletePdf.sizeBytes)}) và vị trí đọc của tệp sẽ bị gỡ khỏi trình duyệt này. Tệp gốc trên máy của bạn vẫn giữ nguyên.`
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
