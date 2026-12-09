# Cloudflare Production Deployment Runbook — Exam Studio v1.1.0

Tài liệu vận hành triển khai **Exam Studio v1.1.0 (Final Exam Edition)** lên **Cloudflare Workers Static Assets** kèm fallback Worker tối giản (`worker/index.ts`) và (tùy chọn) phân phối PDF gốc đã phê duyệt theo **Option B+** (Static Assets) hoặc **Option A** (Cloudflare R2).

> **Trạng thái triển khai live (`2026-12-09T13:08:41.930Z`):** Worker **`exam-studio`** đang chạy ở chế độ **Option B+ (Free Tier)** tại **`https://exam-studio.exam-studio.workers.dev`** (Version ID `c923e68e-602f-45d4-8341-7c26d7cfd5a5`, tài khoản `S***@icloud.com's Account` `...026e`, `139` PDF đã phê duyệt / `868` public static assets, tổng `277.16 MiB` trong `dist/`). Xem đầy đủ bằng chứng tại [CLOUDFLARE-DEPLOYMENT-REPORT.md](../evidence/CLOUDFLARE-DEPLOYMENT-REPORT.md).

> **Quy ước kiến trúc (`ADR-001`):** Sử dụng **Cloudflare Workers Static Assets** qua `wrangler.jsonc` (`wrangler` cài project-local). **Không** dùng Cloudflare Pages preset mới và **không** trộn lẫn `cf` CLI (beta) với `wrangler`. Không đặt `account_id`, API token, hay private URL trong `wrangler.jsonc` hoặc biến `VITE_*`.

> **Cổng bắt buộc trước khi deploy:** Xem [OWNER-AUTHORIZATION-REQUIRED.md](OWNER-AUTHORIZATION-REQUIRED.md) và [PUBLICATION-CHECKLIST.md](PUBLICATION-CHECKLIST.md). Quy trình rollback & takedown khẩn cấp nằm tại [ROLLBACK-RUNBOOK.md](ROLLBACK-RUNBOOK.md).

---

## 1. Chọn phương án triển khai

| Phương án | Thành phần host trên Cloudflare | Khi nào chọn | Thẻ thanh toán |
| --- | --- | --- | --- |
| **Option B *(Mặc định khi `approved = 0`)*** | Workers Static Assets: SPA shell, KaTeX fonts, PDF.js worker, `27` JSON packs, `500` figures (`724` files / `42.47 MiB`). **Không** chứa PDF gốc. | Chưa có PDF nào được phê duyệt phát hành công khai (trạng thái mặc định `0/141`). Original Exam Viewer hiển thị trạng thái `RESTRICTED` minh bạch; sinh viên vẫn mở được PDF cá nhân cục bộ qua **IndexedDB** (0 byte upload mạng). | **Không** |
| **Option B+ *(Zero-Card + Approved PDFs)*** | Như Option B **+** các PDF **đã duyệt & sạch PII `< 25 MiB`** được stage post-build vào `dist/materials/<subjectId>/<sha12>-<slug>.pdf` (`VITE_MATERIALS_BASE_URL=/`). | Đã có phê duyệt bằng văn bản và muốn giữ chi phí `$0` **không gắn thẻ R2**. Mọi file nguồn unique đều `< 25 MiB` (max `18.61 MiB`, tổng giả định tối đa `863` files `<< 20,000`). **Lưu ý:** Workers Static Assets trả **`200 OK` toàn file** (không hỗ trợ native `206` Range). | **Không** |
| **Option A *(Recommended cho PDF lớn có `206` Range)*** | Workers Static Assets (SPA + packs + figures) **+** Cloudflare R2 bucket gắn custom domain (`VITE_MATERIALS_BASE_URL=https://materials.<domain>`). | Đã có phê duyệt PDF, cần **HTTP `206 Partial Content`** streaming cho PDF.js (đặc biệt 2 tệp quiz `18.61` & `18.25 MiB` trên mobile), và muốn gỡ/takedown từng tệp tức thì không cần rebuild SPA. | **Có** *(bắt buộc gắn thẻ để bật R2 dù `$0` trong Free Tier 10 GB-mo)* |

---

## 2. Cơ chế định tuyến, Security Headers & Non-HTML 404

`wrangler.jsonc` cấu hình:

```jsonc
{
  "name": "exam-studio",
  "main": "./worker/index.ts",
  "compatibility_date": "2026-12-09",
  "assets": {
    "directory": "./dist",
    "binding": "ASSETS",
    "not_found_handling": "none"
  },
  "observability": {
    "enabled": true,
    "traces": { "enabled": true }
  }
}
```

