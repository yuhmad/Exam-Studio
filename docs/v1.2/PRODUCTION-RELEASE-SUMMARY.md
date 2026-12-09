# Production Release Summary — Exam Studio v1.2.0 (Cloud Sync Edition)

- **Status:** `EXAM_STUDIO_V1_2_PARTIAL_WITH_DOCUMENTED_BLOCKERS`
  *(Live deployed to production without requiring redeploy, Google OAuth switched to `In production`, Product Owner live Google Login + 29-record sync confirmed, merged into `main`, annotated tag `v1.2.0` & GitHub Release published. The strict `EXAM_STUDIO_V1_2_PRODUCTION_DEPLOYED_AND_VERIFIED` banner is withheld strictly until (1) a Google account **outside** the former `Test users` list is confirmed able to sign in and (2) two-way sync across a **second physical device** on production is confirmed.)*
- **Release Date:** `2026-12-09`
- **Production URL:** https://exam-studio.exam-studio.workers.dev
- **GitHub Release URL:** https://github.com/yuhmad/Exam-Studio/releases/tag/v1.2.0
- **Active Worker / Version ID:** `exam-studio` / `5b3da42c-1053-4ae9-9798-91326261f137` *(no redeploy performed during closure; matches release candidate verbatim)*
- **Production D1 Database:** `exam-studio-sync-db` (`586430f9-fa3a-49a6-b1cc-8c5d0916e0b5`, region `APAC`, isolated from Preview D1)
- **Live Production D1 Anonymous Aggregate Counts (`2026-12-09 23:17+07`, zero PII queried):** `users = 1`, `sessions = 1`, `devices = 1`, `active_records = 29`, `tombstones = 0`, `oauth_states = 0`, `idempotency_rows = 29`, `size_after = 188,416` bytes (`0.1702 ms`, `APAC` / `HKG`).
- **Release Tag & Merge Commit:** annotated tag `v1.2.0` on `main` (exact merged SHA recorded in `FINAL-COMMIT-SHA.txt`; preserves `origin/main` `README.md` masking commit `27ebd50b5dc37fe91f51372edfa0a04bc9141e25`, tag `v1.1.0` at `d162be605ee2da094d39ca589c7f7278fdc03287`, and all 4 prior `checkpoint-*` tags).
- **Rollback Baseline Preserved:** `v1.1.0` Worker deployment versions `c923e68e-602f-45d4-8341-7c26d7cfd5a5` and `1bdf9921-18c4-45b7-ac7f-93d2d4ad2585` (rollback never drops `exam-studio-sync-db` or synced user rows).
- **Google Branding Verification:** **`DEFERRED_BY_OWNER`** *(deferred due to `workers.dev` Public Suffix List ownership requirement; NOT claimed verified by Google; existing logo, favicon, and PWA icons retained untouched; no custom domain purchased).*
- **Monthly Operating Cost:** `$0/month` (Cloudflare Workers + D1 Free Tier; zero paid services activated).

## 1. Release Highlights

1. **Optional Google OAuth 2.0 / OIDC Sign-In (`openid email profile`):** Built with `oauth4webapi@3.8.9` and `jose@6.3.1` (`RS256`, PKCE `S256`, Login-CSRF cookie binding, single-use atomic `oauth_states` deletion, RFC 9207 `iss` check, Workers-safe JWKS JSON cache, opaque SHA-256 session cookies `HttpOnly; Secure; SameSite=Lax`, 14-day absolute / 7-day idle TTL, zero stored Google access/refresh tokens). Google OAuth is now **`In production`**, and `PREVIEW_ALLOWED_EMAILS` is ignored unconditionally when `APP_ENV === 'production'`.
2. **Offline-First Cross-Device Cloud Sync:** Additive Dexie `v1 → v2` migration preserving `exam_studio_v1` for guests; physical per-account IndexedDB isolation (`exam_studio_acct_<sha256_24(userId)>`); persistent atomic outbox middleware (`WeakSet` anti-echo, monotonic HLC, semantic no-op suppression); incremental server-revision batch push/pull; deterministic per-entity conflict policies (immutable frozen closed mock snapshots with deterministic `--conflict-<deviceShort8>` clone on double-offline divergence, `SyncConflictModal` for unsynced divergent drafts, deterministic SM-2 flashcard replay, 180-day tombstones + `410 CURSOR_EXPIRED` non-destructive forced merge-bootstrap).
3. **Non-Destructive Guest → Account Migration & Safe Logout:** Confirmation summary modal prior to merge, automatic local `BackupPayloadV1` pre-migration snapshot, idempotent resumable upload, and Logout guard when pending changes remain in the outbox.
4. **Public Legal & Privacy Pages (`/privacy`, `/terms`):** Vietnamese Privacy Policy (including Google API Services User Data Policy / Limited Use statement, full cloud vs local-only inventory, subprocessors Google LLC & Cloudflare Inc. `APAC`, retention schedules, JSON export, permanent account deletion confirming `DELETE_MY_CLOUD_DATA`, support channel `https://github.com/yuhmad/Exam-Studio/issues`) and Terms of Use, linked from Home footer `ov-home-footer` (visible logged out), `/settings#account-privacy`, and `index.html` `<noscript>`, explicitly returning `HTTP 200 text/html` across `navigate`, `curl`, and `Sec-Fetch-Mode: cors`.
5. **Cloudflare Free Tier Quota Protection & Dependency Security:** Backend SQLite query-plan tuning (`-72.7%` to `-96.3%` `rows_read`), client backoff enforcement with jitter (`60s → 15m` on `QUOTA_EXCEEDED`, honoring `Retry-After`, preserving offline study on quota exhaustion), full capacity report (`FREE-TIER-CAPACITY-REPORT.md`), and manual monitoring guide (`QUOTA-MONITORING-GUIDE.md`). Upgraded `vitest` and `@vitest/ui` to `5.1.2`, resolving all 4 v1.1.0 dev-only advisories (`0` vulnerabilities in both `npm audit` and `npm audit --omit=dev`).

