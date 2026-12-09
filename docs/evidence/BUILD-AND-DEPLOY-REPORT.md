# Build, Integrity & Deploy Readiness Report — Exam Studio v1.1.0

- **Verification Timestamp (UTC):** `2026-12-09T11:37–11:46Z` (`2026-12-09 18:37–18:46 +07`)
- **Branch / Base Merge Commit:** `release/v1.1.0-integration` (`05edfb4` + integrated Waves F1, F2, F3, F5/F6)
- **Host:** `Apple M1 Pro` (`arm64`, `10` CPU cores, `16 GiB` RAM, `macOS 26.0.1` Build `25A362`)
- **Runtime Toolchain:** `node v24.22.3` · `npm 11.19.1` · `typescript@5.9.3` · `vite@6.4.6` · `react@19.3.1` · `dexie@4.4.7` · `katex@0.19.1` · `pdfjs-dist@6.5.438` · **`zod@4.6.7`** · `vitest@3.2.7` · `@playwright/test@1.65.2` · `wrangler@4.172.0` · `eslint@9.39.5`
- **Build & Static Dry-Run Gate (`G-F5`):** **`PASS`** (config, `worker/index.ts`, hygiene, staging dry-run, `wrangler deploy --dry-run` all exit `0`)
- **Publication Gate (`G-F6`):** **`BLOCKED_AWAITING_AUTHORIZATION`** (`0 / 141` raw source files approved; see `docs/deployment/OWNER-AUTHORIZATION-REQUIRED.md`)
- **Live Deploy / GitHub Gate (`G-F7`):** **`BLOCKED_AWAITING_AUTHORIZATION`** (no live deploy executed; no remote push/creation performed)

> **Security note:** No credentials were extracted from macOS Keychain, browser profiles, or external projects. No raw tokens, passwords, or real PII values appear in `dist/`, docs, or logs.

---

## 1. Sequential CLI Gate Results (Pass 0 — All `11 / 11` Exit `0`)

| # | Gate / Command | Exit | Duration | Verified Output Summary |
| :---: | --- | :---: | ---: | --- |
| 1 | `npm run typecheck` (`tsc --noEmit`) | `0` | `7s` | `0` TypeScript errors repo-wide |
| 2 | `npm run lint` (`eslint .`) | `0` | `3s` | `0` errors, `4` non-blocking `react-refresh/only-export-components` warnings (`MathText.tsx` ×3, `SourceViewerSplitLayout.tsx` ×1) |
| 3 | `node scripts/check-css-tokens.mjs --strict-fallbacks` | `0` | `<1s` | `4,414` refs (`135` unique) across `13` CSS + `79` TS(X) files; `114` `tokens.css` + `24` scoped; **`0` undefined** |
| 4 | `npm run validate:content` | `0` | `1s` | `1,607` unique Q (`1,507V / 67P / 14C / 19U`), `42` exams (`29/11/2`), `44` lessons, `245` flashcards, `7` cheat sheets, `141` materials; **`0` errors, `0` warnings, `0` broken source links, `0` exam contamination** |
| 5 | `node scripts/audit_content_quality.mjs` | `0` | `<1s` | Expected `16` `WARN:UNMERGED_DUPLICATE_QUESTION` legacy exact pairs (preserved for ID stability, canonical-deduped in Auto Mock per `ADR-010`) |
| 6 | `npm run test` (`vitest run`) | `0` | `4s` (`3.16s` run) | **`10 / 10` files, `139 / 139` tests PASS** (`0` failed, `0` skipped) |
| 7 | `npm audit --omit=dev --json` | `0` | `1s` | **`0` production vulnerabilities** (`info: 0, low: 0, moderate: 0, high: 0, critical: 0`); `zod=4.6.7` (`GHSA-mrhx-c7xc-m3w5` resolved). *(Dev-only `vitest@3.2.7` deferred per `ADR-011` — see `SECURITY-DEPENDENCY-REPORT.md`.)* |
| 8 | `npm run build` (`tsc --noEmit && vite build`) | `0` | `3.23s` Vite | `2,432` modules transformed into `dist/` (`0` TS errors, post-P2 `#35` rebuild) |
| 9 | `node scripts/check-dist-hygiene.mjs` | `0` | `<1s` | **`731 / 20,000` files**, **`42.58 MiB`** (`44,650,551 B`), max **`5.73 MiB`** (`packs/it3180/questions.json`), **`approvedPdfs=0`**, **`0` errors, `0` WARNs** |
| 10 | `node scripts/stage-static-materials.mjs` | `0` | `<1s` | `mode=DRY_RUN outDir=dist inspected=141 eligible=0 (0 MiB) refused=141 errors=0` (`110 PENDING/CLEAN`, `22 PENDING/NEEDS_MANUAL_REVIEW`, `8 HOLD_PRIVACY/REDACTION_REQUIRED`, `1 DUPLICATE_ALIAS/NEEDS_MANUAL_REVIEW`) |
| 11 | `npm run cf:deploy:dry-run` | `0` | `2s` | `wrangler 4.172.0` — `Total Upload: 3.10 KiB / gzip: 1.29 KiB`, binding `env.ASSETS` (`--dry-run: exiting now.`) |

---

## 2. Production Artifact Audit (`dist/`)

