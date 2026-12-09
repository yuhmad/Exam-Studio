import { DEVICE_ID_REGEX, normalizeDeviceShort } from '@shared/sync-contract';
import type { StorageNamespace } from './syncTypes';

export const DEVICE_ID_STORAGE_KEY = 'exam-studio:device-id' as const;
export const ACTIVE_NAMESPACE_STORAGE_KEY = 'exam-studio:active-namespace' as const;
export const MIGRATION_DECISION_STORAGE_PREFIX = 'exam-studio:guest-migration:' as const;

const GUEST_DB_NAME = 'exam_studio_v1' as const;
const ACCOUNT_DB_PREFIX = 'exam_studio_acct_' as const;
const ACCOUNT_NAMESPACE_REGEX = /^acct:([0-9a-f]{24})$/;
const USER_HASH_REGEX = /^[0-9a-f]{24}$/;

let memoryDeviceId: string | null = null;
const utf8Encoder = new TextEncoder();

// FIPS 180-4 SHA-256 initial hash values and round constants
const SHA256_H0 = new Uint32Array([
  0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
  0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19,
]);

const SHA256_K = new Uint32Array([
  0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
  0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
  0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
  0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
  0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
  0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
  0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
  0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
]);

function rotr(value: number, bits: number): number {
  return (value >>> bits) | (value << (32 - bits));
}

function bytesToHex(bytes: Uint8Array): string {
  let out = '';
  for (let i = 0; i < bytes.length; i += 1) {
    out += (bytes[i] ?? 0).toString(16).padStart(2, '0');
  }
  return out;
}

/**
 * Pure-JS synchronous SHA-256 returning 64 lowercase hex characters.
 * Used as a fallback when `crypto.subtle` is absent and inside IndexedDB
 * readwrite transactions where awaiting non-IDB microtasks is unsafe.
 */
export function sha256HexSync(input: string): string {
  const data = utf8Encoder.encode(input);
  const bitLen = data.byteLength * 8;
  const paddedLen = Math.ceil((data.byteLength + 9) / 64) * 64;
  const padded = new Uint8Array(paddedLen);
  padded.set(data);
  padded[data.byteLength] = 0x80;

  const view = new DataView(padded.buffer);
  const highBits = Math.floor(bitLen / 0x1_0000_0000);
  const lowBits = bitLen >>> 0;
  view.setUint32(paddedLen - 8, highBits, false);
  view.setUint32(paddedLen - 4, lowBits, false);

  let h0 = SHA256_H0[0]!;
  let h1 = SHA256_H0[1]!;
  let h2 = SHA256_H0[2]!;
  let h3 = SHA256_H0[3]!;
  let h4 = SHA256_H0[4]!;
  let h5 = SHA256_H0[5]!;
  let h6 = SHA256_H0[6]!;
  let h7 = SHA256_H0[7]!;

  const w = new Uint32Array(64);

  for (let offset = 0; offset < paddedLen; offset += 64) {
    for (let i = 0; i < 16; i += 1) {
      w[i] = view.getUint32(offset + i * 4, false);
    }
    for (let i = 16; i < 64; i += 1) {
      const w15 = w[i - 15]!;
      const w2 = w[i - 2]!;
      const s0 = rotr(w15, 7) ^ rotr(w15, 18) ^ (w15 >>> 3);
      const s1 = rotr(w2, 17) ^ rotr(w2, 19) ^ (w2 >>> 10);
      w[i] = (w[i - 16]! + s0 + w[i - 7]! + s1) >>> 0;
    }

    let a = h0;
    let b = h1;
    let c = h2;
    let d = h3;
    let e = h4;
    let f = h5;
    let g = h6;
    let h = h7;

    for (let i = 0; i < 64; i += 1) {
      const s1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
      const ch = (e & f) ^ (~e & g);
      const temp1 = (h + s1 + ch + SHA256_K[i]! + w[i]!) >>> 0;
      const s0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
      const maj = (a & b) ^ (a & c) ^ (b & c);
      const temp2 = (s0 + maj) >>> 0;

      h = g;
      g = f;
      f = e;
      e = (d + temp1) >>> 0;
      d = c;
      c = b;
      b = a;
      a = (temp1 + temp2) >>> 0;
    }

    h0 = (h0 + a) >>> 0;
    h1 = (h1 + b) >>> 0;
    h2 = (h2 + c) >>> 0;
    h3 = (h3 + d) >>> 0;
    h4 = (h4 + e) >>> 0;
    h5 = (h5 + f) >>> 0;
    h6 = (h6 + g) >>> 0;
    h7 = (h7 + h) >>> 0;
  }

  return [h0, h1, h2, h3, h4, h5, h6, h7]
    .map((word) => word.toString(16).padStart(8, '0'))
    .join('');
}

