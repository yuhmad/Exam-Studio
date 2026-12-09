import { FileText } from 'lucide-react';
import type { SourceTriggerLabel } from '@/core/engine/sourceViewer';
import './sourceViewer.css';

export interface SourceTriggerButtonProps {
  /** Exact Vietnamese label returned by `resolveQuestionSources()`. When `null`/`undefined`, renders nothing. */
  label: SourceTriggerLabel | null | undefined;
  /** Whether the inline viewer is currently open for this question. */
  active?: boolean;
  /** Optional tooltip conveying document title / page without exposing internal disk paths. */
  title?: string;
  onClick: () => void;
  className?: string;
}

/**
 * Single compact trigger button placed inside a question header/action bar.
 * Carries `data-source-trigger=""` and stays strictly single-line (`nowrap`) so
 * closed-state Practice preserves desktop `y <= 150px` and mobile `y <= 160px`.
 */
export function SourceTriggerButton({
  label,
  active = false,
  title,
  onClick,
  className,
}: SourceTriggerButtonProps) {
  if (!label) return null;

  const classes = ['es-src-trigger', active ? 'is-open' : '', className ?? '']
    .filter(Boolean)
    .join(' ');

  return (
    <button
      type="button"
      data-source-trigger=""
      className={classes}
      aria-expanded={active}
      aria-pressed={active}
      title={title ?? label}
      onClick={onClick}
    >
      <FileText size={13} strokeWidth={2} className="es-src-trigger__icon" aria-hidden="true" />
      <span className="es-src-trigger__label">{label}</span>
    </button>
  );
}