| Bucket in `dist/` | File Count | Size (MiB) | Notes |
| --- | ---: | ---: | --- |
| `dist/packs/**/*.json` | `27` | `10.33` | `9` shards × `3` subjects (`it3190`, `it3180`, `it3120`) |
| `dist/figures/**/*` | `500` | `26.70` | Extracted diagrams & question images (`+40` vs v1.0.0) |
| `dist/assets/**/*` | `200` | `5.54` | Content-hashed JS, CSS, and self-hosted `@fontsource` fonts |
| Root static files | `4` | `< 0.01` | `index.html`, `_headers`, `.assetsignore`, `favicon.svg` |
| Raw PDF / Office binaries (`.pdf`, `.doc*`, `.ppt*`, `.xls*`) | **`0`** | **`0.00`** | Default-deny publication gate enforced; no `dist/local-materials/` |
| **Total (`find dist -type f`)** | **`731`** | **`42.58`** (`44,650,551 B`) | `731 / 20,000` Cloudflare Workers Static Assets file limit (`3.7%`; Wrangler reads `740` entries incl. `9` dirs) |

- **Largest single asset:** `dist/packs/it3180/questions.json` = `6,011,838 B` (**`5.73 MiB`**) — well under Cloudflare Workers Static Assets' **`25 MiB`** single-file cap.
- **`pdfjs-dist` chunk isolation:**
  - `dist/index.html` references to `pdfjs`: **`0`**.
  - `pdfjs-Be6aZI0i.js` (`449.71 kB` │ gzip `135.11 kB`) is shared via `PdfViewer-DY8B4trt.js` (`30.15 kB` │ gzip `10.21 kB`, `PdfViewer-CExY8U0f.css` `7.58 kB` / `1.76 kB` gz) across the 5 lazy-loaded viewer/study routes (`MaterialViewerPage`, `PracticePage`, `OriginalExamDetailPage`, `MockExamRunnerPage`, `MistakesPage`); Home, Overview, Roadmap, Knowledge, Cheat Sheet, Flashcards, Bookmarks, Library list, Stats, Settings, and Guide do not render `PdfViewer`.
- **Other top JS chunks (post-P2 rebuild):** `react-vendor` (`263.61 kB` / `83.71 kB` gz), `katex` (`261.81 kB` / `77.88 kB` gz), `index-DqPPletR.js` (`185.43 kB` / `54.65 kB` gz), `dexie` (`99.65 kB` / `32.60 kB` gz), `PracticePage-ChOn-ONj.js` (`76.08 kB` / `21.59 kB` gz), `SettingsPage` (`51.32 kB` / `13.76 kB` gz).

---

## 3. Worker Routing & Static Publication Gate Verification

- **Config:** `wrangler.jsonc` (`main: "./worker/index.ts"`, `compatibility_date: "2026-12-09"`, `assets: { directory: "./dist", binding: "ASSETS", not_found_handling: "none" }`, `account_id` unset).
- **Cloudflare deploy dry-run:** `npm run cf:deploy:dry-run` exited `0` (`Total Upload: 3.10 KiB / gzip: 1.29 KiB`, `env.ASSETS`).
- **Strict static `dist/` HTTP probe (`http://127.0.0.1:4177`, zero Vite preview middleware, matching `worker/index.ts` non-SPA 404 semantics):**

| Probe Path | HTTP Status | `Content-Type` | Expected | Result |
| --- | :---: | --- | --- | :---: |
| `/local-materials/it3190-mat-001` | `404` | `text/plain; charset=utf-8` | Non-HTML `404` | **PASS** |
| `/materials/missing.pdf` | `404` | `text/plain; charset=utf-8` | Non-HTML `404` | **PASS** |
| `/packs/missing.json` | `404` | `text/plain; charset=utf-8` | Non-HTML `404` | **PASS** |
| `/figures/missing.png` | `404` | `text/plain; charset=utf-8` | Non-HTML `404` | **PASS** |
| `/subject/it3190/practice` | `200` | `text/html; charset=utf-8` | SPA `index.html` | **PASS** |

- **UI gate on production `dist/` (`20-publication-gate-prod.png`):** Opening `Xem đề gốc` displays `Tài liệu chưa mở trực tuyến` with the inline local-only PDF picker, **zero** leaked local disk paths (`/Users/`, `ML&DM IT3190/`, `CNPM IT3180/`, `PTTKHT IT3120/`, `relativePath`), and **zero** infinite retry requests.
- **Local dev RFC 9110 Range (`http://127.0.0.1:4176` Vite dev only):** `GET /local-materials/it3190-mat-015` with `Range: bytes=0-1023` returned `206 Partial Content` (`Content-Range: bytes 0-1023/2694707`, `Accept-Ranges: bytes`, `Content-Type: application/pdf`).

---

## 4. Remaining Owner Blockers Before Live Production Deployment

1. **`G-F6` (Publication Rights & Privacy):** `docs/content/PUBLICATION-MANIFEST.json` (`sha256: f3a4e8a9e539...`) holds `0 / 141` approved files (`132 PENDING_OWNER_REVIEW`, `8 HOLD_PRIVACY`, `1 DUPLICATE_ALIAS`). Deploy can still launch cleanly in **Option B** (app + study data + learner-local PDF import, `0` hosted raw PDFs) once authorized, or **Option B+ / A** after completing sign-off in `docs/deployment/OWNER-AUTHORIZATION-REQUIRED.md`.
2. **`G-F7` (Cloudflare Auth & Remote GitHub):** Authenticate `wrangler` (and decide R2 billing if choosing Option A) and give explicit approval before executing `wrangler deploy` or creating/pushing any remote Git repository.
