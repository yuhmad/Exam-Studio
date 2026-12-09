# Exam Studio v1.1 — Báo cáo Tổng kết Cải tiến UX (Learning-First Redesign)

- **Ngày hoàn tất:** `2026-12-09`
- **Phạm vi học phần (giữ nguyên):** `IT3190` (Nhập môn Học máy & Khai phá dữ liệu), `IT3180` (Nhập môn Công nghệ phần mềm), `IT3120` (Phân tích & Thiết kế Hệ thống) — ôn thi cuối kỳ trắc nghiệm.
- **Checkpoint v1.0.0 trước redesign:**
  - Annotated tag: `checkpoint-v1.0.0-pre-ux-redesign`
  - Nhánh sao lưu: `checkpoint/v1.0.0-pre-ux-redesign`
  - Commit SHA: `498a8423e2ec6121e1603823ba8fa905500a3286`
- **Trạng thái nghiệm thu tự động (`AC-01`..`AC-31`):** **`31 / 31 PASS`** (`0 FAIL`, `0 SKIP`, `0 stepErrors`, `92/92` ảnh chụp tươi).
- **Trạng thái E2E Playwright:** **`48 passed / 0 failed / 12 skipped`** (12 bài bỏ qua là các spec chỉ định chạy desktop trên project `mobile-chromium`).
- **Trạng thái cuối:** `EXAM_STUDIO_V1_1_UX_REDESIGN_READY_FOR_OWNER_REVIEW`

---

## 1. Tóm tắt điều hành

Bản **Exam Studio v1.1** tái thiết kế toàn diện trải nghiệm người dùng theo triết lý **Learning-first** (ưu tiên nội dung học tập và câu hỏi ngay màn hình đầu tiên, giảm nhiễu thị giác, bỏ thẻ lồng thẻ và nhãn kỹ thuật nội bộ):

- **Tập trung ngay vào việc học:** Trang chủ (`/`) ẩn hoàn toàn sidebar, hiển thị gọn 3 thẻ môn học cao bằng nhau trong màn hình đầu tiên (`1440×900` và `1280×720`) kèm nút **1-click** `Luyện tập ngay`. Trang Luyện tập đưa thân câu hỏi lên `y = 124px` (desktop/laptop) và `y = 146px` (mobile), cắt một nửa số thành phần tương tác trên màn hình đầu (`44 → 22`) và giảm badge/pill hiển thị mặc định từ `21 → 0`.
- **Tinh giản kiến trúc điều hướng:** Rút gọn sidebar trong học phần từ danh sách phẳng 12 mục (`23` phần tử điều khiển) xuống **6 mục chính** (`11` phần tử điều khiển, đáy mục thấp nhất ở `372.5px <= 720px` trên laptop) và **5 tab bottom nav** trên mobile (tự động ẩn khi thi thử tính giờ hoặc bật Chế độ tập trung `Z`).
- **Giảm mạnh chiều cao trang & loại bỏ rác nhãn:** Chiều cao trang desktop Light giảm sâu ở các màn hình trọng tâm (`Home -40.6%`, `Overview -72.3%`, `Roadmap -92.1%`, `Knowledge -82.4%`, `Exams -62.8%`, `Cheatsheet -76.5%`, `Library -79.9%`). Số lượng phát hiện thuật ngữ dev/QA trên toàn bộ route sinh viên là **`0`**.
- **Độ tương phản & phân tầng nền Ivory Light / Dark rõ ràng:** Hệ nền Dark Mode phân lớp tách biệt (`#101211` / `#1A1E1C` / `#242A26` / `#282F2B`, chênh sáng trung bình `+11.0` / `+10.7`), độ tương phản chữ đo được từ **`5.66:1` đến `16.50:1`** (đều đạt chuẩn WCAG AA `>= 4.5:1`).
- **Tuân thủ phạm vi an toàn tuyệt đối:**
  - **Không** deploy lên Cloudflare, **không** tạo hoặc push lên repo remote.
  - **Không** thêm/sửa câu hỏi hay nội dung học phần (`0` file thay đổi trong `public/packs/` và `src/data/`).
  - **Không** chạm vào 3 thư mục tài liệu gốc strictly read-only (`CNPM IT3180/`, `ML&DM IT3190/`, `PTTKHT IT3120/`).
  - **Không** thay đổi IndexedDB schema (`0` file thay đổi trong `src/storage/`).
  - **Không** đưa tính năng ngoài phạm vi (DB/CSDL, SQL Lab, MySQL sandbox, SQL Runner, code runner, thanh toán, AI chatbot).

---

## 2. Bảng đối chiếu 31 tiêu chí nghiệm thu (`AC-01`..`AC-31`) & Số liệu Before → After

Nguồn dữ liệu đo thực tế: `BEFORE-AFTER-METRICS.json` (`baselineAuditedAt: 2026-12-09T09:00:54.347Z`, `afterAuditedAt: 2026-12-09T09:53:41.369Z`, `baseUrl: http://127.0.0.1:5179`).

### 2.1. Toàn bộ 31 tiêu chí `AC-01`..`AC-31`

