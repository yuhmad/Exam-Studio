import type { ReactNode } from 'react';
import { Inbox } from 'lucide-react';

export interface EmptyStateProps {
  icon?: ReactNode;
  title: string;
  description?: ReactNode;
  action?: ReactNode;
  secondaryAction?: ReactNode;
  compact?: boolean;
  className?: string;
}

export function EmptyState({
  icon,
  title,
  description,
  action,
  secondaryAction,
  compact = false,
  className,
}: EmptyStateProps) {
  const classes = ['es-empty-state', compact ? 'es-empty-state--compact' : '', className ?? '']
    .filter(Boolean)
    .join(' ');

  return (
    <div className={classes} role="status" aria-live="polite">
      <div className="es-empty-state__icon" aria-hidden="true">
        {icon ?? <Inbox size={compact ? 22 : 28} strokeWidth={1.6} />}
      </div>
      <h3 className="es-empty-state__title">{title}</h3>
      {description !== undefined && description !== null && (
        <div className="es-empty-state__desc">{description}</div>
      )}
      {(action || secondaryAction) && (
        <div className="es-empty-state__actions">
          {action}
          {secondaryAction}
        </div>
      )}
    </div>
  );
}
