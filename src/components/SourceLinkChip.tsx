import type { MouseEvent } from 'react';
import { Link, useInRouterContext } from 'react-router-dom';
import { FileText, Lock } from 'lucide-react';
import type { SubjectId } from '@/core/types';
import { stripSubjectPrefix } from '@/core/utils/studentText';

export interface SourceLinkRouteState {
  readonly returnTo?: string;
  readonly returnLabel?: string;
  readonly page?: number;
  readonly questionNumber?: string;
}

export interface SourceLinkChipProps {
  /** Subject owning the source document (used to build default deep-link route). */
  subjectId?: SubjectId;
  materialId: string;
  /** Short human-readable document title (e.g. "Slide Ch.04 SVM", "Đề CK 2021.1"). */
  title: string;
  /** 1-based PDF page number to jump to. */
  page?: number;
  /** Optional printed page label if different from PDF page index. */
  printedPage?: string;
  /** Original question number in the source exam/quiz (e.g. "14" or "Câu 14"). */
  questionNumber?: string;
  section?: string;
  /** Explicit return URL carried via query `?returnTo=` and React Router state. */
  returnTo?: string;
  returnLabel?: string;
  /** Optional in-PDF search keyword passed via `?search=`. */
  search?: string;
  /** Optional explicit route override instead of `/subject/:subjectId/library/:materialId`. */
  to?: string;
  /** Optional click interceptor (e.g. open inline drawer or guard during strict exam). */
  onClick?: (e: MouseEvent<HTMLElement>) => void;
  /** Renders a truthful muted chip when PDF is restricted (`PENDING_OWNER_REVIEW` / `HOLD_PRIVACY`). */
  unavailable?: boolean;
  unavailableReason?: string;
  disabled?: boolean;
  size?: 'sm' | 'md';
  className?: string;
}

function sanitizeInternalReturnTo(raw: string | undefined): string | undefined {
  if (!raw) return undefined;
  const trimmed = raw.trim();
  if (!trimmed.startsWith('/') || trimmed.startsWith('//') || trimmed.includes('\\')) {
    return undefined;
  }
  return trimmed;
}

function buildSourceHref(props: {
  subjectId?: SubjectId;
  materialId: string;
  page?: number;
  search?: string;
  returnTo?: string;
  returnLabel?: string;
  to?: string;
}): string {
  if (props.to) return props.to;

  const basePath = props.subjectId
    ? `/subject/${encodeURIComponent(props.subjectId)}/library/${encodeURIComponent(props.materialId)}`
    : `/library/${encodeURIComponent(props.materialId)}`;

  const params = new URLSearchParams();
  if (props.page !== undefined && props.page >= 1) {
    params.set('page', String(Math.trunc(props.page)));
  }
  const cleanSearch = props.search?.trim();
  if (cleanSearch) {
    params.set('search', cleanSearch);
  }
  const safeReturn = sanitizeInternalReturnTo(props.returnTo);
  if (safeReturn) {
    params.set('returnTo', safeReturn);
  }
  const cleanLabel = props.returnLabel?.trim();
  if (cleanLabel) {
    params.set('returnLabel', cleanLabel.slice(0, 120));
  }
  const qs = params.toString();
  return qs ? `${basePath}?${qs}` : basePath;
}

function formatQuestionNumber(raw: string): string {
  const trimmed = raw.trim();
  if (!trimmed) return '';
  if (/^(câu|q|bài)\b/i.test(trimmed)) return trimmed;
  return `Câu ${trimmed}`;
}

export function SourceLinkChip({
  subjectId,
  materialId,
  title,
  page,
  printedPage,
  questionNumber,
  section,
  returnTo,
  returnLabel,
  search,
  to,
  onClick,
  unavailable = false,
  unavailableReason,
  disabled = false,
  size = 'sm',
  className,
}: SourceLinkChipProps) {
  const inRouter = useInRouterContext();

  const resolvedReturnTo =
    returnTo ??
    (typeof window !== 'undefined'
      ? `${window.location.pathname}${window.location.search}`
      : undefined);

  const sanitizedReturnTo = sanitizeInternalReturnTo(resolvedReturnTo);

  const href = buildSourceHref({
    subjectId,
    materialId,
    page,
    search,
    returnTo: sanitizedReturnTo,
    returnLabel,
    to,
  });

  const displayTitle = stripSubjectPrefix(title, subjectId);
  const qLabel = questionNumber ? formatQuestionNumber(questionNumber) : '';
  const pageLabel = page !== undefined && page >= 1 ? `tr. ${Math.trunc(page)}` : '';
  const printedHint =
    printedPage && pageLabel && printedPage !== String(page)
      ? ` (in: ${printedPage})`
      : !pageLabel && printedPage
        ? `tr. ${printedPage}`
        : '';

  const tooltipParts = [displayTitle];
  if (section) tooltipParts.push(section);
  if (pageLabel || printedHint) tooltipParts.push(`${pageLabel}${printedHint}`.trim());
  if (qLabel) tooltipParts.push(qLabel);
  if (unavailable) {
    tooltipParts.push(
      unavailableReason ?? 'Tệp PDF chưa công khai — nhấn để xem thông tin nguồn',
    );
  } else {
    tooltipParts.push('Mở trong trình xem tài liệu PDF');
  }
  const tooltip = tooltipParts.join(' · ');

  const iconSize = size === 'md' ? 14 : 12;
  const classes = [
    'es-source-chip',
    `es-source-chip--${size}`,
    unavailable ? 'es-source-chip--unavailable' : '',
    disabled ? 'es-source-chip--disabled' : '',
    className ?? '',
  ]
    .filter(Boolean)
    .join(' ');

  const content = (
    <>
      {unavailable ? (
        <Lock size={iconSize} strokeWidth={2} className="es-source-chip__icon" aria-hidden="true" />
      ) : (
        <FileText
          size={iconSize}
          strokeWidth={2}
          className="es-source-chip__icon"
          aria-hidden="true"
        />
      )}
      <span className="es-source-chip__title">{displayTitle}</span>
      {pageLabel && (
        <>
          <span className="es-source-chip__sep" aria-hidden="true">
            ·
          </span>
          <span className="es-source-chip__meta">{pageLabel}</span>
        </>
      )}
      {!pageLabel && printedPage && (
        <>
          <span className="es-source-chip__sep" aria-hidden="true">
            ·
          </span>
          <span className="es-source-chip__meta">tr. {printedPage}</span>
        </>
      )}
      {qLabel && (
        <>
          <span className="es-source-chip__sep" aria-hidden="true">
            ·
          </span>
          <span className="es-source-chip__meta">{qLabel}</span>
        </>
      )}
    </>
  );

  if (disabled) {
    return (
      <span className={classes} title={tooltip} aria-disabled="true">
        {content}
      </span>
    );
  }

  if (onClick && !to && !inRouter) {
    return (
      <button type="button" className={classes} onClick={onClick} title={tooltip}>
        {content}
      </button>
    );
  }

  const routeState: SourceLinkRouteState = {
    returnTo: sanitizedReturnTo,
    returnLabel,
    page,
    questionNumber,
  };

  if (inRouter) {
    return (
      <Link
        to={href}
        state={routeState}
        className={classes}
        title={tooltip}
        onClick={onClick}
      >
        {content}
      </Link>
    );
  }

  return (
    <a href={href} className={classes} title={tooltip} onClick={onClick}>
      {content}
    </a>
  );
}