- **Request khớp static asset trong `./dist`** (`/assets/*`, `/figures/*`, `/packs/*.json`, `/materials/*.pdf`): Cloudflare phục vụ trực tiếp từ tầng Static Assets — **0 Worker invocations (miễn phí, không giới hạn)**, gắn header từ `public/_headers` (tự động copy sang `dist/_headers`):
  - `/*`: `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `X-Frame-Options: SAMEORIGIN`, `Permissions-Policy`, `Cross-Origin-Opener-Policy: same-origin`.
  - `/index.html`: `Cache-Control: public, max-age=0, must-revalidate`.
  - `/assets/*`, `/figures/*`: `Cache-Control: public, max-age=31536000, immutable`.
  - `/packs/*`: `Cache-Control: public, max-age=300, must-revalidate`.
  - `/materials/*`: `Content-Disposition: inline`, `X-Content-Type-Options: nosniff`, `Cache-Control: public, max-age=31536000, immutable` *(an toàn nhờ khóa content-addressed `<sha256-12>`)*.
- **Request KHÔNG khớp static asset** mới chuyển vào `worker/index.ts`:
  - Non-`GET`/`HEAD` → **`405 Method Not Allowed`** (`text/plain`).
  - Mọi đường dẫn thuộc `/materials/*`, `/packs/*`, `/figures/*`, `/assets/*`, `/local-materials/*`, tệp metadata (`/_headers`, `/_redirects`, `/.assetsignore`), hoặc có đuôi dữ liệu/nhị phân (`.pdf`, `.json`, `.png`, `.js`, `.css`, `.docx`, `.map`, `.env`, ...) → **`404 Not Found` (`Content-Type: text/plain; charset=utf-8`, `nosniff`, `no-store`)**, **kể cả** khi người dùng mở trực tiếp trên tab trình duyệt có `Sec-Fetch-Mode: navigate`.
  - Non-navigation `fetch()` tới đường dẫn lạ (không `Accept: text/html`) → **`404 Not Found`** (`text/plain`).
  - Route SPA hợp lệ (`/subject/it3190/practice`, `/subject/it3180/exams`, `/guide`, `/settings`) → fetch `/index.html` qua `env.ASSETS.fetch()` và gắn đầy đủ security header (vì Worker response không tự thừa kế `_headers`) + `Cache-Control: public, max-age=0, must-revalidate`.
- **`public/.assetsignore`:** Lớp chặn bổ sung loại bỏ `.DS_Store`, `Thumbs.db`, `*.map`, Office docs (`.docx`/`.doc`/`.pptx`/`.xlsx`), archive, `.env*`, `.pem`/`.key`, `.log`, `.sqlite`/`.db`, và `local-materials/` khỏi gói upload.

---

## 3. Xác thực Cloudflare (Không dán secret vào chat/repo)

### Cách 1 — Máy cá nhân (interactive OAuth)

```bash
npx --no-install wrangler login
npx --no-install wrangler whoami
```

### Cách 2 — Shell tự động / CI (scoped Account API Token — khuyến nghị cho CI)

Tạo **Account API Token** quyền tối thiểu:
- `Workers Scripts: Edit`
- `Account Settings: Read`
- `Workers R2 Storage: Edit` *(chỉ khi dùng Option A)*
- `Zone / DNS: Edit` và `Cache Purge: Purge` *(chỉ khi gắn custom domain & purge cache)*

Export trong shell hiện tại (không lưu vào `.env` commit hay log):

```bash
export CLOUDFLARE_ACCOUNT_ID="<account-id>"
export CLOUDFLARE_API_TOKEN="<scoped-token>"
# Kiểm tra có mặt (KHÔNG in giá trị token):
node -e 'console.log({ CLOUDFLARE_API_TOKEN: process.env.CLOUDFLARE_API_TOKEN ? "SET" : "NOT_SET", CLOUDFLARE_ACCOUNT_ID: process.env.CLOUDFLARE_ACCOUNT_ID ? "SET" : "NOT_SET" })'
npx --no-install wrangler whoami
```

---

## 4. Cổng kiểm tra chất lượng trước build/deploy

```bash
npm run typecheck
npm run lint
npm run check:tokens
npm run validate:content
npm test
```

Đảm bảo dev/preview cục bộ không vô tình phục vụ tài liệu gốc khi kiểm thử mô phỏng production:
- `VITE_ENABLE_LOCAL_MATERIALS=false` sẽ tắt middleware `/local-materials/*` trên cả `vite dev` và `vite preview`.
- Endpoint `/local-materials/by-path/...` mặc định bị **khóa (`403`)**; chỉ dùng `/local-materials/:materialId` khi chạy dev cục bộ.

---

## 5. Bước triển khai theo từng phương án

### 5.1 Option B — App Shell + Packs + Figures (0 PDF gốc, không cần thẻ)

```bash
# 1. Build production (tắt hoàn toàn local materials middleware/URL)
VITE_APP_ENV=production VITE_ENABLE_LOCAL_MATERIALS=false npm run build

# 2. Kiểm tra vệ sinh dist/ (bắt buộc PASS, 0 PDF, 0 secret, 0 đường dẫn local)
node scripts/check-dist-hygiene.mjs

# 3. Đóng gói dry-run (không deploy mạng)
npm run cf:deploy:dry-run

# 4. (Tùy chọn) Upload preview version trước khi phát hành chính thức
npx --no-install wrangler versions upload

# 5. Deploy live (CHỈ sau khi chủ dự án phê duyệt)
npx --no-install wrangler deploy
```

### 5.2 Option B+ — Workers Static Assets + Approved PDFs `< 25 MiB` (không cần thẻ)

> **Bắt buộc cho Option B+:** Luôn truyền `VITE_MATERIALS_BASE_URL="/"` khi chạy `npm run build` (cùng `VITE_APP_ENV=production VITE_ENABLE_LOCAL_MATERIALS=false`) để `src/core/engine/packLoader.ts` sinh URL same-origin `/materials/<subject>/<materialId>-<sha8>.pdf` (không double slash). Nếu quên `VITE_MATERIALS_BASE_URL="/"`, app sẽ fail-closed sang `MATERIALS_HOST_NOT_CONFIGURED`. Chỉ thực hiện sau khi chủ dự án đã ký [OWNER-AUTHORIZATION-REQUIRED.md](OWNER-AUTHORIZATION-REQUIRED.md) và cập nhật `docs/content/PUBLICATION-MANIFEST.json` + `public/packs/<subjectId>/materials.json` (`publicationStatus` = `APPROVED_PUBLIC` hoặc `APPROVED_OPEN_LICENSE` **và** `piiStatus` = `CLEAN` hoặc `REDACTED_VERIFIED`). Không bao giờ copy PDF vào `public/`.

```bash
# 1. Xem trước kế hoạch staging (DRY-RUN mặc định, không copy tệp)
node scripts/stage-static-materials.mjs --remediation-index .sanitized-materials/remediation-index.json --dry-run

# 2. Build production BẮT BUỘC truyền VITE_MATERIALS_BASE_URL="/" (same-origin `/materials/...`)
VITE_APP_ENV=production \
VITE_ENABLE_LOCAL_MATERIALS=false \
VITE_MATERIALS_BASE_URL="/" \
npm run build

# 3. Stage duy nhất các PDF hợp lệ (SHA-256 verified, %PDF-, <= 25 MiB) vào dist/materials/
#    và xuất docs/evidence/PUBLIC-ASSET-MANIFEST.json
node scripts/stage-static-materials.mjs \
  --out-dir dist \
  --remediation-index .sanitized-materials/remediation-index.json \
  --clean \
  --execute \
  --confirm-rights

# 4. Kiểm tra vệ sinh dist/ (đối chiếu từng PDF khớp PUBLIC-ASSET-MANIFEST.json & PUBLICATION-MANIFEST.json)
node scripts/check-dist-hygiene.mjs --allow-approved-materials

# 5. Dry-run & Deploy live
npm run cf:deploy:dry-run
npx --no-install wrangler deploy
```

> **Tệp DOCX (`it3120-mat-013`):** `stage-static-materials.mjs` từ chối `.docx`. Chỉ chuyển sang PDF (lưu ở thư mục staging ngoài Git, giữ nguyên `PTTKHT IT3120/` read-only) và cập nhật SHA-256/extension trong manifest nếu chủ dự án duyệt riêng tệp này.

### 5.3 Option A — Workers Static Assets + Cloudflare R2 (native HTTP `206` Range, cần thẻ kích hoạt R2)

1. Kích hoạt R2 trong Cloudflare Dashboard (bắt buộc gắn thẻ; `$0` trong `10 GB-month` Standard / `1M` Class A / `10M` Class B / `$0` egress).
2. Tạo bucket và cấu hình CORS chặt cho PDF.js (đặt tệp tạm tại `.work/r2-cors.json`, đã bị `.gitignore` chặn):
   ```bash
   npx --no-install wrangler r2 bucket create exam-studio-materials
   cat <<'JSON' > .work/r2-cors.json
   [
     {
       "AllowedOrigins": ["https://exam.your-domain.example"],
       "AllowedMethods": ["GET", "HEAD"],
       "AllowedHeaders": ["Range", "If-None-Match", "If-Modified-Since", "Accept"],
       "ExposeHeaders": ["Accept-Ranges", "Content-Range", "Content-Length", "Content-Type", "ETag"],
       "MaxAgeSeconds": 86400
     }
   ]
   JSON
   npx --no-install wrangler r2 bucket cors set exam-studio-materials --file .work/r2-cors.json
   ```
3. Gắn **Custom Domain** (`materials.your-domain.example`) cho R2 bucket trong Dashboard → R2 → Settings → Public Access *(tránh dùng `r2.dev` cho traffic production vì rate-limit và thiếu cache purge theo URL)*.
4. Dry-run rồi upload duy nhất tệp thỏa mãn đồng thời `publicationStatus ∈ {APPROVED_PUBLIC, APPROVED_OPEN_LICENSE}` **và** `piiStatus ∈ {CLEAN, REDACTED_VERIFIED}`:
   ```bash
   node scripts/upload-r2-materials.mjs --bucket exam-studio-materials
   node scripts/upload-r2-materials.mjs --bucket exam-studio-materials --execute --confirm-rights
   ```
5. Build SPA trỏ tới R2 custom domain (không có dấu `/` cuối), kiểm tra `dist/` sạch **0 PDF**, rồi dry-run & deploy:
   ```bash
   VITE_APP_ENV=production \
   VITE_ENABLE_LOCAL_MATERIALS=false \
   VITE_MATERIALS_BASE_URL="https://materials.your-domain.example" \
   npm run build
   node scripts/check-dist-hygiene.mjs
   npm run cf:deploy:dry-run
   npx --no-install wrangler deploy
   ```

---

## 6. Kiểm chứng sau deploy (Verification Commands)

Thay `APP_URL="https://exam.your-domain.example"` (hoặc URL `*.workers.dev`):

```bash
APP_URL="https://exam.your-domain.example"

# 1. Trang chủ & SPA deep-link -> HTTP 200 text/html + security headers
for p in "/" "/subject/it3190/practice" "/subject/it3180/exams" "/subject/it3120/library"; do
  echo "=== SPA $p ==="
  curl -sS -I -H "Sec-Fetch-Mode: navigate" -H "Accept: text/html" "${APP_URL}${p}" \
    | grep -iE "^(http/|content-type:|cache-control:|x-content-type-options:|x-frame-options:)"
done

# 2. Missing data/binary paths -> BẮT BUỘC HTTP 404 text/plain (KHÔNG HTML fallback, kể cả Sec-Fetch-Mode: navigate!)
for p in "/materials/does-not-exist.pdf" "/packs/does-not-exist.json" "/figures/missing.png" "/local-materials/it3190-mat-001"; do
  echo "=== 404 $p ==="
  curl -sS -I -H "Sec-Fetch-Mode: navigate" -H "Accept: text/html" "${APP_URL}${p}" \
    | grep -iE "^(http/|content-type:|cache-control:|x-content-type-options:)"
done

# 3. JSON pack & cache headers -> HTTP 200 application/json, max-age=300
curl -sS -I "${APP_URL}/packs/it3190/manifest.json" \
  | grep -iE "^(http/|content-type:|cache-control:|x-content-type-options:)"
```

- **Kiểm tra MIME & Range trên PDF đã duyệt (chỉ khi bật Option A hoặc Option B+):**
  ```bash
  curl -sS -I -H "Range: bytes=0-1023" "<PDF_PUBLIC_URL>" \
    | grep -iE "^(http/|content-type:|content-disposition:|accept-ranges:|content-range:|content-length:|cache-control:)"
  ```
  - **Option A (R2):** kỳ vọng `HTTP/2 206`, `accept-ranges: bytes`, `content-range: bytes 0-1023/<total>`, `content-length: 1024`, `content-type: application/pdf`.
  - **Option B+ (Workers Static Assets):** kỳ vọng `HTTP/2 200` (full `content-length`, không có `accept-ranges` — hành vi native đã dự kiến), `content-type: application/pdf`, `content-disposition: inline`, `cache-control: public, max-age=31536000, immutable`.
- **Kiểm tra trình duyệt (Desktop + Mobile):** `0` console error, `0` uncaught `pageerror`, `0` unexpected `404`; nạp 1 PDF cá nhân trong IndexedDB → Network tab `0` bytes upload ra mạng.
- **Khôi phục phiên bản / gỡ tài liệu khẩn cấp:** xem [ROLLBACK-RUNBOOK.md](ROLLBACK-RUNBOOK.md).
