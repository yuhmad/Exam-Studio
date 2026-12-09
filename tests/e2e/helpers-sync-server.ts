import fs from 'node:fs';
import http, { type IncomingMessage, type ServerResponse } from 'node:http';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createWorkerHandler } from '../../worker/index';
import type { Env } from '../../worker/types';
import {
  createD1TestHarness,
  createTestRsaOidcAdapter,
  getSetCookies,
  performGoogleSignIn,
  type D1TestHarness,
  type TestRsaOidcAdapter,
} from '../integration/d1TestHarness';

const REPO_ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const DEFAULT_DIST_DIR = path.join(REPO_ROOT, 'dist');

// Strictly synthetic in-memory OAuth credentials for local Playwright runs only.
const SYNTHETIC_CLIENT_ID = 'test-client-12345.apps.googleusercontent.com';
const SYNTHETIC_CLIENT_SECRET = 'test-secret-synthetic-only-value';

const MIME_TYPES: Readonly<Record<string, string>> = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.webmanifest': 'application/manifest+json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.woff': 'font/woff',
  '.woff2': 'font/woff2',
  '.ttf': 'font/ttf',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.webp': 'image/webp',
  '.gif': 'image/gif',
  '.ico': 'image/x-icon',
  '.pdf': 'application/pdf',
  '.txt': 'text/plain; charset=utf-8',
  '.xml': 'application/xml; charset=utf-8',
  '.map': 'application/json; charset=utf-8',
  '.wasm': 'application/wasm',
};

function getMimeType(filePath: string): string {
  const ext = path.extname(filePath).toLowerCase();
  return MIME_TYPES[ext] ?? 'application/octet-stream';
}

function resolveSafeDistFile(distRoot: string, rawPathname: string): string | null {
  let decoded: string;
  try {
    decoded = decodeURIComponent(rawPathname);
  } catch {
    return null;
  }
  if (!decoded.startsWith('/') || decoded === '/' || decoded.includes('\0') || decoded.includes('\\')) {
    return null;
  }
  const relative = decoded.slice(1);
  const candidate = path.resolve(distRoot, relative);
  if (!candidate.startsWith(`${distRoot}${path.sep}`)) {
    return null;
  }
  try {
    const stat = fs.statSync(candidate);
    return stat.isFile() ? candidate : null;
  } catch {
    return null;
  }
}

function createDiskAssetsFetcher(distRoot: string): Fetcher {
  return {
    async fetch(input: RequestInfo | URL): Promise<Response> {
      const targetUrl =
        typeof input === 'string' || input instanceof URL ? new URL(input) : new URL(input.url);
      const pathname = targetUrl.pathname === '/' ? '/index.html' : targetUrl.pathname;
      const filePath = resolveSafeDistFile(distRoot, pathname);
      if (!filePath) {
        return new Response('Not Found', {
          status: 404,
          headers: { 'Content-Type': 'text/plain; charset=utf-8' },
        });
      }
      const bytes = fs.readFileSync(filePath);
      return new Response(new Uint8Array(bytes), {
        status: 200,
        headers: {
          'Content-Type': getMimeType(filePath),
          'Content-Length': String(bytes.byteLength),
        },
      });
    },
  } as unknown as Fetcher;
}

function serveStaticFile(req: IncomingMessage, res: ServerResponse, filePath: string): void {
  const stat = fs.statSync(filePath);
  const mimeType = getMimeType(filePath);
  const method = (req.method ?? 'GET').toUpperCase();
  const rangeHeader = req.headers.range;

  res.setHeader('Content-Type', mimeType);
  res.setHeader('Accept-Ranges', 'bytes');
  res.setHeader('X-Content-Type-Options', 'nosniff');

  if (rangeHeader && /^bytes=\d*-\d*$/i.test(rangeHeader.trim())) {
    const [startRaw, endRaw] = rangeHeader.trim().slice(6).split('-');
    const start = startRaw ? Number.parseInt(startRaw, 10) : Math.max(0, stat.size - Number.parseInt(endRaw ?? '0', 10));
    const end = endRaw ? Math.min(stat.size - 1, Number.parseInt(endRaw, 10)) : stat.size - 1;
    if (Number.isNaN(start) || Number.isNaN(end) || start > end || start >= stat.size) {
      res.writeHead(416, { 'Content-Range': `bytes */${stat.size}` });
      res.end();
      return;
    }
    res.writeHead(206, {
      'Content-Range': `bytes ${start}-${end}/${stat.size}`,
      'Content-Length': String(end - start + 1),
    });
    if (method === 'HEAD') {
      res.end();
      return;
    }
    fs.createReadStream(filePath, { start, end }).pipe(res);
    return;
  }

  res.writeHead(200, { 'Content-Length': String(stat.size) });
  if (method === 'HEAD') {
    res.end();
    return;
  }
  fs.createReadStream(filePath).pipe(res);
}

