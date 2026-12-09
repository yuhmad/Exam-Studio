# Browser & Viewport Compatibility Report — Exam Studio v1.1.0

- **Date:** `2026-12-09` (UTC `11:43–11:46Z`)
- **Branch / Base Commit:** `release/v1.1.0-integration` (`05edfb4` + Waves F1/F2/F3/F5/F6 working tree prior to final integration commit)
- **Host:** Apple M1 Pro (`arm64`, 10 CPU, 16 GiB RAM, `macOS 26.0.1` Build `25A362`)
- **Automation Harness:** `@playwright/test` `1.65.2` (`--workers=1`)

---

## 1. Engine Coverage Matrix (Strict Honesty — No Cross-Engine Inference)

| Engine / Browser | Binary / Version | Status | Scope Executed | Notes / Exact Limitation |
| --- | --- | :---: | --- | --- |
| **Chromium Desktop** | System `/Applications/Google Chrome.app` **`159.0.8154.59`** | **PASS** | Full E2E (`v11-ux-redesign`, `critical-flows`, `regressions`, `v11-release-qualification`), 88-page live DOM math scan, live PDF.js + HTTP `206` Range, Light & Dark screenshots | `0` console errors, `0` uncaught `pageerror`, `0` unexpected HTTP `>= 400`, `0px` horizontal overflow across `1440×900`, `1280×800`, `1280×720`, `1280×600`, `768×1024`. |
| **Chromium Mobile Emulation** | System `Google Chrome 159.0.8154.59` (`isMobile: true`, `hasTouch: true`, Pixel 7 profile) | **PASS** | Mobile project E2E (`CF-01..CF-11`, mobile regressions, mobile Practice fold, Flashcards, Mock runner, F1 fullscreen PDF overlay + landscape flip) + live PDF overlay capture | `0` console/page errors, `0px` horizontal overflow on `390×844`, `375×667`, and `844×390` landscape overlay. Emulates Chromium mobile, not physical iOS hardware. |
| **Playwright WebKit** | Downloaded `WebKit 27.2` (`playwright webkit v2388`, `/Users/huy/Library/Caches/ms-playwright/webkit-2388`, `319 MiB`) | **ENV_CRASH (`NOT_VERIFIED`)** | Installed cleanly (exit `0`, 13s); tested in Wave F4 (`headless`) and Wave P6.3 bounded re-check (Attempt 1: `headless` + `JSC_useJIT=0`; Attempt 2: `headless: false` headed) | `browserContext.newPage()` terminated with **`Segmentation fault: 11`** (`SIGSEGV`) inside `webkit-2388/pw_run.sh` in **all** modes (headless, headless w/ `JSC_useJIT=0`, and headed) on `macOS 26.0.1` (`25A362`) `arm64` before any URL was fetched. **Do NOT extrapolate Chromium results as WebKit PASS.** |
| **Native Safari (macOS)** | `/Applications/Safari.app` **`26.0.1`** + `/System/Cryptexes/App/System/Applications/Safari.app` + `safaridriver` | **NOT_RUN** | None (binary detected read-only) | `com.apple.Safari AllowRemoteAutomation` preference is unset; enabling requires interactive Safari Developer / administrator approval. Not bypassed. |
| **iOS Safari (Physical / Simulator)** | Not attached | **NOT_RUN** | None | Recommended brief manual owner spot-check before public launch (focus: `100dvh` overlay safe areas, `pdfjs-dist` canvas memory cap, touch scrolling inside overlay). |
| **Firefox** | System `/Applications/Firefox.app` **`161.0`** (no Playwright Firefox cache) | **NOT_RUN** | None | Outside mandatory Chromium + WebKit qualification set. |

---

## 2. Exact WebKit `27.2` Diagnostic Output

```text
browserContext.newPage: Target page, context or browser has been closed
<launching> /Users/huy/Library/Caches/ms-playwright/webkit-2388/pw_run.sh --inspector-pipe --headless --no-startup-window
<launched> pid=75473
[pid=75473][err] /Users/huy/Library/Caches/ms-playwright/webkit-2388/pw_run.sh: line 7: 75479 Segmentation fault: 11  DYLD_FRAMEWORK_PATH="$DYLIB_PATH" DYLD_LIBRARY_PATH="$DYLIB_PATH" "$PLAYWRIGHT" "$@"
```

- Download succeeded cleanly (`webkit-mac-26-arm64.zip`, `81.8 MiB`, `ffmpeg-mac-arm64.zip`, `1.4 MiB`, exit `0`).
- Because the crash occurred inside WebKit `27.2`'s native `Playwright.app` process before any application URL was requested, it is an environment/browser-build compatibility issue on `macOS 26.0.1 arm64`, not an Exam Studio JavaScript/DOM failure.
- **Owner manual verification checklist for Safari `26.0.1` / iOS Safari (5 minutes):**
  1. Open `/subject/it3190/knowledge/it3190-les-01-ml-intro-overfitting` — verify KaTeX symbol tables (`error_train`, `L_train(w)`, `λ ≥ 0`) render sharply with zero clipping in Light & Dark mode.
  2. Open `/subject/it3190/practice?q=it3190-q-ck211-002` — click `Xem đề gốc`, drag the vertical resize handle, confirm ratio updates smoothly and reload keeps the panel closed.
  3. On mobile Safari (`<= 959px`), open `Xem đề gốc`, confirm fullscreen `100dvh` overlay clears the notch/home bar and `Quay lại câu hỏi` restores scroll and the selected answer.
  4. Start an active IT3190 Mock attempt and confirm no source button appears until post-submit `Xem lại`.