| Mã | Nhóm | Tiêu chí đo | Mục tiêu | Before | After | Trạng thái | Ghi chú thực tế |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `AC-01` | Navigation & Home | Số sidebar desktop hiển thị trên `/` | `0` | `1` | `0` | **PASS** | Ẩn hoàn toàn sidebar trên Home |
| `AC-02` | Navigation & Home | 3 thẻ môn học nằm trọn above-the-fold (`1440` & `1280`) | `3` thẻ hiển thị đủ | `—` (chưa đo tự động) | `3` (`1440: true`, `1280: true`) | **PASS** | Cân cao bằng nhau cả 2 độ phân giải |
| `AC-03` | Navigation & Home | 1-click `Luyện tập ngay` mở Practice IT3190 | `/subject/it3190/practice` | `—` | `/subject/it3190/practice` | **PASS** | Đi thẳng từ `/` vào màn luyện tập |
| `AC-04` | Navigation & Home | Số mục điều hướng chính `.es-nav-link` ở sidebar desktop | `6` | `23` | `6` | **PASS** | `Tổng quan`, `Học kiến thức`, `Luyện tập`, `Đề & Thi thử`, `Ôn lại`, `Học liệu` (tổng `11` control sidebar) |
| `AC-05` | Navigation & Home | Đáy thấp nhất của 6 link sidebar trên laptop `1280×720` | `<= 720px` | `—` | `372.5px` | **PASS** | Dư `347.5px` không cần cuộn sidebar |
| `AC-06` | Theme | `ThemeToggle` từ `system` (light): nhấn 1 lần tối, lần 2 sáng | `dark -> light` | `light -> dark` | `dark -> light` | **PASS** | Đổi theme 1-click hoạt động đúng kỳ vọng |
| `AC-07` | Practice | Tọa độ `top` thân câu hỏi `.es-qc-stem` trên `1440×900` | `<= 150px` | `—` | `124px` | **PASS** | Dư `26px` so với ngưỡng |
| `AC-08` | Practice | Tọa độ `top` thân câu hỏi `.es-qc-stem` trên `1280×720` | `<= 150px` | `—` | `124px` | **PASS** | Ổn định trên laptop |
| `AC-09` | Practice | Tọa độ `top` thân câu hỏi `.es-qc-stem` trên mobile `390×844` | `<= 160px` | `—` | `146px` | **PASS** | Nằm ngay dưới topbar `48px` + thanh luyện tập gọn |
| `AC-10` | Practice | Tọa độ `top` thân câu hỏi `.es-qc-stem` trên mobile `375×667` | `<= 160px` | `—` | `146px` | **PASS** | Đạt cả trên màn hình nhỏ |
| `AC-11` | Practice | Phần tử tương tác above-the-fold trên `1440×900` | `<= 22` (`main <= 11`) | `44` | `22` | **PASS** | `sidebar=11`, `main=11` (giảm `50%`) |
| `AC-12` | Practice | Badge/pill hiển thị above-the-fold trên `1440×900` | `<= 4` | `21` | `0` | **PASS** | Giảm `100%` ở câu hỏi trắc nghiệm 1 đáp án đã xác minh |
| `AC-13` | Practice | Thanh hành động không đè phương án (mọi viewport) | `false` (`0` overlap) | `—` | `none` | **PASS** | Đạt cả `1440/1280/390/375` |
| `AC-14` | Practice | Toast không đè hành động / phương án / header sau khi trả lời | `false` | `—` | `false` | **PASS** | 1 toast `y=806.6..884`, 2 toast `749.4..884`, `x=1104..1424` (0 overlap) |
| `AC-15` | Practice | Chế độ tập trung (`Z`) ẩn sidebar desktop | `true` | `—` | `true` | **PASS** | Mở rộng khoảng thở đọc câu hỏi |
| `AC-16` | Practice | Câu hỏi UML `IT3120` hiển thị lưới đáp án `2×2` trên desktop | `2` cột | `—` | `2` cột | **PASS** | `it3120-q-ck242k3-001` (`481px 481px`), ẩn caption lặp |
| `AC-17` | Practice | Câu sai 1 đáp án dùng câu tự nhiên & viền xanh đứt nét `.is-missed` | Không `Bỏ sót:` & `dashed` | `—` | `forbiddenJargon: false`, `dashed` | **PASS** | `"Chưa đúng — đáp án đúng là B."` |
| `AC-18` | Flashcards | Số nút `Lật xem đáp án` hiển thị đồng thời | `1` | `2` | `1` | **PASS** | Loại bỏ nút lật trùng lặp |
| `AC-19` | Flashcards | Thẻ Flashcard hiển thị trong fold mobile (`390` & `375`) | `true` cả hai | `false` | `390: 166px`, `375: 166px` | **PASS** | Thẻ nổi bật ngay khi mở trang |
| `AC-20` | PDF Viewer | Số nút `Quay lại` hiển thị đồng thời ở Material Viewer | `1` | `3` | `1` | **PASS** | `Quay lại trang trước` theo đúng ngữ cảnh |
| `AC-21` | PDF Viewer | Panel thông tin Material Viewer đóng mặc định | `false` (đóng) | `true` | `false` | **PASS** | Tối đa diện tích trang PDF |
| `AC-22` | PDF Viewer | Tiêu đề PDF không bị cắt thành `"IT..."` | `false` (đọc rõ) | `true` | `false` | **PASS** | `"L0: Giới thiệu và cấu trúc môn học"` (`width=424px`) |
| `AC-23` | Mock Runner | Số nút `Nộp bài` hiển thị đồng thời khi đang thi | `1` | `2` | `1` | **PASS** | Giữ duy nhất nút chính trên toolbar |
| `AC-24` | Mock Runner | Nút `Nộp bài` vừa khung card & viewport (`390` & `375`) | `true` tất cả | `false` | `390L/390D/375L: true` | **PASS** | Hết tràn nút trên màn hình hẹp |
| `AC-25` | Mock Runner | Ẩn `.es-bottom-nav` (mobile) và sidebar (desktop) khi thi | Ẩn hoàn toàn | `—` | Desktop & `390/375`: `false` | **PASS** | Giữ môi trường thi không gây xao nhãng |
| `AC-26` | Responsive | Tràn ngang tối đa trên toàn bộ 92 ảnh chụp | `<= 1px` | `0px` | `0px` | **PASS** | Không phát sinh horizontal overflow |
| `AC-27` | Copy Hygiene | Số thuật ngữ dev/QA rò rỉ trên các route sinh viên | `0` | `—` | `0` | **PASS** | Bao gồm cả tab `PDF cá nhân` của Học liệu |
| `AC-28` | Runtime | Console error + page error + failed HTTP `>= 400` | `0` | `0` | `0` | **PASS** | `console=0, page=0, net=0` |
| `AC-29` | Accessibility | Lỗi nhảy cấp heading (`h1→h3`) trên desktop Light | `0` | `3` | `0` | **PASS** | `0` trên toàn bộ 6 nhóm viewport/theme |
| `AC-30` | Accessibility | Số nút / ô nhập liệu thiếu nhãn truy cập (toàn bộ 92 ảnh) | `0 / 0` | `—` | `0 / 0` | **PASS** | `buttons=0, inputs=0` (gồm cả input tải PDF) |
| `AC-31` | Dark Mode | Tầng nền Dark tách biệt & tương phản WCAG AA `>= 4.5:1` | Tách biệt & `>= 4.5:1` | `—` | `distinct: true`, min `5.66:1` | **PASS** | `#101211` / `#1A1E1C` / `#242A26` (`16.5:1` chữ chính trên nền) |

> **Lưu ý về cột Before có dấu `—`:** Các kiểm tra mới do bộ audit v1.1 (`run-v11-audit.mjs`) bổ sung không tồn tại trong schema snapshot baseline v1.0.0 trước đó nên được ghi nhận trung thực là chưa có số liệu baseline riêng; các giá trị trang tổng hợp Before → After đầy đủ nằm ở mục 2.2 và 2.3 bên dưới.

### 2.2. Đối chiếu theo trang — Desktop `1440×900` Light

