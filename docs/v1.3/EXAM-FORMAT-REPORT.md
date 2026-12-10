# IT3100 Simulated Mock Exam Format Report — Exam Studio v1.3.0

- **Ngày lập:** 2026-12-10 *(Phase O7.3 Mock Exam Format & Shortfall Verification)*
- **Nhánh:** `feature/oop-expansion`
- **Tác giả:** `qa-integration-engineer`
- **Nguồn cấu hình chuẩn:** `shared/subjects.ts` (`SUBJECT_REGISTRY.it3100.mockExamProfile`) & `src/core/engine/mockExam.ts` (`buildSimulatedMockExam`, `evaluateExamAttempt`)

---

## 1. Cấu hình đề thi thử mô phỏng IT3100 (Simulated Blueprint Profile)

| Thuộc tính | Giá trị mặc định | Biên cấu hình cho phép | Ràng buộc bắt buộc |
| --- | --- | --- | --- |
| `isSimulatedConfig` | **`true`** *(hằng số)* | Không đổi | UI **bắt buộc** hiển thị nhãn minh bạch đây là cấu hình mô phỏng để tự luyện, không phải quy định điểm/trọng số chính thức. |
| Số câu khách quan (`mcqCount`: `single_choice`, `multiple_choice`, `true_false`, `short_answer`) | **`45`** | `40` – `45` | Chỉ lấy câu `VERIFIED` theo mặc định (`includeProvisional: false`). |
| Số câu tự luận / viết mã (`writtenCount`: `written_code`) | **`2`** | `1` – `2` | Luôn ở chế độ **`SELF_CHECK`** (barem + lời giải mẫu), **không bao giờ** trộn vào tỷ lệ đúng trắc nghiệm chính thức. |
| Thời lượng (`durationMinutes`) | **`70` phút** | `60` – `70` phút | Đồng hồ đếm ngược neo theo `deadlineAt` (`endsAtMs`), chịu được reload trang. |

---

## 2. Xác minh tính toàn vẹn của `buildSimulatedMockExam` & `evaluateExamAttempt`

Đã kiểm chứng tự động qua `tests/unit/it3100-grading.test.ts` (nhóm 6 — `2/2` tests **PASS**):

1. **Đủ nguồn câu hỏi (`50 VERIFIED MCQ + 3 VERIFIED written`):**
   - Mặc định sinh đúng `45` câu khách quan + `2` câu tự luận (`questionOrder.length === 47`), `durationMinutes === 70`, `isSimulatedConfig === true`, `simulatedDisclaimerVi` không rỗng, `shortfallCount === 0`.
   - Cùng `seed` tạo ra đúng cùng `questionOrder` và `optionOrderByQuestion` (tất định 100%).
   - Cấu hình tùy chỉnh `40 MCQ + 1 written / 60m` hoạt động chính xác.
2. **Thiếu nguồn câu hỏi (Shortfall Refusal — chống bịa dữ liệu):**
   - Thử nghiệm với tập chỉ có `12 VERIFIED MCQ + 1 VERIFIED written`, đi kèm `10 PROVISIONAL`, `10 CONFLICTING`, `10 UNVERIFIED` MCQ và `1 UNVERIFIED + 1 CONFLICTING` written:
   - Với `includeProvisional: false`: sinh đúng `12 MCQ + 1 written`, báo rõ `mcqShortfallCount = 33`, `writtenShortfallCount = 1`, `shortfallCount = 34`, và **`0` câu `PROVISIONAL`/`CONFLICTING`/`UNVERIFIED`** lọt vào đề.
   - Với `includeProvisional: true`: lấy tối đa `12 VERIFIED + 10 PROVISIONAL = 22 MCQ`, báo `mcqShortfallCount = 23`, và vẫn **`0` câu `CONFLICTING`/`UNVERIFIED`** lọt vào đề.
3. **Đóng băng Snapshot kết quả & Tách bạch `SELF_CHECK`:**
   - `evaluateExamAttempt()` tạo `ExamScoreSnapshot` với `verifiedTotal = 40`, `selfCheckCount = 1`, `writtenAnsweredCount = 1`, `perQuestion[writtenId].verdict === 'self_check_pending'`, và `wrongQuestionIds` **không chứa** câu tự luận `written_code`.
   - Khi đồng bộ lên Cloudflare D1 (`tests/integration/v13-sync-compat.test.ts` S5 & S6), `exam_attempt` đã nộp giữ nguyên cờ **`is_immutable = 1`**, còn việc tự đánh giá barem sau khi nộp đi qua `savePostExamSelfCheck()` mà **không** sửa đổi `exam_attempt` đã đóng băng (`0` lỗi `409 CONFLICT`).
