import {
  AppEnvSchema,
  SYNC_CUSTOM_HEADER,
  SYNC_CUSTOM_HEADER_VALUE,
  type ApiErrorCode,
  type ApiErrorResponse,
  type AppEnv,
} from '../shared/sync-contract';
import type { Env } from './types';

const UTF8_ENCODER = new TextEncoder();
const UTF8_STRICT_DECODER = new TextDecoder('utf-8', { fatal: true, ignoreBOM: false });

const COOKIE_NAME_RE = /^[!#$%&'*+\-.^_`|~0-9A-Za-z]+$/;
const CONTENT_LENGTH_RE = /^\d+$/;

function hasInvalidCookieValue(value: string): boolean {
  for (let i = 0; i < value.length; i += 1) {
    const code = value.charCodeAt(i);
    if (
      code <= 0x20 ||
      code === 0x22 || // "
      code === 0x2c || // ,
      code === 0x3b || // ;
      code === 0x5c || // \
      code === 0x7f
    ) {
      return true;
    }
  }
  return false;
}

function stripControlChars(value: string): string {
  let out = '';
  for (let i = 0; i < value.length; i += 1) {
    const code = value.charCodeAt(i);
    if (code > 0x1f && code !== 0x7f) {
      out += value[i] ?? '';
    }
  }
  return out;
}

const SAFE_LOG_KEYS = new Set([
  'errorCode',
  'statusCode',
  'userIdHash',
  'subjectId',
  'authConfigured',
  'authError',
]);

const FORBIDDEN_LOG_KEY_SUBSTRINGS = [
  'token',
  'cookie',
  'secret',
  'email',
  'sub',
  'code',
  'verifier',
  'authorization',
  'password',
  'passwd',
  'nonce',
  'credential',
  'payload',
] as const;

const EMAIL_VALUE_RE = /\b[^\s@]+@[^\s@]+\.[^\s@]{2,}\b/;
const JWT_VALUE_RE = /^[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}$/;
const BEARER_VALUE_RE = /^bearer\s+\S+/i;
const GOOGLE_SECRET_PREFIX = `${'GO'}${'CSPX-'}`;
const HEX_32_RE = /\b[0-9a-f]{32}\b/i;

const D1_NON_TRANSIENT_RE =
  /(sqlite_constraint|constraint failed|syntax error|no such table|no such column|datatype mismatch|wrong number of arguments)/i;

const D1_QUOTA_OR_TRANSIENT_RE =
  /(sqlite_full|sqlite_busy|sqlite_locked|sqlite_ioerr|database or disk is full|database is locked|storage (?:limit|quota|capacity)|maximum (?:db |database )?size|maximum size for a database|quota exceeded|daily (?:read|write) limit|row (?:read|write) limit|exceeded[\w\s]{0,32}(?:limit|quota)|too many requests|overloaded|temporarily unavailable|service unavailable|timed out|timeout|network connection lost|cannot start a transaction|reset because the code was updated)/i;

export function parseAppEnv(env: Env): AppEnv {
  const normalized = env.APP_ENV?.trim().toLowerCase();
  const parsed = AppEnvSchema.safeParse(normalized);
  return parsed.success ? parsed.data : 'production';
}

export function isSecureRequest(request: Request): boolean {
  return new URL(request.url).protocol === 'https:';
}

export function isLocalDevOrigin(url: URL): boolean {
  return (
    url.protocol === 'http:' &&
    (url.hostname === '127.0.0.1' || url.hostname === 'localhost')
  );
}

export function getSessionCookieName(request: Request): string {
  return isSecureRequest(request) ? '__Host-es_session' : 'es_session';
}

export function getOauthBindCookieName(request: Request): string {
  return isSecureRequest(request) ? '__Host-es_oauth_bind' : 'es_oauth_bind';
}

export function parseCookies(request: Request): Map<string, string> {
  const cookies = new Map<string, string>();
  const rawHeader = request.headers.get('Cookie');
  if (!rawHeader) {
    return cookies;
  }

  const segments = rawHeader.split(';');
  for (const segment of segments) {
    const eqIndex = segment.indexOf('=');
    if (eqIndex <= 0) {
      continue;
    }
    const name = segment.slice(0, eqIndex).trim();
    if (!name || cookies.has(name)) {
      continue;
    }
    let rawValue = segment.slice(eqIndex + 1).trim();
    if (rawValue.length >= 2 && rawValue.startsWith('"') && rawValue.endsWith('"')) {
      rawValue = rawValue.slice(1, -1);
    }
    try {
      cookies.set(name, decodeURIComponent(rawValue));
    } catch {
      cookies.set(name, rawValue);
    }
  }

  return cookies;
}

export interface SerializeCookieOptions {
  maxAge: number;
  secure: boolean;
  httpOnly?: boolean;
  sameSite?: 'Lax' | 'Strict';
  path?: string;
}

export function serializeCookie(
  name: string,
  value: string,
  opts: SerializeCookieOptions,
): string {
  if (!COOKIE_NAME_RE.test(name)) {
    throw new Error('Invalid cookie name');
  }
  if (hasInvalidCookieValue(value)) {
    throw new Error('Invalid cookie value');
  }

  const path = opts.path ?? '/';
  if (!path.startsWith('/') || /[\r\n;]/.test(path)) {
    throw new Error('Invalid cookie path');
  }

  const clampedMaxAge = Number.isFinite(opts.maxAge) ? Math.max(0, Math.trunc(opts.maxAge)) : 0;
  const parts: string[] = [`${name}=${value}`, `Path=${path}`, `Max-Age=${clampedMaxAge}`];

  if (clampedMaxAge === 0) {
    parts.push('Expires=Thu, 01 Jan 1970 00:00:00 GMT');
  }
  if (opts.httpOnly ?? true) {
    parts.push('HttpOnly');
  }
  if (opts.secure) {
    parts.push('Secure');
  }
  parts.push(`SameSite=${opts.sameSite ?? 'Lax'}`);

  // Intentionally omit `Domain` so host-only cookies (and `__Host-*` prefix rules) hold.
  return parts.join('; ');
}

export function clearCookie(name: string, secure: boolean): string {
  return serializeCookie(name, '', {
    maxAge: 0,
    secure,
    httpOnly: true,
    sameSite: 'Lax',
    path: '/',
  });
}

export function generateRequestId(): string {
  return crypto.randomUUID().replace(/-/g, '').slice(0, 16);
}

export async function sha256Hex(input: string): Promise<string> {
  const bytes = UTF8_ENCODER.encode(input);
  const digest = await crypto.subtle.digest('SHA-256', bytes);
  const view = new Uint8Array(digest);
  let hex = '';
  for (let i = 0; i < view.length; i += 1) {
    const byte = view[i] ?? 0;
    hex += byte.toString(16).padStart(2, '0');
  }
  return hex;
}

export function randomBase64Url(byteLength = 32): string {
  if (!Number.isInteger(byteLength) || byteLength < 1 || byteLength > 1024) {
    throw new RangeError('byteLength must be an integer between 1 and 1024');
  }
  const bytes = new Uint8Array(byteLength);
  crypto.getRandomValues(bytes);

  let binary = '';
  for (let i = 0; i < bytes.length; i += 1) {
    binary += String.fromCharCode(bytes[i] ?? 0);
  }
  return btoa(binary).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/g, '');
}

