# Production Release Summary — Exam Studio v1.2.0 (Cloud Sync Edition)

- **Status:** `EXAM_STUDIO_V1_2_PARTIAL_WITH_DOCUMENTED_BLOCKERS`
  *(Live deployed to production and passing 100% of automated technical, security, legal-route, and live synthetic probes; awaiting final Product Owner interactive sign-in, OAuth Consent Screen publishing/branding confirmation, and physical mobile sync check before merging `main`, tagging `v1.2.0`, and pushing to GitHub.)*
- **Release Date:** `2026-12-09`
- **Production URL:** https://exam-studio.exam-studio.workers.dev
- **Active Worker / Version ID:** `exam-studio` / `5b3da42c-1053-4ae9-9798-91326261f137`
- **Production D1 Database:** `exam-studio-sync-db` (`586430f9-fa3a-49a6-b1cc-8c5d0916e0b5`, region `APAC`, clean isolated DB)
- **Rollback Baseline Preserved:** `v1.1.0` (`main` `d162be605ee2da094d39ca589c7f7278fdc03287`, Cloudflare deployment versions `c923e68e-602f-45d4-8341-7c26d7cfd5a5` and `1bdf9921-18c4-45b7-ac7f-93d2d4ad2585`)
- **Branch / Commit:** `feature/cloud-sync` (exact SHA recorded in `FINAL-COMMIT-SHA.txt`)
- **Monthly Operating Cost:** `$0/month` (Cloudflare Workers + D1 Free Tier; zero paid services activated)

## 1. What Shipped in v1.2.0

1. **Optional Google OAuth 2.0 / OIDC Sign-In (`openid email profile`):** Implemented on Cloudflare Workers with `oauth4webapi@3.8.9` and `jose@6.3.1` (`RS256`, PKCE `S256`, Login-CSRF cookie binding, single-use atomic `oauth_states` consumption, RFC 9207 `iss` validation, Workers-safe JWKS cache, opaque SHA-256 session cookies `HttpOnly; Secure; SameSite=Lax`, 14d absolute / 7d idle TTL, zero stored Google access/refresh tokens).
2. **Offline-First Cross-Device Cloud Sync:** Additive Dexie `v1 → v2` migration preserving `exam_studio_v1` for guests; physical per-account IndexedDB isolation (`exam_studio_acct_<sha256_24(userId)>`); persistent outbox middleware with semantic no-op suppression; incremental HLC/server-revision batch push/pull; deterministic per-entity conflict policies (immutable frozen closed mock snapshots, `SyncConflictModal` for divergent unsynced drafts, SM-2 replay for flashcards, 180-day tombstones); exponential backoff with jitter (`60s → 15m` on quota exhaustion, preserving offline study continuity).
3. **Non-Destructive Guest → Account Migration & Safe Logout:** Summary confirmation modal prior to merge, automatic local `BackupPayloadV1` pre-migration snapshot, idempotent resumable upload, and Logout guard when pending outbox items exist.
4. **Public Legal & Privacy Pages for Google OAuth Branding:**
   - `/privacy` (`src/pages/PrivacyPage.tsx`) — Vietnamese Privacy Policy detailing minimal OAuth scopes, Google API Services User Data Policy (Limited Use), complete cloud vs local-only inventory, subprocessors (Google LLC, Cloudflare Inc. `APAC`), retention windows (180d tombstones, 7d idempotency ledger, 24h rate-limit counters, 10m OAuth state, 14d/7d sessions), export, safe logout, permanent account deletion (`DELETE_MY_CLOUD_DATA`), and support link (`https://github.com/yuhmad/Exam-Studio/issues`).
   - `/terms` (`src/pages/TermsPage.tsx`) — Vietnamese Terms of Use covering scope, Guest/Google account usage, 4-tier verification honesty (`VERIFIED`-only official mock auto-grade), local-only personal PDFs, acceptable use, Free Tier best-effort availability, and deletion/termination rights.
   - Quiet editorial footer links (`ov-home-footer`) visible on `/` in both Guest and signed-in modes, cross-linked from `/settings#account-privacy`, exposed in `index.html` `<noscript>`, and explicitly allowlisted (`PUBLIC_LEGAL_SPA_EXACT`) so `GET`/`HEAD` return `HTTP 200 text/html` across browsers (`navigate`), `curl`, and `Sec-Fetch-Mode: cors` crawlers.
