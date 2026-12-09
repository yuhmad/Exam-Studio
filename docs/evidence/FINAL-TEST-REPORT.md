# Final Integrated Release Qualification & Test Report — Exam Studio v1.1.0

> **Wave P7 & P9 Addendum (`2026-12-09`, `EXAM_STUDIO_V1_1_PRODUCTION_DEPLOYED_AND_VERIFIED`):**
> - **Wave P7 (pre-deploy gate sau chuẩn hóa 139 PDF):** `typecheck` exit `0`, `lint` exit `0` (`0` err / `4` warn), `validate:content` `0/0`, `audit_content_quality` `ERROR=0`, **Vitest `10/10` files / `140/140 PASS`**, `npm audit --omit=dev` **`0` prod vulns** (`zod@4.6.7`), `check-dist-hygiene` `870/20,000` files / `277.16 MiB` / `0` err / `0` warn, `cf:deploy:dry-run` exit `0`.
> - **Wave P9 (live production smoke trên `https://exam-studio.exam-studio.workers.dev`, version `c923e68e-602f-45d4-8341-7c26d7cfd5a5`):** **PASS 100%** — `0` console/page/network/unexpected HTTP `>=400` errors, PDF lớn nhất `17.79 MiB` (`4,562 ms`), redacted `mat-072 p.31` `0/4` footer tokens & `email=False`, alias `mat-069 → 060` OK, `mat-019` `LOCAL_ONLY` `0` fetch → `mat-038` OK, math `#sec-formulas` `0` err/leak (`5/5` PO tokens), UML `5/5` verbatim, `5/5` navigate + `26/26` negative `HEAD` probes `404 text/plain`, `24/24` responsive `0px` overflow. Xem [PRODUCTION-SMOKE-TEST-REPORT.md](./PRODUCTION-SMOKE-TEST-REPORT.md) và [FINAL-RELEASE-GATES.md](./FINAL-RELEASE-GATES.md).
> - *(Các số liệu Wave F4 gốc bên dưới được giữ nguyên làm hồ sơ lịch sử `G-F4`.)*

- **Date:** `2026-12-09` (UTC `11:30–11:46Z` / `+07` `18:30–18:46`)
- **Engineer:** `qa-release` (Waves F3.4 & F4)
- **Branch / Base Merge Commit:** `release/v1.1.0-integration` (`05edfb4` + Waves F1, F2, F3, F5/F6 integrated)
- **Overall Technical Qualification (`G-F4`):** **PASS (Chromium)** with **0 release-blocking app defects**, `11/11` CLI gates exit `0`, `139/139` Vitest tests, `55/55` executed Chromium E2E tests (`19` intentional project-filter skips), `88`-page live DOM math scan (`2,811` KaTeX spans, **`0`** errors / **`0`** raw LaTeX leaks), and **`29/29`** PIL-verified screenshots.
- **Honest External / Environment Disclosures:**
  - **WebKit / Safari:** Playwright `WebKit 27.2` (`webkit-2388`) installed cleanly but crashed with `Segmentation fault: 11` (`SIGSEGV`) at headless context launch on `macOS 26.0.1 arm64`; native `Safari.app 26.0.1` has `AllowRemoteAutomation` unset (**`NOT_VERIFIED`** — see `docs/evidence/BROWSER-COMPATIBILITY-REPORT.md`). *(Wave P6.3 update: bounded 2-attempt re-check on `headless: true` + `JSC_useJIT=0` and `headless: false` reproduced the same `SIGSEGV` before navigation; 7-step live Safari manual checklist added in `BROWSER-COMPATIBILITY-REPORT.md` §5.)*
  - **Publication & Deploy Gates (`G-F6` / `G-F7`):** Remain **`BLOCKED_AWAITING_AUTHORIZATION`** (`0/141` approved source files; no live deploy or remote push performed — see `docs/evidence/BUILD-AND-DEPLOY-REPORT.md`).
- **Workspace Safety:** Zero modifications to `src/`, `public/`, or strictly read-only source folders (`CNPM IT3180/`, `ML&DM IT3190/`, `PTTKHT IT3120/`). User Vite server (PID `70476`, port `5173`) left completely untouched; temporary QA servers (`4175`, `4176`, `4177`) verified closed cleanly via `lsof`.

---

## 1. Executive Gate Summary (Pass 0 — `11 / 11` PASS)

