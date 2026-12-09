import { readFileSync } from 'node:fs';
import { DatabaseSync, type SQLInputValue, type StatementSync } from 'node:sqlite';
import { fileURLToPath } from 'node:url';
import { createLocalJWKSet, exportJWK, generateKeyPair, SignJWT, type JWTPayload } from 'jose';
import * as oauth from 'oauth4webapi';
import { API_ROUTES } from '../../shared/sync-contract';
import { verifyGoogleIdTokenWithKeySet } from '../../worker/auth';
import type { Env, OidcExchangeInput, OidcProviderAdapter } from '../../worker/types';

const INIT_MIGRATION_PATH = fileURLToPath(
  new URL('../../migrations/0001_init.sql', import.meta.url),
);
const INIT_MIGRATION_SQL = readFileSync(INIT_MIGRATION_PATH, 'utf8');

const READ_STATEMENT_PREFIX_RE = /^(?:SELECT|PRAGMA|EXPLAIN)\b/i;
const WRITE_CTE_KEYWORD_RE = /\b(?:INSERT|UPDATE|DELETE|REPLACE)\b/i;

export const TEST_ORIGIN = 'https://exam-studio.example';
export const TEST_GOOGLE_CLIENT_ID = '1234567890-synthetic.apps.googleusercontent.com';
export const TEST_GOOGLE_CLIENT_SECRET = 'synthetic-oauth-client-secret-001';

export const SYNTHETIC_ALICE = {
  sub: 'sub-alice-001',
  email: 'alice@example.com',
  email_verified: true,
  name: 'Alice Synthetic',
  picture: 'https://lh3.googleusercontent.com/a/synthetic-alice',
} as const;

export const SYNTHETIC_BOB = {
  sub: 'sub-bob-002',
  email: 'bob@example.com',
  email_verified: true,
  name: 'Bob Synthetic',
  picture: 'https://lh3.googleusercontent.com/a/synthetic-bob',
} as const;

export interface D1QueryStats {
  totalQueries: number;
  readQueries: number;
  writeQueries: number;
  batchCalls: number;
}

export type D1ErrorInterceptor = (sql: string, params: readonly unknown[]) => Error | null;

export interface D1TestHarness {
  readonly db: D1Database;
  readonly rawDb: DatabaseSync;
  readonly stats: D1QueryStats;
  resetStats(): void;
  setErrorInterceptor(interceptor: D1ErrorInterceptor | null): void;
  close(): void;
}

interface InternalD1Statement extends D1PreparedStatement {
  readonly __sql: string;
  readonly __params: readonly SQLInputValue[];
  __executeInBatch(): D1Result<Record<string, unknown>>;
}

function normalizeSqlParams(values: readonly unknown[]): SQLInputValue[] {
  return values.map((value, index) => {
    if (value === undefined) {
      throw new TypeError(`D1_TYPE_ERROR: Type 'undefined' not supported for bind index ${index}`);
    }
    if (
      value === null ||
      typeof value === 'string' ||
      typeof value === 'number' ||
      typeof value === 'bigint' ||
      value instanceof Uint8Array
    ) {
      return value;
    }
    throw new TypeError(`D1_TYPE_ERROR: Unsupported bind parameter type at index ${index}`);
  });
}

function toPlainRow(row: unknown): Record<string, unknown> {
  if (!row || typeof row !== 'object') {
    return {};
  }
  return { ...(row as Record<string, unknown>) };
}

function isReadOnlySql(sql: string): boolean {
  const trimmed = sql.trim();
  if (READ_STATEMENT_PREFIX_RE.test(trimmed)) {
    return true;
  }
  if (/^WITH\b/i.test(trimmed)) {
    return !WRITE_CTE_KEYWORD_RE.test(trimmed);
  }
  return false;
}

function buildD1Meta(changes: number, lastRowId: number, rowsRead: number): D1Meta & Record<string, unknown> {
  return {
    served_by: 'node-sqlite-d1-harness',
    duration: 0,
    changes,
    last_row_id: lastRowId,
    changed_db: changes > 0,
    size_after: 0,
    rows_read: rowsRead,
    rows_written: changes,
  };
}

function statementReturnsRows(stmt: StatementSync): boolean {
  return stmt.columns().length > 0;
}

/**
 * In-memory SQLite-backed Cloudflare D1 adapter powered by Node 24's `node:sqlite`,
 * initialized strictly from the repository's real `migrations/0001_init.sql`.
 */