| Trang | Route mẫu | Chiều cao (`px`) Before → After | Tương tác trong fold (`tổng`, `main`) | Badge tổng (trong fold) Before → After | Heading skip | Text clipped |
| --- | --- | --- | --- | --- | --- | --- |
| `01-home` | `/` | `1515 → 900` (`-40.6%`) | `18 → 10` (`4 → 10`) | `28 → 0` (`20 → 0`) | `0 → 0` | `0 → 0` |
| `02-overview-it3190` | `/subject/it3190/overview` | `3252 → 900` (`-72.3%`) | `31 → 20` (`8 → 9`) | `41 → 0` (`8 → 0`) | `0 → 0` | `0 → 0` |
| `03-roadmap-it3190` | `/subject/it3190/roadmap` | `11394 → 900` (`-92.1%`) | `43 → 25` (`20 → 14`) | `496 → 0` (`26 → 0`) | `0 → 0` | `0 → 0` |
| `04-knowledge-it3190` | `/subject/it3190/knowledge` | `6184 → 1089` (`-82.4%`) | `41 → 35` (`18 → 24`) | `216 → 0` (`40 → 0`) | `0 → 0` | `0 → 0` |
| `05-lesson-detail-it3190` | `/subject/it3190/knowledge/it3190-les-01-ml-intro-overfitting` | `7963 → 7710` (`-3.2%`) | `39 → 27` (`16 → 16`) | `65 → 9` (`8 → 0`) | `0 → 0` | `0 → 0` |
| `06-practice-it3190` | `/subject/it3190/practice?q=it3190-q-ck211-002` | `900 → 900` (`0%`) | `44 → 22` (`21 → 11`) | `21 → 0` (`21 → 0`) | `1 → 0` | `0 → 0` |
| `07-practice-answered-it3190` | `/subject/it3190/practice?q=it3190-q-ck211-002` | `2138 → 1601` (`-25.1%`) | `47 → 25` (`22 → 13`) | `50 → 0` (`24 → 0`) | `1 → 0` | `0 → 0` |
| `08-exams-it3190` | `/subject/it3190/exams` | `4065 → 1512` (`-62.8%`) | `32 → 26` (`9 → 15`) | `38 → 0` (`14 → 0`) | `0 → 0` | `0 → 0` |
| `09-exam-detail-it3190` | `/subject/it3190/exams/it3190-exam-20242-final` | `1292 → 1041` (`-19.4%`) | `73 → 64` (`50 → 53`) | `28 → 11` (`28 → 11`) | `0 → 0` | `0 → 0` |
| `10-mock-setup-it3190` | `/subject/it3190/mock` | `1709 → 1743` (`+2.0%`) | `34 → 22` (`11 → 11`) | `35 → 26` (`24 → 16`) | `0 → 0` | `0 → 0` |
| `11-mock-runner-it3190` | `/subject/it3190/mock/:attemptId?mode=take` | `900 → 900` (`0%`) | `76 → 53` (`52 → 51`) | `14 → 12` (`14 → 12`) | `0 → 0` | `1 → 0` |
| `12-mistakes-it3190` | `/subject/it3190/mistakes` | `1669 → 900` (`-46.1%`) | `33 → 30` (`10 → 19`) | `80 → 0` (`31 → 0`) | `0 → 0` | `0 → 0` |
| `13-bookmarks-it3190` | `/subject/it3190/bookmarks` | `1022 → 900` (`-11.9%`) | `33 → 26` (`10 → 15`) | `43 → 0` (`43 → 0`) | `0 → 0` | `0 → 0` |
| `14-cheatsheet-it3190` | `/subject/it3190/cheatsheet` | `9968 → 2338` (`-76.5%`) | `43 → 31` (`20 → 20`) | `669 → 17` (`66 → 17`) | `0 → 0` | `10 → 0` |
| `15-flashcards-it3190` | `/subject/it3190/flashcards` | `1005 → 900` (`-10.4%`) | `41 → 22` (`18 → 11`) | `28 → 0` (`28 → 0`) | `1 → 0` | `0 → 0` |
| `16-library-it3190` | `/subject/it3190/library` | `8620 → 1732` (`-79.9%`) | `43 → 29` (`20 → 18`) | `233 → 0` (`37 → 0`) | `0 → 0` | `0 → 0` |
| `17-material-viewer-it3190` | `/subject/it3190/library/it3190-mat-001` | `900 → 900` (`0%`) | `43 → 24` (`20 → 13`) | `16 → 0` (`14 → 0`) | `0 → 0` | `1 → 0` |
| `18-stats-it3190` | `/subject/it3190/stats` | `3401 → 2813` (`-17.3%`) | `25 → 15` (`2 → 4`) | `25 → 0` (`6 → 0`) | `0 → 0` | `0 → 0` |
| `19-settings` | `/settings` | `2521 → 2203` (`-12.6%`) | `33 → 24` (`19 → 20`) | `59 → 0` (`22 → 0`) | `0 → 0` | `0 → 0` |
| `20-guide` | `/guide` | `2885 → 2547` (`-11.7%`) | `25 → 7` (`11 → 3`) | `46 → 0` (`25 → 0`) | `0 → 0` | `0 → 0` |

> *Ghi chú `10-mock-setup-it3190` (`+2.0%`, `+34px`):* Bỏ hộp cuộn lồng cắt nửa dòng ở danh sách `Chọn đề gốc` (chỉ bật scroll nội bộ khi môn có `> 10` đề) nên chiều cao tổng tăng nhẹ `34px` để hiển thị trọn vẹn từng dòng đề.

### 2.3. Đối chiếu theo trang — Mobile `390×844` Light

| Trang | Chiều cao (`px`) Before → After | Touch target `<44px` Before → After | Badge tổng Before → After | Text/KaTeX clipped Before → After | Tràn ngang (`px`) |
| --- | --- | --- | --- | --- | --- |
| `01-home` | `3347 → 1046` (`-68.7%`) | `23 → 3` | `25 → 0` | `0 → 0` | `0 → 0` |
| `02-overview-it3190` | `7555 → 900` (`-88.1%`) | `42 → 4` | `43 → 0` | `0 → 0` | `0 → 0` |
| `04-roadmap-it3190` | `19169 → 1153` (`-94.0%`) | `135 → 5` | `498 → 0` | `10 → 0` | `0 → 0` |
| `05-knowledge-it3190` | `12382 → 1674` (`-86.5%`) | `62 → 4` | `218 → 0` | `1 → 0` | `0 → 0` |
| `06-lesson-detail-it3190` | `13748 → 12523` (`-8.9%`) | `37 → 2` | `67 → 9` | `7 → 0` | `0 → 0` |
| `07-practice-it3190-fold` | `3007 → 844` (`-71.9%`) | `29 → 3` | `57 → 0` | `4 → 3`* | `0 → 0` |
| `10-exams-it3190` | `4733 → 2381` (`-49.7%`) | `26 → 0` | `40 → 0` | `0 → 0` | `0 → 0` |
| `11-mock-setup-it3190` | `3018 → 3119` (`+3.3%`) | `23 → 3` | `37 → 26` | `0 → 0` | `0 → 0` |
| `12-mock-runner-it3190` | `1110 → 1007` (`-9.3%`) | `8 → 1` | `9 → 4` | `0 → 0` | `0 → 0` |
| `13-flashcards-it3190` | `1607 → 844` (`-47.5%`) | `21 → 1` | `30 → 0` | `0 → 0` | `0 → 0` |
| `14-cheatsheet-it3190` | `20541 → 4068` (`-80.2%`) | `82 → 9` | `671 → 17` | `10 → 0` | `0 → 0` |
| `15-mistakes-it3190` | `2875 → 1153` (`-59.9%`) | `25 → 5` | `82 → 0` | `5 → 0` | `0 → 0` |
| `16-library-it3190` | `15584 → 3088` (`-80.2%`) | `104 → 1` | `236 → 0` | `0 → 0` | `0 → 0` |
| `17-stats-it3190` | `5570 → 4461` (`-19.9%`) | `26 → 2` | `27 → 0` | `0 → 0` | `0 → 0` |
| `18-settings` | `3964 → 3036` (`-23.4%`) | `39 → 3` | `56 → 0` | `1 → 0` | `0 → 0` |

> *\*Ghi chú `07-practice-it3190-fold` `clipped: 4 → 3`:* Chỉ là sai lệch đo DOM `scrollWidth - clientWidth` (`4–8px`) từ lớp giả `::after` mở rộng vùng chạm `44px` trên 3 nút gọn `Bộ lọc`, `⋯`, `Đánh dấu`; không có chữ hay công thức nào bị cắt hiển thị và tràn ngang trang vẫn là `0px`.

---

## 3. Thay đổi kiến trúc điều hướng

Chuyển từ danh sách **12 mục phẳng** (`23` control trong sidebar desktop, luôn hiển thị cả trên trang chủ) sang mô hình **6 mục chính có nhóm tab phụ (`SectionTabs`)**, giữ nguyên `100%` URL và deep-link cũ:

