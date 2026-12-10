# Preview Deployment & Live Smoke Verification Report — Exam Studio v1.3.0 (IT3100 OOP Expansion)

- **Ngày kiểm chứng trực tuyến:** `2026-12-10`
- **Preview Worker:** `exam-studio-oop-preview`
- **Preview URL:** `https://<preview-worker>.workers.dev`
- **Wrangler Version ID:** `2120eadb-e4a4-4e60-9c4a-1dc14e3a9bf5`
- **File cấu hình cô lập:** `wrangler.oop-preview.jsonc` (nhánh `feature/oop-expansion`)
- **Kết luận:** **PASS (Isolated Guest-Mode Preview Verified Live)** — toàn bộ 8/8 kiểm tra HTTP endpoint và 56/56 kiểm tra Playwright trực tuyến (28 Desktop `1440×900` + 28 Mobile `390×844`) đều đạt chuẩn, `0` lỗi console/page, `0` lỗi 404 tài nguyên, `0` request `/api/sync/*`, và cô lập 100% khỏi hạ tầng production.

---

## 1. Cấu Hình Cô Lập & Hạ Tầng Cloudflare Free Tier

| Thuộc tính | Giá trị xác minh | Ghi chú an toàn |
| --- | --- | --- |
| Worker Name | `exam-studio-oop-preview` | Tách biệt hoàn toàn với `exam-studio` (prod) và `exam-studio-sync-preview` (v1.2) |
| Version ID | `2120eadb-e4a4-4e60-9c4a-1dc14e3a9bf5` | Đã deploy và xác minh trực tuyến |
| Bindings đang gắn | `env.ASSETS`, `APP_ENV="preview"`, `SESSION_TTL_DAYS`, `SESSION_IDLE_DAYS`, `TOMBSTONE_RETENTION_DAYS` | **KHÔNG** gắn `d1_databases`, **KHÔNG** gắn OAuth secrets production |
| Search Engine Indexing | `X-Robots-Tag: noindex, nofollow` (gắn trong `dist/_headers`) | Xác minh xuất hiện trên mọi response HTTP trực tuyến |
| Tổng số static assets (`dist/`) | `740` / `20,000` (3.7% trần Free Tier) | Đạt chuẩn `check-dist-hygiene.mjs` |
| Tổng dung lượng `dist/` | `47,688,658 B` (`45.48 MiB`) | Gọn, nằm sâu trong hạn mức Free Tier (`$0/tháng`) |
| File tĩnh lớn nhất | `packs/it3180/questions.json` (`6,011,838 B` / `5.73 MiB`) | `< 25 MiB` giới hạn cứng mỗi file của Workers Static Assets |
| Số PDF IT3100 trong `dist/` | **`0`** (`0 / 56` default-deny) | Bảo toàn tuyệt đối bản quyền & PII |
| Trạng thái Production (`main`, `exam-studio`, `exam-studio-sync-db`) | **Không thay đổi (100% nguyên vẹn)** | Không merge, không deploy prod, không đụng D1 prod |

---

## 2. Kết Quả Kiểm Tra HTTP Trực Tuyến (`Live HTTP Smoke`)

Thực thi trực tiếp tới `https://<preview-worker>.workers.dev` bằng Node `fetch`:

| Endpoint | Method | HTTP Status | `Content-Type` | `X-Robots-Tag` | Kết quả & Bằng chứng |
| --- | :---: | :---: | --- | --- | --- |
| `/` | `GET` | **`200`** | `text/html` | `noindex, nofollow` | **PASS** — trả SPA shell tiếng Việt sạch (`<html lang="vi">`) |
| `/packs/it3100/manifest.json` | `GET` | **`200`** | `application/json` | `noindex, nofollow` | **PASS** — `schemaVersion: "1.1.0"`, `subjectId: "it3100"`, `courseCode: "IT3100"` |
| `/packs/it3190/manifest.json` | `GET` | **`200`** | `application/json` | `noindex, nofollow` | **PASS** — `schemaVersion: "1.0.0"`, `subjectId: "it3190"` (baseline bảo toàn) |
| `/privacy` | `GET` | **`200`** | `text/html` | `noindex, nofollow` | **PASS** — tải hợp lệ route pháp lý |
| `/terms` | `GET` | **`200`** | `text/html` | `noindex, nofollow` | **PASS** — tải hợp lệ route điều khoản |
| `/materials/it3100-mat-001.pdf` | `GET` | **`404`** | `text/plain; charset=utf-8` | `noindex, nofollow` | **PASS** — strict non-HTML 404 (`Not Found`, `Cache-Control: no-store`), chứng minh loại trừ tuyệt đối tài liệu `LOCAL_ONLY` / chưa duyệt |
| `/api/auth/session` | `GET` | **`200`** | `application/json; charset=utf-8` | `noindex, nofollow` | **PASS** — `{"authenticated":false,"authConfigured":false,"appEnv":"preview","protocolVersion":1,"user":null}` (`Cache-Control: no-store, no-cache, must-revalidate, private`) |
| `/api/sync/push` *(không cookie/CSRF)* | `POST` | **`403`** | `application/json; charset=utf-8` | `noindex, nofollow` | **PASS (Fail-Closed)** — `{"error":{"code":"CSRF_INVALID",...}}` (cả khi gửi kèm `Origin` + `X-ExamStudio-CSRF` vẫn fail-closed `403` do thiếu CSRF cookie phiên hợp lệ) |
| `/api/health` *(kiểm tra bổ sung)* | `GET` | **`503`** | `application/json; charset=utf-8` | `noindex, nofollow` | **EXPECTED (Guest Preview)** — `{"status":"degraded","appVersion":"1.3.0","protocolVersion":1,"appEnv":"preview","dbConnected":false,"authConfigured":false}` phản ánh trung thực việc chưa gắn D1 vào preview |

