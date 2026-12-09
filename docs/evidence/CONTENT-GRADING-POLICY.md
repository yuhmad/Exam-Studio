# Chính sách Nội dung, Nhãn xác minh & Chấm điểm — Exam Studio v1.1 (Wave F2)

- **Nhánh tích hợp:** `release/v1.1.0-integration` (merge base F0 `05edfb4`, kết hợp Swarm A `4f47293` + Swarm B `697030d` từ baseline v1.0.0 `498a842`)
- **Phạm vi dữ liệu:** `1.607` câu hỏi (`1.507 VERIFIED` — 93.8%, `67 PROVISIONAL`, `14 CONFLICTING`, `19 UNVERIFIED`), `42` đề thi/quiz, `44` bài học (`118/118` self-check `VERIFIED`), `245` flashcards, `7` cheat sheets (`131` mục). **Không** ép nâng 100 câu chưa `VERIFIED` sang `VERIFIED`; `0` câu `CONFLICTING`/`UNVERIFIED` mang `correctOptionIds`.

---

## 1. Bốn mức xác minh & nhãn tiếng Việt chuẩn

Đồng bộ trên toàn bộ nguồn định nghĩa trung tâm (`src/core/utils/studentText.ts`, `src/core/types/content.ts`, `src/components/StatusBadge.tsx`), engine (`grading.ts`, `mockExam.ts`), và các trang tính năng (`PracticePage`, `QuestionCard`, `OriginalExamDetailPage`, `MistakesPage`, `BookmarksPage`):

| Mã trạng thái | Nhãn chuẩn (đầy đủ) | Nhãn rút gọn (`compact`) | Chấm điểm chính thức | Ghi Sổ tay lỗi sai |
| --- | --- | --- | :---: | :---: |
| `VERIFIED` | **Đã xác minh** | `Xác minh` | Có (khớp chính xác 100%) | Có (khi sai) |
| `PROVISIONAL` | **Đáp án tham khảo** | `Tham khảo` | Không (so sánh tham khảo tách riêng) | Không |
| `CONFLICTING` | **Đáp án còn mâu thuẫn** | `Mâu thuẫn` | Không (`correctOptionIds: []`) | Không |
| `UNVERIFIED` | **Chưa đủ dữ kiện** | `Thiếu dữ kiện` | Không (`correctOptionIds: []`) | Không |

- **Chống tràn badge:** `.es-badge` tại `src/components/components.css` bổ sung `min-width: 0` kết hợp `max-width: 100%` và `.es-badge__label` ellipsis để nhãn dài (`Đáp án còn mâu thuẫn`) không gây tràn ngang trên màn hình hẹp (`375px`/`390px`).

---

## 2. Quy tắc theo từng chế độ học & thi

### 2.1. Luyện tập (`PracticePage.tsx`)
- **Mặc định an toàn:** `DEFAULT_FILTERS.verificationStatus = 'VERIFIED'`. Giá trị mặc định `'VERIFIED'` được tính là `0` bộ lọc đang bật (`countActiveFilters`), giữ URL gọn (không thêm `?status=VERIFIED`) và không thêm chip/nút nào phía trên màn hình đầu (bảo toàn ngưỡng `AC-11` / `AC-12`).
- **Tùy chọn mở rộng chủ động:** Trong *Bộ lọc nâng cao*, người học có thể chọn **`Tất cả mức xác minh — gồm câu chưa xác minh (N)`** (`?status=ALL`) hoặc từng trạng thái `Đáp án tham khảo`, `Đáp án còn mâu thuẫn`, `Chưa đủ dữ kiện` kèm số lượng đếm chéo trực tiếp.
- **Bảo toàn liên kết sâu & phiên v1.0.0:**
  - Deep-link `?q=<questionId>` trỏ tới câu không phải `VERIFIED` (hoặc `?mode=bookmarks`, `?mode=mistakes` không truyền `status` tường minh) tự động mở rộng về `ALL` (`''`) để không ẩn mất câu đã lưu.
  - Phiên lưu mới ghi `verificationStatus: filters.verificationStatus || 'ALL'`; phiên cũ v1.0.0 có `verificationStatus: ''` (mặc định cũ) tự nâng cấp sang `'VERIFIED'` khi khôi phục.

### 2.2. Đề thi thử tạo tự động (`MockExamPage.tsx`, `mockExam.ts`) — *Quyết định #1*
- **Chặt chẽ `VERIFIED`-only:** Loại bỏ checkbox `includeProvisional` khỏi giao diện tạo đề thi thử tự động (`includeProvisional: false` cố định). Không tự bù bằng `PROVISIONAL`, `CONFLICTING` hay `UNVERIFIED`.
- **Xử lý thiếu quỹ câu (Shortfall) theo lựa chọn tường minh của người dùng:** Khi `requestedCount > customPoolStats.totalEligible`, hệ thống **không** tự cắt ngầm để cho bấm thi ngay:
  - Nút `Bắt đầu thi` bị vô hiệu hóa kèm thông báo `Cần điều chỉnh (tối đa X câu)`.
  - Banner cảnh báo (`data-testid="mock-shortfall-banner"`) cung cấp tối đa 2 nút hành động rõ ràng: **`Dùng X câu đã xác minh`** (cập nhật `requestedCount`) và **`Xóa bộ lọc để mở rộng quỹ câu`** (khi đang lọc chương/chủ đề/độ khó).
