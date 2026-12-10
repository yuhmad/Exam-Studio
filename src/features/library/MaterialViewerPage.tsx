import {
  useCallback,
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
  type FormEvent,
} from 'react';
import {
  Link,
  useLocation,
  useNavigate,
  useParams,
} from 'react-router-dom';
import {
  AlertTriangle,
  ArrowLeft,
  Bookmark,
  BookmarkCheck,
  Check,
  Copy,
  Download,
  ExternalLink,
  FileText,
  Info,
  Lock,
  Pencil,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Trash2,
  Upload,
  X,
} from 'lucide-react';
import { useApp } from '@/app/AppContext';
import {
  parseSubjectId,
  routes,
  sanitizeInternalReturnPath,
} from '@/app/routes';
import { useSubjectPack } from '@/app/useSubjectPack';
import { LoadingSkeleton } from '@/components/LoadingSkeleton';
import { PdfViewer } from '@/components/PdfViewer';
import type { SourceLinkRouteState } from '@/components/SourceLinkChip';
import { PublicationBadge, VerificationBadge } from '@/components/StatusBadge';
import { resolveMaterialAccess, type MaterialAccessResult } from '@/core/engine/packLoader';
import { isPdfMaterial, resolveCanonicalMaterial } from '@/core/engine/sourceViewer';
import {
  SUBJECT_REGISTRY,
  type CustomPdfRecord,
  type MaterialClassification,
  type MaterialHasAnswers,
  type MaterialRecord,
  type PiiStatus,
  type ReadingPageBookmark,
  type ReadingProgressRecord,
  type SubjectId,
  type SubjectPack,
  type TextLayerStatus,
} from '@/core/types';
import { formatBytes, formatDateVi, formatSemesterLabel, normalizeNfc } from '@/core/utils';
import { sanitizeStudentText, stripSubjectPrefix } from '@/core/utils/studentText';
import { db, makeScopedId } from '@/storage/db';
import '../library-notes.css';

const SAVE_DEBOUNCE_MS = 400;
const MAX_LINKED_QUESTIONS_PREVIEW = 30;
const MAX_PAGE_BOOKMARK_LABEL = 160;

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

const ANSWERS_LABELS: Record<MaterialHasAnswers, string> = {
  OFFICIAL: 'Đáp án chính thức',
  EMBEDDED_IN_QUIZ: 'Tích hợp trong quiz',
  COMMUNITY_OR_STUDENT: 'Nguồn cộng đồng / sinh viên',
  NONE: 'Không kèm đáp án',
  UNKNOWN: 'Chưa xác định',
};

const TEXT_LAYER_LABELS: Record<TextLayerStatus, string> = {
  FULL_TEXT: 'Có text layer đầy đủ',
  PARTIAL_TEXT: 'Text layer một phần',
  SCANNED_IMAGE_ONLY: 'Bản scan (ảnh, không có text layer)',
  NON_PDF: 'Không phải định dạng PDF',
};

const PII_LABELS: Record<PiiStatus, { label: string; chipClass: string; alert: boolean }> = {
  CLEAN: { label: 'Sạch PII', chipClass: 'ln-chip--success', alert: false },
  REDACTED_VERIFIED: {
    label: 'Đã che PII & kiểm duyệt',
    chipClass: 'ln-chip--success',
    alert: false,
  },
  NEEDS_MANUAL_REVIEW: {
    label: 'Cần rà soát PII',
    chipClass: 'ln-chip--warning',
    alert: true,
  },
  REDACTION_REQUIRED: {
    label: 'Cần che mờ PII',
    chipClass: 'ln-chip--error',
    alert: true,
  },
};

function formatSemester(semester: string | null | undefined): string {
  if (!semester) return 'Không gắn học kỳ';
  return formatSemesterLabel(semester) || 'Không gắn học kỳ';
}

function parseExplicitPositiveInt(raw: string | null): number | null {
  if (!raw) return null;
  const trimmed = raw.trim();
  if (!/^\d+$/.test(trimmed)) return null;
  const parsed = Number.parseInt(trimmed, 10);
  if (!Number.isSafeInteger(parsed) || parsed < 1) return null;
  return parsed;
}

