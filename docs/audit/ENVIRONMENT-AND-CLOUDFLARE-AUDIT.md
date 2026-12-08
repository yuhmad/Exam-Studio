# Environment, GitHub & Cloudflare Readiness Audit (`W0-ENV`)

- **Audit Timestamp (UTC):** `2026-12-08T20:22:33Z`
- **Workspace Path (`pwd`):** `/Users/huy/Documents/Web ôn thi/Exam Web`
  - **Unicode Note:** macOS APFS dùng chuẩn **NFD** cho thư mục `ôn` (`o` + `\u0302`). Mọi script Python/Node cần cẩn thận khi so khớp/encode đường dẫn tiếng Việt.
- **Security Note:** Audit này **KHÔNG** trích xuất credential từ macOS Keychain, browser profiles hay dự án khác; **KHÔNG** đọc nội dung file OAuth token; **KHÔNG** in giá trị secret/token hoặc email cá nhân.

---

## 1. Hardware & Operating System

| Thuộc tính | Giá trị đo thực tế |
| --- | --- |
| OS | `macOS 26.0.1` (Build `25A362`) |
| Architecture | `arm64` |
| CPU | `Apple M1 Pro` — `10` cores (`10` physical / `10` logical) |
| Unified Memory (RAM) | `16 GiB` (`17,179,869,184` bytes) |
| Disk (`/System/Volumes/Data`) | `926 GiB` total · `501 GiB` used (`57%`) · **`387 GiB` available** |

### Khuyến nghị Swarm Concurrency
- **Tối đa `3` active workers đồng thời** (+ `1` passive `@monitor` ở trạng thái `swarm_wait`, không tốn CPU/RAM).
- **Quy tắc RAM (16 GiB):**
  - Không chạy đồng thời >1 suite Playwright Chromium headless cùng Vite production build (chạy Playwright với `workers: 1` hoặc `2`).
  - Batch OCR `Vision` / render `PyMuPDF` tối đa `10–20` PDF/lượt để giữ tổng RAM dưới `~11 GiB`, tránh swap.

---

## 2. Local Toolchain Inventory

### 2.1 Core Runtimes & System CLI

| Tool | Status | Path | Version |
| --- | --- | --- | --- |
| `node` | Installed | `/Users/huy/.local/opt/node-v24.22.3-darwin-arm64/bin/node` | `v24.22.3` |
| `npm` | Installed | `/Users/huy/.local/opt/node-v24.22.3-darwin-arm64/bin/npm` | `11.19.1` |
| `npx` | Installed | `/Users/huy/.local/opt/node-v24.22.3-darwin-arm64/bin/npx` | bundled with npm `11.19.1` |
| `git` | Installed | `/usr/bin/git` | `2.50.1 (Apple Git-155)` |
| `brew` | Installed | `/opt/homebrew/bin/brew` | `Homebrew 7.0.20` |
| `swift` | Installed | `/usr/bin/swift` | `Apple Swift 6.2` (`arm64-apple-macosx26.0`) |
| `clang` | Installed | `/usr/bin/clang` | `Apple clang 17.0.0` |
| `textutil` | Installed | `/usr/bin/textutil` | macOS native (`.doc`/`.docx`/`.rtf` → `txt`/`html`) |
| `zip` / `unzip` | Installed | `/usr/bin/zip`, `/usr/bin/unzip` | `Info-ZIP 3.0` |
| `shasum` | Installed | `/usr/bin/shasum` | `6.02` |
| `rg` | Installed | `/opt/homebrew/bin/rg` | installed |
| `jq` | Installed | `/usr/bin/jq` | installed |
| `gh` | Installed | `/opt/homebrew/bin/gh` | `2.105.0 (2026-11-17)` |
| `agy-fast` CLI | Installed | `/Users/huy/.gemini/config/plugins/agy-fast/dist/mcp-server.mjs` | executable (494,891 B) |

**CLI tools `NOT_FOUND` on default PATH:** `pnpm`, `yarn`, `wrangler`, `cf`, `cloudflared`, `pdftotext`, `pdfinfo`, `tesseract`, `gs`, `qpdf`, `pandoc`, `soffice`. *(Lưu ý: `/opt/homebrew/bin/tiff2pdf` có sẵn qua `libtiff 4.7.2`.)*

### 2.2 Python & Conda Environments

`conda env list` phát hiện 3 môi trường Conda (+ macOS system Python):

