# PROGRESS — Exam Studio v1.0.0

- **Last Updated (UTC):** `2026-12-08T22:16:02Z` (`2026-12-09 05:16 +07`)
- **Current Wave:** `wave-7-handover` (Final Handover Reports & Pre-Deploy Verification)
- **Final Status Protocol (§22):** **`EXAM_STUDIO_V1_0_0_PRODUCTION_READY_AWAITING_AUTHORIZATION`**
- **Next Executable Task:** `W8-HANDOVER-ZIP` → `W8-GIT-CHECKPOINT` → *(optional)* `W8-DEPLOY-CF` sau khi có ủy quyền chủ dự án
- **Last Checkpoint Commit:** `null` *(repo Git local đã `git init -b main`, `0` staged, `0` commits — chờ hoàn tất tất cả worker song song trước khi coordinator chốt commit sạch)*

> Mọi số liệu dưới đây được trích trực tiếp từ artifact đã kiểm chứng trên disk (`CONTENT-SUMMARY.json`, `CONTENT-AUDIT-SUMMARY.md`, `COVERAGE-LEDGER-SUMMARY.md`, `E2E-TEST-REPORT.md`) và các lệnh kiểm tra read-only trực tiếp. Không có số liệu ước đoán hoặc làm tròn sai lệch.

---

## 1. Release Gates Overview (`G0`–`G6`)

| Gate | Description | Wave | Status | Verified Evidence |
| :---: | :--- | :---: | :---: | :--- |
| **G0** | Discovery, Env & Governance Ready | Wave 0 | **`PASS`** | [ENVIRONMENT-AND-CLOUDFLARE-AUDIT.md](./audit/ENVIRONMENT-AND-CLOUDFLARE-AUDIT.md), [SOURCE-INVENTORY.json](./audit/SOURCE-INVENTORY.json), [PUBLICATION-REVIEW.md](./content/PUBLICATION-REVIEW.md), [DB-STUDIO-FEATURE-PARITY.md](./architecture/DB-STUDIO-FEATURE-PARITY.md) |
| **G1** | Architecture, Schemas & App Shell Ready | Wave 1 | **`PASS`** | [ARCHITECTURE.md](./architecture/ARCHITECTURE.md), `src/core/schemas/content.schema.ts`, `src/storage/db.ts`, `wrangler.jsonc`, `scripts/vite-local-materials.ts` |
| **G2** | Extraction & Media Pipeline Ready | Wave 2 | **`PASS`** | `354` trang scan OCR via Swift Vision (`vi-VT`), `460` hình crop PNG/WebP (`23.84 MiB`), `27` scripts pipeline trong `scripts/` |
| **G3** | Subject Packs Authored & Verified | Wave 3–4 | **`PASS`** | **27/27 shards** (`1,185` Qs, `40` exams, `44` lessons, `233` cards, `7` sheets), `validate-content.mjs` `0 err / 0 warn`, `audit_content_quality.mjs` `ERROR=0 \| WARN=0 \| INFO=5`, **`433/433`** spot-checks khớp ([CONTENT-AUDIT-SUMMARY.md](./content/CONTENT-AUDIT-SUMMARY.md)) |
| **G4** | Feature Parity & Core App Complete | Wave 5 | **`PASS`** | `81` files `src/`, đủ 12 nhóm tính năng (§04.1–§04.12), parity **`59 PASS_E2E + 19 PASS_UNIT`** (`78/95 = 82.1%` automated; `4` unverified E2E, `11` partial, `2` not started, `17` N/A, `0` leak; `#126`), `3,805` CSS token refs / `0` undefined |
| **G5** | Automated QA, Visual & Security Audit | Wave 6–7 | **`PASS`** | Vitest **`103/103 PASS`** (`6/6` files), Playwright **`34/34 PASS`** (`6` desktop-only skipped, `0` failed, `0` console/404 errors), **`18/18` mandatory PNGs** (`4.02 MiB`, + `16b` prod-gate = **`19` PNGs / `4.12 MiB`**, `#125`), `0` PII/secrets ([E2E-TEST-REPORT.md](./evidence/E2E-TEST-REPORT.md)) |
| **G6** | Production Deployment & Live URL | Wave 8 | **`BLOCKED_AWAITING_AUTHORIZATION`** | `npx wrangler deploy --dry-run` **PASS** (`693` entries / `684` regular files, `36.98 MiB`, `0` raw PDFs). **Chưa deploy live** do `CLOUDFLARE_API_TOKEN` & `CLOUDFLARE_ACCOUNT_ID` = `NOT_SET`, chờ duyệt `PUBLICATION-REVIEW.md` (`132` pending + `8` hold privacy), quyết định R2 vs Static Assets, và xác nhận GitHub remote ([BUILD-AND-DEPLOY-REPORT.md](./evidence/BUILD-AND-DEPLOY-REPORT.md)) |

