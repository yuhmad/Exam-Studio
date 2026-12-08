import { SUBJECT_REGISTRY, type SubjectId } from '@/core/types';

export interface SubjectBadgeProps {
  subjectId: SubjectId;
  /** 'code' -> IT3190, 'short' -> IT3190 · ML & DM, 'full' -> IT3190 · Nhập môn Học máy... */
  variant?: 'code' | 'short' | 'full';
  size?: 'sm' | 'md';
  showDot?: boolean;
  active?: boolean;
  className?: string;
  title?: string;
}

export function SubjectBadge({
  subjectId,
  variant = 'short',
  size = 'sm',
  showDot = true,
  active = false,
  className,
  title,
}: SubjectBadgeProps) {
  const meta = SUBJECT_REGISTRY[subjectId];
  const tooltip = title ?? `${meta.courseCode} — ${meta.nameVi} (${meta.nameEn})`;

  const classes = [
    'es-subject-badge',
    `es-subject-badge--${subjectId}`,
    `es-subject-badge--${size}`,
    active ? 'es-subject-badge--active' : '',
    className ?? '',
  ]
    .filter(Boolean)
    .join(' ');

  return (
    <span className={classes} title={tooltip} data-subject-badge={subjectId}>
      {showDot && <span className="es-subject-badge__dot" aria-hidden="true" />}
      <span className="es-subject-badge__code">{meta.courseCode}</span>
      {variant === 'short' && (
        <>
          <span className="es-subject-badge__sep" aria-hidden="true">
            ·
          </span>
          <span className="es-subject-badge__name">{meta.shortName}</span>
        </>
      )}
      {variant === 'full' && (
        <>
          <span className="es-subject-badge__sep" aria-hidden="true">
            ·
          </span>
          <span className="es-subject-badge__name">{meta.nameVi}</span>
        </>
      )}
    </span>
  );
}
