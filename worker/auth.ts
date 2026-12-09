import {
  createLocalJWKSet,
  jwtVerify,
  type JSONWebKeySet,
  type JWTVerifyGetKey,
  type KeyObject,
} from 'jose';
import * as oauth from 'oauth4webapi';
import {
  API_ROUTES,
  AuthUserProfileSchema,
  DEFAULT_SESSION_IDLE_DAYS,
  DEFAULT_SESSION_TTL_DAYS,
  DeviceIdSchema,
  SYNC_PROTOCOL_VERSION,
  TOMBSTONE_RETENTION_DAYS,
  type AuthLogoutResponse,
  type AuthSessionResponse,
} from '../shared/sync-contract';
import {
  apiErrorResponse,
  clearCookie,
  getClientIpHash,
  getOauthBindCookieName,
  getSessionCookieName,
  isD1QuotaOrTransientError,
  isLocalDevOrigin,
  isSecureRequest,
  jsonResponse,
  logWorkerEvent,
  parseAppEnv,
  parseCookies,
  randomBase64Url,
  serializeCookie,
  sha256Hex,
  timingSafeEqualStrings,
  verifyCsrfForMutation,
} from './http';
import { checkRateLimit, RATE_LIMITS } from './rateLimit';
import type {
  AuthenticatedSession,
  Env,
  OidcExchangeInput,
  OidcProviderAdapter,
  VerifiedGoogleIdentity,
  WorkerDeps,
} from './types';

const DAY_MS = 86_400_000;
const OAUTH_STATE_TTL_MS = 600_000; // 10 minutes
const OAUTH_SCOPE = 'openid email profile';
const DISCOVERY_CACHE_TTL_MS = 3_600_000; // 1 hour
const MAX_RETURN_TO_LENGTH = 300;

