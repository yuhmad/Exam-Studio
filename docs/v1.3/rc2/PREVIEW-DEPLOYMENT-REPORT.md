# Preview Deployment & Live Verification Report — Exam Studio v1.3.0 RC2

- **Ngày kiểm chứng trực tuyến:** `2026-12-10`
- **Preview Worker cô lập:** `exam-studio-oop-preview` (`wrangler.oop-preview.jsonc`)
- **Preview URL:** **`https://<preview-worker>.workers.dev`**
- **Final RC2 Version ID (Verified PASS):** **`64d93b61-e35f-45d8-b1e2-6c43631f9f73`**
  *(Bản deploy trước `95e7c740-ae24-4d0f-845f-7a94ecdd02d5` đã upload đủ `176/176` PDFs nhưng kiểm thử PDF.js trực tuyến của `qa-integration-engineer` phát hiện lỗi P0: `build:with-materials` chưa truyền `VITE_MATERIALS_BASE_URL="/"` khiến UI fail-closed sang `MATERIALS_HOST_NOT_CONFIGURED`. `legacy-materials` đã vá `package.json` + thêm bundle guard fail-closed vào `scripts/check-dist-hygiene.mjs`, và `coordinator` đã build + redeploy thành `64d93b61-e35f-45d8-b1e2-6c43631f9f73`, tái sử dụng toàn bộ `176/176` PDF đã cache và cập nhật `32` JS/HTML assets.)*
- **Trạng thái Production (`main`, `exam-studio` `v1.2.0`, `exam-studio-sync-db`):** **100% NGUYÊN VẸN** (`GET https://<production-worker>.workers.dev/api/health` → `200`, `appVersion: "1.2.0"`, `dbConnected: true`).
- **Kết luận:** **PASS (Isolated Guest-Mode Preview Fully Verified Live — `176/176` PDFs & 4-Subject PDF.js `<canvas>` Rendering Verified)**

---

## 1. Cấu Hình Cô Lập & Cloudflare Free Tier (`$0/tháng`)

| Thuộc tính | Giá trị xác minh (`64d93b61`) | Ghi chú |
| --- | --- | --- |
| Worker Name / Version ID | `exam-studio-oop-preview` · `64d93b61-e35f-45d8-b1e2-6c43631f9f73` | Cô lập hoàn toàn khỏi `exam-studio` (prod) và `exam-studio-sync-preview` (v1.2) |
| Bindings | `env.ASSETS`, `APP_ENV="preview"`, `SESSION_TTL_DAYS`, `SESSION_IDLE_DAYS`, `TOMBSTONE_RETENTION_DAYS` ONLY | **ZERO** D1 bindings, **ZERO** production secrets |
| Search Indexing Guard | `X-Robots-Tag: noindex, nofollow` (trong `dist/_headers`) | Xác minh xuất hiện trên `/`, `/privacy`, `/terms`, và mọi API/asset response |
| Static Assets (`dist/`) | **`916` / `20,000`** files (`4.58%` trần Free Tier) | `32` updated JS/HTML + `882` reused assets |
| Tổng dung lượng `dist/` | **`469.21 MiB`** (`492,001,634 B`) | Gồm `139` PDF nền (`234.57 MiB`) + `37` PDF OOP (`189.15 MiB`) + app/packs/figures (`45.48 MiB`) |
| Tệp lớn nhất | `materials/it3100/it3100-mat-005-3e7ebf3e.pdf` (**`19.17 MiB`**) | `<= 25 MiB` giới hạn cứng mỗi tệp |
| Bundle Env Guard | `VITE_ENABLE_LOCAL_MATERIALS:"false"`, `VITE_MATERIALS_BASE_URL:"/"` | Khóa kiểm chứng vĩnh viễn trong `scripts/check-dist-hygiene.mjs` |

---

## 2. Xác Minh Trực Tuyến `176 / 176` PDF `APPROVED_PUBLIC` + 3 SHA-256 Toàn Tệp

