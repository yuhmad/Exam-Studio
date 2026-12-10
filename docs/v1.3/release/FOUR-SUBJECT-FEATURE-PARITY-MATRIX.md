> Production Anchor (`2026-12-10`): Zero UI/feature changes since RC2 `7c4f75d`. Re-verified live on `https://<production-worker>.workers.dev` (Version `62c53de7-132a-415e-a41a-9554db6841f0`) with 4/4 PDF.js `<canvas>` rendering, Desktop sticky top bar `ΔX=0, ΔY=0`, and Mobile fixed-bottom bar preserved.

---

# Four-Subject Feature Parity Matrix — Exam Studio v1.3.0 RC2

- **Ngày kiểm chứng:** `2026-12-10`
- **Phạm vi:** So sánh ngang đầy đủ chức năng giữa 3 môn nền (`IT3190`, `IT3180`, `IT3120`) và môn mở rộng OOP (`IT3100`) trên bản build RC2 đầy đủ `176` PDF đã stage (`npm run build:with-materials`).
- **Kết luận:** **PASS (100% Parity)** — Toàn bộ 4 môn dùng chung kiến trúc component, thanh hành động Desktop Sticky TOP (`ΔX = 0.0px`, `ΔY = 0.0px`), thanh cố định Mobile Bottom (`ΔX = 0.0px`, `ΔY = 0.0px`), trình xem PDF trực tuyến & tách khung, và cách ly hoàn toàn trạng thái học tập theo `subjectId`.

---

## Ma Trận Đồng Đều Tính Năng 4 Môn Học

| Tính năng / Màn hình | `IT3190` (ML&DM) | `IT3180` (CNPM) | `IT3120` (PTTKHT) | `IT3100` (OOP — Mới) | Ghi chú kiểm chứng RC2 |
| --- | :---: | :---: | :---: | :---: | --- |
| **Trang chủ (Home 4 môn) & Subject Switcher** | **PASS** | **PASS** | **PASS** | **PASS** | Hiển thị đủ 4 môn, cách ly bộ lọc/tiến độ/sổ lỗi, Settings cập nhật `(4 môn)` (`UX-013`) |
| **Subject Overview & Learning Path** | **PASS** (12 ch / 14 bài) | **PASS** (9 ch / 16 bài) | **PASS** (10 ch / 14 bài) | **PASS** (12 ch / 13 bài + Bẫy Java) | Dữ liệu đầy đủ, 0 lỗi điều hướng |
| **Practice — Desktop Sticky TOP Action Bar (`>= 960px`)** | **PASS** (`ΔX=0, ΔY=0`) | **PASS** (`ΔX=0, ΔY=0`) | **PASS** (`ΔX=0, ΔY=0`) | **PASS** (`ΔX=0, ΔY=0`) | Đo `20` chuyển câu × `3` viewport (`1440/1280/1024`): `100%` phía trên đề bài, `0` below-fold |
| **Practice — Mobile Fixed Bottom Bar (`< 960px`)** | **PASS** (`ΔX=0, ΔY=0`) | **PASS** | **PASS** | **PASS** (`ΔX=0, ΔY=0`) | Giữ nguyên thanh cố định đáy màn hình trên `390×844` & `360×800` |
| **Practice — Single Choice / True-False** | **PASS** | **PASS** | **PASS** | **PASS** | Chống double-submit & deduplicate toast (`UX-003`) |
| **Practice — Multiple Choice (`EXACT_SET`)** | **PASS** | **PASS** | **PASS** | **PASS** (80 câu) | Hiển thị rõ nhãn "Chọn tất cả đáp án đúng" |
| **Practice — Short Answer (`8` normalization policies)** | N/A | N/A | N/A | **PASS** (21 câu) | Bảo toàn nháp qua reload, ẩn gợi ý phím `A–B` sai ngữ cảnh (`UX-010`) |
| **Practice — Written Code (`SELF_CHECK` + Rubric)** | N/A | N/A | N/A | **PASS** (32 câu) | Tách biệt khỏi điểm trắc nghiệm & sổ lỗi, bảo toàn nháp qua reload |
| **Java Code Rendering (`CodeBlockView`)** | N/A | N/A | N/A | **PASS** | Giữ nguyên `<Generics>` (`ArrayList<B>`), pure React JSX (0 XSS), nút Copy |
| **KaTeX Formulas (`trust: false`)** | **PASS** (`4,784`) | **PASS** (`653`) | **PASS** (`102`) | **PASS** (`35`) | `5,574` công thức toàn hệ thống, `0` lỗi parse |
| **Figures / Diagrams** | **PASS** (`11`) | **PASS** (`168`) | **PASS** (`321`) | `0` *(ghi nhận)* | `500` hình vẽ nền nguyên vẹn 100% |
| **Mock Exam (Closed-Book + Reload Resume + Results)** | **PASS** | **PASS** | **PASS** | **PASS** (`45+2 / 70m`) | Không hiện nút chấm/gợi ý khi đang thi; badge kết quả & bảng lịch sử không tràn (`UX-004`, `UX-005`) |
| **Original Exam Viewer & Live Staged PDFs** | **PASS** (`20/20` PDF) | **PASS** (`82/83` PDF) | **PASS** (`37/38` PDF) | **PASS** (`37/56` PDF) | Tổng **`176/176` PDF** staged `HTTP 200 application/pdf` (`%PDF-`); tài liệu giữ cục bộ hiển thị thông báo sạch không 404 |
| **Library (HUST-first Sort, Filter, Search, Viewer)** | **PASS** | **PASS** | **PASS** | **PASS** | Tái sử dụng cùng component Library; sắp xếp HUST trước (`UX-011`) |
| **Flashcards & Cheat Sheet** | **PASS** (`77` / `2`) | **PASS** (`84` / `3`) | **PASS** (`84` / `2`) | **PASS** (`126` / `3`) | `0px` tràn ngang desktop & mobile |
| **Wrong-Answer Notebook & Bookmarks** | **PASS** | **PASS** | **PASS** | **PASS** | Cách ly theo môn, không đưa `written_code` vào sổ lỗi |
| **Dark Mode & Design Tokens** | **PASS** | **PASS** | **PASS** | **PASS** | `check:tokens` `5,139` refs, `0` undefined |
| **Cloud Sync Compatibility (`v1.2 ↔ v1.3`)** | **PASS** | **PASS** | **PASS** | **PASS** | Integration `S1–S18` PASS; Guest Mode `0` request `/api/sync/*` |