export function createD1TestHarness(): D1TestHarness {
  const rawDb = new DatabaseSync(':memory:');
  rawDb.exec('PRAGMA foreign_keys = ON;');
  rawDb.exec(INIT_MIGRATION_SQL);

  const stats: D1QueryStats = {
    totalQueries: 0,
    readQueries: 0,
    writeQueries: 0,
    batchCalls: 0,
  };

  let errorInterceptor: D1ErrorInterceptor | null = null;

  const recordAndCheck = (sql: string, params: readonly SQLInputValue[]): void => {
    stats.totalQueries += 1;
    if (isReadOnlySql(sql)) {
      stats.readQueries += 1;
    } else {
      stats.writeQueries += 1;
    }
    if (errorInterceptor) {
      const injected = errorInterceptor(sql, params);
      if (injected) {
        throw injected;
      }
    }
  };

  const executeStatement = (
    sql: string,
    params: readonly SQLInputValue[],
  ): D1Result<Record<string, unknown>> => {
    recordAndCheck(sql, params);
    const prepared = rawDb.prepare(sql);
    if (statementReturnsRows(prepared)) {
      const rows = prepared.all(...params).map(toPlainRow);
      const isRead = isReadOnlySql(sql);
      return {
        results: rows,
        success: true,
        meta: buildD1Meta(isRead ? 0 : rows.length, 0, rows.length),
      };
    }
    const info = prepared.run(...params);
    return {
      results: [],
      success: true,
      meta: buildD1Meta(Number(info.changes), Number(info.lastInsertRowid), 0),
    };
  };

  const makePreparedStatement = (
    sql: string,
    boundParams: readonly SQLInputValue[] = [],
  ): InternalD1Statement => {
    const stmt: InternalD1Statement = {
      __sql: sql,
      __params: boundParams,
      __executeInBatch(): D1Result<Record<string, unknown>> {
        return executeStatement(sql, boundParams);
      },
      bind(...values: unknown[]): D1PreparedStatement {
        return makePreparedStatement(sql, normalizeSqlParams(values));
      },
      async first<T = unknown>(colName?: string): Promise<T | null> {
        const res = executeStatement(sql, boundParams);
        const firstRow = res.results[0];
        if (!firstRow) {
          return null;
        }
        if (colName !== undefined) {
          return (firstRow[colName] ?? null) as T | null;
        }
        return firstRow as T;
      },
      async all<T = Record<string, unknown>>(): Promise<D1Result<T>> {
        return executeStatement(sql, boundParams) as D1Result<T>;
      },
      async run<T = Record<string, unknown>>(): Promise<D1Result<T>> {
        recordAndCheck(sql, boundParams);
        const prepared = rawDb.prepare(sql);
        const info = prepared.run(...boundParams);
        return {
          results: [] as T[],
          success: true,
          meta: buildD1Meta(Number(info.changes), Number(info.lastInsertRowid), 0),
        };
      },
      async raw<T = unknown[]>(options?: { columnNames?: boolean }): Promise<T[]> {
        recordAndCheck(sql, boundParams);
        const prepared = rawDb.prepare(sql);
        const cols = prepared.columns().map((c) => c.name);
        const rows = prepared.all(...boundParams).map(toPlainRow);
        const matrix = rows.map((row) => cols.map((col) => row[col]));
        if (options?.columnNames) {
          return [cols, ...matrix] as T[];
        }
        return matrix as T[];
      },
    };
    return stmt;
  };

  const db = {
    prepare(query: string): D1PreparedStatement {
      return makePreparedStatement(query);
    },
    async batch<T = unknown>(statements: D1PreparedStatement[]): Promise<D1Result<T>[]> {
      stats.batchCalls += 1;
      rawDb.exec('BEGIN');
      try {
        const results: D1Result<T>[] = [];
        for (const statement of statements) {
          const internal = statement as InternalD1Statement;
          results.push(internal.__executeInBatch() as D1Result<T>);
        }
        rawDb.exec('COMMIT');
        return results;
      } catch (err) {
        try {
          if (rawDb.isTransaction) {
            rawDb.exec('ROLLBACK');
          }
        } catch {
          // Ignore rollback secondary errors so the root failure propagates.
        }
        throw err;
      }
    },
    async exec(query: string): Promise<D1ExecResult> {
      recordAndCheck(query, []);
      rawDb.exec(query);
      return { count: 1, duration: 0 };
    },
    withSession(): D1DatabaseSession {
      throw new Error('withSession is not implemented in D1TestHarness');
    },
    async dump(): Promise<ArrayBuffer> {
      throw new Error('dump is not implemented in D1TestHarness');
    },
  } as unknown as D1Database;

  return {
    db,
    rawDb,
    stats,
    resetStats(): void {
      stats.totalQueries = 0;
      stats.readQueries = 0;
      stats.writeQueries = 0;
      stats.batchCalls = 0;
    },
    setErrorInterceptor(interceptor: D1ErrorInterceptor | null): void {
      errorInterceptor = interceptor;
    },
    close(): void {
      rawDb.close();
    },
  };
}

