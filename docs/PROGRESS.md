# PROGRESS — Exam Studio v1.1.0 (Integration)

- **Last Updated (UTC):** `2026-12-09T11:56:00Z` (`2026-12-09 18:56 +07`)
- **Active Branch:** `release/v1.1.0-integration` (base merge commit `05edfb4` = Swarm A `4f47293` + Swarm B `697030d`; v1.0.0 merge-base `498a842`; **no official `v1.1.0` tag created yet**)
- **Current Wave:** `wave-f4-release-closeout` *(Waves F0–F5 COMPLETE & PASS; P2 #1/#2/#3 re-verified green)*
- **Current Status:** **`EXAM_STUDIO_V1_1_PRODUCTION_READY_AWAITING_AUTHORIZATION`** *(Chưa deploy production — `productionUrl: null`, `liveDeployed: false`; `G-F6` & `G-F7` đang chờ ủy quyền chủ dự án)*
- **Next Executable Task:** Chờ chủ dự án phê duyệt `G-F6` (quyền công bố & quyền riêng tư) và `G-F7` (Cloudflare auth, Option B/B+/A, GitHub remote/visibility & tag `v1.1.0`)
- **Preservation Checkpoints (untouched):**
  - `checkpoint/v1.0.0-pre-ux-redesign` (`tag: checkpoint-v1.0.0-pre-ux-redesign`) → `498a842`
  - `main` / `checkpoint/v1.1-swarm-a-ux` (`tag: checkpoint-v1.1-swarm-a-ux`) → `4f47293`
  - `feature/content-completion` (worktree B) / `checkpoint/v1.1-swarm-b-content` (`tag: checkpoint-v1.1-swarm-b-content`) → `697030d`
  - Wave F0 merge commit on `release/v1.1.0-integration` → `05edfb4`

> Mọi số liệu dưới đây được trích trực tiếp từ artifact đã kiểm chứng trên disk (`docs/content/CONTENT-SUMMARY.json`, `docs/evidence/CONTENT-FINAL-SUMMARY.json`, `docs/swarm-b/SOURCE-COVERAGE-LEDGER-FINAL.json`, `docs/content/PUBLICATION-MANIFEST.json`) và báo cáo của từng wave. Không có số liệu ước đoán hoặc URL production giả lập.

---

## 1. Release Gates Overview

### 1.1 v1.1 Integration Gates (`G-F0`–`G-F7`)

| Gate | Description | Wave | Status | Verified Evidence |
| :---: | :--- | :---: | :---: | :--- |
| **G-F0** | Preflight & Safe Merge (Swarm A `4f47293` + Swarm B `697030d`) | Wave F0 | **`PASS`** | Merge `05edfb4` (**0 conflicts**, 0 code overrides), `1,185/1,185` v1.0.0 IDs preserved, `typecheck`/`validate:content`/`audit_content_quality`/`vitest` (111/111) exit `0` ([INTEGRATION-REPORT.md](./evidence/INTEGRATION-REPORT.md), [GIT-INTEGRATION-EVIDENCE.md](./evidence/GIT-INTEGRATION-EVIDENCE.md)) |
| **G-F1** | Inline Original Exam Viewer (split-view desktop + overlay mobile) | Wave F1 | **`PASS`** | Closed by default (`ADR-008`), live PDF.js reuse (`206` Range, `zeroDuplicateFullFetch: true`), `EXAM_LOCKED` on active Mock, `1,579` `Xem đề gốc` + `28` `Xem tài liệu tham khảo`, `source-viewer.test.ts` `9/9 PASS`; P2 #1 (pinned desktop `×` `[data-source-close]` + wrapping toolbar, `clippedCount=0` on `1440×900` & `1280×720`) & P2 #2 (removed learner-facing `"IndexedDB"` wording) re-verified green ([ORIGINAL-EXAM-VIEWER-REPORT.md](./evidence/ORIGINAL-EXAM-VIEWER-REPORT.md)) |
| **G-F2** | Strict Content & Grading Policy + Canonical Mock Dedupe + Cheat Sheet Chapter Stats | Wave F2 | **`PASS`** | 4 exact Vietnamese labels, Practice default `VERIFIED`, Auto Mock strict `VERIFIED`-only + 16-pair dedupe (`135 / 937 / 419 = 1,491`, `ADR-009`/`ADR-010`), frozen snapshots via `buildReportFromSnapshot()`, IT3190 cheat sheet `12/12` chapters `> 0` (`63` entries), `f2-content-grading-policy.test.ts` `9/9 PASS` ([CONTENT-GRADING-POLICY.md](./evidence/CONTENT-GRADING-POLICY.md)) |
| **G-F3** | Security (`zod@^4.6.7`), Global KaTeX Math Rendering & Learner Hygiene | Wave F3 | **`PASS`** | `npm audit --omit=dev` **`0` vulns** (`zod@4.6.7`, `ADR-011`; dev-only `vitest@5` deferred), `wrapMathSymbol()` w/ IT3120 UML guard (`ADR-012`), 9 pack shard display/math/prose patches (`0` Q/status/answer deltas), `validate-content.mjs` math+PII gates, `math-rendering.test.tsx` `10/10 PASS`, live DOM scan **`88` views / `2,811` `.katex` / `0` `.katex-error` / `0` raw leaks** / `32/32` IT3120 UML verbatim ([SECURITY-DEPENDENCY-REPORT.md](./evidence/SECURITY-DEPENDENCY-REPORT.md), [MATH-RENDERING-AUDIT.md](./evidence/MATH-RENDERING-AUDIT.md), [REMEDIATION-REPORT.md](./evidence/REMEDIATION-REPORT.md)) |
| **G-F4** | Full Release Qualification (CLI gates, Chromium E2E, DOM math scan, P2 re-verify, screenshots) | Wave F4 | **`PASS`** | Pass 0 CLI **`11/11 PASS`**, Vitest **`10/10` files / `139/139` tests**, Chrome `159.0.8154.59` **`55 passed / 0 failed / 19 skipped`**, P2 re-verify `7 passed / 7 skipped / 0 failed` + `REG-004/005` `1 passed` (P2 #3 `.es-qc-stem` mount wait), UX delta `124px` desktop / `148px` mobile / `22` non-source (`23` total, `ADR-008`) / `0` badges / `0px` overflow, `29/29` PNGs PIL OK. **Honesty note:** Playwright WebKit `27.2` = `ENV_CRASH / SIGSEGV` on `macOS 26.0.1 arm64`; native `Safari.app 26.0.1` = `NOT_RUN` (`AllowRemoteAutomation` disabled) — not claiming Safari/WebKit PASS ([FINAL-TEST-REPORT.md](./evidence/FINAL-TEST-REPORT.md), [BROWSER-COMPATIBILITY-REPORT.md](./evidence/BROWSER-COMPATIBILITY-REPORT.md), [UX-REGRESSION-METRICS.json](./evidence/UX-REGRESSION-METRICS.json)) |
| **G-F5** | Cloudflare Workers Static Assets + Explicit Non-HTML 404 Worker & Hygiene Scripts | Wave F5 | **`PASS`** | `npm run build` (`2,432` modules, `3.23s`), `check-dist-hygiene.mjs` (`731/20,000` files, `42.58 MiB` / `44,650,551 B`, max `5.73 MiB`, `approvedPdfs=0`, **`0` WARNs**), `stage-static-materials.mjs` (DRY_RUN `eligible=0`), `worker/index.ts` strict non-HTML `404` (`not_found_handling: "none"`, `ADR-013`, 11/11 fetch assertions PASS), `npm run cf:deploy:dry-run` exit `0` (`740` entries incl. `9` dirs, `3.10 KiB` / `1.29 KiB` gz, `env.ASSETS`) ([BUILD-AND-DEPLOY-REPORT.md](./evidence/BUILD-AND-DEPLOY-REPORT.md), [CLOUDFLARE-DEPLOY.md](./deployment/CLOUDFLARE-DEPLOY.md)) |
| **G-F6** | Publication Rights & Privacy Sign-Off | Wave F6 | **`BLOCKED_AWAITING_AUTHORIZATION`** | `PUBLICATION-MANIFEST.json` giữ nguyên default-deny (`sha256: f3a4e8a9e539...`, **`0/141` `APPROVED_*`**, `132 PENDING_OWNER_REVIEW` [`110` CLEAN, `22` `NEEDS_MANUAL_REVIEW`], `8 HOLD_PRIVACY`, `1 DUPLICATE_ALIAS`). Chờ chủ dự án ký duyệt ([OWNER-AUTHORIZATION-REQUIRED.md](./deployment/OWNER-AUTHORIZATION-REQUIRED.md), [PUBLICATION-PRIVACY-AUDIT-V11.md](./content/PUBLICATION-PRIVACY-AUDIT-V11.md)) |
| **G-F7** | Live Cloudflare Production Deploy & GitHub Remote Push | Wave F7 | **`BLOCKED_AWAITING_AUTHORIZATION`** | Chưa xác thực Cloudflare (`NOT_AUTHENTICATED`), chưa chọn phương án Option B / B+ / A (thẻ R2), chưa có xác nhận tạo/push `StayCooI/Exam-Studio` |

### 1.2 Historical v1.0.0 Baseline Gates (`498a842`)

- **`G0`–`G5`: `PASS`** (`1,185` Qs / `939` `VERIFIED`, `40` exams, `233` flashcards, `129` cheat sheet entries, `460` figures, Vitest `103/103`, Playwright `34/34`, `19` PNGs).
- **`G6`: `BLOCKED_AWAITING_AUTHORIZATION`** (chuyển tiếp thành `G-F6` & `G-F7` trong v1.1).

---

## 2. v1.1 Wave Ledger (Post-`498a842`)

| Wave / Stream | Scope | Status | Key Ref / Output |
| :--- | :--- | :---: | :--- |
| **Swarm A (UX Redesign)** | Learning-first UX redesign (`49` files, `+19,396/-14,172`) | **DONE** | Commit `4f47293`, [UX-REDESIGN-SUMMARY.md](./evidence/UX-REDESIGN-SUMMARY.md) |
| **Swarm B (Content Completion)** | Content extraction, verification & QA (`101` files, `+422` Qs, `+568` `VERIFIED`, `+40` `v11-*` PNGs, 14/14 batches approved independently) | **DONE** | Commit `697030d`, [CONTENT-COMPLETION-SUMMARY.md](./swarm-b/CONTENT-COMPLETION-SUMMARY.md) |
| **Wave F0 (Integration)** | Preservation checkpoints + `--no-ff` merge (0 conflicts) + inventory verification + evidence docs + post-F1–F3 report refresh (`#29`) | **DONE** | Commit `05edfb4`, [INTEGRATION-REPORT.md](./evidence/INTEGRATION-REPORT.md), [CONTENT-FINAL-SUMMARY.json](./evidence/CONTENT-FINAL-SUMMARY.json), `docs/content/{CONTENT-SUMMARY.json,QUALITY-REPORT-*.md}` |
| **Wave F1 (`exam-viewer`)** | Original Exam Viewer (desktop resizable split-view, mobile fullscreen overlay, closed-book mock lock, inline local IndexedDB PDF picker) | **DONE** | [ORIGINAL-EXAM-VIEWER-REPORT.md](./evidence/ORIGINAL-EXAM-VIEWER-REPORT.md), `ADR-008` |
| **Wave F2 (`content-grading`)** | 4 Vietnamese status labels, Practice `VERIFIED` default, Auto Mock strict `VERIFIED`-only + 16-pair dedupe, frozen historical mock snapshots, effective exam completeness, Cheat Sheet chapter aggregation fix | **DONE** | [CONTENT-GRADING-POLICY.md](./evidence/CONTENT-GRADING-POLICY.md), `ADR-009`, `ADR-010` |
| **Wave F3 (`math-remediation`)** | `zod@^4.6.7`, `MathText.tsx` `wrapMathSymbol()` + UML guard, targeted math/prose hygiene across 9 pack shards, expanded `validate-content.mjs` checks | **DONE** | [SECURITY-DEPENDENCY-REPORT.md](./evidence/SECURITY-DEPENDENCY-REPORT.md), [MATH-RENDERING-AUDIT.md](./evidence/MATH-RENDERING-AUDIT.md), [REMEDIATION-REPORT.md](./evidence/REMEDIATION-REPORT.md), `ADR-011`, `ADR-012` |
| **Wave F5/F6 (`cloudflare-pub`)** | `wrangler.jsonc`, `worker/index.ts`, `_headers`, `.assetsignore`, `stage-static-materials.mjs`, `check-dist-hygiene.mjs`, fail-closed PII allowlist, full privacy audit & deploy/rollback/owner-auth runbooks | **DONE** | [CLOUDFLARE-DEPLOY.md](./deployment/CLOUDFLARE-DEPLOY.md), [OWNER-AUTHORIZATION-REQUIRED.md](./deployment/OWNER-AUTHORIZATION-REQUIRED.md), [ROLLBACK-RUNBOOK.md](./deployment/ROLLBACK-RUNBOOK.md), [PUBLICATION-PRIVACY-AUDIT-V11.md](./content/PUBLICATION-PRIVACY-AUDIT-V11.md), `ADR-013` |
| **Wave F4 (`qa-release`)** | Sequential CLI gates (`11/11`), fresh `vite build` (`3.23s`), Chrome `159` E2E (`55/55`), live DOM math scan (`88` views / `0` leaks), live PDF.js `206` Range check, P2 #1/#2/#3 targeted re-verify, `29/29` screenshots (WebKit `27.2` `ENV_CRASH / SIGSEGV`; Safari `26.0.1` `NOT_RUN`) | **DONE** | [FINAL-TEST-REPORT.md](./evidence/FINAL-TEST-REPORT.md), [BROWSER-COMPATIBILITY-REPORT.md](./evidence/BROWSER-COMPATIBILITY-REPORT.md), [BUILD-AND-DEPLOY-REPORT.md](./evidence/BUILD-AND-DEPLOY-REPORT.md), [UX-REGRESSION-METRICS.json](./evidence/UX-REGRESSION-METRICS.json), `docs/evidence/screenshots-v11/` |
| **Release Closeout** | Structured Wave F1–F6 commits on `release/v1.1.0-integration`, `EXECUTIVE-SUMMARY.md`, `GIT-INTEGRATION-EVIDENCE.md`, and `/Users/huy/Desktop/Exam-Studio-v1.1-Final-Integration-Review.zip` (no official `v1.1.0` tag yet) | **DONE** | [EXECUTIVE-SUMMARY.md](./evidence/EXECUTIVE-SUMMARY.md), [GIT-INTEGRATION-EVIDENCE.md](./evidence/GIT-INTEGRATION-EVIDENCE.md) |

---

## 3. Verified v1.1 Content & Source Metrics

### 3.1 Content Packs (`public/packs/`, 27 / 27 Shards, `packVersion: 1.1.0`, `schemaVersion: 1.0.0`)

| Subject | Unique Q (`v1.0 → v1.1`) | Source / Gen | `VERIFIED` | Auto Mock Pool *(deduped)* | `PROVISIONAL` | `CONFLICTING` | `UNVERIFIED` | Exams (`C/P/E`) | Chapters / Topics | Lessons (`selfCheck`) | Flashcards | Cheat Sheets (`Entries`, `Ch > 0`) | Figures (`MiB`) |
| :--- | :---: | :---: | ---: | ---: | ---: | ---: | ---: | :---: | :---: | :---: | ---: | :---: | :---: |
| **IT3190** (ML&DM) | `140 → 141` (+1) | `123 / 18` | `135` *(95.74%)* | `135` *(0 dup)* | `3` | `2` | `1` | `5` *(0/5/0)* | `12 / 24` | `14` *(42 `VER`)* | `77` | `2` *(`63`, `12/12`)* | `11` *(`1.43`)* |
| **IT3180** (CNPM) | `723 → 1,003` (+280) | `1,003 / 0` | `943` *(94.02%)* | `937` *(-6 dup)* | `38` | `6` | `16` | `19` *(15/4/0)* | `9 / 23` | `16` *(48 `VER`)* | `84` | `3` *(`39`, `9/9`)* | `168` *(`9.26`)* |
| **IT3120** (PTTKHT) | `322 → 463` (+141) | `458 / 5` | `429` *(92.66%)* | `419` *(-10 dup)* | `26` | `6` | `2` | `18` *(14/2/2)* | `10 / 19` | `14` *(28 `VER`)* | `84` | `2` *(`29`, `8/10`)* | `321` *(`16.01`)* |
| **TOTAL** | **`1,185 → 1,607` (+422)** | **`1,584 / 23`** | **`1,507` *(93.78%)*** | **`1,491` *(-16 dup)*** | **`67`** | **`14`** | **`19`** | **`42` *(29/11/2)*** | **`31 / 66`** | **`44` *(118 `VER`)*** | **`245`** | **`7` *(`131`, `29/31`)*** | **`500` *(`26.70`)*** |

- **Question types:** `single_choice: 1,445` · `multiple_choice: 125` · `true_false: 37`.
- **v1.0.0 ID compatibility:** `1,185 / 1,185` (`100%`) IDs preserved (`0` deleted/renamed); `220` questions bumped `answerContractVersion: 1 → 2` (covering `105/105` `correctOptionIds` changes, **`0` `VERIFIED → VERIFIED` flips**, `3` honest downgrades from `VERIFIED`).
- **Multi-exam deduplication (`CONTENT-SUMMARY.json`):** `1,336` raw exam appearances · `178` unique questions appearing in `≥ 2` exams (`222` merged duplicate appearances) · `0` `GENERATED_PRACTICE` items in `OriginalExam`.
- **Post-F0 pack hygiene patches (Waves F2 & F3):** 9 shard JSON files patched (`it3120/{exams,questions}`, `it3180/{exams,lessons,questions}`, `it3190/{chapters,cheatsheets,lessons,questions}`) with **`0` question-count, `0` status, and `0` `correctOptionIds` deltas** vs `05edfb4`.
- **Media & KaTeX:** `0` broken source links · `0` missing figure refs (`326` referenced / `500` on disk, `174` unreferenced legacy retained) · `5,533` KaTeX expressions (`0` errors) · IT3190 `verify_math_it3190.py` `13/13` & `verify_math_it3190_v11.py` `30/30`.
- **Cheat Sheet chapter note:** `IT3190` covers all `12/12` chapters (`5, 4, 8, 4, 9, 4, 5, 9, 3, 4, 4, 4` = `63`); `IT3180` covers all `9/9` chapters (`3, 3, 3, 6, 5, 6, 3, 2, 8` = `39`); `IT3120` covers `8/10` chapters (`2, 6, 0, 3, 4, 6, 3, 0, 2, 3` = `29`; `it3120-ch-03` & `it3120-ch-08` have no dedicated group across its 8 cheat sheet groups).

### 3.2 Honest Source Coverage (`141` Raw Files = `140` Unique + `1` Alias, `4,000` Unique Pages)

| Metric | Value | Source |
| :--- | :--- | :--- |
| Total / Unique / Actionable files | `141` / `140` / `132` (`384` OCR pages processed in `.work/`) | `docs/swarm-b/SOURCE-COVERAGE-LEDGER-FINAL.json` |
| `EXTRACTED` + `ESSAY_OR_RUBRIC_REFERENCE` | `113 + 11 = 124 / 132` (**`93.9%` Full**) | `docs/swarm-b/SOURCE-COVERAGE-LEDGER-FINAL.json` |
| `PARTIALLY_EXTRACTED` | `8` (`IT3190: 5`, `IT3180: 1`, `IT3120: 2`) → **`100.0%` Touched** | `docs/swarm-b/SOURCE-COVERAGE-LEDGER-FINAL.json` |
| `NOT_YET_EXTRACTED` | **`0`** *(down from `6` in v1.0.0)* | `docs/swarm-b/SOURCE-COVERAGE-LEDGER-FINAL.json` |
| Non-actionable (`NEAR_DUP` / `DUP_ALIAS` / `ADMIN`) | `5` / `1` / `3` = `9` | `docs/swarm-b/SOURCE-COVERAGE-LEDGER-FINAL.json` |
| Legacy v1.0 audit ledger snapshot | `docs/audit/SOURCE-COVERAGE-LEDGER.json` still records v1.0.0 (`85.6%` full / `95.5%` touched / `6 NOT_YET`) — untouched to preserve disposition accuracy | `docs/audit/SOURCE-COVERAGE-LEDGER.json` |
| Publication manifest (`sha256: f3a4e8a9e539...`) | **`APPROVED: 0`** · `PENDING_OWNER_REVIEW: 132` (`110` CLEAN, `22` `NEEDS_MANUAL_REVIEW`) · `HOLD_PRIVACY: 8` · `DUPLICATE_ALIAS: 1` | `docs/content/PUBLICATION-MANIFEST.json` |

---

## 4. Gates `G-F6` & `G-F7` Blockers (Awaiting Owner Authorization)

1. **Publication Rights & Privacy Sign-off (`G-F6`):** `0/141` raw source files are approved open-license. Owner sign-off required in [OWNER-AUTHORIZATION-REQUIRED.md](./deployment/OWNER-AUTHORIZATION-REQUIRED.md) covering `110` `CLEAN`, `22` `NEEDS_MANUAL_REVIEW`, `1` `DUPLICATE_ALIAS`, `7` `HOLD_PRIVACY` (redact or `LOCAL_ONLY`), and `1` `DO NOT PUBLISH` (`it3120-mat-019`).
2. **Cloudflare Credentials (`G-F7`):** `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` are `NOT_SET` (`wrangler` `NOT_AUTHENTICATED`; `account_id` unset in `wrangler.jsonc`).
3. **Cloudflare Hosting / R2 Card Decision (`G-F7`):** Choose **Option B** (pure Workers Static Assets, `0` hosted PDFs), **Option B+** (approved SHA-keyed PDFs `<= 25 MiB` staged to `dist/materials/`), or **Option A** (Workers Static Assets + R2, which requires a payment card on file even within free tier).
4. **GitHub Remote & Push Approval (`G-F7`):** `gh` CLI is authenticated as `StayCooI`, `0` remotes configured. Explicit confirmation of repo visibility (private vs public) is required before creating `StayCooI/Exam-Studio` or pushing.
