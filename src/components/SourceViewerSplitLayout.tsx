import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent as ReactKeyboardEvent,
  type PointerEvent as ReactPointerEvent,
  type ReactNode,
} from 'react';
import {
  SPLIT_HANDLE_PX,
  canUseSplitLayout,
  clampSplitLeftPercent,
  findMatchingTargetIndex,
  getDefaultSplitLeftPercent,
  getSplitPercentBounds,
  getViewportSplitBucket,
  readStoredSplitLeftPercent,
  resetStoredSplitLeftPercent,
  writeStoredSplitLeftPercent,
  type MaterialLookup,
  type ResolvedQuestionSources,
} from '@/core/engine/sourceViewer';
import type { SourceReference, SubjectId } from '@/core/types';
import { acquireBodyScrollLock } from '@/core/utils/scrollLock';
import { InlineSourceViewer } from './InlineSourceViewer';
import './sourceViewer.css';

export interface UseSourceViewerOptions {
  readonly subjectId: SubjectId;
  /** Strictly locks & closes the viewer (active closed-book Mock exam — REG-009). */
  readonly locked?: boolean;
  /** Active single-question source bundle; when `questionId` changes while open, viewer auto-syncs. */
  readonly activeSources?: ResolvedQuestionSources | null;
  readonly materialsById?: MaterialLookup;
}

export interface SourceViewerController {
  readonly isOpen: boolean;
  readonly locked: boolean;
  readonly displayedSources: ResolvedQuestionSources | null;
  readonly targetIndex: number;
  readonly pageJumpNonce: number;
  readonly openForQuestion: (
    sources: ResolvedQuestionSources,
    preferredRef?: Pick<SourceReference, 'materialId' | 'pdfPage'>,
  ) => void;
  readonly toggleForQuestion: (sources: ResolvedQuestionSources) => void;
  readonly close: () => void;
  readonly selectTargetIndex: (index: number) => void;
  readonly jumpBackToSourcePage: () => void;
  readonly isQuestionOpen: (questionId: string) => boolean;
}

/**
 * Ephemeral controller for the inline source viewer.
 * - `isOpen` ALWAYS starts `false` on mount/new session (never read from `localStorage`).
 * - Resets strictly on `subjectId` change (subject isolation) and when `locked` becomes `true`.
 * - Auto-syncs to `activeSources` when moving between questions in single-question mode.
 */