| Interpreter | Python Version | Status | Verified PDF / Doc / Image Libraries |
| --- | --- | --- | --- |
| `/opt/miniconda3/bin/python3` *(active `base`)* | `3.14.7` | Default PATH | Không có thư viện PDF/DOCX ngoài stdlib |
| **`/opt/anaconda3/bin/python3`** | **`3.12.4`** | **Khuyến nghị cho W2** | **`fitz` (PyMuPDF `1.28.0` / MuPDF `1.29.0`), `PIL` (Pillow `10.3.0`), `openpyxl`, `lxml`, `bs4`** |
| `/opt/anaconda3/envs/course/bin/python3` | `3.8.20` | Available | `PIL`, `bs4` |
| `/usr/bin/python3` | `3.9.6` | macOS system | stdlib only |

> **Phát hiện quan trọng cho Wave 2:** `/opt/anaconda3/bin/python3` đã cài sẵn **`PyMuPDF 1.28.0` (`fitz`)** và **`Pillow 10.3.0`** — có thể trích xuất text, bounding box, embedded images và crop sơ đồ ML/UML mà **không cần cài package global**. Với `.docx`/`.pptx`, dùng Python stdlib (`zipfile` + `xml.etree.ElementTree`) hoặc macOS `textutil`.

### 2.3 macOS Native `PDFKit` & `Vision` OCR (Verified via `swift -e`)

- `PDFKit`: **AVAILABLE** (`PDFDocument` import & runtime check pass).
- `Vision` (`VNRecognizeTextRequest`, `recognitionLevel = .accurate`): **AVAILABLE** và **hỗ trợ nhận diện tiếng Việt!**
- **LƯU Ý QUAN TRỌNG VỀ LOCALE CODE:** Danh sách ngôn ngữ trả về bởi `supportedRecognitionLanguages()` trên macOS 26.0.1 dùng mã **`vi-VT`** *(không phải `vi-VN`)*:
  - Sample/relevant codes verified: `en-US`, **`vi-VT`**, `fr-FR`, `zh-Hans`, `ja-JP`, `ko-KR`, ... (tổng 30 locales).
  - Các script OCR Swift ở Wave 2 nên truyền `recognitionLanguages = ["vi-VT", "en-US"]` (kiểm tra động `supportedRecognitionLanguages()` trước khi set).

### 2.4 Browsers & Playwright Caches

- **Installed GUI browsers (`/Applications`):**
  - `/Applications/Google Chrome.app`
  - `/Applications/Firefox.app`
  - `/Applications/Safari.app`
  - *(Chromium / Edge: không có trong `/Applications`)*
- **Playwright cache (`~/Library/Caches/ms-playwright`):**
  - `chromium-1255`, `chromium_headless_shell-1255`
  - `firefox-1532`, `firefox-1578`
  - `webkit-2311`, `webkit-2388`, `webkit-2395`
  - `ffmpeg-1011`, `ffmpeg-1013`
  - *Ghi chú:* Khi cài `@playwright/test` ở Wave 1/6, lưu ý pin version tương thích với `chromium-1255` (nếu muốn tái sử dụng cache sẵn có mà không tải lại ~150+ MB) hoặc cho phép tải browser revision khớp version.

---

## 3. Git & GitHub CLI Readiness

- **Workspace Git status:** Trước `W0-ENV` chưa phải Git repository (`fatal: not a git repository`). Đã khởi tạo cục bộ bằng `git init -b main` **sau khi** tạo `.gitignore`; đã xác nhận bằng `git check-ignore -v` và `git status --short --ignored=matching` rằng `CNPM IT3180/`, `ML&DM IT3190/`, `PTTKHT IT3120/` bị ignore (`!!`), `staged_files=0`, **chưa commit** (chờ hoàn tất các worker Wave 0 song song).
- **Global Git config:** `user.name` = `SET`, `user.email` = `SET` *(redacted)*, `init.defaultBranch` = `NOT_SET` (nên luôn truyền `-b main` khi init).
- **GitHub CLI (`gh auth status`, token đã redact):**
  - Host: `github.com`
  - Authenticated account: **`StayCooI`** (`keyring`, active: `true`)
  - Git protocol: `https`
  - Token: `[REDACTED]`
  - Token scopes: `gist`, `read:org`, `repo`, `workflow`
  - Trạng thái remote: **Chưa tạo remote repo, chưa push** (đúng phạm vi Wave 0).