- **Thi lại đề tự chọn cũ (`handleRetakeAttempt`):** Lọc giữ duy nhất các câu còn ở trạng thái `VERIFIED` trong gói hiện tại và khử trùng theo bảng 16 cặp chuẩn; thông báo bằng toast nếu có câu bị loại (ví dụ 3 câu hạ cấp từ `VERIFIED` trong Swarm B).

### 2.3. Đề thi thật / Đề gốc (`OriginalExamsPage.tsx`, `OriginalExamDetailPage.tsx`, `MockExamRunnerPage.tsx`)
- **Bảo toàn nguyên trạng:** Giữ đủ danh sách, thứ tự gốc `exam.questionOrder` (`0` câu thiếu, `0` câu `GENERATED_PRACTICE`), không bỏ câu chưa `VERIFIED`.
- **Số thứ tự câu theo đề gốc:** `formatOriginalExamQuestionLabel()` hiển thị mã câu gốc (VD: `Q2 (1/44)`) trên cả trang Đọc/Luyện đề gốc lẫn phòng Thi thử theo đề gốc (`MockExamRunnerPage`).
- **Không gắn nhầm nhãn `Đủ đề` cho đề thiếu số câu:** `getEffectiveExamCompleteness()` chỉ trả về `COMPLETE` khi `completeness === 'COMPLETE'` **và** `actualQuestionCount >= expectedQuestionCount`. Nhờ đó 3 đề IT3180 có `actual < expected` (`it3180-exam-lms-final` 42/50 [8 vị trí trùng cùng đề Moodle], `it3180-exam-20221-kip31-final` 44/45 [1 vị trí trùng], `it3180-exam-20242-lms-ch06` 20/21) hiển thị/lọc đúng là `PARTIAL` (`Một phần`).
- **Làm sạch tiêu đề lỗi thời:** Bỏ hậu tố `" — Một phần"` ở `it3120-exam-20211-final` trong `public/packs/it3120/exams.json` vì đề đã số hóa đủ `40/40 COMPLETE` (giữ nguyên ID).
- **Minh bạch mẫu số chấm điểm & `NO_KEY`:**
  - `OriginalExamDetailPage` hiển thị rõ `V/total đã xác minh`, số câu tách riêng/không chấm chính thức, và mẫu số `Đúng C/verifiedChecked câu xác minh` sau khi kiểm tra.
  - Với đề có `answerKeyStatus === 'NO_KEY'` nhưng đã có câu chứng minh độc lập từ slide/giáo trình (như `it3180-exam-20252-review197`: `170/197 VERIFIED`), hiển thị nhãn `Đề gốc không kèm barem` kèm chú thích nguồn xác minh trong bảng Thông tin đề gốc.

---

## 3. Bảo vệ dữ liệu lịch sử & thay đổi đáp án v1.0.0 → v1.1.0

- **Dexie `exam_studio_v1` giữ nguyên schema v1:** Không chạy migration phá hủy; giữ nguyên toàn bộ `questionProgress`, `questionDrafts`, `practiceSessions`, `examAttempts`, `mistakes`, `bookmarks`, `lessonProgress`, `flashcardProgress`, `roadmapPlans`, `readingProgress`, `issueReports`, `customPdfs`.
- **100% ID baseline v1.0.0 được bảo toàn:** `1.185 / 1.185` ID cũ tồn tại nguyên vẹn (`0` xóa/đổi tên).
- **Biến động đáp án (`498a842 → 697030d`):**
  - `220` câu tăng `answerContractVersion: 1 → 2` (`10` IT3190, `23` IT3180, `187` IT3120).
  - `105` câu thay đổi `correctOptionIds` (`2` IT3190, `11` IT3180, `92` IT3120) — **`0` câu thay đổi mà không tăng `answerContractVersion`**.
  - `3` câu hạ cấp từ `VERIFIED`: `it3180-q-lms-185` (`VERIFIED → CONFLICTING []`), `it3180-q-m67-017` (`VERIFIED → CONFLICTING []`), `it3120-q-ck242k5-008` (`VERIFIED → UNVERIFIED []`).
