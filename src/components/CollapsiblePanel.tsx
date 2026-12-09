import {
  useCallback,
  useId,
  useState,
  type MouseEvent,
  type ReactNode,
} from 'react';
import { ChevronDown, ChevronUp, RotateCcw, X } from 'lucide-react';

export type CollapsiblePanelMode = 'expanded' | 'collapsed' | 'closed';

export type CollapsiblePanelTone =
  | 'default'
  | 'accent'
  | 'success'
  | 'error'
  | 'warning'
  | 'info'
  | 'conflicting';

export interface CollapsiblePanelProps {
  /** Controlled visibility mode decoupled from stored outcome state (REG-002). */
  mode?: CollapsiblePanelMode;
  /** Initial mode when used uncontrolled. */
  defaultMode?: CollapsiblePanelMode;
  onModeChange?: (next: CollapsiblePanelMode, meta: { byKeyboard: boolean }) => void;
  title: ReactNode;
  subtitle?: ReactNode;
  headingLevel?: 'h2' | 'h3' | 'h4';
  icon?: ReactNode;
  badge?: ReactNode;
  /** Extra controls placed before collapse/close buttons in the header. */
  headerActions?: ReactNode;
  tone?: CollapsiblePanelTone;
  collapsible?: boolean;
  closable?: boolean;
  collapseLabel?: string;
  expandLabel?: string;
  closeLabel?: string;
  /** Renders inner scroll container with `> * { flex-shrink: 0 }` and `overscroll-behavior-y: auto` (REG-001/006). */
  scrollable?: boolean;
  maxBodyHeight?: string;
  id?: string;
  ariaLive?: 'off' | 'polite' | 'assertive';
  className?: string;
  children: ReactNode;
}

export function CollapsiblePanel({
  mode: controlledMode,
  defaultMode = 'expanded',
  onModeChange,
  title,
  subtitle,
  headingLevel = 'h3',
  icon,
  badge,
  headerActions,
  tone = 'default',
  collapsible = true,
  closable = true,
  collapseLabel = 'Thu gọn',
  expandLabel = 'Mở rộng',
  closeLabel = 'Đóng bảng',
  scrollable = false,
  maxBodyHeight,
  id,
  ariaLive = 'off',
  className,
  children,
}: CollapsiblePanelProps) {
  const autoId = useId();
  const baseId = id ?? `es-panel-${autoId}`;
  const headingId = `${baseId}-heading`;
  const contentId = `${baseId}-content`;

  const isControlled = controlledMode !== undefined;
  const [uncontrolledMode, setUncontrolledMode] =
    useState<CollapsiblePanelMode>(defaultMode);
  const mode = isControlled ? controlledMode : uncontrolledMode;

  const commitMode = useCallback(
    (next: CollapsiblePanelMode, byKeyboard: boolean) => {
      if (!isControlled) {
        setUncontrolledMode(next);
      }
      onModeChange?.(next, { byKeyboard });
    },
    [isControlled, onModeChange],
  );

  const handleToggleCollapse = useCallback(
    (e: MouseEvent<HTMLButtonElement>) => {
      const byKeyboard = e.detail === 0;
      commitMode(mode === 'expanded' ? 'collapsed' : 'expanded', byKeyboard);
    },
    [commitMode, mode],
  );

  const handleClose = useCallback(
    (e: MouseEvent<HTMLButtonElement>) => {
      const byKeyboard = e.detail === 0;
      commitMode('closed', byKeyboard);
    },
    [commitMode],
  );

  if (mode === 'closed') {
    return null;
  }

  const isExpanded = mode === 'expanded';
  const toggleText = isExpanded ? collapseLabel : expandLabel;
  const HeadingTag = headingLevel;

  return (
    <section
      id={baseId}
      aria-labelledby={headingId}
      aria-live={ariaLive === 'off' ? undefined : ariaLive}
      data-panel-mode={mode}
      className={[
        'es-collapsible',
        `es-collapsible--${tone}`,
        isExpanded ? 'es-collapsible--expanded' : 'es-collapsible--collapsed',
        className ?? '',
      ]
        .filter(Boolean)
        .join(' ')}
    >
      <header className="es-collapsible__header">
        <div className="es-collapsible__lead">
          {icon && (
            <span className="es-collapsible__icon" aria-hidden="true">
              {icon}
            </span>
          )}
          <div className="es-collapsible__titles">
            <div className="es-collapsible__title-row">
              <HeadingTag id={headingId} className="es-collapsible__title">
                {title}
              </HeadingTag>
              {badge}
            </div>
            {subtitle && <div className="es-collapsible__subtitle">{subtitle}</div>}
          </div>
        </div>

        <div className="es-collapsible__actions">
          {headerActions}
          {collapsible && (
            <button
              type="button"
              className="es-btn es-btn--ghost es-btn--sm es-collapsible__toggle"
              aria-expanded={isExpanded}
              aria-controls={contentId}
              aria-label={toggleText}
              title={toggleText}
              onClick={handleToggleCollapse}
            >
              {isExpanded ? (
                <ChevronUp size={15} strokeWidth={2} aria-hidden="true" />
              ) : (
                <ChevronDown size={15} strokeWidth={2} aria-hidden="true" />
              )}
              <span className="es-collapsible__toggle-label">{toggleText}</span>
            </button>
          )}
          {closable && (
            <button
              type="button"
              className="es-btn es-btn--ghost es-btn--sm es-btn--icon es-collapsible__close"
              aria-label={closeLabel}
              title={closeLabel}
              onClick={handleClose}
            >
              <X size={15} strokeWidth={2} aria-hidden="true" />
            </button>
          )}
        </div>
      </header>

      <div
        id={contentId}
        hidden={!isExpanded}
        className={[
          'es-collapsible__body',
          scrollable ? 'scroll-region es-collapsible__body--scroll' : '',
        ]
          .filter(Boolean)
          .join(' ')}
        style={scrollable && maxBodyHeight ? { maxHeight: maxBodyHeight } : undefined}
      >
        {isExpanded ? children : null}
      </div>
    </section>
  );
}

export interface CollapsiblePanelReopenButtonProps {
  label?: string;
  onReopen: (meta: { byKeyboard: boolean }) => void;
  size?: 'sm' | 'md';
  className?: string;
}

/**
 * Compact toolbar button shown only when a question's stored panel mode is `'closed'` (REG-002).
 */
export function CollapsiblePanelReopenButton({
  label = 'Mở lại kết quả',
  onReopen,
  size = 'sm',
  className,
}: CollapsiblePanelReopenButtonProps) {
  return (
    <button
      type="button"
      className={['es-btn', 'es-btn--secondary', `es-btn--${size}`, className ?? '']
        .filter(Boolean)
        .join(' ')}
      onClick={(e) => onReopen({ byKeyboard: e.detail === 0 })}
    >
      <RotateCcw size={14} strokeWidth={2} aria-hidden="true" />
      <span>{label}</span>
    </button>
  );
}