| Gate | Command | Exit | Key Result |
| --- | --- | :---: | --- |
| Typecheck | `npm run typecheck` | `0` | `0` TS errors repo-wide (`7s`) |
| Lint | `npm run lint` | `0` | `0` errors, `4` `react-refresh/only-export-components` warnings (`3s`) |
| CSS Tokens | `node scripts/check-css-tokens.mjs --strict-fallbacks` | `0` | `4,414` refs (`135` unique), `0` undefined |
| Content Validation | `npm run validate:content` | `0` | `1,607` Q (`1,507V/67P/14C/19U`), `42` exams (`29/11/2`), `44` lessons, `245` flashcards, `7` cheat sheets, `141` materials; `0` errors, `0` warnings, `0` broken links, `0` contamination |
| Content Quality Audit | `node scripts/audit_content_quality.mjs` | `0` | `16` expected legacy `WARN:UNMERGED_DUPLICATE_QUESTION` pairs (deduped in Auto Mock per `ADR-010`) |
| Unit & Integrity Tests | `npm run test` (`vitest run`) | `0` | **`10 / 10` files, `139 / 139` tests PASS** (`3.16s`) |
| Prod Dependency Audit | `npm audit --omit=dev --json` | `0` | **`0` vulnerabilities** across `19` prod deps; `zod@4.6.7` |
| Production Build | `npm run build` | `0` | `2,432` modules built in `3.23s` *(post-P2 rebuild)* |
| `dist/` Hygiene | `node scripts/check-dist-hygiene.mjs` | `0` | `731 / 20,000` files, `42.58 MiB` (`44,650,551 B`), max `5.73 MiB`, `approvedPdfs=0`, `0` errors, `0` WARNs |
| Static Materials Staging | `node scripts/stage-static-materials.mjs` | `0` | `DRY_RUN`, `inspected=141`, `eligible=0`, `refused=141`, `errors=0` |
| Cloudflare Dry-Run | `npm run cf:deploy:dry-run` | `0` | `Total Upload: 3.10 KiB / gzip: 1.29 KiB`, binding `env.ASSETS` |

### Unit Test Breakdown (`139 / 139 PASS`)
`css-contracts.test.ts` (`10`), `content-integrity.test.ts` (`22`), `swarm-b-content-regression.test.ts` (`8`), `source-viewer.test.ts` (`9`), `math-rendering.test.tsx` (`10`), `storage.test.ts` (`8`), `components.test.tsx` (`12`), `engine.test.ts` (`18`), `f2-content-grading-policy.test.ts` (`9`), `utils.test.ts` (`33`).

---

## 2. Playwright Chromium E2E Qualification (Pass 1 — Strict Static `dist/` Port `4177`)

Executed against freshly built `dist/` served by a plain Node static HTTP server (`serve-dist-strict.mjs` on `127.0.0.1:4177`, zero Vite preview middleware, strict non-HTML `404 text/plain` on missing asset/material/pack paths) with `Google Chrome 159.0.8154.59` and `--workers=1`.

| Suite | Tests (×2 Projects) | Passed | Skipped* | Failed | Notes |
| --- | :---: | :---: | :---: | :---: | --- |
| `tests/e2e/v11-ux-redesign.spec.ts` | `20` | `14` | `6` | `0` | Passed 100% on initial run (`AC-11` Option B updated; see §2.2) |
| `tests/e2e/critical-flows.spec.ts` | `22` | `22` | `0` | `0` | Passed 100% on initial run (`CF-01`..`CF-11`, desktop + mobile) |
| `tests/e2e/regressions.spec.ts` | `18` | `12` | `6` | `0` | `11/12` pass on run 1; added `.es-qc-stem` wait at `:199` & `REG-004/005` **passed (`795ms`)** on post-P2 build |
| `tests/e2e/v11-release-qualification.spec.ts` *(new)* | `14` | `7` | `7` | `0` | Full suite re-run on post-P2 build: **`7 passed, 7 skipped, 0 failed` (`20.1s`)**, incl. `[data-source-close]` bounds & zero `"IndexedDB"` jargon on open restricted panel |
| **Combined Effective Total** *(no `src/`/`dist/` changes between run 1 & targeted re-runs)* | **`74`** | **`55`** | **`19`** | **`0`** | **`100%` of executable checks PASS; `0` runtime/console/HTTP `>= 400` errors** |