---

## 2. Wave & Task Completion Ledger

| Wave | Scope & Key Tasks | Status | Key Outputs & Ref |
| :--- | :--- | :---: | :--- |
| **Wave 0** | `W0-ENV`, `W0-DBS`, `W0-SRC`, `OPS-SCALE` (`ADR-007`) | **DONE** | Governance files, `.gitignore` chặn 3 thư mục gốc, `SOURCE-INVENTORY.json` (`141` files), `PUBLICATION-REVIEW.md`, `DB-STUDIO-FEATURE-PARITY.md` (`#5`, `#6`, `#9`, `#10`) |
| **Wave 1** | `W1-SCAFFOLD`, `W1-CONTRACTS` | **DONE** | Vite 6 + React 19 + TS 5.9 strict + Dexie 4 + KaTeX 0.19.1 + PDF.js 6.5.438 + Zod 3.25.76 + Wrangler 4.172.0; dev `/local-materials/` middleware (`#18`) |
| **Wave 2** | `W2-UTILS`, `W2-CORE-ENGINE`, `W2-UI-COMP`, `OCR-MAT`, `EXT-IT3190/3180/3120` | **DONE** | Pure grading/mock/roadmap/SM-2/filter/analytics/packLoader engines (`#39`), Ivory UI components, Vision `vi-VT` OCR (`354` pages) & figure crops |
| **Wave 3** | `W3-IT3190-*`, `W3-IT3180-{THEORY,EXAMS-A,EXAMS-B,MERGE-RUN}`, `W3-IT3120-*` | **DONE** | Đủ **27/27 shards** `public/packs/{it3190,it3180,it3120}/*.json` (`7.71 MiB`), `10 MiB` backup guard `src/storage/backup.ts` (`#72`, `#79`, `#80`, `#82`, `#91`, `#94`, `#99`) |
| **Wave 4** | `W4-VERIFY-*`, `W4-FIX-*`, `W4-IT3120-SELFCHECK`, `W4-FINAL-LEDGER`, `W4-QUALITY-REPORTS` | **DONE** | `433/433` spot-checks độc lập, đóng toàn bộ `P1_QUALITY` (`#98`, `#102`, `#103`, `#107`, `#111`, `#112`, `#116`), `118/118` lesson `selfCheckQuestionIds` `VERIFIED`, `CONTENT-SUMMARY.json` + `QUALITY-REPORT-*.md` (`#119`, `#120`) |
| **Wave 5** | App Shell, Study/Practice/Exam/Viewer Pages, Polish (`#81`, `#83`, `#85`, `#86`, `#87`), `W5-CONTENT-TESTS`, `W5-PARITY-UPDATE` | **DONE** | Focus mode, Issue Reports manager, BroadcastChannel multi-tab exam lock, Roadmap day banner, Compare 2 attempts, Shortcuts modal (`?`), PDF page bookmarks, `css-contracts.test.ts`, `content-integrity.test.ts` (`#96`, `#97`) |
| **Wave 6** | `W6-RUN-E2E` (post-`#116` fresh rebuild) | **DONE** | Vitest `103/103`, Build `3.51s` (`36.98 MiB`), Playwright `34 passed / 6 skipped / 0 failed`, `18/18` mandatory PNGs verified via `PIL` (`#121`) |
| **Wave 7** | `W7-DEPLOY-DOCS`, `W7-PDF-SHOT` (`#125`), `W7-FINAL-PARITY` (`#126`), `W7-FINAL-DOCS` | **DONE** | `CLOUDFLARE-DEPLOY.md`, `PUBLICATION-CHECKLIST.md`, live PDF.js canvas `16` + `16b` prod gate, final parity (`78/95` automated), `EXECUTIVE-SUMMARY.md`, `BUILD-AND-DEPLOY-REPORT.md`, `project-state.json`, `PROGRESS.md`, `RISK-REGISTER.md` |
| **Wave 8** | `W8-HANDOVER-ZIP`, `W8-GIT-CHECKPOINT`, `W8-DEPLOY-CF` | **PENDING / G6 BLOCKED** | Đóng gói `Exam-Studio-v1.0.0-Final-Review.zip` + SHA-256; commit local checkpoint; chờ ủy quyền trước khi push GitHub / live deploy Cloudflare |

