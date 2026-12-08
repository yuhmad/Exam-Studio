import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent as ReactKeyboardEvent,
} from 'react';
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom';
import { liveQuery } from 'dexie';
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Eye,
  EyeOff,
  Layers,
  Lightbulb,
  RefreshCw,
  RotateCcw,
} from 'lucide-react';
import { useApp } from '@/app/AppContext';
import { parseSubjectId, routes } from '@/app/routes';
import { useSubjectPack } from '@/app/useSubjectPack';
import { CollapsiblePanel } from '@/components/CollapsiblePanel';
import { EmptyState } from '@/components/EmptyState';
import { FigureViewer } from '@/components/FigureViewer';
import { LoadingSkeleton } from '@/components/LoadingSkeleton';
import { MathText } from '@/components/MathText';
import { SourceLinkChip } from '@/components/SourceLinkChip';
import { SubjectBadge } from '@/components/SubjectBadge';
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
import { isEditableTarget } from '@/core/utils/shortcuts';
import { db } from '@/storage/db';
import '@/features/study.css';

export interface FlashcardsPageProps {
  subjectId?: SubjectId;
  pack?: SubjectPack;
}

type QueueMode = 'PRIORITY' | 'UNMASTERED' | 'ALL' | 'NEW_ONLY';

interface ProgressState {
  readonly subjectId: SubjectId;
  readonly records: FlashcardProgressRecord[];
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

const MASTERY_META: Record<
  FlashcardMasteryLevel,
  { label: string; className: string }
> = {
  NEW: { label: 'Thẻ mới', className: 'study-tag study-tag--info' },
  LEARNING: { label: 'Đang học', className: 'study-tag study-tag--warning' },
  REVIEW: { label: 'Đang ôn', className: 'study-tag study-tag--accent' },
  MASTERED: { label: 'Thành thạo', className: 'study-tag study-tag--success' },
};

const RATING_BUTTONS: readonly {
  readonly rating: FlashcardRating;
  readonly keyLabel: string;
  readonly label: string;
  readonly modifier: string;
}[] = [
  { rating: 'again', keyLabel: '1', label: 'Chưa nhớ', modifier: 'fc-rate-btn--again' },
  { rating: 'hard', keyLabel: '2', label: 'Khó', modifier: 'fc-rate-btn--hard' },
  { rating: 'good', keyLabel: '3', label: 'Nhớ', modifier: 'fc-rate-btn--good' },
  { rating: 'easy', keyLabel: '4', label: 'Rất thuộc', modifier: 'fc-rate-btn--easy' },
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

  const reqIdRef = useRef(0);
  const deferSeqRef = useRef(0);

  // Strict subject isolation: reset all filters & active flip state on subject switch
  useEffect(() => {
    setChapterFilter('');
    setSelectedKinds([]);
    setQueueMode('PRIORITY');
    setIsFlipped(false);
    setShowHint(false);
    setCursorIndex(0);
    setDeferredOrder({});
    setSessionAgainIds([]);
    setSessionReviewedCount(0);
    setNowMs(Date.now());
  }, [subjectId]);

  // Reset card face when switching filters or queue mode
  const resetCardView = useCallback(() => {
    setIsFlipped(false);
    setShowHint(false);
    setCursorIndex(0);
    setDeferredOrder({});
    setNowMs(Date.now());
  }, []);

  // Live Dexie flashcardProgress query strictly scoped to subjectId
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

  // Build active study queue prioritizing overdue/weak/unmastered cards
  const queueItems = useMemo(() => {
    const built = buildFlashcardQueue(subjectCards, progressRecords, {
      chapterIds: chapterFilter ? [chapterFilter] : undefined,
      kinds: selectedKinds.length > 0 ? selectedKinds : undefined,
      nowMs,
      includeNotDue: queueMode === 'ALL' || queueMode === 'UNMASTERED',
    });

    let items = built.items;
    if (queueMode === 'UNMASTERED') {
      items = items.filter((item) => item.masteryLevel !== 'MASTERED');
    } else if (queueMode === 'NEW_ONLY') {
      items = items.filter((item) => item.masteryLevel === 'NEW');
    }

    // Move cards explicitly rated "again" in this session behind unseen peers so user progresses
    if (queueMode !== 'ALL' && Object.keys(deferredOrder).length > 0) {
      return items.slice().sort((a, b) => {
        const da = deferredOrder[a.card.id] ?? 0;
        const dbOrd = deferredOrder[b.card.id] ?? 0;
        if (da !== dbOrd) return da - dbOrd;
        return 0;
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

  // Compute live interval previews for the 4 SM-2 rating buttons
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
          // Card leaves PRIORITY / NEW_ONLY (or stays shifted in UNMASTERED)
          if (queueMode === 'UNMASTERED' && outcome.masteryLevel !== 'MASTERED') {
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
          description: 'Vui lòng kiểm tra quyền IndexedDB của trình duyệt.',
        });
      } finally {
        setSavingRating(false);
      }
    },
    [activeItem, pushToast, queueItems.length, queueMode, savingRating, subjectId],
  );

  // Global keyboard shortcuts (Space = flip, 1–4 = rate after flip, H = hint, Arrows = nav)
  // Strictly guarded by isEditableTarget() so typing never hijacks focus/keys!
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.defaultPrevented) return;
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      if (isEditableTarget(e.target)) return;
      if (!activeItem) return;

      // Do not intercept Space on native interactive buttons/links (let browser click them)
      const targetEl = e.target instanceof Element ? e.target : null;
      const isInteractiveControl =
        targetEl !== null &&
        targetEl.closest('button, a, [role="dialog"]') !== null &&
        !targetEl.classList.contains('fc-card-face');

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

  const handleCardKeyDown = useCallback(
    (e: ReactKeyboardEvent<HTMLDivElement>) => {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        handleToggleFlip();
      }
    },
    [handleToggleFlip],
  );