async function readNodeRequestBody(req: IncomingMessage): Promise<Uint8Array> {
  const chunks: Buffer[] = [];
  for await (const chunk of req) {
    chunks.push(typeof chunk === 'string' ? Buffer.from(chunk) : (chunk as Buffer));
  }
  const combined = Buffer.concat(chunks);
  return new Uint8Array(combined.buffer, combined.byteOffset, combined.byteLength);
}

async function writeWebResponse(res: ServerResponse, webRes: Response): Promise<void> {
  const setCookies = getSetCookies(webRes);
  webRes.headers.forEach((value, key) => {
    if (key.toLowerCase() === 'set-cookie') {
      return;
    }
    res.setHeader(key, value);
  });
  if (setCookies.length > 0) {
    res.setHeader('Set-Cookie', setCookies);
  }
  res.writeHead(webRes.status);
  if (!webRes.body) {
    res.end();
    return;
  }
  const buf = Buffer.from(await webRes.arrayBuffer());
  res.end(buf);
}

function sendJson(res: ServerResponse, status: number, data: unknown, extraHeaders?: Record<string, string>): void {
  const payload = JSON.stringify(data);
  res.writeHead(status, {
    'Content-Type': 'application/json; charset=utf-8',
    'Cache-Control': 'no-store',
    ...extraHeaders,
  });
  res.end(payload);
}

export interface SyncTestServer {
  readonly baseUrl: string;
  readonly port: number;
  readonly distDir: string;
  readonly hasStagedMaterials: boolean;
  getHarness(): D1TestHarness;
  setClockOffsetMs(offsetMs: number): void;
  reset(): void;
  close(): Promise<void>;
}

/**
 * Starts a strictly local test-only Node HTTP server on `127.0.0.1:0` pairing built
 * `dist/` static assets with the real `createWorkerHandler` and in-memory `node:sqlite` D1.
 */
