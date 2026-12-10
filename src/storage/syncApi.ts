import {
  ACCOUNT_DELETE_CONFIRMATION,
  API_ROUTES,
  AccountDeleteResponseSchema,
  AccountExportResponseSchema,
  ApiErrorResponseSchema,
  AuthLogoutResponseSchema,
  AuthSessionResponseSchema,
  HealthResponseSchema,
  SYNC_CAPABILITIES_HEADER,
  SYNC_CAPABILITIES_V13_VALUE,
  SYNC_CUSTOM_HEADER,
  SYNC_CUSTOM_HEADER_VALUE,
  SyncBootstrapResponseSchema,
  SyncPullResponseSchema,
  SyncPushResponseSchema,
  type AccountDeleteResponse,
  type AccountExportResponse,
  type ApiErrorCode,
  type AuthLogoutResponse,
  type AuthSessionResponse,
  type HealthResponse,
  type SyncBootstrapResponse,
  type SyncPullResponse,
  type SyncPushRequest,
  type SyncPushResponse,
} from '@shared/sync-contract';
import type { z } from 'zod';

export type SyncApiErrorCode = ApiErrorCode | 'NETWORK_ERROR' | 'ABORTED' | 'INVALID_RESPONSE';

export class SyncApiError extends Error {
  readonly status: number;
  readonly code: SyncApiErrorCode;
  readonly retryAfterSeconds: number | null;
  readonly minValidRev: number | null;
  readonly isNetworkError: boolean;

  constructor(params: {
    message: string;
    status: number;
    code: SyncApiErrorCode;
    retryAfterSeconds?: number | null;
    minValidRev?: number | null;
    isNetworkError?: boolean;
  }) {
    super(params.message);
    this.name = 'SyncApiError';
    this.status = params.status;
    this.code = params.code;
    this.retryAfterSeconds = params.retryAfterSeconds ?? null;
    this.minValidRev = params.minValidRev ?? null;
    this.isNetworkError = params.isNetworkError ?? false;
  }
}

function parseRetryAfterHeader(headerValue: string | null): number | null {
  if (!headerValue) return null;
  const trimmed = headerValue.trim();
  if (/^\d+$/.test(trimmed)) {
    const secs = Number.parseInt(trimmed, 10);
    return secs > 0 ? secs : null;
  }
  const timestamp = Date.parse(trimmed);
  if (Number.isFinite(timestamp)) {
    const diffSecs = Math.ceil((timestamp - Date.now()) / 1000);
    return diffSecs > 0 ? diffSecs : null;
  }
  return null;
}

const CLOUDFLARE_QUOTA_BODY_RE =
  /error\s*1027|\b1027\b[\s\S]{0,120}(?:limit|exceeded|quota)|exceeded\s+(?:daily|free\s*tier|your|the\s+daily|d1)|daily\s+(?:request|row\s+(?:read|write))\s+limit/i;

function fallbackErrorCodeForStatus(status: number, rawBodySnippet?: string): ApiErrorCode {
  if (rawBodySnippet && CLOUDFLARE_QUOTA_BODY_RE.test(rawBodySnippet)) {
    return 'QUOTA_EXCEEDED';
  }
  switch (status) {
    case 400:
      return 'INVALID_REQUEST';
    case 401:
      return 'UNAUTHORIZED';
    case 403:
      return 'FORBIDDEN';
    case 404:
      return 'NOT_FOUND';
    case 405:
      return 'METHOD_NOT_ALLOWED';
    case 409:
      return 'CONFLICT';
    case 410:
      return 'CURSOR_EXPIRED';
    case 413:
      return 'PAYLOAD_TOO_LARGE';
    case 429:
      return 'RATE_LIMITED';
    case 503:
    case 507:
      return 'QUOTA_EXCEEDED';
    default:
      return 'INTERNAL_ERROR';
  }
}

function isAbortError(err: unknown): boolean {
  if (err instanceof DOMException && err.name === 'AbortError') return true;
  if (err instanceof Error && err.name === 'AbortError') return true;
  return false;
}

interface RequestOptions {
  method: 'GET' | 'POST' | 'DELETE';
  body?: unknown;
  signal?: AbortSignal;
  fetchImpl?: typeof fetch;
  keepalive?: boolean;
}

async function requestJson<T>(
  url: string,
  schema: z.ZodType<T>,
  options: RequestOptions,
): Promise<T> {
  const fetchFn = options.fetchImpl ?? globalThis.fetch.bind(globalThis);
  const headers: Record<string, string> = {
    Accept: 'application/json',
    [SYNC_CAPABILITIES_HEADER]: SYNC_CAPABILITIES_V13_VALUE,
  };

  let serializedBody: string | undefined;
  if (options.method === 'POST' || options.method === 'DELETE') {
    headers[SYNC_CUSTOM_HEADER] = SYNC_CUSTOM_HEADER_VALUE;
    headers['Content-Type'] = 'application/json';
    serializedBody = JSON.stringify(options.body ?? {});
  }

  let response: Response;
  try {
    response = await fetchFn(url, {
      method: options.method,
      credentials: 'same-origin',
      headers,
      ...(serializedBody !== undefined ? { body: serializedBody } : {}),
      ...(options.signal ? { signal: options.signal } : {}),
      ...(options.keepalive ? { keepalive: true } : {}),
    });
  } catch (err) {
    if (isAbortError(err) || options.signal?.aborted) {
      throw new SyncApiError({
        message: 'Request aborted',
        status: 0,
        code: 'ABORTED',
        isNetworkError: false,
      });
    }
    throw new SyncApiError({
      message: err instanceof Error ? err.message : 'Network request failed',
      status: 0,
      code: 'NETWORK_ERROR',
      isNetworkError: true,
    });
  }

  let rawText = '';
  let rawJson: unknown = null;
  try {
    rawText = await response.text();
    if (rawText.length > 0) {
      rawJson = JSON.parse(rawText);
    }
  } catch {
    rawJson = null;
  }

  if (!response.ok) {
    const headerRetryAfter = parseRetryAfterHeader(response.headers.get('Retry-After'));
    const parsedErr = ApiErrorResponseSchema.safeParse(rawJson);
    if (parsedErr.success) {
      throw new SyncApiError({
        message: parsedErr.data.error.message,
        status: response.status,
        code: parsedErr.data.error.code,
        retryAfterSeconds: parsedErr.data.error.retryAfterSeconds ?? headerRetryAfter,
        minValidRev: parsedErr.data.error.minValidRev ?? null,
        isNetworkError: false,
      });
    }
    const snippet = rawText.slice(0, 2048);
    throw new SyncApiError({
      message: `Sync API request failed with status ${response.status}`,
      status: response.status,
      code: fallbackErrorCodeForStatus(response.status, snippet),
      retryAfterSeconds: headerRetryAfter,
      minValidRev: null,
      isNetworkError: false,
    });
  }

  const parsed = schema.safeParse(rawJson);
  if (!parsed.success) {
    throw new SyncApiError({
      message: 'Sync API returned an unexpected payload shape',
      status: response.status,
      code: 'INVALID_RESPONSE',
      isNetworkError: false,
    });
  }
  return parsed.data;
}