| Nhóm mới (Sidebar Desktop — 6 mục) | Tab Mobile Bottom Nav (5 mục) | Các section / route con thuộc nhóm | Cách truy cập route con |
| --- | --- | --- | --- |
| `Tổng quan` | `Tổng quan` | `overview`, `roadmap`, `stats` | Liên kết gọn ở cuối trang `Tổng quan` (`Lộ trình ôn thi`, `Học liệu`, `Thống kê chi tiết`) + link quay lại `Tổng quan` |
| `Học kiến thức` | `Học` | `knowledge`, `cheatsheet` (+ `library` trên mobile) | Component `SectionTabs` dùng chung (`Bài học` \| `Tóm tắt in` \| `Học liệu` [chỉ mobile `<= 959px`]) |
| `Luyện tập` | `Luyện` | `practice` | Vào trực tiếp (công cụ phụ nằm trong `FilterDrawer` và menu `⋯`) |
| `Đề & Thi thử` | `Thi` | `exams`, `mock` | `SectionTabs` (`Đề thi gốc` \| `Thi thử`) |
| `Ôn lại` | `Ôn lại` | `flashcards`, `mistakes`, `bookmarks` | `SectionTabs` (`Flashcard` \| `Lỗi sai` \| `Đã lưu`) kèm bộ đếm thực tế độc lập theo môn |
| `Học liệu` | *(nằm trong tab `Học`)* | `library` | `Học liệu` trực tiếp trên sidebar desktop; `SectionTabs` mobile trên `Bài học` / `Tóm tắt in` / `Học liệu` |

**Các cải tiến shell bổ sung (`src/app/Layout.tsx`, `src/app/layout.css`, `src/app/routes.ts`):**
- **Ẩn hoàn toàn sidebar** trên `/`, `/settings`, `/guide`, trong phòng thi thử tính giờ đang hoạt động (`/subject/:id/mock/:attemptId`), và khi bật Chế độ tập trung (`Z`).
- **Bộ chuyển môn gọn (`SubjectSwitcher`):** 1 dropdown trong sidebar/topbar thay vì lặp danh sách 3 môn cố định.
- **Footer sidebar gọn:** `ThemeToggle` 1-click (`Sáng` ↔ `Tối`) + hàng liên kết tiện ích `Cài đặt` \| `Hướng dẫn` (căn `white-space: nowrap`, không gãy dòng ở cả `224px` và `208px`).
- **Đồng nhất thứ tự tiện ích toàn cục:** `Cài đặt` \| `Hướng dẫn` \| `ThemeToggle` thống nhất giữa `HomePage.tsx` và thanh global topbar của `Layout.tsx` trên `/settings` và `/guide`.
- **Mobile bottom nav (5 tab):** Tự động ẩn khi đang thi thử tính giờ hoặc bật Chế độ tập trung.

---

## 4. Danh sách thay đổi chi tiết theo từng trang & hệ thống thiết kế

- **Design System Light / Dark & nền tảng chung (`tokens.css`, `base.css`, `components.css`, `SectionTabs.tsx`, `ThemeToggle.tsx`, `studentText.ts`, `CollapsiblePanel.tsx`, `FigureViewer.tsx`, `SourceLinkChip.tsx`, `StatusBadge.tsx`):**
  - Tinh chỉnh nền **Ivory Light** (`#F5F4EF` canvas / `#FFFEFB` surface / `#ECE9DF` subtle) và **Ivory Dark** phân lớp (`#101211` / `#1A1E1C` / `#242A26` / `#282F2B`), bổ sung token chấm màu môn học (`--subject-it3190-dot`, `--subject-it3180-dot`, `--subject-it3120-dot`), nhóm màu xanh `--missed-*` cho đáp án đúng bị bỏ sót, `--reading-max-width: 740px`, `--reading-wide-max-width: 1020px`, và `--touch-target-min: 44px`.
  - Tạo tiện ích chuẩn hóa văn bản sinh viên `src/core/utils/studentText.ts` (`stripSubjectPrefix`, `sanitizeStudentText`, `VERIFICATION_LABELS`, `UNCERTAIN_VERIFICATION_COPY`, `STUDY_MINUTES_MIN=10`, `STUDY_MINUTES_MAX=720`, `STUDY_MINUTES_PRESETS=[30,60,90,120,180]`).
  - Sửa `ThemeToggle` chế độ `cycle` mặc định đảo 1-click `Sáng ↔ Tối` (`includeSystem={false}`).
  - Sửa định vị `.es-toast-viewport`: góc dưới-phải trên desktop (`bottom: var(--space-4); right: var(--space-4); width: min(320px, calc(100vw - 32px))`), thu gọn padding `.es-toast`, và dời override responsive sang `@media (max-width: 959px)` ở `bottom: calc(var(--mobile-nav-height) + 74px + env(safe-area-inset-bottom))` để không che thanh `Bộ lọc` mobile (`CF-10`) hay chồng đè card câu hỏi desktop (`AC-14`).
  - Cải thiện cuộn ngang cho `.es-math-block` / `.es-math-inline` và nút `.es-btn--primary:disabled` trung tính dịu mắt.
- **Home (`src/pages/HomePage.tsx`, `src/features/overview/overview-v11.css`):**
  - Header mảnh với `ExamStudioMonogram`, `<h1>Exam Studio</h1>`, và cụm `Cài đặt` \| `Hướng dẫn` \| `ThemeToggle` điều hướng qua `requestGuardedNavigation`.
  - Câu dẫn ngắn gọn, duy nhất **1 thanh resume mảnh** chỉ hiện khi có dữ liệu học thực (ưu tiên bài thi thử chưa nộp hơn phiên luyện tập gần nhất). Bỏ banner nhắc sao lưu JSON thường trực và toàn bộ số liệu tổng/KPI hệ thống.
  - 3 thẻ môn học cao bằng nhau (`data-subject-card`), nút hành động đáy thẳng hàng: nút chính `Luyện tập ngay` và nút phụ `Vào học phần`; dòng tiến độ cá nhân chỉ hiển thị khi môn đã có hoạt động thật.
- **Subject Overview (`src/features/overview/SubjectOverviewPage.tsx`, `overview-v11.css`):**
  - Biến từ dashboard dài `3252px` thành trang khởi đầu tĩnh gọn (`900px` viewport). Giữ nguyên `liveQuery` theo môn, stale-request guard và cơ chế cô lập dữ liệu đồng bộ khi đổi môn.
  - Header gồm chấm màu môn + mã môn + chip/link ngày thi trỏ sang Lộ trình + `<h1>` tên tiếng Việt; bỏ `Phiên bản gói`, đoạn giới thiệu dài và câu từ kỹ thuật.
  - Dải thông báo thi thử dang dở chỉ mang tính thông tin (icon `flex-shrink: 0`), kết hợp duy nhất **1 CTA chính** không lặp (`Tiếp tục thi thử` / `Tiếp tục luyện tập` / `Bắt đầu luyện tập`).
  - Lưới **2×2** vào nhanh (`Lý thuyết`, `Luyện trắc nghiệm`, `Đề & Thi thử`, `Ôn lại` có đếm lỗi/thẻ đến hạn khi `> 0`), dải tiến độ typographic tối đa 4 chỉ số chỉ hiện khi đã học (cấu trúc `<dt>` trước `<dd>`), và hàng 3 liên kết phụ (`Lộ trình ôn thi`, `Học liệu`, `Thống kê chi tiết`).
