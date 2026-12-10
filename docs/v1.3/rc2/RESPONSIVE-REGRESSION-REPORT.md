# Responsive, Viewport & UX Regression Report — Exam Studio v1.3.0 RC2

- **Ngày kiểm tra:** `2026-12-10`
- **Trình duyệt kiểm thử tự động:** Google Chrome `159.0.8154.59` (Playwright `--workers=1`) trên bản build `dist/` đầy đủ `176` PDF đã stage.
- **Kết luận:** **PASS** — `0px` tràn ngang trên cả **5** viewport (`1440×900`, `1280×800`, `1024×768`, `390×844`, `360×800`) cùng ranh giới chính xác `960×800`, Light & Dark mode sạch, toàn bộ **16** mục `UX-001`–`UX-016` đã được xác minh khắc phục, `0` console errors, `0` page errors, `0` asset 404s.

---

## 1. Ma Trận 5 Viewport + Điểm Ngắt `960px` (`UX-006`)

| Viewport | Chế độ Action Bar | Số chuyển câu đo | `ΔX` tối đa | `ΔY` tối đa | `aboveStem` | `belowFold` | `overlapped` | Page `overflowX` | Kết quả |
| --- | --- | :---: | ---: | ---: | :---: | :---: | :---: | ---: | :---: |
| **Desktop `1440×900`** (4 môn) | Sticky TOP (`top: 8px`) | `4 × 20 = 80` | **`0.0 px`** | **`0.0 px`** | **`80/80`** | `0/80` | `0/80` | **`0 px`** | **PASS** |
| **Desktop `1280×800`** (4 môn) | Sticky TOP (`top: 8px`) | `4 × 20 = 80` | **`0.0 px`** | **`0.0 px`** | **`80/80`** | `0/80` | `0/80` | **`0 px`** | **PASS** |
| **Desktop `1024×768`** (4 môn) | Sticky TOP (`top: 8px`) | `4 × 20 = 80` | **`0.0 px`** | **`0.0 px`** | **`80/80`** | `0/80` | `0/80` | **`0 px`** | **PASS** |
| **Split-Pane `1440×900`** (`IT3190`, `IT3100`) | Sticky TOP (trong pane câu hỏi) | `2 × 10 = 20` | **`0.0 px`** | **`0.0 px`** | **`20/20`** | `0/20` | `0/20` | **`0 px`** | **PASS** |
| **Exact Breakpoint `960×800`** (`IT3100`) | Sticky TOP (`barLeft=232 >= sidebarRight=208`) | Spot-check | — | — | — | `0` | **`false`** | **`0 px`** | **PASS** |
| **Mobile `390×844`** (`IT3100`, `IT3190`) | **Fixed Bottom (bảo toàn nguyên vẹn)** | `2 × 20 = 40` | **`0.0 px`** | **`0.0 px`** | N/A (bottom) | `0/40` | `0/40` | **`0 px`** | **PASS** |
| **Mobile `360×800`** (`IT3100`) | **Fixed Bottom (bảo toàn nguyên vẹn)** | `10` | **`0.0 px`** | **`0.0 px`** | N/A (bottom) | `0/10` | `0/10` | **`0 px`** | **PASS** |

- **Tổng cộng:** **`310` chuyển câu liên tiếp trên `17` chuỗi kiểm đo** — toàn bộ đạt `ΔX = 0.0px`, `ΔY = 0.0px` (vượt xa ngưỡng yêu cầu `<= 2px`), **`0` thanh hành động trùng lặp** (`barCount === 1`).

---

## 2. Xác Minh Khắc Phục `UX-001` – `UX-016` (Before vs. After)

| Nhóm | Mục | Trạng thái RC1 (Before) | Trạng thái RC2 (After — Verified) |
| --- | --- | --- | --- |
| **P0** | `UX-001` | Nút kiểm tra nhảy `ΔX=140px`, `ΔY=341–1,065px`, trôi dưới màn hình `20/20` trên IT3100 | Sticky TOP ngay trên đề bài, **`ΔX=0.0px`, `ΔY=0.0px`**, `aboveStem=100%`, `belowFold=0`; mobile giữ nguyên `fixed` bottom |
| **P0** | `UX-002` | `.es-pr-oop-quickbar` dựng thành tháp dọc `378px` (thiếu `flex-direction: row`) | Thanh ngang gọn **`36px`** (`flexDirection: row`), 0 tràn ngang |
| **P0** | `UX-003` | Nhấn/Enter lặp lại sinh nhiều toast `"Đã ghi vào Sổ tay lỗi sai"` & ghi trùng | Chặn double-submit & deduplicate toast → **`doubleEnterMistakeToastCount = 1`** |
| **P1** | `UX-004`, `UX-005` | `.ex-badge` tràn `+57px` / `+201px`; bảng lịch sử thi thử tràn `+37px` che nút `Thi lại` | Badge bọc dòng gọn (`0px` tràn); `.ex-history-table-wrap` **`0px` tràn** |
| **P1** | `UX-006` | Tại `960px`, thanh action cố định đè lên sidebar trái | Đổi ngưỡng `@media (max-width: 959px)` → `960×800` `barPos=sticky`, **`overlapsSidebar=false`** |
| **P1** | `UX-007`–`UX-010` | Raw slug học kỳ, copy `LOCAL_ONLY` lệch, banner restore không tự tắt, gợi ý `A–B` trên câu điền/viết mã | `HK 2025.1` lên đầu (0 raw slug), copy `LOCAL_ONLY` chính xác, banner tự tắt & nằm dưới thanh action, ẩn `A–B` trên `short_answer`/`written_code` |
| **P2** | `UX-011`–`UX-016` | Library thứ tự chưa ưu tiên HUST, Settings ghi `(3 môn)`, bảng Stats/card đề, sticky Mock Runner | HUST-first sort, Settings hiển thị **`4 môn`**, Stats & Exam card gọn, sticky Mock Runner nav |

---

## 3. Bộ Ảnh Đối Chiếu AFTER (`26` ảnh) & Ghi Hình Kiểm Chứng

- **Thư mục ảnh AFTER (`docs/v1.3/rc2/screenshots/after/`):** **26 ảnh PNG** (đối chiếu 1-1 với toàn bộ 24 ảnh BEFORE + `25-it3100-material-viewer-withheld-local-only.png` + `26-it3100-practice-mobile-360.png`), `0` PII/secret.
- **Video kiểm chứng (`docs/v1.3/rc2/recordings/`):**
  - `desktop-top-action-bar-acceptance.webm` (`1280×720`): chuyển câu liên tiếp ngắn → dài → mã Java, kiểm tra đáp án + mở giải thích, cuộn trang với nút chính bất động trên đề bài, mở & đóng PDF split-pane.
  - `mobile-bottom-action-bar-acceptance.webm` (`390×844`): bảo toàn nguyên vẹn thanh hành động cố định đáy màn hình trên mobile.
- **Ma trận trình duyệt trung thực (kế thừa môi trường macOS):** Chrome Desktop & Mobile Emulation **PASS**; Headless WebKit `BLOCKED_IN_HEADLESS_WEBKIT_ENV`; Safari Desktop/iOS `MANUAL_PENDING`; Firefox `NOT_AVAILABLE`; Edge Windows `NOT_AVAILABLE_IN_MACOS_ENV`.
