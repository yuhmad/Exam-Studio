# Original Exam Viewer & Live Staged PDF Verification Report — Exam Studio v1.3.0 RC2

- **Ngày cập nhật:** `2026-12-10`
- **Bản kiểm chứng trực tuyến cuối:** `https://<preview-worker>.workers.dev` (Version ID **`64d93b61-e35f-45d8-b1e2-6c43631f9f73`**, build với `VITE_ENABLE_LOCAL_MATERIALS=false VITE_MATERIALS_BASE_URL=/` và `176/176` PDFs đã stage)
- **Kết luận:** **PASS** — Toàn bộ **176/176** PDF `APPROVED_PUBLIC` (`139` nền + `37` IT3100) trả `HTTP 200/206 application/pdf` với `%PDF-` hợp lệ; PDF.js thực sự tải và render `<canvas>` sắc nét (`width > 0, height > 0`) trên **cả 4 môn học** (kể cả slide nén `it3100-mat-002` `9.06 MiB` và đề thi đã redaction PII `it3100-mat-029`); split-pane giữ `ΔX = 0.0px`, `ΔY = 0.0px`, bảo toàn đáp án, đóng lại không khóa cuộn; và các tài liệu bị loại trừ (`HOLD_PRIVACY` / `LOCAL_ONLY`) không tạo bất kỳ request 404 nào.

---

## 1. Ghi Nhận Lỗi P0 Đã Phát Hiện & Khắc Phục Kịp Thời Trong Wave R9.3

- Ở lượt deploy RC2 đầu tiên (`95e7c740`), dù cả `176/176` PDF đã hiện diện trên Cloudflare Workers Static Assets, kiểm thử trình duyệt trực tuyến phát hiện `Xem đề gốc` hiển thị `"Tài liệu chưa mở trực tuyến"` (`canvas 0×0`) vì `package.json` `build:with-materials` chưa truyền `VITE_MATERIALS_BASE_URL="/"` khiến `packLoader.ts` fail-closed sang `MATERIALS_HOST_NOT_CONFIGURED`.
- `legacy-materials` đã sửa `package.json` (`VITE_ENABLE_LOCAL_MATERIALS=false VITE_MATERIALS_BASE_URL=/`) và thêm **bundle guard fail-closed** vào `scripts/check-dist-hygiene.mjs` (xác minh `dist/assets/packLoader-*.js` chứa `VITE_MATERIALS_BASE_URL:"/"`).
- Bản deploy lại **`64d93b61-e35f-45d8-b1e2-6c43631f9f73`** đã vượt qua 100% kiểm thử PDF.js trực tuyến dưới đây.

---

## 2. Xác Minh Live PDF.js `<canvas>` Rendering Trên Cả 4 Môn Học (`64d93b61`)

| Môn học / Tài liệu | Đường dẫn PDF đã tải trong trình duyệt | HTTP & MIME | Kích thước `<canvas>` (px) | Ảnh bằng chứng (`docs/v1.3/rc2/screenshots/after/`) |
| --- | --- | :---: | :---: | --- |
| **`IT3190`** (Split-Pane Đề gốc) | `/materials/it3190/it3190-mat-015-7d773726.pdf` | `200 application/pdf` | **`514 × 665`** | `27-it3190-split-pane-live-pdf.png` |
| **`IT3180`** (Split-Pane Đề gốc) | `/materials/it3180/it3180-mat-080-b1fbd31e.pdf` | `200 application/pdf` | **`513 × 363`** | `28-it3180-split-pane-live-pdf.png` |
| **`IT3120`** (Split-Pane Đề gốc) | `/materials/it3120/it3120-mat-026-ba690185.pdf` | `200 application/pdf` | **`514 × 665`** | `29-it3120-split-pane-live-pdf.png` |
| **`IT3100`** (Split-Pane Đề gốc) | `/materials/it3100/it3100-mat-042-1bc3d246.pdf` | `200 application/pdf` | **`512 × 724`** | `13-it3100-practice-split-pane-live-pdf.png` |
| **`IT3100`** (Slide tối ưu `m002`, `9.06 MiB`, 98p) | `/materials/it3100/it3100-mat-002-3eae197e.pdf` | `200 application/pdf` | **`1161 × 821`** | `30-it3100-optimized-m002-live-pdf.png` |
| **`IT3100`** (Đề thi đã redaction `m029`, 36p) | `/materials/it3100/it3100-mat-029-4c9fc860.pdf` | `200 application/pdf` | **`1168 × 1512`** | `31-it3100-redacted-m029-live-pdf.png` |

---

## 3. Xác Minh Hành Vi Split-Pane, Bảo Toàn Nháp & Tài Liệu Bị Giữ Lại

| Kịch bản kiểm thử (Live `64d93b61`) | Kết quả | Bằng chứng đo thực tế |
| --- | :---: | --- |
| **Split-pane `IT3190` với PDF sống đang render (`10` chuyển câu)** | **PASS** | `ΔX = 0.0px`, `ΔY = 0.0px`, `aboveStem = 10/10`, `overlapped = 0` |
| **Split-pane `IT3100` với PDF sống đang render (`10` chuyển câu)** | **PASS** | `ΔX = 0.0px`, `ΔY = 0.0px`, `aboveStem = 10/10`, `overlapped = 0` |
| **Bảo toàn đáp án đang chọn & đóng split-pane không khóa cuộn** | **PASS** | `draftSelectedAriaChecked = "true"`; sau khi bấm Đóng: `splitOpen = false`, `bodyOverflow = "clip visible"` (không bị `hidden`) |
| **Tài liệu bị giữ lại (`it3100-mat-050`, `HOLD_PRIVACY`)** | **PASS** | `0` request 404 PDF (`new4xxAfterWithheld = 0`), hiển thị trạng thái chưa mở trực tuyến sạch (`25-it3100-material-viewer-withheld-local-only.png`) |
| **Kiểm tra trực tuyến toàn bộ `176/176` PDFs & `9/9` withheld `404`** | **PASS** | `139/139` legacy + `37/37` IT3100 live `200/206` `%PDF-`; `3/3` full SHA-256 match; `9/9` withheld trả `404 text/plain` |
| **Sắp xếp học kỳ & nhãn tiếng Việt (`UX-007`)** | **PASS** | `/subject/it3100/exams` đưa `HK 2025.1` lên đầu, `0` raw slug (`17-it3100-original-exams-semester-sort.png`) |
