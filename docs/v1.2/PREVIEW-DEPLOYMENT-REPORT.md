# Preview Deployment Report — Exam Studio v1.2.0 (Cloud Sync Edition)

- **Ngày triển khai (UTC / +07):** `2026-12-09T14:25:28Z` (`2026-12-09 21:25:28 +07`)
- **Trạng thái cổng `G-S7`:** **`PARTIAL`** *(Preview Worker + D1 + 139 PDF + live HTTP probes + live Chromium Guest smoke PASS 100%; Google Login thật & kiểm thử tay MacBook ↔ iPhone Safari đang chờ Product Owner nạp OAuth secrets)*
- **Status Protocol tổng thể:** **`EXAM_STUDIO_V1_2_AWAITING_OWNER_AUTHENTICATION`**
- **Tài khoản Cloudflare (đã che):** `S***@icloud.com's Account (...026e)` — **100% Free Tier (`$0`, không bật billing, 0 paid bindings)**

---

## 1. Thông số Preview Worker & D1 (cô lập hoàn toàn khỏi Production)

| Thuộc tính | Giá trị đã xác minh |
| :--- | :--- |
| **Preview Worker Name** | `exam-studio-sync-preview` (`wrangler.preview.jsonc`) |
| **Live Preview URL** | `https://exam-studio-sync-preview.exam-studio.workers.dev` |
| **Current Preview Version ID** | `5505a324-5501-4ea6-ae5d-348bf243e6f3` *(bản upload đầu: `d7b18814-3015-42d8-8a74-29934fb8b3de`)* |
| **Google OAuth Callback URI (Preview)** | `https://exam-studio-sync-preview.exam-studio.workers.dev/api/auth/google/callback` |
| **Preview D1 Database** | `exam-studio-sync-preview-db` (binding `DB`, region `APAC`, UUID `9f838e39-e361-4998-be92-dbe06b1febbe`) |
| **D1 Migration Applied (`--remote`)** | `migrations/0001_init.sql` — `16 commands executed in 2.45ms` (`✅`, 8 bảng, 7 chỉ mục) |
| **Worker Bundle Size** | `977.58 KiB` uncompressed / **`167.07 KiB`** gzip |
| **Worker Startup Time** | **`36 ms`** |
| **Static Assets Served** | **`866`** served files (`29` updated + `837` reused trên delta deploy; `868 / 20,000` `dist/` files = `4.34%` quota) |
| **Staged Approved Public PDFs** | **`139`** tệp `APPROVED_PUBLIC` (`234.57 MiB`, tái sử dụng từ `<main-repo>/.sanitized-materials/` & 3 thư mục nguồn read-only; `PUBLICATION-MANIFEST.json` SHA-256 `247c442cf6211e9eb18e87f1fb18f792dab1bcacb606b5cd05c9751c295be895`; max file `17.79 MiB`) |
| **Dist Hygiene Gate** | `node scripts/check-dist-hygiene.mjs --dir dist --allow-approved-materials` → **PASS** (`0` errors, `0` warnings; `BUNDLE_LEAKS=0`) |
| **Non-secret Worker Vars** | `APP_ENV="preview"`, `SESSION_TTL_DAYS="14"`, `SESSION_IDLE_DAYS="7"`, `TOMBSTONE_RETENTION_DAYS="180"` |
| **Secrets Status** | `GOOGLE_CLIENT_ID=NOT_SET`, `GOOGLE_CLIENT_SECRET=NOT_SET`, `PREVIEW_ALLOWED_EMAILS=NOT_SET` *(chờ Product Owner nạp qua `wrangler secret put`)* |
| **Preview Crawl Guard** | `X-Robots-Tag: noindex, nofollow` bật trên **100%** tuyến preview (Worker routes qua `worker/http.ts` & `worker/index.ts`; static assets qua dòng preview-only nối vào `dist/_headers` mà không sửa `public/_headers`) |

### Bằng chứng Production v1.1.0 không bị ảnh hưởng

| Kiểm tra | Kết quả |
| :--- | :--- |
| Worker `exam-studio` (`npx wrangler versions list --name exam-studio`) | **`c923e68e-602f-45d4-8341-7c26d7cfd5a5`** (`2026-12-09T13:08:41.930Z` — khớp 100% baseline v1.1.0) |
| `HEAD https://exam-studio.exam-studio.workers.dev/` | **`HTTP 200`**, `X-Robots-Tag: null` |
| File `wrangler.jsonc` trên nhánh `feature/cloud-sync` | **Không chỉnh sửa** |
| Branch `main` tại `<main-repo>/` | **`d162be605ee2da094d39ca589c7f7278fdc03287`** (`v1.1.0` — không chỉnh sửa) |

---

## 2. Kết quả Live HTTP Probes (`5505a324-5501-4ea6-ae5d-348bf243e6f3`) — `14 / 14 PASS`