---

## 3. Verified Viewport & Theme Matrix (Chromium `159.0.8154.59`)

| Viewport | Profile | Light Mode | Dark Mode | Max Horizontal Overflow | Key Assertions Verified |
| --- | --- | :---: | :---: | :---: | --- |
| `1440×900` | Desktop | **PASS** | **PASS** | `0px` | Home 3 cards above fold (0 sidebar), Practice stem `y = 124px`, `22` non-source / `23` total interactive (`+1` `[data-source-trigger]`), `0` badges, split-view `602px / 556px` + resize `602 → 380px`, live PDF.js `514×665`, Dark tokens `#101211 / #1A1E1C / #242A26 / #282F2B` |
| `1280×720` | Laptop | **PASS** | **PASS** *(via responsive/theme suite)* | `0px` | Home 3 cards above fold, 6 sidebar nav links fit at `maxBottom = 372.5px <= 720px`, Practice stem `y = 124px`, split-view `519px / 479px` |
| `1280×800` | Laptop (REG matrix) | **PASS** | — | `0px` | Covered by `regressions.spec.ts` responsive sweep |
| `1280×600` | Short desktop (`REG-007`) | **PASS** | — | `0px` | `.es-pr-actions` unsticks (`position: static`) |
| `768×1024` | Tablet (REG matrix) | **PASS** | — | `0px` | Touch targets `>= 40px`, layout intact |
| `390×844` | Mobile (`iPhone 14` width) | **PASS** | **PASS** *(via theme toggle + suite)* | `0px` | Practice stem `y = 148px <= 160px`, fullscreen PDF overlay (`bodyScrollLocks="1"`, single `Quay lại câu hỏi`, draft restored), Mock Runner hides `.es-bottom-nav`, IT3190 `les-01` `.table-scroll` `304/304px` |
| `844×390` | Mobile landscape overlay | **PASS** | — | `0px` | F1 overlay remains contained during portrait → landscape → portrait resize |
| `375×667` | Compact mobile (`iPhone SE`) | **PASS** | — | `0px` | Practice stem `y = 148px <= 160px`, F1 overlay + draft restore, Mock Runner single `Nộp bài` fits right edge, IT3190 `les-01` `.table-scroll` `289/289px` |
| Print (`@media print`) | Desktop `1440×900` | **PASS** | — | — | `REG-021`: Cheat Sheet hides `.es-sidebar.no-print` and unlocks `body` overflow |

---

## 4. Wave P6.3 Bounded Safari / WebKit Re-Check (`2026-12-09`, Max 2 Attempts)

Executed against a temporary static `dist/` HTTP server on dedicated port `127.0.0.1:4178` (stopped cleanly immediately after execution; `lsof -iTCP:4178 -sTCP:LISTEN` verified empty; user Vite PID `70476` untouched; host `macOS 26.0.1` Build `25A362` `arm64`, Node `v24.22.3`). Per Wave P6.3 policy, stopped strictly after **2 attempts** (no retry loop).

- **Attempt 1 — `headless: true`, `env.JSC_useJIT = '0'`:** `FAILED` (`SIGSEGV`, signal `11`) immediately in `browserContext.newPage()` before opening `http://127.0.0.1:4178` (rules out a JSC JIT-only headless crash).
  ```text
  LAUNCHED WebKit 27.2
  browserContext.newPage: Target page, context or browser has been closed
  <launching> /Users/huy/Library/Caches/ms-playwright/webkit-2388/pw_run.sh --inspector-pipe --headless --no-startup-window
  <launched> pid=80108
  [pid=80108][err] /Users/huy/Library/Caches/ms-playwright/webkit-2388/pw_run.sh: line 7: 80114 Segmentation fault: 11  DYLD_FRAMEWORK_PATH="$DYLIB_PATH" DYLD_LIBRARY_PATH="$DYLIB_PATH" "$PLAYWRIGHT" "$@"
  ```
- **Attempt 2 — `headless: false` (headed GUI launch):** `FAILED` (`SIGSEGV`, signal `11`) identically in `browserContext.newPage()` before opening any URL (rules out the `--headless` flag alone).
  ```text
  LAUNCHED WebKit 27.2
  browserContext.newPage: Target page, context or browser has been closed
  <launching> /Users/huy/Library/Caches/ms-playwright/webkit-2388/pw_run.sh --inspector-pipe --no-startup-window
  <launched> pid=80117
  [pid=80117][err] /Users/huy/Library/Caches/ms-playwright/webkit-2388/pw_run.sh: line 7: 80123 Segmentation fault: 11  DYLD_FRAMEWORK_PATH="$DYLIB_PATH" DYLD_LIBRARY_PATH="$DYLIB_PATH" "$PLAYWRIGHT" "$@"
  ```
