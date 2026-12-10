# RC1 Baseline Audit — Exam Studio v1.3.0 RC2 (Wave R0.1)

- **Ngày kiểm toán:** `2026-12-10`
- **Phạm vi:** Kiểm toán chỉ đọc (read-only) trạng thái nền `v1.3.0-RC1` trước khi thực hiện nâng cấp **RC2 (Global UI/UX Polish, Materials Restoration & Functional Integrity)**.
- **Snapshot nội dung chi tiết:** [`docs/v1.3/rc2/RC1-CONTENT-MANIFEST.json`](./RC1-CONTENT-MANIFEST.json)

---

## 1. Tham Chiếu Git & Worktree (Không Phá Hủy)

| Thuộc tính | Giá trị xác minh |
| --- | --- |
| Worktree Root | `<WORKTREE_ROOT>` |
| Active Branch | `feature/oop-expansion` |
| RC1 Baseline HEAD SHA | `f29ef86218d8cd5d86ed6aca0a2d87869e165897` |
| Production `main` SHA (`v1.2.0`) | `3dc81438f6a83cec2d1e405b4c95102ece3e0479` |
| Working Tree Status (tại thời điểm R0.1) | **Clean** (`0` modified/untracked files) |
| Chính sách bảo toàn | Không tạo commit/tag/push trong Wave R0.1; không chạm `main`, production Worker `exam-studio`, hay production D1 `exam-studio-sync-db`. |

---

## 2. Xác Minh Toàn Vẹn Nội Dung RC1 (4 Môn — 36 Pack Shards)

Đối chiếu thực tế từ `public/packs/{it3190,it3180,it3120,it3100}/*.json`, `public/figures/`, và `docs/content/PUBLICATION-MANIFEST.json` (SHA-256 của cả **36 pack shards** đã lưu trong `RC1-CONTENT-MANIFEST.json`):

| Môn học | Schema | Shards | Chương | Chủ đề | Bài học | Câu hỏi | `VERIFIED` | `PROVISIONAL` | `CONFLICTING` | `UNVERIFIED` | Đề thi | Flashcards | Cheat Sheets (Entries) | Hình vẽ | Tài liệu (`APPROVED_PUBLIC`) |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`IT3190`** (ML&DM) | `1.0.0` | 9 | 12 | 24 | 14 | 141 | 135 | 3 | 2 | 1 | 5 | 77 | 2 | 11 | 20 (`20`) |
| **`IT3180`** (CNPM) | `1.0.0` | 9 | 9 | 23 | 16 | 1,003 | 943 | 38 | 6 | 16 | 19 | 84 | 3 | 168 | 83 (`82`) |
| **`IT3120`** (PTTKHT) | `1.0.0` | 9 | 10 | 19 | 14 | 463 | 429 | 26 | 6 | 2 | 18 | 84 | 2 | 321 | 38 (`37`) |
| **`IT3100`** (OOP) | `1.1.0` | 9 | 12 | 36 | 13 | 485 | 413 | 63 | 9 | 0 | 18 | 126 | 3 | 0 | 56 (`0`) |
| **TỔNG RC1** | — | **36** | **43** | **102** | **57** | **2,092** | **1,920** | **130** | **23** | **19** | **60** | **371** | **10 (`172`)** | **500** | **197 (`139`)** |

- **Phân bố theo `questionType` (2,092 câu):** `single_choice: 1,772`, `multiple_choice: 205`, `true_false: 62`, `short_answer: 21`, `written_code: 32`.
- **Đối chiếu chuẩn RC1:** **KHỚP 100%** trên mọi chỉ số (`2,092` câu hỏi, `1,920 VERIFIED`, `60` đề thi, `57` bài học, `371` flashcards, `172` mục cheat sheet, `500` hình vẽ, `139` PDF nền đã duyệt).
- **`docs/content/PUBLICATION-MANIFEST.json`:** `197` entries (SHA-256 `3d5c12823bf079372acbc92575d0936597771f03ba82107e7fa3c701b2ddefff`):
  - `APPROVED_PUBLIC`: **139** (`it3190: 20`, `it3180: 82`, `it3120: 37`, `it3100: 0`)
  - `PENDING_OWNER_REVIEW`: **37** (`it3100`)
  - `HOLD_PRIVACY`: **17** (`it3100`)
  - `DUPLICATE_ALIAS`: **2** (`it3180: 1`, `it3100: 1`)
  - `LOCAL_ONLY`: **2** (`it3120: 1`, `it3100: 1`)