export function useSourceViewer({
  subjectId,
  locked = false,
  activeSources = undefined,
  materialsById,
}: UseSourceViewerOptions): SourceViewerController {
  const [isOpen, setIsOpen] = useState(false);
  const [pinnedSources, setPinnedSources] = useState<ResolvedQuestionSources | null>(null);
  const [targetIndex, setTargetIndex] = useState(0);
  const [pageJumpNonce, setPageJumpNonce] = useState(0);

  const returnFocusElRef = useRef<HTMLElement | null>(null);
  const prevActiveQuestionIdRef = useRef<string | undefined>(activeSources?.questionId);
  const lastActiveSourcesRef = useRef<ResolvedQuestionSources | null>(activeSources ?? null);

  const restoreFocus = useCallback(() => {
    const target = returnFocusElRef.current;
    returnFocusElRef.current = null;
    if (target && target.isConnected && typeof target.focus === 'function') {
      window.requestAnimationFrame(() => {
        if (target.isConnected) {
          target.focus({ preventScroll: true });
        }
      });
    }
  }, []);

  // Subject isolation: close and clear pinned references on subject change
  useEffect(() => {
    setIsOpen(false);
    setPinnedSources(null);
    setTargetIndex(0);
    setPageJumpNonce(0);
    returnFocusElRef.current = null;
  }, [subjectId]);

  // Closed-book exam lock (`REG-009`): close immediately before touching source access
  useEffect(() => {
    if (!locked) return;
    setIsOpen(false);
    setPinnedSources(null);
    setTargetIndex(0);
  }, [locked]);

  // Auto-sync active question changes in single-question views (and pin last active source on single -> full toggle)
  const activeQuestionId = activeSources?.questionId;
  useEffect(() => {
    if (activeSources === undefined) {
      if (isOpen && !pinnedSources && lastActiveSourcesRef.current) {
        setPinnedSources(lastActiveSourcesRef.current);
      }
      prevActiveQuestionIdRef.current = undefined;
      return;
    }
    lastActiveSourcesRef.current = activeSources;
    if (prevActiveQuestionIdRef.current !== activeQuestionId) {
      prevActiveQuestionIdRef.current = activeQuestionId;
      setPinnedSources(null);
      setTargetIndex(0);
      setPageJumpNonce((n) => n + 1);
    }
  }, [activeSources, activeQuestionId, isOpen, pinnedSources]);

  const displayedSources = useMemo<ResolvedQuestionSources | null>(() => {
    if (locked) return null;
    if (pinnedSources) {
      if (activeSources && activeSources.questionId === pinnedSources.questionId) {
        return activeSources;
      }
      return pinnedSources;
    }
    return activeSources ?? null;
  }, [locked, pinnedSources, activeSources]);

  const openForQuestion = useCallback(
    (
      sources: ResolvedQuestionSources,
      preferredRef?: Pick<SourceReference, 'materialId' | 'pdfPage'>,
    ) => {
      if (locked) return;
      if (typeof document !== 'undefined' && !isOpen) {
        returnFocusElRef.current =
          document.activeElement instanceof HTMLElement ? document.activeElement : null;
      }
      const nextIdx = preferredRef
        ? findMatchingTargetIndex(sources.targets, preferredRef, materialsById)
        : 0;
      if (activeSources !== undefined && activeSources?.questionId === sources.questionId) {
        setPinnedSources(null);
      } else {
        setPinnedSources(sources);
      }
      setTargetIndex(nextIdx);
      setIsOpen(true);
      setPageJumpNonce((n) => n + 1);
    },
    [locked, isOpen, activeSources, materialsById],
  );

  const close = useCallback(() => {
    setIsOpen(false);
    setPinnedSources(null);
    restoreFocus();
  }, [restoreFocus]);

  const toggleForQuestion = useCallback(
    (sources: ResolvedQuestionSources) => {
      if (locked) return;
      if (isOpen && displayedSources?.questionId === sources.questionId) {
        close();
        return;
      }
      openForQuestion(sources);
    },
    [locked, isOpen, displayedSources?.questionId, close, openForQuestion],
  );

  const selectTargetIndex = useCallback(
    (index: number) => {
      const len = displayedSources?.targets.length ?? 0;
      if (len <= 0) return;
      const clamped = Math.min(len - 1, Math.max(0, Math.trunc(index)));
      setTargetIndex(clamped);
      setPageJumpNonce((n) => n + 1);
    },
    [displayedSources?.targets.length],
  );

  const jumpBackToSourcePage = useCallback(() => {
    setPageJumpNonce((n) => n + 1);
  }, []);

  const isQuestionOpen = useCallback(
    (questionId: string) => Boolean(isOpen && !locked && displayedSources?.questionId === questionId),
    [isOpen, locked, displayedSources?.questionId],
  );

  return {
    isOpen: isOpen && !locked,
    locked,
    displayedSources,
    targetIndex,
    pageJumpNonce,
    openForQuestion,
    toggleForQuestion,
    close,
    selectTargetIndex,
    jumpBackToSourcePage,
    isQuestionOpen,
  };
}

export interface SourceViewerSplitLayoutProps {
  subjectId: SubjectId;
  controller: SourceViewerController;
  /** Pass `true` when opening a source before grading/reveal so embedded-answer notice displays. */
  showPreCheckAnswerNotice?: boolean;
  className?: string;
  children: ReactNode;
}

/**
 * Responsive split-view / fullscreen-overlay wrapper for `InlineSourceViewer`.
 * Always keeps `children` in the identical React tree slot across closed, split,
 * and mobile overlay states so answers, drafts, hints, notes, and scroll stay intact.
 */