- **Honest Final Verdict:** `Playwright WebKit 27.2` remains **`ENV_CRASH (NOT_VERIFIED)`**; native `Safari.app 26.0.1` (macOS) and `iOS Safari` remain **`NOT_RUN`**. **Do NOT mark Safari/WebKit PASS** until an owner completes the manual checklist below against the live deployment.

---

## 5. Copy-Paste 7-Step Safari Manual Verification Checklist (Live Cloudflare URL)

Replace `<LIVE_URL>` with the deployed Cloudflare Workers URL (e.g. `https://exam-studio.<subdomain>.workers.dev`) and run in **macOS Safari 26.0.1** (steps 1–6) and **iOS Safari** or Safari Responsive Design Mode at `390×844` (step 7):

```markdown
### Safari Manual Smoke Verification — Exam Studio v1.1.0
- URL: <LIVE_URL>
- Device / OS / Safari version: ______________________
- Date: 2026-__-__

- [ ] 1. **Home** (`<LIVE_URL>/`)
      - All 3 subject cards (IT3190, IT3180, IT3120) appear cleanly above the fold with no sidebar and 0px horizontal scroll.
      - Light / Dark theme toggle switches cleanly and persists after reload (`Cmd+R`).

- [ ] 2. **Practice** (`<LIVE_URL>/subject/it3190/practice?q=it3190-q-ck211-002`)
      - Question stem starts high above the fold (no banner/badge clutter; default filter is `Đã xác minh`).
      - Selecting an answer, checking it, and toggling Hint / Explanation / Dismissible panels work smoothly with no console errors.

- [ ] 3. **KaTeX IT3190 Symbol Tables** (`<LIVE_URL>/subject/it3190/knowledge/it3190-les-01-ml-intro-overfitting#sec-formulas`)
      - Both `Điều kiện quá khớp của giả thuyết h so với g` and `Nguyên lý điều chuẩn tổng quát (Regularized Objective)` render `error_train`, `error_test`, `L_train(w)`, `Ω(w)`, and `λ ≥ 0` via KaTeX (no raw `\operatorname`, `\mathcal`, or `\lambda`).
      - Definition `Học không giám sát` displays curly braces in `D = {x_i}` cleanly in Light & Dark mode.
      - Spot-check `<LIVE_URL>/subject/it3120/knowledge/it3120-les-01-system-sdlc-rup`: UML symbols (`<<stereotype>>`, `{nhãn = giá trị}`) remain crisp plain text.

- [ ] 4. **Original Exam Viewer PDF** (click `Xem đề gốc` from Practice & Original Exam)
      - Panel starts **closed** by default; clicking `Xem đề gốc` opens the desktop side-by-side split pane (`>= 960px`) with the pinned `×` close button fully visible inside the right edge.
      - Approved Option B+ PDF renders clearly on the PDF.js `<canvas>` (note: Cloudflare Workers Static Assets returns full `200 OK`, so verify a large PDF loads cleanly without freezing Safari).
      - Dragging the vertical divider resizes smoothly without clipping toolbar actions; switching questions syncs page without a white flash; closing via `×` or `Escape` preserves your selected answer.
      - Any `LOCAL_ONLY` / unpublished document shows a calm Vietnamese notice + `Chọn PDF trên máy` (no raw `/Users/...` path or personal PII).

- [ ] 5. **IndexedDB Reload Persistence**
      - Select an unanswered Practice option and click `Đánh dấu`, reload the page (`Cmd+R`), and confirm both the draft selection and bookmark persist.
      - (Optional) Import a small local PDF via `Học liệu` → reload (`Cmd+R`) → verify it remains viewable offline with zero upload request in Safari Web Inspector → Network.

- [ ] 6. **Mock Exam Closed-Book Lock** (`<LIVE_URL>/subject/it3190/mock`)
      - Start a timed mock exam (`Bắt đầu thi thử`) and confirm **no** `Xem đề gốc` / source link buttons appear while the attempt is in progress.
      - Submit the attempt and confirm the post-submit `Xem lại` tab restores source viewer buttons and displays the frozen scored breakdown.

- [ ] 7. **Mobile Safari / iOS Navigation & Overlay** (`390×844` or physical iPhone)
      - Bottom 5-tab navigation is visible, clears the iOS home indicator (`env(safe-area-inset-bottom)`), and pages have 0px horizontal overflow (long math/tables scroll locally inside `.math-scroll` / `.table-scroll`).
      - Tapping `Xem đề gốc` opens the fullscreen `100dvh` overlay without background body scroll; tapping `Quay lại câu hỏi` restores scroll position and keeps the selected answer.
      - Inside an active Mock attempt, the mobile bottom navigation is hidden and `Nộp bài` fits inside the right viewport edge.
```
