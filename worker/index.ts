/**
 * Same-origin Cloudflare Worker handler for Exam Studio v1.2.0.
 *
 * Paired with `assets: { directory: "./dist", binding: "ASSETS", not_found_handling: "none" }`:
 * - Matched static files in `./dist` are served directly by Workers Static Assets
 *   (0 Worker invocations — free and unmetered; headers come from `public/_headers`).
 * - `/api` and `/api/*` requests are routed exclusively to the strict same-origin JSON API
 *   router BEFORE static/SPA fallback (unmatched API routes always return JSON `404 NOT_FOUND`
 *   and never fall back to `/index.html`).
 * - Unmatched non-API data/binary/asset paths strictly return non-HTML `404 Not Found`
 *   (preserving 100% of v1.1.0 behavior), while client-side SPA routes fall back to `/index.html`.
 */

import { API_ROUTES } from '../shared/sync-contract';
import { handleAccountDelete, handleAccountExport } from './account';
import {
  handleAuthSession,
  handleGoogleCallback,
  handleGoogleStart,
  handleLogout,
} from './auth';
import { apiErrorResponse, logWorkerEvent, parseAppEnv } from './http';
import {
  handleHealth,
  handleSyncBootstrap,
  handleSyncPull,
  handleSyncPush,
} from './sync';
import type { Env, WorkerDeps } from './types';

export type { Env, WorkerDeps } from './types';

type RouteHandler = (request: Request, env: Env, deps?: WorkerDeps) => Promise<Response>;

interface ApiRouteSpec {
  readonly methods: readonly string[];
  readonly handler: RouteHandler;
}

const API_ROUTE_TABLE: Readonly<Record<string, ApiRouteSpec>> = {
  [API_ROUTES.HEALTH]: { methods: ['GET', 'HEAD'], handler: handleHealth },
  [API_ROUTES.AUTH_SESSION]: { methods: ['GET'], handler: handleAuthSession },
  [API_ROUTES.AUTH_GOOGLE_START]: { methods: ['GET'], handler: handleGoogleStart },
  [API_ROUTES.AUTH_GOOGLE_CALLBACK]: { methods: ['GET'], handler: handleGoogleCallback },
  [API_ROUTES.AUTH_LOGOUT]: { methods: ['POST'], handler: handleLogout },
  [API_ROUTES.SYNC_BOOTSTRAP]: { methods: ['GET'], handler: handleSyncBootstrap },
  [API_ROUTES.SYNC_PUSH]: { methods: ['POST'], handler: handleSyncPush },
  [API_ROUTES.SYNC_PULL]: { methods: ['GET'], handler: handleSyncPull },
  [API_ROUTES.ACCOUNT_EXPORT]: { methods: ['GET'], handler: handleAccountExport },
  [API_ROUTES.ACCOUNT]: { methods: ['DELETE'], handler: handleAccountDelete },
};

const SUSPICIOUS_API_PATH_RE =
  /(?:^|[\\/])\.\.(?:[\\/]|$)|%2e%2e|\.%2e|%2e\.|%252e|%2e|%2f|\\|%5c|%00|\0/i;

const NON_SPA_PREFIXES = [
  '/materials/',
  '/packs/',
  '/figures/',
  '/assets/',
  '/local-materials/',
] as const;

const NON_SPA_EXACT = new Set([
  '/materials',
  '/packs',
  '/figures',
  '/assets',
  '/local-materials',
  '/favicon.svg',
  '/robots.txt',
  '/sitemap.xml',
  '/manifest.webmanifest',
  '/_headers',
  '/_redirects',
  '/.assetsignore',
]);

const PUBLIC_LEGAL_SPA_EXACT = new Set(['/privacy', '/terms', '/privacy/', '/terms/']);

const NON_SPA_EXTENSION_RE =
  /\.(?:pdf|json|png|jpe?g|webp|gif|svg|ico|css|m?js|map|wasm|woff2?|ttf|eot|docx?|pptx?|xlsx?|zip|rar|txt|xml|csv|env|log)$/i;

const SECURITY_HEADERS: ReadonlyArray<readonly [string, string]> = [
  ['X-Content-Type-Options', 'nosniff'],
  ['Referrer-Policy', 'strict-origin-when-cross-origin'],
  ['X-Frame-Options', 'SAMEORIGIN'],
  ['Permissions-Policy', 'camera=(), microphone=(), geolocation=(), payment=()'],
  ['Cross-Origin-Opener-Policy', 'same-origin'],
];

function extractRawPathname(requestUrl: string): string {
  const schemeSep = requestUrl.indexOf('://');
  const searchStart = schemeSep === -1 ? 0 : schemeSep + 3;
  let pathStart = -1;
  let end = requestUrl.length;

  for (let i = searchStart; i < requestUrl.length; i += 1) {
    const ch = requestUrl[i];
    if (ch === '?' || ch === '#') {
      end = i;
      break;
    }
    if (pathStart === -1 && (ch === '/' || ch === '\\')) {
      pathStart = i;
    }
  }

  if (pathStart === -1) {
    return schemeSep === -1 ? requestUrl.slice(0, end) : '/';
  }
  return requestUrl.slice(pathStart, end);
}

function hasSuspiciousApiPath(rawPathname: string): boolean {
  return SUSPICIOUS_API_PATH_RE.test(rawPathname) || rawPathname.includes('//');
}