- **Đóng băng điểm thi lịch sử (`buildReportFromSnapshot`):** Khi mở lại lượt thi đã nộp (`submitted` / `expired`) trong `MockExamRunnerPage`, báo cáo mặc định dựng trực tiếp từ `attempt.snapshot` đã lưu tại thời điểm nộp bài (khớp 1:1 với bảng lịch sử ở `MockExamPage` và thống kê ở `StatsPage`), phát hiện `staleContractQuestionIds` để cảnh báo minh bạch, và cung cấp nút chuyển **chỉ đọc** `"So sánh với đáp án mới nhất"` (không bao giờ ghi đè `attempt.snapshot` trong Dexie).

---

## 4. Gom nhóm chuẩn 16 cặp trùng chính xác cũ — *Quyết định #2*

Lưu tại `src/core/engine/canonicalDuplicates.ts` đúng **16** cặp `EXACT_STEM_OPTIONS_FIGURE` (`optionJaccard = 1.0`, `triggersAuditWarn = true`, `16/16 VERIFIED ↔ VERIFIED`, `16/16 keyParity = true`, `0` lệch `chapterId`/`topicId`/`sourceType`) từ `docs/swarm-b/DUPLICATE-ALIAS-MAP.json`:

| Môn | Legacy ID | Canonical ID |
| --- | --- | --- |
| `it3120` | `it3120-q-ck222b-013` | `it3120-q-ck222a-002` |
| `it3120` | `it3120-q-ck211-002` | `it3120-q-ck222a-003` |
| `it3120` | `it3120-q-ck222b-017` | `it3120-q-ck222a-004` |
| `it3120` | `it3120-q-ck222b-009` | `it3120-q-ck222a-006` |
| `it3120` | `it3120-q-ck222b-018` | `it3120-q-ck222a-007` |
| `it3120` | `it3120-q-ck222b-010` | `it3120-q-ck222a-008` |
| `it3120` | `it3120-q-ck222b-016` | `it3120-q-ck222a-010` |
| `it3120` | `it3120-q-ck222b-014` | `it3120-q-ck222a-012` |
| `it3120` | `it3120-q-ck222b-012` | `it3120-q-ck222a-014` |
| `it3120` | `it3120-q-ck211-001` | `it3120-q-ck222b-007` |
| `it3180` | `it3180-q-lms-202` | `it3180-q-lms-197` |
| `it3180` | `it3180-q-lms-206` | `it3180-q-lms-198` |
| `it3180` | `it3180-q-lms-200` | `it3180-q-lms-199` |
| `it3180` | `it3180-q-lms-205` | `it3180-q-lms-201` |
| `it3180` | `it3180-q-lms-204` | `it3180-q-lms-203` |
| `it3180` | `it3180-q-f71-023` | `it3180-q-lms-249` |

- **9 cặp còn lại (`triggersAuditWarn = false`) KHÔNG được gộp** vì là biến thể ảnh/ngữ nghĩa hoặc câu hỏi khác nhau (`it3120-q-to242a-003` vs `to242b-004`, `it3120-q-to242a-011` vs `to242b-001`).
- **Phạm vi áp dụng:** Chỉ khử trùng trong lấy mẫu và đếm quỹ câu Auto Mock (`it3190: 135`, `it3180: 937` [gộp `6` trùng], `it3120: 419` [gộp `10` trùng] — `0` thiếu hụt trên cả `31/31` chương của blueprint mặc định). Luyện tập, Tổng quan và Thống kê giữ nguyên đủ `1.607` ID (`141 / 1.003 / 463`) để số liệu đồng bộ 1:1.

---

## 5. Sửa thống kê chương Cheat Sheet (IT3190 & toàn bộ 3 môn)

- **Nguyên nhân gốc:** `scripts/generate-content-reports.mjs:574-592` chỉ cộng `csEntriesByChapter` khi sheet gốc có `cs.chapterId`, bỏ qua `group.topicId`. Do cả `7/7` cheat sheet đều là tờ tổng hợp liên chương (`cs.chapterId` để trống), báo cáo cũ hiển thị `cheatSheetEntries: 0` cho toàn bộ chương (gồm cả `12/12` chương IT3190).
- **Khắc phục:**
  - `scripts/generate-content-reports.mjs`: tra cứu `cs.chapterId ?? topicToChapterId.get(g.topicId)` theo từng nhóm (khớp hoàn toàn logic runtime của `CheatSheetPage`).
  - `src/features/cheatsheet/CheatSheetPage.tsx`: hiển thị số mục đồng bộ `({N} mục)` ngay trong dropdown chọn chương và ghi chú rõ các mục thuộc nhóm công thức nhanh liên chương (VD trên IT3190: 51 mục chính phân bố trên đủ `12/12` chương + 12 mục thẻ công thức nhanh liên chương `CH2–CH4`/`CH5–CH7`/`CH8–CH12` gắn tại `ch-03`/`ch-05`/`ch-08` = **63** mục; IT3180 = **39** mục; IT3120 = **29** mục; tổng = **131** mục).