## 2. Non-Regression Contract Preserved

- **3 subjects:** `IT3190`, `IT3180`, `IT3120` — zero UI redesign; logo, favicon, and PWA icons unchanged.
- **Content & assets:** `1,607` unique questions (`1,507` `VERIFIED`, `1,185` preserved v1.0.0 IDs), `42` exams/quizzes, `44` lessons, `245` flashcards, `131` Cheat Sheet entries, `500` figures, and `139` verified `APPROVED_PUBLIC` PDFs (`PUBLICATION-MANIFEST.json` SHA-256 `247c442cf6211e9eb18e87f1fb18f792dab1bcacb606b5cd05c9751c295be895`; `0` `LOCAL_ONLY` PDFs published).
- **Core features:** Original Exam Viewer, global KaTeX rendering, `VERIFIED`-only grading, frozen historical mock snapshots, strict non-HTML asset `404`, Closed-book Mock, and Guest mode.

## 3. Free Tier Capacity Highlight

- First bottleneck: **`D1 rows written/day` (`100,000` writes/day; `7` writes per new mutation incl. indexes)**: intensive `S8a` (218 muts/day) = **63 DAU** (`44` @ 70%, `54` @ 85%, `60` @ 95%; 2× exam peak = `31` DAU); lighter `S8b` (153 muts/day) = **90 DAU**; casual modeled (61 muts/day) = **226 DAU**.
- Storage (`500 MB` max per D1 DB): ~`1,219` light / `332` typical / `116` heavy-semester stored accounts.

## 4. Documented Limitations & Open Post-Launch Confirmations

1. **Google Branding Verification — `DEFERRED_BY_OWNER`:** Deferred because `workers.dev` is on the Public Suffix List (shared Cloudflare domain cannot complete Search Console domain-ownership verification). Application is **not** Google brand-verified; if verified branding or a custom OAuth consent screen logo is desired later, connect a custom domain owned by the Product Owner and verify via DNS TXT.
2. **Public Google Login (non-`Test users` verification) — `IN_PRODUCTION_PENDING_NON_TEST_USER_CHECK`:** Google OAuth is `In production` and backend allows all Google accounts in production mode, but live D1 currently reflects `users = 1` and a separate sign-in using an account outside the former `Test users` list has not yet been confirmed.
3. **Second Physical Device Sync on Production — `PENDING_SECOND_DEVICE_PROD_CHECK`:** Single-device live sign-in and 29-record sync push succeeded on production (`devices = 1, active_records = 29, idempotency_rows = 29`); automated multi-device tests (`27/27` integration, `8/8` Playwright) passed. Two-way sync across a second physical device (e.g., iPhone Safari / Android Chrome ↔ MacBook) on production remains pending Product Owner confirmation.
4. **Automated Browser Engine Coverage:** Desktop Chrome and emulated mobile Chrome (`159.0.8154.59`) passed. Headless Playwright WebKit `27.2` on `macOS 26.0.1` remains `BLOCKED_IN_HEADLESS_WEBKIT_ENV`; Edge/Windows remains `NOT_AVAILABLE_IN_MACOS_ENV`.
