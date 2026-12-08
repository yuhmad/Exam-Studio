import { Component, type ErrorInfo, type ReactNode } from 'react';
import { AlertTriangle, RefreshCw } from 'lucide-react';

export interface ErrorBoundaryFallbackProps {
  error: Error;
  reset: () => void;
}

export interface ErrorBoundaryProps {
  children: ReactNode;
  fallback?: ReactNode | ((props: ErrorBoundaryFallbackProps) => ReactNode);
  title?: string;
  description?: string;
  showReload?: boolean;
  onError?: (error: Error, info: ErrorInfo) => void;
  onReset?: () => void;
  /** Automatically resets error boundary when any item in this list changes. */
  resetKeys?: readonly unknown[];
  className?: string;
}

interface ErrorBoundaryState {
  error: Error | null;
}

function areResetKeysEqual(
  prev?: readonly unknown[],
  next?: readonly unknown[],
): boolean {
  if (prev === next) return true;
  if (!prev || !next || prev.length !== next.length) return false;
  for (let i = 0; i < prev.length; i += 1) {
    if (!Object.is(prev[i], next[i])) return false;
  }
  return true;
}

export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  public override state: ErrorBoundaryState = { error: null };

  public static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { error };
  }

  public override componentDidCatch(error: Error, info: ErrorInfo): void {
    this.props.onError?.(error, info);
  }

  public override componentDidUpdate(prevProps: ErrorBoundaryProps): void {
    if (
      this.state.error !== null &&
      !areResetKeysEqual(prevProps.resetKeys, this.props.resetKeys)
    ) {
      this.setState({ error: null });
    }
  }

  private readonly handleReset = (): void => {
    this.setState({ error: null });
    this.props.onReset?.();
  };

  private readonly handleReload = (): void => {
    if (typeof window !== 'undefined') {
      window.location.reload();
    }
  };

  public override render(): ReactNode {
    const { error } = this.state;
    const {
      children,
      fallback,
      title = 'Đã xảy ra lỗi hiển thị',
      description = 'Khu vực này gặp sự cố ngoài dự kiến. Dữ liệu học tập đã lưu trên trình duyệt của bạn không bị ảnh hưởng.',
      showReload = true,
      className,
    } = this.props;

    if (error === null) {
      return children;
    }

    if (typeof fallback === 'function') {
      return fallback({ error, reset: this.handleReset });
    }

    if (fallback !== undefined) {
      return fallback;
    }

    const detailText = error.message || String(error);

    return (
      <div
        role="alert"
        className={['es-error-boundary', className ?? ''].filter(Boolean).join(' ')}
      >
        <div className="es-error-boundary__header">
          <AlertTriangle
            size={20}
            strokeWidth={1.9}
            className="es-error-boundary__icon"
            aria-hidden="true"
          />
          <h2 className="es-error-boundary__title">{title}</h2>
        </div>
        <p className="es-error-boundary__desc">{description}</p>
        <div className="es-error-boundary__actions">
          <button
            type="button"
            className="es-btn es-btn--primary es-btn--md"
            onClick={this.handleReset}
          >
            <RefreshCw size={15} strokeWidth={2} aria-hidden="true" />
            <span>Thử lại</span>
          </button>
          {showReload && (
            <button
              type="button"
              className="es-btn es-btn--secondary es-btn--md"
              onClick={this.handleReload}
            >
              Tải lại trang
            </button>
          )}
        </div>
        {detailText && (
          <details className="es-error-boundary__details">
            <summary>Chi tiết kỹ thuật</summary>
            <pre className="es-error-boundary__pre">
              {error.name ? `${error.name}: ` : ''}
              {detailText}
            </pre>
          </details>
        )}
      </div>
    );
  }
}
