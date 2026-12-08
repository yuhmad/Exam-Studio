export const THEME_STORAGE_KEY = 'exam-studio-theme';
const DARK_MEDIA_QUERY = '(prefers-color-scheme: dark)';

export type ThemePreference = 'light' | 'dark' | 'system';
export type ResolvedTheme = 'light' | 'dark';

function isThemePreference(value: unknown): value is ThemePreference {
  return value === 'light' || value === 'dark' || value === 'system';
}

/**
 * Resolves a theme preference into the concrete `'light' | 'dark'` theme.
 */
export function resolveTheme(pref: ThemePreference): ResolvedTheme {
  if (pref === 'light' || pref === 'dark') {
    return pref;
  }
  try {
    if (
      typeof window !== 'undefined' &&
      typeof window.matchMedia === 'function'
    ) {
      return window.matchMedia(DARK_MEDIA_QUERY).matches ? 'dark' : 'light';
    }
  } catch {
    // Fallback to light theme when matchMedia is unavailable or restricted.
  }
  return 'light';
}

/**
 * Reads the persisted theme preference from localStorage safely.
 * Defaults to `'system'` if unset, invalid, or blocked (e.g. private browsing).
 */
export function readStoredTheme(): ThemePreference {
  try {
    if (typeof window !== 'undefined' && window.localStorage) {
      const raw = window.localStorage.getItem(THEME_STORAGE_KEY);
      if (isThemePreference(raw)) {
        return raw;
      }
    }
  } catch {
    // Ignore storage access errors in restricted/private browsers.
  }
  return 'system';
}

/**
 * Applies the resolved theme to `document.documentElement` (`data-theme` and `colorScheme`)
 * matching the zero-FOUC bootstrap script in `index.html`, and safely persists `pref`.
 */
export function applyTheme(pref: ThemePreference): ResolvedTheme {
  const safePref: ThemePreference = isThemePreference(pref) ? pref : 'system';
  const resolved = resolveTheme(safePref);

  if (typeof document !== 'undefined' && document.documentElement) {
    document.documentElement.dataset.theme = resolved;
    document.documentElement.style.colorScheme = resolved;
  }

  try {
    if (typeof window !== 'undefined' && window.localStorage) {
      window.localStorage.setItem(THEME_STORAGE_KEY, safePref);
    }
  } catch {
    // Ignore storage quota / security errors in private browsers.
  }

  return resolved;
}

/**
 * Subscribes to OS-level `prefers-color-scheme` changes and returns an unsubscribe cleanup function.
 */
export function watchSystemTheme(
  onChange: (resolved: ResolvedTheme) => void,
): () => void {
  if (
    typeof window === 'undefined' ||
    typeof window.matchMedia !== 'function'
  ) {
    return () => {};
  }

  let mql: MediaQueryList;
  try {
    mql = window.matchMedia(DARK_MEDIA_QUERY);
  } catch {
    return () => {};
  }

  const handleChange = (event: MediaQueryListEvent): void => {
    onChange(event.matches ? 'dark' : 'light');
  };

  let active = true;
  if (typeof mql.addEventListener === 'function') {
    mql.addEventListener('change', handleChange);
    return () => {
      if (!active) {
        return;
      }
      active = false;
      mql.removeEventListener('change', handleChange);
    };
  }

  if (typeof mql.addListener === 'function') {
    mql.addListener(handleChange);
    return () => {
      if (!active) {
        return;
      }
      active = false;
      mql.removeListener(handleChange);
    };
  }

  return () => {};
}