---

## 4. Cloudflare Readiness

### 4.1 CLI & Global npm Check
- `wrangler`: **`NOT_FOUND`** (không có trên `PATH`, `~/.local/bin`, `/opt/homebrew/bin`, hoặc npm global).
- `cf` / `cloudflare`: **`NOT_FOUND`**.
- `cloudflared`: **`NOT_FOUND`**.
- Global npm packages hiện tại: `@openai/codex@0.172.0`, `corepack@0.36.0`, `npm@11.19.1`.
- **Khuyến nghị:** cài `wrangler` dạng project-local devDependency (`npm i -D wrangler`) tại Wave 1/8 để pin version và chạy `npx wrangler deploy --dry-run`.

### 4.2 Environment Variables & Local Config (Presence Only — NO Values Read)

| Biến môi trường / Đường dẫn | Trạng thái |
| --- | --- |
| `CLOUDFLARE_API_TOKEN` | `NOT_SET` |
| `CLOUDFLARE_ACCOUNT_ID` | `NOT_SET` |
| `CLOUDFLARE_EMAIL` | `NOT_SET` |
| `CLOUDFLARE_API_KEY` | `NOT_SET` |
| `CF_API_TOKEN` | `NOT_SET` |
| `CF_ACCOUNT_ID` | `NOT_SET` |
| `R2_ACCESS_KEY_ID` | `NOT_SET` |
| `R2_SECRET_ACCESS_KEY` | `NOT_SET` |
| `~/.wrangler` | `NOT_FOUND` |
| `~/Library/Preferences/.wrangler` | `NOT_FOUND` |
| `~/.config/.wrangler` | `NOT_FOUND` |
| Plugin OAuth accounts (`list_plugin_accounts`) | Không có Cloudflare account kết nối (chỉ có 4 Google Workspace plugins ở trạng thái `not connected`). |

### 4.3 Local Cloudflare Plugin Skill Docs Reviewed

Đường dẫn: `/Users/huy/.gemini/config/plugins/cloudflare/skills/` (26 skills hiện có). Đã đọc trực tiếp:
1. `wrangler/SKILL.md` (75 lines)
2. `frameworks-on-cloudflare/SKILL.md` (36 lines)
3. `workers-best-practices/SKILL.md` (68 lines)
4. `cf-cli/SKILL.md` (lines 1–60/94)

**Điểm cốt lõi áp dụng cho Exam Studio:**
- Dùng **Workers Static Assets** cho dự án mới; **không** dùng Cloudflare Pages template/preset mới.
- Ưu tiên `wrangler.jsonc` với `compatibility_date` ngày hiện tại; chạy `wrangler deploy --dry-run` để kiểm tra build/packaging trước khi deploy thật.
- **Không trộn lẫn `cf` CLI (beta, `cloudflare.config.ts`) và `wrangler` (`wrangler.jsonc`)** trong cùng repo.
- Lưu ý React Router: dùng **client-only React + Vite SPA** với `assets.not_found_handling: "single-page-application"` (không cần Cloudflare Vite full-stack Worker adapter cho pure SPA).
- Nếu bổ sung dynamic Worker script: bật `observability.enabled: true` và `observability.traces.enabled: true`, dùng `wrangler types`, không hardcode secret, không buffer unbounded streams.
- Cho deploy tự động/CI: dùng account-owned scoped `CLOUDFLARE_API_TOKEN` (không dán token vào chat; không dựa vào interactive OAuth `wrangler login`).

### 4.4 Platform Limits & Pricing (Live Check Note for Wave 8)

Tổng hợp từ tài liệu `developers.cloudflare.com` (tra cứu web ngày `2026-12-08`). **Mọi con số pricing/limit phải kiểm tra lại trực tiếp trước khi deploy thật ở Wave 8.**