const OPAQUE_TOKEN_RE = /^[A-Za-z0-9_-]{16,256}$/;
const POSITIVE_INT_RE = /^\d+$/;
const ENCODED_FORBIDDEN_RE = /%(?:00|0a|0d|5c)/i;
const URI_SCHEME_PREFIX_RE = /^[a-z][a-z0-9+.-]*:/i;
const DANGEROUS_SCHEME_RE = /(?:^|[\s/?#])(?:javascript|data|vbscript):/i;
const PLACEHOLDER_VALUE_RE =
  /^(?:<[^>]+>|your[-_].*|placeholder|changeme|replace[-_]?me|todo)$/i;

export type SecretShapeStatus =
  | 'ok'
  | 'missing'
  | 'non_string'
  | 'empty'
  | 'whitespace'
  | 'control_char'
  | 'template'
  | 'placeholder';

function hasControlChars(value: string): boolean {
  for (let i = 0; i < value.length; i += 1) {
    const code = value.charCodeAt(i);
    if (code <= 0x1f || code === 0x7f) {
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

const TEMPLATE_GOOGLE_CLIENT_ID = 'your-google-oauth-client-id.apps.googleusercontent.com';
const TEMPLATE_GOOGLE_CLIENT_SECRET = 'your-google-oauth-client-secret';

const GOOGLE_ISSUER_URL = new URL('https://accounts.google.com');
const GOOGLE_ISSUERS = ['https://accounts.google.com', 'accounts.google.com'];
const GOOGLE_AUTH_ENDPOINT = 'https://accounts.google.com/o/oauth2/v2/auth';
const GOOGLE_TOKEN_ENDPOINT = 'https://oauth2.googleapis.com/token';
const GOOGLE_JWKS_URL = new URL('https://www.googleapis.com/oauth2/v3/certs');

const GOOGLE_FALLBACK_AS: oauth.AuthorizationServer = {
  issuer: 'https://accounts.google.com',
  authorization_endpoint: GOOGLE_AUTH_ENDPOINT,
  token_endpoint: GOOGLE_TOKEN_ENDPOINT,
  jwks_uri: 'https://www.googleapis.com/oauth2/v3/certs',
  response_types_supported: ['code'],
  id_token_signing_alg_values_supported: ['RS256'],
  code_challenge_methods_supported: ['S256'],
};

const DUMMY_ORIGIN = 'https://exam-studio.invalid';

const JWKS_CACHE_TTL_MS = 600_000; // 10 minutes
const JWKS_REFRESH_COOLDOWN_MS = 30_000; // 30 seconds
const ID_TOKEN_CLOCK_TOLERANCE_SECONDS = 30;
const SAFE_ERROR_CODE_RE = /^[A-Za-z0-9_.-]{1,64}$/;

let cachedGoogleAs: { server: oauth.AuthorizationServer; expiresAtMs: number } | null = null;
let cachedGoogleJwks: {
  jwks: JSONWebKeySet;
  fetchedAtMs: number;
  expiresAtMs: number;
} | null = null;

type OidcFailureReason =
  | 'invalid_nonce'
  | 'invalid_claims'
  | 'email_unverified'
  | 'missing_id_token';

class OidcVerificationError extends Error {
  readonly reason: OidcFailureReason;

  constructor(reason: OidcFailureReason, message: string) {
    super(message);
    this.name = 'OidcVerificationError';
    this.reason = reason;
  }
}

interface SessionJoinRow {
  token_hash: string;
  user_id: string;
  device_id: string | null;
  created_at_ms: number;
  last_seen_at_ms: number;
  idle_expires_at_ms: number;
  expires_at_ms: number;
  email: string;
  email_verified: number;
  display_name: string | null;
  avatar_url: string | null;
  user_created_at_ms: number;
}

interface SyncWatermarkRow {
  current_rev: number;
  min_valid_rev: number;
}

interface OauthStateRow {
  code_verifier: string;
  nonce: string;
  return_to: string;
  device_id: string | null;
  expires_at_ms: number;
}

interface UserIdRow {
  id: string;
}

interface LogoutSessionRow {
  user_id: string;
  idle_expires_at_ms: number;
  expires_at_ms: number;
}

function classifySecretShape(raw: unknown, templateLiteral: string): SecretShapeStatus {
  if (raw === undefined || raw === null) {
    return 'missing';
  }
  if (typeof raw !== 'string') {
    return 'non_string';
  }
  const value = raw.trim();
  if (value.length === 0) {
    return 'empty';
  }
  if (/\s/.test(value)) {
    return 'whitespace';
  }
  if (hasControlChars(value)) {
    return 'control_char';
  }
  const lower = value.toLowerCase();
  if (lower === templateLiteral) {
    return 'template';
  }
  if (PLACEHOLDER_VALUE_RE.test(lower)) {
    return 'placeholder';
  }
  return 'ok';
}

export function inspectGoogleAuthConfig(env: Env): {
  readonly configured: boolean;
  readonly clientIdShape: SecretShapeStatus;
  readonly clientCredentialShape: SecretShapeStatus;
} {
  const clientIdShape = classifySecretShape(env.GOOGLE_CLIENT_ID, TEMPLATE_GOOGLE_CLIENT_ID);
  const clientCredentialShape = classifySecretShape(
    env.GOOGLE_CLIENT_SECRET,
    TEMPLATE_GOOGLE_CLIENT_SECRET,
  );
  return {
    configured: clientIdShape === 'ok' && clientCredentialShape === 'ok',
    clientIdShape,
    clientCredentialShape,
  };
}

function getGoogleCredentials(env: Env): { clientId: string; clientSecret: string } | null {
  if (!isAuthConfigured(env)) {
    return null;
  }
  return {
    clientId: env.GOOGLE_CLIENT_ID?.trim() ?? '',
    clientSecret: env.GOOGLE_CLIENT_SECRET?.trim() ?? '',
  };
}

export function isAuthConfigured(env: Env): boolean {
  return inspectGoogleAuthConfig(env).configured;
}

function isApiPath(pathname: string): boolean {
  const collapsed = pathname.replace(/\/{2,}/g, '/').toLowerCase();
  return collapsed === '/api' || collapsed.startsWith('/api/');
}

export function validateSafeReturnTo(raw: string | null): string {
  if (typeof raw !== 'string' || raw.length === 0 || raw.length > MAX_RETURN_TO_LENGTH) {
    return '/';
  }
  if (
    hasControlChars(raw) ||
    ENCODED_FORBIDDEN_RE.test(raw) ||
    raw.includes('\\') ||
    raw.includes('://') ||
    !raw.startsWith('/') ||
    raw.startsWith('//') ||
    raw.startsWith('/\\') ||
    URI_SCHEME_PREFIX_RE.test(raw) ||
    DANGEROUS_SCHEME_RE.test(raw)
  ) {
    return '/';
  }

  let parsed: URL;
  try {
    parsed = new URL(raw, DUMMY_ORIGIN);
  } catch {
    return '/';
  }

  if (parsed.origin !== DUMMY_ORIGIN || parsed.username !== '' || parsed.password !== '') {
    return '/';
  }

  let decodedPathname: string;
  try {
    decodedPathname = decodeURIComponent(parsed.pathname);
  } catch {
    return '/';
  }

  if (
    hasControlChars(decodedPathname) ||
    decodedPathname.includes('\\') ||
    decodedPathname.startsWith('//') ||
    isApiPath(parsed.pathname) ||
    isApiPath(decodedPathname)
  ) {
    return '/';
  }

  const normalized = `${parsed.pathname}${parsed.search}${parsed.hash}`;
  if (
    !normalized.startsWith('/') ||
    normalized.startsWith('//') ||
    normalized.length > MAX_RETURN_TO_LENGTH
  ) {
    return '/';
  }

  return normalized;
}

function parseClampedInt(
  raw: string | undefined,
  fallback: number,
  min: number,
  max: number,
): number {
  const trimmed = raw?.trim() ?? '';
  if (!POSITIVE_INT_RE.test(trimmed)) {
    return fallback;
  }
  const value = Number.parseInt(trimmed, 10);
  if (!Number.isSafeInteger(value)) {
    return fallback;
  }
  return Math.min(max, Math.max(min, value));
}

export function getSessionConfig(env: Env): {
  ttlMs: number;
  idleMs: number;
  tombstoneRetentionDays: number;
} {
  const ttlDays = parseClampedInt(env.SESSION_TTL_DAYS, DEFAULT_SESSION_TTL_DAYS, 1, 90);
  const idleDays = Math.min(
    ttlDays,
    parseClampedInt(env.SESSION_IDLE_DAYS, DEFAULT_SESSION_IDLE_DAYS, 1, 90),
  );
  const tombstoneRetentionDays = parseClampedInt(
    env.TOMBSTONE_RETENTION_DAYS,
    TOMBSTONE_RETENTION_DAYS,
    1,
    3650,
  );

  return {
    ttlMs: ttlDays * DAY_MS,
    idleMs: idleDays * DAY_MS,
    tombstoneRetentionDays,
  };
}

function sanitizeDisplayName(raw: unknown): string | null {
  if (typeof raw !== 'string') {
    return null;
  }
  const trimmed = stripControlChars(raw).trim();
  return trimmed.length > 0 ? trimmed.slice(0, 200) : null;
}

function sanitizeAvatarUrl(raw: unknown): string | null {
  if (typeof raw !== 'string') {
    return null;
  }
  const trimmed = raw.trim();
  if (trimmed.length === 0 || trimmed.length > 2048 || hasControlChars(trimmed)) {
    return null;
  }
  try {
    const parsed = new URL(trimmed);
    return parsed.protocol === 'https:' ? parsed.toString() : null;
  } catch {
    return null;
  }
}

export type GoogleIdTokenKeyInput = JWTVerifyGetKey | CryptoKey | KeyObject | Uint8Array;

export interface VerifyGoogleIdTokenOptions {
  readonly clientId: string;
  readonly expectedNonce: string;
  readonly currentDate?: Date;
}

/**
 * Verifies a Google OIDC ID Token using `jose` pinned strictly to RS256,
 * Google issuer values, client audience, presence of `exp`/`iat`/`sub`/`nonce`,
 * constant-time nonce match, and `email_verified === true`.
 */
export async function verifyGoogleIdTokenWithKeySet(
  idToken: string,
  getKey: GoogleIdTokenKeyInput,
  opts: VerifyGoogleIdTokenOptions,
): Promise<VerifiedGoogleIdentity> {
  const { payload } = await jwtVerify(idToken, getKey as JWTVerifyGetKey, {
    issuer: GOOGLE_ISSUERS,
    audience: opts.clientId,
    algorithms: ['RS256'],
    requiredClaims: ['exp', 'iat', 'sub', 'nonce'],
    clockTolerance: ID_TOKEN_CLOCK_TOLERANCE_SECONDS,
    currentDate: opts.currentDate,
  });

  const nonce = payload.nonce;
  if (
    typeof nonce !== 'string' ||
    opts.expectedNonce.length === 0 ||
    !timingSafeEqualStrings(nonce, opts.expectedNonce)
  ) {
    throw new OidcVerificationError('invalid_nonce', 'OIDC ID token nonce mismatch');
  }

  const sub = typeof payload.sub === 'string' ? payload.sub.trim() : '';
  const rawEmail = typeof payload.email === 'string' ? payload.email.trim().toLowerCase() : '';
  if (
    sub.length === 0 ||
    sub.length > 255 ||
    !AuthUserProfileSchema.shape.email.safeParse(rawEmail).success
  ) {
    throw new OidcVerificationError('invalid_claims', 'OIDC ID token missing required identity claims');
  }

  if (payload.email_verified !== true) {
    throw new OidcVerificationError('email_unverified', 'Google account email is not verified');
  }

  return {
    sub,
    email: rawEmail,
    emailVerified: true,
    displayName: sanitizeDisplayName(payload.name),
    avatarUrl: sanitizeAvatarUrl(payload.picture),
  };
}

async function fetchGoogleJwks(jwksUri: string, forceRefresh: boolean): Promise<JSONWebKeySet> {
  const now = Date.now();
  if (
    !forceRefresh &&
    cachedGoogleJwks &&
    cachedGoogleJwks.expiresAtMs > now
  ) {
    return cachedGoogleJwks.jwks;
  }
  if (
    forceRefresh &&
    cachedGoogleJwks &&
    now - cachedGoogleJwks.fetchedAtMs < JWKS_REFRESH_COOLDOWN_MS
  ) {
    return cachedGoogleJwks.jwks;
  }

  // Fetch per-request (never caching an in-flight Promise across Cloudflare Worker request contexts).
  const targetUrl = isHttpsEndpoint(jwksUri) ? jwksUri : GOOGLE_JWKS_URL.toString();
  const response = await fetch(targetUrl, {
    method: 'GET',
    headers: { Accept: 'application/json' },
  });
  if (!response.ok) {
    if (cachedGoogleJwks) {
      return cachedGoogleJwks.jwks;
    }
    throw new OidcVerificationError('invalid_claims', 'Failed to retrieve Google JWKS');
  }

  const parsed = (await response.json()) as unknown;
  if (
    !parsed ||
    typeof parsed !== 'object' ||
    !Array.isArray((parsed as { keys?: unknown }).keys)
  ) {
    throw new OidcVerificationError('invalid_claims', 'Malformed Google JWKS document');
  }

  const jwks = parsed as JSONWebKeySet;
  cachedGoogleJwks = {
    jwks,
    fetchedAtMs: now,
    expiresAtMs: now + JWKS_CACHE_TTL_MS,
  };
  return jwks;
}

function createWorkersSafeGoogleJwksResolver(jwksUri: string): JWTVerifyGetKey {
  return async (protectedHeader, token) => {
    const jwks = await fetchGoogleJwks(jwksUri, false);
    try {
      return await createLocalJWKSet(jwks)(protectedHeader, token);
    } catch (err) {
      const code = (err as { code?: unknown } | null)?.code;
      if (code === 'ERR_JWKS_NO_MATCHING_KEY' || code === 'ERR_JWKS_MULTIPLE_MATCHING_KEYS') {
        const refreshed = await fetchGoogleJwks(jwksUri, true);
        return createLocalJWKSet(refreshed)(protectedHeader, token);
      }
      throw err;
    }
  };
}

function sanitizeDiagnosticCode(raw: unknown): string | undefined {
  if (typeof raw !== 'string') {
    return undefined;
  }
  const trimmed = raw.trim();
  return SAFE_ERROR_CODE_RE.test(trimmed) ? trimmed : undefined;
}

function classifyOidcExchangeFailure(err: unknown): {
  readonly reason: string;
  readonly oauthErrorCode?: string;
  readonly httpStatus?: number;
} {
  if (err instanceof OidcVerificationError) {
    return { reason: err.reason };
  }
  if (err instanceof oauth.ResponseBodyError) {
    return {
      reason: 'oauth_response_error',
      oauthErrorCode: sanitizeDiagnosticCode(err.error),
      httpStatus: typeof err.status === 'number' ? err.status : undefined,
    };
  }
  if (err instanceof oauth.AuthorizationResponseError) {
    return {
      reason: 'oauth_auth_response_error',
      oauthErrorCode: sanitizeDiagnosticCode(err.error),
    };
  }
  if (err instanceof oauth.OperationProcessingError) {
    return {
      reason: 'oauth_processing_error',
      oauthErrorCode: sanitizeDiagnosticCode(err.code),
    };
  }
  const errCode = sanitizeDiagnosticCode((err as { code?: unknown } | null)?.code);
  if (errCode?.startsWith('ERR_JW')) {
    return { reason: 'jwt_verify_error', oauthErrorCode: errCode };
  }
  if (errCode) {
    return { reason: 'oidc_client_error', oauthErrorCode: errCode };
  }
  return { reason: 'exchange_error' };
}

/** Test-only reset hook for module-level discovery and JWKS caches. */
export function resetGoogleOidcCachesForTests(): void {
  cachedGoogleAs = null;
  cachedGoogleJwks = null;
}

function isHttpsEndpoint(raw: string | undefined): raw is string {
  if (!raw) {
    return false;
  }
  try {
    return new URL(raw).protocol === 'https:';
  } catch {
    return false;
  }
}

async function getGoogleAuthorizationServer(): Promise<oauth.AuthorizationServer> {
  const now = Date.now();
  if (cachedGoogleAs && cachedGoogleAs.expiresAtMs > now) {
    return cachedGoogleAs.server;
  }

  try {
    const response = await oauth.discoveryRequest(GOOGLE_ISSUER_URL);
    const discovered = await oauth.processDiscoveryResponse(GOOGLE_ISSUER_URL, response);
    if (
      isHttpsEndpoint(discovered.authorization_endpoint) &&
      isHttpsEndpoint(discovered.token_endpoint)
    ) {
      cachedGoogleAs = { server: discovered, expiresAtMs: now + DISCOVERY_CACHE_TTL_MS };
      return discovered;
    }
  } catch {
    logWorkerEvent('warn', 'google_oidc_discovery_fallback');
  }

  return GOOGLE_FALLBACK_AS;
}

export function createGoogleOidcAdapter(): OidcProviderAdapter {
  return {
    async buildAuthorizationUrl(params) {
      const as = await getGoogleAuthorizationServer();
      const endpoint = isHttpsEndpoint(as.authorization_endpoint)
        ? as.authorization_endpoint
        : GOOGLE_AUTH_ENDPOINT;
      const authUrl = new URL(endpoint);
      authUrl.searchParams.set('client_id', params.clientId);
      authUrl.searchParams.set('redirect_uri', params.redirectUri);
      authUrl.searchParams.set('response_type', 'code');
      authUrl.searchParams.set('scope', OAUTH_SCOPE);
      authUrl.searchParams.set('state', params.state);
      authUrl.searchParams.set('nonce', params.nonce);
      authUrl.searchParams.set('code_challenge', params.codeChallenge);
      authUrl.searchParams.set('code_challenge_method', 'S256');
      authUrl.searchParams.set('prompt', 'select_account');
      return authUrl.toString();
    },

    async exchangeAndVerifyCode(input: OidcExchangeInput): Promise<VerifiedGoogleIdentity> {
      const as = await getGoogleAuthorizationServer();
      const client: oauth.Client = { client_id: input.clientId };
      const clientAuth = oauth.ClientSecretPost(input.clientSecret);
      const rawCallbackParams =
        input.rawCallbackSearchParams !== undefined
          ? new URLSearchParams(input.rawCallbackSearchParams)
          : new URLSearchParams({
              code: input.code,
              state: input.state,
            });
      // `oauth4webapi` v3 requires branded URLSearchParams returned by `validateAuthResponse()`.
      const validatedParams = oauth.validateAuthResponse(
        as,
        client,
        rawCallbackParams,
        input.state,
      );

      const tokenResponse = await oauth.authorizationCodeGrantRequest(
        as,
        client,
        clientAuth,
        validatedParams,
        input.redirectUri,
        input.codeVerifier,
      );

      const processed = await oauth.processAuthorizationCodeResponse(as, client, tokenResponse, {
        expectedNonce: input.expectedNonce,
        requireIdToken: true,
      });

      // Discard Google access_token / refresh_token immediately; only verify id_token.
      const idToken = processed.id_token;
      if (typeof idToken !== 'string' || idToken.length === 0) {
        throw new OidcVerificationError('missing_id_token', 'Missing id_token from token endpoint');
      }

      const jwksUri = isHttpsEndpoint(as.jwks_uri) ? as.jwks_uri : GOOGLE_JWKS_URL.toString();
      return verifyGoogleIdTokenWithKeySet(idToken, createWorkersSafeGoogleJwksResolver(jwksUri), {
        clientId: input.clientId,
        expectedNonce: input.expectedNonce,
      });
    },
  };
}

export type AuthenticateRequestResult =
  | { status: 'ok'; auth: AuthenticatedSession }
  | { status: 'none' }
  | { status: 'invalid'; clearCookieHeader: string }
  | { status: 'error'; response: Response };

export async function authenticateRequest(
  request: Request,
  env: Env,
  deps?: WorkerDeps,
): Promise<AuthenticateRequestResult> {
  const cookieName = getSessionCookieName(request);
  const rawToken = parseCookies(request).get(cookieName);
  if (!rawToken || rawToken.trim().length === 0) {
    // Fast path for unauthenticated guests: strictly 0 D1 reads.
    return { status: 'none' };
  }

  const secure = isSecureRequest(request);
  const clearCookieHeader = clearCookie(cookieName, secure);

  if (!OPAQUE_TOKEN_RE.test(rawToken)) {
    return { status: 'invalid', clearCookieHeader };
  }

  if (!env.DB) {
    return {
      status: 'error',
      response: apiErrorResponse(
        env,
        503,
        'INTERNAL_ERROR',
        'Cơ sở dữ liệu đồng bộ tạm thời không khả dụng.',
      ),
    };
  }

  const nowMs = (deps?.now ?? Date.now)();

  try {
    const tokenHash = await sha256Hex(rawToken);
    const row = await env.DB.prepare(
      `SELECT
         s.token_hash,
         s.user_id,
         s.device_id,
         s.created_at_ms,
         s.last_seen_at_ms,
         s.idle_expires_at_ms,
         s.expires_at_ms,
         u.email,
         u.email_verified,
         u.display_name,
         u.avatar_url,
         u.created_at_ms AS user_created_at_ms
       FROM sessions s
       INNER JOIN users u ON u.id = s.user_id
       WHERE s.token_hash = ?
       LIMIT 1`,
    )
      .bind(tokenHash)
      .first<SessionJoinRow>();

    if (!row) {
      return { status: 'invalid', clearCookieHeader };
    }

    if (nowMs >= row.expires_at_ms || nowMs >= row.idle_expires_at_ms) {
      await env.DB.prepare('DELETE FROM sessions WHERE token_hash = ?').bind(tokenHash).run();
      return { status: 'invalid', clearCookieHeader };
    }

    const { idleMs } = getSessionConfig(env);
    const remainingIdleMs = row.idle_expires_at_ms - nowMs;
    const shouldRotateToken = remainingIdleMs <= idleMs / 2;
    const shouldTouchSession = shouldRotateToken || nowMs - row.last_seen_at_ms >= DAY_MS;

    let activeTokenHash = row.token_hash;
    let lastSeenAtMs = row.last_seen_at_ms;
    let idleExpiresAtMs = row.idle_expires_at_ms;
    let setCookieHeader: string | undefined;

    if (shouldTouchSession) {
      const nextIdleExpiresAtMs = Math.min(row.expires_at_ms, nowMs + idleMs);
      if (shouldRotateToken) {
        const nextRawToken = randomBase64Url(32);
        const nextTokenHash = await sha256Hex(nextRawToken);
        const result = await env.DB.prepare(
          `UPDATE sessions
           SET token_hash = ?, last_seen_at_ms = ?, idle_expires_at_ms = ?
           WHERE token_hash = ? AND user_id = ?`,
        )
          .bind(nextTokenHash, nowMs, nextIdleExpiresAtMs, tokenHash, row.user_id)
          .run();

        if ((result.meta?.changes ?? 0) === 1) {
          activeTokenHash = nextTokenHash;
          lastSeenAtMs = nowMs;
          idleExpiresAtMs = nextIdleExpiresAtMs;
          const maxAgeSeconds = Math.max(1, Math.floor((row.expires_at_ms - nowMs) / 1000));
          setCookieHeader = serializeCookie(cookieName, nextRawToken, {
            maxAge: maxAgeSeconds,
            secure,
            httpOnly: true,
            sameSite: 'Lax',
            path: '/',
          });
        }
      } else {
        await env.DB.prepare(
          `UPDATE sessions
           SET last_seen_at_ms = ?, idle_expires_at_ms = ?
           WHERE token_hash = ? AND user_id = ?`,
        )
          .bind(nowMs, nextIdleExpiresAtMs, tokenHash, row.user_id)
          .run();
        lastSeenAtMs = nowMs;
        idleExpiresAtMs = nextIdleExpiresAtMs;
      }
    }

    const validDeviceId =
      row.device_id !== null && DeviceIdSchema.safeParse(row.device_id).success
        ? row.device_id
        : null;

    const auth: AuthenticatedSession = {
      user: {
        userId: row.user_id,
        email: row.email,
        emailVerified: row.email_verified === 1,
        displayName: sanitizeDisplayName(row.display_name),
        avatarUrl: sanitizeAvatarUrl(row.avatar_url),
        createdAtMs: row.user_created_at_ms,
      },
      session: {
        tokenHash: activeTokenHash,
        userId: row.user_id,
        deviceId: validDeviceId,
        createdAtMs: row.created_at_ms,
        lastSeenAtMs,
        idleExpiresAtMs,
        expiresAtMs: row.expires_at_ms,
      },
      ...(setCookieHeader ? { setCookieHeader } : {}),
    };

    return { status: 'ok', auth };
  } catch (err) {
    if (isD1QuotaOrTransientError(err)) {
      logWorkerEvent('warn', 'auth_session_d1_transient', { errorCode: 'QUOTA_EXCEEDED' });
      return {
        status: 'error',
        response: apiErrorResponse(
          env,
          503,
          'QUOTA_EXCEEDED',
          'Hệ thống đồng bộ đang quá tải tạm thời. Vui lòng thử lại sau.',
          { retryAfterSeconds: 60 },
        ),
      };
    }
    logWorkerEvent('error', 'auth_session_lookup_failed', { errorCode: 'INTERNAL_ERROR' });
    return {
      status: 'error',
      response: apiErrorResponse(
        env,
        500,
        'INTERNAL_ERROR',
        'Không thể kiểm tra phiên đăng nhập lúc này.',
      ),
    };
  }
}

export function isEmailAllowedInPreview(email: string, env: Env): boolean {
  if (parseAppEnv(env) !== 'preview') {
    return true;
  }
  const rawList = env.PREVIEW_ALLOWED_EMAILS?.trim() ?? '';
  if (rawList.length === 0) {
    return true;
  }
  const allowedEntries = rawList
    .split(',')
    .map((entry) => entry.trim().toLowerCase())
    .filter((entry) => entry.length > 0);
  if (allowedEntries.length === 0) {
    return true;
  }
  const normalized = email.trim().toLowerCase();
  return allowedEntries.some((entry) => timingSafeEqualStrings(entry, normalized));
}

function appendQueryParam(
  relativePath: string,
  key: string,
  value: string,
  removeKeys: readonly string[] = [],
): string {
  const safePath = validateSafeReturnTo(relativePath);
  const parsed = new URL(safePath, DUMMY_ORIGIN);
  for (const removeKey of removeKeys) {
    parsed.searchParams.delete(removeKey);
  }
  parsed.searchParams.set(key, value);
  return `${parsed.pathname}${parsed.search}${parsed.hash}`;
}

function buildRedirectHeaders(
  env: Env,
  location: string,
  setCookies: readonly string[] = [],
): Headers {
  const headers = new Headers();
  headers.set('Location', location);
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
  for (const cookie of setCookies) {
    headers.append('Set-Cookie', cookie);
  }
  return headers;
}

function resolveCanonicalRedirectUri(url: URL, env: Env): string | null {
  const canonical = new URL(API_ROUTES.AUTH_GOOGLE_CALLBACK, url.origin).toString();
  const pinnedRaw = env.GOOGLE_REDIRECT_URI?.trim() ?? '';
  if (pinnedRaw.length === 0) {
    return canonical;
  }
  try {
    const pinned = new URL(pinnedRaw);
    if (pinned.origin !== url.origin || pinned.pathname !== API_ROUTES.AUTH_GOOGLE_CALLBACK) {
      return null;
    }
    return canonical;
  } catch {
    return null;
  }
}

export async function handleAuthSession(
  request: Request,
  env: Env,
  deps?: WorkerDeps,
): Promise<Response> {
  if (request.method.toUpperCase() !== 'GET') {
    return apiErrorResponse(env, 405, 'METHOD_NOT_ALLOWED', 'Phương thức không được hỗ trợ.', {
      headers: { Allow: 'GET' },
    });
  }

  const appEnv = parseAppEnv(env);
  const authConfigured = isAuthConfigured(env);
  const nowMs = (deps?.now ?? Date.now)();

  const result = await authenticateRequest(request, env, deps);

  if (result.status === 'none') {
    const body: AuthSessionResponse = {
      authenticated: false,
      authConfigured,
      appEnv,
      protocolVersion: SYNC_PROTOCOL_VERSION,
      serverTimeMs: nowMs,
      user: null,
    };
    return jsonResponse(env, body, 200);
  }

  if (result.status === 'invalid') {
    const body: AuthSessionResponse = {
      authenticated: false,
      authConfigured,
      appEnv,
      protocolVersion: SYNC_PROTOCOL_VERSION,
      serverTimeMs: nowMs,
      user: null,
    };
    return jsonResponse(env, body, 200, { 'Set-Cookie': result.clearCookieHeader });
  }

  if (result.status === 'error') {
    return result.response;
  }

  if (!env.DB) {
    return apiErrorResponse(
      env,
      503,
      'INTERNAL_ERROR',
      'Cơ sở dữ liệu đồng bộ tạm thời không khả dụng.',
    );
  }

  const { auth } = result;
  const { tombstoneRetentionDays } = getSessionConfig(env);

  try {
    const syncState = await env.DB.prepare(
      `SELECT current_rev, min_valid_rev
       FROM user_sync_state
       WHERE user_id = ?
       LIMIT 1`,
    )
      .bind(auth.user.userId)
      .first<SyncWatermarkRow>();

    const body: AuthSessionResponse = {
      authenticated: true,
      authConfigured: true,
      appEnv,
      protocolVersion: SYNC_PROTOCOL_VERSION,
      serverTimeMs: nowMs,
      user: auth.user,
      session: {
        expiresAtMs: auth.session.expiresAtMs,
        idleExpiresAtMs: auth.session.idleExpiresAtMs,
        createdAtMs: auth.session.createdAtMs,
        deviceId: auth.session.deviceId,
      },
      sync: {
        currentRev: syncState?.current_rev ?? 0,
        minValidRev: syncState?.min_valid_rev ?? 0,
        tombstoneRetentionDays,
      },
    };

    const extraHeaders = auth.setCookieHeader
      ? { 'Set-Cookie': auth.setCookieHeader }
      : undefined;
    return jsonResponse(env, body, 200, extraHeaders);
  } catch (err) {
    if (isD1QuotaOrTransientError(err)) {
      logWorkerEvent('warn', 'auth_session_state_d1_transient', { errorCode: 'QUOTA_EXCEEDED' });
      return apiErrorResponse(
        env,
        503,
        'QUOTA_EXCEEDED',
        'Hệ thống đồng bộ đang quá tải tạm thời. Vui lòng thử lại sau.',
        { retryAfterSeconds: 60 },
      );
    }
    logWorkerEvent('error', 'auth_session_state_failed', { errorCode: 'INTERNAL_ERROR' });
    return apiErrorResponse(
      env,
      500,
      'INTERNAL_ERROR',
      'Không thể tải trạng thái đồng bộ của phiên.',
    );
  }
}

export async function handleGoogleStart(
  request: Request,
  env: Env,
  deps?: WorkerDeps,
): Promise<Response> {
  if (request.method.toUpperCase() !== 'GET') {
    return apiErrorResponse(env, 405, 'METHOD_NOT_ALLOWED', 'Phương thức không được hỗ trợ.', {
      headers: { Allow: 'GET' },
    });
  }

  const url = new URL(request.url);
  const returnTo = validateSafeReturnTo(url.searchParams.get('returnTo'));
  const accept = (request.headers.get('Accept') ?? '').toLowerCase();
  const wantsHtmlRedirect = accept.includes('text/html');

  const secure = isSecureRequest(request);
  if (!secure && !isLocalDevOrigin(url)) {
    return apiErrorResponse(
      env,
      400,
      'INVALID_REQUEST',
      'Đăng nhập Google chỉ được phép trên kết nối HTTPS.',
    );
  }

  const credentials = getGoogleCredentials(env);
  if (!env.DB || !credentials) {
    if (wantsHtmlRedirect) {
      const target = appendQueryParam(returnTo, 'auth_error', 'not_configured', ['auth']);
      return new Response(null, { status: 302, headers: buildRedirectHeaders(env, target) });
    }
    return apiErrorResponse(
      env,
      503,
      'AUTH_NOT_CONFIGURED',
      'Đăng nhập Google chưa được cấu hình trên môi trường này.',
    );
  }

  const redirectUri = resolveCanonicalRedirectUri(url, env);
  if (!redirectUri) {
    return apiErrorResponse(
      env,
      400,
      'INVALID_REQUEST',
      'Nguồn yêu cầu không khớp với địa chỉ callback đã cấu hình.',
    );
  }

  const nowMs = (deps?.now ?? Date.now)();
  const rawDeviceId = url.searchParams.get('deviceId')?.trim() ?? '';
  const deviceId =
    rawDeviceId.length > 0 && DeviceIdSchema.safeParse(rawDeviceId).success ? rawDeviceId : null;

  try {
    const ipHash = await getClientIpHash(request);
    const rate = await checkRateLimit(
      env.DB,
      `ip:${ipHash}:auth_start`,
      RATE_LIMITS.AUTH_START.limit,
      RATE_LIMITS.AUTH_START.windowMs,
      nowMs,
    );
    if (!rate.ok) {
      return apiErrorResponse(
        env,
        429,
        'RATE_LIMITED',
        'Bạn thao tác đăng nhập quá nhanh. Vui lòng thử lại sau ít phút.',
        { retryAfterSeconds: rate.retryAfterSeconds },
      );
    }

    const codeVerifier = oauth.generateRandomCodeVerifier();
    const codeChallenge = await oauth.calculatePKCECodeChallenge(codeVerifier);
    const state = randomBase64Url(32);
    const nonce = randomBase64Url(32);
    const bindToken = randomBase64Url(32);
    const stateHash = await sha256Hex(`${state}:${bindToken}`);
    const expiresAtMs = nowMs + OAUTH_STATE_TTL_MS;

    await env.DB.prepare(
      `INSERT INTO oauth_states (
         state_hash,
         code_verifier,
         nonce,
         return_to,
         device_id,
         expires_at_ms,
         created_at_ms
       ) VALUES (?, ?, ?, ?, ?, ?, ?)`,
    )
      .bind(stateHash, codeVerifier, nonce, returnTo, deviceId, expiresAtMs, nowMs)
      .run();

    // Lazy pruning of expired single-use OAuth states.
    if (nowMs % 10 === 0 || Math.random() < 0.1) {
      try {
        await env.DB.prepare('DELETE FROM oauth_states WHERE expires_at_ms < ?').bind(nowMs).run();
      } catch {
        logWorkerEvent('warn', 'oauth_states_prune_failed');
      }
    }

    const adapter = deps?.oidc ?? createGoogleOidcAdapter();
    const authorizationUrl = await adapter.buildAuthorizationUrl({
      clientId: credentials.clientId,
      redirectUri,
      state,
      nonce,
      codeChallenge,
    });

    const bindCookie = serializeCookie(getOauthBindCookieName(request), bindToken, {
      maxAge: Math.floor(OAUTH_STATE_TTL_MS / 1000),
      secure,
      httpOnly: true,
      sameSite: 'Lax',
      path: '/',
    });

    return new Response(null, {
      status: 302,
      headers: buildRedirectHeaders(env, authorizationUrl, [bindCookie]),
    });
  } catch (err) {
    if (isD1QuotaOrTransientError(err)) {
      logWorkerEvent('warn', 'oauth_start_d1_transient', { errorCode: 'QUOTA_EXCEEDED' });
      return apiErrorResponse(
        env,
        503,
        'QUOTA_EXCEEDED',
        'Hệ thống đồng bộ đang quá tải tạm thời. Vui lòng thử lại sau.',
        { retryAfterSeconds: 60 },
      );
    }
    logWorkerEvent('error', 'oauth_start_failed', { errorCode: 'INTERNAL_ERROR' });
    return apiErrorResponse(
      env,
      500,
      'INTERNAL_ERROR',
      'Không thể khởi tạo phiên đăng nhập Google.',
    );
  }
}

export async function handleGoogleCallback(
  request: Request,
  env: Env,
  deps?: WorkerDeps,
): Promise<Response> {
  if (request.method.toUpperCase() !== 'GET') {
    return apiErrorResponse(env, 405, 'METHOD_NOT_ALLOWED', 'Phương thức không được hỗ trợ.', {
      headers: { Allow: 'GET' },
    });
  }

  const url = new URL(request.url);
  const secure = isSecureRequest(request);
  const bindCookieName = getOauthBindCookieName(request);
  const sessionCookieName = getSessionCookieName(request);
  const clearBindCookie = clearCookie(bindCookieName, secure);

  const redirectAuthError = (errorKey: string, returnTo = '/'): Response => {
    const location = appendQueryParam(returnTo, 'auth_error', errorKey, ['auth']);
    return new Response(null, {
      status: 302,
      headers: buildRedirectHeaders(env, location, [clearBindCookie]),
    });
  };

  if (!secure && !isLocalDevOrigin(url)) {
    return apiErrorResponse(
      env,
      400,
      'INVALID_REQUEST',
      'Callback đăng nhập Google chỉ được phép trên kết nối HTTPS.',
      { headers: { 'Set-Cookie': clearBindCookie } },
    );
  }

  const credentials = getGoogleCredentials(env);
  if (!env.DB || !credentials) {
    return redirectAuthError('not_configured');
  }

  const redirectUri = resolveCanonicalRedirectUri(url, env);
  if (!redirectUri) {
    return redirectAuthError('invalid_state');
  }

  const nowMs = (deps?.now ?? Date.now)();

  try {
    const ipHash = await getClientIpHash(request);
    const rate = await checkRateLimit(
      env.DB,
      `ip:${ipHash}:auth_callback`,
      RATE_LIMITS.AUTH_CALLBACK.limit,
      RATE_LIMITS.AUTH_CALLBACK.windowMs,
      nowMs,
    );
    if (!rate.ok) {
      return apiErrorResponse(
        env,
        429,
        'RATE_LIMITED',
        'Quá nhiều yêu cầu xác thực. Vui lòng thử lại sau ít phút.',
        {
          retryAfterSeconds: rate.retryAfterSeconds,
          headers: { 'Set-Cookie': clearBindCookie },
        },
      );
    }

    const cookies = parseCookies(request);
    const bindToken = cookies.get(bindCookieName)?.trim() ?? '';
    const state = url.searchParams.get('state')?.trim() ?? '';
    const providerError = url.searchParams.get('error')?.trim() ?? '';

    if (providerError.length > 0) {
      if (state.length > 0 && bindToken.length > 0 && state.length <= 256 && bindToken.length <= 256) {
        try {
          const orphanHash = await sha256Hex(`${state}:${bindToken}`);
          await env.DB.prepare('DELETE FROM oauth_states WHERE state_hash = ?')
            .bind(orphanHash)
            .run();
        } catch {
          logWorkerEvent('warn', 'oauth_callback_orphan_cleanup_failed');
        }
      }
      const mapped =
        providerError === 'access_denied' ||
        providerError === 'user_cancelled' ||
        providerError === 'consent_required'
          ? 'cancelled'
          : 'provider_error';
      logWorkerEvent('warn', 'oauth_callback_provider_error', { authError: mapped });
      return redirectAuthError(mapped);
    }

    const code = url.searchParams.get('code')?.trim() ?? '';
    if (
      code.length === 0 ||
      state.length === 0 ||
      bindToken.length === 0 ||
      code.length > 2048 ||
      state.length > 256 ||
      bindToken.length > 256
    ) {
      return redirectAuthError('invalid_state');
    }

    // Cryptographically couples both query `state` and HttpOnly bind cookie in a single atomic consume.
    const stateHash = await sha256Hex(`${state}:${bindToken}`);
    const oauthRow = await env.DB.prepare(
      `DELETE FROM oauth_states
       WHERE state_hash = ?
       RETURNING code_verifier, nonce, return_to, device_id, expires_at_ms`,
    )
      .bind(stateHash)
      .first<OauthStateRow>();

    if (!oauthRow || nowMs > oauthRow.expires_at_ms) {
      logWorkerEvent('warn', 'oauth_callback_invalid_state', { authError: 'invalid_state' });
      return redirectAuthError('invalid_state');
    }

    const safeReturnTo = validateSafeReturnTo(oauthRow.return_to);
    const validDeviceId =
      oauthRow.device_id !== null && DeviceIdSchema.safeParse(oauthRow.device_id).success
        ? oauthRow.device_id
        : null;

    let identity: VerifiedGoogleIdentity;
    try {
      const adapter = deps?.oidc ?? createGoogleOidcAdapter();
      identity = await adapter.exchangeAndVerifyCode({
        code,
        codeVerifier: oauthRow.code_verifier,
        expectedNonce: oauthRow.nonce,
        redirectUri,
        clientId: credentials.clientId,
        clientSecret: credentials.clientSecret,
        state,
        rawCallbackSearchParams: url.searchParams,
      });
    } catch (err) {
      if (err instanceof OidcVerificationError && err.reason === 'email_unverified') {
        logWorkerEvent('warn', 'oauth_callback_email_unverified', {
          authError: 'email_unverified',
        });
        return redirectAuthError('email_unverified', safeReturnTo);
      }
      const failure = classifyOidcExchangeFailure(err);
      logWorkerEvent('warn', 'oauth_callback_exchange_failed', {
        authError: 'provider_error',
        reason: failure.reason,
        ...(failure.oauthErrorCode ? { errorCode: failure.oauthErrorCode } : {}),
        ...(failure.httpStatus !== undefined ? { statusCode: failure.httpStatus } : {}),
      });
      return redirectAuthError('provider_error', safeReturnTo);
    }

    if (!identity.emailVerified) {
      logWorkerEvent('warn', 'oauth_callback_email_unverified', { authError: 'email_unverified' });
      return redirectAuthError('email_unverified', safeReturnTo);
    }

    const normalizedSub = identity.sub.trim();
    const normalizedEmail = identity.email.trim().toLowerCase();
    if (
      normalizedSub.length === 0 ||
      normalizedSub.length > 255 ||
      !AuthUserProfileSchema.shape.email.safeParse(normalizedEmail).success
    ) {
      logWorkerEvent('warn', 'oauth_callback_invalid_identity', { authError: 'provider_error' });
      return redirectAuthError('provider_error', safeReturnTo);
    }

    if (!isEmailAllowedInPreview(normalizedEmail, env)) {
      logWorkerEvent('warn', 'oauth_callback_preview_denied', {
        authError: 'preview_not_allowed',
      });
      return redirectAuthError('preview_not_allowed', safeReturnTo);
    }

    const displayName = sanitizeDisplayName(identity.displayName);
    const avatarUrl = sanitizeAvatarUrl(identity.avatarUrl);
    const candidateUserId = crypto.randomUUID();

    const userRow = await env.DB.prepare(
      `INSERT INTO users (
         id,
         provider,
         provider_sub,
         email,
         email_verified,
         display_name,
         avatar_url,
         created_at_ms,
         updated_at_ms
       ) VALUES (?, 'google', ?, ?, 1, ?, ?, ?, ?)
       ON CONFLICT(provider, provider_sub) DO UPDATE SET
         email = excluded.email,
         email_verified = 1,
         display_name = excluded.display_name,
         avatar_url = excluded.avatar_url,
         updated_at_ms = excluded.updated_at_ms
       RETURNING id`,
    )
      .bind(
        candidateUserId,
        normalizedSub,
        normalizedEmail,
        displayName,
        avatarUrl,
        nowMs,
        nowMs,
      )
      .first<UserIdRow>();

    if (!userRow) {
      throw new Error('User upsert returned no id');
    }

    const userId = userRow.id;
    const { ttlMs, idleMs } = getSessionConfig(env);
    const sessionToken = randomBase64Url(32);
    const sessionTokenHash = await sha256Hex(sessionToken);
    const expiresAtMs = nowMs + ttlMs;
    const idleExpiresAtMs = Math.min(expiresAtMs, nowMs + idleMs);
    const rawUserAgent = request.headers.get('User-Agent')?.trim() ?? '';
    const userAgentShort =
      rawUserAgent.length > 0 ? stripControlChars(rawUserAgent).slice(0, 160) : null;

    const statements: D1PreparedStatement[] = [
      env.DB.prepare(
        `INSERT OR IGNORE INTO user_sync_state (
           user_id,
           current_rev,
           min_valid_rev,
           active_record_count,
           approx_bytes,
           last_compacted_at_ms,
           updated_at_ms
         ) VALUES (?, 0, 0, 0, 0, NULL, ?)`,
      ).bind(userId, nowMs),
      env.DB.prepare(
        `INSERT INTO sessions (
           token_hash,
           user_id,
           device_id,
           user_agent_short,
           created_at_ms,
           last_seen_at_ms,
           idle_expires_at_ms,
           expires_at_ms
         ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)`,
      ).bind(
        sessionTokenHash,
        userId,
        validDeviceId,
        userAgentShort,
        nowMs,
        nowMs,
        idleExpiresAtMs,
        expiresAtMs,
      ),
    ];

    if (validDeviceId) {
      statements.push(
        env.DB.prepare(
          `INSERT INTO user_devices (user_id, device_id, label, first_seen_at_ms, last_seen_at_ms)
           VALUES (?, ?, NULL, ?, ?)
           ON CONFLICT(user_id, device_id) DO UPDATE SET
             last_seen_at_ms = excluded.last_seen_at_ms`,
        ).bind(userId, validDeviceId, nowMs, nowMs),
      );
    }

    const priorSessionToken = cookies.get(sessionCookieName)?.trim() ?? '';
    if (OPAQUE_TOKEN_RE.test(priorSessionToken)) {
      const priorHash = await sha256Hex(priorSessionToken);
      statements.push(env.DB.prepare('DELETE FROM sessions WHERE token_hash = ?').bind(priorHash));
    }

    await env.DB.batch(statements);

    const sessionCookie = serializeCookie(sessionCookieName, sessionToken, {
      maxAge: Math.max(1, Math.floor(ttlMs / 1000)),
      secure,
      httpOnly: true,
      sameSite: 'Lax',
      path: '/',
    });

    const destination = appendQueryParam(safeReturnTo, 'auth', 'signed_in', ['auth_error']);
    const userIdHash = (await sha256Hex(userId)).slice(0, 8);
    logWorkerEvent('info', 'oauth_callback_signed_in', {
      userIdHash,
      hasDeviceId: validDeviceId !== null,
    });

    return new Response(null, {
      status: 302,
      headers: buildRedirectHeaders(env, destination, [clearBindCookie, sessionCookie]),
    });
  } catch (err) {
    if (isD1QuotaOrTransientError(err)) {
      logWorkerEvent('warn', 'oauth_callback_d1_transient', { errorCode: 'QUOTA_EXCEEDED' });
      return redirectAuthError('provider_error');
    }
    logWorkerEvent('error', 'oauth_callback_failed', { errorCode: 'INTERNAL_ERROR' });
    return redirectAuthError('provider_error');
  }
}

export async function handleLogout(
  request: Request,
  env: Env,
  deps?: WorkerDeps,
): Promise<Response> {
  if (request.method.toUpperCase() !== 'POST') {
    return apiErrorResponse(env, 405, 'METHOD_NOT_ALLOWED', 'Phương thức không được hỗ trợ.', {
      headers: { Allow: 'POST' },
    });
  }

  const csrf = verifyCsrfForMutation(request);
  if (!csrf.ok) {
    return apiErrorResponse(env, 403, 'CSRF_INVALID', csrf.message);
  }

  const secure = isSecureRequest(request);
  const cookieName = getSessionCookieName(request);
  const clearSessionCookie = clearCookie(cookieName, secure);
  const rawToken = parseCookies(request).get(cookieName)?.trim() ?? '';
  const revokeAll = new URL(request.url).searchParams.get('all') === '1';
  const nowMs = (deps?.now ?? Date.now)();

  if (OPAQUE_TOKEN_RE.test(rawToken) && env.DB) {
    try {
      const tokenHash = await sha256Hex(rawToken);
      if (revokeAll) {
        const sessionRow = await env.DB.prepare(
          `SELECT user_id, idle_expires_at_ms, expires_at_ms
           FROM sessions
           WHERE token_hash = ?
           LIMIT 1`,
        )
          .bind(tokenHash)
          .first<LogoutSessionRow>();

        if (sessionRow) {
          if (nowMs < sessionRow.expires_at_ms && nowMs < sessionRow.idle_expires_at_ms) {
            await env.DB.prepare('DELETE FROM sessions WHERE user_id = ?')
              .bind(sessionRow.user_id)
              .run();
          } else {
            await env.DB.prepare('DELETE FROM sessions WHERE token_hash = ?')
              .bind(tokenHash)
              .run();
          }
        }
      } else {
        await env.DB.prepare('DELETE FROM sessions WHERE token_hash = ?').bind(tokenHash).run();
      }
    } catch (err) {
      if (isD1QuotaOrTransientError(err)) {
        logWorkerEvent('warn', 'auth_logout_d1_transient', { errorCode: 'QUOTA_EXCEEDED' });
        return apiErrorResponse(
          env,
          503,
          'QUOTA_EXCEEDED',
          'Không thể thu hồi phiên trên máy chủ do quá tải tạm thời. Cookie trình duyệt đã được xóa.',
          { retryAfterSeconds: 60, headers: { 'Set-Cookie': clearSessionCookie } },
        );
      }
      logWorkerEvent('error', 'auth_logout_failed', { errorCode: 'INTERNAL_ERROR' });
      return apiErrorResponse(
        env,
        500,
        'INTERNAL_ERROR',
        'Không thể thu hồi phiên trên máy chủ. Cookie trình duyệt đã được xóa.',
        { headers: { 'Set-Cookie': clearSessionCookie } },
      );
    }
  }

  const body: AuthLogoutResponse = {
    loggedOut: true,
    serverTimeMs: nowMs,
  };
  return jsonResponse(env, body, 200, { 'Set-Cookie': clearSessionCookie });
}
