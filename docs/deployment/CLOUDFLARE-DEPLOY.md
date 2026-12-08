# Cloudflare Production Deployment Runbook — Exam Studio v1.0.0

Tài liệu vận hành đầy đủ cho việc triển khai **Exam Studio v1.0.0 (Final Exam Edition)** lên **Cloudflare Workers Static Assets** và (tùy chọn) **Cloudflare R2** cho các tài liệu PDF gốc đã được phê duyệt quyền công bố.

> **Lưu ý kiến trúc (`ADR-001`):** Sử dụng **Cloudflare Workers Static Assets** (`wrangler.jsonc`, `not_found_handling: "single-page-application"`). **Không** dùng Cloudflare Pages preset cho dự án mới và **không** trộn lẫn `cf` CLI (beta) với `wrangler` trong cùng repository.

> **Lưu ý bảo mật:** Tuyệt đối **không** lưu API token, mật khẩu hay private URL vào Git, `wrangler.jsonc`, `.env.example`, log hoặc mã nguồn client (`VITE_*`). Truyền `CLOUDFLARE_API_TOKEN` và `CLOUDFLARE_ACCOUNT_ID` qua biến môi trường shell hoặc CI secrets.

---

## 1. Tổng quan Kiến trúc Triển khai

| Phương án | Thành phần | Khi nào chọn | Yêu cầu thẻ thanh toán |
| --- | --- | --- | --- |
| **Option A *(Khuyến nghị)*** | **Workers Static Assets** (SPA, KaTeX, PDF.js worker, JSON packs, `public/figures/`) + **Cloudflare R2** (chỉ PDF `APPROVED_PUBLIC` / `APPROVED_OPEN_LICENSE`) | Chủ dự án muốn công khai một số/toàn bộ PDF đã duyệt bản quyền & sạch PII, cần HTTP `206` Range cho PDF.js và gỡ/thay từng file nhanh không cần rebuild app. | **Có** (Cloudflare bắt buộc gắn thẻ tín dụng/ghi nợ để kích hoạt R2 ngay cả khi dùng trong Free Tier 10 GB-month). |
| **Option B *(Zero-Card Fallback)*** | **Pure Workers Static Assets** (chỉ app shell + JSON subject packs + hình vẽ ML/UML tối ưu) | Chưa kích hoạt R2 hoặc chưa duyệt phân phối công khai PDF gốc. UI hiển thị trạng thái quyền công bố minh bạch; sinh viên vẫn xem được PDF cá nhân qua **Local Custom PDF Uploader (IndexedDB, không upload mạng)**. | **Không** (Workers Free plan). |

---

## 2. Điều kiện tiên quyết & Pre-Deploy Checklist

1. **Runtime cục bộ:** `Node >= 22.13.0`, đã chạy `npm ci` (hoặc `npm install`), `wrangler` được cài **project-local** trong `devDependencies` (`npx wrangler --version`).
2. **Xác thực Cloudflare (scoped API token — không dán token vào chat/log):**
   - Tạo **Account API Token** có quyền tối thiểu:
     - `Workers Scripts: Edit`
     - `Account Settings: Read`
     - `Workers R2 Storage: Edit` *(chỉ cần nếu dùng Option A)*
     - `Zone / DNS: Edit` và `Cache Purge: Purge` *(chỉ cần nếu gắn custom domain & purge cache)*
   - Export trong shell hoặc CI secret:
     ```bash
     export CLOUDFLARE_ACCOUNT_ID="<your-account-id>"
     export CLOUDFLARE_API_TOKEN="<your-scoped-token>"
     ```
   - Kiểm tra trạng thái có mặt (KHÔNG in giá trị token):
     ```bash
     node -e 'console.log({ CLOUDFLARE_API_TOKEN: process.env.CLOUDFLARE_API_TOKEN ? "SET" : "NOT_SET", CLOUDFLARE_ACCOUNT_ID: process.env.CLOUDFLARE_ACCOUNT_ID ? "SET" : "NOT_SET" })'
     npx wrangler whoami
     ```
3. **Phê duyệt quyền công bố & PII:**
   - Kiểm tra `docs/content/PUBLICATION-REVIEW.md` và `docs/content/PUBLICATION-MANIFEST.json`.
   - Mặc định **default-deny**: mọi tệp ở trạng thái `PENDING_OWNER_REVIEW`, `HOLD_PRIVACY`, `REDACTION_REQUIRED`, `HOLD_COPYRIGHT`, `LOCAL_ONLY` đều bị giữ ngoài Git, ngoài `dist/`, và bị `scripts/upload-r2-materials.mjs` từ chối upload.
