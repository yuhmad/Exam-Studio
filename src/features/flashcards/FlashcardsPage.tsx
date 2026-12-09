import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react';
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom';
import { liveQuery } from 'dexie';
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  BarChart2,
  CheckCircle2,
  Eye,
  EyeOff,
  Layers,
  Lightbulb,
  RefreshCw,
  RotateCcw,
  SlidersHorizontal,
} from 'lucide-react';
import { useApp } from '@/app/AppContext';
import { parseSubjectId, routes } from '@/app/routes';
import { useSubjectPack } from '@/app/useSubjectPack';
import { EmptyState } from '@/components/EmptyState';
import { FigureViewer } from '@/components/FigureViewer';
import { LoadingSkeleton } from '@/components/LoadingSkeleton';
import { MathText } from '@/components/MathText';
import { SectionTabs, type SectionTabItem } from '@/components/SectionTabs';
import { SourceLinkChip } from '@/components/SourceLinkChip';
import {
  buildFlashcardQueue,
  rateFlashcard,
  summarizeFlashcardsByChapter,
  type FlashcardMasteryLevel,
} from '@/core/engine/flashcards';
import { resolveMaterialAccess } from '@/core/engine/packLoader';
import {
  SUBJECT_REGISTRY,
  type FlashcardKind,
  type FlashcardProgressRecord,
  type FlashcardRating,
  type MaterialRecord,
  type SubjectId,
  type SubjectPack,
} from '@/core/types';
import { normalizeNfc } from '@/core/utils';
import { isEditableTarget } from '@/core/utils/shortcuts';
import { sanitizeStudentText, stripSubjectPrefix } from '@/core/utils/studentText';
import { db } from '@/storage/db';
import '@/features/study.css';
import '@/features/review-v11.css';

export interface FlashcardsPageProps {
  subjectId?: SubjectId;
  pack?: SubjectPack;
}

type QueueMode = 'PRIORITY' | 'ALL' | 'WEAK';

interface ProgressState {
  readonly subjectId: SubjectId;
  readonly records: FlashcardProgressRecord[];
}

interface ReviewTabCounts {
  readonly subjectId: SubjectId;
  readonly activeMistakes?: number;
  readonly bookmarks?: number;
}

const CARD_KIND_ORDER: readonly FlashcardKind[] = [
  'FORMULA',
  'CONCEPT',
  'TERM',
  'CONFUSABLE',
  'DIAGRAM',
] as const;

const CARD_KIND_LABELS: Record<FlashcardKind, string> = {
  FORMULA: 'Công thức',
  CONCEPT: 'Khái niệm',
  TERM: 'Thuật ngữ',
  CONFUSABLE: 'Dễ nhầm',
  DIAGRAM: 'Sơ đồ',
};

const QUEUE_MODE_TABS: readonly { readonly id: QueueMode; readonly label: string }[] = [
  { id: 'PRIORITY', label: 'Cần ôn' },
  { id: 'ALL', label: 'Tất cả' },
  { id: 'WEAK', label: 'Thẻ yếu' },
] as const;

const MASTERY_LABELS: Record<FlashcardMasteryLevel, string> = {
  NEW: 'Mới',
  LEARNING: 'Đang học',
  REVIEW: 'Đang ôn',
  MASTERED: 'Đã thuộc',
};

const RATING_BUTTONS: readonly {
  readonly rating: FlashcardRating;
  readonly keyLabel: string;
  readonly label: string;
  readonly modifier: string;
}[] = [
  { rating: 'again', keyLabel: '1', label: 'Lại', modifier: 'fc-rate-btn--again' },
  { rating: 'hard', keyLabel: '2', label: 'Khó', modifier: 'fc-rate-btn--hard' },
  { rating: 'good', keyLabel: '3', label: 'Tốt', modifier: 'fc-rate-btn--good' },
  { rating: 'easy', keyLabel: '4', label: 'Dễ', modifier: 'fc-rate-btn--easy' },
] as const;

