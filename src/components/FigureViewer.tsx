import {
  useCallback,
  useEffect,
  useId,
  useRef,
  useState,
  type PointerEvent as ReactPointerEvent,
} from 'react';
import { createPortal } from 'react-dom';
import {
  ImageOff,
  Maximize2,
  Repeat2,
  RotateCcw,
  X,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import type { FigureKind } from '@/core/types';

const MIN_ZOOM = 0.5;
const MAX_ZOOM = 3;
const ZOOM_STEP = 0.25;
const WHEEL_STEP = 0.12;
const KEY_PAN_STEP = 44;

function clampZoom(value: number): number {
  return Math.round(Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, value)) * 100) / 100;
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

const FIGURE_KIND_LABELS: Record<FigureKind, string> = {
  ORIGINAL_CROP: 'Ảnh trích đề gốc',
  UML_DIAGRAM: 'Sơ đồ UML',
  CHART: 'Biểu đồ',
  TABLE_IMAGE: 'Ảnh bảng số liệu',
  ILLUSTRATION: 'Hình minh họa',
};

export interface FigureViewerProps {
  src: string;
  alt: string;
  caption?: string;
  /** Human-readable source reference (e.g. "Đề cuối kỳ 2021.1 · tr. 3"). */
  sourceRef?: string;
  onOpenSource?: () => void;
  /** Displays "Minh họa chuyển thể" badge when figure was redrawn/adapted. */
  isDerivative?: boolean;
  kind?: FigureKind;
  /** Caps inline height: default 360px, compact 220px, option 190px. */
  size?: 'default' | 'compact' | 'option';
  width?: number;
  height?: number;
  loading?: 'lazy' | 'eager';
  className?: string;
}