---

## 3. Verified Production Metrics Summary

### 3.1 Content Packs (`public/packs/`, 27 / 27 Shards)

| Subject | Unique Q | Source / Gen | `VERIFIED` | `PROVISIONAL` | `CONFLICTING` | `UNVERIFIED` | Exams (C/P/E) | Chapters / Topics | Lessons (`selfCheck`) | Flashcards | Cheat Sheets (Entries) | Contexts |
| :--- | ---: | :---: | ---: | ---: | ---: | ---: | :---: | :---: | :---: | ---: | :---: | ---: |
| **IT3190** (ML&DM) | 140 | 122 / 18 | 125 *(89.3%)* | 10 | 4 | 1 | 5 *(0/5/0)* | 12 / 24 | 14 *(42 `VER`)* | 72 | 2 *(63)* | 3 |
| **IT3180** (CNPM) | 723 | 723 / 0 | 683 *(94.5%)* | 11 | 6 | 23 | 17 *(13/4/0)* | 9 / 23 | 16 *(48 `VER`)* | 81 | 3 *(39)* | 0 |
| **IT3120** (PTTKHT) | 322 | 317 / 5 | 131 *(40.7%)* | 136 | 11 | 44 | 18 *(11/5/2)* | 10 / 19 | 14 *(28 `VER`)* | 80 | 2 *(27)* | 0 |
| **TOTAL** | **1,185** | **1,162 / 23** | **939 *(79.2%)*** | **157 *(13.2%)*** | **21 *(1.8%)*** | **68 *(5.7%)*** | **40 *(24/14/2)*** | **31 / 66** | **44 *(118 `VER`)*** | **233** | **7 *(129)*** | **3** |

- **Question types:** `single_choice: 1,042` · `multiple_choice: 108` · `true_false: 35`.
- **Anti-contamination:** `0 / 23` câu `GENERATED_PRACTICE` xuất hiện trong bất kỳ `OriginalExam.questionOrder` nào.
- **Dedup:** `1,080` lượt xuất hiện thô trong đề → `159` câu đa kỳ (`+198` lượt trùng đã gộp).
- **Provenance & Media:** `4,397` `sourceRefs` (`0` broken) · `284` hình tham chiếu / `460` PNG trên disk (`0` missing, `176` unused `INFO`) · **`4,954 / 4,954`** biểu thức KaTeX compile không lỗi.

### 3.2 Honest Source Coverage (`141` Raw Files = `140` Unique + `1` Alias, `245.39 MiB`)

