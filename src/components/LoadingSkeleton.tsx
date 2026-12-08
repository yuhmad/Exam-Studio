import type { CSSProperties } from 'react';

export type LoadingSkeletonVariant =
  | 'line'
  | 'heading'
  | 'block'
  | 'card'
  | 'circle'
  | 'question'
  | 'pdf';

export interface LoadingSkeletonProps {
  variant?: LoadingSkeletonVariant;
  lines?: number;
  width?: string | number;
  height?: string | number;
  /** Accessible status text announced to screen readers. */
  label?: string;
  className?: string;
}

function toCssSize(value: string | number | undefined): string | undefined {
  if (value === undefined) return undefined;
  return typeof value === 'number' ? `${value}px` : value;
}

export function LoadingSkeleton({
  variant = 'line',
  lines = 3,
  width,
  height,
  label = 'Đang tải nội dung…',
  className,
}: LoadingSkeletonProps) {
  const inlineStyle: CSSProperties = {};
  const cssW = toCssSize(width);
  const cssH = toCssSize(height);
  if (cssW !== undefined) inlineStyle.width = cssW;
  if (cssH !== undefined) inlineStyle.height = cssH;

  if (variant === 'question') {
    return (
      <div
        className={['es-skeleton-card', className ?? ''].filter(Boolean).join(' ')}
        role="status"
        aria-busy="true"
        aria-label={label}
      >
        <div className="es-skeleton-row">
          <span className="es-skeleton es-skeleton--pill" style={{ width: '92px' }} />
          <span className="es-skeleton es-skeleton--pill" style={{ width: '116px' }} />
        </div>
        <span className="es-skeleton es-skeleton--heading" style={{ width: '82%' }} />
        <span className="es-skeleton es-skeleton--line" style={{ width: '100%' }} />
        <span className="es-skeleton es-skeleton--line" style={{ width: '68%' }} />
        <div className="es-skeleton-options">
          <span className="es-skeleton es-skeleton--option" />
          <span className="es-skeleton es-skeleton--option" />
          <span className="es-skeleton es-skeleton--option" />
          <span className="es-skeleton es-skeleton--option" />
        </div>
        <span className="es-sr-only">{label}</span>
      </div>
    );
  }

  if (variant === 'pdf') {
    return (
      <div
        className={['es-skeleton-pdf', className ?? ''].filter(Boolean).join(' ')}
        role="status"
        aria-busy="true"
        aria-label={label}
      >
        <div className="es-skeleton-pdf__page">
          <span className="es-skeleton es-skeleton--heading" style={{ width: '58%' }} />
          <span className="es-skeleton es-skeleton--line" style={{ width: '94%' }} />
          <span className="es-skeleton es-skeleton--line" style={{ width: '88%' }} />
          <span className="es-skeleton es-skeleton--line" style={{ width: '91%' }} />
          <span className="es-skeleton es-skeleton--block" style={{ height: '140px' }} />
          <span className="es-skeleton es-skeleton--line" style={{ width: '96%' }} />
          <span className="es-skeleton es-skeleton--line" style={{ width: '74%' }} />
        </div>
        <span className="es-sr-only">{label}</span>
      </div>
    );
  }

  if (variant === 'card') {
    const safeLines = Math.max(1, Math.min(8, lines));
    return (
      <div
        className={['es-skeleton-card', className ?? ''].filter(Boolean).join(' ')}
        style={inlineStyle}
        role="status"
        aria-busy="true"
        aria-label={label}
      >
        <span className="es-skeleton es-skeleton--heading" style={{ width: '52%' }} />
        {Array.from({ length: safeLines }).map((_, idx) => (
          <span
            key={idx}
            className="es-skeleton es-skeleton--line"
            style={{ width: idx === safeLines - 1 ? '66%' : '100%' }}
          />
        ))}
        <span className="es-sr-only">{label}</span>
      </div>
    );
  }

  if (variant === 'line' && lines > 1) {
    const safeLines = Math.max(1, Math.min(12, lines));
    return (
      <div
        className={['es-skeleton-stack', className ?? ''].filter(Boolean).join(' ')}
        role="status"
        aria-busy="true"
        aria-label={label}
      >
        {Array.from({ length: safeLines }).map((_, idx) => (
          <span
            key={idx}
            className="es-skeleton es-skeleton--line"
            style={{
              ...inlineStyle,
              width: idx === safeLines - 1 && cssW === undefined ? '72%' : cssW,
            }}
          />
        ))}
        <span className="es-sr-only">{label}</span>
      </div>
    );
  }

  return (
    <span
      className={['es-skeleton', `es-skeleton--${variant}`, className ?? '']
        .filter(Boolean)
        .join(' ')}
      style={inlineStyle}
      role="status"
      aria-busy="true"
      aria-label={label}
    >
      <span className="es-sr-only">{label}</span>
    </span>
  );
}