export function timingSafeEqualStrings(a: string, b: string): boolean {
  const bytesA = UTF8_ENCODER.encode(a);
  const bytesB = UTF8_ENCODER.encode(b);
  const maxLen = Math.max(bytesA.length, bytesB.length);
  let diff = bytesA.length ^ bytesB.length;
  for (let i = 0; i < maxLen; i += 1) {
    diff |= (bytesA[i] ?? 0) ^ (bytesB[i] ?? 0);
  }
  return diff === 0;
}

export function buildApiHeaders(env: Env, extra?: HeadersInit): Headers {
  const headers = new Headers(extra);

  // Strict same-origin API: strip any accidental CORS headers.
  headers.delete('Access-Control-Allow-Origin');
  headers.delete('Access-Control-Allow-Credentials');

  headers.set('Content-Type', 'application/json; charset=utf-8');
  headers.set('Cache-Control', 'no-store, no-cache, must-revalidate, private');
  headers.set('Pragma', 'no-cache');
  headers.set('Vary', 'Cookie');
  headers.set('X-Content-Type-Options', 'nosniff');
  headers.set('Referrer-Policy', 'no-referrer');
  headers.set('X-Frame-Options', 'DENY');
  headers.set('Permissions-Policy', 'camera=(), microphone=(), geolocation=(), payment=()');

  if (parseAppEnv(env) === 'preview') {
    headers.set('X-Robots-Tag', 'noindex, nofollow');
  }

  return headers;
}

export function jsonResponse(
  env: Env,
  body: unknown,
  status = 200,
  extraHeaders?: HeadersInit,
): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: buildApiHeaders(env, extraHeaders),
  });
}

export interface ApiErrorOptions {
  details?: string[];
  retryAfterSeconds?: number;
  minValidRev?: number;
  requestId?: string;
  headers?: HeadersInit;
}