- **Stats (`src/features/stats/StatsPage.tsx`, `overview-v11.css`):**
  - Thêm link quay lại `Tổng quan`, cân lưới KPI thành `repeat(4, minmax(0, 1fr))` trên desktop (2 cột ở `<= 900px`), chống gãy chữ legend (`white-space: nowrap`, `minmax(min(198px, 100%), 1fr)`).
  - Loại bỏ khối 6 thẻ `Gợi ý ưu tiên`, thay bằng 1 dòng ngắn dẫn tới chương yếu nhất khi có dữ liệu.
  - Thay toàn bộ chuỗi raw enum, `X/M`, `Tạm tính` bằng `VERIFICATION_LABELS`.
- **Practice, QuestionCard & Filter Drawer (`src/features/practice/PracticePage.tsx`, `QuestionCard.tsx`, `IssueReportModal.tsx`, `practice.css`):**
  - Thanh topbar mảnh (`Câu X / Y`, progress bar 3px, nút `Bộ lọc` mở `FilterDrawer`, menu `⋯` gom 9 công cụ gồm bảng câu hỏi, xem lời giải, xáo đáp án, nháp tính tay, chế độ tập trung `Z`, làm lại, báo lỗi, nguồn & thông tin câu hỏi, phím tắt `?`).
  - `FilterDrawer` hỗ trợ tìm kiếm `.es-pr-search-input`, chip nguồn đầy đủ 5 loại `QuestionSourceType` ẩn mục `= 0` (tổng chip hiển thị luôn khớp `Tất cả`: IT3190 `140`, IT3180 `723`, IT3120 `322`), lưới bộ lọc 2 cột dùng `VERIFICATION_LABELS`.
  - Độ rộng đọc thích ứng (`740px` mặc định, tự mở `1020px` cho câu có hình đáp án/nhiều hình/bảng/toán dài); lưới đáp án `2×2` cho câu có hình minh họa (như UML `IT3120`) với chiều cao khung đồng đều `176px` và ẩn caption lặp.
  - Câu phản hồi sai 1 đáp án đơn giản (`"Chưa đúng — đáp án đúng là …"`), đáp án đúng bỏ sót dùng viền xanh đứt nét `.is-missed`, phân tích từng phương án thu gọn mặc định, vô hiệu hóa `Kiểm tra đáp án` sau khi chấm để `Câu tiếp` là CTA chính duy nhất, panel lời giải dùng tone trung tính tránh chồng hai dải đỏ, và lọc bỏ mã hash/ghi chú kiểm thử script trong chế độ hiển thị sinh viên (vẫn tra cứu đầy đủ trong hộp thoại `Nguồn & thông tin câu hỏi`).
  - Chuẩn hóa heading `h1 (sr-only) → h2 → h3` (sửa lỗi nhảy cấp), bổ sung `…` Unicode trong `PracticePage` và `IssueReportModal`.
- **Roadmap (`src/features/roadmap/RoadmapPage.tsx`, `src/features/study.css`):**
  - Thêm link quay lại `Tổng quan`, gom form thiết lập thành 1 thanh tóm tắt inline + nút `Chỉnh sửa` đóng mặc định; đồng bộ giới hạn/preset số phút học mỗi ngày (`10–720`, preset `30/60/90/120/180`) từ `studentText.ts`.
  - Đưa nhiệm vụ hôm nay (`Hôm nay · Ngày X`) lên ngay đầu trang (dùng `::before` 3px bo góc mịn thay `border-left` dày); thu gọn ngày đã qua, ngày tiếp theo (xem trước 5 dòng + `Xem thêm`), và tiến độ theo chương.
- **Knowledge (`src/features/knowledge/KnowledgePage.tsx`, `src/features/study.css`):**
  - Gắn `SectionTabs`, thanh tiến độ `Đã học X/Y bài`, tìm kiếm inline, bộ lọc trạng thái (`Tất cả` / `Chưa học` / `Đã học`), nút `Mở tất cả` / `Thu gọn`.
  - Danh sách chương dạng outline đóng gọn (mặc định chỉ mở chương chưa hoàn thành đầu tiên), checkbox tròn `role="checkbox"` lưu Dexie trực tiếp, loại bỏ mã chương trùng và gom `SourceLinkChip` trùng lặp, căn thẳng cột `Chương 1–9` với `Chương 10–12` trên desktop và xếp dọc gọn trên `<= 640px`.
- **Lesson Detail (`src/features/knowledge/LessonDetailPage.tsx`, `src/features/study.css`):**
  - Link quay lại `Bài học` gọn, giữ nguyên khung đọc rộng tối ưu, bài tự kiểm tra lưu Dexie, thanh chuyển bài trước/sau và deep-link mở đúng trang PDF (`CF-02`).
  - Làm sạch khoảng trắng trước dấu phẩy quanh trích dẫn `.pdf`, theo dõi mục đang đọc trong mục lục (`IntersectionObserver` + `aria-current="location"`), chuyển `Mục lục (N)` thành accordion đóng mặc định dưới `960px`, và gia cố cuộn ngang an toàn cho KaTeX/bảng/danh sách trên mobile (`clipped 7 → 0`).
- **Cheat Sheet (`src/features/cheatsheet/CheatSheetPage.tsx`, `src/features/study.css`):**
  - Gắn `SectionTabs`, header gọn kèm nút `In / Xuất PDF`, ẩn chip loại mục có `count === 0`, bỏ hàng `#hashtag` tiếng Anh và nhãn pill lặp trên thẻ (vẫn giữ tag trong chỉ mục tìm kiếm), gộp tiêu đề chương lặp 2 dòng.
  - Mặc định mở 2 nhóm đầu trên màn hình, nhưng vẫn giữ DOM và ép mở toàn bộ dưới `@media print` cùng `.print-keep` để in/xuất PDF không thiếu nội dung (`clipped 10 → 0`).
- **Original Exams & Exam Detail (`src/features/exams/OriginalExamsPage.tsx`, `OriginalExamDetailPage.tsx`, `exams.css`):**
  - `OriginalExamsPage`: gắn `SectionTabs`, thay 4 ô KPI bằng 1 dòng tổng hợp mảnh, bỏ viền trái cam dày và hàng badge xếp chồng; lưới thích ứng `data-count="1|2|3"` xử lý triệt để khoảng trống 3 cột; gom bộ lọc phụ vào nút `Bộ lọc` đóng mặc định; thanh tiến độ mảnh chỉ hiện khi đã làm `> 0`; làm sạch toàn bộ chuỗi metadata/QA (`cleanExamCopy`).
  - `OriginalExamDetailPage`: link `Đề thi gốc`, gộp các banner thành header gọn kèm khung `Thông tin đề gốc` đóng mặc định, đồng bộ thứ tự thanh nút luyện từng câu (`Câu trước`, `Gợi ý`, `Câu tiếp`, `Kiểm tra đáp án`) với Practice, phím tắt đáp án thích ứng theo số phương án.
- **Mock Setup & Mock Runner (`src/features/exams/MockExamPage.tsx`, `MockExamRunnerPage.tsx`, `exams.css`):**
  - `MockExamPage`: gắn `SectionTabs`, giữ nguyên `<h1>Phòng thi thử mô phỏng</h1>` (`CF-08`), bỏ cuộn lồng cắt nửa dòng ở danh sách chọn đề (`<= 10` đề hiển thị thẳng), khử trùng chip thời lượng trùng mặc định (`60p (mặc định)`), gộp thông báo cảnh báo thành 1 ghi chú dịu mắt dùng `VERIFICATION_LABELS`.
  - `MockExamRunnerPage`: giữ duy nhất **1 nút chính `Nộp bài`** khi đang thi, thu gọn toolbar chống tràn trên `390×844` và `375×667`, giữ 3 chip lọc bảng câu hỏi (`Tất cả`, `Chưa làm`, `Phân vân`) trên 1 hàng (`rail 292px`), chuẩn hóa khoảng trắng quanh dấu `/` và dùng phím tắt đáp án động (tối đa `E` để giữ `F` gắn cờ phân vân).