| Hạng mục | Free Plan | Paid Plan / Overage | Trạng thái xác minh |
| --- | --- | --- | --- |
| **Workers Static Assets — Max size / file** | **`25 MiB`** | **`25 MiB`** | Tra cứu web `2026-12-08` (re-verify W8) |
| **Workers Static Assets — Max files / version** | **`20,000` files** | **`100,000` files** | Tra cứu web `2026-12-08` (re-verify W8) |
| **Workers Static Assets — Request billing** | **Miễn phí / không giới hạn** *(không trừ quota 100k/ngày khi trả trực tiếp static asset)* | Miễn phí cho static asset | Tra cứu web `2026-12-08` (re-verify W8) |
| **Workers dynamic script invocations** | `100,000` req/day *(N/A nếu pure static SPA)* | Trả phí theo request | Tra cứu web `2026-12-08` (re-verify W8) |
| **Workers script size limit** | **NEEDS LIVE CHECK** *(Free truyền thống 3 MiB compressed; snippet trả về 64 MiB cho Worker bundle)* | **NEEDS LIVE CHECK** | **Cần check live W8 nếu thêm Worker code** |
| **SPA fallback routing** | `assets: { directory: "./dist", not_found_handling: "single-page-application" }` | Giống Free | Tra cứu web `2026-12-08` |
| **R2 Standard Storage (Free Tier / tháng)** | **`10 GB-month`** *(không áp dụng Infrequent Access)* | `$0.0185 / GB-month` *(re-verify W8)* | Tra cứu web `2026-12-08` (re-verify W8) |
| **R2 Class A Ops (writes/lists)** | **`1,000,000` / tháng** | `$4.50 / 1M` *(re-verify W8)* | Tra cứu web `2026-12-08` (re-verify W8) |
| **R2 Class B Ops (reads)** | **`10,000,000` / tháng** | `$0.36 / 1M` *(re-verify W8)* | Tra cứu web `2026-12-08` (re-verify W8) |
| **R2 Data Egress & Deletes** | **Miễn phí (`$0`)** | **Miễn phí (`$0`)** | Tra cứu web `2026-12-08` |
| **R2 Payment Method (Card)** | **BẮT BUỘC gắn thẻ tín dụng/ghi nợ** để kích hoạt R2 (KYC / phòng lạm dụng & overage), không bị trừ tiền nếu trong Free Tier | Bắt buộc | Tra cứu web `2026-12-08` — **cần xác nhận tài khoản user trước W8** |

### 4.5 Raw Source Material Size Check vs 25 MiB Limit (Read-Only Snapshot)

- Tổng số file (trừ `.DS_Store`): **`141` files** (~`245 MB` on disk):
  - `CNPM IT3180/`: `83` files (`150M`)
  - `ML&DM IT3190/`: `20` files (`55M`)
  - `PTTKHT IT3120/`: `38` files (`40M`)
- **Top 5 file lớn nhất:**
  1. `19,509,025` B (`18.61 MiB`) — `CNPM IT3180/Đáp án quiz hàng tuần.pdf`
  2. `19,140,230` B (`18.25 MiB`) — `CNPM IT3180/Tổng hợp quiz/Công-nghệ-phần-mềm-quiz-LMS-kì-20242-VN.pdf`
  3. `10,548,200` B (`10.06 MiB`) — `CNPM IT3180/Đề thi/Công nghệ phần mềm - quiz LMS.pdf`
  4. `7,593,194` B (`7.24 MiB`) — `CNPM IT3180/Slide/IT3180_Pr11_Prj-C9-P1_final.pdf`
  5. `6,119,252` B (`5.84 MiB`) — `CNPM IT3180/Đề thi/Công nghệ phần mềm - quiz 100 câu.pdf`
- **Nhận xét:** Mọi file đơn lẻ hiện đều **`< 25 MiB`** *(chi tiết file bên trong archive nếu có do `W0-SRC` kiểm tra)*. Tuy nhiên tổng dung lượng ~245 MB và yêu cầu quản trị bản quyền/gỡ bỏ nhanh vẫn khiến **R2** vượt trội hơn việc nhồi PDF vào static bundle.

---

## 5. Concrete Deployment Architecture Options

### Option A — App Shell on Workers Static Assets + Approved PDFs on Cloudflare R2 *(Recommended)*
- **Workers Static Assets (`wrangler.jsonc`):**
  ```jsonc
  {
    "name": "exam-studio",
    "compatibility_date": "2026-12-08",
    "assets": {
      "directory": "./dist",
      "not_found_handling": "single-page-application"
    }
  }
  ```
  Chứa app shell (HTML/CSS/JS), KaTeX fonts, `pdfjs-dist` worker, 3 JSON subject packs (`it3190`, `it3180`, `it3120`), và hình vẽ ML/UML đã crop & nén (`public/figures/`).