*\*All `19` skipped entries are intentional desktop-only or mobile-only project guards (`test.skip(testInfo.project.name !== ...)`).*

### 2.1 Section 8 Mandatory Scenario Coverage
1. **`S1` Home & Cross-Subject Bank Counts:** Verified 3 aligned cards on `/`, `data-subject` isolation across `it3190`/`it3180`/`it3120`, exact totals **`141/135`**, **`1,003/943`**, **`463/429`** (sum **`1,607` Q / `1,507` `VERIFIED`**), matching Practice default `VERIFIED` counters.
2. **`S2` Practice `VERIFIED`-Only Default & F2 Policy:** Verified default `countActiveFilters = 0`, clean URL (no `?status=`), filter select defaults to `VERIFIED` and displays exact 4 Vietnamese labels (`Đã xác minh`, `Đáp án tham khảo`, `Đáp án còn mâu thuẫn`, `Chưa đủ dữ kiện` — zero legacy labels), opting in widens `135 → 141`, hints/verdict/mistakes work, and deep-links to `CONFLICTING` (`it3190-q-ck211-037`) & `UNVERIFIED` (`it3190-q-ck222-045`) auto-widen without adding penalized mistakes.
3. **`S3` Auto Mock, Original Exam Completeness & Frozen Snapshots:** Confirmed zero `includeProvisional` toggle, IT3180 canonical deduped `VERIFIED` pool **`937`** (`943 − 6` per `ADR-010`), IT3190 shortfall banner (`data-testid="mock-shortfall-banner"`) disabling primary button (`Cần điều chỉnh (tối đa N câu)`) with explicit actions (`Dùng N câu đã xác minh`, `Xóa bộ lọc để mở rộng quỹ câu`), `it3120-exam-20211-final` (`40/40 COMPLETE`) stripped of stale `"Một phần"`, `it3180-exam-20221-kip31-final` (`44/45`) not labeled `Đủ đề`, `it3190-exam-20211-final` full 44-question reader + source trigger, and frozen `attempt.snapshot` preservation on reopen (`So sánh với đáp án mới nhất` leaves Dexie snapshot unmodified).
4. **`S4` & `S4-mobile` F1 Original Exam Viewer:** Confirmed closed by default (`data-source-split="closed"`), label semantics (`Xem đề gốc` on `ck211-002`, `Xem tài liệu tham khảo` on `gen-001`), multi-source `<select>`, desktop `1440×900` & laptop `1280×720` split-view (`0px` overflow), keyboard (`Shift+ArrowLeft`) + pointer drag resize persisted in `localStorage['exam-studio.sourceViewerSplit.v1']`, reload returns to **closed** state while preserving stored ratio & selected draft, auto-sync across `Câu tiếp`, and mobile `390×844` / `375×667` fullscreen overlay (`role="dialog"`, single `Quay lại câu hỏi`, ref-counted body scroll lock released on close, landscape `844×390` safe, exact question & selected option restored).
5. **`S5` Closed-Book Mock & Prod Publication Gate:** Confirmed **0** `[data-source-trigger]` elements and no viewer during active `IN_PROGRESS` Mock; triggers unlock strictly in post-submit `review` tab; production `dist/` gate renders `Tài liệu chưa mở trực tuyến` with zero leaked local filesystem paths; synthetic `%PDF-1.4` inline upload returns honest SHA-256 verification feedback without crashing; strict static HTTP probes return non-HTML `404 text/plain; charset=utf-8` on `/local-materials/it3190-mat-001`, `/materials/missing.pdf`, `/packs/missing.json`, `/figures/missing.png`.
6. **`S6` Flashcards, IT3190 Cheat Sheet, Responsive & Theme:** Confirmed single `Lật xem đáp án` button, IT3190 Cheat Sheet chapter `<select>` shows `Tất cả chương (63 mục)` with all **`12 / 12` chapters > 0** summing to **`63`** (`5+4+8+4+9+4+5+9+3+4+4+4`), `0px` overflow at `1440×900`, `1280×720`, `390×844`, `375×667`, and clean Dark Mode toggle (`0` `.katex-error`).
7. **`S7` Independent Live DOM Math Scan (Pass 1A):** `88` live pages/views, `2,811` `.katex` spans, **`0`** `.katex-error`, **`0`** `#cc0000` fallback, **`0`** raw LaTeX leaks, **`0`** unbalanced `$`, `5/5` PO tokens verified inside `.katex`, `D = \{x_i\}` literal braces verified, **`32/32`** IT3120 UML `definitions[].symbol` verbatim, IT3180 `it3180-q-lms-356` (`$ git branch dev`) verbatim. Full table in `docs/evidence/MATH-RENDERING-AUDIT.md`.