| Endpoint / Probe | Method | HTTP Status | `Content-Type` | `Cache-Control` | `X-Robots-Tag` | `ACAO` |
| :--- | :---: | :---: | :--- | :--- | :--- | :---: |
| `/` | `HEAD` | **`200`** | `text/html` | `public, max-age=0, must-revalidate` | `noindex, nofollow` | `null` |
| `/api/health` | `GET` | **`200`** | `application/json; charset=utf-8` | `no-store, no-cache, must-revalidate, private` | `noindex, nofollow` | `null` |
| `/api/auth/session` *(no cookie)* | `GET` | **`200`** | `application/json; charset=utf-8` | `no-store, no-cache, must-revalidate, private` | `noindex, nofollow` | `null` |
| `/api/auth/google/start` (`Accept: application/json`) | `GET` | **`503`** | `application/json; charset=utf-8` | `no-store, no-cache, must-revalidate, private` | `noindex, nofollow` | `null` |
| `/api/auth/google/start` (`Accept: text/html`) | `GET` | **`302`** | `null` *(→ `/?auth_error=not_configured`)* | `no-store, no-cache, must-revalidate, private` | `noindex, nofollow` | `null` |
| `/api/sync/pull?cursor=0` *(unauth)* | `GET` | **`401`** | `application/json; charset=utf-8` | `no-store, no-cache, must-revalidate, private` | `noindex, nofollow` | `null` |
| `/api/sync/push` *(no CSRF header)* | `POST` | **`403`** | `application/json; charset=utf-8` | `no-store, no-cache, must-revalidate, private` | `noindex, nofollow` | `null` |
| `/api/sync/push` (`Origin: https://evil.example`) | `OPTIONS` | **`405`** | `application/json; charset=utf-8` | `no-store, no-cache, must-revalidate, private` | `noindex, nofollow` | `null` |
| `/api/missing` | `GET` | **`404`** | `application/json; charset=utf-8` | `no-store, no-cache, must-revalidate, private` | `noindex, nofollow` | `null` |
| `/api//health` | `GET` | **`404`** | `application/json; charset=utf-8` | `no-store, no-cache, must-revalidate, private` | `noindex, nofollow` | `null` |
| `/subject/it3190/practice` (`navigate`) | `GET` | **`200`** | `text/html` | `public, max-age=0, must-revalidate` | `noindex, nofollow` | `null` |
| `/materials/it3190/missing.pdf` (`navigate`) | `GET` | **`404`** | `text/plain; charset=utf-8` | `no-store` | `noindex, nofollow` | `null` |
| `/materials/it3120/it3120-mat-019.pdf` (`LOCAL_ONLY`) | `HEAD` | **`404`** | `text/plain; charset=utf-8` | `no-store` | `noindex, nofollow` | `null` |
| `/materials/it3120/it3120-mat-038-808a6f1c.pdf` (`APPROVED_PUBLIC`) | `HEAD` | **`200`** | `application/pdf` | `public, max-age=31536000, immutable` | `noindex, nofollow` | `null` |

*(Payload xác nhận từ `/api/health`: `status="ok"`, `appVersion="1.2.0"`, `protocolVersion=1`, `appEnv="preview"`, `dbConnected=true`, `authConfigured=false`. Payload từ `/api/auth/session`: `authenticated=false`, `authConfigured=false`, `user=null`, không chứa cookie/PII.)*

---

## 3. Kết quả Live Chromium Smoke (`Chrome 159.0.8154.59`, read-only Guest mode)

- **Desktop `1280×800`:**
  - `/` → `200`, `X-Robots-Tag: noindex, nofollow`, `0px` horizontal overflow.
  - `/settings` → hiển thị `#account-sync` và `#account-privacy`, nút Google ở trạng thái `disabled` kèm thông báo trung thực *"Đăng nhập Google hiện chưa được bật trên môi trường này..."*, `0px` overflow.
  - `/subject/it3190/practice` → `14` node `.katex`, **`0` `.katex-error`**, `0px` overflow.
  - `/subject/it3190/exams/it3190-exam-20211-final` → bấm `PDF gốc` tải trực tiếp `it3190-mat-015` (`200 application/pdf`, `1,762,212 B`, `X-Robots-Tag: noindex, nofollow`), `0px` overflow.
- **Mobile `390×844`:**
  - `/` → popover `AccountMenu` kẹp gọn `x=8..320` trong khung `390px`, `0px` overflow.
  - `/subject/it3190/practice` → `0px` overflow.
- **Runtime sạch:** **`0` console errors, `0` page errors, `0` HTTP `>= 400`, `0` failed network requests.**

---

## 4. Phần còn chờ để hoàn tất `G-S7` 100%

1. Product Owner nạp `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` (và khuyến nghị `PREVIEW_ALLOWED_EMAILS` để giới hạn tài khoản Google được phép đăng nhập preview) theo [OWNER-ACTION-REQUIRED.md](./OWNER-ACTION-REQUIRED.md). Không cần rebuild Worker sau khi chạy `npx wrangler secret put --config wrangler.preview.jsonc` (Cloudflare tự kích hoạt bản mới với secrets vừa nạp).
2. Xác nhận `GET https://exam-studio-sync-preview.exam-studio.workers.dev/api/health` chuyển `authConfigured: true`.
3. Chạy checklist thủ công 7 bước MacBook ↔ iPhone/Android Safari/Chrome trong [OWNER-ACTION-REQUIRED.md](./OWNER-ACTION-REQUIRED.md) §4 (với tài khoản test được khai báo trong OAuth consent screen).
4. **Kiểm soát truy cập bổ sung (khuyến nghị):** Preview hiện có `X-Robots-Tag: noindex, nofollow` và chỉ dùng lại đúng 139 PDF `APPROVED_PUBLIC` đã được ủy quyền công khai từ v1.1.0; ngoài `PREVIEW_ALLOWED_EMAILS`, có thể bật thêm Cloudflare Access nếu muốn chặn truy cập công khai tới URL `workers.dev` preview.
