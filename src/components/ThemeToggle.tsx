import { useCallback, useEffect, useState } from 'react';
import { Monitor, Moon, Sun } from 'lucide-react';
import type { ThemePreference } from '@/core/types';

const THEME_STORAGE_KEY = 'exam-studio-theme';

function getSystemTheme(): 'light' | 'dark' {
  if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') {
    return 'light';
  }
  return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
}

function resolveThemePreference(pref: ThemePreference): 'light' | 'dark' {
  return pref === 'system' ? getSystemTheme() : pref;
}

function readStoredThemePreference(): ThemePreference {
  if (typeof window === 'undefined') return 'system';
  try {
    const raw = window.localStorage.getItem(THEME_STORAGE_KEY);
    if (raw === 'light' || raw === 'dark' || raw === 'system') {
      return raw;
    }
  } catch {
    // Ignore storage read failures in restricted private browsing modes.
  }
  return 'system';
}

function applyThemeToDocument(pref: ThemePreference): 'light' | 'dark' {
  const resolved = resolveThemePreference(pref);
  if (typeof document !== 'undefined') {
    const root = document.documentElement;
    root.setAttribute('data-theme', resolved);
    root.style.colorScheme = resolved;
  }
  if (typeof window !== 'undefined') {
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, pref);
    } catch {
      // Ignore storage write failures in restricted private browsing modes.
    }
  }
  return resolved;
}

const THEME_OPTIONS: ReadonlyArray<{
  readonly value: ThemePreference;
  readonly label: string;
  readonly shortLabel: string;
  readonly toggleLabel: string;
  readonly description: string;
}> = [
  {
    value: 'light',
    label: 'Sáng',
    shortLabel: 'Sáng',
    toggleLabel: 'Giao diện tối',
    description: 'Nền giấy sáng dịu mắt cho ban ngày',
  },
  {
    value: 'dark',
    label: 'Tối',
    shortLabel: 'Tối',
    toggleLabel: 'Giao diện sáng',
    description: 'Nền tối dễ chịu khi học ban đêm',
  },
  {
    value: 'system',
    label: 'Theo hệ thống',
    shortLabel: 'Hệ thống',
    toggleLabel: 'Theo hệ thống',
    description: 'Tự động đồng bộ theo giao diện thiết bị',
  },
];

function ThemeIcon({ pref, size }: { pref: ThemePreference; size: number }) {
  if (pref === 'dark') {
    return <Moon size={size} strokeWidth={1.9} aria-hidden="true" />;
  }
  if (pref === 'light') {
    return <Sun size={size} strokeWidth={1.9} aria-hidden="true" />;
  }
  return <Monitor size={size} strokeWidth={1.9} aria-hidden="true" />;
}

export interface ThemeToggleProps {
  /** Controlled theme preference. Omit to manage `exam-studio-theme` automatically. */
  value?: ThemePreference;
  onChange?: (next: ThemePreference) => void;
  /** 'cycle' renders a single compact button; 'segmented' renders a 3-way radio group. */
  mode?: 'cycle' | 'segmented';
  /** In cycle mode, include 'system' in rotation (default true). */
  includeSystem?: boolean;
  /** Show visible Vietnamese text label next to icon in cycle mode. */
  showLabel?: boolean;
  size?: 'sm' | 'md';
  className?: string;
}

