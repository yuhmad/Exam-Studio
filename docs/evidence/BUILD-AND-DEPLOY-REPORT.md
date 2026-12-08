# BUILD, INTEGRITY & DEPLOY READINESS REPORT — Exam Studio v1.0.0

- **Verification Timestamp (UTC):** `2026-12-08T22:16:02Z` (`2026-12-09 05:16 +07`)
- **Host:** `Apple M1 Pro` (`arm64`, `10` CPU cores, `16 GiB` RAM, `macOS 26.0.1` Build `25A362`)
- **Runtime Toolchain:** `node v24.22.3` · `npm 11.19.1` · `typescript@5.9.3` · `vite@6.4.6` · `react@19.3.1` · `dexie@4.4.7` · `katex@0.19.1` · `pdfjs-dist@6.5.438` · `zod@3.25.76` · `vitest@3.2.7` · `@playwright/test@1.65.2` · `wrangler@4.172.0` · `eslint@9.39.5`
- **Gate `G6` Verdict:** **`BLOCKED_AWAITING_AUTHORIZATION`**
- **Final Status (§22):** **`EXAM_STUDIO_V1_0_0_PRODUCTION_READY_AWAITING_AUTHORIZATION`**

> **Security note:** Không trích xuất credential từ Keychain/browser profile; không đọc/in giá trị token hay thông tin cá nhân (PII). Mọi biến môi trường chỉ báo cáo trạng thái `SET` / `NOT_SET`.

---

## 1. Production Build Artifact Audit (`dist/`)

Build được thực hiện post-`W4-FIX-IT3190` (`#116`) bằng `npm run build` (`tsc --noEmit && vite build` — `2,336` modules, `3.51s`, `0` lỗi TS) và kiểm kê read-only trực tiếp trên `dist/`:

| Thành phần trong `dist/` | Số lượng | Dung lượng | Ghi chú kiểm chứng |
| :--- | ---: | ---: | :--- |
| `dist/packs/**/*.json` | **`27`** shards | `7.71 MiB` | Đủ `9/9` shards × `3` môn (`it3190`, `it3180`, `it3120`) |
| `dist/figures/**/*` | **`460`** files | `23.84 MiB` | `284` đang tham chiếu, `0` missing (`176` unused `INFO`) |
| `dist/assets/**/*` | **`194`** files | `5.43 MiB` | JS/CSS/fonts hashed (`pdfjs` worker `1,271.92 kB` lazy-only) |
| Root static files | **`3`** files | `< 0.01 MiB` | `dist/index.html`, `dist/_headers`, `dist/favicon.svg` |
| Raw PDF / Office binaries | **`0`** files | `0 B` | Đã quét `.pdf`, `.doc`, `.docx`, `.ppt`, `.pptx`, `.xls`, `.xlsx` |
| **Tổng regular files (`find dist -type f`)** | **`684`** files | **`36.98 MiB`** (`38,776,618 B`) | `+ 9` thư mục con = **`693` entries** (`wrangler` output) |

