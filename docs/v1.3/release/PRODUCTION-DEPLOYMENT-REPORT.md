# Production Deployment Report — Exam Studio v1.3.0

- **Target Worker:** `exam-studio` (config: `wrangler.jsonc` — production config, NOT preview config)
- **Production URL:** `https://<production-worker>.workers.dev`
- **Deploy Start (UTC):** `2026-12-10T00:14:38Z`
- **Deploy End (UTC):** `2026-12-10T00:15:25Z` (`47s` wall; `44.12s` upload + `1.15s` trigger activation)
- **Active Worker Version ID:** `62c53de7-132a-415e-a41a-9554db6841f0`
- **Previous Active (`v1.2.0` Rollback Baseline) Version ID:** `5b3da42c-1053-4ae9-9798-91326261f137` (Deployment `05f6d805-3553-4ee3-a520-a9de22c542b2`, `2026-12-09T16:08:12Z`)
- **Build Command:** `rm -rf dist && VITE_APP_ENV=production npm run build:with-materials` (`VITE_ENABLE_LOCAL_MATERIALS=false`, `VITE_MATERIALS_BASE_URL=/`)
- **Preview Header Guard:** Verified **0** occurrences of `noindex` in `dist/_headers` and live `HEAD /` response headers.
- **Worker Bundle Size:** `990.89 KiB` raw / `169.50 KiB` gzip (Worker Startup Time: `76 ms`)
- **Static Assets:** `916` dist files (`931` read by Wrangler incl. `_headers`/`.assetsignore`; `89` new/modified uploaded, `825` existing reused = `914` served objects), `469.21 MiB` (`492,001,698 B`), max file `19.17 MiB` (`materials/it3100/it3100-mat-005-3e7ebf3e.pdf`), `176 / 176` `APPROVED_PUBLIC` PDFs staged.
- **Active Production Bindings:**
  - `env.DB` → D1 Database `exam-studio-sync-db`
  - `env.ASSETS` → Assets
  - `env.APP_ENV` = `"production"`
  - `env.SESSION_TTL_DAYS` = `"14"`
  - `env.SESSION_IDLE_DAYS` = `"7"`
  - `env.TOMBSTONE_RETENTION_DAYS` = `"180"`
  - Secrets (names verified only): `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`
- **Preserved Environments:** RC2 Preview `https://<preview-worker>.workers.dev` verified still HTTP `200` (untouched).

## Live Endpoint Verification (Post-Deploy)

| Endpoint | Expected | Actual | Result |
| --- | --- | --- | :---: |
| `GET /api/health` | `200`, `v1.3.0`, `production`, DB & auth true | `200`, `appVersion:"1.3.0"`, `protocolVersion:1`, `appEnv:"production"`, `dbConnected:true`, `authConfigured:true` | **PASS** |
| `HEAD /` | `200 text/html`, NO `X-Robots-Tag: noindex` | `HTTP/2 200`, `content-type: text/html`, `x-content-type-options: nosniff`, `0` `noindex` | **PASS** |
| `GET /privacy` | `200 text/html` | `200 text/html` | **PASS** |
| `GET /terms` | `200 text/html` | `200 text/html` | **PASS** |
| `GET /api/auth/session` | `200`, unauthenticated guest, `authConfigured:true` | `200`, `authenticated:false`, `authConfigured:true`, `appEnv:"production"` | **PASS** |
| `GET /api/auth/google/start` *(no follow)* | `302` to Google OIDC PKCE | `HTTP/2 302` → `accounts.google.com/o/oauth2/v2/auth?...code_challenge_method=S256` | **PASS** |
| `GET /api/sync/pull` *(unauth)* | `401` | `401` | **PASS** |
| `POST /api/sync/push` *(unauth/no CSRF)* | `401`/`403` | `403` | **PASS** |
| `GET` `176` `APPROVED_PUBLIC` PDFs | `176/176` `200/206 application/pdf` `%PDF-` exact size | `176/176` (`139` legacy + `37` OOP, `423.72 MiB`), **`4/4` full SHA-256 exact match** | **PASS** |
| `GET` `10` withheld/missing PDF paths | `10/10` strict non-HTML `404` | `10/10` strict non-HTML `404` | **PASS** |
| `GET` RC2 preview `/` | `200` preserved | `200` | **PASS** |

*See `PRODUCTION-PDF-VERIFICATION.json` for all 176 individual PDF entries and 4 full-download SHA-256 digests (`it3190-mat-001`, `it3180-mat-001`, `it3100-mat-002`, `it3100-mat-029`).*