5. **Quota Efficiency & Dependency Hygiene:** Wave R3 backend/client optimizations lowered D1 `rows_read` by `-72.7%` to `-96.3%` and prevented premature retry traffic while quota-limited. Upgraded `vitest` / `@vitest/ui` to `5.1.2`, resolving all 4 v1.1.0 dev-only GHSAs (`0` vulnerabilities in both `npm audit` and `npm audit --omit=dev`).

## 2. Non-Regression Summary

- Preserved **3 subjects** (`IT3190`, `IT3180`, `IT3120`), **1,607** unique questions (**1,507** `VERIFIED`, **1,185** preserved v1.0.0 IDs), **42** exams/quizzes, **44** lessons, **245** flashcards, **131** Cheat Sheet entries, **500** figures, and **139** verified `APPROVED_PUBLIC` PDFs (`PUBLICATION-MANIFEST.json` SHA-256 `247c442cf6211e9eb18e87f1fb18f792dab1bcacb606b5cd05c9751c295be895`; `0` `LOCAL_ONLY` PDFs published).
- Preserved Original Exam Viewer, global KaTeX rendering (`14` nodes, `0` errors on live production check), `VERIFIED`-only grading, frozen historical mock snapshots, strict non-HTML asset `404`, Closed-book Mock, Guest mode, and Learning-first UX.

## 3. Free Tier Capacity Highlight

- First bottleneck: **`D1 rows written/day` (`100,000` writes/day; `7` writes per new mutation incl. index maintenance)**.
  - Intensive measured profile (`S8a`, 218 muts/day): **63 DAU** (`44` at 70%, `54` at 85%, `60` at 95%; 2× exam-week peak: `31` DAU).
  - Lighter measured profile (`S8b`, 153 muts/day): **90 DAU**.
  - Casual modeled profile (61 muts/day): **226 DAU**.
- Storage (`500 MB` max per D1 DB): ~`1,219` light / `332` typical / `116` heavy-semester stored accounts.
- See `FREE-TIER-CAPACITY-REPORT.md` and `QUOTA-MONITORING-GUIDE.md` for full breakdown and manual threshold monitoring (Free Tier sends owner email only at 100% D1 daily limit).

## 4. Google OAuth Brand Verification & Next Steps for Product Owner

See `OWNER-ACTION-REQUIRED.md` and `AUTHENTICATION-REPORT.md` §5.1 for concise step-by-step instructions:
1. Enter Homepage (`https://exam-studio.exam-studio.workers.dev`), Privacy Policy (`/privacy`), and Terms (`/terms`) in Google Cloud Console OAuth Branding. Because `workers.dev` is on the Public Suffix List (PSL), prefer publishing `External` → `In production` with strictly `openid email profile` and **no custom logo** first; if Google requires domain-ownership verification on `workers.dev`, either attach a Product-Owner-owned custom domain (verified via DNS TXT in Google Search Console) or remain in `Testing` mode (up to 100 Test users at `$0/month`).
2. Complete 1 interactive Google login/logout check on production (+ v1.1.0 Guest migration check if prior local data exists) and a brief two-way sync test between MacBook and a physical phone (iPhone Safari / Android Chrome).
3. Once confirmed, notify the release agent to fast-forward/merge `feature/cloud-sync` into `main`, tag `v1.2.0`, push to `yuhmad/Exam-Studio`, and update status to `EXAM_STUDIO_V1_2_PRODUCTION_DEPLOYED_AND_VERIFIED`.
