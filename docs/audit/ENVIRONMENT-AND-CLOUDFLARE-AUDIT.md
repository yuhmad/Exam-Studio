# Environment, GitHub & Cloudflare Readiness Audit (v1.1.0 Refresh)

- **Baseline Audit Timestamp (UTC):** `2026-12-08T20:22:33Z` (`W0-ENV`)
- **v1.1 Refresh Timestamp (UTC):** `2026-12-09T11:24:00Z` (Wave F5/F7 on `release/v1.1.0-integration`, post-F0 merge `05edfb4`)
- **Workspace Path (`pwd`):** `/Users/huy/Documents/Web ôn thi/Exam Web`
  - **Unicode Note:** macOS APFS dùng chuẩn **NFD** cho thư mục `ôn` (`o` + `\u0302`). Mọi script Node/Python giữ nguyên bytes path khi mở tệp trên disk và chỉ normalize `NFC` khi hiển thị/so khớp ID.
- **Security Note:** Audit này **KHÔNG** trích xuất credential từ macOS Keychain, browser profiles hay dự án khác; **KHÔNG** đọc nội dung tệp OAuth token hay `.env`; **KHÔNG** in giá trị secret/token, account ID đầy đủ, hoặc PII cá nhân.

---

## 1. Hardware & Operating System

| Thuộc tính | Giá trị đo thực tế |
| --- | --- |
| OS | `macOS 26.0.1` (Build `25A362`) |
| Architecture | `arm64` |
| CPU | `Apple M1 Pro` — `10` cores (`10` physical / `10` logical) |
| Unified Memory (RAM) | `16 GiB` (`17,179,869,184` bytes) |
| Disk (`/System/Volumes/Data`) | `926 GiB` total · `501 GiB` used (`57%`) · `387 GiB` available *(W0 snapshot)* |

**Local Heavy Tool Throttle (`ADR-007`):** Suy luận LLM chạy trên cloud có thể song song hóa cao (`8–12+` workers), nhưng các tiến trình cục bộ nặng (Apple Vision OCR hàng loạt, render PDF DPI cao, Playwright Chromium, `vite build` production) giới hạn tối đa **`<= 2`** tiến trình đồng thời để giữ RAM `<= ~11–12 GiB` tránh swap.

---

## 2. Local Toolchain Inventory

### 2.1 Core Runtimes & CLI

| Tool | Status | Version / Note |
| --- | --- | --- |
| `node` | Installed | `v24.22.3` (`/Users/huy/.local/opt/node-v24.22.3-darwin-arm64/bin/node`) |
| `npm` / `npx` | Installed | `11.19.1` |
| `wrangler` *(project-local)* | **Installed (`devDependencies`)** | **`4.172.0`** (`npx --no-install wrangler --version`; update `4.172.1` available; **không** cài global trên `PATH`) |
| `cf` CLI | `NOT_INSTALLED` | Không cài — không trộn lẫn `cf` CLI với `wrangler` (`ADR-001`) |
| `cloudflared` | `NOT_INSTALLED` | Không bắt buộc cho Workers Static Assets |
| `git` | Installed | `2.50.1 (Apple Git-155)` |
| `gh` | Installed | `2.105.0 (2026-11-17)` |
| `swift` | Installed | `Apple Swift 6.2` (`PDFKit` + `Vision` OCR; locale tiếng Việt **`vi-VT`**) |
| `textutil` | Installed | macOS native (`.doc`/`.docx`/`.rtf` → `txt`/`html`) |
| `rg` / `jq` / `zip` / `unzip` / `shasum` | Installed | Sẵn sàng |
| `/opt/anaconda3/bin/python3` | Installed | `3.12.4` (`PyMuPDF 1.28.0`, `Pillow 10.3.0`, `openpyxl`, `lxml`, `bs4`) |

**CLI `NOT_FOUND` trên default `PATH`:** `pnpm`, `yarn`, `wrangler` (global), `cf`, `cloudflared`, `pdftotext`, `pdfinfo`, `tesseract`, `gs`, `qpdf`, `pandoc`, `soffice`.

### 2.2 Browser Availability Snapshot (v1.1, đối chiếu QA #8 & #20)

