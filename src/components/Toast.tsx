import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react';
import { createPortal } from 'react-dom';
import { AlertTriangle, CircleAlert, CircleCheck, Info, X } from 'lucide-react';

export type ToastTone = 'info' | 'success' | 'warning' | 'error';

export interface ToastAction {
  readonly label: string;
  readonly onClick: () => void;
}

export interface ToastOptions {
  id?: string;
  title: string;
  description?: string;
  tone?: ToastTone;
  /** Auto-dismiss delay in milliseconds; set `0` to keep until manually dismissed. */
  durationMs?: number;
  action?: ToastAction;
}

export interface ToastRecord {
  readonly id: string;
  readonly title: string;
  readonly description?: string;
  readonly tone: ToastTone;
  readonly durationMs: number;
  readonly action?: ToastAction;
}

export interface ToastContextValue {
  toasts: readonly ToastRecord[];
  toast: (options: ToastOptions) => string;
  success: (title: string, description?: string, durationMs?: number) => string;
  error: (title: string, description?: string, durationMs?: number) => string;
  warning: (title: string, description?: string, durationMs?: number) => string;
  info: (title: string, description?: string, durationMs?: number) => string;
  dismiss: (id: string) => void;
  clearAll: () => void;
}

const DEFAULT_DURATION_MS = 4200;
const ERROR_DURATION_MS = 6500;
const MAX_VISIBLE_TOASTS = 4;

let toastCounter = 0;
function nextToastId(): string {
  toastCounter += 1;
  return `es-toast-${Date.now().toString(36)}-${toastCounter}`;
}

const ToastContext = createContext<ToastContextValue | null>(null);

export interface ToastItemProps {
  toast: ToastRecord;
  onDismiss: (id: string) => void;
}

export function ToastItem({ toast, onDismiss }: ToastItemProps) {
  const [paused, setPaused] = useState(false);
  const remainingRef = useRef<number>(toast.durationMs);
  const startedAtRef = useRef<number>(0);

  useEffect(() => {
    remainingRef.current = toast.durationMs;
  }, [toast.id, toast.durationMs]);

  useEffect(() => {
    if (toast.durationMs <= 0 || paused) return;
    const wait = Math.max(0, remainingRef.current);
    startedAtRef.current = Date.now();
    const timer = window.setTimeout(() => {
      onDismiss(toast.id);
    }, wait);

    return () => {
      window.clearTimeout(timer);
      const elapsed = Date.now() - startedAtRef.current;
      remainingRef.current = Math.max(250, remainingRef.current - elapsed);
    };
  }, [toast.id, toast.durationMs, paused, onDismiss]);

  const isAssertive = toast.tone === 'error' || toast.tone === 'warning';
  const Icon =
    toast.tone === 'success'
      ? CircleCheck
      : toast.tone === 'error'
        ? AlertTriangle
        : toast.tone === 'warning'
          ? CircleAlert
          : Info;

  return (
    <div
      role={isAssertive ? 'alert' : 'status'}
      aria-live={isAssertive ? 'assertive' : 'polite'}
      aria-atomic="true"
      className={`es-toast es-toast--${toast.tone}`}
      onMouseEnter={() => setPaused(true)}
      onMouseLeave={() => setPaused(false)}
      onFocus={() => setPaused(true)}
      onBlur={() => setPaused(false)}
    >
      <span className="es-toast__icon" aria-hidden="true">
        <Icon size={17} strokeWidth={2} />
      </span>
      <div className="es-toast__content">
        <div className="es-toast__title">{toast.title}</div>
        {toast.description && (
          <div className="es-toast__desc">{toast.description}</div>
        )}
        {toast.action && (
          <button
            type="button"
            className="es-toast__action"
            onClick={() => {
              toast.action?.onClick();
              onDismiss(toast.id);
            }}
          >
            {toast.action.label}
          </button>
        )}
      </div>
      <button
        type="button"
        className="es-btn es-btn--ghost es-btn--sm es-btn--icon es-toast__close"
        onClick={() => onDismiss(toast.id)}
        aria-label="Đóng thông báo"
        title="Đóng"
      >
        <X size={14} strokeWidth={2} aria-hidden="true" />
      </button>
    </div>
  );
}

export interface ToastViewportProps {
  toasts: readonly ToastRecord[];
  onDismiss: (id: string) => void;
  className?: string;
}

export function ToastViewport({ toasts, onDismiss, className }: ToastViewportProps) {
  if (toasts.length === 0 || typeof document === 'undefined') {
    return null;
  }

  return createPortal(
    <div
      className={['es-toast-viewport', className ?? ''].filter(Boolean).join(' ')}
      aria-label="Thông báo hệ thống"
    >
      {toasts.map((item) => (
        <ToastItem key={item.id} toast={item} onDismiss={onDismiss} />
      ))}
    </div>,
    document.body,
  );
}

export interface ToastProviderProps {
  children: ReactNode;
  maxVisible?: number;
}

export function ToastProvider({
  children,
  maxVisible = MAX_VISIBLE_TOASTS,
}: ToastProviderProps) {
  const [toasts, setToasts] = useState<ToastRecord[]>([]);

  const dismiss = useCallback((id: string) => {
    setToasts((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const clearAll = useCallback(() => {
    setToasts([]);
  }, []);

  const toast = useCallback(
    (options: ToastOptions): string => {
      const id = options.id ?? nextToastId();
      const tone = options.tone ?? 'info';
      const defaultDuration = tone === 'error' ? ERROR_DURATION_MS : DEFAULT_DURATION_MS;
      const record: ToastRecord = {
        id,
        title: options.title,
        description: options.description,
        tone,
        durationMs: options.durationMs ?? defaultDuration,
        action: options.action,
      };
      setToasts((prev) => {
        const withoutDup = prev.filter((item) => item.id !== id);
        return [...withoutDup, record].slice(-Math.max(1, maxVisible));
      });
      return id;
    },
    [maxVisible],
  );

  const success = useCallback(
    (title: string, description?: string, durationMs?: number) =>
      toast({ title, description, durationMs, tone: 'success' }),
    [toast],
  );

  const error = useCallback(
    (title: string, description?: string, durationMs?: number) =>
      toast({ title, description, durationMs, tone: 'error' }),
    [toast],
  );

  const warning = useCallback(
    (title: string, description?: string, durationMs?: number) =>
      toast({ title, description, durationMs, tone: 'warning' }),
    [toast],
  );

  const info = useCallback(
    (title: string, description?: string, durationMs?: number) =>
      toast({ title, description, durationMs, tone: 'info' }),
    [toast],
  );

  const value = useMemo<ToastContextValue>(
    () => ({ toasts, toast, success, error, warning, info, dismiss, clearAll }),
    [toasts, toast, success, error, warning, info, dismiss, clearAll],
  );

  return (
    <ToastContext.Provider value={value}>
      {children}
      <ToastViewport toasts={toasts} onDismiss={dismiss} />
    </ToastContext.Provider>
  );
}

// eslint-disable-next-line react-refresh/only-export-components
export function useToast(): ToastContextValue {
  const ctx = useContext(ToastContext);
  if (!ctx) {
    throw new Error('useToast phải được dùng bên trong <ToastProvider>.');
  }
  return ctx;
}
