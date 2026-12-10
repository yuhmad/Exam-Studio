# IT3100 OOP Grading Engine Report — Exam Studio v1.3.0

- **Ngày lập:** 2026-12-10 *(Phase O7.3 Automated Grading Verification)*
- **Nhánh:** `feature/oop-expansion`
- **Tác giả:** `qa-integration-engineer`
- **Bộ kiểm thử tự động:** `tests/unit/it3100-grading.test.ts` (`13/13` tests **PASS**, `16ms`) + `tests/unit/v13-oop-architecture.test.ts` (`5/5` tests **PASS**)

---

## 1. Kiến trúc chấm điểm & Phân tách chế độ (`src/core/engine/grading.ts`)

Mọi câu hỏi trong Exam Studio v1.3.0 đều đi qua một điểm vào duy nhất `gradeQuestion(question, rawInput)` và được phân vào đúng 1 trong 3 chế độ (`GradingMode`):

| Dạng câu hỏi (`questionType`) | Trạng thái xác minh (`verificationStatus`) | `GradingMode` | Tính vào điểm chính thức (`countsTowardOfficialScore`) | Ghi Sổ lỗi (`shouldRecordMistake`) |
| --- | --- | --- | --- | --- |
| `single_choice`, `multiple_choice`, `true_false`, `short_answer` | `VERIFIED` | `AUTO_OBJECTIVE` | **Có** (`true`) — chỉ cộng điểm khi khớp tuyệt đối | Chỉ khi `INCORRECT` |
| `single_choice`, `multiple_choice`, `true_false`, `short_answer` | `PROVISIONAL` | `AUTO_OBJECTIVE` | **Không** (`false`; tách riêng sang `provisionalPercent` tham khảo) | **Không** (`false`) |
| Bất kỳ dạng trắc nghiệm / trả lời ngắn | `CONFLICTING` \| `UNVERIFIED` | `UNGRADED` | **Không** (`false`) | **Không** (`false`) |
| **`written_code`** (tự luận / viết mã Java) | Mọi trạng thái | **`SELF_CHECK`** | **Không bao giờ** (`false`) | **Không bao giờ** (`false`) |

---

## 2. Kết quả kiểm thử chi tiết (Phase O7.3 — `tests/unit/it3100-grading.test.ts`)

| Nhóm kiểm thử | Ca kiểm thử đã thực thi | Trạng thái | Ghi chú kỹ thuật |
| --- | --- | --- | --- |
| **1. Single-Choice** | Đúng / Sai / Bỏ trống (`UNANSWERED`) / Lọc `invalidOptionIds` cũ; tách `PROVISIONAL`, `CONFLICTING`, `UNVERIFIED` | **PASS (2/2)** | Không bao giờ chấm trừ câu chưa xác minh hoặc mâu thuẫn. |
| **2. Multiple-Choice** | Khớp chính xác đúng thứ tự & đảo thứ tự (`['opt-c','opt-a']`), khử trùng lặp input; thiếu 1 đáp án (`missed`), dư 1 đáp án (`extra`), vừa thiếu vừa dư, sai hoàn toàn, bỏ trống | **PASS (2/2)** | So sánh tập hợp không phụ thuộc thứ tự; **tuyệt đối không** cộng điểm từng phần (`isOfficialPointAwarded = false` khi `isPartial = true`). |
| **3. Short-Answer (Java-aware)** | Rỗng/chỉ khoảng trắng (`UNANSWERED`); `NUMERIC` & `NUMERIC_TOLERANCE` (`NaN`/`Infinity` -> `INCORRECT`); phân biệt hoa/thường Java (`JAVA_IDENTIFIER`, `EXACT`); đầu ra nhiều dòng (`JAVA_OUTPUT`: chuẩn hóa `\r\n`→`\n`, cắt khoảng trắng cuối dòng, giữ nguyên khoảng trắng nội bộ khi `preserveInternalWhitespace: true`, bảo toàn hoa/thường); `CASE_INSENSITIVE` & `WHITESPACE_COLLAPSE` | **PASS (5/5)** | Mặc định `caseSensitive: true` và `preserveInternalWhitespace: true` cho chuẩn ngữ nghĩa Java (`ArrayIndexOutOfBoundsException` !== `arrayindexoutofboundsexception`). |
| **4. Java Code Analysis** | Câu hỏi lỗi biên dịch (`COMPILE_ERROR_CHECK` + `List<Object> = new ArrayList<String>()`) và lỗi thực thi (`ClassCastException` dạng `short_answer`) với `codeBlocks[]` nhiều dòng, đánh số dòng, tô sáng dòng | **PASS (1/1)** | Hợp lệ hoàn toàn theo `QuestionSchema` (yêu cầu `optionExplanations: {}` khi `options: []`). |
| **5. Written / Code (`SELF_CHECK`)** | 4 trạng thái tự đánh giá (`self_check_pending`, `self_checked_correct`, `self_checked_partial`, `self_checked_incorrect`); kiểm tra `computeScorecard()` hỗn hợp MCQ + Short Answer + Written | **PASS (1/1)** | `selfCheckCount` và `writtenAnsweredCount` tách biệt hoàn toàn khỏi `verifiedTotal`, `verifiedPercent`, và `simulatedScaleOfficial`. |
| **6. Simulated Mock Exam (`buildSimulatedMockExam`)** | Mặc định 45 MCQ + 2 tự luận / 70 phút; tùy biến 40 MCQ + 1 tự luận / 60 phút; từ chối lấp thiếu bằng `UNVERIFIED` / `CONFLICTING` / `PROVISIONAL` bị loại trừ | **PASS (2/2)** | Xem thêm `docs/v1.3/EXAM-FORMAT-REPORT.md`. |

- **Tổng kết:** **`13/13` tests PASS (`EXIT 0`)** — xác minh đầy đủ chính sách chấm điểm trung thực cho IT3100.