- **Chromium:** Khả dụng qua `/Applications/Google Chrome.app` **`v159.0.8154.59`** (được `playwright.config.ts` tự động nhận diện).
- **Playwright WebKit:** Ban đầu chưa có trong cache tại Phase 1 (#8); đã được QA cài đặt tại Step 2 (#20) — **WebKit 27.2** (`playwright webkit v2388`, `319M`) tại `/Users/huy/Library/Caches/ms-playwright/webkit-2388` (+ `ffmpeg-1013`).
- **Native Safari / `safaridriver`:** `/Applications/Safari.app` `v26.0.1` có mặt nhưng `AllowRemoteAutomation` chưa bật. *(Trong báo cáo QA, luôn tách bạch engine Playwright WebKit 27.2 với native `Safari.app` `26.0.1`.)*

---

## 3. Git & GitHub CLI Readiness

- **Active integration branch:** `release/v1.1.0-integration` @ `05edfb46a977449fb22b3c692ffab804098ab7a9` (`05edfb4`).
- **Preservation checkpoints (không ghi đè):**
  - `checkpoint/v1.0.0-pre-ux-redesign` (tag `checkpoint-v1.0.0-pre-ux-redesign`) → `498a842`
  - `checkpoint/v1.1-swarm-a-ux` (tag `checkpoint-v1.1-swarm-a-ux`) → `4f47293` (`main`)
  - `checkpoint/v1.1-swarm-b-content` (tag `checkpoint-v1.1-swarm-b-content`) → `697030d` (`feature/content-completion`, worktree B)
- **Raw source isolation:** `git ls-files "CNPM IT3180" "ML&DM IT3190" "PTTKHT IT3120"` = **`0` files** (đã chặn bởi `.gitignore`).
- **GitHub CLI (`gh auth status`, token đã redact):**
  - Host: `github.com`
  - Status: **`AUTHENTICATED`**
  - Account username: **`StayCooI`** (`keyring`, active: `true`)
  - Protocol: `https`
  - Token: `[REDACTED]` *(scopes: `gist`, `read:org`, `repo`, `workflow`)*
- **Git remotes (`git remote -v`):** **Trống** (chưa tạo remote repository, chưa push; cần xác nhận tường minh của chủ dự án).

---

## 4. Cloudflare Authentication & Environment Presence

| Kiểm tra / Biến môi trường | Trạng thái (`2026-12-09`) |
| --- | --- |
| `npx --no-install wrangler whoami` | **`NOT_AUTHENTICATED`** (`Please run wrangler login`) |
| `CLOUDFLARE_API_TOKEN` | `NOT_SET` |
| `CLOUDFLARE_ACCOUNT_ID` | `NOT_SET` |
| `CLOUDFLARE_EMAIL` | `NOT_SET` |
| `CLOUDFLARE_API_KEY` | `NOT_SET` |
| `CF_API_TOKEN` | `NOT_SET` |
| `CF_ACCOUNT_ID` | `NOT_SET` |
| `GH_TOKEN` | `NOT_SET` *(auth dùng `gh` keyring)* |
| `GITHUB_TOKEN` | `NOT_SET` |
| Repo `.env*` files | Chỉ có `.env.example` *(không có `.env` thật; không đọc nội dung secret)* |
| Plugin OAuth (`list_plugin_accounts`) | Không có Cloudflare account kết nối (chỉ có 4 Google Workspace plugins `not connected`) |

**Kết quả Gate F7:** **BLOCKED** — chưa thể deploy live lên Cloudflare hoặc tạo/kích hoạt R2 cho tới khi chủ dự án tự đăng nhập (`npx wrangler login`) hoặc cung cấp scoped Account API Token qua biến môi trường shell/CI và xác nhận phương án triển khai.

---

## 5. Cloudflare Platform Limits & Pricing Matrix (Live Check `2026-12-09`)

Nguồn đối chiếu: tài liệu `developers.cloudflare.com` (tra cứu trực tiếp ngày `2026-12-09`) và Cloudflare plugin skills cục bộ (`/Users/huy/.gemini/config/plugins/cloudflare/skills/`, bản `2026-12-03`). **Luôn re-verify trang pricing/limits chính thức trước khi bật tài khoản trả phí hoặc gắn thẻ R2.**

| Hạng mục | Free Plan | Paid Plan / Overage | Ghi chú kỹ thuật cho Exam Studio |
| --- | --- | --- | --- |
| **Workers Static Assets — Max size / file** | **`25 MiB`** (`26,214,400 B`) | **`25 MiB`** (`26,214,400 B`) | 100% file nguồn duy nhất (`140/140`) đều `< 25 MiB` (lớn nhất `18.61 MiB`). |
| **Workers Static Assets — Max files / version** | **`20,000` files** | **`100,000` files** | App v1.1 có `724` files (`3.6%` Free); giả định tối đa Option B+ (`+139` PDF) là `863` files (`4.3%` Free). |
| **Workers Static Assets — Total asset size cap** | Không công bố giới hạn tổng tách biệt ngoài giới hạn từng file & số file | Giống Free | Giới hạn kích thước *Worker script bundle* là hạn mức riêng (chỉ áp dụng cho `worker/index.ts`, ~1–2 KiB). |
| **Workers Static Assets — Static request billing** | **Miễn phí & không giới hạn** *(unmetered khi khớp trực tiếp static asset)* | Miễn phí cho static asset | Với `not_found_handling: "none"` và `run_worker_first` mặc định `false`, mọi file tồn tại trong `dist/` bỏ qua Worker (**0 invocations**). |
| **Workers Dynamic Script invocations** | **`100,000` req/day** | Workers Paid (`$5/mo` + usage) | `worker/index.ts` chỉ chạy trên request **không khớp** static file (SPA deep-link hoặc 404). Cảnh báo: nếu dùng `run_worker_first` và vượt Free quota sẽ trả **`429 Too Many Requests`** thay vì fallback static. |
| **Workers Static Assets — HTTP Range (`206`)** | **KHÔNG hỗ trợ native** (trả **`200 OK`** toàn file, không có `Accept-Ranges` / `Content-Range`) | Giống Free | Trade-off lớn nhất của Option B+. PDF.js vẫn render được qua `200 OK` nhưng tải trọn file (tối đa `18.61 MiB`). Muốn native `206` phải dùng **Option A (R2)** hoặc Worker stream slicing (`run_worker_first`, tốn invocation, lưu ý giới hạn RAM Worker `128 MiB`). |
| **Workers Static Assets — `_headers`** | Áp dụng cho asset trả trực tiếp từ tầng static | Giống Free | **KHÔNG** tự động áp dụng cho response do Worker script tự tạo — `worker/index.ts` đã gắn tường minh các security header & `Cache-Control` cho fallback `/index.html` và response `404`. |
| **Workers Free — Yêu cầu thẻ thanh toán** | **Không yêu cầu thẻ** | Bắt buộc | Phù hợp cho Option B & Option B+. |
| **R2 Standard Storage (Free Tier / tháng)** | **`10 GB-month`** *(không gồm Infrequent Access)* | **`$0.015 / GB-month`** *(đã cập nhật từ mức `$0.0185` ghi ở v1.0 audit — re-verify trước khi bật billing)* | Toàn kho `140` file unique = `0.24 GiB` (`~2.4%` Free Tier). |
| **R2 Class A Ops (PUT / LIST)** | **`1,000,000` / tháng** | `$4.50 / 1M` | Upload 140 file ≈ 140 Class A ops. |
| **R2 Class B Ops (GET / HEAD)** | **`10,000,000` / tháng** | `$0.36 / 1M` | Gắn custom domain để tận dụng edge cache (`immutable`), giảm lượt đọc về R2. |
| **R2 Egress & Deletes** | **`$0.00` (miễn phí)** | **`$0.00` (miễn phí)** | Không tính phí băng thông tải PDF. |
| **R2 — Yêu cầu thẻ thanh toán** | **BẮT BUỘC gắn thẻ tín dụng/ghi nợ** để kích hoạt (KYC & overage) | Bắt buộc | Không trừ tiền nếu nằm trong Free Tier, nhưng **không tự kích hoạt** khi chưa được chủ dự án phê duyệt. |

### 5.1 So sánh 3 phương án kiến trúc (Option B vs Option B+ vs Option A)

| Tiêu chí | Option B — App Only *(Mặc định khi `approved = 0`)* | Option B+ — Workers Static Assets + Approved PDFs | Option A — Workers Static Assets + R2 Custom Domain |
| --- | --- | --- | --- |
| **Trạng thái khả dụng ngay sau khi có CF auth** | **Khả dụng ngay** *(không chứa PDF gốc)* | Chờ chủ dự án duyệt & clear PII (`>= 1` PDF) | Chờ chủ dự án duyệt, clear PII & kích hoạt R2 |
| **Yêu cầu thẻ thanh toán** | **Không** (`$0`) | **Không** (`$0`) | **Có** (`$0` trong Free Tier 10 GB-mo) |
| **Số file / dung lượng ước tính** | `724` files / `42.47 MiB` | Tối đa `863` files / `~287.25 MiB` *(nếu duyệt cả 139 PDF unique; `855` files / `~272.46 MiB` trừ 8 `HOLD_PRIVACY`)* | App `724` files (`42.47 MiB`) + R2 tối đa `139` PDF (`244.78 MiB`) |
| **HTTP `206 Partial Content` (PDF.js)** | N/A *(IndexedDB local blob)* | **Không native** (`200 OK` full-file; lưu ý 2 file quiz `18.61` & `18.25 MiB` trên mobile) | **Có native** (`Accept-Ranges: bytes`, `Content-Range`, edge-cached) |
| **CORS** | Không cần (same-origin) | Không cần (same-origin, `VITE_MATERIALS_BASE_URL=/`) | Cần cấu hình CORS `GET`/`HEAD` + expose `Content-Range` trên R2 bucket |
| **Gỡ bỏ / takedown 1 PDF** | N/A | Bỏ duyệt manifest → rebuild/re-stage → `wrangler deploy` + purge URL cache | `upload-r2-materials.mjs --takedown` + purge URL cache (không cần rebuild SPA ngay, sau đó cập nhật manifest) |
| **Original Exam Viewer (F1) trên production** | Hiện trạng thái `RESTRICTED` + nạp PDF cá nhân qua IndexedDB | Mở trực tiếp các PDF đã duyệt; PDF chưa duyệt vẫn `RESTRICTED` + IndexedDB | Mở trực tiếp (streaming `206`) các PDF đã duyệt; PDF chưa duyệt vẫn `RESTRICTED` + IndexedDB |

---

## 6. Actual Source & Build Footprint (`2026-12-09`)

### 6.1 Ba thư mục tài liệu gốc (Strictly Read-Only, ngoài Git)

| Thư mục gốc | Số tệp *(+`.DS_Store`)* | Định dạng | Tổng bytes | MiB | MB |
| --- | ---: | --- | ---: | ---: | ---: |
| `CNPM IT3180/` | `83` *(+1)* | `83` `.pdf` | `157,338,301` | `150.05` | `157.34` |
| `ML&DM IT3190/` | `20` *(+1)* | `20` `.pdf` | `57,809,575` | `55.13` | `57.81` |
| `PTTKHT IT3120/` | `38` *(+1)* | `37` `.pdf` + `1` `.docx` | `42,162,849` | `40.21` | `42.16` |
| **Tổng cộng** | **`141`** *(+3 = 144)* | **`140` `.pdf` + `1` `.docx`** | **`257,310,725`** | **`245.39`** | **`257.31`** |

- **Unique (`140` files):** `256,686,739 B` (`244.80 MiB`) — gồm `139` `.pdf` (`256,671,325 B` / `244.78 MiB`) + `1` `.docx` (`15,414 B` / `0.01 MiB`).
- **Duplicate alias (`1` file):** `it3180-mat-069` → `it3180-mat-060` (`623,986 B` / `0.60 MiB`, SHA-256 `a71e4d298d65...`).
- **Theo trạng thái manifest:**
  - `PENDING_OWNER_REVIEW` / `CLEAN`: `110` files — `147,192,331 B` (`140.37 MiB`)
  - `PENDING_OWNER_REVIEW` / `NEEDS_MANUAL_REVIEW`: `22` files — `93,985,877 B` (`89.63 MiB`)
  - `HOLD_PRIVACY` / `REDACTION_REQUIRED`: `8` files — `15,508,531 B` (`14.79 MiB`)
  - `DUPLICATE_ALIAS` / `NEEDS_MANUAL_REVIEW`: `1` file — `623,986 B` (`0.60 MiB`)

### 6.2 Top 5 tệp đơn lẻ lớn nhất (100% `< 25 MiB`)

| # | Material ID | Bytes | MiB | Trạng thái / PII | Mô tả |
| ---: | --- | ---: | ---: | --- | --- |
| 1 | `it3180-mat-064` | `19,509,025` | **`18.61`** | `PENDING_OWNER_REVIEW` / `NEEDS_MANUAL_REVIEW` | Đáp án Quiz LMS hàng tuần (42 quiz, 275 trang — bản gốc) |
| 2 | `it3180-mat-061` | `19,140,230` | **`18.25`** | `PENDING_OWNER_REVIEW` / `NEEDS_MANUAL_REVIEW` | Tổng hợp Quiz LMS kì 20242 (41 quiz, 254 trang) |
| 3 | `it3180-mat-073` | `10,548,200` | `10.06` | `PENDING_OWNER_REVIEW` / `NEEDS_MANUAL_REVIEW` | Quiz LMS hàng tuần (bản nén của `it3180-mat-064`) |
| 4 | `it3180-mat-058` | `7,593,194` | `7.24` | `PENDING_OWNER_REVIEW` / `CLEAN` | Slide Pr11: Kiểm thử phần mềm (phần 1) |
| 5 | `it3180-mat-071` | `6,119,252` | `5.84` | `PENDING_OWNER_REVIEW` / `NEEDS_MANUAL_REVIEW` | Quiz ôn tập tổng hợp 100 câu kì 20231 |

### 6.3 Kiểm kê tệp DOCX

- Tổng số tệp `.doc`/`.docx`: **`1`** tệp duy nhất — **`it3120-mat-013`** (`PTTKHT IT3120/Slide/NoiDungBaoCaoBTL.docx`, `15,414 B` / `0.01 MiB`, `SYLLABUS_OR_ADMIN`, `PENDING_OWNER_REVIEW` / `CLEAN`, **`0`** câu hỏi/đề thi tham chiếu).
- Chính sách: **không** chuyển đổi DOCX → PDF lúc này; chỉ chuyển đổi sang bản PDF sạch đặt ngoài thư mục gốc và cập nhật SHA-256 trong manifest **sau khi** chủ dự án phê duyệt phát hành `it3120-mat-013`. (`scripts/stage-static-materials.mjs` mặc định từ chối mọi tệp không phải `.pdf`.)

### 6.4 Dung lượng `public/` và `dist/` (Pre-merge v1.0 vs Swarm B v1.1 `697030d`)

| Thư mục | Pre-merge `main` | v1.1 (`697030d` / merged `05edfb4`) | Tệp lớn nhất (v1.1) |
| --- | --- | --- | --- |
| `public/figures/` | `460` PNG (`23.84 MiB`) | **`500` PNG** (`28,001,698 B` / **`26.70 MiB`**; `+40` `v11-*`) | `0.95 MiB` (`it3180-fig-m76-p09-02.png`) |
| `public/packs/` | `27` JSON (`7.71 MiB`) | **`27` JSON** (`10,832,946 B` / **`10.33 MiB`**) | `5.73 MiB` (`it3180/questions.json`) |
| `public/` tổng | `489` files (`31.55 MiB`) | `529` files (`37.04 MiB`) *(+`.assetsignore` = `530`)* | `5.73 MiB` |
| `dist/` | `686` files (`37.01 MiB`) | **`724` files** (`44,530,483 B` / **`42.47 MiB`**) | `5.73 MiB` |

---

## 7. Blockers & Guardrails Summary

- **Dev/prod separation (đã siết chặt ở Wave F5):**
  - `scripts/vite-local-materials.ts`: không bao giờ copy file gốc vào `dist/`; tôn trọng `VITE_ENABLE_LOCAL_MATERIALS=false` trên cả dev lẫn preview server; khóa `/local-materials/by-path/` mặc định (`403`, chỉ bật khi opt-in tường minh qua `VITE_ALLOW_LOCAL_MATERIALS_BY_PATH=true`).
  - `worker/index.ts` + `wrangler.jsonc` (`not_found_handling: "none"`): asset hợp lệ đi thẳng Static Assets (`0` Worker invocations); mọi đường dẫn thiếu dưới `/materials/*`, `/packs/*`, `/figures/*`, `/assets/*`, `/local-materials/*` trả `404` `text/plain` (không bao giờ trả `index.html`, kể cả truy cập trực tiếp có `Sec-Fetch-Mode: navigate`).
  - `src/core/engine/packLoader.ts`, `scripts/upload-r2-materials.mjs`, và `scripts/stage-static-materials.mjs`: cùng áp dụng allowlist kép **`publicationStatus ∈ {APPROVED_PUBLIC, APPROVED_OPEN_LICENSE}`** **VÀ** **`piiStatus ∈ {CLEAN, REDACTED_VERIFIED}`**.
  - `scripts/check-dist-hygiene.mjs` + `public/.assetsignore`: chặn PDF chưa duyệt, Office docs, `.env`, key, source maps, `/Users/`, `dist/local-materials/`, email/MSSV thô, file `> 25 MiB` hoặc `> 20,000` files.
- **Blockers ngoài phạm vi kỹ thuật (không được tự vượt qua):**
  1. **G-F6 (`BLOCKED`):** `0/141` tài liệu gốc được phê duyệt (`132 PENDING_OWNER_REVIEW`, `8 HOLD_PRIVACY`, `1 DUPLICATE_ALIAS`), xem [OWNER-AUTHORIZATION-REQUIRED.md](../deployment/OWNER-AUTHORIZATION-REQUIRED.md).
  2. **G-F7 (`BLOCKED`):** Cloudflare `NOT_AUTHENTICATED` (`CLOUDFLARE_API_TOKEN` / `CLOUDFLARE_ACCOUNT_ID` `NOT_SET`), chưa có quyết định thẻ thanh toán R2, và chưa có phê duyệt tạo/push GitHub remote cho tài khoản `StayCooI`.
