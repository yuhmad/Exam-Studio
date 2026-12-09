# Cloudflare Production Deployment Report — Exam Studio v1.1.0 (Option B+)

- **Deployment Timestamp (UTC):** `2026-12-09T13:08:41.930Z` (`2026-12-09 20:08:41 +07:00`)
- **Owner Authorization Timestamp:** `2026-12-09T20:00:00+07:00` *(explicit written Product Owner approval — Option B+ Free Tier, `139` `APPROVED_PUBLIC` PDFs, `1` `LOCAL_ONLY`, `1` `DUPLICATE_ALIAS`, derived content `D1`)*
- **Status:** **LIVE DEPLOYED & HEADER-VERIFIED** *(ready for Wave P9 browser E2E live smoke test)*
- **Public Privacy Hygiene:** Personal email masked (`s***@icloud.com`), Cloudflare Account ID masked to last 4 hex characters (`...026e`), **0** tokens/cookies/secrets, **0** raw local paths or unapproved filenames.

---

## 1. Live Deployment Identity

| Field | Verified Value |
| --- | --- |
| **Worker Name** | `exam-studio` (`wrangler.jsonc`) |
| **Production URL** | **`https://exam-studio.exam-studio.workers.dev`** |
| **Cloudflare Account** | `S***@icloud.com's Account` (`...026e`, single-account OAuth login) |
| **Hosting Architecture** | **Option B+** — Cloudflare Workers Static Assets + minimal fallback Worker (`worker/index.ts`, `not_found_handling: "none"`) |
| **Plan / Paid Resources** | **Workers Free Tier (`$0`)** — `0` R2 buckets, `0` KV namespaces, `0` D1 databases, `0` paid add-ons created |
| **Current Version / Deployment ID** | **`c923e68e-602f-45d4-8341-7c26d7cfd5a5`** (`100%` traffic, source: `Upload`, `Automatic deployment on upload.`) |
| **Wrangler CLI Version** | `4.172.0` (project-local) |
| **Base Branch / Pre-Publication Ref** | `release/v1.1.0-integration` (previous checkpoint: `checkpoint/v1.1.0-pre-publication` @ `c765a27`) |
| **DNS Resolution** | `172.67.150.151`, `104.21.30.50` *(first-time `exam-studio.workers.dev` subdomain auto-registered during deploy; edge TLS cert provisioned & live within ~90 s; subdomain remains editable in Cloudflare Dashboard → Workers → Subdomain)* |
| **Worker Script Bundle** | `3.10 KiB` / gzip `1.29 KiB` (binding: `env.ASSETS → Assets`) |
| **Total `dist/` Footprint** | **`870` files** / **`277.16 MiB`** (`4.35%` of Free `20,000`-file limit; max single file **`17.79 MiB`** / `18,659,256 B` `< 25 MiB`) |
| **Static Assets Published** | **`868`** public served assets (`850` uploaded + `18` deduplicated in `46.15 s`; excludes `_headers` and `.assetsignore`; Wrangler reported reading `883` directory/file entries; total deploy duration `58.6 s`, exit `0`) |

---

## 2. Staged Original Materials Summary (`docs/evidence/PUBLIC-ASSET-MANIFEST.json`)

Build command used: `VITE_APP_ENV=production VITE_ENABLE_LOCAL_MATERIALS=false VITE_MATERIALS_BASE_URL="/" npm run build` (verified baked `VITE_ENABLE_LOCAL_MATERIALS:"false",VITE_MATERIALS_BASE_URL:"/"` inside `dist/assets/packLoader-C9vOH8SN.js`).

Staging command used: `node scripts/stage-static-materials.mjs --remediation-index .sanitized-materials/remediation-index.json --clean --execute --confirm-rights`