/**
 * Computes lowercase hex SHA-256 using Web Crypto when available, falling back
 * transparently to the pure-JS implementation in jsdom or non-secure contexts.
 */
export async function sha256HexBrowser(input: string): Promise<string> {
  const subtle = globalThis.crypto?.subtle;
  if (subtle && typeof subtle.digest === 'function') {
    try {
      const bytes = utf8Encoder.encode(input);
      const digest = await subtle.digest('SHA-256', bytes);
      return bytesToHex(new Uint8Array(digest));
    } catch {
      // Fall through to pure-JS implementation in restricted environments
    }
  }
  return sha256HexSync(input);
}

/**
 * Generates a lowercase RFC-4122 v4 UUID suitable for sync entity & idempotency keys.
 */
export function randomUuidLower(): string {
  const cryptoObj = globalThis.crypto;
  if (cryptoObj && typeof cryptoObj.randomUUID === 'function') {
    return cryptoObj.randomUUID().toLowerCase();
  }
  const bytes = new Uint8Array(16);
  if (cryptoObj && typeof cryptoObj.getRandomValues === 'function') {
    cryptoObj.getRandomValues(bytes);
  } else {
    for (let i = 0; i < 16; i += 1) {
      bytes[i] = Math.floor(Math.random() * 256);
    }
  }
  bytes[6] = ((bytes[6] ?? 0) & 0x0f) | 0x40;
  bytes[8] = ((bytes[8] ?? 0) & 0x3f) | 0x80;
  const hex = bytesToHex(bytes);
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

function getSafeLocalStorage(): Storage | null {
  try {
    if (typeof window !== 'undefined' && window.localStorage) {
      return window.localStorage;
    }
  } catch {
    return null;
  }
  return null;
}

/**
 * Returns the persistent random device identifier matching `DEVICE_ID_REGEX`,
 * falling back safely to an in-memory identifier if `localStorage` is blocked.
 */
export function getOrCreateDeviceId(): string {
  const storage = getSafeLocalStorage();
  if (storage) {
    try {
      const existing = storage.getItem(DEVICE_ID_STORAGE_KEY);
      if (existing && DEVICE_ID_REGEX.test(existing)) {
        memoryDeviceId = existing;
        return existing;
      }
    } catch {
      // Ignore restricted localStorage read errors
    }
  }

  if (memoryDeviceId && DEVICE_ID_REGEX.test(memoryDeviceId)) {
    return memoryDeviceId;
  }

  const created = `dev-${randomUuidLower().replace(/-/g, '').slice(0, 24)}`;
  memoryDeviceId = created;
  if (storage) {
    try {
      storage.setItem(DEVICE_ID_STORAGE_KEY, created);
    } catch {
      // Ignore quota / private browsing localStorage write errors
    }
  }
  return created;
}

export function getDeviceShort8(): string {
  return normalizeDeviceShort(getOrCreateDeviceId());
}

/**
 * Returns 24 lowercase hex characters of `SHA-256('es-user:' + userId)`.
 * Keeps raw account IDs and emails out of IndexedDB database names and hints.
 */
export async function hashUserIdPrefix(userId: string): Promise<string> {
  const digest = await sha256HexBrowser(`es-user:${userId}`);
  return digest.slice(0, 24);
}

export async function getAccountNamespace(userId: string): Promise<StorageNamespace> {
  const prefix = await hashUserIdPrefix(userId);
  return `acct:${prefix}`;
}

export function getAccountDbNameFromNamespace(namespace: StorageNamespace): string {
  if (namespace === 'guest') {
    return GUEST_DB_NAME;
  }
  const match = ACCOUNT_NAMESPACE_REGEX.exec(namespace);
  if (!match || !match[1]) {
    throw new Error(`Invalid storage namespace format: "${namespace}"`);
  }
  return `${ACCOUNT_DB_PREFIX}${match[1]}`;
}

export function readStoredNamespaceHint(): StorageNamespace {
  const storage = getSafeLocalStorage();
  if (!storage) return 'guest';
  try {
    const raw = storage.getItem(ACTIVE_NAMESPACE_STORAGE_KEY);
    if (raw === 'guest') return 'guest';
    if (raw && ACCOUNT_NAMESPACE_REGEX.test(raw)) {
      return raw as StorageNamespace;
    }
  } catch {
    // Ignore restricted localStorage errors
  }
  return 'guest';
}

export function writeStoredNamespaceHint(ns: StorageNamespace): void {
  if (ns !== 'guest' && !ACCOUNT_NAMESPACE_REGEX.test(ns)) {
    throw new Error(`Refusing to persist invalid storage namespace hint: "${ns}"`);
  }
  const storage = getSafeLocalStorage();
  if (!storage) return;
  try {
    storage.setItem(ACTIVE_NAMESPACE_STORAGE_KEY, ns);
  } catch {
    // Ignore restricted localStorage errors
  }
}

export interface GuestMigrationDecisionRecord {
  digest: string;
  decision: 'merge' | 'keep_separate';
  decidedAt: number;
}

function migrationDecisionKey(userIdHash: string): string {
  if (!USER_HASH_REGEX.test(userIdHash)) {
    throw new Error(`Invalid userIdHash for migration decision: "${userIdHash}"`);
  }
  return `${MIGRATION_DECISION_STORAGE_PREFIX}${userIdHash}`;
}

export function readGuestMigrationDecision(
  userIdHash: string,
): GuestMigrationDecisionRecord | null {
  const storage = getSafeLocalStorage();
  if (!storage || !USER_HASH_REGEX.test(userIdHash)) return null;
  try {
    const raw = storage.getItem(migrationDecisionKey(userIdHash));
    if (!raw) return null;
    const parsed: unknown = JSON.parse(raw);
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) return null;
    const candidate = parsed as Record<string, unknown>;
    if (
      typeof candidate.digest === 'string' &&
      (candidate.decision === 'merge' || candidate.decision === 'keep_separate') &&
      typeof candidate.decidedAt === 'number' &&
      Number.isFinite(candidate.decidedAt)
    ) {
      return {
        digest: candidate.digest,
        decision: candidate.decision,
        decidedAt: candidate.decidedAt,
      };
    }
  } catch {
    // Ignore malformed JSON or storage errors
  }
  return null;
}

export function writeGuestMigrationDecision(
  userIdHash: string,
  record: GuestMigrationDecisionRecord,
): void {
  const storage = getSafeLocalStorage();
  if (!storage) return;
  try {
    storage.setItem(migrationDecisionKey(userIdHash), JSON.stringify(record));
  } catch {
    // Ignore storage write errors
  }
}

export function clearGuestMigrationDecision(userIdHash: string): void {
  const storage = getSafeLocalStorage();
  if (!storage || !USER_HASH_REGEX.test(userIdHash)) return;
  try {
    storage.removeItem(migrationDecisionKey(userIdHash));
  } catch {
    // Ignore storage removal errors
  }
}