export function apiErrorResponse(
  env: Env,
  status: number,
  code: ApiErrorCode,
  message: string,
  opts?: ApiErrorOptions,
): Response {
  const headers = buildApiHeaders(env, opts?.headers);
  const safeMessage = (message.trim() || 'Đã xảy ra lỗi không xác định.').slice(0, 500);
  const requestId = (opts?.requestId ?? generateRequestId()).slice(0, 64);

  const errorBody: ApiErrorResponse['error'] = {
    code,
    message: safeMessage,
    requestId,
  };

  if (opts?.details && opts.details.length > 0) {
    errorBody.details = opts.details.slice(0, 25).map((item) => item.slice(0, 300));
  }

  if (opts?.retryAfterSeconds !== undefined && Number.isFinite(opts.retryAfterSeconds)) {
    const retryAfter = Math.max(1, Math.ceil(opts.retryAfterSeconds));
    errorBody.retryAfterSeconds = retryAfter;
    headers.set('Retry-After', String(retryAfter));
  }

  if (opts?.minValidRev !== undefined && Number.isFinite(opts.minValidRev)) {
    errorBody.minValidRev = Math.max(0, Math.trunc(opts.minValidRev));
  }

  const payload: ApiErrorResponse = { error: errorBody };
  return new Response(JSON.stringify(payload), { status, headers });
}

export type ReadJsonBodyResult =
  | { ok: true; data: unknown; byteLength: number }
  | { ok: false; status: number; code: ApiErrorCode; message: string };

export async function readJsonBodyWithLimit(
  request: Request,
  maxBytes: number,
): Promise<ReadJsonBodyResult> {
  const safeLimit = Number.isFinite(maxBytes) ? Math.max(0, Math.trunc(maxBytes)) : 0;

  const contentTypeRaw = request.headers.get('Content-Type') ?? '';
  const mediaType = contentTypeRaw.split(';', 1)[0]?.trim().toLowerCase() ?? '';
  if (mediaType !== 'application/json') {
    return {
      ok: false,
      status: 415,
      code: 'INVALID_REQUEST',
      message: 'Yêu cầu phải có header Content-Type là application/json.',
    };
  }

  const contentLengthHeader = request.headers.get('Content-Length')?.trim();
  if (contentLengthHeader !== undefined && contentLengthHeader !== '') {
    if (!CONTENT_LENGTH_RE.test(contentLengthHeader)) {
      return {
        ok: false,
        status: 400,
        code: 'INVALID_REQUEST',
        message: 'Header Content-Length không hợp lệ.',
      };
    }
    const declaredLength = Number.parseInt(contentLengthHeader, 10);
    if (!Number.isSafeInteger(declaredLength) || declaredLength > safeLimit) {
      return {
        ok: false,
        status: 413,
        code: 'PAYLOAD_TOO_LARGE',
        message: 'Dữ liệu gửi lên vượt quá dung lượng tối đa cho phép.',
      };
    }
  }

  if (!request.body) {
    return {
      ok: false,
      status: 400,
      code: 'INVALID_REQUEST',
      message: 'Thiếu nội dung JSON trong yêu cầu.',
    };
  }

  const reader = request.body.getReader();
  const chunks: Uint8Array[] = [];
  let totalBytes = 0;

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) {
        break;
      }
      if (!value || value.byteLength === 0) {
        continue;
      }
      totalBytes += value.byteLength;
      if (totalBytes > safeLimit) {
        await reader.cancel().catch(() => undefined);
        return {
          ok: false,
          status: 413,
          code: 'PAYLOAD_TOO_LARGE',
          message: 'Dữ liệu gửi lên vượt quá dung lượng tối đa cho phép.',
        };
      }
      chunks.push(value);
    }
  } catch {
    return {
      ok: false,
      status: 400,
      code: 'INVALID_REQUEST',
      message: 'Không thể đọc nội dung yêu cầu.',
    };
  } finally {
    reader.releaseLock();
  }

  if (totalBytes === 0) {
    return {
      ok: false,
      status: 400,
      code: 'INVALID_REQUEST',
      message: 'Nội dung JSON không được để trống.',
    };
  }

  const combined = new Uint8Array(totalBytes);
  let offset = 0;
  for (const chunk of chunks) {
    combined.set(chunk, offset);
    offset += chunk.byteLength;
  }

  let decoded: string;
  try {
    decoded = UTF8_STRICT_DECODER.decode(combined);
  } catch {
    return {
      ok: false,
      status: 400,
      code: 'INVALID_REQUEST',
      message: 'Dữ liệu UTF-8 không hợp lệ.',
    };
  }

  try {
    const data: unknown = JSON.parse(decoded);
    return { ok: true, data, byteLength: totalBytes };
  } catch {
    return {
      ok: false,
      status: 400,
      code: 'INVALID_REQUEST',
      message: 'Nội dung JSON không đúng cú pháp.',
    };
  }
}