4. **Cổng chất lượng bắt buộc (local verify gate trước deploy):**
   ```bash
   npm run typecheck
   npm run lint
   npm run check:tokens
   npm run validate:content
   npm test
   ```

---

## 3. Triển khai Workers Static Assets (SPA + Subject Packs)

### 3.1 Cấu hình `wrangler.jsonc` & `public/_headers`
- `wrangler.jsonc` phục vụ thư mục `./dist` với `not_found_handling: "single-page-application"` để mọi route `BrowserRouter` (`/subject/it3190/practice`, `/subject/it3180/exams/...`, `/guide`, `/settings`) trả về `index.html` cleanly (HTTP 200).
- Vite tự động copy `public/_headers` vào `dist/_headers` khi build, áp dụng:
  - Header bảo mật: `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `X-Frame-Options: SAMEORIGIN`, `Permissions-Policy`.
  - Cache dài hạn (`max-age=31536000, immutable`) cho `/assets/*` và `/figures/*`.
  - Cache ngắn có revalidation (`max-age=300, must-revalidate`) cho `/packs/*` JSON để cập nhật đáp án/manifest/takedown phản ánh nhanh.
  - `max-age=0, must-revalidate` cho `/index.html`.

### 3.2 Build Production
- **Option B (không host PDF R2):**
  ```bash
  VITE_APP_ENV=production VITE_ENABLE_LOCAL_MATERIALS=false npm run build
  ```
- **Option A (có R2 custom domain — KHÔNG có dấu `/` ở cuối URL):**
  ```bash
  VITE_APP_ENV=production \
  VITE_ENABLE_LOCAL_MATERIALS=false \
  VITE_MATERIALS_BASE_URL="https://materials.your-domain.example" \
  npm run build
  ```

### 3.3 Kiểm tra `dist/` sạch trước khi đóng gói
Đảm bảo **không** có file PDF gốc chưa duyệt lọt vào `dist/` và mọi asset đơn lẻ đều `< 25 MiB`:
```bash
find dist -type f \( -iname '*.pdf' -o -iname '*.docx' \) -print
find dist -type f -size +25M -print
test -f dist/_headers && echo "_headers OK"
```
Cả hai lệnh `find` phải trả về rỗng (trừ khi chủ dự án chủ động phê duyệt đưa PDF `< 25 MiB` theo Option B).

### 3.4 Dry-Run & Deploy Live
```bash
# 1. Luôn chạy dry-run kiểm tra đóng gói trước
npm run cf:deploy:dry-run

# 2. Deploy live lên Cloudflare Workers Static Assets
npx wrangler deploy
```
*(Lưu ý: với Workers Static Assets có thay đổi cần preview trước khi ra production, có thể dùng `npx wrangler versions upload` để lấy preview URL kiểm thử, sau đó `npx wrangler versions deploy`.)*

### 3.5 Gắn Custom Domain cho SPA
- Trong **Cloudflare Dashboard → Workers & Pages → `exam-studio` → Settings → Domains & Routes → Add → Custom Domain**, nhập ví dụ `exam.your-domain.example` (zone DNS phải nằm trên cùng tài khoản Cloudflare).
- Hoặc khai báo trong `wrangler.jsonc`:
  ```jsonc
  "routes": [
    { "pattern": "exam.your-domain.example", "custom_domain": true }
  ]
  ```
- Cloudflare tự cấp TLS certificate và tạo bản ghi DNS phù hợp.

---

## 4. Thiết lập Cloudflare R2 (Tùy chọn — Chỉ cho PDF Đã Duyệt)

> **Điều kiện thẻ thanh toán:** R2 miễn phí trong hạn mức `10 GB-month` / `1M` Class A / `10M` Class B / `$0` egress, **nhưng Cloudflare bắt buộc gắn thẻ tín dụng/ghi nợ trên tài khoản để kích hoạt R2**. Kích hoạt trong Dashboard → R2 trước khi chạy lệnh tạo bucket.

### 4.1 Tạo Bucket
```bash
npx wrangler r2 bucket create exam-studio-materials
```

### 4.2 Cấu hình CORS cho PDF.js (Bắt buộc hỗ trợ HTTP Range `206`)
PDF.js cần gửi header `Range` và đọc các header phản hồi `Accept-Ranges`, `Content-Range`, `Content-Length` để tải lười từng trang PDF (~18.6 MiB) mà không nạp toàn bộ file vào RAM trình duyệt.

Tạo tệp tạm ngoài Git (ví dụ `.work/r2-cors.json`, đã được `.gitignore` chặn):
```json
[
  {
    "AllowedOrigins": [
      "https://exam.your-domain.example",
      "http://localhost:5173",
      "http://localhost:4173"
    ],
    "AllowedMethods": ["GET", "HEAD"],
    "AllowedHeaders": [
      "Range",
      "If-None-Match",
      "If-Modified-Since",
      "Accept"
    ],
    "ExposeHeaders": [
      "Accept-Ranges",
      "Content-Range",
      "Content-Length",
      "Content-Type",
      "ETag"
    ],
    "MaxAgeSeconds": 86400
  }
]
```
*(Bỏ `http://localhost:*` khỏi `AllowedOrigins` nếu không cần test production bucket từ máy dev; thay `exam.your-domain.example` bằng domain thật và/hoặc `*.workers.dev` preview URL.)*

Áp dụng chính sách CORS lên bucket:
```bash
npx wrangler r2 bucket cors set exam-studio-materials --file .work/r2-cors.json
npx wrangler r2 bucket cors list exam-studio-materials
```

### 4.3 Gắn Custom Domain cho R2 Bucket
- Trong **Cloudflare Dashboard → R2 → `exam-studio-materials` → Settings → Public Access → Custom Domains → Connect Domain**, gắn `materials.your-domain.example`.
- **Khuyến nghị:** Không bật public `r2.dev` cho traffic production thực tế (bị rate-limit, thiếu kiểm soát Cloudflare Cache/WAF đầy đủ). Dùng custom domain để tận dụng edge caching (giảm R2 Class B ops) và hỗ trợ single-file cache purge khi cần takedown.

### 4.4 Upload Tài liệu Đã Duyệt (`scripts/upload-r2-materials.mjs`)
Script chạy **DRY-RUN mặc định** và chỉ chấp nhận `publicationStatus` thuộc `APPROVED_PUBLIC` hoặc `APPROVED_OPEN_LICENSE` (đồng thời chặn mọi file có `piiStatus` bị gắn cờ). Duplicate aliases tự động gom về **1 R2 object key duy nhất** theo chuẩn content-addressed:

```
materials/<subjectId>/<sha256-12>-<slug>.<ext>
```

Header được gắn tự động:
- `Content-Type`: chính xác theo định dạng (`application/pdf`, `application/vnd.openxmlformats-...`, v.v.)
- `Cache-Control`: `public, max-age=31536000, immutable` *(an toàn vì key chứa 12 ký tự hex `sha256`)*
- `Content-Disposition`: `inline; filename="<safe-ascii-name>"`

Chạy **xem trước (DRY RUN)** trước:
```bash
node scripts/upload-r2-materials.mjs --bucket exam-studio-materials
# Hoặc xem dạng JSON / lọc theo môn:
node scripts/upload-r2-materials.mjs --bucket exam-studio-materials --subject it3190 --json
```

Chỉ chạy **upload thật** sau khi đã kiểm tra kế hoạch và có xác nhận quyền công bố bằng văn bản:
```bash
node scripts/upload-r2-materials.mjs \
  --bucket exam-studio-materials \
  --execute \
  --confirm-rights
```

### 4.5 Kiểm chứng HTTP `206 Partial Content` & CORS cho PDF.js
```bash
curl -sS -I \
  -H "Origin: https://exam.your-domain.example" \
  -H "Range: bytes=0-1023" \
  "https://materials.your-domain.example/materials/<subjectId>/<sha256-12>-<slug>.pdf"
```
Kết quả đạt chuẩn phải có:
- `HTTP/2 206`
- `accept-ranges: bytes`
- `content-range: bytes 0-1023/<total-size>`
- `content-length: 1024`
- `content-type: application/pdf`
- `cache-control: public, max-age=31536000, immutable`
- `access-control-allow-origin: https://exam.your-domain.example`
- `access-control-expose-headers:` chứa `Accept-Ranges`, `Content-Range`, `Content-Length`

---

## 5. Quy trình Thay thế Tài liệu & Cache Invalidation

Vì mọi object trên R2 đều dùng **content-addressed key** (`<sha256-12>`), **KHÔNG** ghi đè nội dung mới vào key cũ:

1. **Tạo bản PDF mới** (ví dụ bản đã che mờ / redact PII) và tính lại SHA-256 + cập nhật `docs/content/PUBLICATION-MANIFEST.json` và `public/packs/<subjectId>/materials.json` (`sha256`, `sizeBytes`, `r2ObjectKey`, `piiStatus`, `publicationStatus`).
2. **Validate pack:** `npm run validate:content`.
3. **Upload key mới** lên R2 bằng `scripts/upload-r2-materials.mjs --material <materialId> --execute --confirm-rights`.
4. **Deploy SPA mới** (`npm run build && npx wrangler deploy`) — `/packs/<subjectId>/materials.json` có `max-age=300, must-revalidate` nên client sẽ chuyển sang trỏ key mới trong tối đa 5 phút (hoặc purge ngay URL `https://exam.your-domain.example/packs/<subjectId>/materials.json`).
5. **Xóa object cũ** khỏi R2 (nếu bản cũ chứa PII hoặc cần thu hồi ngay) bằng `npx wrangler r2 object delete exam-studio-materials/<old-key> --remote`.
6. **Purge Cloudflare Edge Cache** cho URL object cũ (Dashboard → Caching → Configuration → Custom Purge → Purge by URL) vì object cũ mang header `immutable` 1 năm.

---

## 6. Quy trình Takedown Khẩn cấp (Bản quyền / PII)

Khi cần gỡ ngay một tài liệu `<materialId>` (ví dụ `it3180-mat-066`):

1. **Xem trước kế hoạch takedown (DRY RUN):**
   ```bash
   node scripts/upload-r2-materials.mjs --takedown <materialId> --bucket exam-studio-materials
   ```
   Kiểm tra kỹ mục `Shared Alias` (nếu có duplicate alias dùng chung cùng SHA-256 / object key).
2. **Xóa object trên R2:**
   ```bash
   node scripts/upload-r2-materials.mjs \
     --takedown <materialId> \
     --bucket exam-studio-materials \
     --execute \
     --confirm-takedown
   ```
3. **Purge edge cache ngay lập tức** cho URL `https://materials.your-domain.example/<r2ObjectKey>` trong Cloudflare Dashboard (Caching → Custom Purge by URL) hoặc API purge có scoped token.
4. **Cập nhật trạng thái manifest & pack:** đổi `publicationStatus` của `<materialId>` (và mọi alias chia sẻ) thành `HOLD_PRIVACY` / `REDACTION_REQUIRED` / `LOCAL_ONLY` trong `docs/content/PUBLICATION-MANIFEST.json` và `public/packs/<subjectId>/materials.json`.
5. **Rebuild & deploy SPA:**
   ```bash
   npm run validate:content
   VITE_APP_ENV=production VITE_ENABLE_LOCAL_MATERIALS=false VITE_MATERIALS_BASE_URL="https://materials.your-domain.example" npm run build
   npx wrangler deploy
   ```
   Purge thêm `https://exam.your-domain.example/packs/<subjectId>/materials.json` nếu muốn giao diện cập nhật tức thì thay vì chờ 5 phút.
6. **Xác nhận gỡ bỏ hoàn toàn:**
   ```bash
   curl -sS -I "https://materials.your-domain.example/<r2ObjectKey>"
   # Kỳ vọng: HTTP/2 404
   ```
7. **Ghi nhật ký sự cố** (không lưu raw PII) trong `docs/PROGRESS.md` / `docs/RISK-REGISTER.md`.

---

## 7. Checklist Chi phí & Hạn mức Free Tier

> **Quan trọng:** Số liệu dưới đây ghi nhận từ audit ngày `2026-12-08` (`docs/audit/ENVIRONMENT-AND-CLOUDFLARE-AUDIT.md`). **Bắt buộc kiểm tra lại live trên `developers.cloudflare.com` trước khi deploy thật.**

- [ ] **Workers Static Assets — Max file size:** `25 MiB` / file *(toàn bộ 140 file gốc unique đều `< 25 MiB`, lớn nhất `18.61 MiB`; bundle JS/CSS/JSON/figures nhỏ hơn rất nhiều)*.
- [ ] **Workers Static Assets — Max files / version:** `20,000` files (Free) / `100,000` (Paid).
- [ ] **Workers Static Assets — Static request billing:** Miễn phí / không trừ quota `100,000` dynamic Worker invocations/ngày khi phục vụ trực tiếp từ Static Assets (không có Worker script).
- [ ] **Cloudflare R2 — Điều kiện thẻ thanh toán:** **Bắt buộc gắn thẻ** để kích hoạt R2 dù dùng trong Free Tier. Nếu không muốn gắn thẻ, dùng **Option B**.
- [ ] **Cloudflare R2 — Storage (Free Tier):** `10 GB-month` Standard *(kho tài liệu đầy đủ ~`0.24 GiB`, tức ~`2.4%` Free Tier; không dùng Infrequent Access)*.
- [ ] **Cloudflare R2 — Class A Ops (PUT/LIST):** `1,000,000` / tháng *(upload 140 file tiêu tốn ~140 ops)*.
- [ ] **Cloudflare R2 — Class B Ops (GET/HEAD):** `10,000,000` / tháng *(edge cache qua custom domain + `immutable` giúp giảm mạnh lượt đọc trực tiếp về R2)*.
- [ ] **Cloudflare R2 — Egress & Deletes:** `$0` (miễn phí).
- [ ] **Cảnh báo ngân sách (khuyến nghị):** Thiết lập Billing Notification trong Cloudflare Dashboard nếu đã gắn thẻ kích hoạt R2.

---

## 8. Rollback (Khôi phục Phiên bản Trước)

Cloudflare Workers lưu lịch sử deployment/version để rollback trong vài giây:

```bash
# 1. Liệt kê các deployment gần nhất
npx wrangler deployments list

# 2. Rollback về phiên bản liền trước (hoặc chỉ định version-id cụ thể)
npx wrangler rollback
# Hoặc:
npx wrangler rollback <version-id> --message "Rollback due to smoke-test regression"
```

**Lưu ý khi rollback:**
- Rollback Workers **chỉ** hoàn tác static assets (HTML/JS/CSS/JSON packs/figures).
- **Không** khôi phục các object R2 đã xóa qua `--takedown` — đảm bảo an toàn pháp lý/PII. Nếu phiên bản cũ từng trỏ tới một object vừa takedown, **không** rollback về phiên bản đó mà hãy sửa forward và deploy bản mới.
- Sau khi rollback, chạy lại mục **9. Post-Deploy Smoke Test**.

---

## 9. Post-Deploy Smoke Test Checklist

Chạy sau mỗi lần deploy hoặc rollback:

1. **Trang chủ & SPA deep-link fallback:**
   ```bash
   curl -sS -I "https://exam.your-domain.example/" | head -n 20
   curl -sS -I "https://exam.your-domain.example/subject/it3190/practice" | head -n 20
   curl -sS -I "https://exam.your-domain.example/subject/it3180/exams" | head -n 20
   curl -sS -I "https://exam.your-domain.example/subject/it3120/library" | head -n 20
   ```
   Tất cả phải trả `HTTP/2 200` với `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `X-Frame-Options: SAMEORIGIN`.
2. **Cache headers:**
   - `/assets/<bundle>.js` → `cache-control: public, max-age=31536000, immutable`
   - `/figures/<subjectId>/<fig>.png` → `cache-control: public, max-age=31536000, immutable`
   - `/packs/it3190/manifest.json` → `cache-control: public, max-age=300, must-revalidate`
3. **Trình duyệt (Desktop + Mobile viewport):**
   - `0` console errors, `0` uncaught `pageerror`, `0` failed asset `404`s.
   - Chuyển đổi 3 môn (`IT3190` ↔ `IT3180` ↔ `IT3120`) sạch state, render KaTeX + hình vẽ + toggle Ivory Light/Dark mượt.
   - Tài liệu `PENDING_OWNER_REVIEW` / `HOLD_PRIVACY` hiển thị thông báo quyền công bố rõ ràng (không gọi request `404` hỏng).
   - Nạp thử 1 file PDF cá nhân vào **Local Custom PDF Uploader** → kiểm tra tab Network xác nhận **0 bytes upload ra mạng** (chỉ lưu IndexedDB).
   - *(Nếu Option A)* Mở 1 PDF `APPROVED_*` trên PDF.js viewer → kiểm tra tab Network trả `206 Partial Content` với `Range`.