export interface TestClock {
  readonly now: () => number;
  advanceMs(ms: number): number;
  advanceHours(hours: number): number;
  advanceDays(days: number): number;
  set(ms: number): number;
}

export function createTestClock(initialIso = '2026-06-01T00:00:00.000Z'): TestClock {
  let currentMs = Date.parse(initialIso);
  return {
    now: () => currentMs,
    advanceMs(ms: number): number {
      currentMs += ms;
      return currentMs;
    },
    advanceHours(hours: number): number {
      currentMs += hours * 3_600_000;
      return currentMs;
    },
    advanceDays(days: number): number {
      currentMs += days * 86_400_000;
      return currentMs;
    },
    set(ms: number): number {
      currentMs = ms;
      return currentMs;
    },
  };
}

export interface IdTokenMintOptions {
  sub?: string;
  email?: string;
  email_verified?: boolean;
  name?: string | null;
  picture?: string | null;
  nonce?: string;
  aud?: string;
  iss?: string;
  iat?: number;
  exp?: number;
  alg?: 'RS256' | 'HS256';
  useUntrustedRsaKey?: boolean;
  hs256Secret?: string;
  extraClaims?: JWTPayload;
}

export interface RecordedAuthRequest {
  readonly clientId: string;
  readonly redirectUri: string;
  readonly state: string;
  readonly nonce: string;
  readonly codeChallenge: string;
}

export interface TestRsaOidcAdapter {
  readonly adapter: OidcProviderAdapter;
  readonly authRequests: RecordedAuthRequest[];
  readonly exchangeCalls: OidcExchangeInput[];
  setCodeOptions(code: string, options: IdTokenMintOptions): void;
  mintIdToken(input: OidcExchangeInput, options?: IdTokenMintOptions): Promise<string>;
}

/**
 * Ephemeral RS256 OIDC provider adapter that signs real JWT ID tokens and
 * delegates verification to the production `verifyGoogleIdTokenWithKeySet`.
 */
