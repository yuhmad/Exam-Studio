// @vitest-environment node
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  API_ROUTES,
  ApiErrorResponseSchema,
  AuthLogoutResponseSchema,
  AuthSessionResponseSchema,
  SYNC_CUSTOM_HEADER,
  SYNC_CUSTOM_HEADER_VALUE,
} from '../../shared/sync-contract';
import { exportJWK, generateKeyPair, SignJWT } from 'jose';
import {
  createGoogleOidcAdapter,
  inspectGoogleAuthConfig,
  isEmailAllowedInPreview,
  resetGoogleOidcCachesForTests,
  validateSafeReturnTo,
} from '../../worker/auth';
import { sha256Hex } from '../../worker/http';
import { createWorkerHandler } from '../../worker/index';
import type { Env } from '../../worker/types';
import {
  createD1TestHarness,
  createTestClock,
  createTestEnv,
  createTestRsaOidcAdapter,
  extractCookieValue,
  findSetCookie,
  performGoogleSignIn,
  SYNTHETIC_ALICE,
  SYNTHETIC_BOB,
  TEST_ORIGIN,
  type D1TestHarness,
  type TestClock,
  type TestRsaOidcAdapter,
} from './d1TestHarness';

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

function assertHardenedHostCookie(setCookie: string, expectedName: string): void {
  expect(setCookie.startsWith(`${expectedName}=`)).toBe(true);
  expect(setCookie).toContain('HttpOnly');
  expect(setCookie).toContain('Secure');
  expect(setCookie).toContain('SameSite=Lax');
  expect(setCookie).toContain('Path=/');
  expect(setCookie).not.toMatch(/;\s*Domain=/i);
}