export function ThemeToggle({
  value,
  onChange,
  mode = 'cycle',
  includeSystem,
  showLabel = false,
  size = 'md',
  className,
}: ThemeToggleProps) {
  const allowSystem = includeSystem ?? mode === 'segmented';
  const isControlled = value !== undefined;
  const [internalPref, setInternalPref] = useState<ThemePreference>(() =>
    readStoredThemePreference(),
  );
  const currentPref: ThemePreference = isControlled ? value : internalPref;
  const [resolved, setResolved] = useState<'light' | 'dark'>(() =>
    resolveThemePreference(currentPref),
  );

  useEffect(() => {
    setResolved(resolveThemePreference(currentPref));
    if (!isControlled) {
      applyThemeToDocument(currentPref);
    }
  }, [currentPref, isControlled]);

  useEffect(() => {
    if (currentPref !== 'system' || typeof window === 'undefined') return;
    if (typeof window.matchMedia !== 'function') return;

    const mq = window.matchMedia('(prefers-color-scheme: dark)');
    const handleChange = () => {
      const nextResolved = mq.matches ? 'dark' : 'light';
      setResolved(nextResolved);
      if (!isControlled) {
        document.documentElement.setAttribute('data-theme', nextResolved);
        document.documentElement.style.colorScheme = nextResolved;
      }
    };

    mq.addEventListener('change', handleChange);
    return () => mq.removeEventListener('change', handleChange);
  }, [currentPref, isControlled]);

  const selectTheme = useCallback(
    (next: ThemePreference) => {
      if (!isControlled) {
        setInternalPref(next);
        setResolved(applyThemeToDocument(next));
      }
      onChange?.(next);
    },
    [isControlled, onChange],
  );

  const iconSize = size === 'sm' ? 15 : 16;

  if (mode === 'segmented') {
    const options = allowSystem
      ? THEME_OPTIONS
      : THEME_OPTIONS.filter((opt) => opt.value !== 'system');

    return (
      <div
        role="radiogroup"
        aria-label="Chọn giao diện hiển thị"
        className={['es-theme-segmented', `es-theme-segmented--${size}`, className ?? '']
          .filter(Boolean)
          .join(' ')}
      >
        {options.map((opt) => {
          const checked = currentPref === opt.value;
          return (
            <button
              key={opt.value}
              type="button"
              role="radio"
              aria-checked={checked}
              title={opt.description}
              className={[
                'es-theme-segmented__btn',
                checked ? 'es-theme-segmented__btn--active' : '',
              ]
                .filter(Boolean)
                .join(' ')}
              onClick={() => selectTheme(opt.value)}
            >
              <ThemeIcon pref={opt.value} size={iconSize} />
              <span>{opt.shortLabel}</span>
            </button>
          );
        })}
      </div>
    );
  }

  const order: readonly ThemePreference[] = allowSystem
    ? ['light', 'dark', 'system']
    : ['light', 'dark'];
  const effectiveCurrent =
    !allowSystem && currentPref === 'system' ? resolved : currentPref;
  const currentIdx = Math.max(0, order.indexOf(effectiveCurrent));
  const nextPref = order[(currentIdx + 1) % order.length] ?? 'light';

  const currentMeta =
    THEME_OPTIONS.find((opt) => opt.value === effectiveCurrent) ?? THEME_OPTIONS[0]!;
  const nextMeta = THEME_OPTIONS.find((opt) => opt.value === nextPref) ?? THEME_OPTIONS[1]!;

  const resolvedHint =
    effectiveCurrent === 'system'
      ? ` (đang dùng: ${resolved === 'dark' ? 'Tối' : 'Sáng'})`
      : '';
  const ariaLabel = `Giao diện hiện tại: ${currentMeta.label}${resolvedHint}. Nhấn để chuyển sang ${nextMeta.label}.`;
  const iconPref = allowSystem ? effectiveCurrent : nextPref;
  const visibleLabel = allowSystem ? currentMeta.shortLabel : currentMeta.toggleLabel;

  return (
    <button
      type="button"
      className={[
        'es-btn',
        'es-btn--ghost',
        `es-btn--${size}`,
        showLabel ? '' : 'es-btn--icon',
        'es-theme-toggle',
        className ?? '',
      ]
        .filter(Boolean)
        .join(' ')}
      onClick={() => selectTheme(nextPref)}
      aria-label={ariaLabel}
      title={ariaLabel}
      data-theme-pref={effectiveCurrent}
    >
      <ThemeIcon pref={iconPref} size={iconSize} />
      {showLabel && <span className="es-theme-toggle__label">{visibleLabel}</span>}
    </button>
  );
}
