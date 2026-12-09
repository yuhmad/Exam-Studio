# Production Smoke Test Report — Exam Studio v1.2.0

- **Target Origin:** https://exam-studio.exam-studio.workers.dev
- **Date:** `2026-12-09`
- **Deployed Versions Tested:**
  - `4bb035d7-ac82-4558-902a-36dd46cf07c0`: full HTTP probe matrix + 9/9 headless Chrome `159.0.8154.59` visual/functional checks.
  - `5b3da42c-1053-4ae9-9798-91326261f137` (active; identical JS/CSS/PDF bundles, patched `worker/index.ts` `PUBLIC_LEGAL_SPA_EXACT` + `index.html` `<noscript>`): legal route multi-header verification (`curl`, `Sec-Fetch-Mode: cors`, `navigate`), strict 404 verification, clean `<noscript>` markup verification, and live `wrangler tail` OAuth callback exchange proof.
- **Test Mode:** Read-only synthetic Guest mode & single-use synthetic invalid OAuth code probe (zero real user accounts or personal data touched; `0` rows remaining in production D1 `exam-studio-sync-db`).

## 1. Live HTTP, Security Header & Asset Matrix

| Endpoint / Check | Status | Content-Type | Cache-Control | Key Verification | Result |
| --- | --- | --- | --- | --- | --- |
| `GET /` (`navigate`) | `200` | `text/html` | `public, max-age=0, must-revalidate` | `X-Robots-Tag: null`, `id="root"`, clean `<noscript>` links to `/privacy` & `/terms` | PASS |
| `GET /privacy` (`curl` / `cors` / `navigate` / `HEAD`) | `200` | `text/html` | `public, max-age=0, must-revalidate` | `200` across all 3 request profiles (`curl=200 cors=200 nav=200`) + `HEAD=200`, `X-Robots-Tag: null` | PASS |
| `GET /terms` (`curl` / `cors` / `navigate` / `HEAD`) | `200` | `text/html` | `public, max-age=0, must-revalidate` | `200` across all 3 request profiles (`curl=200 cors=200 nav=200`) + `HEAD=200`, `X-Robots-Tag: null` | PASS |
| `GET /privacy/` & `/terms/` (`curl` / `cors` / `navigate`) | `200` | `text/html` | `public, max-age=0, must-revalidate` | Trailing-slash parity (`200` across all 3 profiles) | PASS |
| `GET /unknown-cors` (`Sec-Fetch-Mode: cors`, `*/*`) | `404` | `text/plain` | `no-store` | Non-navigate unknown path remains blocked | PASS |
| `GET /api/health` | `200` | `application/json; charset=utf-8` | `no-store, no-cache, must-revalidate, private` | `appVersion: "1.2.0"`, `protocolVersion: 1`, `appEnv: "production"`, `dbConnected: true`, `authConfigured: true`, `X-Robots-Tag: null` | PASS |
| `GET /api/auth/session` | `200` | `application/json; charset=utf-8` | `no-store, no-cache, must-revalidate, private` | `authenticated: false`, `authConfigured: true`, `user: null`, `Vary: Cookie`, `ACAO: null` | PASS |
| `GET /api/sync/pull?cursor=0` (unauth) | `401` | `application/json; charset=utf-8` | `no-store, no-cache, must-revalidate, private` | `UNAUTHORIZED` JSON, `ACAO: null` | PASS |
| `POST /api/sync/push` (no CSRF header) | `403` | `application/json; charset=utf-8` | `no-store, no-cache, must-revalidate, private` | `CSRF_INVALID` JSON | PASS |
| `OPTIONS /api/sync/push` (`Origin: https://evil.example`) | `405` | `application/json; charset=utf-8` | `no-store, no-cache, must-revalidate, private` | `METHOD_NOT_ALLOWED`, `ACAO: null` (no CORS wildcard) | PASS |
| `GET /api/nonexistent` | `404` | `application/json; charset=utf-8` | `no-store, no-cache, must-revalidate, private` | `NOT_FOUND` JSON (no SPA HTML fallback) | PASS |
| `GET /api//health` | `404` | `application/json; charset=utf-8` | `no-store, no-cache, must-revalidate, private` | `NOT_FOUND` JSON | PASS |
| `GET /api/%2e%2e/health` | `404` | `text/plain; charset=utf-8` | `no-store` | Non-HTML `404` | PASS |
| `GET /materials/it3190/missing.pdf` | `404` | `text/plain; charset=utf-8` | `no-store` | Strict non-HTML asset `404` preserved | PASS |
| `HEAD /materials/it3120/it3120-mat-019.pdf` (`LOCAL_ONLY`) | `404` | `text/plain; charset=utf-8` | `no-store` | Excluded material strictly unavailable | PASS |
| `HEAD /materials/it3120/it3120-mat-038-808a6f1c.pdf` | `200` | `application/pdf` | `public, max-age=31536000, immutable` | `APPROVED_PUBLIC` asset served cleanly | PASS |
| `HEAD /materials/it3180/it3180-mat-064-47422620.pdf` | `200` | `application/pdf` | `public, max-age=31536000, immutable` | Largest approved PDF (`17.79 MiB`) served cleanly | PASS |

### Issue Caught & Fixed During Live Probe
1. During the initial probe against `4bb035d7`, `fetch()` calls with `Sec-Fetch-Mode: cors` and `Accept: */*` to `/privacy` and `/terms` received `404` due to the strict non-navigation SPA guard. Added `PUBLIC_LEGAL_SPA_EXACT = new Set(['/privacy', '/terms', '/privacy/', '/terms/'])` in `worker/index.ts`, verified unit test (`26/26` PASS in `tests/integration/worker-auth.test.ts`), redeployed as `5b3da42c`, and confirmed `200` across `curl`, `cors`, and `navigate` while `/unknown-cors` stays `404`.
2. Removed a stray literal `{' '}` inside the `<noscript>` block of `index.html:47` (reported during `@architect` review) and verified the live rendered raw HTML `<nav aria-label="Thông tin pháp lý">` on `https://exam-studio.exam-studio.workers.dev/`.