export async function startSyncTestServer(options?: {
  distDir?: string;
}): Promise<SyncTestServer> {
  const distDir = path.resolve(options?.distDir ?? DEFAULT_DIST_DIR);
  if (!fs.existsSync(path.join(distDir, 'index.html'))) {
    throw new Error(`Missing built frontend at ${path.join(distDir, 'index.html')}; run npm run build first.`);
  }

  let clockOffsetMs = 0;
  const now = (): number => Date.now() + clockOffsetMs;

  let harness: D1TestHarness = createD1TestHarness();
  let authConfigured = true;
  let failNextSync: { status: number; remaining: number } | null = null;
  let ipSeq = 1;

  const assetsFetcher = createDiskAssetsFetcher(distDir);
  const oidc: TestRsaOidcAdapter = await createTestRsaOidcAdapter({ now });
  const handler = createWorkerHandler({ oidc: oidc.adapter, now });

  const nextClientIp = (): string => {
    ipSeq += 1;
    return `127.0.1.${(ipSeq % 250) + 1}`;
  };

  const buildEnv = (): Env => ({
    ASSETS: assetsFetcher,
    DB: harness.db,
    APP_ENV: 'preview',
    ...(authConfigured
      ? {
          GOOGLE_CLIENT_ID: SYNTHETIC_CLIENT_ID,
          GOOGLE_CLIENT_SECRET: SYNTHETIC_CLIENT_SECRET,
        }
      : {}),
  });

  const reset = (): void => {
    harness.close();
    harness = createD1TestHarness();
    authConfigured = true;
    failNextSync = null;
  };

  let baseUrl = '';

  const server = http.createServer((req, res) => {
    void (async () => {
      try {
        const method = (req.method ?? 'GET').toUpperCase();
        const rawUrl = req.url ?? '/';
        const parsedUrl = new URL(rawUrl, baseUrl);
        const { pathname, searchParams } = parsedUrl;

        // Strictly test-only local harness endpoints (never present in worker/ or src/).
        if (pathname === '/__test/signin') {
          const sub = searchParams.get('sub')?.trim() || 'sub-minh-an-001';
          const email = searchParams.get('email')?.trim() || 'an.student@example.com';
          const name = searchParams.get('name')?.trim() || 'Minh An';
          const returnTo = searchParams.get('returnTo') ?? '/';
          const deviceId = searchParams.get('deviceId')?.trim() || undefined;
          const priorCookie = typeof req.headers.cookie === 'string' ? req.headers.cookie : undefined;

          const signIn = await performGoogleSignIn({
            handler,
            env: buildEnv(),
            oidc,
            origin: baseUrl,
            profile: {
              sub,
              email,
              email_verified: true,
              name,
              picture: null,
            },
            returnTo,
            deviceId,
            priorCookie,
            clientIp: nextClientIp(),
          });

          const setCookies = getSetCookies(signIn.callbackResponse);
          if (setCookies.length > 0) {
            res.setHeader('Set-Cookie', setCookies);
          }
          res.writeHead(302, {
            Location: signIn.callbackLocation || '/',
            'Cache-Control': 'no-store',
          });
          res.end();
          return;
        }

        if (pathname === '/__test/config') {
          const rawFlag = searchParams.get('authConfigured');
          if (rawFlag === '0' || rawFlag === 'false') {
            authConfigured = false;
          } else if (rawFlag === '1' || rawFlag === 'true') {
            authConfigured = true;
          }
          sendJson(res, 200, { authConfigured });
          return;
        }

        if (pathname === '/__test/fail-next-sync') {
          const status = Number.parseInt(searchParams.get('status') ?? '503', 10);
          const count = Math.max(1, Number.parseInt(searchParams.get('count') ?? '1', 10));
          if (!Number.isFinite(status) || status <= 0) {
            failNextSync = null;
          } else {
            failNextSync = { status, remaining: count };
          }
          sendJson(res, 200, { failNextSync });
          return;
        }

        if (pathname === '/__test/expire-sessions') {
          const email = searchParams.get('email')?.trim().toLowerCase();
          let deleted = 0;
          if (email) {
            const info = harness.rawDb
              .prepare(
                'DELETE FROM sessions WHERE user_id IN (SELECT id FROM users WHERE LOWER(email) = ?)',
              )
              .run(email);
            deleted = Number(info.changes);
          } else {
            const info = harness.rawDb.prepare('DELETE FROM sessions').run();
            deleted = Number(info.changes);
          }
          sendJson(res, 200, { deleted });
          return;
        }

        if (pathname === '/__test/reset') {
          reset();
          sendJson(res, 200, { ok: true });
          return;
        }

        if (failNextSync && failNextSync.remaining > 0 && pathname.startsWith('/api/sync/')) {
          const status = failNextSync.status;
          failNextSync.remaining -= 1;
          if (failNextSync.remaining <= 0) {
            failNextSync = null;
          }
          const code = status === 429 ? 'RATE_LIMITED' : 'QUOTA_EXCEEDED';
          sendJson(
            res,
            status,
            {
              error: {
                code,
                message: 'Simulated transient sync quota response for E2E verification.',
                retryAfterSeconds: 5,
                requestId: 'e2e-sim-quota',
              },
            },
            { 'Retry-After': '5' },
          );
          return;
        }

        const isRawApi = /^\/{1,}api(?:\/|$|\?|#)/i.test(rawUrl);
        if (!isRawApi && (method === 'GET' || method === 'HEAD')) {
          const staticFile = resolveSafeDistFile(distDir, pathname);
          if (staticFile) {
            serveStaticFile(req, res, staticFile);
            return;
          }
        }

        const headers = new Headers();
        for (const [key, value] of Object.entries(req.headers)) {
          if (value === undefined) continue;
          if (Array.isArray(value)) {
            for (const item of value) headers.append(key, item);
          } else {
            headers.set(key, value);
          }
        }
        if (!headers.has('CF-Connecting-IP')) {
          headers.set('CF-Connecting-IP', '127.0.0.1');
        }

        const hasBody = method !== 'GET' && method !== 'HEAD';
        const body = hasBody ? await readNodeRequestBody(req) : undefined;
        const webReq = new Request(`${baseUrl}${rawUrl}`, {
          method,
          headers,
          ...(body ? { body } : {}),
        });
        const webRes = await handler.fetch(webReq, buildEnv());
        await writeWebResponse(res, webRes);
      } catch (err) {
        if (!res.headersSent) {
          sendJson(res, 500, {
            error: {
              code: 'INTERNAL_ERROR',
              message: err instanceof Error ? err.message : 'Test server error',
              requestId: 'e2e-harness-err',
            },
          });
        } else {
          res.end();
        }
      }
    })();
  });

  await new Promise<void>((resolve, reject) => {
    server.once('error', reject);
    server.listen(0, '127.0.0.1', () => {
      server.off('error', reject);
      resolve();
    });
  });

  const address = server.address();
  if (!address || typeof address === 'string') {
    throw new Error('Failed to resolve ephemeral port for sync test server');
  }
  baseUrl = `http://127.0.0.1:${address.port}`;

  const materialsDir = path.join(distDir, 'materials');
  const hasStagedMaterials =
    fs.existsSync(materialsDir) &&
    fs.readdirSync(materialsDir).some((entry) => !entry.startsWith('.'));

  return {
    baseUrl,
    port: address.port,
    distDir,
    hasStagedMaterials,
    getHarness: () => harness,
    setClockOffsetMs(offsetMs: number): void {
      clockOffsetMs = Math.trunc(offsetMs);
    },
    reset,
    close(): Promise<void> {
      return new Promise((resolve, reject) => {
        server.close((err) => {
          harness.close();
          if (err) reject(err);
          else resolve();
        });
      });
    },
  };
}