export function SourceViewerSplitLayout({
  subjectId,
  controller,
  showPreCheckAnswerNotice = false,
  className,
  children,
}: SourceViewerSplitLayoutProps) {
  const shellRef = useRef<HTMLDivElement | null>(null);
  const paneRef = useRef<HTMLElement | null>(null);
  const dragCleanupRef = useRef<(() => void) | null>(null);

  const [viewportWidth, setViewportWidth] = useState<number>(() =>
    typeof window !== 'undefined' ? window.innerWidth : 1280,
  );
  const [containerWidth, setContainerWidth] = useState<number>(() =>
    typeof window !== 'undefined' ? Math.max(0, window.innerWidth - 224) : 1040,
  );

  const bucket = getViewportSplitBucket(viewportWidth);
  const [leftPercent, setLeftPercent] = useState<number>(() =>
    readStoredSplitLeftPercent(bucket, containerWidth),
  );
  const [dragging, setDragging] = useState(false);

  // Measure available wrapper width & track viewport changes (including mobile rotation)
  useEffect(() => {
    const syncViewport = () => {
      setViewportWidth(window.innerWidth);
    };
    syncViewport();
    window.addEventListener('resize', syncViewport);
    window.addEventListener('orientationchange', syncViewport);
    return () => {
      window.removeEventListener('resize', syncViewport);
      window.removeEventListener('orientationchange', syncViewport);
    };
  }, []);

  useEffect(() => {
    const el = shellRef.current;
    if (!el) return;
    const measure = () => {
      const next = el.getBoundingClientRect().width;
      if (next > 0) {
        setContainerWidth((prev) => (Math.abs(prev - next) >= 1 ? next : prev));
      }
    };
    measure();
    if (typeof ResizeObserver === 'function') {
      const ro = new ResizeObserver(measure);
      ro.observe(el);
      return () => ro.disconnect();
    }
    window.addEventListener('resize', measure);
    return () => window.removeEventListener('resize', measure);
  }, []);

  // Load bucket ratio when switching between laptop compact & desktop wide buckets
  useEffect(() => {
    setLeftPercent(readStoredSplitLeftPercent(bucket, containerWidth));
    // Re-clamp separately below without clobbering mid-drag value from storage
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [bucket]);

  // Clean up any active pointer drag listeners/body styles on unmount
  useEffect(() => {
    return () => {
      dragCleanupRef.current?.();
      dragCleanupRef.current = null;
    };
  }, []);

  const effectiveOpen = controller.isOpen && !controller.locked;
  const isSplit = effectiveOpen && canUseSplitLayout(containerWidth, viewportWidth);
  const isOverlay = effectiveOpen && !isSplit;

  const bounds = useMemo(() => getSplitPercentBounds(containerWidth), [containerWidth]);
  const clampedLeftPercent = useMemo(
    () => clampSplitLeftPercent(leftPercent, containerWidth),
    [leftPercent, containerWidth],
  );

  const applyPercent = useCallback(
    (rawPercent: number) => {
      const next = clampSplitLeftPercent(rawPercent, containerWidth);
      setLeftPercent(next);
      writeStoredSplitLeftPercent(bucket, next);
    },
    [containerWidth, bucket],
  );

  const resetPercent = useCallback(() => {
    const fallback = clampSplitLeftPercent(getDefaultSplitLeftPercent(bucket), containerWidth);
    setLeftPercent(fallback);
    resetStoredSplitLeftPercent(bucket);
  }, [bucket, containerWidth]);

  const handleSeparatorPointerDown = useCallback(
    (e: ReactPointerEvent<HTMLButtonElement>) => {
      if (e.button !== 0) return;
      const shell = shellRef.current;
      if (!shell) return;
      e.preventDefault();
      e.currentTarget.setPointerCapture?.(e.pointerId);

      dragCleanupRef.current?.();
      setDragging(true);
      const prevUserSelect = document.body.style.userSelect;
      const prevCursor = document.body.style.cursor;
      document.body.style.userSelect = 'none';
      document.body.style.cursor = 'col-resize';

      const onMove = (moveEvent: PointerEvent) => {
        const rect = shell.getBoundingClientRect();
        const usable = rect.width - SPLIT_HANDLE_PX;
        if (usable <= 0) return;
        const pct = ((moveEvent.clientX - rect.left) / usable) * 100;
        const next = clampSplitLeftPercent(pct, rect.width);
        setLeftPercent(next);
        writeStoredSplitLeftPercent(bucket, next);
      };

      const cleanup = () => {
        setDragging(false);
        document.body.style.userSelect = prevUserSelect;
        document.body.style.cursor = prevCursor;
        window.removeEventListener('pointermove', onMove);
        window.removeEventListener('pointerup', cleanup);
        window.removeEventListener('pointercancel', cleanup);
        if (dragCleanupRef.current === cleanup) {
          dragCleanupRef.current = null;
        }
      };

      dragCleanupRef.current = cleanup;
      window.addEventListener('pointermove', onMove);
      window.addEventListener('pointerup', cleanup);
      window.addEventListener('pointercancel', cleanup);
    },
    [bucket],
  );

  const handleSeparatorKeyDown = useCallback(
    (e: ReactKeyboardEvent<HTMLButtonElement>) => {
      const step = e.shiftKey ? 5 : 2;
      if (e.key === 'ArrowLeft') {
        e.preventDefault();
        e.stopPropagation();
        applyPercent(clampedLeftPercent - step);
      } else if (e.key === 'ArrowRight') {
        e.preventDefault();
        e.stopPropagation();
        applyPercent(clampedLeftPercent + step);
      } else if (e.key === 'Home') {
        e.preventDefault();
        e.stopPropagation();
        resetPercent();
      }
    },
    [applyPercent, clampedLeftPercent, resetPercent],
  );

  const { close: closeViewer } = controller;

  // Mobile/narrow fullscreen overlay: reference-counted scroll lock + Escape close + focus move
  useEffect(() => {
    if (!isOverlay) return;
    const release = acquireBodyScrollLock();
    paneRef.current?.focus({ preventScroll: true });

    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key !== 'Escape' || e.defaultPrevented) return;
      if (document.fullscreenElement || document.querySelector('.es-pdf--fullscreen-fallback')) {
        return;
      }
      e.preventDefault();
      closeViewer();
    };

    window.addEventListener('keydown', onKeyDown);
    return () => {
      window.removeEventListener('keydown', onKeyDown);
      release();
    };
  }, [isOverlay, closeViewer]);

  // Desktop split Escape closes panel when focus is inside the viewer pane (and not in fullscreen/search)
  const handlePaneKeyDown = useCallback(
    (e: ReactKeyboardEvent<HTMLElement>) => {
      if (!isSplit || e.key !== 'Escape' || e.defaultPrevented) return;
      if (document.fullscreenElement || document.querySelector('.es-pdf--fullscreen-fallback')) {
        return;
      }
      e.preventDefault();
      e.stopPropagation();
      closeViewer();
    },
    [isSplit, closeViewer],
  );

  const shellClasses = [
    'es-sv-shell',
    isSplit ? 'es-sv-shell--split' : '',
    isOverlay ? 'es-sv-shell--overlay' : '',
    className ?? '',
  ]
    .filter(Boolean)
    .join(' ');

  const mainStyle = isSplit
    ? { width: `calc((100% - ${SPLIT_HANDLE_PX}px) * ${clampedLeftPercent / 100})` }
    : undefined;

  return (
    <div ref={shellRef} className={shellClasses} data-source-split={isSplit ? 'open' : isOverlay ? 'overlay' : 'closed'}>
      <div className="es-sv-main" style={mainStyle}>
        {children}
      </div>

      {isSplit && (
        <button
          type="button"
          role="separator"
          aria-orientation="vertical"
          aria-label="Kéo để thay đổi tỷ lệ khung câu hỏi và tài liệu gốc"
          aria-valuemin={Math.round(bounds.min)}
          aria-valuemax={Math.round(bounds.max)}
          aria-valuenow={Math.round(clampedLeftPercent)}
          className={`es-sv-handle no-print ${dragging ? 'es-sv-handle--dragging' : ''}`.trim()}
          onPointerDown={handleSeparatorPointerDown}
          onKeyDown={handleSeparatorKeyDown}
          onDoubleClick={resetPercent}
          title="Kéo, dùng mũi tên Trái/Phải hoặc nhấp đúp để đặt lại tỷ lệ"
        />
      )}

      {effectiveOpen && (
        <aside
          ref={paneRef}
          className={isOverlay ? 'es-sv-overlay no-print' : 'es-sv-pane no-print'}
          role={isOverlay ? 'dialog' : 'complementary'}
          aria-modal={isOverlay ? true : undefined}
          aria-label="Khung đối chiếu tài liệu gốc"
          tabIndex={isOverlay ? -1 : undefined}
          onKeyDown={handlePaneKeyDown}
        >
          <InlineSourceViewer
            subjectId={subjectId}
            sources={controller.displayedSources}
            targetIndex={controller.targetIndex}
            onSelectTargetIndex={controller.selectTargetIndex}
            pageJumpNonce={controller.pageJumpNonce}
            onJumpBackToSourcePage={controller.jumpBackToSourcePage}
            onClose={controller.close}
            isOverlay={isOverlay}
            locked={controller.locked}
            showPreCheckAnswerNotice={showPreCheckAnswerNotice}
          />
        </aside>
      )}
    </div>
  );
}
