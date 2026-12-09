# Exam Studio v1.2.0 — Regression & E2E Test Report

- **Date:** 2026-12-09
- **Branch:** `feature/cloud-sync` (Cloud Sync Edition, v1.2.0)
- **Strict Scope:** 3 final-exam subjects (`it3190`, `it3180`, `it3120`)
- **Cloudflare Account (Preview):** `S***@icloud.com's Account (...026e)`
- **Preview Endpoint Verified (read-only Guest mode):** `https://exam-studio-sync-preview.exam-studio.workers.dev`
- **Build Under Test:** Rebuilt production/preview `dist/` (including `syncEngine.ts` `stop()` loop guard, `AccountSyncContext.tsx` `wipe_local` / `deleteCloudAccount` migration hint cleanup, `AccountMenu.tsx` `data-account-trigger="true"`, preview-only `dist/_headers` with `X-Robots-Tag: noindex, nofollow`, and all **139** staged `APPROVED_PUBLIC` PDFs in `dist/materials/`).
- **Worker Topology Note:** All Chromium E2E runs were executed strictly sequentially (`--workers=1`) against the real same-origin `createWorkerHandler` + in-memory `node:sqlite` D1 (`migrations/0001_init.sql`) + `dist/` test server (`tests/e2e/helpers-sync-server.ts`) via `PW_PORT`.

---

## 1. Summary Matrix