function acquireBodyScrollLock(): () => void {
  if (typeof document === 'undefined') return () => undefined;
  const body = document.body;
  const count = Number.parseInt(body.dataset.esScrollLocks ?? '0', 10) || 0;
  if (count === 0) {
    body.dataset.esPrevOverflow = body.style.overflow;
    body.style.overflow = 'hidden';
  }
  body.dataset.esScrollLocks = String(count + 1);

  let released = false;
  return () => {
    if (released) return;
    released = true;
    const current = Number.parseInt(body.dataset.esScrollLocks ?? '1', 10) || 1;
    const next = Math.max(0, current - 1);
    if (next === 0) {
      body.style.overflow = body.dataset.esPrevOverflow ?? '';
      delete body.dataset.esScrollLocks;
      delete body.dataset.esPrevOverflow;
    } else {
      body.dataset.esScrollLocks = String(next);
    }
  };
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

function stripInlineLatexForPreview(text: string): string {
  return text
    .replace(/\$\$[\s\S]*?\$\$/g, '[công thức]')
    .replace(/\s+/g, ' ')
    .trim();
}

interface PendingProgressWrite {
  readonly subjectId: SubjectId;
  readonly materialId: string;
  readonly isCustomPdf: boolean;
  readonly lastPage: number;
  readonly totalPages: number | null;
}

async function persistReadingProgress(payload: PendingProgressWrite): Promise<void> {
  const id = makeScopedId(payload.subjectId, payload.materialId);
  const now = Date.now();
  try {
    await db.transaction(
      'rw',
      db.readingProgress,
      db.customPdfs,
      async () => {
        const existing = await db.readingProgress.get(id);
        const nextRecord: ReadingProgressRecord = {
          id,
          subjectId: payload.subjectId,
          materialId: payload.materialId,
          isCustomPdf: payload.isCustomPdf,
          lastPage: Math.max(1, Math.trunc(payload.lastPage)),
          totalPages:
            payload.totalPages && payload.totalPages > 0
              ? Math.trunc(payload.totalPages)
              : (existing?.totalPages ?? null),
          ...(existing?.zoomPercent !== undefined
            ? { zoomPercent: existing.zoomPercent }
            : {}),
          pageBookmarks: existing?.pageBookmarks ?? [],
          updatedAt: now,
        };
        await db.readingProgress.put(nextRecord);

        if (
          payload.isCustomPdf &&
          payload.totalPages &&
          payload.totalPages > 0
        ) {
          const custom = await db.customPdfs.get(payload.materialId);
          if (
            custom &&
            custom.subjectId === payload.subjectId &&
            custom.pageCount !== payload.totalPages
          ) {
            await db.customPdfs.put({
              ...custom,
              pageCount: Math.trunc(payload.totalPages),
              updatedAt: now,
            });
          }
        }
      },
    );
  } catch {
    // Non-fatal in private/restricted IndexedDB environments
  }
}

async function mutatePageBookmarksAtomic(params: {
  subjectId: SubjectId;
  materialId: string;
  isCustomPdf: boolean;
  currentLastPage: number;
  totalPages: number | null;
  updater: (current: readonly ReadingPageBookmark[], now: number) => ReadingPageBookmark[];
}): Promise<ReadingPageBookmark[]> {
  const id = makeScopedId(params.subjectId, params.materialId);
  const now = Date.now();
  return db.transaction('rw', db.readingProgress, async () => {
    const existing = await db.readingProgress.get(id);
    const currentList = existing?.pageBookmarks ?? [];
    const nextList = params
      .updater(currentList, now)
      .slice()
      .sort((a, b) => a.page - b.page);

    const nextRecord: ReadingProgressRecord = {
      id,
      subjectId: params.subjectId,
      materialId: params.materialId,
      isCustomPdf: params.isCustomPdf,
      lastPage: existing?.lastPage ?? Math.max(1, Math.trunc(params.currentLastPage)),
      totalPages:
        params.totalPages && params.totalPages > 0
          ? Math.trunc(params.totalPages)
          : (existing?.totalPages ?? null),
      ...(existing?.zoomPercent !== undefined
        ? { zoomPercent: existing.zoomPercent }
        : {}),
      pageBookmarks: nextList,
      updatedAt: now,
    };
    await db.readingProgress.put(nextRecord);
    return nextList;
  });
}

function formatReturnAriaLabel(
  hasReturnTo: boolean,
  rawLabel: string | null,
): string {
  if (!hasReturnTo) return 'Quay lại học liệu';
  if (!rawLabel) return 'Quay lại trang trước';
  return /^quay lại\b/i.test(rawLabel) ? rawLabel : `Quay lại ${rawLabel}`;
}

function getCalmRestrictedMessage(
  reason: MaterialAccessResult['reason'],
): { title: string; body: string } {
  if (reason === 'HOLD_PRIVACY' || reason === 'REDACTION_REQUIRED') {
    return {
      title: 'Tài liệu đang tạm ẩn trực tuyến',
      body: 'Tệp này tạm thời không hiển thị trực tuyến để bảo vệ thông tin cá nhân. Bạn vẫn có thể ôn qua bài học và câu hỏi đã số hóa.',
    };
  }
  if (reason === 'LOCAL_ONLY') {
    return {
      title: 'Tài liệu chỉ tham chiếu cục bộ',
      body: 'Tệp PDF gốc không được phát hành công khai trên web (theo chính sách bản quyền / học liệu cục bộ). Bạn vẫn có thể ôn qua câu hỏi và bài học đã số hóa, hoặc tự mở tệp PDF có sẵn trên máy ngay trong trình duyệt này (không tải lên mạng).',
    };
  }
  if (reason === 'DUPLICATE_ALIAS') {
    return {
      title: 'Bản sao trùng nội dung',
      body: 'Tệp này trùng nội dung với một tài liệu chính khác trong cùng học phần. Hãy mở bản chính để xem hoặc đối chiếu.',
    };
  }
  return {
    title: 'Tài liệu chưa mở trực tuyến',
    body: 'Tệp PDF gốc hiện chưa được mở trên web. Bạn vẫn có thể ôn từ bài học và câu hỏi đã số hóa, hoặc tự thêm bản PDF có sẵn trên máy để đọc ngay trên trình duyệt (không tải lên mạng).',
  };
}

function normalizeBookmarkLabel(raw: string, page: number): string {
  const trimmed = raw.trim().slice(0, MAX_PAGE_BOOKMARK_LABEL);
  return trimmed.length > 0 ? trimmed : `Trang ${page}`;
}

export interface MaterialViewerPageProps {
  subjectId?: SubjectId;
  materialId?: string;
  pack?: SubjectPack | null;
}

export function MaterialViewerPage({
  subjectId: injectedSubjectId,
  materialId: injectedMaterialId,
  pack: injectedPack,
}: MaterialViewerPageProps = {}) {
  const params = useParams<{ subjectId: string; materialId: string }>();
  const location = useLocation();
  const navigate = useNavigate();
  const { pushToast, examNavigationLock, dataVersion } = useApp();
  const sidebarNoteInputId = useId();

  const subjectId = injectedSubjectId ?? parseSubjectId(params.subjectId);
  const rawMaterialId = injectedMaterialId ?? params.materialId ?? '';
  const materialId = useMemo(() => {
    try {
      return decodeURIComponent(rawMaterialId).trim();
    } catch {
      return rawMaterialId.trim();
    }
  }, [rawMaterialId]);

  const routeState = (location.state ?? null) as SourceLinkRouteState | null;

  const queryMeta = useMemo(() => {
    const sp = new URLSearchParams(location.search);
    const explicitPage =
      parseExplicitPositiveInt(sp.get('page')) ??
      (typeof routeState?.page === 'number' &&
      Number.isFinite(routeState.page) &&
      routeState.page >= 1
        ? Math.trunc(routeState.page)
        : null);

    const rawReturnTo = sp.get('returnTo') ?? routeState?.returnTo ?? null;
    const safeReturnTo = rawReturnTo
      ? sanitizeInternalReturnPath(rawReturnTo, '') || null
      : null;

    const rawLabel = (sp.get('returnLabel') ?? routeState?.returnLabel ?? '').trim();
    const returnLabel = rawLabel.length > 0 ? rawLabel.slice(0, 120) : null;

    const customFlag =
      sp.get('custom') === '1' ||
      sp.get('custom') === 'true' ||
      materialId.startsWith('local-');

    return {
      explicitPage,
      returnTo: safeReturnTo,
      returnLabel,
      isCustomCandidate: customFlag,
    };
  }, [location.search, routeState, materialId]);

  const packResult = useSubjectPack(subjectId, {
    enabled: injectedPack === undefined,
  });
  const pack = injectedPack !== undefined ? injectedPack : packResult.pack;

  // Info / bookmarks panel starts closed by default to maximize PDF reading width
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [isDrawerViewport, setIsDrawerViewport] = useState<boolean>(() =>
    typeof window !== 'undefined' ? window.innerWidth <= 1080 : false,
  );
  const [showAllLinkedQuestions, setShowAllLinkedQuestions] = useState(false);

  const [customPdf, setCustomPdf] = useState<CustomPdfRecord | null>(null);
  const [customLoading, setCustomLoading] = useState<boolean>(
    () => Boolean(subjectId && materialId && queryMeta.isCustomCandidate),
  );
  const [savedProgress, setSavedProgress] = useState<ReadingProgressRecord | null>(null);
  const [progressReady, setProgressReady] = useState(false);

  const [activePage, setActivePage] = useState<number>(
    () => queryMeta.explicitPage ?? 1,
  );
  const [viewerTargetPage, setViewerTargetPage] = useState<number>(
    () => queryMeta.explicitPage ?? 1,
  );
  const [activeTotalPages, setActiveTotalPages] = useState<number | null>(null);
  const [copiedSha, setCopiedSha] = useState(false);

  const [pageBookmarks, setPageBookmarks] = useState<ReadingPageBookmark[]>([]);
  const [bookmarkBusy, setBookmarkBusy] = useState(false);
  const [sidebarNoteDraft, setSidebarNoteDraft] = useState('');
  const [editingBookmarkPage, setEditingBookmarkPage] = useState<number | null>(null);
  const [editingBookmarkDraft, setEditingBookmarkDraft] = useState('');

  const loadTokenRef = useRef(0);
  const saveTimerRef = useRef<number | null>(null);
  const pendingWriteRef = useRef<PendingProgressWrite | null>(null);
  const copyTimerRef = useRef<number | null>(null);

  // Track responsive drawer breakpoint
  useEffect(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') {
      return undefined;
    }
    const mq = window.matchMedia('(max-width: 1080px)');
    const handleChange = () => {
      setIsDrawerViewport(mq.matches);
    };
    handleChange();
    mq.addEventListener('change', handleChange);
    return () => mq.removeEventListener('change', handleChange);
  }, []);

  // Body scroll lock & Escape close ONLY when sidebar is shown as a mobile overlay drawer (REG-006)
  useEffect(() => {
    if (!isDrawerViewport || !sidebarOpen) return undefined;
    const release = acquireBodyScrollLock();
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setSidebarOpen(false);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => {
      release();
      window.removeEventListener('keydown', onKeyDown);
    };
  }, [isDrawerViewport, sidebarOpen]);

  // Flush debounced reading progress safely
  const flushPendingWrite = useCallback(() => {
    if (saveTimerRef.current !== null) {
      window.clearTimeout(saveTimerRef.current);
      saveTimerRef.current = null;
    }
    const pending = pendingWriteRef.current;
    pendingWriteRef.current = null;
    if (pending) {
      void persistReadingProgress(pending);
    }
  }, []);

  useEffect(() => {
    return () => {
      flushPendingWrite();
      if (copyTimerRef.current !== null) {
        window.clearTimeout(copyTimerRef.current);
      }
    };
  }, [flushPendingWrite]);

  // Reset per-material transient state and load saved readingProgress + custom PDF (if applicable)
  useEffect(() => {
    flushPendingWrite();
    loadTokenRef.current += 1;
    const token = loadTokenRef.current;

    setShowAllLinkedQuestions(false);
    setSidebarOpen(false);
    setCopiedSha(false);
    setActiveTotalPages(null);
    setCustomPdf(null);
    setSavedProgress(null);
    setPageBookmarks([]);
    setSidebarNoteDraft('');
    setEditingBookmarkPage(null);
    setEditingBookmarkDraft('');

    if (!subjectId || !materialId) {
      setCustomLoading(false);
      setProgressReady(true);
      return;
    }

    setProgressReady(false);
    setCustomLoading(queryMeta.isCustomCandidate);

    const progressId = makeScopedId(subjectId, materialId);
    void Promise.all([
      db.readingProgress.get(progressId).catch(() => undefined),
      queryMeta.isCustomCandidate
        ? db.customPdfs.get(materialId).catch(() => undefined)
        : Promise.resolve(undefined),
    ]).then(([prog, customRec]) => {
      if (loadTokenRef.current !== token) return;

      const scopedProg =
        prog && prog.subjectId === subjectId ? prog : null;
      const scopedCustom =
        customRec && customRec.subjectId === subjectId ? customRec : null;

      const resolvedStart = queryMeta.explicitPage ?? scopedProg?.lastPage ?? 1;
      setSavedProgress(scopedProg);
      setCustomPdf(scopedCustom);
      setPageBookmarks(
        (scopedProg?.pageBookmarks ?? []).slice().sort((a, b) => a.page - b.page),
      );
      setActivePage(resolvedStart);
      setViewerTargetPage(resolvedStart);
      if (scopedProg?.totalPages) {
        setActiveTotalPages(scopedProg.totalPages);
      } else if (scopedCustom?.pageCount) {
        setActiveTotalPages(scopedCustom.pageCount);
      }
      setCustomLoading(false);
      setProgressReady(true);
    });
  }, [
    subjectId,
    materialId,
    queryMeta.isCustomCandidate,
    queryMeta.explicitPage,
    flushPendingWrite,
    dataVersion,
  ]);

  // Manage Blob ObjectURL lifecycle strictly for custom PDF download / open-in-new-tab (REG-019)
  const [customBlobUrl, setCustomBlobUrl] = useState<string | null>(null);
  useEffect(() => {
    if (!customPdf) {
      setCustomBlobUrl(null);
      return undefined;
    }
    const typedBlob =
      customPdf.blob.type === 'application/pdf'
        ? customPdf.blob
        : new Blob([customPdf.blob], { type: 'application/pdf' });
    const objectUrl = URL.createObjectURL(typedBlob);
    setCustomBlobUrl(objectUrl);
    return () => {
      URL.revokeObjectURL(objectUrl);
    };
  }, [customPdf]);

  // Resolve official pack material (strictly scoped to subjectId)
  const officialMaterial = useMemo<MaterialRecord | null>(() => {
    if (!pack || !subjectId || !materialId) return null;
    return (
      pack.materials.find(
        (m) => m.subjectId === subjectId && m.materialId === materialId,
      ) ?? null
    );
  }, [pack, subjectId, materialId]);

  const canonicalMaterial = useMemo<MaterialRecord | null>(() => {
    if (!pack || !subjectId || !officialMaterial?.duplicateOf) return null;
    const byId = new Map(
      pack.materials
        .filter((m) => m.subjectId === subjectId)
        .map((m) => [m.materialId, m]),
    );
    const resolved = resolveCanonicalMaterial(byId, officialMaterial.materialId);
    return resolved && resolved.materialId !== officialMaterial.materialId ? resolved : null;
  }, [pack, subjectId, officialMaterial]);

  const replacementMaterial = useMemo<MaterialRecord | null>(() => {
    if (!pack || !subjectId || !officialMaterial || officialMaterial.publicationStatus !== 'LOCAL_ONLY') {
      return null;
    }
    const repId =
      (officialMaterial as MaterialRecord & { replacementMaterialId?: string | null })
        .replacementMaterialId ??
      (officialMaterial.materialId === 'it3120-mat-019' ? 'it3120-mat-038' : null);
    if (!repId || repId === officialMaterial.materialId) return null;
    return pack.materials.find((m) => m.subjectId === subjectId && m.materialId === repId) ?? null;
  }, [pack, subjectId, officialMaterial]);

  // Linked questions, lessons, exams referencing this material (or its canonical/alias IDs)
  const linkedEntities = useMemo(() => {
    if (!pack || !subjectId || !officialMaterial) {
      return { questions: [], lessons: [], exams: [] };
    }
    const matchIds = new Set<string>([officialMaterial.materialId]);
    if (officialMaterial.duplicateOf) {
      matchIds.add(officialMaterial.duplicateOf);
    }
    for (const alias of officialMaterial.duplicateAliases) {
      matchIds.add(alias);
    }

    const linkedQuestions: {
      id: string;
      stemPreview: string;
      verificationStatus: (typeof pack.questions)[number]['verificationStatus'];
      pages: number[];
      questionNumber?: string;
    }[] = [];

    for (const q of pack.questions) {
      if (q.subjectId !== subjectId) continue;
      const pages = new Set<number>();
      let matched = false;
      let qNum: string | undefined;

      for (const ref of q.sourceRefs) {
        if (matchIds.has(ref.materialId)) {
          matched = true;
          if (ref.pdfPage) pages.add(ref.pdfPage);
          if (!qNum && ref.originalQuestionNumber) {
            qNum = ref.originalQuestionNumber;
          }
        }
      }
      const primary = q.answerProvenance.primarySource;
      if (primary && matchIds.has(primary.materialId)) {
        matched = true;
        if (primary.pdfPage) pages.add(primary.pdfPage);
        if (!qNum && primary.originalQuestionNumber) {
          qNum = primary.originalQuestionNumber;
        }
      }
      for (const ca of q.answerProvenance.competingAnswers ?? []) {
        if (ca.materialId && matchIds.has(ca.materialId)) {
          matched = true;
          if (ca.pdfPage) pages.add(ca.pdfPage);
        }
      }

      if (matched) {
        linkedQuestions.push({
          id: q.id,
          stemPreview: stripInlineLatexForPreview(q.stem),
          verificationStatus: q.verificationStatus,
          pages: Array.from(pages).sort((a, b) => a - b),
          questionNumber: qNum,
        });
      }
    }

    linkedQuestions.sort((a, b) => {
      const pa = a.pages[0] ?? Number.MAX_SAFE_INTEGER;
      const pb = b.pages[0] ?? Number.MAX_SAFE_INTEGER;
      if (pa !== pb) return pa - pb;
      return a.id.localeCompare(b.id);
    });

    const linkedLessons = pack.lessons
      .filter(
        (les) =>
          les.subjectId === subjectId &&
          (les.sourceRefs.some((r) => matchIds.has(r.materialId)) ||
            officialMaterial.linkedLessonIds?.includes(les.id)),
      )
      .map((les) => {
        const pages = Array.from(
          new Set(
            les.sourceRefs
              .filter((r) => matchIds.has(r.materialId) && r.pdfPage)
              .map((r) => r.pdfPage as number),
          ),
        ).sort((a, b) => a - b);
        return { id: les.id, title: les.title, pages };
      });

    const linkedExams = pack.exams
      .filter(
        (ex) =>
          ex.subjectId === subjectId &&
          (matchIds.has(ex.sourceMaterialId) ||
            officialMaterial.linkedExamIds?.includes(ex.id)),
      )
      .map((ex) => ({
        id: ex.id,
        title: ex.title,
        semester: ex.semester,
        actualQuestionCount: ex.actualQuestionCount,
        pdfPageStart: ex.pdfPageStart,
      }));

    return {
      questions: linkedQuestions,
      lessons: linkedLessons,
      exams: linkedExams,
    };
  }, [pack, subjectId, officialMaterial]);

  const isCustomActive = Boolean(customPdf);

  const activeBookmark = useMemo(
    () => pageBookmarks.find((b) => b.page === activePage) ?? null,
    [pageBookmarks, activePage],
  );

  // Clear inline sidebar note draft when navigating to a different page
  useEffect(() => {
    setSidebarNoteDraft('');
  }, [activePage]);

  const handlePageChange = useCallback(
    (page: number, total: number) => {
      if (!subjectId || !materialId) return;
      setActivePage(page);
      setViewerTargetPage(page);
      if (total > 0) {
        setActiveTotalPages(total);
      }

      pendingWriteRef.current = {
        subjectId,
        materialId,
        isCustomPdf: isCustomActive,
        lastPage: page,
        totalPages: total > 0 ? total : null,
      };

      if (saveTimerRef.current !== null) {
        window.clearTimeout(saveTimerRef.current);
      }
      saveTimerRef.current = window.setTimeout(() => {
        flushPendingWrite();
      }, SAVE_DEBOUNCE_MS);
    },
    [subjectId, materialId, isCustomActive, flushPendingWrite],
  );

  const handleJumpToPage = useCallback(
    (targetPage: number) => {
      const safeRaw = Math.max(1, Math.trunc(targetPage));
      const clamped =
        activeTotalPages && activeTotalPages > 0
          ? Math.min(activeTotalPages, safeRaw)
          : safeRaw;
      handlePageChange(clamped, activeTotalPages ?? 0);
      if (isDrawerViewport) {
        setSidebarOpen(false);
      }
    },
    [activeTotalPages, handlePageChange, isDrawerViewport],
  );

  const handleUpsertPageBookmark = useCallback(
    async (page: number, rawLabel: string, silent = false) => {
      if (!subjectId || !materialId) return;
      const safePage = Math.max(1, Math.trunc(page));
      const label = normalizeBookmarkLabel(rawLabel, safePage);
      const token = loadTokenRef.current;
      setBookmarkBusy(true);
      try {
        const updated = await mutatePageBookmarksAtomic({
          subjectId,
          materialId,
          isCustomPdf: isCustomActive,
          currentLastPage: activePage,
          totalPages: activeTotalPages,
          updater: (current, now) => {
            const existing = current.find((b) => b.page === safePage);
            if (existing) {
              return current.map((b) =>
                b.page === safePage ? { ...b, label } : b,
              );
            }
            return [...current, { page: safePage, label, createdAt: now }];
          },
        });
        if (loadTokenRef.current !== token) return;
        setPageBookmarks(updated);
        if (!silent) {
          pushToast({
            tone: 'success',
            title: `Đã lưu đánh dấu trang ${safePage}`,
            description: label !== `Trang ${safePage}` ? label : undefined,
            durationMs: 2200,
          });
        }
      } catch {
        if (loadTokenRef.current !== token) return;
        pushToast({
          tone: 'error',
          title: 'Không thể lưu đánh dấu trang',
          description: 'Bộ nhớ trình duyệt hiện có thể đang bị chặn.',
        });
      } finally {
        if (loadTokenRef.current === token) {
          setBookmarkBusy(false);
        }
      }
    },
    [subjectId, materialId, isCustomActive, activePage, activeTotalPages, pushToast],
  );

  const handleDeletePageBookmark = useCallback(
    async (page: number) => {
      if (!subjectId || !materialId) return;
      const safePage = Math.max(1, Math.trunc(page));
      const token = loadTokenRef.current;
      setBookmarkBusy(true);
      try {
        const updated = await mutatePageBookmarksAtomic({
          subjectId,
          materialId,
          isCustomPdf: isCustomActive,
          currentLastPage: activePage,
          totalPages: activeTotalPages,
          updater: (current) => current.filter((b) => b.page !== safePage),
        });
        if (loadTokenRef.current !== token) return;
        setPageBookmarks(updated);
        if (editingBookmarkPage === safePage) {
          setEditingBookmarkPage(null);
          setEditingBookmarkDraft('');
        }
        pushToast({
          tone: 'info',
          title: `Đã bỏ đánh dấu trang ${safePage}`,
          durationMs: 2200,
        });
      } catch (err) {
        if (loadTokenRef.current !== token) return;
        pushToast({
          tone: 'error',
          title: 'Không thể xóa đánh dấu trang',
          description: err instanceof Error ? err.message : 'Vui lòng thử lại.',
        });
      } finally {
        if (loadTokenRef.current === token) {
          setBookmarkBusy(false);
        }
      }
    },
    [
      subjectId,
      materialId,
      isCustomActive,
      activePage,
      activeTotalPages,
      editingBookmarkPage,
      pushToast,
    ],
  );

  const handleToggleCurrentPageBookmark = useCallback(() => {
    if (bookmarkBusy) return;
    if (activeBookmark) {
      void handleDeletePageBookmark(activePage);
    } else {
      void handleUpsertPageBookmark(activePage, `Trang ${activePage}`);
    }
  }, [
    bookmarkBusy,
    activeBookmark,
    activePage,
    handleDeletePageBookmark,
    handleUpsertPageBookmark,
  ]);

  const handleSubmitSidebarBookmark = useCallback(
    (e: FormEvent<HTMLFormElement>) => {
      e.preventDefault();
      if (bookmarkBusy) return;
      void handleUpsertPageBookmark(activePage, sidebarNoteDraft).then(() => {
        setSidebarNoteDraft('');
      });
    },
    [bookmarkBusy, activePage, sidebarNoteDraft, handleUpsertPageBookmark],
  );

  const handleSubmitInlineRename = useCallback(
    (e: FormEvent<HTMLFormElement>, page: number) => {
      e.preventDefault();
      if (bookmarkBusy) return;
      void handleUpsertPageBookmark(page, editingBookmarkDraft).then(() => {
        setEditingBookmarkPage(null);
        setEditingBookmarkDraft('');
      });
    },
    [bookmarkBusy, editingBookmarkDraft, handleUpsertPageBookmark],
  );

  const handleCopySha = useCallback(
    async (sha256: string) => {
      const ok = await copyTextSafe(sha256);
      if (ok) {
        setCopiedSha(true);
        if (copyTimerRef.current !== null) {
          window.clearTimeout(copyTimerRef.current);
        }
        copyTimerRef.current = window.setTimeout(() => setCopiedSha(false), 1800);
        pushToast({
          tone: 'success',
          title: 'Đã sao chép mã SHA-256',
          description: `${sha256.slice(0, 16)}…`,
          durationMs: 2400,
        });
      }
    },
    [pushToast],
  );

  const handleReturn = useCallback(() => {
    if (queryMeta.returnTo) {
      navigate(queryMeta.returnTo);
    } else if (subjectId) {
      navigate(routes.subjectLibrary(subjectId));
    }
  }, [navigate, queryMeta.returnTo, subjectId]);

  if (!subjectId || !materialId) {
    return (
      <div className="ln-page">
        <div className="ln-viewer-centered">
          <Link to={routes.home()} className="ln-viewer-back" aria-label="Quay lại trang chủ">
            <ArrowLeft size={15} aria-hidden="true" />
            <span>Quay lại</span>
          </Link>
          <h1 className="ln-viewer-centered__title">Đường dẫn tài liệu không hợp lệ</h1>
          <p className="ln-viewer-centered__desc">
            Không xác định được học phần hoặc tài liệu cần mở.
          </p>
        </div>
      </div>
    );
  }

  // Enforce strict timed exam isolation before loading PDF bytes (REG-019 / REG-009)
  if (examNavigationLock?.active) {
    return (
      <div className="ln-page">
        <div className="ln-viewer-centered">
          <span className="ln-viewer-centered__icon" aria-hidden="true">
            <Lock size={20} />
          </span>
          <h1 className="ln-viewer-centered__title">
            Đang khóa học liệu trong lúc thi thử
          </h1>
          <p className="ln-viewer-centered__desc">
            Bạn đang làm bài thi tính giờ &ldquo;{examNavigationLock.title}&rdquo;. Hãy nộp bài
            trước khi mở tài liệu tham khảo.
          </p>
          <div className="ln-viewer-centered__actions">
            <Link
              to={routes.subjectMockAttempt(
                examNavigationLock.subjectId,
                examNavigationLock.attemptId,
                { mode: 'take' },
              )}
              className="ln-btn ln-btn--primary"
            >
              <ArrowLeft size={15} aria-hidden="true" />
              <span>Quay lại bài thi thử</span>
            </Link>
          </div>
        </div>
      </div>
    );
  }

  const subjectMeta = SUBJECT_REGISTRY[subjectId];
  const libraryHref = routes.subjectLibrary(subjectId);
  const localUploadHref = `${libraryHref}?tab=local`;
  const returnAriaLabel = formatReturnAriaLabel(
    Boolean(queryMeta.returnTo),
    queryMeta.returnLabel,
  );

  // Wait for custom PDF or pack metadata before resolving missing state
  const waitingForPack =
    !queryMeta.isCustomCandidate &&
    injectedPack === undefined &&
    packResult.loading;

  if (customLoading || waitingForPack || !progressReady) {
    return (
      <div className="ln-viewer-shell">
        <header className="es-pdf__toolbar ln-viewer-loading-bar">
          <div className="es-pdf__toolbar-left">
            <button
              type="button"
              className="es-btn es-btn--secondary es-btn--sm es-pdf__return-btn"
              onClick={handleReturn}
              aria-label={returnAriaLabel}
              title={returnAriaLabel}
            >
              <ArrowLeft size={15} aria-hidden="true" />
              <span>Quay lại</span>
            </button>
            <div className="es-pdf__title-wrap">
              <h1 className="es-pdf__title">Đang mở tài liệu…</h1>
            </div>
          </div>
        </header>
        <div className="ln-viewer-loading-body">
          <LoadingSkeleton variant="pdf" label="Đang chuẩn bị tài liệu…" />
        </div>
      </div>
    );
  }

  // Error loading pack when viewing official material
  if (!customPdf && !officialMaterial && packResult.error && !queryMeta.isCustomCandidate) {
    return (
      <div className="ln-page">
        <div className="ln-viewer-centered">
          <button
            type="button"
            className="ln-viewer-back"
            onClick={handleReturn}
            aria-label={returnAriaLabel}
            title={returnAriaLabel}
          >
            <ArrowLeft size={15} aria-hidden="true" />
            <span>Quay lại</span>
          </button>
          <span className="ln-viewer-centered__icon ln-viewer-centered__icon--error" aria-hidden="true">
            <AlertTriangle size={20} />
          </span>
          <h1 className="ln-viewer-centered__title">Không thể tải thông tin tài liệu</h1>
          <p className="ln-viewer-centered__desc">{packResult.error}</p>
          <div className="ln-viewer-centered__actions">
            <button
              type="button"
              className="ln-btn ln-btn--primary"
              onClick={packResult.retry}
            >
              <RefreshCw size={15} aria-hidden="true" />
              <span>Thử lại</span>
            </button>
          </div>
        </div>
      </div>
    );
  }

  // Neither official material nor local custom PDF found for this subject
  if (!customPdf && !officialMaterial) {
    return (
      <div className="ln-page">
        <div className="ln-viewer-centered">
          <button
            type="button"
            className="ln-viewer-back"
            onClick={handleReturn}
            aria-label={returnAriaLabel}
            title={returnAriaLabel}
          >
            <ArrowLeft size={15} aria-hidden="true" />
            <span>Quay lại</span>
          </button>
          <h1 className="ln-viewer-centered__title">
            {queryMeta.isCustomCandidate
              ? 'Không tìm thấy PDF cá nhân trên trình duyệt này'
              : 'Không tìm thấy tài liệu'}
          </h1>
          <p className="ln-viewer-centered__desc">
            {queryMeta.isCustomCandidate
              ? 'Tệp này có thể đã bị xóa hoặc được thêm trên một trình duyệt khác. PDF cá nhân không tự đồng bộ qua mạng.'
              : `Tài liệu này không thuộc danh mục của môn ${subjectMeta.courseCode}.`}
          </p>
          {queryMeta.isCustomCandidate && (
            <div className="ln-viewer-centered__actions">
              <Link to={localUploadHref} className="ln-btn ln-btn--primary">
                <Upload size={15} aria-hidden="true" />
                <span>Thêm lại PDF cá nhân</span>
              </Link>
            </div>
          )}
        </div>
      </div>
    );
  }

  const resolvedTitle = customPdf
    ? normalizeNfc(customPdf.fileName)
    : stripSubjectPrefix(normalizeNfc(officialMaterial!.displayTitle), subjectId);
  const resolvedFilename = customPdf
    ? normalizeNfc(customPdf.fileName)
    : normalizeNfc(officialMaterial!.originalFilename);
  // Strictly obey publication gate resolved by packLoader (canonicalizing DUPLICATE_ALIAS within subject)
  const effectiveMaterial =
    officialMaterial?.publicationStatus === 'DUPLICATE_ALIAS' && canonicalMaterial
      ? canonicalMaterial
      : officialMaterial;
  const access = effectiveMaterial
    ? resolveMaterialAccess(effectiveMaterial)
    : null;
  const isPdf = customPdf
    ? true
    : effectiveMaterial
      ? isPdfMaterial(effectiveMaterial, access)
      : false;
  const isPublicPdfDerivative = Boolean(
    !customPdf &&
      effectiveMaterial &&
      effectiveMaterial.extension.toLowerCase() !== 'pdf' &&
      isPdf,
  );
  const downloadFilename = isPublicPdfDerivative
    ? `${resolvedFilename.replace(/\.[^.]+$/, '')}.pdf`
    : resolvedFilename;
  const extUpper = customPdf
    ? 'PDF'
    : officialMaterial!.extension.toUpperCase();
  const isViewableOfficialPdf = Boolean(
    !customPdf && isPdf && effectiveMaterial && access?.viewable && access.url,
  );
  const isActivePdfView = Boolean(customPdf || isViewableOfficialPdf);

  const renderOfficialTechnicalDetails = (mat: MaterialRecord) => (
    <details className="ln-tech-details">
      <summary className="ln-tech-details__summary">Chi tiết kỹ thuật &amp; nguồn</summary>
      <dl className="ln-dl ln-tech-details__body">
        <div className="ln-dl__row">
          <dt className="ln-dl__term">Mã tài liệu</dt>
          <dd className="ln-dl__desc ln-mono">{mat.materialId}</dd>
        </div>
        <div className="ln-dl__row">
          <dt className="ln-dl__term">Tên tệp gốc</dt>
          <dd className="ln-dl__desc ln-mono">{resolvedFilename}</dd>
        </div>
        <div className="ln-dl__row">
          <dt className="ln-dl__term">Phân loại</dt>
          <dd className="ln-dl__desc">
            <span>{CLASSIFICATION_LABELS[mat.contentClassification]}</span>
            {mat.semester && <span>· {formatSemester(mat.semester)}</span>}
          </dd>
        </div>
        {mat.sourceOrigin && (
          <div className="ln-dl__row">
            <dt className="ln-dl__term">Nguồn gốc</dt>
            <dd className="ln-dl__desc">{mat.sourceOrigin}</dd>
          </div>
        )}
        <div className="ln-dl__row">
          <dt className="ln-dl__term">Dung lượng &amp; số trang</dt>
          <dd className="ln-dl__desc ln-num">
            {formatBytes(mat.sizeBytes)}
            {(activeTotalPages ?? mat.pageCount)
              ? ` · ${activeTotalPages ?? mat.pageCount} trang`
              : ''}
          </dd>
        </div>
        <div className="ln-dl__row">
          <dt className="ln-dl__term">Lớp văn bản</dt>
          <dd className="ln-dl__desc">{TEXT_LAYER_LABELS[mat.textLayerStatus]}</dd>
        </div>
        <div className="ln-dl__row">
          <dt className="ln-dl__term">Đáp án</dt>
          <dd className="ln-dl__desc">{ANSWERS_LABELS[mat.hasAnswers]}</dd>
        </div>
        <div className="ln-dl__row">
          <dt className="ln-dl__term">Trạng thái công bố</dt>
          <dd className="ln-dl__desc">
            <PublicationBadge value={mat.publicationStatus} size="sm" />
          </dd>
        </div>
        {mat.publicationNote && (
          <div className="ln-dl__row">
            <dt className="ln-dl__term">Ghi chú quyền công bố</dt>
            <dd className="ln-dl__desc">{sanitizeStudentText(mat.publicationNote)}</dd>
          </div>
        )}
        <div className="ln-dl__row">
          <dt className="ln-dl__term">Kiểm tra PII</dt>
          <dd className="ln-dl__desc">
            <span className={`ln-chip ${PII_LABELS[mat.piiStatus].chipClass}`}>
              {PII_LABELS[mat.piiStatus].alert ? (
                <ShieldAlert size={12} aria-hidden="true" />
              ) : (
                <ShieldCheck size={12} aria-hidden="true" />
              )}
              <span>{PII_LABELS[mat.piiStatus].label}</span>
            </span>
          </dd>
        </div>
        <div className="ln-dl__row">
          <dt className="ln-dl__term">SHA-256</dt>
          <dd className="ln-dl__desc">
            <button
              type="button"
              className="ln-copy-btn"
              onClick={() => {
                void handleCopySha(mat.sha256);
              }}
              title={`Sao chép SHA-256: ${mat.sha256}`}
            >
              <span>{mat.sha256.slice(0, 16)}…</span>
              {copiedSha ? (
                <Check size={12} aria-hidden="true" />
              ) : (
                <Copy size={12} aria-hidden="true" />
              )}
            </button>
          </dd>
        </div>
        {(mat.duplicateOf || mat.duplicateAliases.length > 0 || mat.nearDuplicateNote) && (
          <div className="ln-dl__row">
            <dt className="ln-dl__term">Bản trùng lặp</dt>
            <dd className="ln-dl__desc">
              {mat.duplicateOf && (
                <Link
                  to={routes.subjectMaterial(subjectId, mat.duplicateOf)}
                  className="ln-chip ln-chip--warning ln-chip--link"
                >
                  Bản chính: {mat.duplicateOf}
                </Link>
              )}
              {mat.duplicateAliases.map((alias) => (
                <span key={alias} className="ln-chip ln-chip--info">
                  {alias}
                </span>
              ))}
              {mat.nearDuplicateNote && (
                <span className="ln-muted">{sanitizeStudentText(mat.nearDuplicateNote)}</span>
              )}
            </dd>
          </div>
        )}
      </dl>
    </details>
  );

  // Clean centered screen for non-PDF (e.g. DOCX) or publication-gated restricted materials
  if (!isActivePdfView && officialMaterial) {
    const isPrivacyRestricted =
      officialMaterial.publicationStatus === 'HOLD_PRIVACY' ||
      officialMaterial.publicationStatus === 'REDACTION_REQUIRED' ||
      officialMaterial.piiStatus === 'REDACTION_REQUIRED';
    const restrictedCopy = getCalmRestrictedMessage(access?.reason ?? null);
    const metaSummary = [
      CLASSIFICATION_LABELS[officialMaterial.contentClassification],
      formatBytes(officialMaterial.sizeBytes),
      officialMaterial.pageCount ? `${officialMaterial.pageCount} trang` : null,
    ]
      .filter((part): part is string => Boolean(part))
      .join(' · ');

    return (
      <div className="ln-page">
        <article className="ln-viewer-centered">
          <button
            type="button"
            className="ln-viewer-back"
            onClick={handleReturn}
            aria-label={returnAriaLabel}
            title={returnAriaLabel}
          >
            <ArrowLeft size={15} aria-hidden="true" />
            <span>Quay lại</span>
          </button>

          <span
            className={[
              'ln-viewer-centered__icon',
              !isPdf
                ? 'ln-viewer-centered__icon--info'
                : isPrivacyRestricted
                  ? 'ln-viewer-centered__icon--error'
                  : '',
            ]
              .filter(Boolean)
              .join(' ')}
            aria-hidden="true"
          >
            {!isPdf ? (
              <FileText size={20} />
            ) : isPrivacyRestricted ? (
              <ShieldAlert size={20} />
            ) : (
              <Lock size={20} />
            )}
          </span>

          <h1 className="ln-viewer-centered__title">{resolvedTitle}</h1>
          <p className="ln-viewer-centered__meta">{metaSummary}</p>

          <p className="ln-viewer-centered__desc">
            {!isPdf
              ? `Trình xem trực tiếp chỉ hỗ trợ tệp PDF. Tệp này có định dạng ${extUpper}.${
                  access?.viewable ? '' : ` ${restrictedCopy.body}`
                }`
              : restrictedCopy.body}
          </p>

          {queryMeta.explicitPage && isPdf && (
            <p className="ln-viewer-centered__page-hint">
              Trang được trích dẫn: <strong>trang {queryMeta.explicitPage}</strong>
              {officialMaterial.pageCount ? ` / ${officialMaterial.pageCount}` : ''}.
            </p>
          )}

          <div className="ln-viewer-centered__actions">
            {replacementMaterial ? (
              <Link
                to={routes.subjectMaterial(subjectId, replacementMaterial.materialId, {
                  returnTo: queryMeta.returnTo ?? undefined,
                  returnLabel: queryMeta.returnLabel ?? undefined,
                })}
                className="ln-btn ln-btn--primary"
              >
                <span>Xem bản đề thi sạch thay thế</span>
              </Link>
            ) : !isPdf && access?.viewable && access.downloadUrl ? (
              <a
                href={access.downloadUrl}
                download={resolvedFilename}
                className="ln-btn ln-btn--primary"
              >
                <Download size={15} aria-hidden="true" />
                <span>Tải {extUpper} về máy</span>
              </a>
            ) : isPdf && !(officialMaterial.publicationStatus === 'LOCAL_ONLY' && isPrivacyRestricted) ? (
              <Link to={localUploadHref} className="ln-btn ln-btn--primary">
                <Upload size={15} aria-hidden="true" />
                <span>Thêm PDF cá nhân</span>
              </Link>
            ) : null}

            {access?.mode === 'RESTRICTED' && access.canonicalMaterialId && (
              <Link
                to={routes.subjectMaterial(subjectId, access.canonicalMaterialId, {
                  page: queryMeta.explicitPage ?? undefined,
                  returnTo: queryMeta.returnTo ?? undefined,
                  returnLabel: queryMeta.returnLabel ?? undefined,
                })}
                className="ln-btn"
              >
                <span>Mở bản chính</span>
              </Link>
            )}
          </div>

          {(linkedEntities.lessons.length > 0 || linkedEntities.exams.length > 0) && (
            <div className="ln-viewer-centered__links">
              {linkedEntities.lessons.length > 0 && (
                <div className="ln-sidebar-group">
                  <div className="ln-sidebar-group__title">
                    <span>Bài học liên quan</span>
                    <span className="ln-num">{linkedEntities.lessons.length}</span>
                  </div>
                  <div className="ln-linked-list">
                    {linkedEntities.lessons.map((les) => (
                      <Link
                        key={les.id}
                        to={routes.subjectLesson(subjectId, les.id)}
                        className="ln-linked-item"
                      >
                        <span className="ln-linked-item__top">
                          <span>{les.title}</span>
                        </span>
                        {les.pages.length > 0 && (
                          <span className="ln-muted">Trích dẫn: tr. {les.pages.join(', ')}</span>
                        )}
                      </Link>
                    ))}
                  </div>
                </div>
              )}

              {linkedEntities.exams.length > 0 && (
                <div className="ln-sidebar-group">
                  <div className="ln-sidebar-group__title">
                    <span>Đề thi liên kết</span>
                    <span className="ln-num">{linkedEntities.exams.length}</span>
                  </div>
                  <div className="ln-linked-list">
                    {linkedEntities.exams.map((ex) => (
                      <Link
                        key={ex.id}
                        to={routes.subjectExam(subjectId, ex.id)}
                        className="ln-linked-item"
                      >
                        <span className="ln-linked-item__top">
                          <span>{ex.title}</span>
                          <span className="ln-num">{ex.actualQuestionCount} câu</span>
                        </span>
                      </Link>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}

          {renderOfficialTechnicalDetails(officialMaterial)}
        </article>
      </div>
    );
  }

  const currentPageQuestions = linkedEntities.questions.filter((q) =>
    q.pages.includes(activePage),
  );
  const visibleQuestions = showAllLinkedQuestions
    ? linkedEntities.questions
    : linkedEntities.questions.slice(0, MAX_LINKED_QUESTIONS_PREVIEW);

  const openTabHref = customPdf
    ? (customBlobUrl ?? undefined)
    : access?.viewable
      ? (access.url ?? undefined)
      : undefined;
  const downloadHref = customPdf
    ? (customBlobUrl ?? undefined)
    : access?.viewable
      ? (access.downloadUrl ?? undefined)
      : undefined;

  const toolbarExtra = (
    <div className="ln-viewer-extra">
      <button
        type="button"
        className={`es-btn es-btn--sm es-btn--icon ${activeBookmark ? 'es-btn--tint' : 'es-btn--ghost'}`}
        aria-pressed={Boolean(activeBookmark)}
        disabled={bookmarkBusy}
        onClick={handleToggleCurrentPageBookmark}
        aria-label={
          activeBookmark
            ? `Bỏ đánh dấu trang ${activePage}`
            : `Đánh dấu trang ${activePage}`
        }
        title={
          activeBookmark
            ? `Bỏ đánh dấu trang ${activePage}`
            : `Đánh dấu trang ${activePage}`
        }
      >
        {activeBookmark ? (
          <BookmarkCheck size={15} strokeWidth={2} aria-hidden="true" />
        ) : (
          <Bookmark size={15} strokeWidth={2} aria-hidden="true" />
        )}
      </button>
      <button
        type="button"
        className={`es-btn es-btn--sm ${sidebarOpen ? 'es-btn--tint' : 'es-btn--ghost'}`}
        aria-expanded={sidebarOpen}
        aria-controls="ln-viewer-info-drawer"
        aria-label={
          pageBookmarks.length > 0
            ? `Thông tin và ${pageBookmarks.length} trang đã đánh dấu`
            : 'Thông tin tài liệu và đánh dấu trang'
        }
        title="Thông tin & đánh dấu trang"
        onClick={() => setSidebarOpen((prev) => !prev)}
      >
        <Info size={15} strokeWidth={2} aria-hidden="true" />
        <span className="es-pdf__info-label">
          Thông tin{pageBookmarks.length > 0 ? ` (${pageBookmarks.length})` : ''}
        </span>
      </button>
    </div>
  );

  return (
    <div className="ln-viewer-shell">
      <div
        className={`ln-viewer-layout ${!sidebarOpen ? 'ln-viewer-layout--full' : ''}`}
      >
        <div className="ln-viewer-stage">
          {customPdf ? (
            <PdfViewer
              key={`${subjectId}:${customPdf.pdfId}:${queryMeta.explicitPage ?? 'resume'}`}
              source={customPdf.blob}
              title={resolvedTitle}
              titleAs="h1"
              initialPage={viewerTargetPage}
              onPageChange={handlePageChange}
              filename={resolvedFilename}
              allowDownload={false}
              returnLabel="Quay lại"
              returnAriaLabel={returnAriaLabel}
              onReturn={handleReturn}
              toolbarExtra={toolbarExtra}
            />
          ) : officialMaterial && access?.viewable && access.url ? (
            <PdfViewer
              key={`${subjectId}:${effectiveMaterial?.materialId ?? officialMaterial.materialId}:${queryMeta.explicitPage ?? 'resume'}`}
              source={access.url}
              title={resolvedTitle}
              titleAs="h1"
              initialPage={viewerTargetPage}
              onPageChange={handlePageChange}
              filename={downloadFilename}
              allowDownload={false}
              returnLabel="Quay lại"
              returnAriaLabel={returnAriaLabel}
              onReturn={handleReturn}
              toolbarExtra={toolbarExtra}
            />
          ) : null}
        </div>

        {/* Backdrop for narrow/mobile slide-over drawer */}
        {sidebarOpen && isDrawerViewport && (
          <button
            type="button"
            className="ln-viewer-backdrop"
            tabIndex={-1}
            aria-label="Đóng bảng thông tin"
            onClick={() => setSidebarOpen(false)}
          />
        )}

        {/* Collapsible Info & Bookmarks Side Panel (closed by default) */}
        {sidebarOpen && (
          <aside
            id="ln-viewer-info-drawer"
            className={`ln-viewer-sidebar ${isDrawerViewport ? 'ln-viewer-sidebar--drawer' : ''}`}
            aria-label="Thông tin tài liệu và trang đã đánh dấu"
            role={isDrawerViewport ? 'dialog' : undefined}
            aria-modal={isDrawerViewport ? true : undefined}
          >
            <div className="ln-viewer-sidebar__head">
              <span className="ln-viewer-sidebar__title">Thông tin</span>
              <button
                type="button"
                className="ln-btn ln-btn--ghost ln-btn--sm ln-btn--icon"
                onClick={() => setSidebarOpen(false)}
                aria-label="Đóng bảng thông tin"
                title="Đóng"
              >
                <X size={16} aria-hidden="true" />
              </button>
            </div>

            <div className="ln-viewer-sidebar__body scroll-region">
              {/* Summary & strictly-gated file actions */}
              <div className="ln-sidebar-group">
                <p className="ln-viewer-doc-name">{resolvedTitle}</p>
                <p className="ln-muted">
                  {customPdf
                    ? `PDF cá nhân · ${formatBytes(customPdf.sizeBytes)}`
                    : `${subjectMeta.courseCode} · ${CLASSIFICATION_LABELS[officialMaterial!.contentClassification]} · ${formatBytes(officialMaterial!.sizeBytes)}`}
                  {activeTotalPages ? ` · ${activeTotalPages} trang` : ''}
                </p>
                {savedProgress &&
                  !queryMeta.explicitPage &&
                  savedProgress.lastPage > 1 && (
                    <p className="ln-muted">
                      Tiếp tục từ trang {savedProgress.lastPage}.
                    </p>
                  )}
                {customPdf && (
                  <p className="ln-muted">
                    Chỉ lưu trên trình duyệt của bạn, không tải lên mạng.
                  </p>
                )}
                {officialMaterial?.publicationStatus === 'DUPLICATE_ALIAS' &&
                  canonicalMaterial && (
                    <p className="ln-muted">
                      Trùng nội dung với{' '}
                      <Link
                        to={routes.subjectMaterial(subjectId, canonicalMaterial.materialId)}
                      >
                        {stripSubjectPrefix(
                          normalizeNfc(canonicalMaterial.displayTitle),
                          subjectId,
                        )}
                      </Link>
                      .
                    </p>
                  )}
                {(openTabHref || downloadHref) && (
                  <div className="ln-mat-actions">
                    {openTabHref && (
                      <a
                        href={openTabHref}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="ln-btn ln-btn--sm"
                      >
                        <ExternalLink size={14} aria-hidden="true" />
                        <span>Mở tab mới</span>
                      </a>
                    )}
                    {downloadHref && (
                      <a
                        href={downloadHref}
                        download={downloadFilename}
                        className="ln-btn ln-btn--sm"
                      >
                        <Download size={14} aria-hidden="true" />
                        <span>Tải xuống</span>
                      </a>
                    )}
                  </div>
                )}
              </div>

              {/* Single Per-PDF Page Bookmarks List & Add Form */}
              <section className="ln-sidebar-group" aria-label="Trang đã đánh dấu">
                <div className="ln-sidebar-group__title">
                  <span>Trang đã đánh dấu</span>
                  <span className="ln-num">{pageBookmarks.length}</span>
                </div>

                <form className="ln-page-bm-form" onSubmit={handleSubmitSidebarBookmark}>
                  <label htmlFor={sidebarNoteInputId} className="sr-only">
                    Ghi chú đánh dấu trang {activePage}
                  </label>
                  <input
                    id={sidebarNoteInputId}
                    type="text"
                    className="ln-page-bm-input"
                    maxLength={MAX_PAGE_BOOKMARK_LABEL}
                    value={sidebarNoteDraft}
                    onChange={(e) => setSidebarNoteDraft(e.target.value)}
                    placeholder={
                      activeBookmark
                        ? `Đổi nhãn tr. ${activePage}…`
                        : `Nhãn cho tr. ${activePage} (tùy chọn)…`
                    }
                  />
                  <button
                    type="submit"
                    className="ln-btn ln-btn--tint ln-btn--sm"
                    disabled={bookmarkBusy}
                  >
                    {activeBookmark ? 'Cập nhật' : `Lưu tr. ${activePage}`}
                  </button>
                </form>

                {pageBookmarks.length === 0 ? (
                  <p className="ln-muted">Chưa có trang nào được đánh dấu.</p>
                ) : (
                  <ul className="ln-page-bm-list">
                    {pageBookmarks.map((bm) => {
                      const isCurrent = bm.page === activePage;
                      const isEditing = editingBookmarkPage === bm.page;

                      if (isEditing) {
                        return (
                          <li
                            key={bm.page}
                            className="ln-page-bm-item ln-page-bm-item--editing"
                          >
                            <form
                              className="ln-page-bm-edit-form"
                              onSubmit={(e) => handleSubmitInlineRename(e, bm.page)}
                            >
                              <input
                                type="text"
                                className="ln-page-bm-input"
                                maxLength={MAX_PAGE_BOOKMARK_LABEL}
                                value={editingBookmarkDraft}
                                onChange={(e) => setEditingBookmarkDraft(e.target.value)}
                                aria-label={`Sửa nhãn cho trang ${bm.page}`}
                                placeholder={`Trang ${bm.page}`}
                                autoFocus
                              />
                              <div className="ln-page-bm-item__edit-actions">
                                <button
                                  type="button"
                                  className="ln-btn ln-btn--ghost ln-btn--sm"
                                  onClick={() => {
                                    setEditingBookmarkPage(null);
                                    setEditingBookmarkDraft('');
                                  }}
                                >
                                  Hủy
                                </button>
                                <button
                                  type="submit"
                                  className="ln-btn ln-btn--primary ln-btn--sm"
                                  disabled={bookmarkBusy}
                                >
                                  Lưu
                                </button>
                              </div>
                            </form>
                          </li>
                        );
                      }

                      return (
                        <li
                          key={bm.page}
                          className={`ln-page-bm-item ${isCurrent ? 'ln-page-bm-item--active' : ''}`}
                        >
                          <button
                            type="button"
                            className="ln-page-bm-item__jump"
                            onClick={() => handleJumpToPage(bm.page)}
                            title={`Đi tới trang ${bm.page}: ${bm.label}`}
                          >
                            <span className="ln-page-bm-item__page">tr. {bm.page}</span>
                            <span className="ln-page-bm-item__text">{bm.label}</span>
                          </button>
                          <span className="ln-page-bm-item__actions">
                            <button
                              type="button"
                              className="ln-page-bm-icon-btn"
                              disabled={bookmarkBusy}
                              onClick={() => {
                                setEditingBookmarkPage(bm.page);
                                setEditingBookmarkDraft(bm.label);
                              }}
                              aria-label={`Sửa nhãn trang ${bm.page}`}
                              title={`Sửa nhãn trang ${bm.page}`}
                            >
                              <Pencil size={13} aria-hidden="true" />
                            </button>
                            <button
                              type="button"
                              className="ln-page-bm-icon-btn ln-page-bm-icon-btn--danger"
                              disabled={bookmarkBusy}
                              onClick={() => {
                                void handleDeletePageBookmark(bm.page);
                              }}
                              aria-label={`Xóa đánh dấu trang ${bm.page}`}
                              title={`Xóa đánh dấu trang ${bm.page}`}
                            >
                              <Trash2 size={13} aria-hidden="true" />
                            </button>
                          </span>
                        </li>
                      );
                    })}
                  </ul>
                )}
              </section>

              {/* Related study items for official materials */}
              {officialMaterial && linkedEntities.exams.length > 0 && (
                <div className="ln-sidebar-group">
                  <div className="ln-sidebar-group__title">
                    <span>Đề thi liên kết</span>
                    <span className="ln-num">{linkedEntities.exams.length}</span>
                  </div>
                  <div className="ln-linked-list">
                    {linkedEntities.exams.map((ex) => (
                      <Link
                        key={ex.id}
                        to={routes.subjectExam(subjectId, ex.id)}
                        className="ln-linked-item"
                      >
                        <span className="ln-linked-item__top">
                          <span>{ex.title}</span>
                          <span className="ln-num">{ex.actualQuestionCount} câu</span>
                        </span>
                        <span className="ln-muted">
                          {formatSemester(ex.semester)}
                          {ex.pdfPageStart ? ` · từ tr. ${ex.pdfPageStart}` : ''}
                        </span>
                      </Link>
                    ))}
                  </div>
                </div>
              )}

              {officialMaterial && linkedEntities.lessons.length > 0 && (
                <div className="ln-sidebar-group">
                  <div className="ln-sidebar-group__title">
                    <span>Bài học liên quan</span>
                    <span className="ln-num">{linkedEntities.lessons.length}</span>
                  </div>
                  <div className="ln-linked-list">
                    {linkedEntities.lessons.map((les) => (
                      <Link
                        key={les.id}
                        to={routes.subjectLesson(subjectId, les.id)}
                        className="ln-linked-item"
                      >
                        <span className="ln-linked-item__top">
                          <span>{les.title}</span>
                        </span>
                        {les.pages.length > 0 && (
                          <span className="ln-muted">Trích dẫn: tr. {les.pages.join(', ')}</span>
                        )}
                      </Link>
                    ))}
                  </div>
                </div>
              )}

              {officialMaterial && currentPageQuestions.length > 0 && (
                <div className="ln-sidebar-group">
                  <div className="ln-sidebar-group__title">
                    <span>Câu hỏi ở trang {activePage}</span>
                    <span className="ln-num">{currentPageQuestions.length}</span>
                  </div>
                  <div className="ln-linked-list">
                    {currentPageQuestions.map((q) => (
                      <Link
                        key={`cur-${q.id}`}
                        to={routes.subjectPractice(subjectId, { question: q.id })}
                        className="ln-linked-item"
                      >
                        <span className="ln-linked-item__top">
                          <span>{q.questionNumber ? `Câu ${q.questionNumber}` : 'Câu hỏi'}</span>
                          <VerificationBadge
                            value={q.verificationStatus}
                            size="sm"
                            compact
                            showIcon={false}
                          />
                        </span>
                        <span className="ln-linked-item__preview">
                          {sanitizeStudentText(q.stemPreview)}
                        </span>
                      </Link>
                    ))}
                  </div>
                </div>
              )}

              {officialMaterial && linkedEntities.questions.length > 0 && (
                <div className="ln-sidebar-group">
                  <div className="ln-sidebar-group__title">
                    <span>Câu hỏi trích dẫn</span>
                    <span className="ln-num">{linkedEntities.questions.length}</span>
                  </div>
                  <div className="ln-linked-list">
                    {visibleQuestions.map((q) => (
                      <Link
                        key={q.id}
                        to={routes.subjectPractice(subjectId, { question: q.id })}
                        className="ln-linked-item"
                      >
                        <span className="ln-linked-item__top">
                          <span>
                            {q.questionNumber ? `Câu ${q.questionNumber}` : 'Câu hỏi'}
                            {q.pages.length > 0 ? ` · tr. ${q.pages.slice(0, 3).join(', ')}` : ''}
                          </span>
                          <VerificationBadge
                            value={q.verificationStatus}
                            size="sm"
                            compact
                            showIcon={false}
                          />
                        </span>
                        <span className="ln-linked-item__preview">
                          {sanitizeStudentText(q.stemPreview)}
                        </span>
                      </Link>
                    ))}
                  </div>
                  {linkedEntities.questions.length > MAX_LINKED_QUESTIONS_PREVIEW && (
                    <button
                      type="button"
                      className="ln-btn ln-btn--ghost ln-btn--sm"
                      onClick={() => setShowAllLinkedQuestions((prev) => !prev)}
                    >
                      {showAllLinkedQuestions
                        ? 'Thu gọn'
                        : `Xem tất cả ${linkedEntities.questions.length} câu`}
                    </button>
                  )}
                </div>
              )}

              {/* Technical metadata tucked inside collapsed disclosure */}
              {customPdf ? (
                <details className="ln-tech-details">
                  <summary className="ln-tech-details__summary">Chi tiết kỹ thuật</summary>
                  <dl className="ln-dl ln-tech-details__body">
                    <div className="ln-dl__row">
                      <dt className="ln-dl__term">Tên tệp</dt>
                      <dd className="ln-dl__desc ln-mono">{resolvedFilename}</dd>
                    </div>
                    <div className="ln-dl__row">
                      <dt className="ln-dl__term">Ngày thêm</dt>
                      <dd className="ln-dl__desc">
                        {formatDateVi(new Date(customPdf.importedAt))}
                      </dd>
                    </div>
                    <div className="ln-dl__row">
                      <dt className="ln-dl__term">Mã cục bộ</dt>
                      <dd className="ln-dl__desc ln-mono">{customPdf.pdfId}</dd>
                    </div>
                    {customPdf.sha256 && (
                      <div className="ln-dl__row">
                        <dt className="ln-dl__term">SHA-256</dt>
                        <dd className="ln-dl__desc">
                          <button
                            type="button"
                            className="ln-copy-btn"
                            onClick={() => {
                              if (customPdf.sha256) {
                                void handleCopySha(customPdf.sha256);
                              }
                            }}
                            title={customPdf.sha256}
                          >
                            <span>{customPdf.sha256.slice(0, 16)}…</span>
                            {copiedSha ? (
                              <Check size={12} aria-hidden="true" />
                            ) : (
                              <Copy size={12} aria-hidden="true" />
                            )}
                          </button>
                        </dd>
                      </div>
                    )}
                  </dl>
                </details>
              ) : officialMaterial ? (
                renderOfficialTechnicalDetails(officialMaterial)
              ) : null}
            </div>
          </aside>
        )}
      </div>
    </div>
  );
}
