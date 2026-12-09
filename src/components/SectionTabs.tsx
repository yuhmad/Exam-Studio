import type { MouseEvent } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { useApp } from '@/app/AppContext';

export interface SectionTabItem {
  readonly id: string;
  readonly label: string;
  readonly to: string;
  readonly active: boolean;
  readonly count?: number;
  /** Render only on mobile/tablet where sidebar is hidden (e.g. Library link inside Học). */
  readonly mobileOnly?: boolean;
}

export interface SectionTabsProps {
  readonly items: readonly SectionTabItem[];
  readonly ariaLabel: string;
  readonly className?: string;
}

/**
 * Hairline underline section switcher shared by grouped workspace areas
 * (Học kiến thức, Đề & Thi thử, Ôn lại). Preserves deep-link URLs and guarded
 * navigation during active timed exams.
 */
export function SectionTabs({ items, ariaLabel, className }: SectionTabsProps) {
  const navigate = useNavigate();
  const location = useLocation();
  const { requestGuardedNavigation } = useApp();

  const handleClick = (event: MouseEvent<HTMLAnchorElement>, to: string) => {
    if (
      event.defaultPrevented ||
      event.button !== 0 ||
      event.metaKey ||
      event.ctrlKey ||
      event.shiftKey ||
      event.altKey
    ) {
      return;
    }
    event.preventDefault();
    if (`${location.pathname}${location.search}` === to) return;
    requestGuardedNavigation(to, () => navigate(to));
  };

  return (
    <nav
      className={['es-section-tabs no-print', className ?? ''].filter(Boolean).join(' ')}
      aria-label={ariaLabel}
    >
      <ul className="es-section-tabs__list">
        {items.map((item) => (
          <li
            key={item.id}
            className={item.mobileOnly ? 'es-section-tabs__item es-section-tabs__item--mobile-only' : 'es-section-tabs__item'}
          >
            <a
              href={item.to}
              aria-current={item.active ? 'page' : undefined}
              className={`es-section-tabs__link${item.active ? ' is-active' : ''}`}
              onClick={(event) => handleClick(event, item.to)}
            >
              <span>{item.label}</span>
              {typeof item.count === 'number' && item.count > 0 && (
                <span className="es-section-tabs__count" aria-label={`${item.count} mục`}>
                  {item.count}
                </span>
              )}
            </a>
          </li>
        ))}
      </ul>
    </nav>
  );
}