| Suite | File(s) | Pass | Fail | Skip | Total | Duration | Status |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Backend Auth, Session & Routing (Vitest, post-#18 fix) | `tests/integration/worker-auth.test.ts` | 23 | 0 | 0 | 23 | 3.87s (all 4 files) | PASS |
| Backend Sync, Isolation & Account API (Vitest, post-#24 fix) | `tests/integration/worker-sync.test.ts` | 16 | 0 | 0 | 16 | (incl. above) | PASS |
| Cloud Sync 20-Scenario & v1.1 Migration (Vitest, ref `#22` / `#27`) | `tests/integration/sync-scenarios.test.ts`, `tests/integration/data-migration-v11.test.ts` | 19 | 0 | 0 | 19 | (incl. above) | PASS |
| Cloud Sync Browser E2E & 13 Screenshots (`desktop-chromium`, includes internal mobile `390×844` context) | `tests/e2e/cloud-sync.spec.ts` | 8 | 0 | 0 | 8 | 11.0s | PASS |
| v1.1 Critical Flows (`desktop-chromium` + `mobile-chromium`) | `tests/e2e/critical-flows.spec.ts` | 22 | 0 | 0 | 22 | (57.4s combined) | PASS |
| v1.1 Anti-Regression Suite (`desktop-chromium` + `mobile-chromium`) | `tests/e2e/regressions.spec.ts` | 12 | 0 | 6 | 18 | (incl. above) | PASS |
| v1.1 UX Redesign Suite (`desktop-chromium` + `mobile-chromium`, post AC-11 `+1` account trigger update) | `tests/e2e/v11-ux-redesign.spec.ts` | 14 | 0 | 6 | 20 | 13.1s | PASS |
| v1.1 Integrated Release Qualification (`desktop-chromium` + `mobile-chromium`) | `tests/e2e/v11-release-qualification.spec.ts` | 6 | 1* | 7 | 14 | (incl. above) | EXPECTED ENV MISMATCH* |
| Live Preview Read-Only Browser Smoke (Desktop `1280×800` + Mobile `390×844`) | `https://exam-studio-sync-preview.exam-studio.workers.dev` | 6 | 0 | 0 | 6 | — | PASS |

- **Combined Playwright regression (after AC-11 assertion update):** **62 passed, 1 expected staged-PDF mismatch\*, 19 viewport-scoped skips (82 total)**. Zero functional regressions detected in `src/`, `worker/`, or `shared/`.
- **ESLint:** `npx eslint tests/integration/` → 0 errors, 0 warnings; `npx eslint tests/e2e/helpers-sync-server.ts tests/e2e/cloud-sync.spec.ts` → 0 errors, 0 warnings; `npx eslint tests/e2e/v11-ux-redesign.spec.ts` → 0 errors, 0 warnings.

---

## 2. Per-Project Breakdown (Playwright Local Regression)

| Spec | `desktop-chromium` (Pass / Fail / Skip) | `mobile-chromium` (Pass / Fail / Skip) | Notes |
| --- | :---: | :---: | --- |
| `tests/e2e/cloud-sync.spec.ts` | 8 / 0 / 0 | — (runs dedicated `390×844` mobile context inside test `10–11`) | Ran against rebuilt `dist/` (`SUITE1_EXIT=0`, `11.0s`). |
| `tests/e2e/critical-flows.spec.ts` | 11 / 0 / 0 | 11 / 0 / 0 | All 3 subjects, KaTeX, hints, draft persistence, mock exam, backup/restore, isolation, IndexedDB PDF pass cleanly. |
| `tests/e2e/regressions.spec.ts` | 9 / 0 / 0 | 3 / 0 / 6 | The 6 skips are explicit desktop-only tests under `mobile-chromium`. |
| `tests/e2e/v11-ux-redesign.spec.ts` (initial run) | 9 / 1 / 0 | 4 / 0 / 6 | Failed solely on AC-11 `1440×900` fold count (`23` vs `<= 22`, see §3). |
| `tests/e2e/v11-ux-redesign.spec.ts` (re-run post AC-11 edit) | 10 / 0 / 0 | 4 / 0 / 6 | `UX_SPEC_EXIT=0` (`13.1s`). |
| `tests/e2e/v11-release-qualification.spec.ts` | 5 / 1* / 1 | 1 / 0 / 6 | S1, S2, S3, S4 (desktop & mobile), S6 PASS. S5 failed only at line 492 (see §4). |

---

## 3. AC-11 Practice Fold Density Breakdown (`tests/e2e/v11-ux-redesign.spec.ts`)

During the initial regression run on desktop `1440×900` (`/subject/it3190/practice`), the single new compact sidebar footer account button (`[data-account-trigger="true"]`) increased the sidebar control count by exactly `+1`:

| Metric (`1440×900` Practice above fold) | v1.1.0 Budget | Observed Before Update | Updated v1.2.0 Assertion | Observed Status |
| --- | ---: | ---: | ---: | --- |
| Baseline non-source, non-account controls | `<= 22` | `22` (`sidebar=11 + main=11`) | `<= 22` | PASS (`22`) |
| Sidebar footer `[data-account-trigger="true"]` | `0` (not yet shipped) | `1` (sidebar total `11 → 12`) | `=== 1` | PASS (`1`) |
| Compact `[data-source-trigger]` | `<= 1` | `1` (main total `12`, incl. trigger) | `<= 1` | PASS (`1`) |
| Total visible interactive controls | `<= 23` | `24` (`sidebar=12 + main=12`) | `<= 24` | PASS (`24`) |
| Visible badges/pills above fold | `<= 4` | `<= 4` | `<= 4` | PASS |

**Change applied:** Updated `measurePracticeFold` and lines 331–354 of `tests/e2e/v11-ux-redesign.spec.ts` strictly to separate `[data-account-trigger="true"]` (`=== 1`) while keeping the `<= 22` baseline budget, `<= 1` source trigger cap, `<= 24` combined total, and `<= 4` badge cap enforced. Re-ran `tests/e2e/v11-ux-redesign.spec.ts` → **14 passed, 6 skipped, 0 failed (`13.1s`)**.

---

## 4. Non-Regression Findings & Operational Notes

1. **\*`tests/e2e/v11-release-qualification.spec.ts:492` (`S5` prod publication gate assertion — expected mismatch on staged build):**
   - Mid-exam closed-book lock passed (`0` `[data-source-trigger]` and `0` open viewer panes during `IN_PROGRESS` mock exam, lines 472–473).
   - Post-submit unlock and internal-path leak guard passed (zero matches for absolute home-directory paths, raw folder names, `relativePath`, or `IndexedDB`, line 491).
   - Line 492 expects the restricted placeholder substring `"Tài liệu chưa mở trực tuyến"`, which only renders on builds **without** staged PDFs. Because the v1.2.0 `dist/` bundle legitimately includes all **139 `APPROVED_PUBLIC` PDFs** in `dist/materials/` (`VITE_MATERIALS_BASE_URL="/"`), the viewer opened the real approved PDF (`"Đang tải tài liệu Đề thi cuối kì 20212 (ảnh chụp LMS + ghi chú SV)…"`). Left `v11-release-qualification.spec.ts` untouched (out of edit scope); recommend gating line 492/503 behind an unstaged-build check in a follow-up cleanup if desired.
2. **Standalone `npm run preview` proxy behavior during Playwright runs:**
   - Running Playwright with the default `vite preview` webServer (port `4173`) and no Worker process listening on `127.0.0.1:8787` causes Vite's inherited `/api` proxy rule (`vite.config.ts:40-45`) to return HTTP `500` (`connect ECONNREFUSED 127.0.0.1:8787`) on `GET /api/auth/session`. The app degrades cleanly to Guest mode, while `RuntimeIssueCollector` in the v1.1.0 Playwright specs rightly rejects HTTP `>= 400` responses. Starting the real local same-origin Worker (`tests/e2e/helpers-sync-server.ts` via `PW_PORT`, or `wrangler dev --local --port 8787`) eliminates those proxy `500`s and mirrors production/preview routing.
3. **Worker path-traversal bug caught in Phase 1 & resolved (`#14` → `#15` → `#18`):**
   - `tests/integration/worker-auth.test.ts` caught that `worker/index.ts` previously invoked `new URL(request.url)` prior to checking `isApiPath()` / `SUSPICIOUS_API_PATH_RE`, collapsing raw `/api/../secret` to `/secret` (`200 text/html`). Patched in `worker/index.ts` and re-verified at **39/39 PASS** across `worker-auth.test.ts` + `worker-sync.test.ts` (and **58/58 PASS** across all 4 integration test files after `#24`/`#27`).
4. **Minor non-blocking visual polish (`04-migration-dialog.png`):**
   - When only 1 category count is non-zero (`Câu đánh dấu: 1`), the single tile sits in the left column of the 2-column count grid while `Tổng mục đồng bộ: 1` spans full width right-aligned. Fully legible with zero overflow.

---

## 5. Mandatory v1.2.0 Screenshot Archive (`docs/v1.2/screenshots/`)

All **13/13** screenshots were generated by `tests/e2e/cloud-sync.spec.ts` using synthetic accounts (`Minh An` / `Bao Chau`, synthetic `@example.com` emails only) against the built `dist/` bundle with all 139 staged PDFs:

| # | Filename | Viewport | Flow Captured |
| ---: | --- | :---: | --- |
| 1 | `01-guest-home.png` | `1280×800` | Guest Home `/` |
| 2 | `02-google-login-entry.png` | `1280×800` | Home `/` with `AccountMenu` popover showing `"Đăng nhập với Google"` |
| 3 | `03-account-menu.png` | `1280×800` | Signed-in `AccountMenu` showing synthetic profile & `Đã đồng bộ` |
| 4 | `04-migration-dialog.png` | `1280×800` | `MigrationModal` after signing in with existing guest bookmark |
| 5 | `05-sync-pending.png` | `1280×800` | `AccountMenu` showing `Chờ đồng bộ` with pending counter before flush |
| 6 | `06-sync-success.png` | `1280×800` | `AccountMenu` showing `Đã đồng bộ` + timestamp after `"Đồng bộ ngay"` |
| 7 | `07-offline-mode.png` | `1280×800` | Offline browser context (`Đang ngoại tuyến`) with local bookmark saved |
| 8 | `08-cross-device-sync.png` | `1280×800` | Isolated Device B (`BrowserContext` 2) displaying synced bookmarks |
| 9 | `09-account-switching.png` | `1280×800` | Switched to Account B showing 0 of Account A's bookmarks |
| 10 | `10-mobile-account-ux.png` | `390×844` | Mobile `AccountMenu` popover clamped inside viewport (`0px` overflow) |
| 11 | `11-mobile-practice.png` | `390×844` | Mobile Practice `/subject/it3190/practice` (`0px` overflow) |
| 12 | `12-original-exam-viewer.png` | `1280×800` | Original Exam Viewer `/subject/it3190/exams/it3190-exam-20211-final` (KaTeX + synced bookmark indicators + `PDF gốc`) |
| 13 | `13-data-export-delete-ui.png` | `1280×800` | `/settings#account-sync` sync scope table, delete danger UI, privacy disclosures & export toast |

*(Spot-checked visually: `04`, `08`, `10`, `12`, `13` — clean typography, Vietnamese diacritics, KaTeX rendering, zero clipping/overlap, zero personal data.)*

---

## 6. Live Preview Smoke Verification (Read-Only Guest Mode)

Target: `https://exam-studio-sync-preview.exam-studio.workers.dev` (Chrome `159.0.8154.59`).

- `GET /api/health` → `200`, `X-Robots-Tag: noindex, nofollow`, `status: "ok"`, `appVersion: "1.2.0"`, `protocolVersion: 1`, `appEnv: "preview"`, `dbConnected: true`, `authConfigured: false`.
- `GET /api/auth/session` → `200`, `Cache-Control: no-store, no-cache, must-revalidate, private`, `Vary: Cookie`, `Access-Control-Allow-Origin` absent (`null`), `X-Robots-Tag: noindex, nofollow`, `authenticated: false`, `authConfigured: false`, `user: null`.
- Desktop `1280×800`:
  - `/` → `200`, `X-Robots-Tag: noindex, nofollow`, `scrollWidth = 1280` (`0px` overflow).
  - `/settings` → `#account-sync` and `#account-privacy` visible; Google sign-in button disabled (`disabled = true`); honest notice displayed (*"Đăng nhập Google hiện chưa được bật trên môi trường này. Bạn vẫn có thể sao lưu và khôi phục thủ công bằng tệp JSON bên dưới."*). `scrollWidth = 1280` (`0px` overflow).
  - `/subject/it3190/practice` → `14` rendered `.katex` nodes, `0` `.katex-error`, `scrollWidth = 1280` (`0px` overflow).
  - `/subject/it3190/exams/it3190-exam-20211-final` → `h1` `"Đề thi cuối kỳ IT3190 — Học kỳ 20211 (Moodle, Q2–Q45)"`; opening `PDF gốc` served `it3190-mat-015` (`APPROVED_PUBLIC`) with HTTP `200`, `Content-Type: application/pdf`, `Content-Length: 1762212`, `X-Robots-Tag: noindex, nofollow`. `scrollWidth = 1280` (`0px` overflow).
- Mobile `390×844`:
  - `/` → `AccountMenu` popover bounding box `x=8, y=88, width=312, right=320` (clamped cleanly within `390px`), `scrollWidth = 390` (`0px` overflow).
  - `/subject/it3190/practice` → `scrollWidth = 390` (`0px` overflow).
- Aggregate runtime issues across all live preview checks: **`0` console errors, `0` page errors, `0` HTTP `>= 400` responses, `0` failed network requests**.

---

## 7. Key Commands Executed

```bash
# Phase 1 backend integration tests (39/39 pass post #18; 58/58 across all 4 files per #27)
npx vitest run tests/integration/worker-auth.test.ts tests/integration/worker-sync.test.ts
npx eslint tests/integration/

# Phase 2 Cloud Sync E2E & 13 screenshots (8/8 pass, 11.0s against final rebuilt dist/)
npx eslint tests/e2e/helpers-sync-server.ts tests/e2e/cloud-sync.spec.ts
npx playwright test tests/e2e/cloud-sync.spec.ts --project=desktop-chromium --workers=1 --reporter=list

# v1.1.0 regression suites run via real local Worker server (PW_PORT from helpers-sync-server.ts)
npx playwright test tests/e2e/critical-flows.spec.ts tests/e2e/regressions.spec.ts tests/e2e/v11-ux-redesign.spec.ts tests/e2e/v11-release-qualification.spec.ts --workers=1 --reporter=list
npx eslint tests/e2e/v11-ux-redesign.spec.ts
npx playwright test tests/e2e/v11-ux-redesign.spec.ts --workers=1 --reporter=list
```