Mọi tệp trong `PUBLICATION-MANIFEST.json` có `publicationStatus === "APPROVED_PUBLIC"` đều được kiểm chứng trực tiếp trên `https://<preview-worker>.workers.dev/<r2ObjectKey>` (`GET` với `Range: bytes=0-4` kiểm tra HTTP `200`/`206`, `content-type: application/pdf`, magic bytes `%PDF-`, và tổng byte khớp 100%):

| Nhóm tài liệu | Kết quả trực tuyến | Tệp báo cáo chi tiết |
| --- | :---: | --- |
| **3 môn nền (`IT3190: 20`, `IT3180: 82`, `IT3120: 37`)** | **`139 / 139 PASS`** (`0` failed) | `docs/v1.3/rc2/LEGACY-PDF-VERIFICATION-RESULTS.json` (đã cập nhật từ `PENDING_REDEPLOY` sang dữ liệu live) |
| **Môn mới OOP (`IT3100`)** | **`37 / 37 PASS`** (`0` failed) | `docs/v1.3/rc2/OOP-LIVE-PDF-VERIFICATION-RESULTS.json` |
| **TỔNG CỘNG 4 MÔN** | **`176 / 176 PASS`** | `0` missing, `0` corrupt, `0` size mismatch |

### Kiểm chứng tải toàn tệp SHA-256 trực tuyến (`3 / 3` EXACT MATCH)
| Material ID | Loại | Đường dẫn | HTTP | Bytes | SHA-256 (Live = Staged) |
| --- | --- | --- | :---: | ---: | :---: |
| `it3190-mat-001` | Legacy `raw_clean` | `/materials/it3190/it3190-mat-001-46da039a.pdf` | `200` | `1,951,277` | **EXACT MATCH** (`46da039a...`) |
| `it3100-mat-002` | OOP `optimized_derivative` (`46.92 -> 9.06 MiB`) | `/materials/it3100/it3100-mat-002-3eae197e.pdf` | `200` | `9,501,242` | **EXACT MATCH** (`3eae197e...`) |
| `it3100-mat-029` | OOP `redacted_derivative` (PII scrubbed) | `/materials/it3100/it3100-mat-029-4c9fc860.pdf` | `200` | `263,500` | **EXACT MATCH** (`4c9fc860...`) |

---

## 3. Kiểm Tra Endpoint Cốt Lõi, Đường Dẫn Bị Loại Trừ (`404`) & Production `v1.2.0`

- **Withheld / Non-Public Paths (`9 / 9` strict non-HTML `404 text/plain`):** `it3100-mat-014` (`HOLD_PRIVACY`), `it3100-mat-024` (`PENDING_OWNER_REVIEW`), `it3100-mat-028` (`DUPLICATE_ALIAS`), `it3100-mat-038` (`LOCAL_ONLY`), `it3100-mat-044` (`PENDING_OWNER_REVIEW`), `it3100-mat-050` (`HOLD_PRIVACY`), `it3100-mat-052` (`LOCAL_ONLY`), `it3120-mat-019` (`LOCAL_ONLY`), `it3180-mat-069` (`DUPLICATE_ALIAS`) — tất cả trả **`404 text/plain; charset=utf-8`** (`Not Found`).
- **Preview Core Endpoints (`64d93b61`):**
  - `GET /`, `/privacy`, `/terms`: **`200 text/html`**, `X-Robots-Tag: noindex, nofollow`.
  - `GET /api/auth/session`: **`200 application/json`** (`authenticated: false, authConfigured: false, appEnv: "preview"`).
  - `POST /api/sync/push`: fail-closed **`403 CSRF_INVALID`**.
  - `GET /api/health`: expected **`503 degraded`** (`appVersion: "1.3.0", dbConnected: false, authConfigured: false`).