export async function createTestRsaOidcAdapter(params: {
  now: () => number;
  defaultProfile?: IdTokenMintOptions;
  verifyPkce?: boolean;
}): Promise<TestRsaOidcAdapter> {
  const { publicKey, privateKey } = await generateKeyPair('RS256');
  const untrustedPair = await generateKeyPair('RS256');
  const kid = 'synthetic-rsa-kid-01';
  const publicJwk = await exportJWK(publicKey);
  const localJwks = createLocalJWKSet({
    keys: [{ ...publicJwk, kid, alg: 'RS256', use: 'sig' }],
  });

  const codeOptions = new Map<string, IdTokenMintOptions>();
  const authRequests: RecordedAuthRequest[] = [];
  const authRequestsByState = new Map<string, RecordedAuthRequest>();
  const exchangeCalls: OidcExchangeInput[] = [];
  const shouldVerifyPkce = params.verifyPkce ?? true;

  const mintIdToken = async (
    input: OidcExchangeInput,
    override?: IdTokenMintOptions,
  ): Promise<string> => {
    const merged: IdTokenMintOptions = {
      ...SYNTHETIC_ALICE,
      ...params.defaultProfile,
      ...override,
    };
    const nowSeconds = Math.floor(params.now() / 1000);
    const payload: JWTPayload = {
      iss: merged.iss ?? 'https://accounts.google.com',
      aud: merged.aud ?? input.clientId,
      sub: merged.sub ?? SYNTHETIC_ALICE.sub,
      email: merged.email ?? SYNTHETIC_ALICE.email,
      email_verified: merged.email_verified ?? true,
      nonce: merged.nonce ?? input.expectedNonce,
      iat: merged.iat ?? nowSeconds,
      exp: merged.exp ?? nowSeconds + 300,
      ...(merged.name !== null && merged.name !== undefined ? { name: merged.name } : {}),
      ...(merged.picture !== null && merged.picture !== undefined ? { picture: merged.picture } : {}),
      ...merged.extraClaims,
    };

    if (merged.alg === 'HS256') {
      const secretBytes = new TextEncoder().encode(
        merged.hs256Secret ?? 'synthetic-hs256-forged-secret-key-32b',
      );
      return new SignJWT(payload)
        .setProtectedHeader({ alg: 'HS256', typ: 'JWT', kid })
        .sign(secretBytes);
    }

    const signingKey = merged.useUntrustedRsaKey ? untrustedPair.privateKey : privateKey;
    return new SignJWT(payload)
      .setProtectedHeader({ alg: 'RS256', typ: 'JWT', kid })
      .sign(signingKey);
  };

  const adapter: OidcProviderAdapter = {
    buildAuthorizationUrl(req): string {
      const recorded: RecordedAuthRequest = { ...req };
      authRequests.push(recorded);
      authRequestsByState.set(req.state, recorded);

      const authUrl = new URL('https://accounts.google.com/o/oauth2/v2/auth');
      authUrl.searchParams.set('client_id', req.clientId);
      authUrl.searchParams.set('redirect_uri', req.redirectUri);
      authUrl.searchParams.set('response_type', 'code');
      authUrl.searchParams.set('scope', 'openid email profile');
      authUrl.searchParams.set('state', req.state);
      authUrl.searchParams.set('nonce', req.nonce);
      authUrl.searchParams.set('code_challenge', req.codeChallenge);
      authUrl.searchParams.set('code_challenge_method', 'S256');
      authUrl.searchParams.set('prompt', 'select_account');
      return authUrl.toString();
    },

    async exchangeAndVerifyCode(input: OidcExchangeInput) {
      exchangeCalls.push(input);
      if (shouldVerifyPkce) {
        const recorded = authRequestsByState.get(input.state);
        if (!recorded) {
          throw new Error('Unexpected OAuth state in test OIDC adapter');
        }
        const computedChallenge = await oauth.calculatePKCECodeChallenge(input.codeVerifier);
        if (computedChallenge !== recorded.codeChallenge) {
          throw new Error('PKCE code_verifier does not match code_challenge');
        }
      }
      const override = codeOptions.get(input.code);
      const idToken = await mintIdToken(input, override);
      return verifyGoogleIdTokenWithKeySet(idToken, localJwks, {
        clientId: input.clientId,
        expectedNonce: input.expectedNonce,
        currentDate: new Date(params.now()),
      });
    },
  };

  return {
    adapter,
    authRequests,
    exchangeCalls,
    setCodeOptions(code: string, options: IdTokenMintOptions): void {
      codeOptions.set(code, options);
    },
    mintIdToken,
  };
}

export function createMockAssetsFetcher(
  indexHtml = '<!doctype html><html><body><div id="root">Exam Studio</div></body></html>',
): Fetcher {
  return {
    async fetch(input: RequestInfo | URL): Promise<Response> {
      const reqUrl = typeof input === 'string' || input instanceof URL ? new URL(input) : new URL(input.url);
      if (reqUrl.pathname === '/index.html') {
        return new Response(indexHtml, {
          status: 200,
          headers: { 'Content-Type': 'text/html; charset=utf-8' },
        });
      }
      return new Response('Not Found', {
        status: 404,
        headers: { 'Content-Type': 'text/plain; charset=utf-8' },
      });
    },
  } as unknown as Fetcher;
}

export function createTestEnv(db?: D1Database, overrides: Partial<Env> = {}): Env {
  return {
    ASSETS: createMockAssetsFetcher(),
    ...(db ? { DB: db } : {}),
    APP_ENV: 'preview',
    GOOGLE_CLIENT_ID: TEST_GOOGLE_CLIENT_ID,
    GOOGLE_CLIENT_SECRET: TEST_GOOGLE_CLIENT_SECRET,
    ...overrides,
  };
}

export function getSetCookies(response: Response): string[] {
  if (typeof response.headers.getSetCookie === 'function') {
    return response.headers.getSetCookie();
  }
  const single = response.headers.get('Set-Cookie');
  return single ? [single] : [];
}

export function findSetCookie(response: Response, cookieName: string): string | undefined {
  const prefix = `${cookieName}=`;
  return getSetCookies(response).find((line) => line.startsWith(prefix));
}