describe('Worker Auth, Session & Routing Integration', () => {
  let harness: D1TestHarness;
  let clock: TestClock;
  let oidc: TestRsaOidcAdapter;
  let handler: ReturnType<typeof createWorkerHandler>;
  let env: Env;
  let ipCounter = 1;

  const nextIp = (): string => {
    ipCounter += 1;
    return `203.0.113.${(ipCounter % 250) + 1}`;
  };

  beforeEach(async () => {
    harness = createD1TestHarness();
    clock = createTestClock('2026-06-01T00:00:00.000Z');
    oidc = await createTestRsaOidcAdapter({ now: clock.now });
    handler = createWorkerHandler({ oidc: oidc.adapter, now: clock.now });
    env = createTestEnv(harness.db);
  });

  afterEach(() => {
    vi.restoreAllMocks();
    harness.close();
  });

  it('serves unauthenticated GET /api/auth/session with 0 D1 queries and strict headers', async () => {
    harness.resetStats();

    const response = await handler.fetch(
      new Request(`${TEST_ORIGIN}${API_ROUTES.AUTH_SESSION}`, { method: 'GET' }),
      env,
    );

    expect(response.status).toBe(200);
    expect(harness.stats.totalQueries).toBe(0);
    expect(harness.stats.readQueries).toBe(0);
    expect(response.headers.get('Cache-Control')).toBe(
      'no-store, no-cache, must-revalidate, private',
    );
    expect(response.headers.get('Vary')).toBe('Cookie');
    expect(response.headers.get('Access-Control-Allow-Origin')).toBeNull();
    expect(response.headers.get('Access-Control-Allow-Credentials')).toBeNull();

    const body = AuthSessionResponseSchema.parse(await response.json());
    expect(body.authenticated).toBe(false);
    expect(body.user).toBeNull();
    expect(body.authConfigured).toBe(true);
    expect(body.appEnv).toBe('preview');
  });

  it('fails closed on GET /api/auth/google/start when secrets are absent or template placeholders', async () => {
    const unconfiguredEnvs: Env[] = [
      createTestEnv(harness.db, { GOOGLE_CLIENT_ID: undefined, GOOGLE_CLIENT_SECRET: undefined }),
      createTestEnv(harness.db, { GOOGLE_CLIENT_ID: '', GOOGLE_CLIENT_SECRET: '   ' }),
      createTestEnv(harness.db, {
        GOOGLE_CLIENT_ID: 'your-google-oauth-client-id.apps.googleusercontent.com',
        GOOGLE_CLIENT_SECRET: 'your-google-oauth-client-secret',
      }),
      createTestEnv(harness.db, {
        GOOGLE_CLIENT_ID: '<replace-me>',
        GOOGLE_CLIENT_SECRET: 'changeme',
      }),
    ];

    for (const badEnv of unconfiguredEnvs) {
      const jsonRes = await handler.fetch(
        new Request(`${TEST_ORIGIN}${API_ROUTES.AUTH_GOOGLE_START}`, {
          method: 'GET',
          headers: { Accept: 'application/json' },
        }),
        badEnv,
      );
      expect(jsonRes.status).toBe(503);
      const errBody = ApiErrorResponseSchema.parse(await jsonRes.json());
      expect(errBody.error.code).toBe('AUTH_NOT_CONFIGURED');

      const htmlRes = await handler.fetch(
        new Request(`${TEST_ORIGIN}${API_ROUTES.AUTH_GOOGLE_START}`, {
          method: 'GET',
          headers: { Accept: 'text/html,application/xhtml+xml' },
        }),
        badEnv,
      );
      expect(htmlRes.status).toBe(302);
      expect(htmlRes.headers.get('Location')).toBe('/?auth_error=not_configured');
    }

    const row = harness.rawDb.prepare('SELECT COUNT(*) AS cnt FROM oauth_states').get() as {
      cnt: number;
    };
    expect(row.cnt).toBe(0);
  });

  it('starts OAuth with hashed state+bindToken, hardened __Host-es_oauth_bind cookie, and PKCE S256', async () => {
    const response = await handler.fetch(
      new Request(
        `${TEST_ORIGIN}${API_ROUTES.AUTH_GOOGLE_START}?returnTo=${encodeURIComponent('/subject/it3190/practice')}&deviceId=device-alice-01`,
        {
          method: 'GET',
          headers: { Accept: 'text/html', 'CF-Connecting-IP': nextIp() },
        },
      ),
      env,
    );

    expect(response.status).toBe(302);
    const locationRaw = response.headers.get('Location') ?? '';
    const authUrl = new URL(locationRaw);
    expect(authUrl.origin).toBe('https://accounts.google.com');
    expect(authUrl.searchParams.get('scope')).toBe('openid email profile');
    expect(authUrl.searchParams.get('code_challenge_method')).toBe('S256');
    expect(authUrl.searchParams.get('response_type')).toBe('code');

    const state = authUrl.searchParams.get('state') ?? '';
    const nonce = authUrl.searchParams.get('nonce') ?? '';
    const challenge = authUrl.searchParams.get('code_challenge') ?? '';
    expect(state.length).toBeGreaterThanOrEqual(32);
    expect(nonce.length).toBeGreaterThanOrEqual(32);
    expect(challenge.length).toBeGreaterThanOrEqual(32);

    const bindSetCookie = findSetCookie(response, '__Host-es_oauth_bind');
    expect(bindSetCookie).toBeDefined();
    assertHardenedHostCookie(bindSetCookie!, '__Host-es_oauth_bind');
    const bindToken = extractCookieValue(bindSetCookie!);
    expect(bindToken.length).toBeGreaterThanOrEqual(32);

    const expectedHash = await sha256Hex(`${state}:${bindToken}`);
    const rows = harness.rawDb.prepare('SELECT * FROM oauth_states').all() as Array<
      Record<string, unknown>
    >;
    expect(rows).toHaveLength(1);
    expect(rows[0]?.state_hash).toBe(expectedHash);
    expect(rows[0]?.return_to).toBe('/subject/it3190/practice');

    const serializedDbRow = JSON.stringify(rows[0]);
    expect(serializedDbRow).not.toContain(state);
    expect(serializedDbRow).not.toContain(bindToken);
  });

  it('clamps open-redirect and unsafe returnTo values safely to /', async () => {
    const unsafeTargets = [
      '//evil.com',
      'https://evil.com',
      '/\\evil.com',
      '/%2f/evil.com',
      'javascript:alert(1)',
      '/api/account/export',
    ];

    for (const target of unsafeTargets) {
      expect(validateSafeReturnTo(target)).toBe('/');
      const result = await performGoogleSignIn({
        handler,
        env,
        oidc,
        returnTo: target,
        profile: SYNTHETIC_ALICE,
        clientIp: nextIp(),
      });
      expect(result.callbackResponse.status).toBe(302);
      expect(result.callbackLocation).toBe('/?auth=signed_in');
    }

    expect(validateSafeReturnTo('/subject/it3190/practice?tab=quiz#top')).toBe(
      '/subject/it3190/practice?tab=quiz#top',
    );
  });

  it('blocks callback Login CSRF when __Host-es_oauth_bind cookie is missing or mismatched', async () => {
    for (const cookieHeader of [null, '__Host-es_oauth_bind=forged-attacker-bind-token-value-123456']) {
      const ip = nextIp();
      const startRes = await handler.fetch(
        new Request(`${TEST_ORIGIN}${API_ROUTES.AUTH_GOOGLE_START}`, {
          method: 'GET',
          headers: { 'CF-Connecting-IP': ip },
        }),
        env,
      );
      const state = new URL(startRes.headers.get('Location') ?? '').searchParams.get('state') ?? '';
      const callbackUrl = new URL(API_ROUTES.AUTH_GOOGLE_CALLBACK, TEST_ORIGIN);
      callbackUrl.searchParams.set('code', 'syn-csrf-code');
      callbackUrl.searchParams.set('state', state);

      const headers = new Headers({ 'CF-Connecting-IP': ip });
      if (cookieHeader) {
        headers.set('Cookie', cookieHeader);
      }

      const callbackRes = await handler.fetch(new Request(callbackUrl, { headers }), env);
      expect(callbackRes.status).toBe(302);
      expect(callbackRes.headers.get('Location')).toBe('/?auth_error=invalid_state');
      expect(findSetCookie(callbackRes, '__Host-es_session')).toBeUndefined();
    }

    const userCount = (
      harness.rawDb.prepare('SELECT COUNT(*) AS cnt FROM users').get() as { cnt: number }
    ).cnt;
    const sessionCount = (
      harness.rawDb.prepare('SELECT COUNT(*) AS cnt FROM sessions').get() as { cnt: number }
    ).cnt;
    expect(userCount).toBe(0);
    expect(sessionCount).toBe(0);
  });

  it('completes valid callback with internal UUID, SHA-256 hashed session token, cleared bind cookie, and safe redirect', async () => {
    const signIn = await performGoogleSignIn({
      handler,
      env,
      oidc,
      profile: SYNTHETIC_ALICE,
      returnTo: '/subject/it3180/practice',
      deviceId: 'device-alice-main-01',
      clientIp: nextIp(),
    });

    expect(signIn.callbackResponse.status).toBe(302);
    expect(signIn.callbackLocation).toBe('/subject/it3180/practice?auth=signed_in');
    expect(signIn.sessionToken).not.toBeNull();

    const sessionSetCookie = findSetCookie(signIn.callbackResponse, '__Host-es_session');
    expect(sessionSetCookie).toBeDefined();
    assertHardenedHostCookie(sessionSetCookie!, '__Host-es_session');

    const clearedBindCookie = findSetCookie(signIn.callbackResponse, '__Host-es_oauth_bind');
    expect(clearedBindCookie).toBeDefined();
    expect(clearedBindCookie).toContain('Max-Age=0');

    const expectedTokenHash = await sha256Hex(signIn.sessionToken!);
    const sessionRows = harness.rawDb.prepare('SELECT * FROM sessions').all() as Array<
      Record<string, unknown>
    >;
    expect(sessionRows).toHaveLength(1);
    expect(sessionRows[0]?.token_hash).toBe(expectedTokenHash);
    expect(JSON.stringify(sessionRows[0])).not.toContain(signIn.sessionToken!);

    const sessionRes = await handler.fetch(
      new Request(`${TEST_ORIGIN}${API_ROUTES.AUTH_SESSION}`, {
        headers: { Cookie: signIn.sessionCookieHeader! },
      }),
      env,
    );
    expect(sessionRes.status).toBe(200);
    const body = AuthSessionResponseSchema.parse(await sessionRes.json());
    expect(body.authenticated).toBe(true);
    if (body.authenticated) {
      expect(body.user.userId).toMatch(UUID_RE);
      expect(body.user.userId).not.toBe(SYNTHETIC_ALICE.email);
      expect(body.user.userId).not.toBe(SYNTHETIC_ALICE.sub);
      expect(body.user.email).toBe(SYNTHETIC_ALICE.email);
      expect(body.user.emailVerified).toBe(true);
      expect(body.session.deviceId).toBe('device-alice-main-01');
    }
  });

  it('preserves internal users.id when the same Google sub changes email', async () => {
    const first = await performGoogleSignIn({
      handler,
      env,
      oidc,
      profile: { ...SYNTHETIC_ALICE, email: 'alice@example.com' },
      clientIp: nextIp(),
    });
    const firstSession = AuthSessionResponseSchema.parse(
      await (
        await handler.fetch(
          new Request(`${TEST_ORIGIN}${API_ROUTES.AUTH_SESSION}`, {
            headers: { Cookie: first.sessionCookieHeader! },
          }),
          env,
        )
      ).json(),
    );

    const second = await performGoogleSignIn({
      handler,
      env,
      oidc,
      profile: { ...SYNTHETIC_ALICE, email: 'alice.renamed@example.com' },
      clientIp: nextIp(),
    });
    const secondSession = AuthSessionResponseSchema.parse(
      await (
        await handler.fetch(
          new Request(`${TEST_ORIGIN}${API_ROUTES.AUTH_SESSION}`, {
            headers: { Cookie: second.sessionCookieHeader! },
          }),
          env,
        )
      ).json(),
    );

    expect(firstSession.authenticated).toBe(true);
    expect(secondSession.authenticated).toBe(true);
    if (firstSession.authenticated && secondSession.authenticated) {
      expect(secondSession.user.userId).toBe(firstSession.user.userId);
      expect(secondSession.user.email).toBe('alice.renamed@example.com');
    }

    const userCount = (
      harness.rawDb.prepare('SELECT COUNT(*) AS cnt FROM users').get() as { cnt: number }
    ).cnt;
    expect(userCount).toBe(1);
  });

  it('rejects authorization-code/state replay on second callback attempt', async () => {
    const ip = nextIp();
    const first = await performGoogleSignIn({
      handler,
      env,
      oidc,
      profile: SYNTHETIC_ALICE,
      clientIp: ip,
    });
    expect(first.callbackLocation).toBe('/?auth=signed_in');
    expect(oidc.exchangeCalls).toHaveLength(1);

    const replayUrl = new URL(API_ROUTES.AUTH_GOOGLE_CALLBACK, TEST_ORIGIN);
    replayUrl.searchParams.set('code', first.code);
    replayUrl.searchParams.set('state', first.state);

    const replayRes = await handler.fetch(
      new Request(replayUrl, {
        headers: {
          Cookie: first.bindCookieHeader,
          'CF-Connecting-IP': ip,
        },
      }),
      env,
    );
    expect(replayRes.status).toBe(302);
    expect(replayRes.headers.get('Location')).toBe('/?auth_error=invalid_state');
    expect(findSetCookie(replayRes, '__Host-es_session')).toBeUndefined();
    expect(oidc.exchangeCalls).toHaveLength(1);

    const sessionCount = (
      harness.rawDb.prepare('SELECT COUNT(*) AS cnt FROM sessions').get() as { cnt: number }
    ).cnt;
    expect(sessionCount).toBe(1);
  });

  it('rejects expired oauth_states after 10 minutes', async () => {
    const ip = nextIp();
    const startRes = await handler.fetch(
      new Request(`${TEST_ORIGIN}${API_ROUTES.AUTH_GOOGLE_START}`, {
        headers: { 'CF-Connecting-IP': ip },
      }),
      env,
    );
    const state = new URL(startRes.headers.get('Location') ?? '').searchParams.get('state') ?? '';
    const bindToken = extractCookieValue(findSetCookie(startRes, '__Host-es_oauth_bind')!);

    clock.advanceMs(10 * 60 * 1000 + 1);

    const callbackUrl = new URL(API_ROUTES.AUTH_GOOGLE_CALLBACK, TEST_ORIGIN);
    callbackUrl.searchParams.set('code', 'syn-expired-state-code');
    callbackUrl.searchParams.set('state', state);

    const callbackRes = await handler.fetch(
      new Request(callbackUrl, {
        headers: {
          Cookie: `__Host-es_oauth_bind=${bindToken}`,
          'CF-Connecting-IP': ip,
        },
      }),
      env,
    );
    expect(callbackRes.status).toBe(302);
    expect(callbackRes.headers.get('Location')).toBe('/?auth_error=invalid_state');
    expect(findSetCookie(callbackRes, '__Host-es_session')).toBeUndefined();
  });

  it.each([
    {
      label: 'wrong nonce',
      override: { nonce: 'wrong-nonce-value' },
      expectedError: 'provider_error',
    },
    {
      label: 'wrong audience',
      override: { aud: 'other-client.apps.googleusercontent.com' },
      expectedError: 'provider_error',
    },
    {
      label: 'wrong issuer',
      override: { iss: 'https://evil-issuer.example' },
      expectedError: 'provider_error',
    },
    {
      label: 'unverified email',
      override: { email_verified: false },
      expectedError: 'email_unverified',
    },
    {
      label: 'expired ID token',
      override: { iat: Math.floor(Date.parse('2026-06-01T00:00:00.000Z') / 1000) - 600, exp: Math.floor(Date.parse('2026-06-01T00:00:00.000Z') / 1000) - 60 },
      expectedError: 'provider_error',
    },
    {
      label: 'wrong algorithm HS256',
      override: { alg: 'HS256' as const },
      expectedError: 'provider_error',
    },
    {
      label: 'untrusted RS256 signing key',
      override: { useUntrustedRsaKey: true },
      expectedError: 'provider_error',
    },
  ])('rejects ID token with $label via real RS256 verifier', async ({ override, expectedError }) => {
    const result = await performGoogleSignIn({
      handler,
      env,
      oidc,
      profile: { ...SYNTHETIC_ALICE, ...override },
      clientIp: nextIp(),
    });

    expect(result.callbackResponse.status).toBe(302);
    expect(result.callbackLocation).toBe(`/?auth_error=${expectedError}`);
    expect(result.sessionToken).toBeNull();

    const usersCount = (
      harness.rawDb.prepare('SELECT COUNT(*) AS cnt FROM users').get() as { cnt: number }
    ).cnt;
    const sessionsCount = (
      harness.rawDb.prepare('SELECT COUNT(*) AS cnt FROM sessions').get() as { cnt: number }
    ).cnt;
    expect(usersCount).toBe(0);
    expect(sessionsCount).toBe(0);
  });

  it('enforces PREVIEW_ALLOWED_EMAILS allowlist and emits X-Robots-Tag in preview mode', async () => {
    const previewEnv = createTestEnv(harness.db, {
      APP_ENV: 'preview',
      PREVIEW_ALLOWED_EMAILS: 'alice@example.com',
    });

    const denied = await performGoogleSignIn({
      handler,
      env: previewEnv,
      oidc,
      profile: SYNTHETIC_BOB,
      clientIp: nextIp(),
    });
    expect(denied.callbackResponse.status).toBe(302);
    expect(denied.callbackLocation).toBe('/?auth_error=preview_not_allowed');
    expect(denied.callbackResponse.headers.get('X-Robots-Tag')).toBe('noindex, nofollow');
    expect(denied.sessionToken).toBeNull();
    expect(
      (harness.rawDb.prepare('SELECT COUNT(*) AS cnt FROM users').get() as { cnt: number }).cnt,
    ).toBe(0);
    expect(
      (harness.rawDb.prepare('SELECT COUNT(*) AS cnt FROM sessions').get() as { cnt: number }).cnt,
    ).toBe(0);

    const allowed = await performGoogleSignIn({
      handler,
      env: previewEnv,
      oidc,
      profile: SYNTHETIC_ALICE,
      clientIp: nextIp(),
    });
    expect(allowed.callbackResponse.status).toBe(302);
    expect(allowed.callbackLocation).toBe('/?auth=signed_in');
    expect(allowed.callbackResponse.headers.get('X-Robots-Tag')).toBe('noindex, nofollow');

    const sessionRes = await handler.fetch(
      new Request(`${TEST_ORIGIN}${API_ROUTES.AUTH_SESSION}`, {
        headers: { Cookie: allowed.sessionCookieHeader! },
      }),
      previewEnv,
    );
    expect(sessionRes.headers.get('X-Robots-Tag')).toBe('noindex, nofollow');
    expect((await sessionRes.json()).authenticated).toBe(true);
  });

  it('does not block student Google sign-in with PREVIEW_ALLOWED_EMAILS when APP_ENV is production or unset (Wave R5)', async () => {
    const previewEnv = createTestEnv(harness.db, {
      APP_ENV: 'preview',
      PREVIEW_ALLOWED_EMAILS: 'only-alice@example.com',
    });
    const prodEnv = createTestEnv(harness.db, {
      APP_ENV: 'production',
      PREVIEW_ALLOWED_EMAILS: 'only-alice@example.com',
    });
    const unsetEnv = createTestEnv(harness.db, {
      APP_ENV: undefined,
      PREVIEW_ALLOWED_EMAILS: 'only-alice@example.com',
    });

    expect(isEmailAllowedInPreview(SYNTHETIC_BOB.email, previewEnv)).toBe(false);
    expect(isEmailAllowedInPreview(SYNTHETIC_BOB.email, prodEnv)).toBe(true);
    expect(isEmailAllowedInPreview(SYNTHETIC_BOB.email, unsetEnv)).toBe(true);

    // Preview still blocks unlisted synthetic account.
    const deniedInPreview = await performGoogleSignIn({
      handler,
      env: previewEnv,
      oidc,
      profile: SYNTHETIC_BOB,
      clientIp: nextIp(),
    });
    expect(deniedInPreview.callbackResponse.status).toBe(302);
    expect(deniedInPreview.callbackLocation).toBe('/?auth_error=preview_not_allowed');
    expect(deniedInPreview.sessionToken).toBeNull();

    // Production ignores PREVIEW_ALLOWED_EMAILS even when accidentally populated.
    const allowedInProd = await performGoogleSignIn({
      handler,
      env: prodEnv,
      oidc,
      profile: SYNTHETIC_BOB,
      clientIp: nextIp(),
    });
    expect(allowedInProd.callbackResponse.status).toBe(302);
    expect(allowedInProd.callbackLocation).toBe('/?auth=signed_in');
    expect(allowedInProd.callbackResponse.headers.get('X-Robots-Tag')).toBeNull();
    expect(allowedInProd.sessionToken).not.toBeNull();

    const startLocation = new URL(allowedInProd.startResponse.headers.get('Location') ?? '');
    expect(startLocation.searchParams.get('scope')).toBe('openid email profile');

    const sessionRes = await handler.fetch(
      new Request(`${TEST_ORIGIN}${API_ROUTES.AUTH_SESSION}`, {
        headers: { Cookie: allowedInProd.sessionCookieHeader! },
      }),
      prodEnv,
    );
    expect(sessionRes.status).toBe(200);
    expect(sessionRes.headers.get('X-Robots-Tag')).toBeNull();
    const body = AuthSessionResponseSchema.parse(await sessionRes.json());
    expect(body.authenticated).toBe(true);
    if (body.authenticated) {
      expect(body.appEnv).toBe('production');
      expect(body.user.email).toBe(SYNTHETIC_BOB.email);
    }
  });

  it('manages sliding idle refresh (>24h), token rotation (>50% idle), idle TTL (7d), and absolute TTL (14d)', async () => {
    const startMs = clock.now();
    const signIn = await performGoogleSignIn({
      handler,
      env,
      oidc,
      profile: SYNTHETIC_ALICE,
      clientIp: nextIp(),
    });
    const initialToken = signIn.sessionToken!;
    const initialHash = await sha256Hex(initialToken);

    // 1. Advance 25h (>24h, still >50% of 7d idle window left): refreshes idle_expires_at_ms without rotating token.
    clock.advanceHours(25);
    const touchRes = await handler.fetch(
      new Request(`${TEST_ORIGIN}${API_ROUTES.AUTH_SESSION}`, {
        headers: { Cookie: `__Host-es_session=${initialToken}` },
      }),
      env,
    );
    expect(touchRes.status).toBe(200);
    expect(findSetCookie(touchRes, '__Host-es_session')).toBeUndefined();
    const touchedRow = harness.rawDb
      .prepare('SELECT token_hash, idle_expires_at_ms, last_seen_at_ms FROM sessions')
      .get() as { token_hash: string; idle_expires_at_ms: number; last_seen_at_ms: number };
    expect(touchedRow.token_hash).toBe(initialHash);
    expect(touchedRow.last_seen_at_ms).toBe(clock.now());
    expect(touchedRow.idle_expires_at_ms).toBe(clock.now() + 7 * 86_400_000);
    expect(touchedRow.idle_expires_at_ms).toBeGreaterThan(startMs + 7 * 86_400_000);

    // 2. Advance 3.6 days so remaining idle (3.4d) <= 50% of 7d (3.5d): rotates token_hash and invalidates old token.
    clock.advanceHours(Math.ceil(3.6 * 24));
    const rotateRes = await handler.fetch(
      new Request(`${TEST_ORIGIN}${API_ROUTES.AUTH_SESSION}`, {
        headers: { Cookie: `__Host-es_session=${initialToken}` },
      }),
      env,
    );
    expect(rotateRes.status).toBe(200);
    const rotatedSetCookie = findSetCookie(rotateRes, '__Host-es_session');
    expect(rotatedSetCookie).toBeDefined();
    assertHardenedHostCookie(rotatedSetCookie!, '__Host-es_session');
    const rotatedToken = extractCookieValue(rotatedSetCookie!);
    expect(rotatedToken).not.toBe(initialToken);

    const rotatedRow = harness.rawDb.prepare('SELECT token_hash FROM sessions').get() as {
      token_hash: string;
    };
    expect(rotatedRow.token_hash).toBe(await sha256Hex(rotatedToken));

    // Old token is rejected immediately.
    const staleSyncRes = await handler.fetch(
      new Request(`${TEST_ORIGIN}${API_ROUTES.SYNC_PULL}?cursor=0`, {
        headers: { Cookie: `__Host-es_session=${initialToken}` },
      }),
      env,
    );
    expect(staleSyncRes.status).toBe(401);

    // Rotated token succeeds.
    const validRes = await handler.fetch(
      new Request(`${TEST_ORIGIN}${API_ROUTES.AUTH_SESSION}`, {
        headers: { Cookie: `__Host-es_session=${rotatedToken}` },
      }),
      env,
    );
    expect((await validRes.json()).authenticated).toBe(true);

    // 3. Idle TTL expiry (>7d with no activity) invalidates session on both sync and session endpoints.
    const idleA = await performGoogleSignIn({
      handler,
      env,
      oidc,
      profile: SYNTHETIC_ALICE,
      clientIp: nextIp(),
    });
    const idleB = await performGoogleSignIn({
      handler,
      env,
      oidc,
      profile: SYNTHETIC_ALICE,
      clientIp: nextIp(),
    });
    clock.advanceMs(7 * 86_400_000 + 1000);

    const idleSyncRes = await handler.fetch(
      new Request(`${TEST_ORIGIN}${API_ROUTES.SYNC_PULL}?cursor=0`, {
        headers: { Cookie: idleA.sessionCookieHeader! },
      }),
      env,
    );
    expect(idleSyncRes.status).toBe(401);

    const idleSessionRes = await handler.fetch(
      new Request(`${TEST_ORIGIN}${API_ROUTES.AUTH_SESSION}`, {
        headers: { Cookie: idleB.sessionCookieHeader! },
      }),
      env,
    );
    expect(idleSessionRes.status).toBe(200);
    expect((await idleSessionRes.json()).authenticated).toBe(false);
    expect(findSetCookie(idleSessionRes, '__Host-es_session')).toContain('Max-Age=0');

    // 4. Absolute TTL expiry (>14d even with regular touches and rotations).
    const absSignIn = await performGoogleSignIn({
      handler,
      env,
      oidc,
      profile: SYNTHETIC_ALICE,
      clientIp: nextIp(),
    });
    let currentToken = absSignIn.sessionToken!;
    for (let step = 0; step < 6; step += 1) {
      clock.advanceDays(2);
      const keepAlive = await handler.fetch(
        new Request(`${TEST_ORIGIN}${API_ROUTES.AUTH_SESSION}`, {
          headers: { Cookie: `__Host-es_session=${currentToken}` },
        }),
        env,
      );
      expect((await keepAlive.json()).authenticated).toBe(true);
      const refreshed = findSetCookie(keepAlive, '__Host-es_session');
      if (refreshed) {
        currentToken = extractCookieValue(refreshed);
      }
    }

    // Now at day 12; advance 2 days + 1s to cross absolute 14d ceiling.
    clock.advanceMs(2 * 86_400_000 + 1000);
    const absSyncRes = await handler.fetch(
      new Request(`${TEST_ORIGIN}${API_ROUTES.SYNC_PULL}?cursor=0`, {
        headers: { Cookie: `__Host-es_session=${currentToken}` },
      }),
      env,
    );
    expect(absSyncRes.status).toBe(401);

    const absSessionRes = await handler.fetch(
      new Request(`${TEST_ORIGIN}${API_ROUTES.AUTH_SESSION}`, {
        headers: { Cookie: `__Host-es_session=${currentToken}` },
      }),
      env,
    );
    expect(absSessionRes.status).toBe(200);
    expect((await absSessionRes.json()).authenticated).toBe(false);
    expect(findSetCookie(absSessionRes, '__Host-es_session')).toContain('Max-Age=0');
  });

  it('enforces CSRF on logout, revokes current session, and supports ?all=1 scoped strictly to the user', async () => {
    const aliceDev1 = await performGoogleSignIn({
      handler,
      env,
      oidc,
      profile: SYNTHETIC_ALICE,
      deviceId: 'device-alice-01',
      clientIp: nextIp(),
    });
    const aliceDev2 = await performGoogleSignIn({
      handler,
      env,
      oidc,
      profile: SYNTHETIC_ALICE,
      deviceId: 'device-alice-02',
      clientIp: nextIp(),
    });
    const aliceDev3 = await performGoogleSignIn({
      handler,
      env,
      oidc,
      profile: SYNTHETIC_ALICE,
      deviceId: 'device-alice-03',
      clientIp: nextIp(),
    });
    const bobDev1 = await performGoogleSignIn({
      handler,
      env,
      oidc,
      profile: SYNTHETIC_BOB,
      deviceId: 'device-bob-01',
      clientIp: nextIp(),
    });

    // Missing CSRF custom header -> 403
    const noHeaderRes = await handler.fetch(
      new Request(`${TEST_ORIGIN}${API_ROUTES.AUTH_LOGOUT}`, {
        method: 'POST',
        headers: {
          Cookie: aliceDev1.sessionCookieHeader!,
          Origin: TEST_ORIGIN,
        },
      }),
      env,
    );
    expect(noHeaderRes.status).toBe(403);
    expect(ApiErrorResponseSchema.parse(await noHeaderRes.json()).error.code).toBe('CSRF_INVALID');

    // Cross-site Origin -> 403
    const evilOriginRes = await handler.fetch(
      new Request(`${TEST_ORIGIN}${API_ROUTES.AUTH_LOGOUT}`, {
        method: 'POST',
        headers: {
          Cookie: aliceDev1.sessionCookieHeader!,
          Origin: 'https://evil.example',
          [SYNC_CUSTOM_HEADER]: SYNC_CUSTOM_HEADER_VALUE,
        },
      }),
      env,
    );
    expect(evilOriginRes.status).toBe(403);
    expect(ApiErrorResponseSchema.parse(await evilOriginRes.json()).error.code).toBe(
      'CSRF_INVALID',
    );

    // Valid single-device logout revokes dev1 only.
    const logoutOne = await handler.fetch(
      new Request(`${TEST_ORIGIN}${API_ROUTES.AUTH_LOGOUT}`, {
        method: 'POST',
        headers: {
          Cookie: aliceDev1.sessionCookieHeader!,
          Origin: TEST_ORIGIN,
          [SYNC_CUSTOM_HEADER]: SYNC_CUSTOM_HEADER_VALUE,
        },
      }),
      env,
    );
    expect(logoutOne.status).toBe(200);
    expect(AuthLogoutResponseSchema.parse(await logoutOne.json()).loggedOut).toBe(true);
    expect(findSetCookie(logoutOne, '__Host-es_session')).toContain('Max-Age=0');

    expect(
      (
        await handler.fetch(
          new Request(`${TEST_ORIGIN}${API_ROUTES.SYNC_PULL}?cursor=0`, {
            headers: { Cookie: aliceDev1.sessionCookieHeader! },
          }),
          env,
        )
      ).status,
    ).toBe(401);
    expect(
      (
        await handler.fetch(
          new Request(`${TEST_ORIGIN}${API_ROUTES.SYNC_PULL}?cursor=0`, {
            headers: { Cookie: aliceDev2.sessionCookieHeader! },
          }),
          env,
        )
      ).status,
    ).toBe(200);

    // Logout ?all=1 revokes remaining Alice sessions (dev2 + dev3) while keeping Bob untouched.
    const logoutAll = await handler.fetch(
      new Request(`${TEST_ORIGIN}${API_ROUTES.AUTH_LOGOUT}?all=1`, {
        method: 'POST',
        headers: {
          Cookie: aliceDev2.sessionCookieHeader!,
          Origin: TEST_ORIGIN,
          [SYNC_CUSTOM_HEADER]: SYNC_CUSTOM_HEADER_VALUE,
        },
      }),
      env,
    );
    expect(logoutAll.status).toBe(200);

    for (const revokedCookie of [aliceDev2.sessionCookieHeader!, aliceDev3.sessionCookieHeader!]) {
      const res = await handler.fetch(
        new Request(`${TEST_ORIGIN}${API_ROUTES.SYNC_PULL}?cursor=0`, {
          headers: { Cookie: revokedCookie },
        }),
        env,
      );
      expect(res.status).toBe(401);
    }

    const bobSession = await handler.fetch(
      new Request(`${TEST_ORIGIN}${API_ROUTES.AUTH_SESSION}`, {
        headers: { Cookie: bobDev1.sessionCookieHeader! },
      }),
      env,
    );
    expect(bobSession.status).toBe(200);
    expect((await bobSession.json()).authenticated).toBe(true);
  });

  it('never falls back /api/* routes to HTML and returns strict JSON 404/405 with zero CORS headers', async () => {
    const unknownApiPaths = [
      '/api',
      '/api/nope',
      '/api/auth/../secret',
      '/api/auth/%2e%2e/secret',
      '/api/%252e%252e/secret',
      '/api//health',
    ];
    for (const path of unknownApiPaths) {
      const res = await handler.fetch(
        new Request(`${TEST_ORIGIN}${path}`, {
          method: 'GET',
          headers: { Accept: 'text/html,application/json' },
        }),
        env,
      );
      expect(res.status, `Expected 404 for ${path}`).toBe(404);
      expect(res.headers.get('Content-Type')).toContain('application/json');
      expect(res.headers.get('Access-Control-Allow-Origin')).toBeNull();
      expect(ApiErrorResponseSchema.parse(await res.json()).error.code).toBe('NOT_FOUND');
    }

    const wrongMethods: Array<{ method: string; path: string }> = [
      { method: 'OPTIONS', path: API_ROUTES.SYNC_PUSH },
      { method: 'POST', path: API_ROUTES.AUTH_SESSION },
      { method: 'GET', path: API_ROUTES.AUTH_LOGOUT },
      { method: 'GET', path: API_ROUTES.ACCOUNT },
      { method: 'DELETE', path: API_ROUTES.HEALTH },
    ];
    for (const { method, path } of wrongMethods) {
      const res = await handler.fetch(
        new Request(`${TEST_ORIGIN}${path}`, {
          method,
          headers: { Origin: 'https://evil.example' },
        }),
        env,
      );
      expect(res.status, `Expected 405 for ${method} ${path}`).toBe(405);
      expect(res.headers.get('Content-Type')).toContain('application/json');
      expect(res.headers.get('Allow')).toBeTruthy();
      expect(res.headers.get('Access-Control-Allow-Origin')).toBeNull();
      expect(ApiErrorResponseSchema.parse(await res.json()).error.code).toBe('METHOD_NOT_ALLOWED');
    }
  });

  it('rejects raw unnormalized /api traversal paths with JSON 404 before URL dot-segment collapse', async () => {
    // Note: Fetch `new Request()` normalizes `..` and `%2e%2e` per WHATWG URL before invoking fetch(),
    // so simulate raw wire URLs as delivered with unnormalized dot segments.
    const rawTraversalPaths = ['/api/../secret', '/api/%2e%2e/secret', '/api/auth/../health'];
    for (const rawPath of rawTraversalPaths) {
      const rawReq = {
        url: `${TEST_ORIGIN}${rawPath}`,
        method: 'GET',
        headers: new Headers({ Accept: 'application/json' }),
      } as unknown as Request;
      const res = await handler.fetch(rawReq, env);
      expect(res.status, `Expected JSON 404 for raw path ${rawPath}`).toBe(404);
      expect(res.headers.get('Content-Type')).toContain('application/json');
      expect(res.headers.get('Access-Control-Allow-Origin')).toBeNull();
      expect(ApiErrorResponseSchema.parse(await res.json()).error.code).toBe('NOT_FOUND');
    }
  });

  it('preserves v1.1.0 strict asset 404 responses and SPA /index.html navigation fallback', async () => {
    for (const assetPath of ['/materials/missing.pdf', '/packs/missing.json']) {
      const res = await handler.fetch(
        new Request(`${TEST_ORIGIN}${assetPath}`, {
          method: 'GET',
          headers: { Accept: 'text/html,*/*', 'Sec-Fetch-Mode': 'navigate' },
        }),
        env,
      );
      expect(res.status).toBe(404);
      expect(res.headers.get('Content-Type')).toContain('text/plain');
    }

    const spaRes = await handler.fetch(
      new Request(`${TEST_ORIGIN}/subject/it3190/practice`, {
        method: 'GET',
        headers: { Accept: 'text/html', 'Sec-Fetch-Mode': 'navigate' },
      }),
      env,
    );
    expect(spaRes.status).toBe(200);
    expect(spaRes.headers.get('Content-Type')).toContain('text/html');
    expect(await spaRes.text()).toContain('id="root"');
    expect(spaRes.headers.get('X-Robots-Tag')).toBe('noindex, nofollow');

    const prodEnv = createTestEnv(harness.db, { APP_ENV: 'production' });
    for (const legalPath of ['/privacy', '/terms']) {
      for (const headers of [
        { Accept: 'text/html,*/*', 'Sec-Fetch-Mode': 'navigate' },
        { Accept: 'text/html' },
        { Accept: '*/*', 'Sec-Fetch-Mode': 'cors' },
        { Accept: '*/*' },
        {} as Record<string, string>,
      ]) {
        const res = await handler.fetch(
          new Request(`${TEST_ORIGIN}${legalPath}`, { method: 'GET', headers }),
          prodEnv,
        );
        expect(res.status, `${legalPath} with ${JSON.stringify(headers)}`).toBe(200);
        expect(res.headers.get('Content-Type')).toContain('text/html');
        expect(res.headers.get('X-Robots-Tag')).toBeNull();
        expect(res.headers.get('Cache-Control')).toBe('public, max-age=0, must-revalidate');
      }
      const headRes = await handler.fetch(
        new Request(`${TEST_ORIGIN}${legalPath}`, { method: 'HEAD', headers: { Accept: 'text/html' } }),
        prodEnv,
      );
      expect(headRes.status).toBe(200);
    }
  });

  it('never leaks session tokens, emails, sub, code, or state in console.warn / console.error logs', async () => {
    const capturedLogs: string[] = [];
    const capture = (...args: unknown[]): void => {
      capturedLogs.push(args.map((arg) => (typeof arg === 'string' ? arg : JSON.stringify(arg))).join(' '));
    };
    vi.spyOn(console, 'warn').mockImplementation(capture);
    vi.spyOn(console, 'error').mockImplementation(capture);

    const previewEnv = createTestEnv(harness.db, {
      APP_ENV: 'preview',
      PREVIEW_ALLOWED_EMAILS: SYNTHETIC_ALICE.email,
    });

    const sensitiveValues: string[] = [
      SYNTHETIC_ALICE.email,
      SYNTHETIC_BOB.email,
      SYNTHETIC_ALICE.sub,
      SYNTHETIC_BOB.sub,
    ];

    const aliceOk = await performGoogleSignIn({
      handler,
      env: previewEnv,
      oidc,
      profile: SYNTHETIC_ALICE,
      code: 'syn-secret-code-alice-001',
      clientIp: nextIp(),
    });
    sensitiveValues.push(aliceOk.code, aliceOk.state, aliceOk.bindToken, aliceOk.sessionToken!);

    const bobDenied = await performGoogleSignIn({
      handler,
      env: previewEnv,
      oidc,
      profile: SYNTHETIC_BOB,
      code: 'syn-secret-code-bob-002',
      clientIp: nextIp(),
    });
    sensitiveValues.push(bobDenied.code, bobDenied.state, bobDenied.bindToken);

    const badNonce = await performGoogleSignIn({
      handler,
      env: previewEnv,
      oidc,
      profile: { ...SYNTHETIC_ALICE, nonce: 'mismatched-secret-nonce' },
      code: 'syn-secret-code-nonce-003',
      clientIp: nextIp(),
    });
    sensitiveValues.push(badNonce.code, badNonce.state, badNonce.bindToken);

    // Replay Alice callback to exercise warning log path.
    await handler.fetch(
      new Request(
        `${TEST_ORIGIN}${API_ROUTES.AUTH_GOOGLE_CALLBACK}?code=${aliceOk.code}&state=${aliceOk.state}`,
        { headers: { Cookie: aliceOk.bindCookieHeader, 'CF-Connecting-IP': nextIp() } },
      ),
      previewEnv,
    );

    expect(capturedLogs.length).toBeGreaterThan(0);
    const joined = capturedLogs.join('\n');
    for (const secret of sensitiveValues) {
      expect(joined).not.toContain(secret);
    }
  });

  it('exchanges code via real createGoogleOidcAdapter() using validateAuthResponse() and JWKS refresh', async () => {
    resetGoogleOidcCachesForTests();
    const initialPair = await generateKeyPair('RS256');
    const rotatedPair = await generateKeyPair('RS256');
    const initialJwk = { ...(await exportJWK(initialPair.publicKey)), kid: 'kid-old', alg: 'RS256', use: 'sig' };
    const rotatedJwk = { ...(await exportJWK(rotatedPair.publicKey)), kid: 'kid-new', alg: 'RS256', use: 'sig' };

    const clientId = env.GOOGLE_CLIENT_ID!;
    const redirectUri = `${TEST_ORIGIN}${API_ROUTES.AUTH_GOOGLE_CALLBACK}`;
    const nonce = 'nonce-real-adapter-0123456789';
    const state = 'state-real-adapter-0123456789';
    const codeVerifier = 'verifier-real-adapter-012345678901234567890123456789';

    let jwksFetchCount = 0;
    let fakeNowMs = Date.now();
    let capturedTokenForm: URLSearchParams | null = null;
    const nowSpy = vi.spyOn(Date, 'now').mockImplementation(() => fakeNowMs);
    const realIdToken = await new SignJWT({
      sub: 'google-sub-real-adapter-001',
      email: 'adapter.student@example.com',
      email_verified: true,
      name: 'Adapter Student',
      picture: 'https://lh3.googleusercontent.com/a/example-avatar',
      nonce,
    })
      .setProtectedHeader({ alg: 'RS256', kid: 'kid-new', typ: 'JWT' })
      .setIssuer('https://accounts.google.com')
      .setAudience(clientId)
      .setIssuedAt()
      .setExpirationTime('1h')
      .sign(rotatedPair.privateKey);

    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const target = typeof input === 'string' ? input : input instanceof URL ? input.toString() : input.url;
      if (target === 'https://accounts.google.com/.well-known/openid-configuration') {
        return new Response(
          JSON.stringify({
            issuer: 'https://accounts.google.com',
            authorization_endpoint: 'https://accounts.google.com/o/oauth2/v2/auth',
            token_endpoint: 'https://oauth2.googleapis.com/token',
            jwks_uri: 'https://www.googleapis.com/oauth2/v3/certs',
            response_types_supported: ['code'],
            id_token_signing_alg_values_supported: ['RS256'],
            code_challenge_methods_supported: ['S256'],
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (target === 'https://oauth2.googleapis.com/token') {
        const rawBody =
          init?.body !== undefined
            ? await new Response(init.body as BodyInit).text()
            : input instanceof Request
              ? await input.clone().text()
              : '';
        capturedTokenForm = new URLSearchParams(rawBody);
        return new Response(
          JSON.stringify({
            access_token: 'ya29.synthetic-discarded',
            token_type: 'Bearer',
            expires_in: 3600,
            scope: 'openid email profile',
            id_token: realIdToken,
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (target === 'https://www.googleapis.com/oauth2/v3/certs') {
        jwksFetchCount += 1;
        const body = JSON.stringify({
          keys: jwksFetchCount === 1 ? [initialJwk] : [initialJwk, rotatedJwk],
        });
        if (jwksFetchCount === 1) {
          // Simulate cached JWKS aging past the 30s refresh cooldown before key rotation triggers retry.
          fakeNowMs += 31_000;
        }
        return new Response(body, { status: 200, headers: { 'Content-Type': 'application/json' } });
      }
      throw new Error(`Unexpected outbound fetch in test: ${target}`);
    });

    try {
      const adapter = createGoogleOidcAdapter();
      const rawCallbackSearchParams = new URLSearchParams({
        code: '4/0synthetic-google-code',
        state,
        scope: 'email profile openid',
        authuser: '0',
      });
      const identity = await adapter.exchangeAndVerifyCode({
        code: '4/0synthetic-google-code',
        codeVerifier,
        expectedNonce: nonce,
        redirectUri,
        clientId,
        clientSecret: env.GOOGLE_CLIENT_SECRET!,
        state,
        rawCallbackSearchParams,
      });
      expect(identity).toEqual({
        sub: 'google-sub-real-adapter-001',
        email: 'adapter.student@example.com',
        emailVerified: true,
        displayName: 'Adapter Student',
        avatarUrl: 'https://lh3.googleusercontent.com/a/example-avatar',
      });
      expect(capturedTokenForm).not.toBeNull();
      expect(capturedTokenForm!.get('grant_type')).toBe('authorization_code');
      expect(capturedTokenForm!.get('code')).toBe('4/0synthetic-google-code');
      expect(capturedTokenForm!.get('code_verifier')).toBe(codeVerifier);
      expect(capturedTokenForm!.get('redirect_uri')).toBe(redirectUri);
      expect(jwksFetchCount).toBe(2);
    } finally {
      nowSpy.mockRestore();
      fetchSpy.mockRestore();
      resetGoogleOidcCachesForTests();
    }
  });

  it('classifies secret shapes without false-positives on random substrings containing todo', () => {
    const validWithSubstring = inspectGoogleAuthConfig(
      createTestEnv(harness.db, {
        GOOGLE_CLIENT_ID: '1234567890-abctodo999.apps.googleusercontent.com',
        GOOGLE_CLIENT_SECRET: 'synthetic-random-todo-value-9876543210',
      }),
    );
    expect(validWithSubstring).toEqual({
      configured: true,
      clientIdShape: 'ok',
      clientCredentialShape: 'ok',
    });

    const withWhitespace = inspectGoogleAuthConfig(
      createTestEnv(harness.db, {
        GOOGLE_CLIENT_ID: '1234567890-abc 999.apps.googleusercontent.com',
        GOOGLE_CLIENT_SECRET: 'synthetic-valid-secret-9876543210',
      }),
    );
    expect(withWhitespace).toEqual({
      configured: false,
      clientIdShape: 'whitespace',
      clientCredentialShape: 'ok',
    });

    const withControlChar = inspectGoogleAuthConfig(
      createTestEnv(harness.db, {
        GOOGLE_CLIENT_ID: '1234567890-abc999.apps.googleusercontent.com',
        GOOGLE_CLIENT_SECRET: 'synthetic-valid\x1bsecret',
      }),
    );
    expect(withControlChar).toEqual({
      configured: false,
      clientIdShape: 'ok',
      clientCredentialShape: 'control_char',
    });
  });
});
