# So sánh Độ phủ Nguồn tài liệu — Before vs After (Swarm B v1.1)

- **Thời điểm tạo:** `2026-12-09T10:09:17Z`
- **Nguồn đối chiếu:** [`docs/audit/SOURCE-COVERAGE-LEDGER.json`](../audit/SOURCE-COVERAGE-LEDGER.json) (baseline `498a842`) → [`SOURCE-COVERAGE-LEDGER-FINAL.json`](./SOURCE-COVERAGE-LEDGER-FINAL.json)
- **Chính sách công bố:** giữ nguyên `PUBLICATION-MANIFEST.json` (132 `PENDING_OWNER_REVIEW`, 8 `HOLD_PRIVACY`, 1 `DUPLICATE_ALIAS`, **0 `APPROVED_PUBLIC`**).

## 1. Tổng hợp trước / sau

| Phạm vi | Tổng file | Actionable | EXTRACTED | ESSAY/RUBRIC | PARTIAL | NOT_YET | NEAR_DUP | DUP_ALIAS | ADMIN | Full % | Touched % | Link câu hỏi |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **TOTAL** | 141 | 132 → 132 | 104 → **113** | 9 → 11 | 13 → **8** | 6 → **0** | 5 → 5 | 1 | 3 | 85.6% → **93.9%** | 95.5% → **100.0%** | 1856 → **3069** |
| **IT3190** | 20 | 19 → 19 | 15 → **14** | 0 → 0 | 4 → **5** | 0 → **0** | 0 → 0 | 0 | 1 | 78.9% → **73.7%** | 100.0% → **100.0%** | 384 → **396** |
| **IT3180** | 83 | 79 → 79 | 66 → **72** | 4 → 6 | 3 → **1** | 6 → **0** | 3 → 3 | 1 | 0 | 88.6% → **98.7%** | 92.4% → **100.0%** | 1128 → **1798** |
| **IT3120** | 38 | 34 → 34 | 23 → **27** | 5 → 5 | 6 → **2** | 0 → **0** | 2 → 2 | 0 | 2 | 82.4% → **94.1%** | 100.0% → **100.0%** | 344 → **875** |

## 2. Xử lý toàn bộ 19 file `NOT_YET_EXTRACTED` (6) và `PARTIALLY_EXTRACTED` (13) + điều chỉnh trung thực

