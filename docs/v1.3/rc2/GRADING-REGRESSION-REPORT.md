# Grading & Anti-Double-Submit Regression Report — Exam Studio v1.3.0 RC2

- **Ngày kiểm tra:** `2026-12-10`
- **Nhánh:** `feature/oop-expansion` (RC2)
- **Kết luận:** **PASS** — Toàn bộ bộ kiểm thử chấm điểm (`tests/unit/it3100-grading.test.ts`, `tests/unit/engine.test.ts`, `tests/unit/f2-content-grading-policy.test.ts`) vượt qua 100% (`0` thay đổi phá vỡ `grading.ts`), đồng thời lỗi bấm/Enter trùng lặp (`UX-003`) đã được khóa chặt ở tầng UI và xác minh không tạo bản ghi/toast trùng.

---

## 1. Kết Quả Unit Tests Chấm Điểm & Chính Sách Xác Minh (`npm run test`)

| Suite | File | Kết quả | Phạm vi xác minh |
| --- | --- | :---: | --- |
| IT3100 5-Type Grading | `tests/unit/it3100-grading.test.ts` | **13 / 13 PASS** | `single_choice`, `multiple_choice` (`EXACT_SET`), `true_false`, `short_answer` (8 normalization policies), `written_code` (`SELF_CHECK` tách riêng khỏi tỷ lệ trắc nghiệm & `wrongQuestionIds`), loại trừ tuyệt đối `CONFLICTING`/`UNVERIFIED` khỏi auto-grade |
| Core Quiz & Mock Engine | `tests/unit/engine.test.ts` | **18 / 18 PASS** | Chấm điểm lõi, bộ lọc đề thi, xây dựng đề thi thử mô phỏng (`45 MCQ + 2 Written / 70 phút`, `isSimulatedConfig: true`, báo `shortfallCount` thay vì lấp câu `CONFLICTING`/`UNVERIFIED`) |
| Verification & Grading Policy | `tests/unit/f2-content-grading-policy.test.ts` | **9 / 9 PASS** | Tách bạch điểm `VERIFIED` / `PROVISIONAL`, cấm auto-grade `CONFLICTING` và `UNVERIFIED` |
| Toàn bộ Vitest Suite | `npm run test` | **18 / 18 files (`233 / 233` tests PASS)** | `EXIT 0` trong `7.39s` |

---

## 2. Xác Minh Khắc Phục Lỗi Double-Submit / Duplicate Toast (`UX-003`)

- **Nguyên nhân RC1:** Trong `PracticePage.tsx`, nhấn nhanh nút `Kiểm tra đáp án` hoặc nhấn `Enter` nhiều lần trong `ShortAnswerInput.tsx` sau khi câu đã được chấm có thể kích hoạt `handleCheckAnswer` lặp lại, sinh nhiều toast `"Đã ghi vào Sổ tay lỗi sai"` xếp chồng và tạo ghi dư vào lịch sử/outbox.
- **Khắc phục RC2 (`frontend-engineer`):**
  - Thêm guard `if (gradeByQ[q.id]) return;` kết hợp `checkingAnswerRef` chống re-entrancy trong `PracticePage.tsx`.
  - Chặn sự kiện `Enter` chấm lại trong `ShortAnswerInput.tsx` khi `gradeResult` đã tồn tại.
  - Gắn `id` cố định cho toast sổ tay lỗi sai để deduplicate hoàn toàn.
- **Bảo toàn hành vi hợp lệ:**
  - `grading.ts` và hợp đồng dữ liệu `practice_attempt` / `exam_attempt` hoàn toàn không thay đổi.
  - Chế độ thi thử đóng sách (`MockExamRunnerPage`) không hiển thị nút chấm từng câu, không lộ gợi ý/giải thích trước khi nộp bài, và kết quả sau nộp tách bạch phần khách quan (`45` câu) với phần tự luận tự chấm (`SELF_CHECK`).