| Metric | Value | Source |
| :--- | :--- | :--- |
| Total / Unique / Actionable files | `141` / `140` / `132` (`4,000` unique pages) | `CONTENT-SUMMARY.json` & `COVERAGE-LEDGER-SUMMARY.md` |
| `EXTRACTED` + `ESSAY/RUBRIC` | `104 + 9 = 113 / 132` (**`85.6%` Full**) | `COVERAGE-LEDGER-SUMMARY.md` |
| `PARTIALLY_EXTRACTED` | `13` (`IT3190: 4`, `IT3180: 3`, `IT3120: 6`) → **`95.5%` Touched** | `COVERAGE-LEDGER-SUMMARY.md` |
| `NOT_YET_EXTRACTED` | **`6`** (toàn bộ thuộc `IT3180`: `mat-035`, `mat-043`, `mat-062`, `mat-066`, `mat-072`, `mat-075`) | `COVERAGE-LEDGER-SUMMARY.md` |
| Non-actionable (`NEAR_DUP` / `DUP_ALIAS` / `ADMIN`) | `5` / `1` / `3` = `9` | `COVERAGE-LEDGER-SUMMARY.md` |
| Publication status (`PUBLICATION-MANIFEST.json`) | `APPROVED: 0` · `PENDING_OWNER_REVIEW: 132` (`110` CLEAN, `22` manual review) · `HOLD_PRIVACY: 8` · `DUP_ALIAS: 1` | `PUBLICATION-REVIEW.md` |

### 3.3 Engineering, Test & Build Health

| Check | Result | Source |
| :--- | :--- | :--- |
| Source inventory preservation (`CNPM`/`ML&DM`/`PTTKHT`) | **UNCHANGED** — newest mtime `2026-12-09T02:41:04+07:00` | Live Python `os.stat` check |
| DB Studio reference repos (`sql-lab` / `main`) | **UNCHANGED** — `2d96c0e` (`19` lines) & `2a723e2` (`2` lines), khớp `#6` | Live `git -C` check |
| `npm run test` (Vitest) | **PASS** — `6/6` files, **`103/103`** tests (`2.19s`) | `E2E-TEST-REPORT.md` |
| `npm run build` (`tsc --noEmit && vite build`) | **PASS** — `2,336` modules (`3.51s`), `dist/` = `684` files (`36.98 MiB`), `0` raw PDFs | `E2E-TEST-REPORT.md` + live check |
| `npx wrangler deploy --dry-run` (`wrangler@4.172.0`) | **PASS** — `693` entries (`684` files + `9` dirs), `0.31 KiB` Worker upload | Live check (`W7-FINAL-DOCS`) |
| Playwright E2E + Regressions (`--workers=1`, Chrome 159) | **PASS** — **`34 passed`**, `6 skipped` (desktop-only), **`0 failed`** (`47.9s`) | `E2E-TEST-REPORT.md` |
| Mandatory Screenshots (`docs/evidence/screenshots/`) | **PASS** — **`18/18` mandatory PNG** (`4.02 MiB`, gồm `16` PDF.js live canvas `it3190-mat-008` p.15 qua HTTP `206` Range) + `16b` prod-gate = **`19` PNG (`4.12 MiB`)** (`PIL` verified, `0` blank) | `E2E-TEST-REPORT.md` (`#121`, `#125`) |
| `npm audit --omit=dev` | `1 high` (`zod@3.25.76` `GHSA-mrhx-c7xc-m3w5` — **mitigated** via `10 MiB` cap in `src/storage/backup.ts:26`), `0 critical` | Live `npm audit` check |

---

## 4. Gate `G6` Blockers (Awaiting Owner Authorization)

1. **Cloudflare Credentials (`PRE-CF-AUTH`):** `CLOUDFLARE_API_TOKEN` và `CLOUDFLARE_ACCOUNT_ID` đều `NOT_SET`, `~/.wrangler` không tồn tại.
2. **Publication Rights & Privacy Sign-off (`PRE-PUB-RIGHTS`):** `0` file mở bản quyền; `132` file `PENDING_OWNER_REVIEW` và `8` file `HOLD_PRIVACY` (cần redact PII trước khi công bố nếu muốn host PDF gốc).
3. **Cloudflare R2 Billing Decision (`PRE-CF-R2-CARD`):** R2 yêu cầu gắn thẻ thanh toán ngay cả trong free tier `10 GB-month`. Cần chọn **Option A** (Workers Static Assets + R2) hoặc **Option B** (Pure Workers Static Assets không cần R2).
4. **GitHub Remote & Push Approval (`PRE-GH-PUSH`):** `gh` đã đăng nhập tài khoản `StayCooI` (`gist, read:org, repo, workflow`), nhưng chưa tạo remote hay push theo đúng quy tắc bảo mật.