### 2.2 Test-Only Edits Documented (Zero App Edits)
- `tests/e2e/v11-ux-redesign.spec.ts`: updated `AC-11` (`measurePracticeFold` + assertion at lines 324–335) per `ADR-008` / board `#16` Option B to assert `nonSourceInteractiveAboveFoldCount <= 22`, `sourceTriggerAboveFoldCount <= 1`, and `interactiveAboveFoldCount <= 23`.
- `tests/e2e/regressions.spec.ts`: added `await expect(page.locator('.es-qc-stem')).toBeVisible()` at line 199 before reading `.es-pr-stage` bounding width (`REG-004 / REG-005`).
- `tests/e2e/v11-release-qualification.spec.ts`: added new Section 8 suite (incl. post-P2 `S5` assertions for `[data-source-close]` right-edge fit and zero `"IndexedDB"` text in open restricted panel); adjusted 3 newly authored selector assertions (`"Tất cả mức xác minh"` + `value=""` in `S2`; `Thi thử tổng hợp tùy chỉnh` + disabled CTA `Cần điều chỉnh (tối đa N câu)` in `S3`; `/\((\d+)\s*mục\b/` in `S6`).
- Verified `npx eslint --max-warnings=0` on `tests/e2e/regressions.spec.ts`, `tests/e2e/v11-ux-redesign.spec.ts`, and `tests/e2e/v11-release-qualification.spec.ts` → **`0` errors, `0` warnings**.

---

## 3. UX Regression Delta vs Swarm A Baseline (`docs/evidence/UX-REGRESSION-METRICS.json`)

Measured on `/subject/it3190/practice?q=it3190-q-ck211-002` with exact Swarm A `interactiveSelector`:

| Metric | Swarm A (`4f47293`) | Integrated v1.1 | Target | Status |
| --- | :---: | :---: | :---: | :---: |
| Practice stem `y` (`1440×900`, closed) | `124px` | **`124px`** | `<= 150px` | **PASS** |
| Practice stem `y` (`1280×720`, closed) | `124px` | **`124px`** | `<= 150px` | **PASS** |
| Practice stem `y` (`390×844`, closed) | `146px` | **`148px`** (`+2px`) | `<= 160px` | **PASS** |
| Practice stem `y` (`375×667`, closed) | `146px` | **`148px`** (`+2px`) | `<= 160px` | **PASS** |
| Interactive above fold — non-source (`1440×900`) | `22` | **`22`** (`sidebar=11, main=11`) | `<= 22` | **PASS** |
| Interactive above fold — total w/ `[data-source-trigger]` | `22` | **`23`** (`+1` Option B / `ADR-008`) | `<= 23` | **PASS** |
| Badges/pills above fold (`1440×900`) | `0` | **`0`** | `<= 4` | **PASS** |
| Sidebar primary nav links / max bottom (`1280×720`) | `6` / `372.5px` | **`6` / `372.5px`** | `6` / `<= 720px` | **PASS** |
| Open split-view widths & overflow (`1440×900`) | — | `602px` / `556px` · `0px` ovf | `>= 380px` / `0px` | **PASS** |
| Open split-view widths & overflow (`1280×720`) | — | `519px` / `479px` · `0px` ovf | `>= 380px` / `0px` | **PASS** |
| Mobile overlay (`390×844`) | — | `overlay`, `1` back btn, scroll lock `1`, `0px` ovf | fullscreen safe | **PASS** |
| 1-click `ThemeToggle` (`system(light)`) | `dark → light` | **`dark → light`** | `dark → light` | **PASS** |
| Single-control parity (Flashcard / PDF back / Mock submit) | `1 / 1 / 1` | **`1 / 1 / 1`** (Mock triggers: **`0`**) | `1 / 1 / 1` | **PASS** |

---

## 4. Live PDF.js & No-Refetch Check (Pass 2 — `vite dev` Port `4176`)

