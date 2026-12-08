import { stripVietnameseDiacritics } from './vietnamese';

/**
 * Deterministic lowercase ASCII ID pattern defined in AGENTS.md Section 4.
 */
export const STABLE_ID_REGEX = /^[a-z0-9][a-z0-9-]*$/;

const NON_ALNUM_RUN_REGEX = /[^a-z0-9]+/g;
const EDGE_HYPHENS_REGEX = /^-+|-+$/g;

let fallbackCounter = 0;

/**
 * Validates whether `id` complies with `STABLE_ID_REGEX`.
 */
export function isValidStableId(id: string): boolean {
  return STABLE_ID_REGEX.test(id);
}

/**
 * Converts arbitrary Unicode/Vietnamese text into a lowercase ASCII hyphenated slug.
 */
export function slugifyAscii(text: string): string {
  return stripVietnameseDiacritics(text)
    .toLowerCase()
    .replace(NON_ALNUM_RUN_REGEX, '-')
    .replace(EDGE_HYPHENS_REGEX, '');
}

/**
 * Generates a collision-resistant local runtime ID (for exam attempts, sessions,
 * or temporary drafts) matching `STABLE_ID_REGEX`. Prefers `crypto.randomUUID()`.
 */
export function createRuntimeId(prefix: string): string {
  const safePrefix = slugifyAscii(prefix) || 'id';
  const cryptoApi = globalThis.crypto;

  if (cryptoApi !== undefined && typeof cryptoApi.randomUUID === 'function') {
    return `${safePrefix}-${cryptoApi.randomUUID().toLowerCase()}`;
  }

  if (
    cryptoApi !== undefined &&
    typeof cryptoApi.getRandomValues === 'function'
  ) {
    const bytes = new Uint8Array(12);
    cryptoApi.getRandomValues(bytes);
    const hex = Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('');
    return `${safePrefix}-${hex}`;
  }

  fallbackCounter = (fallbackCounter + 1) % 0x100000;
  const timestampPart = Date.now().toString(36);
  const counterPart = fallbackCounter.toString(36);
  const randomPart = Math.random().toString(36).slice(2, 10) || '0';
  return `${safePrefix}-${timestampPart}-${counterPart}-${randomPart}`;
}