export function FlashcardsPage({
  subjectId: subjectIdProp,
  pack: packProp,
}: FlashcardsPageProps = {}) {
  const params = useParams<{ subjectId: string }>();
  const location = useLocation();
  const navigate = useNavigate();
  const subjectId = subjectIdProp ?? parseSubjectId(params.subjectId);
  const { dataVersion, pushToast } = useApp();

  const useExternalPack = Boolean(
    packProp && subjectId && packProp.manifest.subjectId === subjectId,
  );
  const packState = useSubjectPack(subjectId, { enabled: !useExternalPack });
  const pack = useExternalPack ? (packProp ?? null) : packState.pack;
  const loading = useExternalPack ? false : packState.loading;
  const error = useExternalPack ? null : packState.error;

  const [chapterFilter, setChapterFilter] = useState('');
  const [selectedKinds, setSelectedKinds] = useState<FlashcardKind[]>([]);
  const [queueMode, setQueueMode] = useState<QueueMode>('PRIORITY');
  const [filterOpen, setFilterOpen] = useState(false);
  const [statsOpen, setStatsOpen] = useState(false);
  const [isFlipped, setIsFlipped] = useState(false);
  const [showHint, setShowHint] = useState(false);
  const [cursorIndex, setCursorIndex] = useState(0);
  const [deferredOrder, setDeferredOrder] = useState<Record<string, number>>({});
  const [sessionAgainIds, setSessionAgainIds] = useState<string[]>([]);
  const [sessionReviewedCount, setSessionReviewedCount] = useState(0);
  const [savingRating, setSavingRating] = useState(false);
  const [nowMs, setNowMs] = useState(() => Date.now());
  const [progressState, setProgressState] = useState<ProgressState | null>(() =>
    subjectId ? { subjectId, records: [] } : null,
  );
  const [tabCounts, setTabCounts] = useState<ReviewTabCounts | null>(null);

  const reqIdRef = useRef(0);
  const countsReqRef = useRef(0);
  const deferSeqRef = useRef(0);

  // Strict subject isolation: reset all filters, drawers & flip state on switch
  useEffect(() => {
    setChapterFilter('');
    setSelectedKinds([]);
    setQueueMode('PRIORITY');
    setFilterOpen(false);
    setStatsOpen(false);
    setIsFlipped(false);
    setShowHint(false);
    setCursorIndex(0);
    setDeferredOrder({});
    setSessionAgainIds([]);
    setSessionReviewedCount(0);
    setNowMs(Date.now());
  }, [subjectId]);

  const resetCardView = useCallback(() => {
    setIsFlipped(false);
    setShowHint(false);
    setCursorIndex(0);
    setDeferredOrder({});
    setNowMs(Date.now());
  }, []);

  // Cheap independent counts for shared SectionTabs navigation
  useEffect(() => {
    countsReqRef.current += 1;
    const reqId = countsReqRef.current;
    if (!subjectId) {
      setTabCounts(null);
      return;
    }
    void Promise.all([
      db.mistakes
        .where('subjectId')
        .equals(subjectId)
        .filter((r) => r.reviewStatus !== 'resolved')
        .count(),
      db.bookmarks.where('subjectId').equals(subjectId).count(),
    ])
      .then(([activeMistakes, bookmarks]) => {
        if (countsReqRef.current !== reqId) return;
        setTabCounts({ subjectId, activeMistakes, bookmarks });
      })
      .catch(() => {
        if (countsReqRef.current !== reqId) return;
        setTabCounts({ subjectId });
      });
  }, [subjectId, dataVersion]);

  // Live flashcard progress query strictly scoped to subjectId
  useEffect(() => {
    reqIdRef.current += 1;
    const reqId = reqIdRef.current;

    if (!subjectId) {
      setProgressState(null);
      return undefined;
    }

    setProgressState({ subjectId, records: [] });
    let cancelled = false;

    const sub = liveQuery(() =>
      db.flashcardProgress.where('subjectId').equals(subjectId).toArray(),
    ).subscribe({
      next: (records) => {
        if (cancelled || reqIdRef.current !== reqId) return;
        setProgressState({ subjectId, records });
      },
      error: () => {
        if (cancelled || reqIdRef.current !== reqId) return;
        setProgressState({ subjectId, records: [] });
      },
    });

    return () => {
      cancelled = true;
      sub.unsubscribe();
    };
  }, [subjectId, dataVersion]);

  const progressRecords = useMemo(() => {
    if (!subjectId || !progressState || progressState.subjectId !== subjectId) {
      return [];
    }
    return progressState.records;
  }, [progressState, subjectId]);

  const subjectCards = useMemo(() => {
    if (!pack || !subjectId) return [];
    return pack.flashcards.filter((c) => c.subjectId === subjectId);
  }, [pack, subjectId]);

  const sortedChapters = useMemo(() => {
    if (!pack || !subjectId) return [];
    return pack.chapters
      .filter((ch) => ch.subjectId === subjectId)
      .slice()
      .sort((a, b) => a.order - b.order);
  }, [pack, subjectId]);

  const chapterById = useMemo(
    () => new Map(sortedChapters.map((ch) => [ch.id, ch])),
    [sortedChapters],
  );

  const topicTitleById = useMemo(() => {
    const map = new Map<string, string>();
    for (const ch of sortedChapters) {
      for (const t of ch.topics) {
        map.set(t.id, t.title);
      }
    }
    return map;
  }, [sortedChapters]);

  const materialMap = useMemo(() => {
    const map = new Map<string, MaterialRecord>();
    if (!pack) return map;
    for (const m of pack.materials) {
      map.set(m.materialId, m);
    }
    return map;
  }, [pack]);

  const deckSummary = useMemo(
    () =>
      summarizeFlashcardsByChapter(
        subjectCards,
        sortedChapters,
        progressRecords,
        nowMs,
      ),
    [nowMs, progressRecords, sortedChapters, subjectCards],
  );

  const kindCounts = useMemo(() => {
    const counts: Record<FlashcardKind, number> = {
      FORMULA: 0,
      CONCEPT: 0,
      TERM: 0,
      CONFUSABLE: 0,
      DIAGRAM: 0,
    };
    for (const c of subjectCards) {
      if (chapterFilter && c.chapterId !== chapterFilter) continue;
      counts[c.kind] += 1;
    }
    return counts;
  }, [chapterFilter, subjectCards]);

  const visibleKinds = useMemo(
    () => CARD_KIND_ORDER.filter((kind) => kindCounts[kind] > 0),
    [kindCounts],
  );

  const queueItems = useMemo(() => {
    const built = buildFlashcardQueue(subjectCards, progressRecords, {
      chapterIds: chapterFilter ? [chapterFilter] : undefined,
      kinds: selectedKinds.length > 0 ? selectedKinds : undefined,
      nowMs,
      includeNotDue: queueMode === 'ALL' || queueMode === 'WEAK',
    });

    let items = built.items;
    if (queueMode === 'WEAK') {
      items = items.filter((item) => item.isWeak || item.masteryLevel === 'LEARNING');
    }

    if (queueMode !== 'ALL' && Object.keys(deferredOrder).length > 0) {
      return items.slice().sort((a, b) => {
        const da = deferredOrder[a.card.id] ?? 0;
        const dbOrd = deferredOrder[b.card.id] ?? 0;
        return da - dbOrd;
      });
    }
    return items;
  }, [
    chapterFilter,
    deferredOrder,
    nowMs,
    progressRecords,
    queueMode,
    selectedKinds,
    subjectCards,
  ]);

  const safeIndex =
    queueItems.length > 0
      ? Math.max(0, Math.min(cursorIndex, queueItems.length - 1))
      : 0;
  const activeItem = queueItems[safeIndex] ?? null;

  const intervalPreviews = useMemo(() => {
    if (!activeItem) return null;
    const map: Record<FlashcardRating, string> = {
      again: rateFlashcard(activeItem.card, 'again', activeItem.progress, nowMs).intervalLabelVi,
      hard: rateFlashcard(activeItem.card, 'hard', activeItem.progress, nowMs).intervalLabelVi,
      good: rateFlashcard(activeItem.card, 'good', activeItem.progress, nowMs).intervalLabelVi,
      easy: rateFlashcard(activeItem.card, 'easy', activeItem.progress, nowMs).intervalLabelVi,
    };
    return map;
  }, [activeItem, nowMs]);

  const handleToggleFlip = useCallback(() => {
    if (!activeItem) return;
    setIsFlipped((prev) => !prev);
  }, [activeItem]);

  const handlePrevCard = useCallback(() => {
    if (queueItems.length <= 1) return;
    setIsFlipped(false);
    setShowHint(false);
    setCursorIndex((prev) => (prev <= 0 ? queueItems.length - 1 : prev - 1));
  }, [queueItems.length]);

  const handleNextCard = useCallback(() => {
    if (queueItems.length <= 1) return;
    setIsFlipped(false);
    setShowHint(false);
    setCursorIndex((prev) => (prev + 1 >= queueItems.length ? 0 : prev + 1));
  }, [queueItems.length]);

  const handleRate = useCallback(
    async (rating: FlashcardRating) => {
      if (!activeItem || !subjectId || savingRating) return;
      const stampedAt = Date.now();
      const outcome = rateFlashcard(
        activeItem.card,
        rating,
        activeItem.progress,
        stampedAt,
      );

      setSavingRating(true);
      try {
        await db.flashcardProgress.put(outcome.record);
        setSessionReviewedCount((prev) => prev + 1);
        setSessionAgainIds((prev) =>
          rating === 'again'
            ? prev.includes(activeItem.card.id)
              ? prev
              : [...prev, activeItem.card.id]
            : prev.filter((id) => id !== activeItem.card.id),
        );
        setIsFlipped(false);
        setShowHint(false);
        setNowMs(stampedAt);

        if (rating === 'again' && queueMode !== 'ALL') {
          deferSeqRef.current += 1;
          const seq = deferSeqRef.current;
          setDeferredOrder((prev) => ({ ...prev, [activeItem.card.id]: seq }));
          setCursorIndex(0);
        } else if (queueMode === 'ALL') {
          setCursorIndex((prev) =>
            prev + 1 >= queueItems.length ? 0 : prev + 1,
          );
        } else {
          if (queueMode === 'WEAK' && outcome.masteryLevel === 'LEARNING') {
            deferSeqRef.current += 1;
            const seq = deferSeqRef.current;
            setDeferredOrder((prev) => ({ ...prev, [activeItem.card.id]: seq }));
          }
          setCursorIndex(0);
        }
      } catch {
        pushToast({
          tone: 'error',
          title: 'Không thể lưu tiến độ thẻ',
          description: 'Vui lòng kiểm tra quyền lưu trữ của trình duyệt và thử lại.',
        });
      } finally {
        setSavingRating(false);
      }
    },
    [activeItem, pushToast, queueItems.length, queueMode, savingRating, subjectId],
  );

  // Global keyboard shortcuts (Space = flip, 1–4 = rate after flip, H = hint, Arrows = nav)
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.defaultPrevented) return;
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      if (isEditableTarget(e.target)) return;
      if (!activeItem) return;

      const targetEl = e.target instanceof Element ? e.target : null;
      const isInteractiveControl =
        targetEl !== null && targetEl.closest('button, a, [role="dialog"]') !== null;

      if (e.key === ' ' || e.code === 'Space') {
        if (isInteractiveControl) return;
        e.preventDefault();
        handleToggleFlip();
        return;
      }

      if (e.key === 'h' || e.key === 'H') {
        if (activeItem.card.hint) {
          e.preventDefault();
          setShowHint((prev) => !prev);
        }
        return;
      }

      if (isFlipped && !savingRating) {
        if (e.key === '1') {
          e.preventDefault();
          void handleRate('again');
          return;
        }
        if (e.key === '2') {
          e.preventDefault();
          void handleRate('hard');
          return;
        }
        if (e.key === '3') {
          e.preventDefault();
          void handleRate('good');
          return;
        }
        if (e.key === '4') {
          e.preventDefault();
          void handleRate('easy');
          return;
        }
      }

      if (e.key === 'ArrowLeft') {
        e.preventDefault();
        handlePrevCard();
      } else if (e.key === 'ArrowRight') {
        e.preventDefault();
        handleNextCard();
      }
    };

    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [
    activeItem,
    handleNextCard,
    handlePrevCard,
    handleRate,
    handleToggleFlip,
    isFlipped,
    savingRating,
  ]);

  const toggleKind = useCallback(
    (kind: FlashcardKind) => {
      setSelectedKinds((prev) =>
        prev.includes(kind) ? prev.filter((k) => k !== kind) : [...prev, kind],
      );
      resetCardView();
    },
    [resetCardView],
  );

  const handleChapterChange = useCallback(
    (nextChapter: string) => {
      setChapterFilter(nextChapter);
      if (nextChapter) {
        const available = new Set(
          subjectCards.filter((c) => c.chapterId === nextChapter).map((c) => c.kind),
        );
        setSelectedKinds((prev) => prev.filter((k) => available.has(k)));
      }
      resetCardView();
    },
    [resetCardView, subjectCards],
  );

  const handleResetFilters = useCallback(() => {
    setQueueMode('PRIORITY');
    setChapterFilter('');
    setSelectedKinds([]);
    resetCardView();
  }, [resetCardView]);

  const sectionTabItems = useMemo<readonly SectionTabItem[]>(() => {
    if (!subjectId) return [];
    const scopedCounts = tabCounts?.subjectId === subjectId ? tabCounts : null;
    return [
      {
        id: 'flashcards',
        label: 'Flashcard',
        to: routes.subjectFlashcards(subjectId),
        active: true,
      },
      {
        id: 'mistakes',
        label: 'Lỗi sai',
        to: routes.subjectMistakes(subjectId),
        active: false,
        count: scopedCounts?.activeMistakes,
      },
      {
        id: 'bookmarks',
        label: 'Đã lưu',
        to: routes.subjectBookmarks(subjectId),
        active: false,
        count: scopedCounts?.bookmarks,
      },
    ];
  }, [subjectId, tabCounts]);

  const currentReturnTo = `${location.pathname}${location.search}`;

  if (!subjectId) {
    return (
      <div className="study-page rv-page rv-page--flashcards">
        <h1 className="rv-sr-only">Flashcard</h1>
        <h2 className="rv-sr-only">Thông báo</h2>
        <EmptyState
          icon={<AlertCircle size={28} />}
          title="Không tìm thấy học phần"
          description="Mã môn học không hợp lệ."
          action={
            <Link to={routes.home()} className="study-btn study-btn--primary">
              Về trang chủ
            </Link>
          }
        />
      </div>
    );
  }

  const meta = SUBJECT_REGISTRY[subjectId];

  if (loading) {
    return (
      <div className="study-page rv-page rv-page--flashcards" aria-busy="true">
        <SectionTabs items={sectionTabItems} ariaLabel="Khu vực ôn lại" />
        <div className="rv-fc-shell">
          <h1 className="rv-fc-title">Flashcard</h1>
          <LoadingSkeleton variant="card" lines={6} label={`Đang tải thẻ ghi nhớ ${meta.courseCode}…`} />
        </div>
      </div>
    );
  }

  if (error || !pack) {
    return (
      <div className="study-page rv-page rv-page--flashcards">
        <SectionTabs items={sectionTabItems} ariaLabel="Khu vực ôn lại" />
        <div className="rv-fc-shell">
          <h1 className="rv-fc-title">Flashcard</h1>
          <h2 className="rv-sr-only">Trạng thái tải dữ liệu</h2>
          <EmptyState
            icon={<AlertCircle size={28} />}
            title="Không thể tải bộ thẻ ghi nhớ"
            description={error ?? 'Dữ liệu học phần chưa sẵn sàng.'}
            action={
              <button
                type="button"
                className="study-btn study-btn--primary"
                onClick={packState.retry}
              >
                <RefreshCw size={15} aria-hidden="true" />
                Thử lại
              </button>
            }
          />
        </div>
      </div>
    );
  }

  const dueTodayTotal = deckSummary.dueCount + deckSummary.newCount;
  const inProgressTotal = deckSummary.learningCount + deckSummary.reviewCount;
  const hasFilters = chapterFilter.length > 0 || selectedKinds.length > 0;
  const hasAnyFilterOrMode = hasFilters || queueMode !== 'PRIORITY';

  const selectedChapter = chapterFilter ? chapterById.get(chapterFilter) : undefined;
  const activeQueueLabel =
    QUEUE_MODE_TABS.find((t) => t.id === queueMode)?.label ?? 'Cần ôn';

  const activeChapter = activeItem ? chapterById.get(activeItem.card.chapterId) : undefined;
  const activeTopicTitle = activeItem ? topicTitleById.get(activeItem.card.topicId) : undefined;
  const activeOriginText = activeChapter
    ? `Chương ${activeChapter.order}${
        activeTopicTitle
          ? ` · ${sanitizeStudentText(stripSubjectPrefix(normalizeNfc(activeTopicTitle), subjectId))}`
          : ''
      }`
    : '';

  const activeSrcMat = activeItem?.card.sourceRef
    ? materialMap.get(activeItem.card.sourceRef.materialId)
    : undefined;
  const activeSrcTitle = activeSrcMat
    ? sanitizeStudentText(stripSubjectPrefix(normalizeNfc(activeSrcMat.displayTitle), subjectId))
    : 'Tài liệu gốc';
  const activeSrcAccess = activeSrcMat ? resolveMaterialAccess(activeSrcMat) : null;

  const activeFigMat = activeItem?.card.figureRef?.sourceRef
    ? materialMap.get(activeItem.card.figureRef.sourceRef.materialId)
    : undefined;
  const activeFigTitle = activeFigMat
    ? sanitizeStudentText(stripSubjectPrefix(normalizeNfc(activeFigMat.displayTitle), subjectId))
    : 'Tài liệu gốc';
  const activeFigHref = activeItem?.card.figureRef?.sourceRef
    ? routes.subjectMaterial(subjectId, activeItem.card.figureRef.sourceRef.materialId, {
        page: activeItem.card.figureRef.sourceRef.pdfPage,
        returnTo: currentReturnTo,
        returnLabel: 'Flashcard',
      })
    : undefined;

  const activeFrontText = activeItem ? sanitizeStudentText(activeItem.card.front) : '';
  const activeBackText = activeItem ? sanitizeStudentText(activeItem.card.back) : '';
  const activeHintText = activeItem?.card.hint
    ? sanitizeStudentText(activeItem.card.hint)
    : '';

  const activeStateLabel =
    activeItem && activeItem.isWeak
      ? 'Thẻ yếu'
      : activeItem && activeItem.masteryLevel !== 'NEW'
        ? MASTERY_LABELS[activeItem.masteryLevel]
        : null;

  return (
    <div className="study-page rv-page rv-page--flashcards" data-testid="flashcards-page">
      <SectionTabs items={sectionTabItems} ariaLabel="Khu vực ôn lại" />

      <div className="rv-fc-shell">
        {/* Compact single-row utility bar (keeps card in first mobile viewport) */}
        <header className="rv-fc-toolbar">
          <div className="rv-fc-toolbar__left">
            <h1 className="rv-fc-title">Flashcard</h1>
            <span className="rv-fc-divider" aria-hidden="true">·</span>
            <span className="rv-fc-counter">
              {queueItems.length > 0 ? `Thẻ ${safeIndex + 1} / ${queueItems.length}` : 'Thẻ 0 / 0'}
            </span>
            <span className="rv-fc-due">· Cần ôn: {dueTodayTotal}</span>
          </div>

          <div className="rv-fc-toolbar__actions">
            <button
              type="button"
              className={`rv-tool-btn${filterOpen || hasAnyFilterOrMode ? ' is-active' : ''}`}
              aria-expanded={filterOpen}
              aria-controls="rv-fc-filter-panel"
              onClick={() => {
                setFilterOpen((prev) => !prev);
                setStatsOpen(false);
              }}
            >
              <SlidersHorizontal size={14} aria-hidden="true" />
              <span>Lọc</span>
              {hasAnyFilterOrMode && <span className="rv-tool-btn__dot" aria-hidden="true" />}
            </button>
            <button
              type="button"
              className={`rv-tool-btn${statsOpen ? ' is-active' : ''}`}
              aria-expanded={statsOpen}
              aria-controls="rv-fc-stats-panel"
              onClick={() => {
                setStatsOpen((prev) => !prev);
                setFilterOpen(false);
              }}
            >
              <BarChart2 size={14} aria-hidden="true" />
              <span>Thống kê</span>
            </button>
          </div>
        </header>

        {/* Active filter summary (hidden by default when unfiltered) */}
        {hasAnyFilterOrMode && !filterOpen && (
          <div className="rv-fc-active-bar" aria-label="Bộ lọc đang áp dụng">
            {queueMode !== 'PRIORITY' && (
              <span className="rv-fc-active-chip">{activeQueueLabel}</span>
            )}
            {selectedChapter && (
              <span className="rv-fc-active-chip">
                Chương {selectedChapter.order}
              </span>
            )}
            {selectedKinds.map((kind) => (
              <span key={kind} className="rv-fc-active-chip">
                {CARD_KIND_LABELS[kind]}
              </span>
            ))}
            <button
              type="button"
              className="rv-link-btn"
              onClick={handleResetFilters}
            >
              Đặt lại
            </button>
          </div>
        )}

        {/* Collapsible Filter Panel (closed by default) */}
        {filterOpen && (
          <section
            id="rv-fc-filter-panel"
            className="rv-panel"
            aria-label="Bộ lọc thẻ ghi nhớ"
          >
            <h2 className="rv-sr-only">Bộ lọc thẻ ghi nhớ</h2>
            <div className="rv-panel__row">
              <div className="study-segmented" role="tablist" aria-label="Chế độ hàng đợi ôn">
                {QUEUE_MODE_TABS.map((tab) => (
                  <button
                    key={tab.id}
                    type="button"
                    role="tab"
                    aria-selected={queueMode === tab.id}
                    className="study-segmented__btn"
                    onClick={() => {
                      setQueueMode(tab.id);
                      resetCardView();
                    }}
                  >
                    {tab.label}
                  </button>
                ))}
              </div>

              {hasAnyFilterOrMode && (
                <button
                  type="button"
                  className="rv-link-btn"
                  onClick={handleResetFilters}
                >
                  Xóa bộ lọc
                </button>
              )}
            </div>

            {sortedChapters.length > 0 && (
              <div className="rv-panel__field">
                <label htmlFor="rv-fc-chapter-select" className="rv-panel__label">
                  Chương
                </label>
                <select
                  id="rv-fc-chapter-select"
                  className="study-select"
                  value={chapterFilter}
                  onChange={(e) => handleChapterChange(e.target.value)}
                >
                  <option value="">Tất cả chương ({sortedChapters.length})</option>
                  {sortedChapters.map((ch) => (
                    <option key={ch.id} value={ch.id}>
                      Chương {ch.order}:{' '}
                      {sanitizeStudentText(stripSubjectPrefix(normalizeNfc(ch.title), subjectId))}
                    </option>
                  ))}
                </select>
              </div>
            )}

            {visibleKinds.length > 0 && (
              <div className="rv-panel__chips" role="group" aria-label="Lọc theo loại thẻ">
                <button
                  type="button"
                  className={`study-pill${selectedKinds.length === 0 ? ' study-pill--active' : ''}`}
                  aria-pressed={selectedKinds.length === 0}
                  onClick={() => {
                    setSelectedKinds([]);
                    resetCardView();
                  }}
                >
                  Tất cả loại
                </button>
                {visibleKinds.map((kind) => {
                  const active = selectedKinds.includes(kind);
                  return (
                    <button
                      key={kind}
                      type="button"
                      className={`study-pill${active ? ' study-pill--active' : ''}`}
                      aria-pressed={active}
                      onClick={() => toggleKind(kind)}
                    >
                      {CARD_KIND_LABELS[kind]}
                      <span className="study-pill__count">{kindCounts[kind]}</span>
                    </button>
                  );
                })}
              </div>
            )}
          </section>
        )}

        {/* Collapsible Progress Stats Strip (closed by default) */}
        {statsOpen && (
          <section
            id="rv-fc-stats-panel"
            className="rv-panel"
            aria-label="Thống kê thẻ ghi nhớ"
          >
            <h2 className="rv-sr-only">Thống kê thẻ ghi nhớ</h2>
            <div className="rv-stats-grid">
              <div className="rv-stat-item">
                <span className="rv-stat-item__label">Cần ôn hôm nay</span>
                <span className="rv-stat-item__value">{dueTodayTotal}</span>
                <span className="rv-stat-item__sub">
                  {deckSummary.dueCount} đến hạn · {deckSummary.newCount} mới
                </span>
              </div>
              <div className="rv-stat-item">
                <span className="rv-stat-item__label">Đang học</span>
                <span className="rv-stat-item__value">{inProgressTotal}</span>
                <span className="rv-stat-item__sub">
                  {deckSummary.learningCount} mới học · {deckSummary.reviewCount} củng cố
                </span>
              </div>
              <div className="rv-stat-item">
                <span className="rv-stat-item__label">Đã thuộc</span>
                <span className="rv-stat-item__value">
                  {deckSummary.masteredCount}{' '}
                  <span className="rv-stat-item__pct">({deckSummary.masteryPercent}%)</span>
                </span>
                <span className="rv-stat-item__sub">Ghi nhớ ổn định</span>
              </div>
              <div className="rv-stat-item">
                <span className="rv-stat-item__label">Tổng thẻ</span>
                <span className="rv-stat-item__value">{deckSummary.total}</span>
                <span className="rv-stat-item__sub">{deckSummary.byChapter.length} chương</span>
              </div>
            </div>

            {sessionReviewedCount > 0 && (
              <p className="rv-session-note">
                Phiên này bạn đã ôn {sessionReviewedCount} lượt.
              </p>
            )}

            {deckSummary.byChapter.length > 0 && (
              <div className="rv-chapter-section">
                <h3 className="rv-chapter-section__title">Tiến độ theo chương (chọn để lọc)</h3>
                <div className="rv-chapter-list">
                  {deckSummary.byChapter.map((row) => {
                    const isSelected = chapterFilter === row.chapterId;
                    const cleanTitle = sanitizeStudentText(
                      stripSubjectPrefix(normalizeNfc(row.chapterTitle), subjectId),
                    );
                    return (
                      <button
                        key={row.chapterId}
                        type="button"
                        className={`rv-chapter-btn${isSelected ? ' is-selected' : ''}`}
                        aria-pressed={isSelected}
                        onClick={() => handleChapterChange(isSelected ? '' : row.chapterId)}
                      >
                        <div className="rv-chapter-btn__head">
                          <span className="rv-chapter-btn__name">
                            Ch.{row.chapterOrder} · {cleanTitle}
                          </span>
                          <span className="rv-chapter-btn__stat">
                            {row.masteredCount}/{row.total}
                          </span>
                        </div>
                        <div className="study-progress study-progress--sm">
                          <div
                            className="study-progress__fill study-progress__fill--success"
                            style={{ width: `${row.masteryPercent}%` }}
                          />
                        </div>
                      </button>
                    );
                  })}
                </div>
              </div>
            )}
          </section>
        )}

        {/* Active Card Stage */}
        {subjectCards.length === 0 ? (
          <section aria-label="Trạng thái bộ thẻ">
            <h2 className="rv-sr-only">Chưa có thẻ ghi nhớ</h2>
            <EmptyState
              icon={<Layers size={28} />}
              title="Chưa có thẻ ghi nhớ cho môn này"
              description="Bộ thẻ đang được bổ sung."
            />
          </section>
        ) : !activeItem ? (
          <section aria-label="Trạng thái hàng đợi">
            <h2 className="rv-sr-only">Hoàn thành hàng đợi</h2>
            <EmptyState
              icon={<CheckCircle2 size={28} />}
              title={
                queueMode === 'PRIORITY' && !hasFilters
                  ? 'Bạn đã ôn xong các thẻ đến hạn hôm nay'
                  : queueMode === 'WEAK' && !hasFilters
                    ? 'Chưa có thẻ yếu nào cần củng cố'
                    : 'Không có thẻ nào khớp bộ lọc'
              }
              description={
                sessionReviewedCount > 0
                  ? `Bạn vừa hoàn tất ${sessionReviewedCount} lượt ôn${
                      sessionAgainIds.length > 0
                        ? ` (${sessionAgainIds.length} thẻ chọn "Lại" sẽ hiện lại sau 10 phút)`
                        : ''
                    }. Bạn có thể chuyển sang xem tất cả thẻ để rà soát thêm.`
                  : 'Thử đổi chế độ hàng đợi hoặc xóa bớt bộ lọc.'
              }
              action={
                <button
                  type="button"
                  className="study-btn study-btn--primary"
                  onClick={() => {
                    setQueueMode(queueMode === 'ALL' ? 'PRIORITY' : 'ALL');
                    resetCardView();
                  }}
                >
                  <RotateCcw size={14} aria-hidden="true" />
                  {queueMode === 'ALL' ? 'Về hàng đợi cần ôn' : 'Xem tất cả thẻ'}
                </button>
              }
              secondaryAction={
                hasFilters ? (
                  <button
                    type="button"
                    className="study-btn"
                    onClick={handleResetFilters}
                  >
                    Xóa bộ lọc
                  </button>
                ) : undefined
              }
            />
          </section>
        ) : (
          <section className="fc-stage-wrap" aria-label="Khu vực lật thẻ">
            <h2 className="rv-sr-only">Thẻ đang ôn</h2>
            <article
              className={`rv-fc-card fc-card-shell${isFlipped ? ' fc-card-shell--flipped' : ''}`}
              data-card-id={activeItem.card.id}
              data-flipped={isFlipped ? 'true' : 'false'}
            >
              <div className="rv-fc-card__meta">
                <span className="rv-fc-card__origin" title={activeOriginText}>
                  {activeOriginText}
                </span>
                <span className="rv-fc-card__labels">
                  <span>{CARD_KIND_LABELS[activeItem.card.kind]}</span>
                  {activeStateLabel && (
                    <>
                      <span aria-hidden="true">·</span>
                      <span
                        className={
                          activeItem.isWeak
                            ? 'rv-fc-card__state--weak'
                            : activeItem.masteryLevel === 'MASTERED'
                              ? 'rv-fc-card__state--mastered'
                              : undefined
                        }
                      >
                        {activeStateLabel}
                      </span>
                    </>
                  )}
                </span>
              </div>

              <div className="rv-fc-card__body">
                <button
                  type="button"
                  className={`rv-fc-face fc-card-face${isFlipped ? ' fc-card-face--back' : ''}`}
                  aria-pressed={isFlipped}
                  aria-label={
                    isFlipped
                      ? 'Mặt sau thẻ: nhấn để quay lại câu hỏi'
                      : 'Mặt trước thẻ: nhấn để mở mặt sau'
                  }
                  onClick={handleToggleFlip}
                >
                  {!isFlipped ? (
                    <>
                      <span className="fc-card-face__side-label">Câu hỏi</span>
                      <span className="fc-card-face__content math-scroll">
                        <MathText text={activeFrontText} />
                      </span>
                    </>
                  ) : (
                    <>
                      <span className="fc-card-face__side-label">Đáp án</span>
                      <span className="fc-card-face__prompt-recap">
                        <MathText text={activeFrontText} inline />
                      </span>
                      <span className="fc-card-face__content math-scroll">
                        <MathText text={activeBackText} />
                      </span>
                    </>
                  )}
                </button>

                {(activeItem.card.figureRef || (!isFlipped && activeHintText && showHint)) && (
                  <div className="rv-fc-card__extras">
                    {activeItem.card.figureRef && (
                      <FigureViewer
                        src={activeItem.card.figureRef.src}
                        alt={sanitizeStudentText(activeItem.card.figureRef.alt)}
                        caption={
                          activeItem.card.figureRef.caption
                            ? sanitizeStudentText(activeItem.card.figureRef.caption)
                            : undefined
                        }
                        kind={activeItem.card.figureRef.kind}
                        isDerivative={activeItem.card.figureRef.isDerivative}
                        size="compact"
                        sourceRef={
                          activeItem.card.figureRef.sourceRef
                            ? `${activeFigTitle}${
                                activeItem.card.figureRef.sourceRef.pdfPage
                                  ? ` · tr. ${activeItem.card.figureRef.sourceRef.pdfPage}`
                                  : ''
                              }`
                            : undefined
                        }
                        onOpenSource={
                          activeFigHref ? () => navigate(activeFigHref) : undefined
                        }
                      />
                    )}

                    {!isFlipped && activeHintText && showHint && (
                      <div className="fc-card-hint" role="note">
                        <strong>Gợi ý:</strong> <MathText text={activeHintText} inline />
                      </div>
                    )}
                  </div>
                )}
              </div>

              <div className="rv-fc-card__footer">
                <div className="rv-fc-card__footer-left">
                  {activeHintText && !isFlipped && (
                    <button
                      type="button"
                      className="study-btn study-btn--sm study-btn--ghost"
                      aria-expanded={showHint}
                      onClick={() => setShowHint((prev) => !prev)}
                    >
                      <Lightbulb size={14} aria-hidden="true" />
                      <span>{showHint ? 'Ẩn gợi ý' : 'Gợi ý'}</span>
                    </button>
                  )}

                  {activeItem.card.sourceRef && (
                    <SourceLinkChip
                      subjectId={subjectId}
                      materialId={activeItem.card.sourceRef.materialId}
                      title={activeSrcTitle}
                      page={activeItem.card.sourceRef.pdfPage}
                      printedPage={activeItem.card.sourceRef.printedPage}
                      section={activeItem.card.sourceRef.section}
                      returnTo={currentReturnTo}
                      returnLabel="Flashcard"
                      to={routes.subjectMaterial(subjectId, activeItem.card.sourceRef.materialId, {
                        page: activeItem.card.sourceRef.pdfPage,
                        returnTo: currentReturnTo,
                        returnLabel: 'Flashcard',
                      })}
                      unavailable={activeSrcAccess ? !activeSrcAccess.viewable : false}
                      unavailableReason={activeSrcAccess?.noteVi}
                    />
                  )}
                </div>

                <div className="rv-fc-card__footer-right">
                  <button
                    type="button"
                    className="study-btn study-btn--sm study-btn--ghost"
                    disabled={queueItems.length <= 1}
                    onClick={handlePrevCard}
                    aria-label="Thẻ trước"
                  >
                    <ArrowLeft size={14} aria-hidden="true" />
                    <span>Trước</span>
                  </button>
                  {isFlipped && (
                    <button
                      type="button"
                      className="study-btn study-btn--sm study-btn--ghost"
                      onClick={handleToggleFlip}
                    >
                      <EyeOff size={14} aria-hidden="true" />
                      <span>Mặt trước</span>
                    </button>
                  )}
                  <button
                    type="button"
                    className="study-btn study-btn--sm study-btn--ghost"
                    disabled={queueItems.length <= 1}
                    onClick={handleNextCard}
                    aria-label="Thẻ tiếp theo"
                  >
                    <span>Tiếp</span>
                    <ArrowRight size={14} aria-hidden="true" />
                  </button>
                </div>
              </div>
            </article>

            {isFlipped && intervalPreviews ? (
              <div
                className="fc-rating-bar"
                role="group"
                aria-label="Tự đánh giá mức độ ghi nhớ"
              >
                {RATING_BUTTONS.map((btn) => (
                  <button
                    key={btn.rating}
                    type="button"
                    className={`fc-rate-btn ${btn.modifier}`}
                    disabled={savingRating}
                    onClick={() => {
                      void handleRate(btn.rating);
                    }}
                  >
                    <span className="fc-rate-btn__label">
                      <kbd className="fc-kbd">{btn.keyLabel}</kbd>
                      {btn.label}
                    </span>
                    <span className="fc-rate-btn__interval">
                      {intervalPreviews[btn.rating]}
                    </span>
                  </button>
                ))}
              </div>
            ) : (
              <button
                type="button"
                className="study-btn study-btn--primary rv-fc-flip-cta"
                onClick={handleToggleFlip}
              >
                <Eye size={16} aria-hidden="true" />
                <span>Lật xem đáp án</span>
                <kbd className="rv-kbd-on-accent" aria-hidden="true">Space</kbd>
              </button>
            )}

            <div className="fc-shortcuts-hint" aria-label="Phím tắt nhanh">
              <span>
                <kbd className="fc-kbd">Space</kbd> Lật thẻ
              </span>
              <span>
                <kbd className="fc-kbd">1</kbd>–<kbd className="fc-kbd">4</kbd> Đánh giá
              </span>
              {activeHintText && (
                <span>
                  <kbd className="fc-kbd">H</kbd> Gợi ý
                </span>
              )}
              <span>
                <kbd className="fc-kbd">←</kbd>/<kbd className="fc-kbd">→</kbd> Chuyển thẻ
              </span>
            </div>
          </section>
        )}
      </div>
    </div>
  );
}