export function extractCookieValue(setCookieHeader: string): string {
  const semi = setCookieHeader.indexOf(';');
  const pair = semi === -1 ? setCookieHeader : setCookieHeader.slice(0, semi);
  const eq = pair.indexOf('=');
  return eq === -1 ? '' : pair.slice(eq + 1);
}

let codeSeq = 0;

export interface SignInResult {
  readonly startResponse: Response;
  readonly callbackResponse: Response;
  readonly state: string;
  readonly nonce: string;
  readonly code: string;
  readonly bindCookieName: string;
  readonly bindToken: string;
  readonly bindCookieHeader: string;
  readonly sessionCookieName: string;
  readonly sessionToken: string | null;
  readonly sessionCookieHeader: string | null;
  readonly callbackLocation: string;
}

export async function performGoogleSignIn(params: {
  handler: { fetch(request: Request, env: Env): Promise<Response> };
  env: Env;
  oidc: TestRsaOidcAdapter;
  origin?: string;
  profile?: IdTokenMintOptions;
  returnTo?: string;
  deviceId?: string;
  code?: string;
  priorCookie?: string;
  clientIp?: string;
}): Promise<SignInResult> {
  const origin = params.origin ?? TEST_ORIGIN;
  const isHttps = origin.startsWith('https://');
  const bindCookieName = isHttps ? '__Host-es_oauth_bind' : 'es_oauth_bind';
  const sessionCookieName = isHttps ? '__Host-es_session' : 'es_session';

  const startUrl = new URL(API_ROUTES.AUTH_GOOGLE_START, origin);
  if (params.returnTo !== undefined) {
    startUrl.searchParams.set('returnTo', params.returnTo);
  }
  if (params.deviceId !== undefined) {
    startUrl.searchParams.set('deviceId', params.deviceId);
  }

  const startHeaders = new Headers({
    Accept: 'text/html',
    'CF-Connecting-IP': params.clientIp ?? '203.0.113.10',
  });
  const startResponse = await params.handler.fetch(
    new Request(startUrl, { method: 'GET', headers: startHeaders }),
    params.env,
  );
  if (startResponse.status !== 302) {
    throw new Error(`Expected 302 from auth start, got ${startResponse.status}`);
  }

  const authLocation = new URL(startResponse.headers.get('Location') ?? '');
  const state = authLocation.searchParams.get('state') ?? '';
  const nonce = authLocation.searchParams.get('nonce') ?? '';
  const bindSetCookie = findSetCookie(startResponse, bindCookieName);
  if (!bindSetCookie) {
    throw new Error(`Missing ${bindCookieName} cookie on auth start response`);
  }
  const bindToken = extractCookieValue(bindSetCookie);
  const bindCookieHeader = `${bindCookieName}=${bindToken}`;

  codeSeq += 1;
  const code = params.code ?? `syn-auth-code-${codeSeq}`;
  if (params.profile) {
    params.oidc.setCodeOptions(code, params.profile);
  }

  const callbackUrl = new URL(API_ROUTES.AUTH_GOOGLE_CALLBACK, origin);
  callbackUrl.searchParams.set('code', code);
  callbackUrl.searchParams.set('state', state);

  const cookieParts = [bindCookieHeader];
  if (params.priorCookie) {
    cookieParts.push(params.priorCookie);
  }

  const callbackResponse = await params.handler.fetch(
    new Request(callbackUrl, {
      method: 'GET',
      headers: {
        Cookie: cookieParts.join('; '),
        'CF-Connecting-IP': params.clientIp ?? '203.0.113.10',
        'User-Agent': 'ExamStudio-IntegrationTest/1.2',
      },
    }),
    params.env,
  );

  const sessionSetCookie = findSetCookie(callbackResponse, sessionCookieName);
  const rawSessionValue = sessionSetCookie ? extractCookieValue(sessionSetCookie) : '';
  const sessionToken = rawSessionValue.length > 0 ? rawSessionValue : null;

  return {
    startResponse,
    callbackResponse,
    state,
    nonce,
    code,
    bindCookieName,
    bindToken,
    bindCookieHeader,
    sessionCookieName,
    sessionToken,
    sessionCookieHeader: sessionToken ? `${sessionCookieName}=${sessionToken}` : null,
    callbackLocation: callbackResponse.headers.get('Location') ?? '',
  };
}