---

## 3. So Sánh Trực Tuyến Chỉ Đọc: Production `v1.2.0` vs. Preview `RC1`

Mọi kiểm tra dưới đây đều chỉ thực hiện `GET` / `HEAD` công khai (không đọc dữ liệu người dùng, không thay đổi trạng thái hệ thống):

| Endpoint | Production `v1.2.0` (`<production-worker>.workers.dev`) | Preview `RC1` (`<preview-worker>.workers.dev`) | Nhận định |
| --- | --- | --- | --- |
| `GET /` | `200 text/html` | `200 text/html` + `X-Robots-Tag: noindex, nofollow` | Cả hai hoạt động; Preview có `noindex, nofollow` đúng chuẩn. |
| `GET /api/health` | `200` (`appVersion: "1.2.0"`, `dbConnected: true`, `authConfigured: true`) | `503 degraded` (`appVersion: "1.3.0"`, `dbConnected: false`, `authConfigured: false`) | Production `v1.2.0` nguyên vẹn 100%; Preview RC1 cô lập Guest-mode đúng thiết kế. |
| `HEAD /materials/it3190/it3190-mat-001-46da039a.pdf` | **`200 application/pdf`** | **`404 text/plain; charset=utf-8`** | **PHÁT HIỆN HỒI QUY RC1:** 139 PDF nền chưa được stage vào `dist/materials/` ở bản build RC1! |
| `HEAD /materials/it3180/it3180-mat-001-bedf2de9.pdf` | **`200 application/pdf`** | **`404 text/plain; charset=utf-8`** | Xác nhận hồi quy staging trên `IT3180`. |
| `HEAD /materials/it3120/it3120-mat-001-b4cd941d.pdf` | **`200 application/pdf`** | **`404 text/plain; charset=utf-8`** | Xác nhận hồi quy staging trên `IT3120`. |
| `HEAD /materials/it3100-mat-001.pdf` | `404` | `404 text/plain; charset=utf-8` | Đúng chính sách default-deny hiện tại ở RC1 (sẽ cập nhật các PDF OOP sạch ở Wave R2). |

> **Kết luận bất thường lớn nhất của RC1:** Toàn bộ 139 PDF `APPROVED_PUBLIC` của 3 môn nền (`IT3190`, `IT3180`, `IT3120`) đang trả `200 application/pdf` trên Production `v1.2.0` nhưng trả `404` trên Preview `RC1` do chưa chạy bước staging PDF vào `dist/materials/` và do đường dẫn worktree + thư mục `Subjects/` mới. Wave R1 (`legacy-materials`) có nhiệm vụ khắc phục dứt điểm và khóa fail-closed.

---

## 4. Kiến Trúc Layout, Breakpoints & Cloud Sync Contract Hiện Hành

### 4.1. Các tệp giao diện trọng yếu cho RC2 Global UI/UX Polish
- **Luyện tập & Thẻ câu hỏi:** `src/features/practice/PracticePage.tsx`, `src/features/practice/QuestionCard.tsx`, `src/features/practice/practice.css`
- **Thi thử & Đề thi gốc:** `src/features/exams/MockExamPage.tsx`, `src/features/exams/MockExamRunnerPage.tsx`, `src/features/exams/OriginalExamDetailPage.tsx`, `src/features/exams/exams.css`
- **Xem tài liệu & Split-pane:** `src/components/SourceViewerSplitLayout.tsx`, `src/components/sourceViewer.css`, `src/features/library/LibraryPage.tsx`, `src/features/library/MaterialViewerPage.tsx`, `src/features/library-notes.css`
- **Thiết kế chung & Tokens:** `src/styles/tokens.css`, `src/styles/base.css`, `src/components/components.css`, `src/pages/home-settings.css`