export function verifyCsrfForMutation(
  request: Request,
): { ok: true } | { ok: false; message: string } {
  const customHeader = request.headers.get(SYNC_CUSTOM_HEADER)?.trim();
  if (customHeader !== SYNC_CUSTOM_HEADER_VALUE) {
    return {
      ok: false,
      message: 'Thiếu hoặc sai header bảo vệ CSRF.',
    };
  }

  const secFetchSite = request.headers.get('Sec-Fetch-Site')?.trim().toLowerCase() ?? '';
  if (secFetchSite !== '' && secFetchSite !== 'same-origin') {
    return {
      ok: false,
      message: 'Yêu cầu khác nguồn bị từ chối bởi Sec-Fetch-Site.',
    };
  }

  const expectedOrigin = new URL(request.url).origin;
  const origin = request.headers.get('Origin')?.trim() ?? '';

  if (origin !== '') {
    if (origin !== expectedOrigin) {
      return {
        ok: false,
        message: 'Header Origin không khớp với nguồn của ứng dụng.',
      };
    }
    return { ok: true };
  }

  const referer = request.headers.get('Referer')?.trim() ?? '';
  if (referer !== '') {
    let refererOrigin: string;
    try {
      refererOrigin = new URL(referer).origin;
    } catch {
      return {
        ok: false,
        message: 'Header Referer không hợp lệ.',
      };
    }
    if (refererOrigin !== expectedOrigin) {
      return {
        ok: false,
        message: 'Header Referer không khớp với nguồn của ứng dụng.',
      };
    }
  }

  if (secFetchSite === 'same-origin') {
    return { ok: true };
  }

  return {
    ok: false,
    message: 'Thiếu header xác thực nguồn gốc yêu cầu (Origin hoặc Sec-Fetch-Site).',
  };
}

function collectErrorText(err: unknown, depth = 0): string {
  if (depth > 2 || err === null || err === undefined) {
    return '';
  }
  if (typeof err === 'string') {
    return err;
  }
  if (err instanceof Error) {
    const causeText = 'cause' in err ? collectErrorText(err.cause, depth + 1) : '';
    return causeText ? `${err.message} ${causeText}` : err.message;
  }
  if (typeof err === 'object' && 'message' in err && typeof err.message === 'string') {
    return err.message;
  }
  return '';
}

export function isD1QuotaOrTransientError(err: unknown): boolean {
  const text = collectErrorText(err);
  if (!text || D1_NON_TRANSIENT_RE.test(text)) {
    return false;
  }
  return D1_QUOTA_OR_TRANSIENT_RE.test(text);
}

function isForbiddenLogKey(key: string): boolean {
  if (SAFE_LOG_KEYS.has(key)) {
    return false;
  }
  const lower = key.toLowerCase();
  if (lower === 'state' || (lower.includes('oauth') && lower.includes('state'))) {
    return true;
  }
  return FORBIDDEN_LOG_KEY_SUBSTRINGS.some((forbidden) => lower.includes(forbidden));
}

function sanitizeLogValue(value: string | number | boolean | null): string | number | boolean | null {
  if (typeof value !== 'string') {
    return value;
  }
  if (
    value.includes(GOOGLE_SECRET_PREFIX) ||
    BEARER_VALUE_RE.test(value) ||
    JWT_VALUE_RE.test(value) ||
    EMAIL_VALUE_RE.test(value) ||
    HEX_32_RE.test(value)
  ) {
    return '[REDACTED]';
  }
  return stripControlChars(value).slice(0, 200);
}

export function logWorkerEvent(
  level: 'info' | 'warn' | 'error',
  event: string,
  meta?: Record<string, string | number | boolean | null | undefined>,
): void {
  const entry: Record<string, string | number | boolean | null> = {
    level,
    event: event.slice(0, 100),
    ts: Date.now(),
  };

  if (meta) {
    for (const [key, value] of Object.entries(meta)) {
      if (value === undefined || isForbiddenLogKey(key)) {
        continue;
      }
      entry[key] = sanitizeLogValue(value);
    }
  }

  const line = JSON.stringify(entry);
  if (level === 'error') {
    console.error(line);
  } else {
    console.warn(line);
  }
}

export async function getClientIpHash(request: Request): Promise<string> {
  const rawIp = request.headers.get('CF-Connecting-IP')?.trim();
  const ip = rawIp && rawIp.length > 0 ? rawIp : 'unknown';
  const digest = await sha256Hex(`ip:${ip}`);
  return digest.slice(0, 32);
}