function isApiPath(pathname: string): boolean {
  const collapsedLower = pathname.replace(/\\+/g, '/').replace(/\/{2,}/g, '/').toLowerCase();
  return collapsedLower === '/api' || collapsedLower.startsWith('/api/');
}

async function routeApiRequest(
  request: Request,
  env: Env,
  pathname: string,
  method: string,
  deps?: WorkerDeps,
): Promise<Response> {
  try {
    if (hasSuspiciousApiPath(pathname)) {
      return apiErrorResponse(env, 404, 'NOT_FOUND', 'API endpoint not found.');
    }

    const spec = Object.prototype.hasOwnProperty.call(API_ROUTE_TABLE, pathname)
      ? API_ROUTE_TABLE[pathname]
      : undefined;
    if (!spec) {
      return apiErrorResponse(env, 404, 'NOT_FOUND', 'API endpoint not found.');
    }

    if (!spec.methods.includes(method)) {
      const allow = spec.methods.join(', ');
      return apiErrorResponse(
        env,
        405,
        'METHOD_NOT_ALLOWED',
        `Method ${method} is not allowed on this endpoint.`,
        { headers: { Allow: allow } },
      );
    }

    return await spec.handler(request, env, deps);
  } catch (err) {
    logWorkerEvent('error', 'api_router_unhandled_error', {
      errorName: err instanceof Error ? err.name : 'UnknownError',
    });
    return apiErrorResponse(env, 500, 'INTERNAL_ERROR', 'An unexpected server error occurred.');
  }
}

function isNonSpaPath(pathname: string): boolean {
  const lower = pathname.replace(/\/{2,}/g, '/').toLowerCase();
  if (NON_SPA_EXACT.has(lower)) return true;
  if (NON_SPA_PREFIXES.some((prefix) => lower.startsWith(prefix))) return true;
  return NON_SPA_EXTENSION_RE.test(lower);
}

function plainTextResponse(
  status: number,
  body: string,
  isPreview: boolean,
  extra?: Record<string, string>,
): Response {
  const headers = new Headers({
    'Content-Type': 'text/plain; charset=utf-8',
    'X-Content-Type-Options': 'nosniff',
    'Cache-Control': 'no-store',
    ...(isPreview ? { 'X-Robots-Tag': 'noindex, nofollow' } : {}),
    ...extra,
  });
  return new Response(body, { status, headers });
}

export function createWorkerHandler(deps?: WorkerDeps): {
  fetch(request: Request, env: Env): Promise<Response>;
} {
  return {
    async fetch(request: Request, env: Env): Promise<Response> {
      const method = request.method.toUpperCase();
      const rawPathname = extractRawPathname(request.url);
      if (isApiPath(rawPathname) && hasSuspiciousApiPath(rawPathname)) {
        return apiErrorResponse(env, 404, 'NOT_FOUND', 'API endpoint not found.');
      }

      const url = new URL(request.url);

      if (isApiPath(rawPathname) || isApiPath(url.pathname)) {
        return routeApiRequest(request, env, rawPathname, method, deps);
      }

      const isPreview = parseAppEnv(env) === 'preview';

      if (method !== 'GET' && method !== 'HEAD') {
        return plainTextResponse(405, method === 'HEAD' ? '' : 'Method Not Allowed', isPreview, {
          Allow: 'GET, HEAD',
        });
      }

      if (isNonSpaPath(url.pathname)) {
        return plainTextResponse(404, method === 'HEAD' ? '' : 'Not Found', isPreview);
      }

      // Non-navigation fetches for unknown paths (except explicit HTML requests or public legal pages) get 404.
      const normalizedPath = url.pathname.replace(/\/{2,}/g, '/').toLowerCase();
      const isPublicLegalPage = PUBLIC_LEGAL_SPA_EXACT.has(normalizedPath);
      const fetchMode = (request.headers.get('Sec-Fetch-Mode') ?? '').toLowerCase();
      const accept = (request.headers.get('Accept') ?? '').toLowerCase();
      if (!isPublicLegalPage && fetchMode && fetchMode !== 'navigate' && !accept.includes('text/html')) {
        return plainTextResponse(404, method === 'HEAD' ? '' : 'Not Found', isPreview);
      }
      if (
        !isPublicLegalPage &&
        !fetchMode &&
        accept.length > 0 &&
        accept.includes('application/json') &&
        !accept.includes('text/html') &&
        !accept.includes('*/*')
      ) {
        return plainTextResponse(404, method === 'HEAD' ? '' : 'Not Found', isPreview);
      }

      const indexUrl = new URL('/index.html', url.origin);
      const indexResponse = await env.ASSETS.fetch(
        new Request(indexUrl, { method: 'GET', headers: request.headers }),
      );
      if (!indexResponse.ok && indexResponse.status !== 304) {
        return plainTextResponse(
          indexResponse.status,
          method === 'HEAD' ? '' : 'Not Found',
          isPreview,
        );
      }

      const headers = new Headers(indexResponse.headers);
      for (const [name, value] of SECURITY_HEADERS) {
        headers.set(name, value);
      }
      if (isPreview) {
        headers.set('X-Robots-Tag', 'noindex, nofollow');
      }
      headers.set('Cache-Control', 'public, max-age=0, must-revalidate');

      return new Response(
        method === 'HEAD' || indexResponse.status === 304 ? null : indexResponse.body,
        {
          status: indexResponse.status === 304 ? 304 : 200,
          headers,
        },
      );
    },
  };
}

export default createWorkerHandler();