| Category | Count | Size | Notes |
| --- | ---: | ---: | --- |
| Total manifest records | `141` | — | `140` unique + `1` duplicate alias |
| **Approved Public PDFs staged** | **`139`** | **`245,969,066 B` (`234.57 MiB`)** | All under `/materials/<subjectId>/<materialId>-<sha8>.pdf`, `%PDF-` & SHA-256 verified |
| — `raw_clean` | `114` | — | Verified clean original PDFs staged directly from read-only source roots |
| — `sanitized_derivative` | `17` | — | LMS/MOOC URLs, watermarks & metadata scrubbed in `.sanitized-materials/` |
| — `redacted_derivative` | `7` | — | True text+pixel+link+metadata redactions (`REDACTED_VERIFIED`, `VISUAL_PASS`) |
| — `docx_pdf_derivative` | `1` | `45,233 B` | `it3120-mat-013` converted 100% offline to PDF (`Be Vietnam Pro`) |
| Duplicate alias (no duplicate upload) | `1` | `0 B` staged | `it3180-mat-069` → `it3180-mat-060` (`/materials/it3180/it3180-mat-060-82021218.pdf`) |
| Refused / `LOCAL_ONLY` (replaced) | `1` | `0 B` staged | `it3120-mat-019` (handwritten student work kept local; superseded by clean `it3120-mat-038`) |
| `PENDING_OWNER_REVIEW` / `HOLD_PRIVACY` staged | **`0`** | `0 B` | Strict fail-closed enforcement |
| Largest single staged asset | `1` | **`18,659,256 B` (`17.79 MiB`)** | `it3180-mat-064` (`/materials/it3180/it3180-mat-064-47422620.pdf`, `< 25 MiB` cap) |
| Errors / path collisions | **`0`** | — | `0` raw paths or filenames emitted in `PUBLIC-ASSET-MANIFEST.json` |

---

## 3. Wave P7 Pre-Deploy Gate Results (All Exit `0`)

| Gate / Command | Exit | Key Output |
| --- | ---: | --- |
| `npm run typecheck` | `0` | `tsc --noEmit` clean (`0` errors) |
| `npm run lint` | `0` | `0` errors, `4` pre-existing React Fast Refresh warnings (`MathText.tsx`, `SourceViewerSplitLayout.tsx`) |
| `npm run validate:content` | `0` | `PASS — 0 error(s), 0 warning(s), 0 broken source link(s), 0 exam contamination(s)` (`1,607` Q / `1,507` `VERIFIED` / `42` exams / `44` lessons / `245` cards / `7` sheets / `141` mats) |
| `npm audit --omit=dev --json` | `0` | `0` production vulnerabilities (`zod@4.6.7`) |
| `VITE_APP_ENV=production VITE_ENABLE_LOCAL_MATERIALS=false VITE_MATERIALS_BASE_URL="/" npm run build` | `0` | Built in `3.25 s`; confirmed `VITE_ENABLE_LOCAL_MATERIALS:"false"` and `VITE_MATERIALS_BASE_URL:"/"` baked in `packLoader-C9vOH8SN.js` |
| `node scripts/stage-static-materials.mjs --remediation-index .sanitized-materials/remediation-index.json --clean --execute --confirm-rights` | `0` | `139` PDFs copied (`245,969,066 B` / `234.57 MiB`), `1` refused (`it3120-mat-019`), `0` errors; wrote `docs/evidence/PUBLIC-ASSET-MANIFEST.json` |
| `node scripts/check-dist-hygiene.mjs --allow-approved-materials` | `0` | `PASS: 870/20000 files, 277.16 MiB total, max=17.79 MiB, approvedPdfs=139` (`0` errors, `0` warnings, `0` raw unredacted HOLD SHA-256 hits, `0` `.docx`, `0` `/local-materials/`) |
| `node scripts/audit_content_quality.mjs` | `0` | `ERROR=0 \| WARN=16` (legacy exact dup pairs) `\| INFO=3 \| KaTeX=5539 (err=0) \| Figures=500 (26.7 MiB)` |
| `npm run test` | `0` | **`10/10` test files, `140/140` tests PASS** (`3.09 s`), incl. updated `swarm-b-content-regression.test.ts` (`8/8` post-authorization invariants) |
| `npm run cf:deploy:dry-run` | `0` | `Total Upload: 3.10 KiB / gzip: 1.29 KiB`, `env.ASSETS` binding verified |
| `npx --no-install wrangler whoami` | `0` | Confirmed `S***@icloud.com's Account` (`...026e`), `workers (write)`, `workers_scripts (write)` |

---

## 4. Wave P8 Live HTTP/2 Header & Integrity Probes

Executed against `https://exam-studio.exam-studio.workers.dev` via `curl` after edge TLS propagation (`2026-12-09T13:10:32Z`):