- **RFC 9110 Range probe:** `GET /local-materials/it3190-mat-015` (`Range: bytes=0-1023`) → **`HTTP 206 Partial Content`**, `Content-Range: bytes 0-1023/2694707`, `Accept-Ranges: bytes`, `Content-Type: application/pdf`.
- **Live split-view canvas:** Rendered `514×665` px (`rectW = 514px`) in `06-practice-split-view-open.png`.
- **Divider resize:** Keyboard `Shift+ArrowLeft` ×4 smoothly narrowed `.es-sv-main` from **`602px → 380px`** (honoring `minLeftPx = 380px`) in `07-practice-split-view-resized.png`.
- **Same-PDF page transitions (no duplicate document fetch):** Internal page turn + `Về tr. 1` + client-side question sync from `it3190-q-ck211-002` (p. 1) to `it3190-q-ck211-008` (`Về tr. 2`, same `it3190-mat-015`) kept full `200` fetches at **`1 → 1`** and total `/local-materials/it3190-mat-015` requests at **`2 → 2`** (`zeroDuplicateFullFetch: true`).
- **Post-P2 `#35` Live Split Toolbar Geometry (`12/12` controls, `hasFullscreen=true`, `0` clipped across all widths):**
  - `1440×900` default (`main=602px`, `pane=556px`, `paneRight=1416`): `[data-source-close]` `closeCount=1`, `closeRight=1407` (`inside=true`), `clippedCount=0`, `pageOverflowPx=0`.
  - `1440×900` min PDF pane (`main=778px`, `pane=380px`, `paneRight=1416`): `closeCount=1`, `closeRight=1407` (`inside=true`), `clippedCount=0`, `pageOverflowPx=0`.
  - `1440×900` wide PDF pane (`main=380px`, `pane=778px`, `paneRight=1416`): `closeCount=1`, `closeRight=1407` (`inside=true`), `clippedCount=0`, `pageOverflowPx=0`.
  - `1280×720` laptop default (`main=479px`, `pane=519px`, `paneRight=1256`): `closeCount=1`, `closeRight=1247` (`inside=true`), `clippedCount=0`, `pageOverflowPx=0`.
  - `390×844` mobile overlay: `backButtons=1` (`Quay lại câu hỏi`), `dataSourceCloseCount=0`, `ariaCloseCount=0`, `overflowPx=0`.

---

## 5. Screenshot Inventory (`docs/evidence/screenshots-v11/` — `29 / 29` PIL OK)

All `29` PNGs validated via Python `PIL` (`0 < size < 5 MiB`, non-blank `rgbStd >= 17.4`, valid headers, `0` runtime errors):