- **Read-Only Production `v1.2.0` Check:**
  - `GET https://<production-worker>.workers.dev/api/health`: **`200 ok`**, `appVersion: "1.2.0"`, `appEnv: "production"`, `dbConnected: true`, `authConfigured: true`.

---

## 4. Playwright Live Smoke & Live PDF.js `<canvas>` Rendering (`64d93b61`)

Chạy trực tiếp Google Chrome `159.0.8154.59` vào `https://<preview-worker>.workers.dev`:

### 4.1. Live PDF.js `<canvas>` Rendering trên cả 4 môn học (`6 / 6` PASS, `0` lỗi)
| Môn học / Màn hình | Network PDF Response | `<canvas>` Rendered (px) | Ảnh chụp sau sửa lỗi (`after/`) |
| --- | --- | :---: | --- |
| **`IT3190`** Practice Split-Pane | `200 application/pdf` (`/materials/it3190/it3190-mat-015-7d773726.pdf`) | **`514 × 665`** | `27-it3190-split-pane-live-pdf.png` |
| **`IT3180`** Practice Split-Pane | `200 application/pdf` (`/materials/it3180/it3180-mat-080-b1fbd31e.pdf`) | **`513 × 363`** | `28-it3180-split-pane-live-pdf.png` |
| **`IT3120`** Practice Split-Pane | `200 application/pdf` (`/materials/it3120/it3120-mat-026-ba690185.pdf`) | **`514 × 665`** | `29-it3120-split-pane-live-pdf.png` |
| **`IT3100`** Practice Split-Pane | `200 application/pdf` (`/materials/it3100/it3100-mat-042-1bc3d246.pdf`) | **`512 × 724`** | `13-it3100-practice-split-pane-live-pdf.png` |
| **`IT3100`** Optimized Slide `m002` (`9.06 MiB`) | `200 application/pdf` (`/materials/it3100/it3100-mat-002-3eae197e.pdf`) | **`1161 × 821`** | `30-it3100-optimized-m002-live-pdf.png` |
| **`IT3100`** Redacted Exam `m029` | `200 application/pdf` (`/materials/it3100/it3100-mat-029-4c9fc860.pdf`) | **`1168 × 1512`** | `31-it3100-redacted-m029-live-pdf.png` |
| **`IT3100`** Withheld `m050` (`HOLD_PRIVACY`) | `0` request 404 PDF | N/A (unavailable notice) | `25-it3100-material-viewer-withheld-local-only.png` |

### 4.2. Live Action-Bar Stability & Multi-Viewport Smoke (Desktop + Mobile)
- **Desktop `1440×900` (Full + Split-Pane với PDF sống đang mở):**
  - `14` route checks (Home 4 môn, Overview, Learning Path, Practice 4 môn, Mock Exam + Submit + Results, Flashcards, Cheat Sheet, `/privacy`, `/terms`): **`0px` overflow**.
  - `IT3100` & `IT3190` full-width (`10` transitions mỗi môn): **`ΔX = 0.0px`, `ΔY = 0.0px`, `aboveStem = 10/10`, `belowFold = 0`**.
  - `IT3100` & `IT3190` split-pane khi PDF sống đang render (`10` transitions mỗi môn): **`ΔX = 0.0px`, `ΔY = 0.0px`, `aboveStem = 10/10`, `overlapped = 0`**; giữ nguyên đáp án đang chọn (`aria-checked="true"`); đóng split-pane trả về full-width (`splitOpen: false`, `bodyOverflow: "clip visible"`, `0` scroll lock).
- **Mobile `390×844`:**
  - `7` route checks (`0px` overflow); `IT3100` & `IT3190` (`10` transitions mỗi môn): **`pos = fixed` (bottom) `10/10`, `ΔX = 0.0px`, `ΔY = 0.0px`, `belowFold = 0`**.
- **Runtime Cleanliness (toàn bộ phiên live preview):** **`0` console errors, `0` page errors, `0` HTTP 4xx/5xx responses, `0` `/api/sync/*` requests**.
