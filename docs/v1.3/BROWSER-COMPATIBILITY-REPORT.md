# Browser & Viewport Compatibility Report — Exam Studio v1.3.0 (IT3100 OOP Expansion)

- **Ngày kiểm tra:** `2026-12-10`
- **Môi trường kiểm thử:** macOS (Apple M1 Pro), Node.js, `@playwright/test 1.65.2`, bản build `dist/` phục vụ qua `vite preview`.
- **Nguyên tắc báo cáo trung thực:** Chỉ gắn `PASS` cho trình duyệt/cấu hình đã thực sự chạy và qua test trên máy; ghi rõ `BLOCKED_IN_HEADLESS_WEBKIT_ENV`, `MANUAL_PENDING`, `NOT_AVAILABLE` hoặc `NOT_AVAILABLE_IN_MACOS_ENV` cho các trình duyệt không có sẵn trong môi trường tự động hóa.

---

## 1. Ma Trận Tương Thích Trình Duyệt & Thiết Bị

| Trình duyệt / Môi trường | Phiên bản / Cấu hình | Chế độ | Trạng thái | Bằng chứng & Ghi chú |
| --- | --- | --- | :---: | --- |
| **Desktop Chromium (Google Chrome)** | `159.0.8154.59` (`/Applications/Google Chrome.app`), viewport `1440×900` | Automated Playwright (`desktop-chromium`) | **PASS** | 4/4 E2E specs PASS (`E2E-01`..`E2E-04`), `0` console/page errors, `0` 404s, `0px` tràn ngang, chụp đủ 18 ảnh desktop trong `docs/v1.3/screenshots/`. |
| **Mobile Chromium (Chrome Emulation)** | `159.0.8154.59`, viewport `390×844` (iPhone-class portrait, touch) | Automated Playwright (`mobile-chromium`) | **PASS** | 4/4 E2E specs PASS (`E2E-01`..`E2E-04`), `0` console/page errors, `0` 404s, `0px` tràn ngang trên Home, Practice (cả 5 loại câu + `CodeBlockView`), Mock Exam, Cheat Sheet; chụp `02-home-4-subjects-mobile.png`. |
| **Playwright Headless WebKit** | Không có binary WebKit cache trong Playwright cục bộ (và WebKit headless 27.2 từng crash tại `newPage()` trên macOS 26.0.1 theo `docs/v1.2/BROWSER-COMPATIBILITY-REPORT.md`) | Automated | **BLOCKED_IN_HEADLESS_WEBKIT_ENV** | Không cài thêm binary ngoài kế hoạch; không tuyên bố PASS tự động cho WebKit. |
| **Safari Desktop (macOS)** | `/Applications/Safari.app` có cài trên máy | Manual | **MANUAL_PENDING** | Cần kiểm thử thủ công nhanh trên preview URL (Dark mode, `CodeBlockView` overflow-x, KaTeX, IndexedDB reload resume). |
| **Safari iOS (Mobile)** | Thiết bị thật / iOS Simulator | Manual | **MANUAL_PENDING** | Đã kiểm chứng bố cục `390×844` qua Mobile Chromium; khuyến nghị kiểm tra cuộn mượt và bàn phím ảo trên iOS thật khi review preview. |
| **Mozilla Firefox** | Chưa cài đặt cục bộ | Automated / Manual | **NOT_AVAILABLE** | Không có binary Firefox trong môi trường hiện tại (`NOT_RUN`). |
| **Microsoft Edge (Windows)** | Không khả dụng trên macOS | Automated / Manual | **NOT_AVAILABLE_IN_MACOS_ENV** | Dùng chung nhân Chromium với Chrome; khuyến nghị kiểm tra bổ sung nếu triển khai trên Windows. |

---

## 2. Kiểm Tra Anti-Regression UI & Responsive (v1.3.0)

Các tiêu chí bắt buộc từ `AGENTS.md` và `docs/architecture/DB-STUDIO-REGRESSIONS.md` đã được xác minh trên Desktop (`1440×900`) và Mobile (`390×844`):

- **Flexbox / Grid collapse (`min-w-0` / `min-h-0`):** Không vỡ layout trên khung câu hỏi dài, danh sách 12 chương IT3100, thanh điều hướng câu hỏi thi thử và thẻ Cheat Sheet.
- **Horizontal overflow (`0px`):** Khẳng định `document.documentElement.scrollWidth <= window.innerWidth` tại mọi màn hình kiểm thử trên cả desktop và mobile `390×844`.
- **Code block & KaTeX container (`overflow-x: auto`):** `CodeBlockView` hiển thị mã Java đa dòng có cuộn ngang nội bộ không đẩy tràn viewport mobile; KaTeX (`35` biểu thức trên IT3100, `5,574` toàn hệ thống) render sạch không lỗi parse.
- **Dismissible modals & scroll lock:** Hộp thoại xác nhận nộp bài thi thử (`Xác nhận nộp bài`) và các panel giải thích/gợi ý đóng mở bình thường, không khóa cuộn trang sau khi đóng.
- **Draft preservation across reload (IndexedDB / Dexie):** Đáp án `short_answer`, đáp án tự luận `written_code`, và phiên thi thử đang làm dở đều được giữ nguyên sau `page.reload()`.
- **Dark Mode & Design Tokens:** `npm run check:tokens` xác nhận `0` undefined CSS variables (`5,130` refs hợp lệ); ảnh `17-oop-dark-mode.png` xác nhận hiển thị Dark Mode ổn định.
- **Subject Isolation:** Chuyển đổi giữa `IT3100` và 3 môn nền (`IT3190`, `IT3180`, `IT3120`) không rò rỉ bộ lọc, tiến độ hay sổ lỗi.