- **Flashcards, Mistakes & Bookmarks (`src/features/flashcards/FlashcardsPage.tsx`, `mistakes/MistakesPage.tsx`, `bookmarks/BookmarksPage.tsx`, `src/features/review-v11.css`):**
  - Gắn `SectionTabs` dùng chung với số đếm Dexie độc lập theo môn (giữ tách biệt hoàn toàn store Lỗi sai và Đánh dấu).
  - `FlashcardsPage`: chỉ còn **1 nút `Lật xem đáp án`**, thanh công cụ gọn đưa thẻ lên `y = 166px` trên mobile `390/375`, thu gọn bộ lọc và bảng thống kê mặc định, bỏ thuật ngữ `SM-2`/`IndexedDB`, giữ nguyên SRS 4 mức và phím tắt, tạo viền accent trên bằng `::before` 3px không bóp bo góc, sửa nhảy cấp heading.
  - `MistakesPage` & `BookmarksPage`: header gọn, bỏ banner phòng thủ/KPI lặp/mã ID nội bộ, thu gọn ghi chú cá nhân mặc định (`Thêm ghi chú` / `Sửa ghi chú`), giữ so sánh đáp án sai–đúng (`Mistakes`), tab trạng thái 1 hàng trên mobile `<= 640px`, giữ ẩn đáp án mặc định và hoàn tác khi bỏ lưu (`Bookmarks`).
- **Library, Material Viewer & PdfViewer (`src/features/library/LibraryPage.tsx`, `MaterialViewerPage.tsx`, `src/components/PdfViewer.tsx`, `library-notes.css`):**
  - `LibraryPage`: bỏ giao diện kiểm toán (KPI, SHA-256, badge OCR/PII, đường dẫn nội bộ), chuyển sang header `<h1>Học liệu</h1>` + 2 tab (`Tài liệu môn học` \| `PDF cá nhân`), sắp xếp tự nhiên theo số (`localeCompare('vi', { numeric: true })` để `Slide L2` đứng trước `Slide L10`), phân trang 20 dòng + `Xem thêm tài liệu`, thu gọn bộ lọc phụ, thêm fade mép phải cho dải chip mobile, bổ sung `aria-label` chuẩn cho ô chọn tệp PDF cá nhân.
  - `MaterialViewerPage` & `PdfViewer`: chỉ còn **1 nút `Quay lại`**, mở rộng khung đọc PDF tối đa chiều cao viewport (`calc(100dvh - 16px)` desktop), tiêu đề đọc rõ (`L0: Giới thiệu và cấu trúc môn học`, `424px`), đóng mặc định panel thông tin/đánh dấu trang, giữ nút `Làm dịu PDF` (`localStorage['exam-studio-pdf-dim']`), phím tắt `0` (vừa chiều rộng) và `Esc` (đóng tìm kiếm), làm dịu viền khung trang PDF trong Dark Mode, và giữ nguyên kiểm soát truy cập tài liệu (`resolveMaterialAccess`).
- **Settings, Guide & NotFound (`src/pages/SettingsPage.tsx`, `GuidePage.tsx`, `NotFoundPage.tsx`, `src/pages/home-settings.css`):**
  - `SettingsPage`: bố cục 1 cột tối đa `720px` với đường kẻ mảnh, loại bỏ toàn bộ thuật ngữ hạ tầng (`humanizeSystemText` cho thông báo từ storage), đồng bộ dải phút học/ngày với Roadmap, cố định `flex: 0 0 auto` cho `#export-scope-select` (`38px` desktop, `44px` mobile), giữ nguyên định dạng sao lưu `exam-studio-backup-*.json` (`10 MB` pre-parse gate, gộp/ghi đè có xác nhận), gom mục góp ý/báo lỗi khi trống, giữ reset từng môn và reset toàn bộ có nhập mã xác nhận.
  - `GuidePage`: rút gọn theo tình huống ôn thi thực tế (`max-width: 720px`), bảng 4 mức tin cậy đáp án dùng `VERIFICATION_LABELS`, lưới phím tắt và nút mở modal phím tắt (`openShortcutsModal`).
  - `NotFoundPage`: trang 404 tiếng Việt tĩnh gọn kèm nút `Về trang chủ`.

---

## 5. Bảo toàn 100% route, deep-link & chức năng cốt lõi

### 5.1. Danh sách đầy đủ route trong `src/app/App.tsx` (giữ nguyên toàn bộ)

- **Route toàn cục (3 route + fallback):**
  1. `/` → `HomePage`
  2. `/settings` → `SettingsPage`
  3. `/guide` → `GuidePage`
  - `/*` → `NotFoundPage`
- **Route theo học phần dưới `/subject/:subjectId` (`it3190` \| `it3180` \| `it3120`, gồm `index` + 16 sub-route + fallback):**
  - `/subject/:subjectId` (`index`) → `SubjectOverviewPage`
  1. `/subject/:subjectId/overview` → `SubjectOverviewPage`
  2. `/subject/:subjectId/roadmap` → `RoadmapPage`
  3. `/subject/:subjectId/knowledge` → `KnowledgePage`
  4. `/subject/:subjectId/knowledge/:lessonId` → `LessonDetailPage`
  5. `/subject/:subjectId/practice` → `PracticePage` (hỗ trợ query lọc, `?q=`, `?question=`, `?chapter=`, `?filter=`, `?exam=`, ...)
  6. `/subject/:subjectId/exams` → `OriginalExamsPage`
  7. `/subject/:subjectId/exams/:examId` → `OriginalExamDetailPage` (hỗ trợ `?q=`, `?page=`)
  8. `/subject/:subjectId/mock` → `MockExamPage`
  9. `/subject/:subjectId/mock/:attemptId` → `MockExamRunnerPage` (hỗ trợ `?mode=take|review`)
  10. `/subject/:subjectId/mistakes` → `MistakesPage`
  11. `/subject/:subjectId/bookmarks` → `BookmarksPage`
  12. `/subject/:subjectId/cheatsheet` → `CheatSheetPage`
  13. `/subject/:subjectId/flashcards` → `FlashcardsPage`
  14. `/subject/:subjectId/library` → `LibraryPage`
  15. `/subject/:subjectId/library/:materialId` → `MaterialViewerPage` (hỗ trợ `?page=`, `?search=`, `?returnTo=`, `?returnLabel=`, `?custom=1`)
  16. `/subject/:subjectId/stats` → `StatsPage`
  - `/subject/:subjectId/*` → `NotFoundPage`

### 5.2. Chức năng cốt lõi được bảo toàn nguyên vẹn

