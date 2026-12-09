# Exam Studio v1.2.0 — Browser Compatibility Report

- **Date:** 2026-12-09
- **Host Environment:** `macOS 26.0.1` (Build `25A362`, Apple Silicon), Node `v24.22.3`, Playwright `@playwright/test@1.65.2`
- **Cloudflare Preview Account:** `S***@icloud.com's Account (...026e)`
- **Preview URL:** `https://exam-studio-sync-preview.exam-studio.workers.dev`

---

## 1. Compatibility Matrix

| Browser / Engine | Platform / Viewport | Version | Verification Method | Status | Notes |
| --- | --- | --- | --- | --- | --- |
| Google Chrome (Chromium engine) | macOS Desktop (`1280×800`, `1440×900`, `1280×720`) | `159.0.8154.59` | Full automated Playwright suite (`cloud-sync`, `critical-flows`, `regressions`, `v11-ux-redesign`, `v11-release-qualification`) + live preview read-only smoke | **PASS** | `0` console errors, `0` page errors, `0px` horizontal overflow; KaTeX (`14` nodes, `0` errors), IndexedDB v2, Dexie DBCore outbox, `BroadcastChannel`, `HttpOnly; SameSite=Lax` cookie sync, download export, and live `application/pdf` (`200`, `1,762,212 B`) all verified. |
| Chrome Mobile Emulation (Chromium) | Pixel 7 profile (`390×844`, `375×667`, touch enabled) | `159.0.8154.59` | Playwright `mobile-chromium` project + dedicated mobile context in `cloud-sync.spec.ts` + live preview read-only smoke | **PASS** | `AccountMenu` popover cleanly clamped (`x=8..320` on `390px` viewport), `0px` horizontal overflow across `/` and `/subject/it3190/practice`, touch targets & drawer scroll lock verified. |
| WebKit (Playwright headless) | macOS `26.0.1` (`25A362`, Apple Silicon) | `27.2` | Non-mutating launch & page probe (`webkit.launch({ timeout: 10000 })` → `newContext()` → `newPage()`) | **BLOCKED_IN_HEADLESS_WEBKIT_ENV** | `webkit.launch()` resolved with version `27.2`, but `browserContext.newPage()` terminated immediately with `Target page, context or browser has been closed`. **Not claimed as PASS.** |
| Safari (desktop) | macOS (native app) | N/A | Manual verification required post OAuth secret setup | **MANUAL_PENDING** | Cannot be automated reliably due to the headless WebKit `newPage()` crash on macOS `26.0.1`. Verify via `docs/v1.2/OWNER-ACTION-REQUIRED.md`. |
| Safari (mobile) | iOS / iPadOS (physical device) | N/A | Manual verification required post OAuth secret setup | **MANUAL_PENDING** | Requires physical iPhone/iPad testing for Google OAuth `SameSite=Lax` redirect cookie handling, ITP 7-day script-writable storage eviction awareness, and dynamic viewport height. |
| Microsoft Edge | Windows 10/11 | N/A | Not runnable on macOS host | **NOT_AVAILABLE_IN_MACOS_ENV** | Shares Chromium Blink/V8 engine; native Windows Edge check not executed in this environment. |
| Firefox (Gecko) | Desktop | N/A | Not installed / out of automated matrix | **NOT_RUN** | Optional post-preview check. |

---

## 2. Exact WebKit Probe Observation (`macOS 26.0.1`, Build `25A362`)

1. **Launch check (`webkit.launch({ timeout: 10000 })`):**
   - Returned cleanly: `WEBKIT_STATUS=LAUNCHED version=27.2`.
2. **Page creation check (`browserContext.newPage()`):**
   - Failed immediately: `WEBKIT_RENDER_FAILED= browserContext.newPage: Target page, context or browser has been closed`.
3. **Conclusion:** Automated Safari/WebKit qualification is blocked by the Playwright WebKit 27.2 WebContent/page spawn crash under macOS `26.0.1` (`25A362`). Real-browser verification on macOS Safari and iOS Safari remains mandatory before promoting preview to production GA (`Gate G-S8` in `docs/v1.2/OWNER-ACTION-REQUIRED.md`).

---

## 3. Web Platform API Compatibility Safeguards (Static Design Notes)

- **Cookies & ITP:** Same-origin architecture (`/api/*` served on the exact app origin with `HttpOnly; Secure; SameSite=Lax; Path=/` `__Host-es_session` cookies on HTTPS) avoids third-party cookie blocking in Safari/WebKit and Edge Tracking Prevention.
- **Web Crypto / `BroadcastChannel` / `navigator.locks`:** `src/storage/syncDevice.ts` provides a pure-JS FIPS 180-4 SHA-256 fallback alongside `crypto.subtle`; `src/storage/syncEngine.ts` handles cross-tab sync coordination via `BroadcastChannel` and lock guards cleanly within modern evergreen browser targets.
- **Responsive Clamping:** `AccountMenu` uses fixed portal positioning clamped inside the viewport width, verified on `390×844` (`x=8, y=88, width=312, right=320`).
- **Pre-Production Manual Checklist:** Follow the 7-step cross-device MacBook ↔ iPhone/Android checklist in `docs/v1.2/OWNER-ACTION-REQUIRED.md` once `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` are configured on the preview Worker.
