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
  BookOpen,
  Check,
  Copy,
  Download,
  FileText,
  FileWarning,
  HardDrive,
  HelpCircle,
  Info,
  Lock,
  PanelRightClose,
  PanelRightOpen,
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
import { EmptyState } from '@/components/EmptyState';
import { LoadingSkeleton } from '@/components/LoadingSkeleton';
import { PdfViewer } from '@/components/PdfViewer';
import type { SourceLinkRouteState } from '@/components/SourceLinkChip';
import { PublicationBadge, VerificationBadge } from '@/components/StatusBadge';
import { SubjectBadge } from '@/components/SubjectBadge';
import { resolveMaterialAccess } from '@/core/engine/packLoader';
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
import { formatBytes, formatDateVi, normalizeNfc } from '@/core/utils';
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
  const trimmed = semester.trim();
  if (/^\d{5}$/.test(trimmed)) {
    return `HK ${trimmed.slice(0, 4)}.${trimmed.slice(4)}`;
  }
  return `HK ${trimmed}`;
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
  const topbarNoteInputId = useId();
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

  const [sidebarOpen, setSidebarOpen] = useState<boolean>(() =>
    typeof window !== 'undefined' ? window.innerWidth > 1080 : true,
  );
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
  const [topbarNoteOpen, setTopbarNoteOpen] = useState(false);
  const [topbarNoteDraft, setTopbarNoteDraft] = useState('');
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
    setCopiedSha(false);
    setActiveTotalPages(null);
    setCustomPdf(null);
    setSavedProgress(null);
    setPageBookmarks([]);
    setTopbarNoteOpen(false);
    setTopbarNoteDraft('');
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
    return (
      pack.materials.find(
        (m) =>
          m.subjectId === subjectId &&
          m.materialId === officialMaterial.duplicateOf,
      ) ?? null
    );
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

  // Sync topbar inline note draft smoothly when turning to a different page
  useEffect(() => {
    setTopbarNoteOpen(false);
    setTopbarNoteDraft('');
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
      } catch (err) {
        if (loadTokenRef.current !== token) return;
        pushToast({
          tone: 'error',
          title: 'Không thể lưu đánh dấu trang',
          description: err instanceof Error ? err.message : 'IndexedDB có thể đang bị chặn.',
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
        if (safePage === activePage) {
          setTopbarNoteOpen(false);
          setTopbarNoteDraft('');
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

  const handleOpenTopbarNoteEditor = useCallback(() => {
    setTopbarNoteDraft(
      activeBookmark && activeBookmark.label !== `Trang ${activePage}`
        ? activeBookmark.label
        : '',
    );
    setTopbarNoteOpen((prev) => !prev);
  }, [activeBookmark, activePage]);

  const handleSubmitTopbarNote = useCallback(
    (e: FormEvent<HTMLFormElement>) => {
      e.preventDefault();
      if (bookmarkBusy) return;
      void handleUpsertPageBookmark(activePage, topbarNoteDraft).then(() => {
        setTopbarNoteOpen(false);
      });
    },
    [bookmarkBusy, activePage, topbarNoteDraft, handleUpsertPageBookmark],
  );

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
          title: 'Đã sao chép SHA-256 đầy đủ',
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
        <EmptyState
          title="Đường dẫn tài liệu không hợp lệ"
          description="Không xác định được học phần hoặc mã tài liệu."
          action={
            <Link to={routes.home()} className="ln-btn ln-btn--primary">
              Về trang chủ
            </Link>
          }
        />
      </div>
    );
  }

  // Enforce strict timed exam isolation before loading PDF bytes (REG-019 / REG-009)
  if (examNavigationLock?.active) {
    return (
      <div className="ln-page">
        <EmptyState
          icon={<Lock size={28} />}
          title="Đang khóa trình xem học liệu trong phiên thi thử"
          description={`Bạn đang làm bài thi tính giờ "${examNavigationLock.title}". Vui lòng hoàn thành hoặc nộp bài trước khi mở tài liệu gốc.`}
          action={
            <Link
              to={routes.subjectMockAttempt(
                examNavigationLock.subjectId,
                examNavigationLock.attemptId,
                { mode: 'take' },
              )}
              className="ln-btn ln-btn--primary"
            >
              Quay lại bài thi thử
            </Link>
          }
        />
      </div>
    );
  }

  const subjectMeta = SUBJECT_REGISTRY[subjectId];
  const libraryHref = routes.subjectLibrary(subjectId);
  const localUploadHref = `${libraryHref}?tab=local`;
  const returnBtnLabel = queryMeta.returnLabel
    ? `Quay lại ${queryMeta.returnLabel}`
    : 'Quay lại câu hỏi / bài học';

  // Wait for custom PDF or pack metadata before resolving missing state
  const waitingForPack =
    !queryMeta.isCustomCandidate &&
    injectedPack === undefined &&
    packResult.loading;

  if (customLoading || waitingForPack || !progressReady) {
    return (
      <div className="ln-page ln-page--wide">
        <div className="ln-viewer-topbar">
          <div className="ln-viewer-topbar__nav">
            {queryMeta.returnTo && (
              <button
                type="button"
                className="ln-btn ln-btn--primary ln-btn--sm"
                onClick={handleReturn}
              >
                <ArrowLeft size={15} aria-hidden="true" />
                <span>{returnBtnLabel}</span>
              </button>
            )}
            <Link to={libraryHref} className="ln-btn ln-btn--sm">
              <ArrowLeft size={15} aria-hidden="true" />
              <span>Về thư viện học liệu</span>
            </Link>
          </div>
        </div>
        <LoadingSkeleton variant="pdf" label="Đang chuẩn bị tài liệu PDF…" />
      </div>
    );
  }

  // Error loading pack when viewing official material
  if (!customPdf && !officialMaterial && packResult.error && !queryMeta.isCustomCandidate) {
    return (
      <div className="ln-page">
        <EmptyState
          icon={<AlertTriangle size={28} />}
          title="Không thể tải thông tin tài liệu"
          description={packResult.error}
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
          secondaryAction={
            <Link to={libraryHref} className="ln-btn">
              Về thư viện học liệu
            </Link>
          }
        />
      </div>
    );
  }

  // Neither official material nor local custom PDF found for this subject
  if (!customPdf && !officialMaterial) {
    return (
      <div className="ln-page">
        <EmptyState
          icon={<FileWarning size={28} />}
          title={
            queryMeta.isCustomCandidate
              ? 'Không tìm thấy PDF cá nhân trên trình duyệt này'
              : 'Không tìm thấy tài liệu trong học phần'
          }
          description={
            queryMeta.isCustomCandidate
              ? `Tệp cục bộ "${materialId}" có thể đã bị xóa hoặc được nạp ở một trình duyệt/thiết bị khác. PDF cá nhân không tự đồng bộ qua mạng.`
              : `Mã tài liệu "${materialId}" không thuộc danh mục của môn ${subjectMeta.courseCode}.`
          }
          action={
            <Link
              to={queryMeta.isCustomCandidate ? localUploadHref : libraryHref}
              className="ln-btn ln-btn--primary"
            >
              {queryMeta.isCustomCandidate
                ? 'Nạp lại PDF cá nhân'
                : 'Về thư viện học liệu'}
            </Link>
          }
          secondaryAction={
            queryMeta.returnTo ? (
              <button
                type="button"
                className="ln-btn"
                onClick={handleReturn}
              >
                <ArrowLeft size={14} aria-hidden="true" />
                <span>{returnBtnLabel}</span>
              </button>
            ) : undefined
          }
        />
      </div>
    );
  }

  const resolvedTitle = customPdf
    ? normalizeNfc(customPdf.fileName)
    : normalizeNfc(officialMaterial!.displayTitle);
  const resolvedFilename = customPdf
    ? normalizeNfc(customPdf.fileName)
    : normalizeNfc(officialMaterial!.originalFilename);
  const isPdf = customPdf
    ? true
    : officialMaterial!.extension.toLowerCase() === 'pdf';
  const extUpper = customPdf
    ? 'PDF'
    : officialMaterial!.extension.toUpperCase();

  const access = officialMaterial
    ? resolveMaterialAccess(officialMaterial)
    : null;

  const isPrivacyRestricted =
    officialMaterial?.publicationStatus === 'HOLD_PRIVACY' ||
    officialMaterial?.publicationStatus === 'REDACTION_REQUIRED';

  const canBookmarkPages = Boolean(
    customPdf || (isPdf && officialMaterial && access?.viewable && access.url),
  );

  const currentPageQuestions = linkedEntities.questions.filter((q) =>
    q.pages.includes(activePage),
  );
  const visibleQuestions = showAllLinkedQuestions
    ? linkedEntities.questions
    : linkedEntities.questions.slice(0, MAX_LINKED_QUESTIONS_PREVIEW);

  return (
    <div className="ln-page ln-page--wide">
      {/* Top Navigation & Context Bar */}
      <header className="ln-viewer-topbar">
        <div className="ln-viewer-topbar__nav">
          {queryMeta.returnTo && (
            <button
              type="button"
              className="ln-btn ln-btn--primary ln-btn--sm"
              onClick={handleReturn}
            >
              <ArrowLeft size={15} aria-hidden="true" />
              <span>{returnBtnLabel}</span>
            </button>
          )}
          <Link to={libraryHref} className="ln-btn ln-btn--sm">
            <ArrowLeft size={15} aria-hidden="true" />
            <span>Về thư viện học liệu</span>
          </Link>
        </div>

        <div className="ln-viewer-topbar__title">
          <h1 className="ln-viewer-topbar__heading" title={resolvedTitle}>
            {resolvedTitle}
          </h1>
          <span className="ln-viewer-topbar__sub" title={resolvedFilename}>
            {subjectMeta.courseCode} · {materialId} · {resolvedFilename}
            {isPdf && activeTotalPages
              ? ` · Trang ${activePage}/${activeTotalPages}`
              : ''}
          </span>
        </div>

        <div className="ln-viewer-topbar__nav">
          {canBookmarkPages && (
            <>
              <button
                type="button"
                className={`ln-btn ln-btn--sm ${activeBookmark ? 'ln-btn--tint' : ''}`}
                aria-pressed={Boolean(activeBookmark)}
                disabled={bookmarkBusy}
                onClick={handleToggleCurrentPageBookmark}
                title={
                  activeBookmark
                    ? `Bỏ đánh dấu trang ${activePage} (${activeBookmark.label})`
                    : `Đánh dấu trang ${activePage} để quay lại nhanh`
                }
              >
                {activeBookmark ? (
                  <>
                    <BookmarkCheck size={15} aria-hidden="true" />
                    <span>Đã đánh dấu tr. {activePage}</span>
                  </>
                ) : (
                  <>
                    <Bookmark size={15} aria-hidden="true" />
                    <span>Đánh dấu trang này</span>
                  </>
                )}
              </button>
              <button
                type="button"
                className="ln-btn ln-btn--ghost ln-btn--sm ln-btn--icon"
                aria-expanded={topbarNoteOpen}
                aria-label={
                  activeBookmark
                    ? `Sửa nhãn đánh dấu trang ${activePage}`
                    : `Đánh dấu trang ${activePage} kèm ghi chú ngắn`
                }
                title={
                  activeBookmark
                    ? `Sửa nhãn đánh dấu trang ${activePage}`
                    : `Đánh dấu trang ${activePage} kèm ghi chú ngắn`
                }
                disabled={bookmarkBusy}
                onClick={handleOpenTopbarNoteEditor}
              >
                <Pencil size={14} aria-hidden="true" />
              </button>
            </>
          )}
          <button
            type="button"
            className="ln-btn ln-btn--sm"
            aria-expanded={sidebarOpen}
            aria-controls="ln-viewer-provenance-sidebar"
            onClick={() => setSidebarOpen((prev) => !prev)}
          >
            {sidebarOpen ? (
              <>
                <PanelRightClose size={15} aria-hidden="true" />
                <span>Ẩn thông tin</span>
              </>
            ) : (
              <>
                <PanelRightOpen size={15} aria-hidden="true" />
                <span>
                  Nguồn &amp; liên kết
                  {pageBookmarks.length > 0 ? ` (${pageBookmarks.length})` : ''}
                </span>
              </>
            )}
          </button>
        </div>
      </header>

      {/* Main Split Area: PDF Viewer + Provenance Sidebar */}
      <div
        className={`ln-viewer-layout ${!sidebarOpen ? 'ln-viewer-layout--full' : ''}`}
      >
        <div className="ln-viewer-stage">
          {canBookmarkPages && topbarNoteOpen && (
            <form
              className="ln-page-bm-bar"
              onSubmit={handleSubmitTopbarNote}
              aria-label={`Ghi chú đánh dấu trang ${activePage}`}
            >
              <label htmlFor={topbarNoteInputId} className="ln-page-bm-bar__label">
                <Bookmark size={14} aria-hidden="true" />
                <span>Nhãn trang {activePage}:</span>
              </label>
              <input
                id={topbarNoteInputId}
                type="text"
                className="ln-page-bm-input"
                maxLength={MAX_PAGE_BOOKMARK_LABEL}
                value={topbarNoteDraft}
                onChange={(e) => setTopbarNoteDraft(e.target.value)}
                placeholder={`Tùy chọn (mặc định: Trang ${activePage}), vd: Công thức SVM, Câu 14…`}
                autoFocus
              />
              <button
                type="submit"
                className="ln-btn ln-btn--primary ln-btn--sm"
                disabled={bookmarkBusy}
              >
                <Check size={14} aria-hidden="true" />
                <span>{activeBookmark ? 'Cập nhật' : 'Lưu dấu'}</span>
              </button>
              <button
                type="button"
                className="ln-btn ln-btn--ghost ln-btn--sm"
                onClick={() => setTopbarNoteOpen(false)}
              >
                Hủy
              </button>
            </form>
          )}
          {customPdf ? (
            <>
              <div className="ln-banner ln-banner--infra" role="note">
                <div className="ln-banner__body">
                  <HardDrive
                    size={16}
                    className="ln-banner__icon"
                    aria-hidden="true"
                  />
                  <span>
                    <strong>PDF cá nhân (chỉ lưu cục bộ):</strong> đang đọc trực tiếp từ IndexedDB
                    trên trình duyệt này. Tiến độ trang đọc được tự động ghi nhớ.
                  </span>
                </div>
              </div>
              <PdfViewer
                key={`${subjectId}:${customPdf.pdfId}:${queryMeta.explicitPage ?? 'resume'}`}
                source={customPdf.blob}
                title={resolvedTitle}
                subtitle={`PDF cá nhân · ${formatBytes(customPdf.sizeBytes)}`}
                initialPage={viewerTargetPage}
                onPageChange={handlePageChange}
                downloadUrl={customBlobUrl ?? undefined}
                openNewTabUrl={customBlobUrl ?? undefined}
                filename={resolvedFilename}
                publicationStatus="LOCAL_ONLY"
                returnLabel={queryMeta.returnTo ? returnBtnLabel : undefined}
                onReturn={queryMeta.returnTo ? handleReturn : undefined}
              />
            </>
          ) : !isPdf && officialMaterial ? (
            /* Honest non-PDF / DOCX Card — no broken iframe */
            <div className="ln-unavailable-card">
              <div className="ln-unavailable-card__head">
                <span className="ln-unavailable-card__icon ln-unavailable-card__icon--docx">
                  <FileText size={22} aria-hidden="true" />
                </span>
                <div className="ln-mat-title-group">
                  <div className="ln-mat-badges">
                    <span className="ln-chip ln-chip--mono ln-chip--info">
                      {extUpper}
                    </span>
                    <PublicationBadge
                      value={officialMaterial.publicationStatus}
                      size="sm"
                    />
                  </div>
                  <h2 className="ln-mat-title">{resolvedTitle}</h2>
                  <p className="ln-header__desc">
                    Trình xem tích hợp PDF.js chỉ hỗ trợ xem trực tiếp tệp <code>.pdf</code>. Tệp
                    này có định dạng <strong>{extUpper}</strong> ({formatBytes(officialMaterial.sizeBytes)}),
                    không dùng khung nhúng iframe để tránh lỗi hiển thị trên trình duyệt.
                  </p>
                </div>
              </div>

              {access?.viewable && access.downloadUrl ? (
                <div className="ln-mat-actions">
                  <a
                    href={access.downloadUrl}
                    download={resolvedFilename}
                    className="ln-btn ln-btn--primary"
                  >
                    <Download size={16} aria-hidden="true" />
                    <span>Tải {extUpper} về máy</span>
                  </a>
                  <Link to={libraryHref} className="ln-btn">
                    Về thư viện học liệu
                  </Link>
                </div>
              ) : (
                <div className="ln-banner ln-banner--warning">
                  <div className="ln-banner__body">
                    <Lock size={16} className="ln-banner__icon" aria-hidden="true" />
                    <span>
                      {access?.noteVi ??
                        'Tệp chưa được duyệt phát hành công khai trên môi trường web.'}
                    </span>
                  </div>
                </div>
              )}
            </div>
          ) : officialMaterial && access?.viewable && access.url ? (
            <>
              {savedProgress &&
                !queryMeta.explicitPage &&
                savedProgress.lastPage > 1 && (
                  <div className="ln-banner ln-banner--accent" role="status">
                    <div className="ln-banner__body">
                      <BookOpen
                        size={16}
                        className="ln-banner__icon"
                        aria-hidden="true"
                      />
                      <span>
                        Đã khôi phục vị trí đọc gần nhất:{' '}
                        <strong>trang {savedProgress.lastPage}</strong>
                        {savedProgress.totalPages
                          ? ` / ${savedProgress.totalPages}`
                          : ''}
                        .
                      </span>
                    </div>
                  </div>
                )}

              {officialMaterial.publicationStatus === 'DUPLICATE_ALIAS' &&
                canonicalMaterial && (
                  <div className="ln-banner ln-banner--info" role="note">
                    <div className="ln-banner__body">
                      <Copy
                        size={16}
                        className="ln-banner__icon"
                        aria-hidden="true"
                      />
                      <span>
                        Tệp <code>{officialMaterial.materialId}</code> trùng khớp hoàn toàn byte
                        (SHA-256) với tài liệu chính{' '}
                        <strong>{canonicalMaterial.materialId}</strong> (
                        {normalizeNfc(canonicalMaterial.originalFilename)}).
                      </span>
                    </div>
                  </div>
                )}

              <PdfViewer
                key={`${subjectId}:${officialMaterial.materialId}:${queryMeta.explicitPage ?? 'resume'}`}
                source={access.url}
                title={resolvedTitle}
                subtitle={`${officialMaterial.materialId} · ${formatBytes(officialMaterial.sizeBytes)}${officialMaterial.semester ? ` · ${formatSemester(officialMaterial.semester)}` : ''}`}
                initialPage={viewerTargetPage}
                onPageChange={handlePageChange}
                downloadUrl={access.downloadUrl}
                openNewTabUrl={access.url}
                filename={resolvedFilename}
                publicationStatus={officialMaterial.publicationStatus}
                returnLabel={queryMeta.returnTo ? returnBtnLabel : undefined}
                onReturn={queryMeta.returnTo ? handleReturn : undefined}
              />
            </>
          ) : officialMaterial ? (
            /* Graceful Restricted / Unavailable Card in Production */
            <div className="ln-unavailable-card" role="region" aria-label="Tài liệu chưa khả dụng công khai">
              <div className="ln-unavailable-card__head">
                <span
                  className={`ln-unavailable-card__icon ${isPrivacyRestricted ? 'ln-unavailable-card__icon--privacy' : ''}`}
                >
                  {isPrivacyRestricted ? (
                    <ShieldAlert size={22} aria-hidden="true" />
                  ) : (
                    <Lock size={22} aria-hidden="true" />
                  )}
                </span>
                <div className="ln-mat-title-group">
                  <div className="ln-mat-badges">
                    <SubjectBadge subjectId={subjectId} variant="code" size="sm" />
                    <span className="ln-chip ln-chip--mono">
                      {officialMaterial.materialId}
                    </span>
                    <PublicationBadge
                      value={officialMaterial.publicationStatus}
                      size="sm"
                    />
                  </div>
                  <h2 className="ln-mat-title">
                    {isPrivacyRestricted
                      ? 'Tài liệu đang tạm giữ để bảo vệ dữ liệu cá nhân (PII)'
                      : officialMaterial.publicationStatus === 'DUPLICATE_ALIAS'
                        ? 'Tài liệu là bản sao trùng lặp (SHA-256)'
                        : 'Tệp PDF gốc chưa công bố trực tuyến'}
                  </h2>
                  <p className="ln-header__desc">
                    {access?.noteVi ??
                      'Tài liệu này chưa được duyệt phát hành công khai trên bản triển khai web để tuân thủ bản quyền học liệu và quy định bảo mật.'}
                  </p>
                </div>
              </div>

              {queryMeta.explicitPage && (
                <div className="ln-banner ln-banner--info">
                  <div className="ln-banner__body">
                    <Info size={16} className="ln-banner__icon" aria-hidden="true" />
                    <span>
                      Trang trích dẫn mục tiêu:{' '}
                      <strong>trang {queryMeta.explicitPage}</strong>
                      {officialMaterial.pageCount
                        ? ` / ${officialMaterial.pageCount}`
                        : ''}{' '}
                      trong tệp <code>{resolvedFilename}</code>.
                    </span>
                  </div>
                </div>
              )}

              <div className="ln-banner ln-banner--infra">
                <div className="ln-banner__body">
                  <HardDrive
                    size={16}
                    className="ln-banner__icon"
                    aria-hidden="true"
                  />
                  <div className="ln-banner__text">
                    <span className="ln-banner__title">
                      Bạn đã có sẵn bản PDF của tài liệu này trên máy?
                    </span>
                    <span>
                      Hãy nạp vào mục <strong>PDF cá nhân</strong> để xem bằng trình đọc PDF.js
                      (có tìm kiếm và ghi nhớ trang). Tệp chỉ lưu trong IndexedDB trên trình duyệt
                      của bạn — tuyệt đối không tải lên máy chủ.
                    </span>
                  </div>
                </div>
              </div>

              <div className="ln-mat-actions">
                <Link to={localUploadHref} className="ln-btn ln-btn--primary">
                  <Upload size={15} aria-hidden="true" />
                  <span>Nạp PDF cá nhân (lưu cục bộ)</span>
                </Link>
                {access?.mode === 'RESTRICTED' && access.canonicalMaterialId && (
                  <Link
                    to={routes.subjectMaterial(
                      subjectId,
                      access.canonicalMaterialId,
                      {
                        page: queryMeta.explicitPage ?? undefined,
                        returnTo: queryMeta.returnTo ?? undefined,
                        returnLabel: queryMeta.returnLabel ?? undefined,
                      },
                    )}
                    className="ln-btn ln-btn--tint"
                  >
                    <Copy size={15} aria-hidden="true" />
                    <span>Mở bản chính ({access.canonicalMaterialId})</span>
                  </Link>
                )}
                {queryMeta.returnTo && (
                  <button type="button" className="ln-btn" onClick={handleReturn}>
                    <ArrowLeft size={15} aria-hidden="true" />
                    <span>{returnBtnLabel}</span>
                  </button>
                )}
                <Link to={libraryHref} className="ln-btn">
                  Về thư viện học liệu
                </Link>
              </div>
            </div>
          ) : null}
        </div>

        {/* Backdrop for narrow/mobile slide-over drawer */}
        {sidebarOpen && isDrawerViewport && (
          <div
            className="ln-viewer-backdrop"
            aria-hidden="true"
            onClick={() => setSidebarOpen(false)}
          />
        )}

        {/* Collapsible Provenance & Linked Items Sidebar */}
        {sidebarOpen && (
          <aside
            id="ln-viewer-provenance-sidebar"
            className={`ln-viewer-sidebar ${isDrawerViewport ? 'ln-viewer-sidebar--drawer' : ''}`}
            aria-label="Thông tin nguồn gốc và liên kết tài liệu"
            role={isDrawerViewport ? 'dialog' : undefined}
            aria-modal={isDrawerViewport ? true : undefined}
          >
            <div className="ln-viewer-sidebar__head">
              <span className="ln-viewer-sidebar__title">
                <Info size={15} aria-hidden="true" />
                <span>Nguồn gốc &amp; liên kết</span>
              </span>
              <button
                type="button"
                className="ln-btn ln-btn--ghost ln-btn--sm ln-btn--icon"
                onClick={() => setSidebarOpen(false)}
                aria-label="Đóng thanh thông tin nguồn gốc"
              >
                <X size={16} aria-hidden="true" />
              </button>
            </div>

            <div className="ln-viewer-sidebar__body scroll-region">
              {/* Per-PDF Page Bookmarks (`readingProgress.pageBookmarks`, NEW-014) */}
              {(isPdf || pageBookmarks.length > 0) && (
                <section
                  className="ln-sidebar-group"
                  aria-label="Trang đã đánh dấu"
                >
                  <div className="ln-sidebar-group__title">
                    <span
                      style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: '0.35rem',
                      }}
                    >
                      <Bookmark size={12} aria-hidden="true" />
                      <span>Trang đã đánh dấu</span>
                    </span>
                    <span className="ln-chip ln-chip--accent ln-num">
                      {pageBookmarks.length}
                    </span>
                  </div>

                  {canBookmarkPages && (
                    <form
                      className="ln-page-bm-form"
                      onSubmit={handleSubmitSidebarBookmark}
                    >
                      <label htmlFor={sidebarNoteInputId} className="sr-only">
                        Nhãn đánh dấu trang {activePage}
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
                            : `Ghi chú tr. ${activePage} (tùy chọn)…`
                        }
                      />
                      <button
                        type="submit"
                        className="ln-btn ln-btn--tint ln-btn--sm"
                        disabled={bookmarkBusy}
                        title={
                          activeBookmark
                            ? `Cập nhật nhãn cho trang ${activePage}`
                            : `Đánh dấu trang ${activePage}`
                        }
                      >
                        {activeBookmark ? 'Cập nhật' : `Lưu tr. ${activePage}`}
                      </button>
                    </form>
                  )}

                  {pageBookmarks.length === 0 ? (
                    <p className="ln-muted">
                      Chưa có trang nào được đánh dấu. Nhấn &ldquo;Đánh dấu trang này&rdquo; trên
                      thanh công cụ hoặc nhập ghi chú ngắn ở trên để lưu nhanh.
                    </p>
                  ) : (
                    <ul className="ln-page-bm-list">
                      {pageBookmarks.map((bm) => {
                        const isCurrent = canBookmarkPages && bm.page === activePage;
                        const isEditing = editingBookmarkPage === bm.page;

                        if (isEditing) {
                          return (
                            <li
                              key={bm.page}
                              className="ln-page-bm-item ln-page-bm-item--editing"
                            >
                              <form
                                onSubmit={(e) => handleSubmitInlineRename(e, bm.page)}
                                style={{
                                  display: 'flex',
                                  flexDirection: 'column',
                                  gap: '0.35rem',
                                }}
                              >
                                <input
                                  type="text"
                                  className="ln-page-bm-input"
                                  maxLength={MAX_PAGE_BOOKMARK_LABEL}
                                  value={editingBookmarkDraft}
                                  onChange={(e) =>
                                    setEditingBookmarkDraft(e.target.value)
                                  }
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
                              disabled={!canBookmarkPages}
                              onClick={() => handleJumpToPage(bm.page)}
                              title={
                                canBookmarkPages
                                  ? `Nhảy tới trang ${bm.page}: ${bm.label}`
                                  : `Trang ${bm.page}: ${bm.label}`
                              }
                            >
                              <span className="ln-page-bm-item__page">
                                tr. {bm.page}
                              </span>
                              <span className="ln-page-bm-item__text">
                                {bm.label}
                              </span>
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
              )}

              {customPdf ? (
                <div className="ln-sidebar-group">
                  <div className="ln-sidebar-group__title">
                    <span>Tài liệu cục bộ</span>
                    <PublicationBadge value="LOCAL_ONLY" size="sm" compact />
                  </div>
                  <dl className="ln-dl">
                    <div className="ln-dl__row">
                      <dt className="ln-dl__term">Mã lưu cục bộ</dt>
                      <dd className="ln-dl__desc ln-mono">{customPdf.pdfId}</dd>
                    </div>
                    <div className="ln-dl__row">
                      <dt className="ln-dl__term">Tên tệp</dt>
                      <dd className="ln-dl__desc ln-mono">{resolvedFilename}</dd>
                    </div>
                    <div className="ln-dl__row">
                      <dt className="ln-dl__term">Học phần gắn kèm</dt>
                      <dd className="ln-dl__desc">
                        {subjectMeta.courseCode} — {subjectMeta.shortName}
                      </dd>
                    </div>
                    <div className="ln-dl__row">
                      <dt className="ln-dl__term">Dung lượng</dt>
                      <dd className="ln-dl__desc ln-num">
                        {formatBytes(customPdf.sizeBytes)}
                      </dd>
                    </div>
                    <div className="ln-dl__row">
                      <dt className="ln-dl__term">Số trang</dt>
                      <dd className="ln-dl__desc ln-num">
                        {activeTotalPages ?? customPdf.pageCount ?? 'Đang xác định'}
                      </dd>
                    </div>
                    <div className="ln-dl__row">
                      <dt className="ln-dl__term">Ngày nạp</dt>
                      <dd className="ln-dl__desc">
                        {formatDateVi(new Date(customPdf.importedAt))}
                      </dd>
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
                    <div className="ln-dl__row">
                      <dt className="ln-dl__term">Phạm vi lưu trữ</dt>
                      <dd className="ln-dl__desc">
                        Chỉ trong IndexedDB của trình duyệt này (không tải lên máy chủ).
                      </dd>
                    </div>
                  </dl>
                </div>
              ) : officialMaterial ? (
                <>
                  {/* Provenance Metadata */}
                  <div className="ln-sidebar-group">
                    <div className="ln-sidebar-group__title">
                      <span>Siêu dữ liệu nguồn</span>
                      <span className="ln-chip ln-chip--mono">
                        {officialMaterial.materialId}
                      </span>
                    </div>
                    <dl className="ln-dl">
                      <div className="ln-dl__row">
                        <dt className="ln-dl__term">Tên tệp gốc</dt>
                        <dd className="ln-dl__desc ln-mono">{resolvedFilename}</dd>
                      </div>
                      <div className="ln-dl__row">
                        <dt className="ln-dl__term">Phân loại &amp; Học kỳ</dt>
                        <dd className="ln-dl__desc">
                          <span className="ln-chip">
                            {CLASSIFICATION_LABELS[officialMaterial.contentClassification]}
                          </span>
                          <span className="ln-chip ln-chip--info">
                            {formatSemester(officialMaterial.semester)}
                          </span>
                        </dd>
                      </div>
                      <div className="ln-dl__row">
                        <dt className="ln-dl__term">Nguồn gốc</dt>
                        <dd className="ln-dl__desc">
                          {officialMaterial.sourceOrigin ?? 'Chưa ghi nguồn cụ thể'}
                        </dd>
                      </div>
                      <div className="ln-dl__row">
                        <dt className="ln-dl__term">Dung lượng &amp; Số trang</dt>
                        <dd className="ln-dl__desc ln-num">
                          {formatBytes(officialMaterial.sizeBytes)} ·{' '}
                          {activeTotalPages ?? officialMaterial.pageCount ?? 'Chưa rõ'} trang
                        </dd>
                      </div>
                      <div className="ln-dl__row">
                        <dt className="ln-dl__term">SHA-256</dt>
                        <dd className="ln-dl__desc">
                          <button
                            type="button"
                            className="ln-copy-btn"
                            onClick={() => {
                              void handleCopySha(officialMaterial.sha256);
                            }}
                            title={`Sao chép SHA-256: ${officialMaterial.sha256}`}
                          >
                            <span>{officialMaterial.sha256.slice(0, 16)}…</span>
                            {copiedSha ? (
                              <Check size={12} aria-hidden="true" />
                            ) : (
                              <Copy size={12} aria-hidden="true" />
                            )}
                          </button>
                        </dd>
                      </div>
                      <div className="ln-dl__row">
                        <dt className="ln-dl__term">Lớp văn bản (Text layer)</dt>
                        <dd className="ln-dl__desc">
                          {TEXT_LAYER_LABELS[officialMaterial.textLayerStatus]}
                        </dd>
                      </div>
                      <div className="ln-dl__row">
                        <dt className="ln-dl__term">Đáp án trong tài liệu</dt>
                        <dd className="ln-dl__desc">
                          {ANSWERS_LABELS[officialMaterial.hasAnswers]}
                        </dd>
                      </div>
                      <div className="ln-dl__row">
                        <dt className="ln-dl__term">Trạng thái công bố</dt>
                        <dd className="ln-dl__desc">
                          <PublicationBadge
                            value={officialMaterial.publicationStatus}
                            size="sm"
                          />
                        </dd>
                      </div>
                      {officialMaterial.publicationNote && (
                        <div className="ln-dl__row">
                          <dt className="ln-dl__term">Ghi chú quyền công bố</dt>
                          <dd className="ln-dl__desc">
                            {officialMaterial.publicationNote}
                          </dd>
                        </div>
                      )}
                      <div className="ln-dl__row">
                        <dt className="ln-dl__term">Kiểm tra PII</dt>
                        <dd className="ln-dl__desc">
                          <span
                            className={`ln-chip ${PII_LABELS[officialMaterial.piiStatus].chipClass}`}
                          >
                            {PII_LABELS[officialMaterial.piiStatus].alert ? (
                              <ShieldAlert size={12} aria-hidden="true" />
                            ) : (
                              <ShieldCheck size={12} aria-hidden="true" />
                            )}
                            <span>{PII_LABELS[officialMaterial.piiStatus].label}</span>
                          </span>
                        </dd>
                      </div>
                      {officialMaterial.piiNote && (
                        <div className="ln-dl__row">
                          <dt className="ln-dl__term">Chi tiết PII</dt>
                          <dd className="ln-dl__desc">{officialMaterial.piiNote}</dd>
                        </div>
                      )}
                      {officialMaterial.licenseEvidenceNote && (
                        <div className="ln-dl__row">
                          <dt className="ln-dl__term">Bằng chứng giấy phép</dt>
                          <dd className="ln-dl__desc">
                            {officialMaterial.licenseEvidenceNote}
                          </dd>
                        </div>
                      )}
                      {(officialMaterial.duplicateOf ||
                        officialMaterial.duplicateAliases.length > 0 ||
                        officialMaterial.nearDuplicateNote) && (
                        <div className="ln-dl__row">
                          <dt className="ln-dl__term">Bản trùng lặp</dt>
                          <dd className="ln-dl__desc">
                            {officialMaterial.duplicateOf && (
                              <Link
                                to={routes.subjectMaterial(
                                  subjectId,
                                  officialMaterial.duplicateOf,
                                )}
                                className="ln-chip ln-chip--warning ln-chip--link"
                              >
                                Bản chính: {officialMaterial.duplicateOf}
                              </Link>
                            )}
                            {officialMaterial.duplicateAliases.map((alias) => (
                              <span key={alias} className="ln-chip ln-chip--info">
                                Alias: {alias}
                              </span>
                            ))}
                            {officialMaterial.nearDuplicateNote && (
                              <span className="ln-muted">
                                {officialMaterial.nearDuplicateNote}
                              </span>
                            )}
                          </dd>
                        </div>
                      )}
                    </dl>
                  </div>

                  {/* Linked Exams */}
                  {linkedEntities.exams.length > 0 && (
                    <div className="ln-sidebar-group">
                      <div className="ln-sidebar-group__title">
                        <span>Đề thi gốc liên kết</span>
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

                  {/* Linked Lessons */}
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
                              <span className="ln-muted ln-mono">
                                Trích dẫn: tr. {les.pages.join(', ')}
                              </span>
                            )}
                          </Link>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Questions on current PDF page */}
                  {isPdf && currentPageQuestions.length > 0 && (
                    <div className="ln-sidebar-group">
                      <div className="ln-sidebar-group__title">
                        <span>Câu hỏi ở trang {activePage}</span>
                        <span className="ln-chip ln-chip--accent ln-num">
                          {currentPageQuestions.length}
                        </span>
                      </div>
                      <div className="ln-linked-list">
                        {currentPageQuestions.map((q) => (
                          <Link
                            key={`cur-${q.id}`}
                            to={routes.subjectPractice(subjectId, { question: q.id })}
                            className="ln-linked-item"
                          >
                            <span className="ln-linked-item__top">
                              <span className="ln-mono">
                                {q.questionNumber ? `Câu ${q.questionNumber}` : q.id}
                              </span>
                              <VerificationBadge
                                value={q.verificationStatus}
                                size="sm"
                                compact
                                showIcon={false}
                              />
                            </span>
                            <span className="ln-linked-item__preview">
                              {q.stemPreview}
                            </span>
                          </Link>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* All Linked Questions */}
                  <div className="ln-sidebar-group">
                    <div className="ln-sidebar-group__title">
                      <span>Câu hỏi trích dẫn tài liệu</span>
                      <span className="ln-num">{linkedEntities.questions.length}</span>
                    </div>
                    {linkedEntities.questions.length === 0 ? (
                      <p className="ln-muted">
                        <HelpCircle
                          size={12}
                          style={{ verticalAlign: '-2px', marginRight: '4px' }}
                          aria-hidden="true"
                        />
                        Chưa có câu hỏi số hóa nào tham chiếu trực tiếp tài liệu này.
                      </p>
                    ) : (
                      <>
                        <div className="ln-linked-list">
                          {visibleQuestions.map((q) => (
                            <Link
                              key={q.id}
                              to={routes.subjectPractice(subjectId, { question: q.id })}
                              className="ln-linked-item"
                            >
                              <span className="ln-linked-item__top">
                                <span className="ln-mono">
                                  {q.questionNumber ? `Câu ${q.questionNumber}` : q.id}
                                  {q.pages.length > 0
                                    ? ` · tr. ${q.pages.slice(0, 3).join(', ')}`
                                    : ''}
                                </span>
                                <VerificationBadge
                                  value={q.verificationStatus}
                                  size="sm"
                                  compact
                                  showIcon={false}
                                />
                              </span>
                              <span className="ln-linked-item__preview">
                                {q.stemPreview}
                              </span>
                            </Link>
                          ))}
                        </div>
                        {linkedEntities.questions.length >
                          MAX_LINKED_QUESTIONS_PREVIEW && (
                          <button
                            type="button"
                            className="ln-btn ln-btn--ghost ln-btn--sm"
                            onClick={() =>
                              setShowAllLinkedQuestions((prev) => !prev)
                            }
                          >
                            {showAllLinkedQuestions
                              ? 'Thu gọn danh sách'
                              : `Xem tất cả ${linkedEntities.questions.length} câu`}
                          </button>
                        )}
                      </>
                    )}
                  </div>
                </>
              ) : null}
            </div>
          </aside>
        )}
      </div>
    </div>
  );
}