- **IndexedDB schema v1 giữ nguyên:** `0` thay đổi trong `src/storage/`, không yêu cầu migration, tương thích trực tiếp với dữ liệu người dùng v1.0.0.
- **Cô lập dữ liệu theo môn học:** Tiến độ, bộ lọc, sổ lỗi, đánh dấu, lộ trình, lịch sử thi thử và PDF cá nhân cô lập chặt giữa `IT3190` / `IT3180` / `IT3120`, giữ stale async guard khi chuyển môn nhanh.
- **Sao lưu & khôi phục:** Giữ định dạng `exam-studio-backup-*.json`, giới hạn kiểm tra trước khi parse `10 MB`, chế độ gộp (`merge`) và ghi đè toàn bộ (`replace`) có hộp thoại xác nhận.
- **SRS Flashcard 4 mức:** `Lại`, `Khó`, `Tốt`, `Dễ` kèm tính mốc ôn tiếp theo và điều khiển bàn phím (`Space`, `1–4`, `H`, `←/→`).
- **Luyện tập với gợi ý 3 mức & nháp lưu tự động:** Chuyển câu hoặc reload không mất đáp án đang chọn hay ghi chú nháp.
- **Chấm điểm trung thực (Honest grading):** Không tự động chấm trừ điểm các câu `CONFLICTING` (Nguồn mâu thuẫn) và `UNVERIFIED` (Chưa xác minh); tách bạch rõ số câu `VERIFIED` (Đã xác minh) và `PROVISIONAL` (Tạm thời).
- **Cổng kiểm soát bản quyền & quyền riêng tư (Publication gate):** `resolveMaterialAccess` vẫn khóa tài liệu chưa được phép công bố khi `import.meta.env.DEV = false`; PDF cá nhân chỉ lưu trong IndexedDB trình duyệt, không tải lên máy chủ.
- **Thân thiện ngoại tuyến & in ấn:** Font tự lưu cục bộ (`@fontsource`), dữ liệu pack tĩnh trong `public/packs/`, bản tóm tắt nhanh Cheat Sheet mở đầy đủ khi in/xuất PDF.

---

## 6. Kết quả kiểm thử & xác minh cuối (Phase C)

Các lệnh dưới đây đã được chạy tươi sau đợt hoàn thiện polish cuối cùng (và kiểm tra cổng production build từ đợt verify Phase B):

| Hạng mục | Lệnh chạy | Kết quả | Chi tiết chính |
| --- | --- | --- | --- |
| Lint mã nguồn | `npm run lint` (`eslint .`) | **PASS** (exit `0`) | 0 lỗi |
| Unit & contract test | `npm test` (`vitest run`) | **PASS** (exit `0`) | **6/6 files, 103/103 tests** (`1.80s`) |
| Kiểm tra CSS token | `node scripts/check-css-tokens.mjs --strict-fallbacks` | **PASS** (exit `0`) | **4322 refs** (`135` unique), `0` undefined |
| Kiểm tra dữ liệu học phần | `npm run validate:content` | **PASS** (exit `0`) | `1185` câu hỏi duy nhất, `44` bài học, `233` thẻ flashcard, `7` cheat sheet, `141` học liệu; 0 lỗi/cảnh báo/link hỏng/nhiễu chéo môn |
| Typecheck & Production build | `npm run build` (`tsc --noEmit && vite build`) | **PASS** (exit `0`) | **2340 modules**, `3.13s` |
| Audit UX tự động v1.1 | `run-v11-audit.mjs --url http://127.0.0.1:5179` | **PASS** (exit `0`, `2m5s`) | **31/31 PASS, 0 FAIL, 0 SKIP**, `stepErrors=0`, **92/92** ảnh chụp tươi, `MISSING_H1 (non-mock): 0`, `headingSkips: 0` cả 6 nhóm viewport/theme |
| Playwright E2E tổng thể | `v11-ux-redesign.spec.ts`, `critical-flows.spec.ts`, `regressions.spec.ts` | **PASS** (exit `0`, `43.9s`) | **48 passed / 0 failed / 12 skipped** (12 skip là test desktop-only trên `mobile-chromium`); `CF-10` hoàn tất trong `851ms` (desktop) và `919ms` (mobile) |
| Kiểm tra Publication Gate (prod build, Phase B) | `vite preview` cổng `4180` + quét `dist/` | **PASS** | `dist/` chứa **`0` tệp `.pdf`** và không có `dist/local-materials/`; `import.meta.env.DEV=false` kích hoạt khóa tài liệu hạn chế trong `src/core/engine/packLoader.ts:578-629`; `GET /subject/it3190/library/it3190-mat-001` trả `HTTP 200 text/html` (SPA `2161B`); `GET /local-materials/probe.pdf` và `/local-materials/it3190/L0.pdf` trả `HTTP 400 application/json` (`Invalid materialId format`) |

**Kiểm tra điểm sửa polish trọng điểm (Phase C):**
- **`AC-14` Toast overlap:** 1 toast sau khi trả lời sai (`top=806.6..884`, `left=1104..1424`, `320×77.4px`) và 2 toast xếp chồng sau khi đánh dấu (`749.4..826.8` và `834.8..884`, `320×49.2px`) đều trả `overlapsActions=false`, `overlapsBottomNav=false`, `overlapsOption=false`, `overlapsCardHeader=false`.
- **`#export-scope-select` (Settings):** chiều cao `38px` (`280×38`) trên desktop `1440×900` và `44px` (`358×44`) trên mobile `390×844`.
- **Kiểm tra trực quan ảnh chụp (read-only spot-check):** **9/9 ảnh** vừa chỉnh sửa đạt `PASS` (`0` P0, `0` P1) trên `19-settings`, `08-exams-it3190`, `07-practice-answered-it3190`, `06-practice-it3190` Dark, `11-mock-runner-it3190`, `16-library-it3190`, `11-practice-it3120-light` (UML 2×2), `mobile-light/15-mistakes-it3190` và `mobile-light/06-lesson-detail-it3190`.

---

## 7. Git diff summary & commit SHA

- **Nhánh:** `main` (không push, `0` remote được cấu hình)
- **Checkpoint v1.0.0 bảo toàn:** tag `checkpoint-v1.0.0-pre-ux-redesign` / nhánh `checkpoint/v1.0.0-pre-ux-redesign` → `498a8423e2ec6121e1603823ba8fa905500a3286`
- **Commit UX Redesign v1.1:** `eef218fed3a7bbec95b31c4bcf0ff302641978a8`

```text
eef218f feat: deliver Exam Studio v1.1 learning-first UX redesign
498a842 chore: record v1.0.0 checkpoint SHA and handover ZIP manifest
2727d91 feat: deliver Exam Studio v1.0.0 Final Exam Edition (G0-G5 PASS)
```

**Thống kê thay đổi (`git diff --stat checkpoint-v1.0.0-pre-ux-redesign..eef218f`):**