export function FigureViewer({
  src,
  alt,
  caption,
  sourceRef,
  onOpenSource,
  isDerivative = false,
  kind,
  size = 'default',
  width,
  height,
  loading = 'lazy',
  className,
}: FigureViewerProps) {
  const [lightboxOpen, setLightboxOpen] = useState(false);
  const [imgError, setImgError] = useState(false);
  const [intrinsicSize, setIntrinsicSize] = useState<{ w: number; h: number } | null>(null);
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [isDragging, setIsDragging] = useState(false);

  const titleId = useId();
  const stageRef = useRef<HTMLDivElement | null>(null);
  const closeBtnRef = useRef<HTMLButtonElement | null>(null);
  const triggerBtnRef = useRef<HTMLButtonElement | null>(null);
  const prevFocusRef = useRef<HTMLElement | null>(null);
  const dragStartRef = useRef<{
    pointerId: number;
    startX: number;
    startY: number;
    originX: number;
    originY: number;
  } | null>(null);

  useEffect(() => {
    setImgError(false);
  }, [src]);

  const resetView = useCallback(() => {
    setZoom(1);
    setPan({ x: 0, y: 0 });
  }, []);

  const zoomIn = useCallback(() => {
    setZoom((prev) => clampZoom(prev + ZOOM_STEP));
  }, []);

  const zoomOut = useCallback(() => {
    setZoom((prev) => {
      const next = clampZoom(prev - ZOOM_STEP);
      if (next <= 1) setPan({ x: 0, y: 0 });
      return next;
    });
  }, []);

  const openLightbox = useCallback(() => {
    if (imgError) return;
    prevFocusRef.current =
      document.activeElement instanceof HTMLElement ? document.activeElement : null;
    setZoom(1);
    setPan({ x: 0, y: 0 });
    setLightboxOpen(true);
  }, [imgError]);

  const closeLightbox = useCallback(() => {
    setLightboxOpen(false);
    setIsDragging(false);
    dragStartRef.current = null;
  }, []);

  // Scroll lock & focus management (REG-006)
  useEffect(() => {
    if (!lightboxOpen) return;
    const triggerEl = triggerBtnRef.current;
    const releaseLock = acquireBodyScrollLock();
    const rafId = window.requestAnimationFrame(() => {
      closeBtnRef.current?.focus();
    });

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        closeLightbox();
      } else if (e.key === '+' || e.key === '=') {
        e.preventDefault();
        zoomIn();
      } else if (e.key === '-' || e.key === '_') {
        e.preventDefault();
        zoomOut();
      } else if (e.key === '0') {
        e.preventDefault();
        resetView();
      } else if (e.key === 'ArrowLeft') {
        e.preventDefault();
        setPan((p) => ({ x: p.x + KEY_PAN_STEP, y: p.y }));
      } else if (e.key === 'ArrowRight') {
        e.preventDefault();
        setPan((p) => ({ x: p.x - KEY_PAN_STEP, y: p.y }));
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        setPan((p) => ({ x: p.x, y: p.y + KEY_PAN_STEP }));
      } else if (e.key === 'ArrowDown') {
        e.preventDefault();
        setPan((p) => ({ x: p.x, y: p.y - KEY_PAN_STEP }));
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => {
      window.cancelAnimationFrame(rafId);
      window.removeEventListener('keydown', handleKeyDown);
      releaseLock();
      const target = prevFocusRef.current ?? triggerEl;
      if (target && target.isConnected) {
        target.focus();
      }
    };
  }, [lightboxOpen, closeLightbox, zoomIn, zoomOut, resetView]);

  // Non-passive wheel listener for smooth zoom without scrolling the background page
  useEffect(() => {
    if (!lightboxOpen) return;
    const stage = stageRef.current;
    if (!stage) return;

    const handleWheel = (e: WheelEvent) => {
      e.preventDefault();
      const delta = e.deltaY < 0 ? WHEEL_STEP : -WHEEL_STEP;
      setZoom((prev) => {
        const next = clampZoom(prev + delta);
        if (next <= 1) setPan({ x: 0, y: 0 });
        return next;
      });
    };

    stage.addEventListener('wheel', handleWheel, { passive: false });
    return () => stage.removeEventListener('wheel', handleWheel);
  }, [lightboxOpen]);

  const handlePointerDown = (e: ReactPointerEvent<HTMLDivElement>) => {
    if (e.button !== 0) return;
    const target = e.currentTarget;
    target.setPointerCapture(e.pointerId);
    dragStartRef.current = {
      pointerId: e.pointerId,
      startX: e.clientX,
      startY: e.clientY,
      originX: pan.x,
      originY: pan.y,
    };
    setIsDragging(true);
  };

  const handlePointerMove = (e: ReactPointerEvent<HTMLDivElement>) => {
    const drag = dragStartRef.current;
    if (!drag || drag.pointerId !== e.pointerId) return;
    const dx = e.clientX - drag.startX;
    const dy = e.clientY - drag.startY;
    setPan({ x: drag.originX + dx, y: drag.originY + dy });
  };

  const handlePointerUp = (e: ReactPointerEvent<HTMLDivElement>) => {
    const drag = dragStartRef.current;
    if (!drag || drag.pointerId !== e.pointerId) return;
    if (e.currentTarget.hasPointerCapture(e.pointerId)) {
      e.currentTarget.releasePointerCapture(e.pointerId);
    }
    dragStartRef.current = null;
    setIsDragging(false);
  };

  const handleDoubleClick = () => {
    if (zoom > 1.05) {
      resetView();
    } else {
      setZoom(2);
    }
  };

  const zoomPercent = Math.round(zoom * 100);
  const kindLabel = kind ? FIGURE_KIND_LABELS[kind] : undefined;

  return (
    <>
      <figure
        className={['es-figure', `es-figure--${size}`, className ?? '']
          .filter(Boolean)
          .join(' ')}
      >
        {(isDerivative || kindLabel) && size !== 'option' && (
          <div className="es-figure__top">
            {kindLabel && <span className="es-figure__kind">{kindLabel}</span>}
            {isDerivative && (
              <span
                className="es-badge es-badge--sm es-badge--warning"
                title="Hình được vẽ lại hoặc chuyển thể dựa trên tài liệu gốc để tăng độ sắc nét."
              >
                <Repeat2 size={12} strokeWidth={2} aria-hidden="true" />
                <span>Minh họa chuyển thể</span>
              </span>
            )}
          </div>
        )}

        <div className="es-figure__matte">
          {imgError ? (
            <div className="es-figure__error" role="status">
              <ImageOff size={24} strokeWidth={1.6} aria-hidden="true" />
              <span>Không thể tải hình ảnh minh họa</span>
              {alt && <small className="es-figure__error-alt">{alt}</small>}
            </div>
          ) : (
            <>
              <button
                ref={triggerBtnRef}
                type="button"
                className="es-figure__trigger"
                onClick={openLightbox}
                aria-label={`Phóng to hình: ${caption ?? alt}`}
              >
                <img
                  src={src}
                  alt={alt}
                  width={width ?? intrinsicSize?.w ?? (size === 'option' ? 400 : 640)}
                  height={height ?? intrinsicSize?.h ?? (size === 'option' ? 240 : 360)}
                  loading={loading}
                  decoding="async"
                  className="es-figure__img"
                  onLoad={(event) => {
                    const img = event.currentTarget;
                    if (img.naturalWidth > 0 && img.naturalHeight > 0) {
                      setIntrinsicSize({ w: img.naturalWidth, h: img.naturalHeight });
                    }
                  }}
                  onError={() => setImgError(true)}
                />
                <span className="es-figure__zoom-hint" aria-hidden="true">
                  <Maximize2 size={14} strokeWidth={2} />
                  <span>Phóng to</span>
                </span>
              </button>
            </>
          )}
        </div>

        {(caption || sourceRef || (isDerivative && size === 'option')) && (
          <figcaption className="es-figure__caption">
            <div className="es-figure__caption-main">
              {caption && <span className="es-figure__caption-text">{caption}</span>}
              {isDerivative && size === 'option' && (
                <span className="es-badge es-badge--sm es-badge--warning">
                  <Repeat2 size={11} strokeWidth={2} aria-hidden="true" />
                  <span>Minh họa chuyển thể</span>
                </span>
              )}
            </div>
            {sourceRef &&
              (onOpenSource ? (
                <button
                  type="button"
                  className="es-figure__source-btn"
                  onClick={onOpenSource}
                >
                  Nguồn: {sourceRef}
                </button>
              ) : (
                <span className="es-figure__source">Nguồn: {sourceRef}</span>
              ))}
          </figcaption>
        )}
      </figure>

      {lightboxOpen &&
        typeof document !== 'undefined' &&
        createPortal(
          <div
            className="es-lightbox-backdrop"
            role="dialog"
            aria-modal="true"
            aria-labelledby={titleId}
            onClick={(e) => {
              if (e.target === e.currentTarget) closeLightbox();
            }}
          >
            <div className="es-lightbox">
              <div className="es-lightbox__toolbar">
                <div className="es-lightbox__title-group">
                  <span id={titleId} className="es-lightbox__title">
                    {caption ?? alt}
                  </span>
                  {isDerivative && (
                    <span className="es-badge es-badge--sm es-badge--warning">
                      <Repeat2 size={12} strokeWidth={2} aria-hidden="true" />
                      <span>Minh họa chuyển thể</span>
                    </span>
                  )}
                </div>

                <div className="es-lightbox__controls">
                  <button
                    type="button"
                    className="es-btn es-btn--ghost es-btn--sm es-btn--icon"
                    onClick={zoomOut}
                    disabled={zoom <= MIN_ZOOM}
                    aria-label="Thu nhỏ (-)"
                    title="Thu nhỏ (-)"
                  >
                    <ZoomOut size={16} strokeWidth={2} aria-hidden="true" />
                  </button>
                  <span className="es-lightbox__zoom-value" aria-live="polite">
                    {zoomPercent}%
                  </span>
                  <button
                    type="button"
                    className="es-btn es-btn--ghost es-btn--sm es-btn--icon"
                    onClick={zoomIn}
                    disabled={zoom >= MAX_ZOOM}
                    aria-label="Phóng to (+)"
                    title="Phóng to (+)"
                  >
                    <ZoomIn size={16} strokeWidth={2} aria-hidden="true" />
                  </button>
                  <button
                    type="button"
                    className="es-btn es-btn--ghost es-btn--sm"
                    onClick={resetView}
                    aria-label="Đặt lại tỉ lệ 100% (0)"
                    title="Đặt lại tỉ lệ 100% (phím 0)"
                  >
                    <RotateCcw size={15} strokeWidth={2} aria-hidden="true" />
                    <span className="es-hide-xs">Đặt lại</span>
                  </button>
                  <button
                    ref={closeBtnRef}
                    type="button"
                    className="es-btn es-btn--secondary es-btn--sm es-btn--icon"
                    onClick={closeLightbox}
                    aria-label="Đóng cửa sổ xem ảnh (Esc)"
                    title="Đóng (Esc)"
                  >
                    <X size={17} strokeWidth={2} aria-hidden="true" />
                  </button>
                </div>
              </div>

              <div
                ref={stageRef}
                className={[
                  'es-lightbox__stage',
                  isDragging ? 'es-lightbox__stage--dragging' : '',
                ]
                  .filter(Boolean)
                  .join(' ')}
                onPointerDown={handlePointerDown}
                onPointerMove={handlePointerMove}
                onPointerUp={handlePointerUp}
                onPointerCancel={handlePointerUp}
                onDoubleClick={handleDoubleClick}
              >
                <div
                  className="es-lightbox__paper"
                  style={{
                    transform: `translate3d(${pan.x}px, ${pan.y}px, 0) scale(${zoom})`,
                  }}
                >
                  <img
                    src={src}
                    alt={alt}
                    draggable={false}
                    className="es-lightbox__img"
                  />
                </div>
              </div>

              <div className="es-lightbox__footer">
                <span className="es-lightbox__hint">
                  Cuộn chuột hoặc dùng +/- để thu phóng · Kéo ảnh để di chuyển · Nhấp đúp để phóng 200% · Esc để đóng
                </span>
                {sourceRef && <span className="es-lightbox__source">Nguồn: {sourceRef}</span>}
              </div>
            </div>
          </div>,
          document.body,
        )}
    </>
  );
}
