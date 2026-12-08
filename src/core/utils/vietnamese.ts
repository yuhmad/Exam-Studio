const COMBINING_DIACRITICS_REGEX = /[\u0300-\u036f]/g;
const WHITESPACE_RUN_REGEX = /\s+/g;

/**
 * Normalizes a Unicode string to NFC (precomposed) form.
 * Essential on macOS APFS where Vietnamese filenames/strings may arrive in NFD.
 */
export function normalizeNfc(input: string): string {
  return input.normalize('NFC');
}

/**
 * Removes Vietnamese diacritics and Latin combining marks while preserving ASCII case.
 * Handles both NFC and NFD inputs as well as `đ`/`Đ` -> `d`/`D`.
 */
export function stripVietnameseDiacritics(input: string): string {
  return input
    .normalize('NFD')
    .replace(COMBINING_DIACRITICS_REGEX, '')
    .replace(/\u0111/g, 'd')
    .replace(/\u0110/g, 'D');
}

/**
 * Normalizes text for diacritic-insensitive, case-insensitive Vietnamese search.
 */
export function normalizeSearchQuery(input: string): string {
  return stripVietnameseDiacritics(input)
    .toLowerCase()
    .trim()
    .replace(WHITESPACE_RUN_REGEX, ' ');
}

/**
 * Splits a search query into normalized non-empty tokens.
 */
export function tokenizeSearchQuery(input: string): string[] {
  const normalized = normalizeSearchQuery(input);
  return normalized.length === 0 ? [] : normalized.split(' ');
}

/**
 * Returns true if `haystack` contains every whitespace-separated token in `query`
 * using diacritic-insensitive, case-insensitive, order-independent AND matching.
 * An empty or whitespace-only query matches any haystack.
 */
export function matchesVietnameseSearch(haystack: string, query: string): boolean {
  const tokens = tokenizeSearchQuery(query);
  if (tokens.length === 0) {
    return true;
  }
  const normalizedHaystack = normalizeSearchQuery(haystack);
  return tokens.every((token) => normalizedHaystack.includes(token));
}
