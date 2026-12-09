/**
 * Minimal Cloudflare Worker fallback handler for Exam Studio v1.1.0.
 *
 * Paired with `assets: { directory: "./dist", binding: "ASSETS", not_found_handling: "none" }`:
 * - Matched static files in `./dist` are served directly by Workers Static Assets
 *   (0 Worker invocations — free and unmetered; headers come from `public/_headers`).
 * - Only unmatched requests reach this handler. Data/binary/asset paths strictly
 *   return non-HTML `404 Not Found` (even for direct browser `Sec-Fetch-Mode: navigate`
 *   visits), while client-side SPA routes fall back to `/index.html`.
 */

interface AssetFetcher {
  fetch(input: Request | URL | string, init?: RequestInit): Promise<Response>;
}

export interface Env {
  ASSETS: AssetFetcher;
}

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

const NON_SPA_EXTENSION_RE =
  /\.(?:pdf|json|png|jpe?g|webp|gif|svg|ico|css|m?js|map|wasm|woff2?|ttf|eot|docx?|pptx?|xlsx?|zip|rar|txt|xml|csv|env|log)$/i;

const SECURITY_HEADERS: ReadonlyArray<readonly [string, string]> = [
  ['X-Content-Type-Options', 'nosniff'],
  ['Referrer-Policy', 'strict-origin-when-cross-origin'],
  ['X-Frame-Options', 'SAMEORIGIN'],
  ['Permissions-Policy', 'camera=(), microphone=(), geolocation=(), payment=()'],
  ['Cross-Origin-Opener-Policy', 'same-origin'],
];

function isNonSpaPath(pathname: string): boolean {
  const lower = pathname.replace(/\/{2,}/g, '/').toLowerCase();
  if (NON_SPA_EXACT.has(lower)) return true;
  if (NON_SPA_PREFIXES.some((prefix) => lower.startsWith(prefix))) return true;
  return NON_SPA_EXTENSION_RE.test(lower);
}

function plainTextResponse(status: number, body: string, extra?: Record<string, string>): Response {
  const headers = new Headers({
    'Content-Type': 'text/plain; charset=utf-8',
    'X-Content-Type-Options': 'nosniff',
    'Cache-Control': 'no-store',
    ...extra,
  });
  return new Response(body, { status, headers });
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const method = request.method.toUpperCase();
    if (method !== 'GET' && method !== 'HEAD') {
      return plainTextResponse(405, method === 'HEAD' ? '' : 'Method Not Allowed', {
        Allow: 'GET, HEAD',
      });
    }

    const url = new URL(request.url);
    if (isNonSpaPath(url.pathname)) {
      return plainTextResponse(404, method === 'HEAD' ? '' : 'Not Found');
    }

    // Non-navigation fetches for unknown paths (except explicit HTML requests) get 404.
    const fetchMode = (request.headers.get('Sec-Fetch-Mode') ?? '').toLowerCase();
    const accept = (request.headers.get('Accept') ?? '').toLowerCase();
    if (fetchMode && fetchMode !== 'navigate' && !accept.includes('text/html')) {
      return plainTextResponse(404, method === 'HEAD' ? '' : 'Not Found');
    }

    const indexUrl = new URL('/index.html', url.origin);
    const indexResponse = await env.ASSETS.fetch(
      new Request(indexUrl, { method: 'GET', headers: request.headers }),
    );
    if (!indexResponse.ok && indexResponse.status !== 304) {
      return plainTextResponse(indexResponse.status, method === 'HEAD' ? '' : 'Not Found');
    }

    const headers = new Headers(indexResponse.headers);
    for (const [name, value] of SECURITY_HEADERS) {
      headers.set(name, value);
    }
    headers.set('Cache-Control', 'public, max-age=0, must-revalidate');

    return new Response(method === 'HEAD' || indexResponse.status === 304 ? null : indexResponse.body, {
      status: indexResponse.status === 304 ? 304 : 200,
      headers,
    });
  },
};
