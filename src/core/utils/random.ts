const FNV_OFFSET_BASIS_32 = 0x811c9dc5;
const FNV_PRIME_32 = 0x01000193;
const UINT32_RANGE = 4294967296; // 2^32

/**
 * Creates a deterministic Mulberry32 PRNG producing numbers in [0, 1).
 */
export function mulberry32(seed: number): () => number {
  let state = seed >>> 0;
  return () => {
    state = (state + 0x6d2b79f5) | 0;
    let t = Math.imul(state ^ (state >>> 15), 1 | state);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / UINT32_RANGE;
  };
}

/**
 * Hashes an arbitrary string into a deterministic unsigned 32-bit integer seed (FNV-1a).
 */
export function hashStringToSeed(str: string): number {
  let hash = FNV_OFFSET_BASIS_32;
  for (let i = 0; i < str.length; i += 1) {
    hash ^= str.charCodeAt(i);
    hash = Math.imul(hash, FNV_PRIME_32);
  }
  return hash >>> 0;
}

/**
 * Returns a new deterministically shuffled copy of `items` using Fisher-Yates.
 * Never mutates the input array.
 */
export function seededShuffle<T>(items: readonly T[], seed: number): T[] {
  const result = items.slice();
  const nextRandom = mulberry32(seed);
  for (let i = result.length - 1; i > 0; i -= 1) {
    const j = Math.floor(nextRandom() * (i + 1));
    const current = result[i] as T;
    result[i] = result[j] as T;
    result[j] = current;
  }
  return result;
}

/**
 * Deterministically samples up to `count` distinct elements from `items` without mutation.
 */
export function sampleDeterministic<T>(
  items: readonly T[],
  count: number,
  seed: number,
): T[] {
  if (Number.isNaN(count) || count <= 0 || items.length === 0) {
    return [];
  }
  const take = count >= items.length ? items.length : Math.floor(count);
  if (take <= 0) {
    return [];
  }
  return seededShuffle(items, seed).slice(0, take);
}