| Material ID | Môn | Trang | Phân loại | Baseline | Final | Disposition | Q links (trước→sau) | Tóm tắt bằng chứng |
| --- | --- | ---: | --- | --- | --- | --- | :---: | --- |
| `it3190-mat-015` | IT3190 | 7 | `ORIGINAL_FINAL_EXAM` | `PARTIALLY_EXTRACTED` | **`PARTIALLY_EXTRACTED`** | `PARTIAL_WITH_SOURCE_LIMITATION` | 44 → 44 | 44 question(s) linked, exam completeness=['PARTIAL']; verify remaining items. |
| `it3190-mat-016` | IT3190 | 13 | `ORIGINAL_FINAL_EXAM` | `PARTIALLY_EXTRACTED` | **`PARTIALLY_EXTRACTED`** | `PARTIAL_WITH_SOURCE_LIMITATION` | 39 → 39 | 39 question(s) linked, exam completeness=['PARTIAL']; verify remaining items. |
| `it3190-mat-017` | IT3190 | 40 | `ORIGINAL_FINAL_EXAM` | `PARTIALLY_EXTRACTED` | **`PARTIALLY_EXTRACTED`** | `PARTIAL_WITH_SOURCE_LIMITATION` | 29 → 29 | 29 question(s) linked, exam completeness=['PARTIAL']; verify remaining items. |
| `it3190-mat-018` | IT3190 | 14 | `ORIGINAL_FINAL_EXAM` | `PARTIALLY_EXTRACTED` | **`PARTIALLY_EXTRACTED`** | `PARTIAL_WITH_SOURCE_LIMITATION` | 47 → 47 | 47 question(s) linked, exam completeness=['PARTIAL']; verify remaining items. |
| `it3190-mat-019` | IT3190 | 13 | `ORIGINAL_FINAL_EXAM` | `EXTRACTED` | **`PARTIALLY_EXTRACTED`** | `PARTIAL_WITH_SOURCE_LIMITATION` | 39 → 39 | 39 question(s) (36 VERIFIED, 3 PROVISIONAL, 0 CONFLICTING, 0 UNVERIFIED), 1 exam def(s). |
| `it3180-mat-035` | IT3180 | 20 | `EXERCISE_OR_LAB` | `NOT_YET_EXTRACTED` | **`ESSAY_OR_RUBRIC_REFERENCE`** | `ESSAY_OR_RUBRIC_ONLY` | 0 → 3 | IT3180_0704_C7.4-Ex_final.pdf — Purely worked design exercise slide deck (0 MCQs). Covers MVC + UML Package Diagram (p.5–7), Deployment Dia… |
| `it3180-mat-043` | IT3180 | 18 | `EXERCISE_OR_LAB` | `NOT_YET_EXTRACTED` | **`ESSAY_OR_RUBRIC_REFERENCE`** | `ESSAY_OR_RUBRIC_ONLY` | 0 → 3 | IT3180_0804_C8.4-Ex_final.pdf — Purely worked software construction exercise slide deck (0 MCQs; p.6 and p.8 image-heavy slides visually in… |
| `it3180-mat-061` | IT3180 | 254 | `LMS_QUIZ` | `PARTIALLY_EXTRACTED` | **`EXTRACTED`** | `FULLY_PROCESSED` | 320 → 359 | All 445 parsed candidates accounted for (315 ALREADY_LINKED, 91 EXACT_DUP_IN_MAT061 [70 non-OCR + 21 OCR], 39 EXACT_DUP_IN_MAT064_OR_PACK, … |
| `it3180-mat-062` | IT3180 | 35 | `LMS_QUIZ` | `NOT_YET_EXTRACTED` | **`EXTRACTED`** | `PARTIAL_WITH_SOURCE_LIMITATION` | 0 → 56 | Intermediate Vision OCR completed (35p in .work/ocr/it3180-mat-062.json), but 0 items published in public/packs yet. |
| `it3180-mat-066` | IT3180 | 25 | `ORIGINAL_FINAL_EXAM` | `NOT_YET_EXTRACTED` | **`EXTRACTED`** | `PARTIAL_WITH_SOURCE_LIMITATION` | 0 → 20 | Intermediate Vision OCR completed (23p in .work/ocr/it3180-mat-066.json), but 0 items published in public/packs yet. |
| `it3180-mat-068` | IT3180 | 7 | `MIDTERM_EXAM` | `PARTIALLY_EXTRACTED` | **`EXTRACTED`** | `FULLY_PROCESSED` | 0 → 9 | Midterm exam 20231 (no standalone midterm exam created per Final Exam Edition scope; all MCQs tagged ORIGINAL_OTHER_SOURCE + midterm-supple… |
| `it3180-mat-072` | IT3180 | 61 | `LMS_QUIZ` | `NOT_YET_EXTRACTED` | **`PARTIALLY_EXTRACTED`** | `PARTIAL_WITH_SOURCE_LIMITATION` | 0 → 53 | Not yet extracted into public/packs. |
| `it3180-mat-074` | IT3180 | 22 | `SAMPLE_EXAM` | `PARTIALLY_EXTRACTED` | **`EXTRACTED`** | `FULLY_PROCESSED` | 24 → 26 | 3 timed MOOC daotao.ai attempts (20 Qs/attempt = 60 instances) merge to exactly 26 unique MCQs. Beyond the 24 already linked, 2 OCR diagram… |
| `it3180-mat-075` | IT3180 | 88 | `SAMPLE_EXAM` | `NOT_YET_EXTRACTED` | **`EXTRACTED`** | `FULLY_PROCESSED` | 0 → 197 | Intermediate Vision OCR completed (88p in .work/ocr/it3180-mat-075.json), but 0 items published in public/packs yet. |
| `it3120-mat-015` | IT3120 | 4 | `ORIGINAL_FINAL_EXAM` | `PARTIALLY_EXTRACTED` | **`EXTRACTED`** | `FULLY_PROCESSED` | 5 → 24 | Đề cuối kỳ 20221 — Đề Lẻ (4p, bản riêng của it3120-mat-022 tr. 1–4, khác encoding & có 14 PDF annotations). 24/24 MCQ đã được bổ sung sourc… |
| `it3120-mat-017` | IT3120 | 4 | `ORIGINAL_FINAL_EXAM` | `PARTIALLY_EXTRACTED` | **`EXTRACTED`** | `FULLY_PROCESSED` | 4 → 24 | Đề cuối kỳ 20221 — Đề Chẵn (4p, bản riêng của it3120-mat-022 tr. 5–8, có 19 PDF annotations). 24/24 MCQ đã được bổ sung sourceRef vào 9 câu… |
| `it3120-mat-020` | IT3120 | 46 | `ORIGINAL_FINAL_EXAM` | `PARTIALLY_EXTRACTED` | **`EXTRACTED`** | `FULLY_PROCESSED` | 5 → 40 | Đề thi cuối kỳ 20211 online Moodle (46p ảnh chụp = đúng 40 MCQ + 6 trang cuộn/chụp lặp: Q8 tr.8–9, Q9 tr.10–11, Q20 tr.22&24, Q24 tr.27–29,… |
| `it3120-mat-023` | IT3120 | 21 | `ORIGINAL_FINAL_EXAM` | `PARTIALLY_EXTRACTED` | **`EXTRACTED`** | `FULLY_PROCESSED` | 32 → 33 | Đề thi cuối kỳ 20222 Kíp 3 (21p = 2 đề đảo câu trên cùng ngân hàng 24 MCQ: Kíp 3A tr.1–9 + Kíp 3B tr.12–20 = 48 lượt MCQ, và 3 trang scan t… |
| `it3120-mat-027` | IT3120 | 11 | `ORIGINAL_FINAL_EXAM` | `PARTIALLY_EXTRACTED` | **`PARTIALLY_EXTRACTED`** | `PARTIAL_WITH_SOURCE_LIMITATION` | 11 → 11 | Đề thi cuối kỳ 20251 (11p, 16 câu Moodle kèm key Mark 0.25/0.25): 11/11 MCQ trắc nghiệm chuẩn đã trích đủ (ck251-001..011; đã xác minh tọa … |
| `it3120-mat-029` | IT3120 | 16 | `MIDTERM_EXAM` | `PARTIALLY_EXTRACTED` | **`EXTRACTED`** | `FULLY_PROCESSED` | 46 → 159 | Tập 4 đề giữa kỳ 20242 (16p, 4×40 = 160 lượt MCQ / 159 câu duy nhất — phát hiện thêm D2-Q25 ghi lỗi 'Q25D:' trên tr.6 và 163 vector highlig… |
| `it3120-mat-035` | IT3120 | 26 | `SAMPLE_EXAM` | `EXTRACTED` | **`PARTIALLY_EXTRACTED`** | `PARTIAL_WITH_SOURCE_LIMITATION` | 17 → 17 | Đề thi thử kỳ 20242 (26p, HOLD_PRIVACY): 17/17 MCQ chuẩn đã trích đủ. 3/20 câu phi MCQ (Q4 tr.4 Dropdown 4đ, Q5 tr.5 Dropdown 4đ, Q10 tr.12… |

## 3. Các file còn `PARTIALLY_EXTRACTED` (giới hạn nguồn gốc có bằng chứng)

- **`it3190-mat-015`** (IT3190, 7p, `PENDING_OWNER_REVIEW`): 44 question(s) linked, exam completeness=['PARTIAL']; verify remaining items.
- **`it3190-mat-016`** (IT3190, 13p, `PENDING_OWNER_REVIEW`): 39 question(s) linked, exam completeness=['PARTIAL']; verify remaining items.
- **`it3190-mat-017`** (IT3190, 40p, `PENDING_OWNER_REVIEW`): 29 question(s) linked, exam completeness=['PARTIAL']; verify remaining items.
- **`it3190-mat-018`** (IT3190, 14p, `PENDING_OWNER_REVIEW`): 47 question(s) linked, exam completeness=['PARTIAL']; verify remaining items.
- **`it3190-mat-019`** (IT3190, 13p, `HOLD_PRIVACY`): 39 question(s) (36 VERIFIED, 3 PROVISIONAL, 0 CONFLICTING, 0 UNVERIFIED), 1 exam def(s).
- **`it3180-mat-072`** (IT3180, 61p, `HOLD_PRIVACY`): Not yet extracted into public/packs.
- **`it3120-mat-027`** (IT3120, 11p, `PENDING_OWNER_REVIEW`): Đề thi cuối kỳ 20251 (11p, 16 câu Moodle kèm key Mark 0.25/0.25): 11/11 MCQ trắc nghiệm chuẩn đã trích đủ (ck251-001..011; đã xác minh tọa độ y tr.5 đúng Question 6 là MCQ, Question 7 là kéo-thả). 5/16 câu còn lại là dạng tương tác kéo-thả/điền nhãn sơ đồ (Q3…
- **`it3120-mat-035`** (IT3120, 26p, `HOLD_PRIVACY`): Đề thi thử kỳ 20242 (26p, HOLD_PRIVACY): 17/17 MCQ chuẩn đã trích đủ. 3/20 câu phi MCQ (Q4 tr.4 Dropdown 4đ, Q5 tr.5 Dropdown 4đ, Q10 tr.12–13 Numerical Input OCL 1đ) không thuộc schema MCQ chuẩn; tr.7 trắng; tr.24–26 là 3 tự luận.