  const currentReturnTo = `${location.pathname}${location.search}`;

  if (!subjectId) {
    return (
      <div className="study-page">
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
      <div className="study-page" aria-busy="true">
        <LoadingSkeleton variant="card" lines={2} label={`Đang tải Flashcard ${meta.courseCode}…`} />
        <div className="fc-stats-grid">
          <LoadingSkeleton variant="card" lines={1} />
          <LoadingSkeleton variant="card" lines={1} />
          <LoadingSkeleton variant="card" lines={1} />
          <LoadingSkeleton variant="card" lines={1} />
        </div>
        <LoadingSkeleton variant="card" lines={6} />
      </div>
    );
  }

  if (error || !pack) {
    return (
      <div className="study-page">
        <EmptyState
          icon={<AlertCircle size={28} />}
          title={`Không thể tải Flashcard ${meta.courseCode}`}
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
    );
  }

  const dueTodayTotal = deckSummary.dueCount + deckSummary.newCount;
  const inProgressTotal = deckSummary.learningCount + deckSummary.reviewCount;
  const hasFilters = chapterFilter.length > 0 || selectedKinds.length > 0;

  const activeChapter = activeItem ? chapterById.get(activeItem.card.chapterId) : undefined;
  const activeTopicTitle = activeItem ? topicTitleById.get(activeItem.card.topicId) : undefined;
  const activeSrcMat = activeItem?.card.sourceRef
    ? materialMap.get(activeItem.card.sourceRef.materialId)
    : undefined;
  const activeSrcAccess = activeSrcMat ? resolveMaterialAccess(activeSrcMat) : null;

  const activeFigMat = activeItem?.card.figureRef?.sourceRef
    ? materialMap.get(activeItem.card.figureRef.sourceRef.materialId)
    : undefined;
  const activeFigHref = activeItem?.card.figureRef?.sourceRef
    ? routes.subjectMaterial(subjectId, activeItem.card.figureRef.sourceRef.materialId, {
        page: activeItem.card.figureRef.sourceRef.pdfPage,
        returnTo: currentReturnTo,
        returnLabel: `Flashcard ${meta.courseCode}`,
      })
    : undefined;