export async function fetchAuthSession(
  signal?: AbortSignal,
  fetchImpl?: typeof fetch,
): Promise<AuthSessionResponse> {
  return requestJson(API_ROUTES.AUTH_SESSION, AuthSessionResponseSchema, {
    method: 'GET',
    signal,
    fetchImpl,
  });
}

export async function postLogout(
  options?: { all?: boolean; fetchImpl?: typeof fetch },
  signal?: AbortSignal,
): Promise<AuthLogoutResponse> {
  const url = options?.all ? `${API_ROUTES.AUTH_LOGOUT}?all=1` : API_ROUTES.AUTH_LOGOUT;
  return requestJson(url, AuthLogoutResponseSchema, {
    method: 'POST',
    body: options?.all ? { all: true } : {},
    signal,
    fetchImpl: options?.fetchImpl,
  });
}

export interface SyncBootstrapParams {
  cursor?: string;
  snapshotRev?: number;
  limit?: number;
  includeTombstones?: boolean;
  fetchImpl?: typeof fetch;
}

export async function fetchSyncBootstrap(
  params: SyncBootstrapParams = {},
  signal?: AbortSignal,
  fetchImpl?: typeof fetch,
): Promise<SyncBootstrapResponse> {
  const search = new URLSearchParams();
  if (params.cursor !== undefined) {
    search.set('cursor', params.cursor);
  }
  if (params.snapshotRev !== undefined) {
    search.set('snapshotRev', String(params.snapshotRev));
  }
  if (params.limit !== undefined) {
    search.set('limit', String(params.limit));
  }
  if (params.includeTombstones !== undefined) {
    search.set('includeTombstones', params.includeTombstones ? '1' : '0');
  }
  const qs = search.toString();
  const url = qs ? `${API_ROUTES.SYNC_BOOTSTRAP}?${qs}` : API_ROUTES.SYNC_BOOTSTRAP;
  return requestJson(url, SyncBootstrapResponseSchema, {
    method: 'GET',
    signal,
    fetchImpl: fetchImpl ?? params.fetchImpl,
  });
}

export async function postSyncPush(
  body: SyncPushRequest,
  signal?: AbortSignal,
  fetchImpl?: typeof fetch,
  options?: { keepalive?: boolean },
): Promise<SyncPushResponse> {
  return requestJson(API_ROUTES.SYNC_PUSH, SyncPushResponseSchema, {
    method: 'POST',
    body,
    signal,
    fetchImpl,
    keepalive: options?.keepalive,
  });
}

export interface SyncPullParams {
  cursor: number;
  limit?: number;
  fetchImpl?: typeof fetch;
}

export async function fetchSyncPull(
  params: SyncPullParams,
  signal?: AbortSignal,
  fetchImpl?: typeof fetch,
): Promise<SyncPullResponse> {
  const search = new URLSearchParams();
  search.set('cursor', String(Math.max(0, Math.trunc(params.cursor))));
  if (params.limit !== undefined) {
    search.set('limit', String(params.limit));
  }
  const url = `${API_ROUTES.SYNC_PULL}?${search.toString()}`;
  return requestJson(url, SyncPullResponseSchema, {
    method: 'GET',
    signal,
    fetchImpl: fetchImpl ?? params.fetchImpl,
  });
}

export async function fetchAccountExport(
  signal?: AbortSignal,
  fetchImpl?: typeof fetch,
): Promise<AccountExportResponse> {
  return requestJson(API_ROUTES.ACCOUNT_EXPORT, AccountExportResponseSchema, {
    method: 'GET',
    signal,
    fetchImpl,
  });
}

export async function deleteCloudAccount(
  confirmation: string = ACCOUNT_DELETE_CONFIRMATION,
  signal?: AbortSignal,
  fetchImpl?: typeof fetch,
): Promise<AccountDeleteResponse> {
  return requestJson(API_ROUTES.ACCOUNT, AccountDeleteResponseSchema, {
    method: 'DELETE',
    body: { confirmation },
    signal,
    fetchImpl,
  });
}

export async function fetchHealth(
  signal?: AbortSignal,
  fetchImpl?: typeof fetch,
): Promise<HealthResponse> {
  return requestJson(API_ROUTES.HEALTH, HealthResponseSchema, {
    method: 'GET',
    signal,
    fetchImpl,
  });
}