| Endpoint | Request Headers | HTTP Status | `Content-Type` | Key Headers / Integrity Verification | Result |
| --- | --- | :---: | --- | --- | :---: |
| `/` | `HEAD` | `HTTP/2 200` | `text/html` | `cache-control: public, max-age=0, must-revalidate`; `nosniff`, `SAMEORIGIN`, `COOP: same-origin`, `Referrer-Policy`, `Permissions-Policy` | **PASS** |
| `/subject/it3190/practice` | `HEAD`, `Sec-Fetch-Mode: navigate`, `Accept: text/html` | `HTTP/2 200` | `text/html` | SPA fallback via `worker/index.ts`; `max-age=0, must-revalidate` + full security headers | **PASS** |
| `/packs/it3190/manifest.json` | `HEAD` | `HTTP/2 200` | `application/json` | `cache-control: public, max-age=300, must-revalidate`; `etag` + full security headers | **PASS** |
| `/materials/it3120/it3120-mat-013-0821a29a.pdf` *(DOCX→PDF)* | `HEAD` & `GET` (`Accept-Encoding: identity`) | `HTTP/2 200` | `application/pdf` | `content-disposition: inline`; `max-age=31536000, immutable`; `nosniff`; `content-length: 45233`; downloaded `45,233 B`; `%PDF-1.4`; SHA-8 **`0821a29a`** match | **PASS** |
| `/materials/it3180/it3180-mat-072-2c85ebdf.pdf` *(true-redacted)* | `HEAD` & `GET` (`Accept-Encoding: identity`) | `HTTP/2 200` | `application/pdf` | `content-disposition: inline`; `max-age=31536000, immutable`; `nosniff`; `content-length: 3119978`; downloaded `3,119,978 B`; `%PDF-1.4`; SHA-8 **`2c85ebdf`** match | **PASS** |
| `/materials/it3180/it3180-mat-064-47422620.pdf` *(largest, 17.79 MiB)* | `HEAD` & `GET` (`Accept-Encoding: identity`) | `HTTP/2 200` | `application/pdf` | `content-disposition: inline`; `max-age=31536000, immutable`; `nosniff`; `content-length: 18659256`; downloaded `18,659,256 B`; SHA-8 **`47422620`** match | **PASS** |
| `/materials/it3180/it3180-mat-064-47422620.pdf` | `HEAD`, `Range: bytes=0-1023` | `HTTP/2 200` | `application/pdf` | Confirms documented native Cloudflare Workers Static Assets full-body response (no `Accept-Ranges` / `Content-Range`) | **PASS (expected)** |
| `/materials/nonexistent.pdf` | `HEAD`, `Sec-Fetch-Mode: navigate`, `Accept: text/html` | **`HTTP/2 404`** | `text/plain; charset=utf-8` | `cache-control: no-store`; `x-content-type-options: nosniff` (no HTML fallback) | **PASS** |
| `/packs/nonexistent.json` | `HEAD`, `Sec-Fetch-Mode: navigate`, `Accept: text/html` | **`HTTP/2 404`** | `text/plain; charset=utf-8` | `cache-control: no-store`; `x-content-type-options: nosniff` (no HTML fallback) | **PASS** |
| `/local-materials/it3190-mat-001` | `HEAD`, `Sec-Fetch-Mode: navigate`, `Accept: text/html` | **`HTTP/2 404`** | `text/plain; charset=utf-8` | `cache-control: no-store`; `x-content-type-options: nosniff` (local dev route blocked) | **PASS** |
| `/materials/it3120/it3120-mat-019.pdf` *(`LOCAL_ONLY`)* | `HEAD`, `Sec-Fetch-Mode: navigate`, `Accept: text/html` | **`HTTP/2 404`** | `text/plain; charset=utf-8` | `cache-control: no-store`; `x-content-type-options: nosniff` (unapproved handwritten doc absent) | **PASS** |

---

## 5. Minor Non-Blocking Observations

1. **Duplicate `x-content-type-options: nosniff` on `/materials/*`:** Because both `/*` and `/materials/*` in `public/_headers` declare `X-Content-Type-Options: nosniff`, Cloudflare emits the header twice on PDF responses. This is benign and spec-compliant (`nosniff` remains enforced); the redundant line under `/materials/*` can be removed on the next routine build.
2. **Initial `workers.dev` TLS propagation:** Immediately after first-time registration of `exam-studio.workers.dev`, HTTPS returned TLS handshake alert `40` for ~1 minute while Cloudflare minted and pushed the edge certificate; all subsequent `HTTP/2` probes succeeded cleanly (`11/11`).
3. **Rollback & Maintenance:** See [ROLLBACK-RUNBOOK.md](../deployment/ROLLBACK-RUNBOOK.md) (checkpoint `checkpoint/v1.1.0-pre-publication` @ `c765a27` for emergency revert to 0 public PDFs) and [MAINTENANCE-GUIDE.md](../deployment/MAINTENANCE-GUIDE.md).