---

## 3. Kết Quả Playwright Live Smoke Trực Tuyến (Desktop + Mobile Chromium)

Chạy Playwright (Google Chrome `159.0.8154.59`) trực tiếp trên `https://<preview-worker>.workers.dev` ở 2 cấu hình màn hình:

| Cấu hình | Checks | Functional & Layout | Console Errors | Page Errors | HTTP 4xx/5xx Responses | `/api/sync/*` Calls |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`desktop-chromium`** (`1440×900`) | **28 / 28** | **PASS** (`0px` tràn ngang) | **0** | **0** | **0** | **0** |
| **`mobile-chromium`** (`390×844`) | **28 / 28** | **PASS** (`0px` tràn ngang) | **0** | **0** | **0** | **0** |

*(Ghi chú kỹ thuật minh bạch: ở lượt chuyển route nhanh trên `desktop-chromium`, Playwright ghi nhận 2 request hủy giữa chừng `net::ERR_ABORTED` đối với 2 tệp font `.woff2` đang tải lười khi trang chuyển tiếp; kiểm tra trực tiếp cả 2 tệp `/assets/lora-latin-700-normal-BHK4Pzk4.woff2` (`21,044 B`) và `/assets/be-vietnam-pro-vietnamese-700-normal-Csr0PCuG.woff2` (`12,468 B`) đều trả về `HTTP 200 font/woff2`.)*

### Danh sách luồng đã xác minh trực tuyến trên cả Desktop và Mobile
1. **Trang chủ (`/`):** hiển thị đầy đủ 4 môn `IT3190`, `IT3180`, `IT3120`, `IT3100` (`0px` tràn ngang).
2. **Luyện tập IT3100 — đủ 5 dạng câu hỏi thực:**
   - `single_choice`: `/subject/it3100/practice?q=it3100-q-hk251d2-002`
   - `multiple_choice`: `/subject/it3100/practice?q=it3100-q-hk251d2-038`
   - Java Code Analysis (`<Generics>` nguyên vẹn `ArrayList<B>` / `ArrayList<A>`): `/subject/it3100/practice?q=it3100-q-ck241-013`
   - `short_answer`: `/subject/it3100/practice?q=it3100-q-sa-002`
   - `written_code` (`SELF_CHECK`): `/subject/it3100/practice?q=it3100-q-tl251-001`
3. **Thi thử mô phỏng IT3100:** `/subject/it3100/mock` (`45 TN + 2 TL / 70 phút`, nhãn `mô phỏng`) → bấm `Bắt đầu thi (45 TN + 2 TL)` → vào phòng thi đóng sách có đồng hồ đếm ngược và nút `Nộp bài`.
4. **Trình xem đề gốc (Original Exam Viewer):** `/subject/it3100/exams/it3100-exam-20251-d2` hiển thị sạch provenance `LOCAL_ONLY`, `0` lỗi 404 PDF.
5. **Trang pháp lý:** `/privacy` và `/terms` hiển thị đầy đủ nội dung.
6. **Không hồi quy 3 môn nền:** `/subject/it3190`, `/subject/it3180`, `/subject/it3120` tải hoàn chỉnh, `0` lỗi console/404.

---

## 4. Chế Độ Guest-Mode Preview vs. Tùy Chọn Preview Có Đăng Nhập (Authenticated Preview)

- **Trạng thái hiện tại (Mặc định khuyến nghị cho rà soát sản phẩm):** `exam-studio-oop-preview` chạy ở **Guest-mode Static Preview** (`dbConnected: false`, `authConfigured: false`), cho phép Chủ sở hữu kiểm thử trọn vẹn giao diện 4 môn, toàn bộ 485 câu hỏi IT3100, 18 đề thi, 13 bài học, 126 flashcards, 3 cheat sheets và lưu trữ cục bộ IndexedDB mà hoàn toàn không tạo thêm D1 hay chạm tới OAuth/Production.
- **Nếu Chủ sở hữu muốn kiểm thử Google Login + Cloud Sync trực tiếp trên preview:** Thực hiện các bước tùy chọn trong [`docs/v1.3/OWNER-ACTION-REQUIRED.md`](./OWNER-ACTION-REQUIRED.md) (mục 3: tạo D1 thứ 3 `exam-studio-oop-preview-db`, apply `migrations/0001_init.sql`, khai báo callback URL của preview trên Google Cloud Console, và nạp secrets cho `wrangler.oop-preview.jsonc`).