- **File đơn lẻ lớn nhất trong `dist/`:** `dist/packs/it3180/questions.json` = **`4,221,948 B` (`4.03 MiB`)** — thấp hơn rất xa giới hạn **`25 MiB` / file** của Cloudflare Workers Static Assets (và `684` files `<< 20,000` files / version ở Free Plan).
- **Cô lập `pdfjs-dist` (Lazy-Only):** `dist/index.html` có **`0`** reference tới `pdfjs`; chỉ duy nhất chunk `MaterialViewerPage-Cgx66aFb.js` static-import `pdfjs-Be6aZI0i.js` (`449.71 kB` / `135.11 kB` gz) → nạp `pdf.worker.min-CIqJB0yW.mjs` (`1,271.92 kB`).
- **Localhost leak check:** `0` app-level `localhost:` / `127.0.0.1:` hardcode trong bundle (chỉ có default `new URL("http://localhost")` nội bộ của `react-router` trong `react-vendor`).
- **Security & Cache Headers (`public/_headers` → `dist/_headers`):**
  - `/*`: `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `X-Frame-Options: SAMEORIGIN`, `Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=()`, `Cross-Origin-Opener-Policy: same-origin` *(có sẵn template strict CSP dạng comment để điền SHA-256 + `<R2_ORIGIN>` khi deploy thật)*.
  - `/index.html`: `public, max-age=0, must-revalidate` · `/assets/*` & `/figures/*`: `public, max-age=31536000, immutable` · `/packs/*`: `public, max-age=300, must-revalidate` · `/favicon.svg`: `public, max-age=86400`.

---

## 2. Cloudflare Wrangler Dry-Run Verification (Fresh)

- **Lệnh chạy:** `npx wrangler deploy --dry-run`
- **Cấu hình:** [`wrangler.jsonc`](../../wrangler.jsonc) (`name: "exam-studio"`, `compatibility_date: "2026-12-08"`, `assets.directory: "./dist"`, `assets.not_found_handling: "single-page-application"`, không dùng Cloudflare Pages preset).
- **Exit code:** **`0` (PASS)**
- **Output thực tế:**
  ```text
   ⛅️ wrangler 4.172.0
  ────────────────────
  ✨ Read 693 files from the assets directory /Users/huy/Documents/Web ôn thi/Exam Web/dist
  Total Upload: 0.31 KiB / gzip: 0.22 KiB
  No bindings found.
  --dry-run: exiting now.
  ```
  *(Giải thích con số: `693` entries do `wrangler` đếm gồm `684` regular files + `9` directories bên trong `dist/`.)*

---

## 3. Source-of-Truth & Reference Repo Integrity Checks (Read-Only)

### 3.1 DB Studio Reference Repositories (Khớp 100% Baseline Wave 0 `#6`)

| Repository Path | Branch | Verified `HEAD` SHA | `git status --short` Lines | Baseline `#6` | Kết luận |
| :--- | :--- | :--- | :---: | :---: | :---: |
| `/Users/huy/Documents/CSDL/Database-exam-sql-lab` | `feature/sql-lab` | `2d96c0e` (`2d96c0e608ce6717ce74625c54851e766253d033`) | **`19`** | `2d96c0e` / `19` | **UNCHANGED** |
| `/Users/huy/Documents/CSDL/Database-exam-main` | `main` | `2a723e2` (`2a723e264a9fc76184afbf26f89af119f6e8b5e8`) | **`2`** | `2a723e2` / `2` | **UNCHANGED** |

### 3.2 Ba Thư mục Tài liệu Gốc (Read-Only, `<= 2026-12-09T02:41:04+07:00`)

| Thư mục gốc | Số file (excl. `.DS_Store`) | Tổng bytes | Dung lượng (MiB) | Newest `mtime` (`+07:00`) | Newest `mtime` (UTC) | Trạng thái |
| :--- | ---: | ---: | ---: | :--- | :--- | :---: |
| `CNPM IT3180/` | `83` | `157,338,301` | `150.05 MiB` | `2026-12-09T02:41:04+07:00` | `2026-12-08T19:41:04+00:00` | **UNCHANGED** |
| `ML&DM IT3190/` | `20` | `57,809,575` | `55.13 MiB` | `2026-12-08T19:04:00+07:00` | `2026-12-08T12:04:00+00:00` | **UNCHANGED** |
| `PTTKHT IT3120/` | `38` | `42,162,849` | `40.21 MiB` | `2026-12-08T19:52:00+07:00` | `2026-12-08T12:52:00+00:00` | **UNCHANGED** |
| **TỔNG** | **`141`** | **`257,310,725`** | **`245.39 MiB`** | `<= 2026-12-09T02:41:04+07:00` | `<= 2026-12-08T19:41:04+00:00` | **100% INTACT** |

- `.gitignore` chặn tuyệt đối cả 3 thư mục trên (`git status --short` không báo dirty).
- Workspace Git local hiện tại: `branch main`, unborn `HEAD` (`0` commits), `0` staged files, `0` remotes.

---

## 4. Production Dependency Security Audit (`npm audit --omit=dev`)

- **Lệnh chạy:** `npm audit --omit=dev --json` (exit code `1` do còn 1 high advisory có biện pháp giảm thiểu).
- **Tổng hợp:** `critical: 0` · **`high: 1`** · `moderate: 0` · `low: 0` · `info: 0` (`total: 1`).

| Package | Installed | Advisory | Severity | Affected Range | Trạng thái & Biện pháp xử lý |
| :--- | :--- | :--- | :---: | :--- | :--- |
| `pdfjs-dist` | `6.5.438` | `GHSA-hq66-cqwq-w95j` | High | older `5.x` | **FIXED** (đã nâng từ `5.7.284` → `6.5.438` ở Wave 1) |
| `katex` | `0.19.1` | `GHSA-238p-pmpm-9mq7` | Moderate/High | `< 0.18.2` | **FIXED** (`>= 0.18.2` ngay từ Wave 1) |
| `zod` | `3.25.76` | `GHSA-mrhx-c7xc-m3w5` | **High** | `< 4.6.6` | **MITIGATED** — memory exhaustion trên input/collection quá lớn. Đã chốt **`MAX_BACKUP_PAYLOAD_BYTES = 10 * 1024 * 1024` (`10 MiB`)** pre-parse UTF-8 byte cap (`'PAYLOAD_TOO_LARGE'`) trong [`src/storage/backup.ts`](../../src/storage/backup.ts) (dòng 26–52) trước `JSON.parse()`, có unit test ASCII + multi-byte UTF-8 (`tests/unit/storage.test.ts` `8/8 PASS`). Subject packs là tài sản tĩnh kiểm soát bởi build. Nâng cấp Zod v4 hoãn sau v1.0.0 để không phá vỡ contract Zod v3. |

---

## 5. Readiness Matrix: Cloudflare, R2, Publication & GitHub

| Hạng mục | Kiểm tra thực tế | Trạng thái | Ghi chú / Hành động trước Live Deploy |
| :--- | :--- | :---: | :--- |
| `CLOUDFLARE_API_TOKEN` | Env var check | **`NOT_SET`** | Cần scoped API token (hoặc `wrangler login`) |
| `CLOUDFLARE_ACCOUNT_ID` | Env var check | **`NOT_SET`** | Cần Account ID Cloudflare |
| `CF_API_TOKEN` / `CF_ACCOUNT_ID` | Env var check | **`NOT_SET`** | — |
| `R2_ACCESS_KEY_ID` / `R2_SECRET_ACCESS_KEY` | Env var check | **`NOT_SET`** | Chỉ cần nếu upload R2 qua S3 API (`wrangler r2` dùng API token) |
| `~/.wrangler` config dir | Dir check | **`ABSENT`** | Chưa đăng nhập OAuth local |
| R2 Free Tier (`10 GB-month`, `0` egress) | Account billing policy | **AWAITING_CONFIRM** | Bắt buộc gắn thẻ thanh toán để bật R2; **kiểm tra lại hạn mức live** trên `developers.cloudflare.com` trước khi bật (xem [ENVIRONMENT-AND-CLOUDFLARE-AUDIT.md §4.4](../audit/ENVIRONMENT-AND-CLOUDFLARE-AUDIT.md)) |
| Raw PDF Publication Rights | `PUBLICATION-MANIFEST.json` | **BLOCKED (`0` approved)** | `132` `PENDING_OWNER_REVIEW` (`110` CLEAN, `22` manual review) + `8` `HOLD_PRIVACY` + `1` `DUPLICATE_ALIAS` |
| GitHub CLI (`gh auth status`) | Account `StayCooI` (`https`, token `[REDACTED]`) | **AUTHENTICATED (NO REMOTE)** | Scopes: `gist, read:org, repo, workflow`. Chờ chủ dự án duyệt tạo remote (`private` vs `public`) & `git push`. |

### Kiến trúc Triển khai Đề xuất (2 Tùy chọn Sẵn sàng)
- **Option A — Workers Static Assets + Cloudflare R2 *(Khuyến nghị nếu muốn host PDF đã duyệt)*:** App shell + JSON packs + figures (`36.98 MiB`) trên Workers Static Assets; **chỉ** PDF đã ký duyệt `APPROVED_*` (và đã redact PII nếu từng `HOLD_PRIVACY`) đẩy lên R2 qua `scripts/upload-r2-materials.mjs` (hỗ trợ `HTTP Range 206` cho PDF.js, CORS, tách biệt takedown).
- **Option B — Pure Workers Static Assets *(Zero-Card Fallback)*:** Deploy ngay `dist/` hiện tại (`36.98 MiB`, `0` raw PDFs) không cần R2 hay thẻ thanh toán; người dùng xem metadata/citation đầy đủ và tự nạp file PDF cá nhân vào **browser IndexedDB** (không bao giờ upload lên server).

---

## 6. Triển khai lại, Takedown & Rollback

Hướng dẫn đầy đủ từng lệnh nằm tại **[`docs/deployment/CLOUDFLARE-DEPLOY.md`](../deployment/CLOUDFLARE-DEPLOY.md)**:

- **Build & Redeploy SPA (§3):**
  ```bash
  npm run build
  npm run cf:deploy:dry-run
  CLOUDFLARE_API_TOKEN="<scoped-token>" CLOUDFLARE_ACCOUNT_ID="<account-id>" npx wrangler deploy
  ```
- **Rollback khẩn cấp Workers Static Assets (§8):**
  ```bash
  npx wrangler deployments list
  npx wrangler rollback
  # Hoặc chỉ định phiên bản cụ thể:
  npx wrangler rollback <version-id> --message "Rollback due to smoke-test regression"
  ```
  > *Lưu ý an toàn:* `wrangler rollback` **chỉ** hoàn tác static assets (`dist/`), **không** khôi phục các object R2 đã xóa qua quy trình takedown (§6). Không rollback về phiên bản từng tham chiếu tới object vừa gỡ vì lý do bản quyền/PII.
- **Post-Deploy Smoke Test (§9):** Kiểm tra `HTTP/2 200` + security headers + `Cache-Control` cho `/`, deep-link SPA (`/subject/it3190/practice`, `/subject/it3180/exams`, `/subject/it3120/library`), `/assets/*`, `/figures/*`, `/packs/it3190/manifest.json`, và `HTTP 206 Range` nếu bật R2.
- **Checklist trước phát hành:** [`docs/deployment/PUBLICATION-CHECKLIST.md`](../deployment/PUBLICATION-CHECKLIST.md).
