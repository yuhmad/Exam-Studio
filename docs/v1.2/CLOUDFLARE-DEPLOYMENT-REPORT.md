# Cloudflare Production Deployment Report — Exam Studio v1.2.0

- **Date:** `2026-12-09`
- **Account:** `S***@icloud.com's Account (...026e)` (Cloudflare Free Tier — `$0/month`, no paid add-ons activated)
- **Wrangler CLI:** `4.172.0`
- **Branch / Worktree:** `feature/cloud-sync` (`<worktree>`)
- **Production URL:** https://exam-studio.exam-studio.workers.dev
- **Production Worker:** `exam-studio` (`wrangler.jsonc`)
- **Active Production Version ID:** `5b3da42c-1053-4ae9-9798-91326261f137` (patch deploy with `PUBLIC_LEGAL_SPA_EXACT` allowlist in `worker/index.ts` and clean `<noscript>` nav in `index.html`)
- **Initial v1.2.0 Production Version ID:** `4bb035d7-ac82-4558-902a-36dd46cf07c0` (`2026-12-09T16:06:30.023Z`, uploaded 41 new/changed JS/CSS/HTML files, reused 827 unchanged assets)
- **Bundle Upload (active):** `981.02 KiB` (`gzip: 167.58 KiB`), Worker Startup Time: `42 ms` (`4bb035d7` was `980.72 KiB / gzip 167.51 KiB`, startup `40 ms`)

## 1. Bindings & Non-Secret Variables (`wrangler.jsonc`)

| Binding / Variable | Type | Value / Resource |
| --- | --- | --- |
| `DB` | D1 Database | `exam-studio-sync-db` (UUID `586430f9-fa3a-49a6-b1cc-8c5d0916e0b5`, region `APAC`) |
| `ASSETS` | Static Assets | `./dist` (`not_found_handling: "none"`) |
| `APP_ENV` | Plaintext var | `"production"` |
| `SESSION_TTL_DAYS` | Plaintext var | `"14"` |
| `SESSION_IDLE_DAYS` | Plaintext var | `"7"` |
| `TOMBSTONE_RETENTION_DAYS` | Plaintext var | `"180"` |
| `GOOGLE_CLIENT_ID` | Encrypted secret | `SET` (`secret_text`, confirmed via `wrangler secret list --name exam-studio`) |
| `GOOGLE_CLIENT_SECRET` | Encrypted secret | `SET` (`secret_text`, confirmed via `wrangler secret list --name exam-studio`) |

## 2. Production vs Preview Environment Isolation

| Environment | Worker | Origin | D1 Database (APAC) | Data Copied? |
| --- | --- | --- | --- | --- |
| **Production** | `exam-studio` | `https://exam-studio.exam-studio.workers.dev` | `exam-studio-sync-db` (`586430f9-fa3a-49a6-b1cc-8c5d0916e0b5`) | **No** (clean fresh DB; `0` rows after deploy & smoke) |
| **Preview** | `exam-studio-sync-preview` | `https://exam-studio-sync-preview.exam-studio.workers.dev` | `exam-studio-sync-preview-db` (`9f838e39-e361-4998-be92-dbe06b1febbe`) | Independent preview database |

- Migration `migrations/0001_init.sql` applied remotely to `exam-studio-sync-db` (`16 commands in 1.56 ms`, 8 tables + `d1_migrations` + 7 indexes).
- Preview Worker `exam-studio-sync-preview` (`697862ff-7e64-4ecb-a231-7c26d7cfd5a5`) uses `X-Robots-Tag: noindex, nofollow`. Production `dist/_headers` matches `public/_headers` byte-for-byte with **0** `X-Robots-Tag` headers.
- Preview and production use distinct origins and D1 databases. Progress created on Preview is never auto-copied to Production; users wishing to carry preview data can export JSON from Preview `/settings` and import locally before merging on Production.

## 3. Build Flags & 139 Approved PDFs Verification

- Build flags: `VITE_APP_ENV=production`, `VITE_ENABLE_LOCAL_MATERIALS=false`, `VITE_MATERIALS_BASE_URL="/"`
- `docs/content/PUBLICATION-MANIFEST.json` SHA-256: `247c442cf6211e9eb18e87f1fb18f792dab1bcacb606b5cd05c9751c295be895` (unchanged from v1.1.0 baseline).
- Staged from read-only `<main-repo>` using `.sanitized-materials/remediation-index.json` via `scripts/stage-static-materials.mjs --execute --confirm-rights`.
- `docs/evidence/PUBLIC-ASSET-MANIFEST.json` entries verified byte-identical to `HEAD` (excluding `generatedAt` timestamp; reverted clean).
- `node scripts/check-dist-hygiene.mjs --dir dist --allow-approved-materials`: **PASS** — `870/20000` files (`883` counted by Wrangler including metadata files), `277.4 MiB` total, largest file `17.79 MiB` (`materials/it3180/it3180-mat-064-47422620.pdf`), `approvedPdfs=139`, `0` `LOCAL_ONLY` PDFs.
- Bundle secret-leak scan (`dist/assets` + `dist/index.html`): `BUNDLE_LEAKS=0`.
- Active deploy asset upload: `1` modified file (`/index.html`), `867` already uploaded (`0.99 sec`).

## 4. Preserved Rollback Version Chain

| Timestamp (UTC) | Version ID | Source / Notes |
| --- | --- | --- |
| `2026-12-09` (active) | `5b3da42c-1053-4ae9-9798-91326261f137` | v1.2.0 Cloud Sync + `/privacy`, `/terms`, `PUBLIC_LEGAL_SPA_EXACT`, clean `<noscript>` |
| `2026-12-09T16:06:30.023Z` | `4bb035d7-ac82-4558-902a-36dd46cf07c0` | Initial v1.2.0 Cloud Sync deploy (same JS/CSS bundles) |
| `2026-12-09T15:49:44.666Z` | `1bdf9921-18c4-45b7-ac7f-93d2d4ad2585` | Pre-v1.2.0 v1.1.0 snapshot with both OAuth secrets attached |
| `2026-12-09T15:49:28.816Z` | `d72d9b04-592f-41f5-8892-b8fa40959c24` | Pre-v1.2.0 v1.1.0 snapshot after first secret write |
| v1.1.0 baseline (`d162be6`) | `c923e68e-602f-45d4-8341-7c26d7cfd5a5` | Original tagged `v1.1.0` deployment |

- Instant Worker rollback preserves `exam-studio-sync-db` without dropping tables or deleting synced user records (see `ROLLBACK-RUNBOOK.md`).
- Main repository `<main-repo>` remains untouched on `main` (`d162be605ee2da094d39ca589c7f7278fdc03287`, tag `v1.1.0`) pending final Product Owner interactive production verification.