```text
 index.html                                    |    4 +-
 src/app/AppContext.tsx                        |   75 +-
 src/app/Layout.tsx                            | 1101 +++++----
 src/app/layout.css                            |  952 ++++----
 src/app/routes.ts                             |   93 +
 src/components/CollapsiblePanel.tsx           |    7 +-
 src/components/FigureViewer.tsx               |   13 +
 src/components/PdfViewer.tsx                  |  148 +-
 src/components/SectionTabs.tsx                |   76 +
 src/components/SourceLinkChip.tsx             |    6 +-
 src/components/StatusBadge.tsx                |   33 +-
 src/components/ThemeToggle.tsx                |   27 +-
 src/components/components.css                 |  129 +-
 src/core/utils/studentText.ts                 |   99 +
 src/features/bookmarks/BookmarksPage.tsx      |  794 ++++---
 src/features/cheatsheet/CheatSheetPage.tsx    |  839 ++++---
 src/features/exams/MockExamPage.tsx           |  390 ++--
 src/features/exams/MockExamRunnerPage.tsx     |  185 +-
 src/features/exams/OriginalExamDetailPage.tsx |  586 +++--
 src/features/exams/OriginalExamsPage.tsx      |  722 +++---
 src/features/exams/exams.css                  |  645 +++++-
 src/features/flashcards/FlashcardsPage.tsx    | 1211 +++++-----
 src/features/knowledge/KnowledgePage.tsx      |  977 ++++----
 src/features/knowledge/LessonDetailPage.tsx   |  507 +++--
 src/features/library-notes.css                |  919 +++++---
 src/features/library/LibraryPage.tsx          | 1590 +++++--------
 src/features/library/MaterialViewerPage.tsx   | 1840 +++++++--------
 src/features/mistakes/MistakesPage.tsx        |  976 ++++----
 src/features/overview/SubjectOverviewPage.tsx |  997 +++------
 src/features/overview/overview-v11.css        |  913 ++++++++
 src/features/practice/IssueReportModal.tsx    |   10 +-
 src/features/practice/PracticePage.tsx        | 2970 ++++++++++++++++---------
 src/features/practice/QuestionCard.tsx        |  657 ++++--
 src/features/practice/practice.css            | 1104 +++++++--
 src/features/review-v11.css                   | 1040 +++++++++
 src/features/roadmap/RoadmapPage.tsx          | 1413 ++++++------
 src/features/stats/StatsPage.tsx              |  299 +--
 src/features/study.css                        | 2823 +++++++++++++----------
 src/pages/GuidePage.tsx                       |  545 ++---
 src/pages/HomePage.tsx                        | 1136 +++-------
 src/pages/NotFoundPage.tsx                    |   85 +-
 src/pages/SettingsPage.tsx                    | 1340 ++++++-----
 src/pages/home-settings.css                   | 2035 +++++++----------
 src/styles/base.css                           |    8 +
 src/styles/tokens.css                         |  109 +-
 tests/e2e/critical-flows.spec.ts              |   19 +-
 tests/e2e/regressions.spec.ts                 |   31 +-
 tests/e2e/v11-ux-redesign.spec.ts             |  709 ++++++
 48 files changed, 19015 insertions(+), 14172 deletions(-)
```

---

## 8. Cấu trúc gói Review ZIP

Gói đánh giá cho chủ dự án (`~/Desktop/Exam-Studio-v1.1-UX-Redesign-Review.zip`, không chứa `node_modules`, `.pdf`, `.env`, khóa bí mật hay thư mục tài liệu gốc):

```text
Exam-Studio-v1.1-UX-Redesign-Review/
├── UX-REDESIGN-SUMMARY.md        # Bản sao báo cáo tổng kết này
├── BEFORE-AFTER-METRICS.json     # Dữ liệu đo 31 tiêu chí AC & đối chiếu chi tiết từng trang
├── git-diff-summary.txt          # Checkpoint tag SHA, HEAD SHA, git log gần nhất & git diff --stat
├── before-after/                 # Các cặp ảnh đối chiếu trực tiếp <tên-màn>__BEFORE.png / __AFTER.png
│   ├── desktop-1440-light/       # 15 cặp màn hình desktop 1440×900 nền sáng
│   ├── desktop-1440-dark/        # 5 cặp màn hình desktop 1440×900 nền tối
│   ├── laptop-1280-light/        # 7 cặp trạng thái trên laptop 1280×720, Focus Mode & UML IT3120
│   ├── mobile-390-light/         # 10 cặp màn hình mobile 390×844 nền sáng
│   └── mobile-390-dark/          # Các cặp màn hình mobile 390×844 nền tối
└── screenshots-after/            # Toàn bộ 92 ảnh chụp After đầy đủ (Light/Dark desktop, laptop, mobile 390 & 375)
    ├── desktop-light/
    ├── desktop-dark/
    ├── desktop-states/
    ├── mobile-light/
    ├── mobile-dark/
    └── mobile-small-light/
```

---

## 9. Danh sách vấn đề / lưu ý nhỏ còn tồn tại (non-blocking)

1. **WebKit Playwright binary chưa cài trong cache máy chủ:** Toàn bộ kiểm thử tự động & audit 92 ảnh đã được xác minh đầy đủ trên **Chromium desktop (`1440×900`, `1280×720`)** và **Chromium mobile (`390×844`, `375×667`)**; cần tải WebKit cache nếu muốn chạy kiểm thử riêng trên engine Safari.
2. **Middleware preview cục bộ (`scripts/vite-local-materials.ts`):** `configurePreviewServer` chủ đích gắn `createLocalMaterialsMiddleware` để xem tài liệu khi chạy `vite preview` trên máy cá nhân. Bản tĩnh `dist/` hoàn toàn chứa **`0` tệp `.pdf`** và không có middleware này khi deploy lên Cloudflare hoặc static hosting.
3. **12 test E2E bị skip trên `mobile-chromium`:** Toàn bộ là các bài kiểm thử được đánh dấu `desktop-only` theo thiết kế test suite (không phải lỗi hay test bỏ qua tạm thời); `48/48` bài thực thi đều đạt `PASS`.
4. **Cảnh báo font vô hại từ PDF.js:** `L0-intro.pdf` phát sinh 1 cảnh báo nội bộ của PDF.js (`TT: undefined function: 32`) khi giải mã TrueType hint; trang PDF vẫn render đầy đủ và không tạo console/page error.
5. **Sai số đo DOM của lớp giả `::after` trên mobile Practice:** `run-v11-audit.mjs` báo `scrollWidth - clientWidth` (`4–8px`) ở 3 nút gọn (`Bộ lọc`, `⋯`, `Đánh dấu`) do kỹ thuật `::after` mở rộng vùng chạm `44px`; chữ không bị cắt và tràn ngang toàn trang là `0px`.
6. **Lưu ý trực quan mức P2 từ spot-check 9 ảnh cuối:**
   - Toast tạm thời (tự ẩn sau ~3,8 giây, rộng `320px`, có nút đóng `×`) ở góc dưới-phải `1440×900` thoát hoàn toàn header, bộ lọc, các phương án và action bar, nhưng khi lời giải bung dài có thể chạm nhẹ ~80px mép phải 1–2 dòng cuối bên dưới nếu hiển thị cùng lúc.
   - 2 chip nguồn tham chiếu trong phần lời giải của `it3190-q-ck211-002` vẫn giữ mã định vị câu gốc dạng `Câu Q40 (#8d15ad)` / `Câu Q39 (#f03cfa)` lấy trực tiếp từ trường `questionNumber` trong content pack.
   - Bảng ký hiệu ở mục E bài `it3190-les-01-ml-intro-overfitting` có 1 ô chứa chuỗi LaTeX thô (`\operatorname{error}_{\text{train}}` / `\operatorname{error}_{\text{test}}`) tồn tại sẵn trong dữ liệu gốc v1.0.0 (chưa sửa trong phiên này để tuân thủ nghiêm phạm vi không chỉnh sửa content pack).
7. **Các blocker ngoài phạm vi UX giữ nguyên từ v1.0.0:** `BLK-PUB-RIGHTS` (quyền công bố tệp PDF gốc bản quyền) và `BLK-CF-AUTH` (xác thực/phê duyệt triển khai Cloudflare) giữ nguyên trạng thái, chưa thực hiện deploy công khai.

---

## 10. Trạng thái cuối

`EXAM_STUDIO_V1_1_UX_REDESIGN_READY_FOR_OWNER_REVIEW`
