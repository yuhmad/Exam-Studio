# Báo cáo Thẩm định Độc lập (Wave B6 — Consolidated Reviews)

- **Thời điểm tạo:** `2026-12-09T10:09:17Z`
- **Số hồ sơ review độc lập:** **17** tệp JSON trong `.work/swarm-b/reviews/` (4 reviewer độc lập, hoàn toàn read-only trên `public/packs/`, patch của tác giả, `scripts/` và repo gốc: `reviewer-ml-se`, `reviewer-sad`, `reviewer-se-m75`, `reviewer-sad-ext`).
- **Quy tắc cổng merge (`integrate_swarm_b.py`):** 100% batch phải đạt `overallStatus: "APPROVED"`, 0 verdict chặn (`REJECTED_FIX_REQUIRED` / `DOWNGRADE_STATUS` / `DISPUTED_KEEP_UNCERTAIN`), 100% câu nâng lên `VERIFIED`, đổi đáp án hoặc câu mới `VERIFIED` có verdict `APPROVED` tường minh.

## 1. Bảng tổng hợp các tệp review

| File review | Reviewer | Đối tượng | Trạng thái cuối | Ghi chú / Tóm tắt |
| --- | --- | --- | :---: | --- |
| `review-baseline-ml-se.json` | `reviewer-ml-se` | `Stratified and high-risk independent audi…` | **`COMPLETED_WITH_BASELINE_FINDINGS`** | {"it3190": {"totalQuestions": 140, "baselineVerified": 125, "programmaticallyScanned": 140, "independentlyInspectedVerified": 87, "coverage… |
| `review-baseline-sad.json` | `reviewer-sad` | `{'totalQuestionsInPack': 322, 'baselineVe…` | **`COMPLETED`** | {"wrongAnswerKeysFound": 0, "criticalMissingSourceFigure": 1, "offTopicTemplateExplanations": 36, "minorChapterMisassignments": 7, "minorMe… |
| `review-ml-extractor.json` | `reviewer-ml-se` | `ml-extractor` | **`APPROVED`** |  |
| `review-ml-verifier.json` | `reviewer-ml-se` | `ml-verifier` | **`APPROVED`** |  |
| `review-sad-extractor-m29.json` | `reviewer-sad-ext` | `sad-extractor` | **`APPROVED`** | {"totalQuestions": 113, "verifiedProposed": 95, "verifiedIndependentlyChecked": 95, "verifiedCoveragePercent": 100.0, "provisionalProposed"… |
| `review-sad-extractor.json` | `reviewer-sad` | `sad-extractor` | **`APPROVED`** | {"checkPatchStrict": "PASS (ERROR=0, WARN=0, INFO=0)", "materialDispositions": "38/38 APPROVED (26 FULLY_PROCESSED, 3 PARTIAL_WITH_SOURCE_L… |
| `review-sad-verifier-a-polish.json` | `reviewer-sad` | `sad-verifier-a-polish` | **`APPROVED`** | {"total": 36, "approved": 36, "rejectedFixRequired": 0, "downgradeStatus": 0, "disputedKeepUncertain": 0, "answerChanged": 0, "statusChange… |
| `review-sad-verifier-a.json` | `reviewer-sad` | `sad-verifier-a` | **`APPROVED`** | {"totalEntries": 96, "approved": 96, "rejected": 0, "downgraded": 0, "disputed": 0, "transitions": {"PROVISIONAL->VERIFIED": 73, "UNVERIFIE… |
| `review-sad-verifier-b.json` | `reviewer-sad` | `sad-verifier-b` | **`APPROVED`** | {"total": 96, "approved": 96, "rejectedFixRequired": 0, "downgradeStatus": 0, "disputedKeepUncertain": 0, "answerChanged": 55, "transitions… |
| `review-se-extractor-a.json` | `reviewer-ml-se` | `se-extractor-a` | **`APPROVED`** |  |
| `review-se-extractor-b.json` | `reviewer-ml-se` | `se-extractor-b` | **`APPROVED`** |  |
| `review-se-m75-1.json` | `reviewer-se-m75` | `.work/swarm-b/patches/se-m75-1/source-ext…` | **`APPROVED`** | {"totalQuestions": 66, "verifiedProposed": 61, "verifiedIndependentlyChecked": 61, "verifiedCoveragePercent": 100.0, "provisionalProposed":… |
| `review-se-m75-2.json` | `reviewer-se-m75` | `.work/swarm-b/patches/se-m75-2/source-ext…` | **`APPROVED`** | {"totalQuestions": 66, "verifiedProposed": 54, "verifiedIndependentlyChecked": 54, "verifiedCoveragePercent": 100.0, "provisionalProposed":… |
| `review-se-m75-3.json` | `reviewer-se-m75` | `.work/swarm-b/patches/se-m75-3/source-ext…` | **`APPROVED`** | {"totalQuestions": 65, "verifiedProposed": 55, "verifiedIndependentlyChecked": 55, "verifiedCoveragePercent": 100.0, "provisionalProposed":… |
| `review-se-verifier-polish.json` | `reviewer-ml-se` | `se-verifier-polish` | **`APPROVED`** |  |
| `review-se-verifier.json` | `reviewer-ml-se` | `se-verifier` | **`APPROVED`** |  |
| `review-theory-editor.json` | `reviewer-ml-se` | `theory-editor` | **`APPROVED`** |  |

## 2. Các lỗi thực tế được Reviewer độc lập phát hiện & chặn sửa trước khi merge

1. **Baseline `VERIFIED` IT3180 (`review-baseline-ml-se.json`):** phát hiện 1 mâu thuẫn khóa `HIGH` (`it3180-q-m67-017` → hạ `CONFLICTING`, `[]`, và đổi self-check `it3180-les-04` sang `it3180-q-m76-014`) + 7 lỗi text/leak/interleaving (`m80-044`, `m80-054`, `m82-006`, `lms-172`, `lms-204`, `lms-206`, `lms-183`) + 3 polish (`lms-168/196/356`); tiếp đó `se-verifier` bắt thêm `lms-185` (trùng `m67-036` → hạ `CONFLICTING`) và 4 leak Moodle còn lại trong `baseline-leak-sweep.json` (`lms-197/200/201/172`).
2. **Baseline `VERIFIED` IT3120 (`review-baseline-sad.json`):** phát hiện `it3120-q-ck242k5-008` (`mat-026` p.41 Q8) thiếu hoàn toàn sơ đồ thành phần X/Y/Z trong PDF gốc → `sad-verifier-b` hạ cấp trung thực `VERIFIED → UNVERIFIED` (`[]`); phát hiện 36 `explanation.correctReasoning` dạng mẫu từ khóa lệch chủ đề + typo `đùng→đúng` trên `to242a-015` → `sad-verifier-a` khắc phục toàn bộ trong `baseline-explanations-polish.json`.
3. **`theory-editor` Round 1 → Round 2 (`review-theory-editor.json`):** chặn 1 lỗi hệ số đại số Hinge loss SVM trên `it3190-cs-m-44` & `it3190-fc-11-007` (thiếu điều kiện bỏ `1/r`, phân biệt rõ 4 dạng `1/(2rC)`, `1/(2C)`, `1/(rC)`, `1/C`) + chỉnh trích dẫn SSD `it3120-mat-007` p.34 → p.21.
4. **`sad-verifier-b` Chunk 1 Round 1 → Round 2 (`review-sad-verifier-b.json`):** kiểm tra trực quan 1:1 ảnh `it3120-fig-m29-p16-01.png` (`it3120-q-gk242-044`), chặn lỗi tráo hai nhãn vai trò `tutor` ↔ `author` dưới lớp `Instructor` (đáp án `opt-b` giữ nguyên đúng).
5. **`se-extractor-b` Round 1 → Round 2 (`review-se-extractor-b.json`):** kiểm tra trực quan 17/17 ảnh `v11-seb-*.png`, chặn lỗi crop cắt đáy `v11-seb-m62-p10-orderprocessor.png` (re-crop `1005×560` đồng bộ đủ 21 `figureRefs`) và 4 lỗi mô tả/spoiler UML trên `m62v11-001`, `m62v11-013`, `m72v11-010`, `m72v11-021`.
6. **`sad-extractor` Round 1 → Round 2 (`review-sad-extractor.json`):** chặn thiếu đoạn mã Java `Class1`/`Class2` (từ `mat-020` p.28) trong `stem` của `it3120-q-m20v11-018` + làm sạch vết mờ cạnh `C.` trên `v11-ext-m20-p27-01.png`.
7. **`sad-verifier-a-polish` Round 1 → Round 2 (`review-sad-verifier-a-polish.json`):** kiểm tra 1:1 `it3120-fig-m26-p29-01.png` (`it3120-q-ck242k4-018`), chặn typo kiểu dữ liệu `- x: double, - y: double` → `- x: int, - y: int`.
8. **`reviewer-se-m75` quét OCR hệ thống (`#58`):** kiểm tra toàn bộ 197 stem + 985 lựa chọn (249/249 lựa chọn dài `>= 60` ký tự) của `it3180-mat-075`, xác nhận 7/7 đuôi rớt dòng đơn của Apple Vision OCR đã được khôi phục đầy đủ (`0` lỗi sót).
9. **`reviewer-sad-ext` (`review-sad-extractor-m29.json`):** thẩm định độc lập toàn bộ 113 câu mới `it3120-q-m29v11-001..113` (xem chi tiết từng verdict trong tệp JSON kèm Review ZIP).