- **Cloudflare R2 Bucket (chỉ file có `publicationStatus: APPROVED_*`):**
  - Object key chuẩn hóa ASCII: `materials/<subjectId>/<sha256-12>-<slug>.<ext>`.
  - Hỗ trợ `HTTP Range` (`206 Partial Content`) cho PDF.js đọc từng trang file ~18.6 MiB mà không tải hết vào RAM.
  - Cấu hình CORS chặt cho domain Exam Studio + `Cache-Control: public, max-age=604800, immutable` (vì key chứa hash `sha256-12`).
  - Gỡ/redact 1 file chỉ cần xóa object trên R2 + cập nhật manifest, không cần upload lại toàn bộ tài sản.
- **Điều kiện:** tài khoản Cloudflare có gắn thẻ thanh toán để bật R2 (0 đồng trong hạn mức 10 GB-month).

### Option B — Pure Workers Static Assets *(Zero-Card Fallback)*
- Host app shell + JSON subject packs + hình vẽ ML/UML tối ưu trên **Workers Static Assets** (không cần R2, không cần thẻ thanh toán).
- Với PDF gốc:
  - Mặc định **không** đóng gói file `PENDING_OWNER_REVIEW` / `HOLD_PRIVACY` → PDF viewer hiển thị trạng thái quyền công bố rõ ràng + hướng dẫn người dùng mở bản PDF cá nhân qua **Local Custom PDF Uploader (IndexedDB)**.
  - Chỉ đưa vào `dist/materials/` những PDF `< 25 MiB` đã được chủ dự án phê duyệt phát hành công khai tường minh (nếu không bật R2).

### Local Development Read-Only Middleware (Mandatory for Waves 1–7)
- Plugin Vite trong `vite.config.ts` (`configureServer` / `configurePreviewServer`) phục vụ read-only endpoint `/local-materials/<materialId>` đọc trực tiếp từ 3 thư mục gốc dựa trên bảng map của `SOURCE-INVENTORY.json`.
- **Lợi ích:** không copy 245 MB vào `public/`, `dist/` production tuyệt đối sạch PDF chưa duyệt, hỗ trợ `HTTP Range` (`206`) để QA local test PDF.js chuẩn xác.
- **Bảo mật dev middleware:** chỉ nhận `materialId` nằm trong whitelist, resolve path tuyệt đối & kiểm tra prefix chống path traversal, trả `405` cho non-GET/HEAD.

### Local Custom PDF Upload (All Environments)
- Người dùng kéo-thả/chọn PDF cá nhân → lưu **duy nhất trong browser IndexedDB (Dexie)** dạng `Blob`.
- **Tuyệt đối không upload lên Cloudflare / R2 / bất kỳ máy chủ nào.**

---

## 6. Blockers & Pre-Wave-8 Action Items

| Mức độ | Hạng mục | Ảnh hưởng | Hành động cần thiết |
| --- | --- | --- | --- |
| Non-blocking W0–W7 / **Blocks W8 Live Deploy** | `CLOUDFLARE_API_TOKEN` & `CLOUDFLARE_ACCOUNT_ID` đang `NOT_SET` | Chưa thể deploy live lên Cloudflare | Chủ dự án cấp scoped API token + account ID (hoặc tự chạy `wrangler login` trên máy) khi tới Wave 8. |
| Non-blocking W0–W7 / **Blocks W8 R2** | Chưa xác nhận thẻ thanh toán kích hoạt R2 | Không thể tạo R2 bucket nếu chưa bật billing | Chọn Option A (bật R2 free tier) hoặc Option B (pure Static Assets). |
| Non-blocking W0–W7 / **Blocks Public PDF Hosting** | 141 file nguồn chưa được duyệt quyền công bố | Chỉ được publish metadata/câu hỏi tổng hợp, giữ PDF ở local | Chủ dự án duyệt `docs/content/PUBLICATION-REVIEW.md` sau `W0-SRC`. |
| Non-blocking | `wrangler` chưa cài trên máy | Chưa chạy được `wrangler deploy --dry-run` ngay lúc này | Cài `npm i -D wrangler` khi scaffold ở Wave 1 hoặc Wave 8. |
| Ready | GitHub CLI đã đăng nhập (`StayCooI`) | Sẵn sàng nếu chủ dự án muốn tạo remote & push | Chờ chủ dự án phê duyệt tường minh trước khi tạo repo/push. |