### 4.2. Các điểm ngắt Responsive hiện hành (`@media`)
- **Desktop / Tablet rộng:** `max-width: 1239px` (`library-notes.css`), `max-width: 1180px` (`tokens.css`), `max-width: 1120px` (`study.css`), `max-width: 1080px` (`library-notes.css`).
- **Tablet / Laptop hẹp:** `max-width: 960px` (`practice.css`, `exams.css`), `max-width: 959px` (`components.css`, `library-notes.css`, `study.css`), `max-width: 900px` (`overview-v11.css`, `library-notes.css`), `max-width: 860px` (`review-v11.css`, `study.css`).
- **Mobile & Touch:** `max-width: 768px` / `pointer: coarse` (`base.css`, `components.css`, `practice.css`, `exams.css`, `review-v11.css`, `study.css`, `home-settings.css`), `max-width: 640px` / `560px` / `520px` / `480px` / `420px` / `400px`.
- **Màn hình thấp (landscape / split):** `max-height: 620px` (`base.css`, `practice.css`, `exams.css`, `sourceViewer.css`, `study.css`), `max-height: 700px and max-width: 768px` (`review-v11.css`).
- **Ràng buộc RC2:** Mọi cải tiến thanh hành động cố định (fixed/sticky primary action bar) trên Desktop (`PracticePage`/`QuestionCard`) **không được phá vỡ** hành vi sticky/docked hiện có trên Mobile (`<= 768px` / `pointer: coarse`).

### 4.3. Hằng số Cloud Sync Contract (Bất biến trong RC2)
- `DB_SCHEMA_VERSION = 2` (`src/storage/db.ts:69`)
- `SYNC_PROTOCOL_VERSION = 1` (`shared/sync-contract.ts:29`)
- `SYNC_CAPABILITIES_HEADER = 'X-Exam-Studio-Sync-Caps'` (`shared/sync-contract.ts:34`)
- RC2 không thay đổi schema D1 (`migrations/0001_init.sql`) hay schema IndexedDB/Dexie (`DB_SCHEMA_VERSION = 2`), bảo toàn 100% tương thích ngược v1.2 ↔ v1.3.

---

## 5. Giới Hạn Hạ Tầng Cloudflare Free Tier (`$0/tháng`)

| Tài nguyên | Giới hạn Cloudflare Free Tier | Mức RC1 hiện tại (`dist/`) | Ngân sách cho RC2 (kèm 139 PDF nền + PDF OOP sạch) |
| --- | --- | --- | --- |
| Static Assets — Tổng số file | `20,000` files / Worker | `740` files (3.7%) | Dự kiến `~910–940` files (`< 5%` trần) |
| Static Assets — Kích thước tối đa / file | **`25 MiB`** (cứng) | `5.73 MiB` (`it3180/questions.json`) | Mọi PDF đã duyệt & nén (`m002`, `m011`) bắt buộc **`<= 20 MiB`** (`< 25 MiB` trần) |
| Static Assets — Băng thông tĩnh | Không giới hạn trên Workers Static Assets | `45.48 MiB` tổng bundle | Dự kiến `~280–450 MiB` tổng static assets (vẫn `$0/tháng`) |
| Workers Requests | `100,000` requests/ngày (chỉ tính request chạy Worker code, không tính static asset thuần) | `0` trong Guest Mode | Giữ nguyên Guest-mode không tốn Worker quota |
| D1 Database — Storage | `5 GB` / DB, tối đa `10` DB / tài khoản | `0` trên preview RC1 (`2/10` DB trên tài khoản) | Preview giữ cô lập không dùng D1 production |
| D1 Database — Reads / Writes | `5,000,000` rows read/ngày · `100,000` rows written/ngày | `0` trên preview RC1 | Không đổi trong RC2 |
