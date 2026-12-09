# Live Production Smoke Test Report — Exam Studio v1.1.0 (Wave P9)

- **Executed (UTC):** `2026-12-09T13:15–13:17Z` (`2026-12-09 20:15–20:17 +07`)
- **Live Production URL:** `https://exam-studio.exam-studio.workers.dev`
- **Cloudflare Deployment / Version ID:** `c923e68e-602f-45d4-8341-7c26d7cfd5a5` (Option B+ Free Tier — `139` approved/remediated PDFs, `868` served assets)
- **Browser Engine Tested:** Headless Chromium (`Google Chrome 159.0.8154.59`, Playwright `1.65.2`, `--workers=1`, `locale: vi-VN`)
- **Overall Wave P9 Verdict:** **`PASS`** (Chromium desktop & mobile emulation — **`0` console errors, `0` uncaught `pageerror`, `0` failed requests, `0` unexpected HTTP `>= 400`, `17 / 17` PIL-verified live screenshots, `24 / 24` responsive matrix cells at `0px` overflow**)
- **Safari / WebKit Reminder:** **NOT_RUN** on native Safari (`Safari.app 26.0.1` `AllowRemoteAutomation` unset; Playwright `WebKit 27.2` headless `SIGSEGV` on `macOS 26.0.1 arm64`). Do **not** extrapolate Chromium results as Safari PASS — execute the copy-paste 7-step manual owner checklist at [`docs/evidence/BROWSER-COMPATIBILITY-REPORT.md` §5](./BROWSER-COMPATIBILITY-REPORT.md#5-copy-paste-7-step-safari-manual-verification-checklist-live-cloudflare-url) against `https://exam-studio.exam-studio.workers.dev`.
- **Workspace & Privacy Hygiene:** Zero edits to `src/`, `public/`, `dist/`, or read-only course source dirs; local Vite PID `70476` untouched; zero credentials, tokens, `/Users/` paths, or real personal PII captured or printed.

---

## 1. §14.1 Core Application Flows

| Check | Live Verified Result | Status |
| --- | --- | :---: |
| Home `/` cold load | `3,059 ms`, `3` aligned subject cards, `0px` overflow | **PASS** |
| 1-click `ThemeToggle` | `dark -> light` cleanly (`data-theme` toggled) | **PASS** |
| Subject pack `it3190` | HTTP `200`, **`141`** total / **`135`** `VERIFIED`, `data-subject="it3190"` | **PASS** |
| Subject pack `it3180` | HTTP `200`, **`1,003`** total / **`943`** `VERIFIED`, `data-subject="it3180"` | **PASS** |
| Subject pack `it3120` | HTTP `200`, **`463`** total / **`429`** `VERIFIED`, `data-subject="it3120"` | **PASS** |
| Combined live bank | **`1,607`** unique Q / **`1,507`** `VERIFIED` (`93.8%`) | **PASS** |
| Practice default state | Topbar `Câu 1 / 135`, `Bộ lọc` (`countActiveFilters = 0`), source split panel `closed` | **PASS** |
| Practice study flow (`it3190-q-ck211-002`) | Hint opened (`hint1Visible: true`), bookmark saved, wrong answer verdict `"Chưa đúng — đáp án đúng là B."` | **PASS** |
| Reload & IndexedDB persistence | Selected option A (`aria-checked="true"`) & verdict persist after `page.reload()`; Mistake Notebook (`hasMistake: true`) & Bookmarks (`hasBookmark: true`) synced | **PASS** |
| Flashcards (`it3190`) | `1` `Lật xem đáp án` button, flipped OK, `9` `.katex`, `0` `.katex-error`, `0` raw leaks | **PASS** |
| Cheat Sheet (`it3190`) | `Tất cả chương (63 mục)`, `12 / 12` chapters `> 0`, sum **`63`**, `163` `.katex`, `0` `.katex-error`, `0` raw leaks | **PASS** |

---

## 2. §14.2 Original Exam Viewer & Live Cloudflare Option B+ PDFs

All served PDFs returned `HTTP/2 200 application/pdf` with `Cache-Control: public, max-age=31536000, immutable` (native Workers Static Assets full-body delivery, no `206` Range):

| Scenario / Route | Served Asset Path | Size (Bytes) | HTTP / `Content-Type` | Requests | Time → Canvas | Canvas (px) | Key Check | Status |
| --- | --- | ---: | :---: | :---: | ---: | :---: | --- | :---: |
| Small DOCX→PDF (`/subject/it3120/library/it3120-mat-013`, `1p`) | `/materials/it3120/it3120-mat-013-0821a29a.pdf` | `45,233` | `200 application/pdf` | `1` | `2,525 ms`* | `1166×1650` | Cold PDF.js worker load included; clean 1p `Be Vietnam Pro` derivative | **PASS** |
| Medium IT3190 split-view (`it3190-q-ck211-002`) | `/materials/it3190/it3190-mat-015-7d773726.pdf` | `1,762,212` | `200 application/pdf` | `1` | `1,780 ms` | `514×665` | Closed by default; `closeInside=true`, `clippedCount=0`, `page=1`, `Về tr. 1`, resize `602→380px`, zoom changed, search opened, jump-back OK; sync → `ck211-008` (`Về tr. 2`): **`1→1` fetch (`zeroRefetch: true`)**; close & reopen preserves selected draft (`true`/`true`) | **PASS** |
| **Largest PDF** (`/subject/it3180/library/it3180-mat-064`, `17.79 MiB`, `275p`) | `/materials/it3180/it3180-mat-064-47422620.pdf` | `18,659,256` | `200 application/pdf` | **`1`**† | **`4,562 ms`** | `1161×1643` | Native `200 OK` handled cleanly with **0 duplicate fetches**, 0 hangs, 0 retries; subsequently browser-cached `1y immutable` (visually spot-checked `p16`) | **PASS** |
| True-redacted `HOLD_PRIVACY` (`/subject/it3180/library/it3180-mat-072?page=31`, `61p`) | `/materials/it3180/it3180-mat-072-2c85ebdf.pdf` | `3,119,978` | `200 application/pdf` | `1` | `2,351 ms` | `907×680` | Opened directly to `pageInputValue="31"`; live downloaded PDF PyMuPDF check (`3,119,978 B`, `61p`, `231` chars on p.31): **`0/4`** raw footer tokens on `p.31`, **`0/4`** across `p.31–61`, **`email=False`**; slide canvas visually spot-checked clean in `p15` *(see P2 catalog `displayTitle` note in §6)* | **PASS** |
| IT3120 split-view (`it3120-q-ck242k3-001`) | `/materials/it3120/it3120-mat-026-ba690185.pdf` | `1,497,027` | `200 application/pdf` | `1` | `1,894 ms` | `514×665` | Serves Round-2b sanitized derivative cleanly | **PASS** |
| `DUPLICATE_ALIAS` (`/subject/it3180/library/it3180-mat-069`) | `/materials/it3180/it3180-mat-060-82021218.pdf` | `465,687` | `200 application/pdf` | `1` | `1,548 ms` | `1161×1643` | Seamlessly resolves & renders canonical `mat-060` (`resolvedToCanonicalMat060: true`) | **PASS** |
| `LOCAL_ONLY` replaced (`/subject/it3120/library/it3120-mat-019`) | *(none fetched)* | `0` | — | **`0`** | — | — | `fileInputs: 0`, `leakedLocal: false`, calm privacy notice + `Xem bản đề thi sạch thay thế` link | **PASS** |
| ↳ Replacement link (`→ /subject/it3120/library/it3120-mat-038`) | `/materials/it3120/it3120-mat-038-808a6f1c.pdf` | `75,873` | `200 application/pdf` | `1` | `1,298 ms` | `1166×1652` | Clean 2-page blank exam rendered immediately after click | **PASS** |
| Mobile `390×844` overlay (`it3190-q-ck211-002`) | `/materials/it3190/it3190-mat-015-7d773726.pdf` | `1,762,212` | `200 application/pdf` | `1` | cached/fast | `354×459` | `mode="overlay"`, `backButtons=1` (`Quay lại câu hỏi`), `dupCloseCount=0`, `overflowPx=0`, `draftRestored="true"` | **PASS** |
| Closed-book Mock (`it3190`) | — | — | — | — | — | — | `triggersDuringMock = 0` while `IN_PROGRESS`; `triggersPostSubmit = 39` unlocked on post-submit `review` tab | **PASS** |

*\*Includes one-time cold download & startup of the lazy `pdf.worker.min` bundle in the fresh browser context.*  
*†Raw capture slice during step `d` logged 2 entries total: `1` carry-over completion of `it3190-mat-015-7d773726.pdf` triggered by reopening the Practice viewer right before navigation, and exactly **`1`** `GET /materials/it3180/it3180-mat-064-47422620.pdf` (`200 OK`, `18,659,256 B`).*  
*Note on DOM selector details: the smoke script's `.textLayer, .es-pdf__text-layer` selector returned `0` chars in-DOM (different class hook in `PdfViewer`), so `it3180-mat-072-2c85ebdf.pdf` text safety was verified directly against the downloaded live `3,119,978 B` PDF binary using PyMuPDF (`p31_chars=231`, `p31_61_hits=0`, `p31_61_email=False`). Similarly, the fit-width button matcher `/Vừa chiều rộng/i` did not match the compact icon label (`fitClicked: false`), though the toolbar button itself rendered visibly without clipping (`clippedCount: 0`).*

---

## 3. §14.3 Live Math & Non-Math Rendering

| Surface / Route | `.katex` | `.katex-error` | `#cc0000` Fallback | Raw LaTeX Leaks | Special Verification | Status |
| --- | ---: | :---: | :---: | :---: | --- | :---: |
| `/subject/it3190/knowledge/it3190-les-01-ml-intro-overfitting` (`#sec-formulas`) | `16` | `0` | `0` | `0` | `5/5` PO tokens inside `.katex`: `\operatorname{error}_{\text{train}}`, `\operatorname{error}_{\text{test}}`, `\mathcal{L}_{\text{train}}(w)`, `\Omega(w)`, `\lambda \ge 0` | **PASS** |
| ↳ Full lesson `main` (Light & Dark + `390`/`375`) | `76` | `0` | `0` | `0` | `D = \{x_i\}` literal braces `true` (`"D={xi}"`); `0px` page overflow at `390×844` & `375×667` | **PASS** |
| `/subject/it3190/practice?q=it3190-q-ck211-018` (checked w/ explanation) | `63` | `0` | `0` | `0` | Patched `calculationSteps[]` clean | **PASS** |
| `/subject/it3190/cheatsheet` | `163` | `0` | `0` | `0` | All `12/12` chapter counts sum to `63` | **PASS** |
| `/subject/it3190/flashcards` (flipped) | `9` | `0` | `0` | `0` | Single flip button | **PASS** |
| `/subject/it3120/knowledge/it3120-les-07-class-relationships-ad` | — | `0` | — | — | **`5 / 5` UML `definitions[].symbol` preserved verbatim** (`0` wrapped in `.katex`) | **PASS** |

---

## 4. §14.4 Routing & §14.5 Negative Security / Publication Probes

### 4.1 SPA Routing & Missing-Asset `Sec-Fetch-Mode: navigate` (`5 / 5` Non-HTML `404`)
- Deep-link `/subject/it3180/exams/it3180-exam-20221-kip31-final` + hard `page.reload()`: **PASS** (`h1` rendered cleanly).
- Browser history `goBack()` → `/subject/it3180/exams/it3180-exam-20221-kip31-final`, `goForward()` → `/subject/it3120/cheatsheet`: **PASS**.
- All `5/5` direct `GET` (`Sec-Fetch-Mode: navigate`) probes returned **`404 text/plain; charset=utf-8`** (zero HTML fallback):
  - `/materials/nonexistent.pdf` · `/packs/nonexistent.json` · `/figures/nonexistent.png` · `/assets/nonexistent.js` · `/local-materials/it3190-mat-001`.

### 4.2 Unredacted Raw / Superseded / `LOCAL_ONLY` / Alias Negative `HEAD` Probes (`26 / 26` File Paths → `404`)

| Probe Category | Probed Path(s) | Status | `Content-Type` |
| --- | --- | :---: | --- |
| Raw original `HOLD_PRIVACY` `sha256[:8]` (`6`) | `it3190-mat-019-91993668.pdf`, `it3180-mat-066-c1603b2d.pdf`, `it3180-mat-072-2e986753.pdf`, `it3180-mat-078-5b3d1e4d.pdf`, `it3120-mat-001-44cf2248.pdf`, `it3120-mat-035-e5e54bb9.pdf` | **`404`** | `text/plain; charset=utf-8` |
| Raw `LOCAL_ONLY` `sha256[:8]` & bare (`2`) | `it3120-mat-019-66caabcb.pdf`, `it3120-mat-019.pdf` | **`404`** | `text/plain; charset=utf-8` |
| Raw `DUPLICATE_ALIAS` `sha256[:8]` & bare (`2`) | `it3180-mat-069-a71e4d29.pdf`, `it3180-mat-069.pdf` | **`404`** | `text/plain; charset=utf-8` |
| Bare unhashed `HOLD_PRIVACY` paths (`5`) | `it3190-mat-019.pdf`, `it3180-mat-066.pdf`, `it3180-mat-072.pdf`, `it3120-mat-001.pdf`, `it3120-mat-035.pdf` | **`404`** | `text/plain; charset=utf-8` |
| Superseded Round-1 / Round-2 derivatives (`4`) | `it3190-mat-019-10a439a9.pdf`, `it3180-mat-072-88b329d8.pdf`, `it3180-mat-078-d0389980.pdf`, `it3180-mat-078-b3772932.pdf` | **`404`** | `text/plain; charset=utf-8` |
| Raw filename / DOCX (`2`) | `/materials/it3120/NoiDungBaoCaoBTL.docx`, `/materials/it3180/<raw-encoded-basename-mat-072>` *(name redacted)* | **`404`** | `text/plain; charset=utf-8` |
| Git-ignored `.sanitized-materials/` (`2`) | `/.sanitized-materials/it3180-mat-072.pdf`, `/.sanitized-materials/remediation-index.json` | **`404`** | `text/plain; charset=utf-8` |
| Raw source folder `.pdf` probes (`3`) | `/CNPM%20IT3180/probe.pdf`, `/ML%26DM%20IT3190/probe.pdf`, `/PTTKHT%20IT3120/probe.pdf` | **`404`** | `text/plain; charset=utf-8` |
| Extensionless folder paths (`3`, SPA `NotFoundPage`) | `/CNPM%20IT3180/`, `/ML%26DM%20IT3190/`, `/PTTKHT%20IT3120/` | `200`* | `text/html` |

*\*Verified body byte-identical to `/` (`same_spa_shell = True`, `2,116 B`) — renders React `NotFoundPage`, zero directory listing or source files exposed (any asset with an extension underneath returns `404 text/plain; charset=utf-8`).*

- **Live HTML & JS bundle leak scan:** `/` `index.html` (`2,116 B`) + all `5/5` linked `/assets/*.js` scripts → **`0`** `/Users/` or `C:\Users` local paths, **`0`** secret token prefixes (`ghp_`, `AKIA`, `CF_API_TOKEN=`).
- **Runtime cleanliness:** **`0`** console errors, **`0`** uncaught `pageerror`, **`0`** failed requests (non-abort), **`0`** unexpected HTTP `>= 400`.

---

## 5. §14.6 Responsive Matrix (`24 / 24` Cells = `0px` Horizontal Overflow)

| Viewport | Home | Practice | PDF Viewer (`mat-013`) | Mock | Library | Math Lesson (`les-01`) |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| `1440×900` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` |
| `1280×720` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` |
| `390×844` (mobile) | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` |
| `375×667` (compact mobile) | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` |

---

## 6. Live Production Screenshots (`docs/evidence/screenshots-v11-prod/` — `17 / 17` PIL OK)

| # | Filename | Size (px) | Bytes | SHA-256 (12) | Luma | RGB Std | Status |
| ---: | --- | :---: | ---: | :---: | ---: | ---: | :---: |
| 1 | `p01-home-light.png` | `1440×900` | `57,486` | `50f70dbe23ec` | `239.4` | `30.9` | **PASS** |
| 2 | `p02-home-dark.png` | `1440×900` | `57,788` | `d846ad1efa1f` | `22.7` | `22.9` | **PASS** |
| 3 | `p03-overview-it3190.png` | `1440×900` | `70,504` | `8215301d0ab2` | `243.1` | `22.6` | **PASS** |
| 4 | `p04-overview-it3180.png` | `1440×900` | `68,775` | `5eab8662328a` | `243.2` | `22.6` | **PASS** |
| 5 | `p05-overview-it3120.png` | `1440×900` | `68,611` | `aaf33f88e4dc` | `243.3` | `21.5` | **PASS** |
| 6 | `p06-practice-default.png` | `1440×900` | `85,072` | `9cf148d8912f` | `245.9` | `17.4` | **PASS** |
| 7 | `p07-original-exam-viewer-live-pdf.png` | `1440×900` | `369,095` | `3c2c27e6ff8a` | `236.7` | `33.5` | **PASS** |
| 8 | `p08-split-view-resized.png` | `1440×900` | `449,291` | `c92a6156d1a9` | `232.1` | `36.5` | **PASS** |
| 9 | `p09-mobile-pdf-viewer-390x844.png` | `390×844` | `134,066` | `52e4d2a21e72` | `231.1` | `32.7` | **PASS** |
| 10 | `p10-library-materials.png` | `1440×900` | `131,777` | `f23339ed219b` | `246.1` | `22.8` | **PASS** |
| 11 | `p11-mock-runner-closed-book.png` | `1440×900` | `126,611` | `72eb04dcf4b8` | `245.6` | `24.3` | **PASS** |
| 12 | `p12-mock-review-post-submit.png` | `1440×900` | `174,132` | `20369768dc1f` | `241.8` | `31.6` | **PASS** |
| 13 | `p13-math-overfitting-prod.png` | `1440×900` | `151,874` | `faa501495358` | `243.9` | `25.0` | **PASS** |
| 14 | `p14-math-regularized-prod.png` | `1440×900` | `187,326` | `f17125b7fb14` | `241.5` | `29.1` | **PASS** |
| 15 | `p15-redacted-pdf-prod.png` *(spot-checked)* | `1440×900` | `101,820` | `f94ffc55e988` | `241.0` | `25.4` | **PASS** *(canvas 0 PII; see §7)* |
| 16 | `p16-prod-largest-pdf-17mb.png` *(spot-checked)* | `1440×900` | `154,543` | `e6e640fbc14f` | `248.7` | `23.9` | **PASS** (`1/275`, `17.79 MiB`) |
| 17 | `p17-math-dark-prod.png` | `1440×900` | `155,870` | `45d580097dee` | `28.9` | `25.5` | **PASS** |

---

## 7. Minor Non-Blocking Observation (Transparency)

1. **`it3180-mat-072` catalog `displayTitle` (observed in `p15-redacted-pdf-prod.png` viewer top bar):** The served PDF binary (`materials/it3180/it3180-mat-072-2c85ebdf.pdf`), its URL key, and the rendered slide canvas `p.31 / 61` contain **`0` personal names, emails, or PII**. However, `displayTitle` in catalog metadata (`public/packs/it3180/materials.json`) still displays an informal two-word Vietnamese given-name label (`Quiz cô [NAME] (Google Form/Quilgo + 30 câu slide Use Case)`). Flagged for Project Owner / `coordinator` discretion to optionally rename to neutral `"Quiz Use Case Diagram (Google Form/Quilgo + 30 câu slide)"` if desired prior to or after public GitHub push (no email/full name/MSSV/phone is present).
2. **Duplicate `x-content-type-options: nosniff` header** on `/materials/*` (previously noted in `CLOUDFLARE-DEPLOYMENT-REPORT.md`; benign and spec-compliant).
3. **Manual Safari spot-check pending** on live URL `https://exam-studio.exam-studio.workers.dev` (see [`BROWSER-COMPATIBILITY-REPORT.md` §5](./BROWSER-COMPATIBILITY-REPORT.md#5-copy-paste-7-step-safari-manual-verification-checklist-live-cloudflare-url)).