## 2. Live Google OAuth Flow & Runtime Tail Proof (Synthetic, No Real Account)

- `GET /api/auth/google/start?returnTo=/`:
  - `302` → `https://accounts.google.com/o/oauth2/v2/auth`
  - `redirect_uri`: `https://exam-studio.exam-studio.workers.dev/api/auth/google/callback`
  - `scope`: `openid email profile`
  - `response_type`: `code`, `code_challenge_method`: `S256`, `state`: present, `nonce`: present
  - Cookie: `__Host-es_oauth_bind` (`Path=/; Max-Age=600; HttpOnly; Secure; SameSite=Lax`)
  - `Cache-Control`: `no-store, no-cache, must-revalidate, private`
- Direct `GET` to the generated Google authorization URL: `302` within `accounts.google.com`, `hasInvalidClient: false`, `hasRedirectMismatch: false`, `hasDeletedClient: false`, `hasAccessBlocked: false`.
- Synthetic callback probe with valid single-use `state`, matching `__Host-es_oauth_bind` cookie, `iss=https://accounts.google.com`, and an intentionally synthetic invalid `code` captured via `wrangler tail exam-studio --format json` on `5b3da42c`:
  - `/api/auth/google/start` → `outcome: "ok"`, `status: 302`, `cpuTime: 7 ms`, `exceptions: []`
  - `/api/auth/google/callback` → `outcome: "ok"`, `status: 302` (`/?auth_error=provider_error`), `cpuTime: 10 ms`, `exceptions: []`, structured redacted warn log:
    `oauth_callback_exchange_failed` with `reason: "oauth_response_error"`, `errorCode: "invalid_grant"`, `statusCode: 400`.
  - **Significance:** Google's token endpoint accepted both production `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` plus production `redirect_uri`, rejecting only the synthetic invalid code. Zero raw secrets, emails, codes, states, or cookies appeared in Worker logs.
- Remote production D1 `exam-studio-sync-db` aggregate row count after probe (`APAC` / `HKG`, `0.81 ms` SQL duration): `users=0`, `sessions=0`, `devices=0`, `sync_records=0`, `oauth_states=0`, `size_after=131072` B.

## 3. Live Playwright Chromium Smoke & Screenshots (`docs/v1.2/screenshots-prod/`)

Browser: headless Chrome `159.0.8154.59` (emulation for mobile viewport `390×844`; **not** a physical phone or Safari engine). Totals: **`consoleErrors: 0`**, **`pageErrors: 0`**, **`httpErrors (>= 400): 0`**, **`failedRequests: 0`**, **`mutatingApiRequests: 0`**.

| # | Screenshot | Viewport | Key Verified Result |
| --- | --- | --- | --- |
| 1 | `prod-01-home-guest.png` | `1280×800` | `3` aligned subject cards (`cardTopSpreadPx: 0`), quiet footer links `/privacy` & `/terms` visible logged out, `0px` overflow |
| 2 | `prod-02-google-signin-enabled.png` | `1280×800` | `AccountMenu` opens in Guest mode; `"Đăng nhập với Google"` visible and **enabled** |
| 3 | `prod-03-privacy.png` | `1280×3368` | `/privacy` accessible logged out, title `"Chính sách quyền riêng tư — Exam Studio"`, 8 `h2` sections, 6-row data inventory table, `0px` overflow |
| 4 | `prod-04-terms.png` | `1280×2297` | `/terms` accessible logged out, title `"Điều khoản sử dụng — Exam Studio"`, 8 `h2` sections, `0px` overflow |
| 5 | `prod-05-settings-account.png` | `1280×800` | `#account-sync` Google button **enabled**; `#account-privacy` links to `/privacy` and `/terms`, `0px` overflow |
| 6 | `prod-06-practice-katex.png` | `1280×800` | `14` `.katex` nodes (`0` `.katex-error`); answering 1 question in Guest mode persists across `reload()` in `exam_studio_v1` (`_syncOutbox: 0`) |
| 7 | `prod-07-original-exam-pdf.png` | `1280×800` | `/subject/it3190/exams/it3190-exam-20211-final` fetches PDF `200 application/pdf` (`1,762,212 B`), renders `2` `<canvas>` pages (`1/7`), `0px` overflow |
| 8 | `prod-08-mobile-home-account.png` | `390×844` | Mobile home footer links clean, `AccountMenu` popover clamped inside viewport (`x=8..320`), `0px` overflow |
| 9 | `prod-09-mobile-practice.png` | `390×844` | Mobile practice view `0px` overflow |

Additional mobile checks: `/privacy` `0px` overflow (`390/390`), `/terms` `0px` overflow (`390/390`).

## 4. Items Pending Owner Manual Confirmation (Not Automated)

- Interactive real-account Google Login & logout on `https://exam-studio.exam-studio.workers.dev` (plus Guest → Google v1.1.0 migration in a browser holding pre-existing progress, if applicable).
- Google OAuth Consent Screen publishing/branding confirmation in Google Cloud Console (and non-Test-user sign-in if switched to `In production`).
- Physical iPhone Safari ↔ MacBook two-way sync check (headless Playwright WebKit `27.2` on `macOS 26.0.1` remains `BLOCKED_IN_HEADLESS_WEBKIT_ENV`; Edge/Windows `NOT_AVAILABLE_IN_MACOS_ENV`).