  return (
    <div className="study-page" data-testid="flashcards-page">
      {/* Header */}
      <header className="study-page-header">
        <div className="study-page-header__row">
          <div className="study-page-header__title-group">
            <div className="study-pills">
              <SubjectBadge subjectId={subjectId} variant="short" size="sm" active />
              <span className="study-tag">
                <Layers size={12} aria-hidden="true" />
                Lặp lại ngắt quãng (SM-2)
              </span>
              {sessionReviewedCount > 0 && (
                <span className="study-tag study-tag--success study-tabular">
                  Phiên này: {sessionReviewedCount} lượt ôn
                </span>
              )}
            </div>
            <h1>Flashcard ghi nhớ chủ động</h1>
            <p className="study-section-subtitle">
              Tự động ưu tiên thẻ quá hạn và thẻ bạn đánh giá khó/chưa nhớ. Mọi tiến độ được lưu
              cục bộ theo từng môn học.
            </p>
          </div>
        </div>
      </header>

      {/* Progress Stats Bar */}
      <section className="fc-stats-grid" aria-label="Thống kê thẻ ghi nhớ">
        <div className="overview-kpi">
          <div className="overview-kpi__head">
            <span>Cần ôn hôm nay</span>
          </div>
          <div className="overview-kpi__value">{dueTodayTotal}</div>
          <div className="overview-kpi__sub study-tabular">
            {deckSummary.dueCount} đến hạn · {deckSummary.newCount} thẻ mới
          </div>
        </div>

        <div className="overview-kpi">
          <div className="overview-kpi__head">
            <span>Đang học</span>
          </div>
          <div className="overview-kpi__value">{inProgressTotal}</div>
          <div className="overview-kpi__sub study-tabular">
            {deckSummary.learningCount} mới học · {deckSummary.reviewCount} đang củng cố
          </div>
        </div>

        <div className="overview-kpi">
          <div className="overview-kpi__head">
            <span>Thành thạo</span>
          </div>
          <div className="overview-kpi__value">
            {deckSummary.masteredCount}{' '}
            <span style={{ fontSize: 'var(--text-sm)', color: 'var(--text-muted)' }}>
              ({deckSummary.masteryPercent}%)
            </span>
          </div>
          <div className="overview-kpi__sub">Chu kỳ ≥ 14 ngày &amp; chuỗi ≥ 3</div>
        </div>

        <div className="overview-kpi">
          <div className="overview-kpi__head">
            <span>Tổng thẻ</span>
          </div>
          <div className="overview-kpi__value">{deckSummary.total}</div>
          <div className="overview-kpi__sub study-tabular">
            {deckSummary.byChapter.length} chương có thẻ
          </div>
        </div>
      </section>

      {/* Filter & Queue Mode Toolbar */}
      <section className="study-filter-bar" aria-label="Bộ lọc bộ thẻ">
        <div className="study-filter-bar__row" style={{ justifyContent: 'space-between' }}>
          <div className="study-segmented" role="tablist" aria-label="Chế độ hàng đợi ôn">
            {(
              [
                { id: 'PRIORITY', label: 'Cần ôn ưu tiên' },
                { id: 'UNMASTERED', label: 'Chưa thành thạo' },
                { id: 'ALL', label: 'Tất cả' },
                { id: 'NEW_ONLY', label: 'Chỉ thẻ mới' },
              ] as const
            ).map((tab) => (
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

          <select
            aria-label="Lọc theo chương"
            className="study-select"
            value={chapterFilter}
            onChange={(e) => {
              setChapterFilter(e.target.value);
              resetCardView();
            }}
          >
            <option value="">Tất cả chương ({sortedChapters.length})</option>
            {sortedChapters.map((ch) => (
              <option key={ch.id} value={ch.id}>
                Chương {ch.order}: {ch.title}
              </option>
            ))}
          </select>
        </div>

        <div className="study-filter-bar__row" style={{ justifyContent: 'space-between' }}>
          <div className="study-pills" role="group" aria-label="Lọc theo loại thẻ">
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
            {CARD_KIND_ORDER.map((kind) => {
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

          {hasFilters && (
            <button
              type="button"
              className="study-btn study-btn--sm study-btn--ghost"
              onClick={() => {
                setChapterFilter('');
                setSelectedKinds([]);
                resetCardView();
              }}
            >
              Xóa bộ lọc
            </button>
          )}
        </div>
      </section>

      {/* Active Card Stage */}
      {subjectCards.length === 0 ? (
        <EmptyState
          icon={<Layers size={28} />}
          title="Chưa có thẻ Flashcard cho học phần này"
          description="Bộ thẻ ghi nhớ đang được biên soạn."
        />
      ) : !activeItem ? (
        <EmptyState
          icon={<CheckCircle2 size={28} />}
          title={
            queueMode === 'PRIORITY' && !hasFilters
              ? 'Bạn đã hoàn thành toàn bộ thẻ cần ôn hôm nay!'
              : 'Không còn thẻ nào trong hàng đợi hiện tại'
          }
          description={
            sessionReviewedCount > 0
              ? `Bạn vừa hoàn tất ${sessionReviewedCount} lượt ôn trong phiên này${
                  sessionAgainIds.length > 0
                    ? ` (có ${sessionAgainIds.length} thẻ bấm "Chưa nhớ" sẽ đến hạn lại sau 10 phút)`
                    : ''
                }. Chuyển sang "Chưa thành thạo" hoặc "Tất cả" để tiếp tục rà soát ngay.`
              : 'Hãy thử đổi chế độ hàng đợi hoặc bỏ bớt bộ lọc chương / loại thẻ.'
          }
          action={
            <button
              type="button"
              className="study-btn study-btn--primary"
              onClick={() => {
                setQueueMode(queueMode === 'UNMASTERED' ? 'ALL' : 'UNMASTERED');
                resetCardView();
              }}
            >
              {sessionAgainIds.length > 0 && queueMode === 'PRIORITY'
                ? `Ôn lại ngay (${sessionAgainIds.length} thẻ chưa nhớ)`
                : queueMode === 'UNMASTERED'
                  ? 'Xem tất cả thẻ'
                  : 'Ôn thẻ chưa thành thạo'}
            </button>
          }
          secondaryAction={
            hasFilters ? (
              <button
                type="button"
                className="study-btn"
                onClick={() => {
                  setChapterFilter('');
                  setSelectedKinds([]);
                  resetCardView();
                }}
              >
                Xóa bộ lọc
              </button>
            ) : (
              <button
                type="button"
                className="study-btn"
                onClick={() => {
                  setQueueMode('ALL');
                  resetCardView();
                }}
              >
                <RotateCcw size={14} aria-hidden="true" />
                Duyệt toàn bộ bộ thẻ
              </button>
            )
          }
        />
      ) : (
        <section className="fc-stage-wrap" aria-label="Khu vực lật thẻ">
          <article
            className={`fc-card-shell${isFlipped ? ' fc-card-shell--flipped' : ''}`}
            data-card-id={activeItem.card.id}
            data-flipped={isFlipped ? 'true' : 'false'}
          >
            {/* Card Meta Header */}
            <div className="fc-card-meta">
              <div className="study-pills" style={{ gap: '0.35rem' }}>
                <span className="study-tag study-tag--accent">
                  {CARD_KIND_LABELS[activeItem.card.kind]}
                </span>
                <span className={MASTERY_META[activeItem.masteryLevel].className}>
                  {MASTERY_META[activeItem.masteryLevel].label}
                </span>
                {activeItem.isWeak && (
                  <span className="study-tag study-tag--error">Ưu tiên ôn lại</span>
                )}
                {activeChapter && (
                  <span>
                    Chương {activeChapter.order}
                    {activeTopicTitle ? ` · ${activeTopicTitle}` : ''}
                  </span>
                )}
              </div>

              <span className="study-tabular" style={{ fontWeight: 600 }}>
                {safeIndex + 1} / {queueItems.length}
              </span>
            </div>

            {/* Interactive Flip Face (crisp accessible swap, no 3D jank) */}
            <div
              role="button"
              tabIndex={0}
              className={`fc-card-face${isFlipped ? ' fc-card-face--back' : ''}`}
              aria-pressed={isFlipped}
              aria-label={
                isFlipped
                  ? 'Đang xem mặt sau (đáp án). Nhấn để quay lại mặt trước.'
                  : 'Đang xem mặt trước (câu hỏi). Nhấn hoặc bấm phím Space để lật xem đáp án.'
              }
              onClick={handleToggleFlip}
              onKeyDown={handleCardKeyDown}
            >
              {!isFlipped ? (
                <>
                  <span className="fc-card-face__side-label">
                    Mặt trước · Nhấn hoặc bấm Space để lật
                  </span>
                  <div className="fc-card-face__content math-scroll">
                    <MathText text={activeItem.card.front} />
                  </div>

                  {activeItem.card.figureRef && (
                    <div
                      onClick={(e) => e.stopPropagation()}
                      onKeyDown={(e) => e.stopPropagation()}
                    >
                      <FigureViewer
                        src={activeItem.card.figureRef.src}
                        alt={activeItem.card.figureRef.alt}
                        caption={activeItem.card.figureRef.caption}
                        kind={activeItem.card.figureRef.kind}
                        isDerivative={activeItem.card.figureRef.isDerivative}
                        size="compact"
                        sourceRef={
                          activeItem.card.figureRef.sourceRef
                            ? `${activeFigMat?.displayTitle ?? activeItem.card.figureRef.sourceRef.materialId}${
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
                    </div>
                  )}

                  {activeItem.card.hint && showHint && (
                    <div
                      className="fc-card-hint"
                      role="note"
                      onClick={(e) => e.stopPropagation()}
                    >
                      <strong>Gợi ý:</strong> <MathText text={activeItem.card.hint} inline />
                    </div>
                  )}
                </>
              ) : (
                <>
                  <span className="fc-card-face__side-label">
                    Mặt sau · Đáp án &amp; giải thích
                  </span>
                  <div className="fc-card-face__prompt-recap">
                    <MathText text={activeItem.card.front} inline />
                  </div>
                  <div className="fc-card-face__content math-scroll">
                    <MathText text={activeItem.card.back} />
                  </div>

                  {activeItem.card.figureRef && (
                    <div
                      onClick={(e) => e.stopPropagation()}
                      onKeyDown={(e) => e.stopPropagation()}
                    >
                      <FigureViewer
                        src={activeItem.card.figureRef.src}
                        alt={activeItem.card.figureRef.alt}
                        caption={activeItem.card.figureRef.caption}
                        kind={activeItem.card.figureRef.kind}
                        isDerivative={activeItem.card.figureRef.isDerivative}
                        size="compact"
                        sourceRef={
                          activeItem.card.figureRef.sourceRef
                            ? `${activeFigMat?.displayTitle ?? activeItem.card.figureRef.sourceRef.materialId}${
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
                    </div>
                  )}
                </>
              )}
            </div>

            {/* Card Footer: Hint Toggle, Source Chip, Flip & Prev/Next */}
            <div className="fc-card-footer">
              <div className="study-pills">
                {activeItem.card.hint && !isFlipped && (
                  <button
                    type="button"
                    className="study-btn study-btn--sm study-btn--tint"
                    aria-expanded={showHint}
                    onClick={() => setShowHint((prev) => !prev)}
                  >
                    <Lightbulb size={13} aria-hidden="true" />
                    {showHint ? 'Ẩn gợi ý' : 'Xem gợi ý'}
                  </button>
                )}

                {activeItem.card.sourceRef && (
                  <SourceLinkChip
                    subjectId={subjectId}
                    materialId={activeItem.card.sourceRef.materialId}
                    title={activeSrcMat?.displayTitle ?? activeItem.card.sourceRef.materialId}
                    page={activeItem.card.sourceRef.pdfPage}
                    printedPage={activeItem.card.sourceRef.printedPage}
                    section={activeItem.card.sourceRef.section}
                    returnTo={currentReturnTo}
                    returnLabel={`Flashcard ${meta.courseCode}`}
                    to={routes.subjectMaterial(subjectId, activeItem.card.sourceRef.materialId, {
                      page: activeItem.card.sourceRef.pdfPage,
                      returnTo: currentReturnTo,
                      returnLabel: `Flashcard ${meta.courseCode}`,
                    })}
                    unavailable={activeSrcAccess ? !activeSrcAccess.viewable : false}
                    unavailableReason={activeSrcAccess?.noteVi}
                  />
                )}
              </div>

              <div className="study-page-header__actions">
                <button
                  type="button"
                  className="study-btn study-btn--sm study-btn--ghost"
                  disabled={queueItems.length <= 1}
                  onClick={handlePrevCard}
                  aria-label="Thẻ trước"
                >
                  <ArrowLeft size={14} aria-hidden="true" />
                  Trước
                </button>
                <button
                  type="button"
                  className="study-btn study-btn--sm"
                  onClick={handleToggleFlip}
                >
                  {isFlipped ? (
                    <>
                      <EyeOff size={14} aria-hidden="true" />
                      Mặt trước
                    </>
                  ) : (
                    <>
                      <Eye size={14} aria-hidden="true" />
                      Lật xem đáp án
                    </>
                  )}
                </button>
                <button
                  type="button"
                  className="study-btn study-btn--sm study-btn--ghost"
                  disabled={queueItems.length <= 1}
                  onClick={handleNextCard}
                  aria-label="Bỏ qua sang thẻ tiếp"
                >
                  Tiếp
                  <ArrowRight size={14} aria-hidden="true" />
                </button>
              </div>
            </div>
          </article>

          {/* Self-Assessment Buttons (visible after flip) */}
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
              className="study-btn study-btn--primary"
              style={{ minWidth: 220 }}
              onClick={handleToggleFlip}
            >
              Lật xem đáp án (Space)
            </button>
          )}

          {/* Subtle Keyboard Shortcuts Legend */}
          <div className="fc-shortcuts-hint" aria-label="Phím tắt nhanh">
            <span>
              <kbd className="fc-kbd">Space</kbd> Lật thẻ
            </span>
            <span>
              <kbd className="fc-kbd">1</kbd>–<kbd className="fc-kbd">4</kbd> Chấm mức độ nhớ
            </span>
            {activeItem.card.hint && (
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

      {/* Collapsible Per-Chapter Mastery Breakdown */}
      {deckSummary.byChapter.length > 0 && (
        <CollapsiblePanel
          defaultMode="collapsed"
          closable={false}
          title="Mức độ thành thạo theo chương"
          subtitle="Nhấn một chương để lọc nhanh bộ thẻ"
        >
          <div className="fc-chapter-grid">
            {deckSummary.byChapter.map((row) => {
              const isSelected = chapterFilter === row.chapterId;
              return (
                <button
                  key={row.chapterId}
                  type="button"
                  className="overview-chapter-card"
                  style={{
                    textAlign: 'left',
                    cursor: 'pointer',
                    borderColor: isSelected ? 'var(--accent)' : undefined,
                    backgroundColor: isSelected ? 'var(--accent-tint)' : undefined,
                  }}
                  onClick={() => {
                    setChapterFilter(isSelected ? '' : row.chapterId);
                    resetCardView();
                  }}
                >
                  <div className="overview-chapter-card__head">
                    <span style={{ fontWeight: 600, fontSize: 'var(--text-sm)' }}>
                      Ch.{row.chapterOrder} · {row.chapterTitle}
                    </span>
                    <span className="study-tag study-tabular">{row.masteryPercent}%</span>
                  </div>
                  <div className="study-progress study-progress--sm">
                    <div
                      className="study-progress__fill study-progress__fill--success"
                      style={{ width: `${row.masteryPercent}%` }}
                    />
                  </div>
                  <div className="overview-chapter-card__stats">
                    <span>Thuộc: {row.masteredCount}/{row.total}</span>
                    <span>Mới: {row.newCount}</span>
                    <span>Hạn: {row.dueCount}</span>
                  </div>
                </button>
              );
            })}
          </div>
        </CollapsiblePanel>
      )}
    </div>
  );
}