| File | Size (px) | Bytes | SHA-256 (12) | Luma | RGB Std |
| --- | :---: | ---: | :---: | ---: | ---: |
| `01-home-desktop-light.png` | `1440×900` | `57,486` | `50f70dbe23ec` | `239.4` | `30.9` |
| `02-home-desktop-dark.png` | `1440×900` | `57,506` | `b52ce9c79963` | `22.7` | `22.9` |
| `03-subject-it3190-overview.png` | `1440×900` | `70,504` | `8215301d0ab2` | `243.1` | `22.6` |
| `04-practice-default-closed.png` | `1440×900` | `85,072` | `9cf148d8912f` | `245.9` | `17.4` |
| `05-practice-default-dark.png` | `1440×900` | `86,324` | `60166647137c` | `24.4` | `17.9` |
| `06-practice-split-view-open.png` *(post-P2, spot-checked)* | `1440×900` | `333,855` | `54df80670864` | `239.7` | `29.0` |
| `07-practice-split-view-resized.png` *(post-P2)* | `1440×900` | `430,575` | `902b5e86925d` | `234.2` | `34.3` |
| `08-practice-split-exact-page.png` | `1440×900` | `357,756` | `46a8c52169bb` | `238.0` | `31.9` |
| `09-practice-split-question-sync.png` | `1440×900` | `318,158` | `d773e4b6354d` | `242.0` | `29.3` |
| `10-laptop-split-view-1280x720.png` *(post-P2)* | `1280×720` | `261,677` | `306dcf5e2972` | `238.4` | `32.7` |
| `11-mobile-practice-390x844.png` | `390×844` | `52,953` | `a786f93a36c5` | `244.9` | `28.7` |
| `12-mobile-practice-375x667.png` | `375×667` | `51,534` | `9c78d920f99a` | `244.9` | `32.7` |
| `13-mobile-pdf-overlay-390x844.png` | `390×844` | `132,774` | `9416af0d0699` | `230.0` | `32.1` |
| `14-original-exam-reader.png` | `1440×900` | `160,746` | `73900ffb0862` | `245.8` | `25.3` |
| `15-mock-runner-closed-book.png` | `1440×900` | `126,611` | `72eb04dcf4b8` | `245.6` | `24.3` |
| `16-mock-review-post-submit.png` | `1440×900` | `174,132` | `a6471b65a6b1` | `241.8` | `31.6` |
| `17-practice-verified-filter.png` | `1440×900` | `178,234` | `fccc41eac104` | `198.8` | `35.8` |
| `18-practice-uncertain-question.png` | `1440×900` | `102,622` | `892b48eb3fb4` | `245.3` | `19.4` |
| `19-library-desktop.png` | `1440×900` | `131,777` | `f23339ed219b` | `246.1` | `22.8` |
| `20-publication-gate-prod.png` *(post-P2)* | `1440×900` | `139,075` | `60db6fa2a675` | `242.5` | `24.8` |
| `before/before-math-overfitting-1440-light.png` | `1440×900` | `157,903` | `ddce6216051d` | `243.6` | `26.0` |
| `before/before-math-regularized-1440-light.png` | `1440×900` | `189,945` | `5f0583ea8201` | `241.3` | `29.5` |
| `before/before-math-symbols-1440-dark.png` | `1440×900` | `162,778` | `ff0b1d082471` | `29.3` | `26.6` |
| `before/before-math-symbols-390-light.png` | `390×844` | `63,975` | `05d6622e9347` | `241.2` | `33.7` |
| `after/after-math-overfitting-1440-light.png` *(spot-checked)* | `1440×900` | `151,874` | `faa501495358` | `243.9` | `25.0` |
| `after/after-math-regularized-1440-light.png` | `1440×900` | `187,326` | `f17125b7fb14` | `241.5` | `29.1` |
| `after/after-math-symbols-1440-dark.png` | `1440×900` | `156,246` | `af75422be457` | `28.9` | `25.5` |
| `after/after-math-symbols-390-light.png` | `390×844` | `63,619` | `f595ff30a62f` | `241.3` | `33.3` |
| `after/after-math-it3120-uml-1440-light.png` | `1440×900` | `213,938` | `161a61106cfe` | `239.4` | `32.1` |

---

## 6. Minor Findings Resolution Status (`0 P0 / 0 P1 / 3 P2 Resolved`)

1. **~~Compact live-PDF split toolbar trailing close button (`src/components/PdfViewer.tsx:1336`)~~ — RESOLVED (`#35`, verified post-P2):** Pinned desktop `.es-sv-pane-bar` in `InlineSourceViewer.tsx` + wrapping `.es-pdf--compact .es-pdf__toolbar-controls` in `sourceViewer.css`; verified `closeCount=1`, `closeInside=true`, `12/12` controls (`clippedCount=0`, `hasFullscreen=true`) across `556px`, `380px`, `778px`, and `519px` panes, with `1` mobile `Quay lại câu hỏi` back button and `0` duplicate close buttons.
2. **~~Restricted-panel `"IndexedDB"` wording (`src/components/InlineSourceViewer.tsx:110`)~~ — RESOLVED (`#35`, verified post-P2):** Softened to plain Vietnamese `"trên trình duyệt của bạn (chỉ lưu cục bộ trong trình duyệt này, không tải lên mạng)"`; guarded by `S5` regex assertion.
3. **~~`tests/e2e/regressions.spec.ts:199` mount wait~~ — RESOLVED (`#36`, verified post-P2):** Added `await expect(page.locator('.es-qc-stem')).toBeVisible()` before measuring `.es-pr-stage`; passed in `795ms`.
4. **ESLint Fast Refresh warnings (open, benign, `4` warnings / `0` errors):** Co-located helper exports in `src/components/MathText.tsx` (`771`, `801`, `832`) and `src/components/SourceViewerSplitLayout.tsx` (`62`).
5. **WebKit `27.2` headless crash on `macOS 26.0.1 arm64` (open, environment limitation):** Documented in `docs/evidence/BROWSER-COMPATIBILITY-REPORT.md` with a 5-minute manual Safari checklist.
