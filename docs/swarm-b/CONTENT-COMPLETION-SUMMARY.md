# Exam Studio v1.1 — Báo cáo Tổng kết Hoàn thiện Nội dung (Swarm B)

- **Nhánh Git:** `feature/content-completion` (tách từ baseline `498a842`)
- **Phạm vi:** Chỉ nội dung (`public/packs/`, `public/figures/*/v11-*`, `scripts/verify_math_it3190_v11.py`, `tests/unit/swarm-b-content-regression.test.ts`, `docs/swarm-b/`, `logs/workers/`). **Không** sửa UI (`src/app`, `src/components`, `src/features`, `src/pages`, CSS), core engines, Dexie/persistence, Zod schemas hay `docs/content/PUBLICATION-MANIFEST.json`.
- **Trạng thái review độc lập:** **14/14 batch** (**12/12 core + 2/2 polish**) và **17/17 tệp review** (2 baseline audits + 15 patch reviews từ 4 reviewer độc lập read-only) đều đạt **`APPROVED`** trước khi merge. `0` câu nâng `VERIFIED`, đổi đáp án, hay câu mới `VERIFIED` chưa qua thẩm định độc lập.
- **Bảo toàn repo gốc & bản quyền:** Repo chính `/Users/huy/Documents/Web ôn thi/Exam Web` được giữ read-only tuyệt đối (`0` thay đổi). `PUBLICATION-MANIFEST.json` giữ nguyên `132 PENDING_OWNER_REVIEW`, `8 HOLD_PRIVACY`, `1 DUPLICATE_ALIAS`, **`0 APPROVED_PUBLIC`**.

---

## 1. Bảng chỉ số Before (`498a842`) vs After (`v1.1.0`)

| Chỉ số | Baseline v1.0.0 | Final v1.1.0 | Biến động |
| --- | ---: | ---: | ---: |
| **Tổng câu hỏi** (nguồn gốc / sinh) | 1.185 (1.162 / 23) | **1.607 (1.584 / 23)** | **+422** |
| — `VERIFIED` (tính điểm chính thức) | 939 (79.2%) | **1.507 (93.8%)** | **+568 (+14.6pp)** |
| — `PROVISIONAL` (tham khảo, tách riêng) | 157 | **67** | **-90** |
| — `CONFLICTING` (tắt auto-grade, `[]`) | 21 | **14** | **-7** |
| — `UNVERIFIED` (tắt auto-grade, `[]`) | 68 | **19** | **-49** |
| — Tổng chưa `VERIFIED` | 246 (20.8%) | **100 (6.2%)** | **-146 (-14.6pp)** |
| ID v1.0.0 được bảo toàn (Option B) | 1.185 | **1.185 (100%)** | **0 xóa / đổi tên** |
| Câu baseline nâng lên `VERIFIED` | — | **211** (`152 P→V`, `45 U→V`, `14 C→V`) | — |
| Câu baseline hạ cấp từ `VERIFIED` | — | **3** (`2 V→C`, `1 V→U`) | — |
| Câu hỏi mới thêm (0 trùng lặp mới) | — | **422** (`360V / 58P / 4C / 0U`) | — |
| Câu baseline thay đổi `correctOptionIds` | — | **105** | — |
| Câu tăng `answerContractVersion` (`1→2`) | — | **220** | — |
| **Đề thi / bộ quiz** (`COMPLETE / PARTIAL / EXCERPT`) | 40 (`24 / 14 / 2`) | **42 (`29 / 11 / 2`)** | **+2 đề (+5 `COMPLETE`)** |
| **Bài học / Self-checks** (`VERIFIED`) | 44 / 118 (100% V) | **44 / 118 (100% V)** | 29 bài nâng cấp, 2 swap |
| **Flashcards** | 233 | **245** | **+12** (25 sửa) |
| **Cheat sheets / Entries** | 7 / 129 | **7 / 131** | **+2** (13 sửa, 2 thêm) |
| **Hình ảnh trên đĩa** (`public/figures/`) | 460 (23.84 MiB) | **500 (26.70 MiB)** | **+40 PNG `v11-*`** |
| **Biểu thức KaTeX kiểm tra** | 4.954 (`0` lỗi) | **5.533 (`0` lỗi)** | **+579 (`0` lỗi)** |
| **Độ phủ nguồn (132 file actionable / 141 tổng)** | 85.6% full / 95.5% touched | **93.9% full / 100.0% touched** | **+8.3pp / +4.5pp** |
| — File `NOT_YET_EXTRACTED` | 6 | **0** | **-6 (100% đã xử lý)** |
| — File `PARTIALLY_EXTRACTED` | 13 | **8** | **-5** |
| — Tổng liên kết câu hỏi tới nguồn | 1.856 | **3.069** | **+1.213** |

---

## 2. Kết quả theo từng môn học

| Môn | Câu hỏi (trước→sau) | `VERIFIED` (trước→sau) | Tỷ lệ `VER` | `P / C / U` cuối | Đề (`C/P/E`) | Flashcards | Cheat sheet entries | Độ phủ Full / Touched |
| --- | :---: | :---: | ---: | :---: | :---: | :---: | :---: | :---: |
| **IT3190** (ML&DM) | 140 → **141** (+1) | 125 → **135** (+10) | **95.7%** | `3 / 2 / 1` | `0 / 5 / 0` | 72 → **77** | 63 → **63** | 73.7% / 100.0%* |
| **IT3180** (CNPM) | 723 → **1.003** (+280) | 683 → **943** (+260) | **94.0%** | `38 / 6 / 16` | `15 / 4 / 0` (+2 đề) | 81 → **84** | 39 → **39** | 98.7% / 100.0% |
| **IT3120** (PTTKHT) | 322 → **463** (+141) | 131 → **429** (+298) | **92.7%** | `26 / 6 / 2` | `14 / 2 / 2` (+3 `C`) | 80 → **84** | 27 → **29** | 94.1% / 100.0% |
| **TỔNG** | **1.185 → 1.607** | **939 → 1.507** | **93.8%** | **`67 / 14 / 19`** | **`29 / 11 / 2`** | **233 → 245** | **129 → 131** | **93.9% / 100.0%** |

*\*IT3190 Full % giảm trung thực từ `78.9% → 73.7%` vì `it3190-mat-019` (39/40 câu, thanh điều hướng đề gốc có 40 vị trí nhưng PDF bị cắt trước Q40) được phân loại lại từ `EXTRACTED` sang `PARTIALLY_EXTRACTED` sau khi kiểm chứng từng trang PDF gốc.*

---

## 3. Điểm nhấn hoàn thiện & tính trung thực học thuật

1. **IT3120 tăng nhảy vọt từ `40.7%` lên `92.7%` `VERIFIED` (`131 → 429`):**
   - `sad-verifier-a` (`93/96 → VERIFIED`, đảo 8 khóa sinh viên sai, nâng 3 checkbox `multiple_choice`, tách 14 câu `gk242-*` bị dính cột) + `sad-verifier-a-polish` (thay 36 giải thích mẫu từ khóa lệch chủ đề + sửa typo `đùng→đúng` trên `to242a-015`).
   - `sad-verifier-b` (`90/95` queue → `VERIFIED`, đảo 21 khóa sai sau đối chiếu trực quan UML 1:1, hạ cấp trung thực baseline `it3120-q-ck242k5-008` `VERIFIED → UNVERIFIED []` vì PDF gốc `mat-026` p.41 thiếu sơ đồ X/Y/Z).
   - `sad-extractor` (+28 MCQ từ `mat-020` đưa `it3120-exam-20211-final` từ `5 → 40/40 COMPLETE`; khôi phục Q24 của `kip3-a` và `kip3-b` → `24/24 COMPLETE`; +113 MCQ bổ trợ `mat-029` [`95V/14P/4C`], bắt được 4 highlight vàng `#ffff00` mâu thuẫn slide/UML; +8 ảnh UML sạch).
2. **IT3180 đạt `1.003` câu hỏi (`94.0%` `VERIFIED`), xử lý sạch 6/6 file `NOT_YET_EXTRACTED`:**
   - `se-verifier` + `baseline-leak-sweep` (40/40 queue + 17 sửa chữa baseline `VERIFIED`, hạ cấp trung thực `m67-017` và `lms-185` → `CONFLICTING []`, khôi phục 4 câu hình `mat-071` [`v11-sv-*` + `m64-p175-01`], dọn sạch 100% đuôi UI Moodle/OMR).
   - `se-extractor-a` (kiểm kê 445/445 ứng viên `mat-061` [+60 refs], +8 MCQ EN `mat-068` kèm 11 ảnh lossless sạch, nâng `it3180-exam-20221-mock` `24→26 COMPLETE`, xác nhận `mat-035/043` là bài tập tự luận/thiết kế).
   - `se-extractor-b` (+54 `mat-062`, +21 `mat-072` hợp nhất chéo 3 câu từ `mat-066`, tạo `it3180-exam-20211-final` `20/20 PARTIAL`, 17 ảnh sạch, `0` cắt ảnh hay rò rỉ PII từ nguồn `HOLD_PRIVACY`).
   - `se-m75-1/2/3` (+197 MCQ từ form trắng `it3180-mat-075`, tạo `it3180-exam-20252-review197` `197/197 COMPLETE` `NO_KEY`, gán `170V/27P` kèm rà soát toàn bộ 985 lựa chọn khôi phục 7/7 đuôi rớt dòng OCR).
3. **IT3190 đạt `95.7%` `VERIFIED` (`135/141`), kiểm chứng toán học `30/30 PASS`:**
   - `ml-verifier` (`10/15 → VERIFIED` gồm `ck211-010` và `ck221-003` từ `CONFLICTING`, giữ trung thực 5 câu `2P/2C/1U`, sửa 20 mục phi-đáp-án gồm ký tự CJK `U+79F0` trên `ck211-039`, `\\n` literal, ảnh bảng sạch `v11-mv-ck211-033-table.png`).
   - `ml-extractor` (kiểm kê 573/573 trang của 20/20 file gồm bản đồ 40 trang `mat-017` across 3 cụm attempt, +1 câu `it3190-q-gk261-011` `PROVISIONAL`, +3 `sourceRefs` `mat-017`).
4. **Lý thuyết, Cheat sheet & Flashcards (`theory-editor`):** nâng cấp 29/44 bài học, sửa/thêm 15 mục cheat sheet (`129→131`, gồm sửa hệ số 4 dạng Hinge loss SVM), sửa 25 & thêm 12 flashcard (`233→245`), quét 682 trích dẫn slide (sửa 23 + thêm 8), đổi 2 self-check (`it3180-les-04`: `m67-017→m76-014`; `it3120-les-07`: `ck242k4-008→ck232-013`) → **118/118 self-check đều `VERIFIED`**.

---

## 4. Chỉ mục tài liệu bàn giao (`docs/swarm-b/`)

- Tổng quan & kế hoạch: [CONTENT-COMPLETION-SUMMARY.md](./CONTENT-COMPLETION-SUMMARY.md), [CONTENT-COMPLETION-PLAN.md](./CONTENT-COMPLETION-PLAN.md), [CONTENT-PROGRESS.json](./CONTENT-PROGRESS.json)
- Dữ liệu định lượng: [CONTENT-BASELINE.json](./CONTENT-BASELINE.json), [CONTENT-FINAL-SUMMARY.json](./CONTENT-FINAL-SUMMARY.json), [BEFORE-AFTER-CONTENT-METRICS.json](./BEFORE-AFTER-CONTENT-METRICS.json), [QUESTION-VERIFICATION-LEDGER.json](./QUESTION-VERIFICATION-LEDGER.json), [ANSWER-STATUS-DIFFS.json](./ANSWER-STATUS-DIFFS.json)
- Báo cáo chi tiết: [NEW-QUESTIONS-REPORT.md](./NEW-QUESTIONS-REPORT.md), [ANSWER-CORRECTIONS-REPORT.md](./ANSWER-CORRECTIONS-REPORT.md), [REMAINING-UNVERIFIED-QUESTIONS.md](./REMAINING-UNVERIFIED-QUESTIONS.md), [EXAM-COMPLETENESS-REPORT.md](./EXAM-COMPLETENESS-REPORT.md)
- Độ phủ nguồn: [SOURCE-COVERAGE-LEDGER-FINAL.json](./SOURCE-COVERAGE-LEDGER-FINAL.json), [SOURCE-COVERAGE-COMPARISON.md](./SOURCE-COVERAGE-COMPARISON.md), [MATERIAL-DISPOSITIONS.json](./MATERIAL-DISPOSITIONS.json)
- Chất lượng theo môn: [QUALITY-REPORT-IT3190.md](./QUALITY-REPORT-IT3190.md), [QUALITY-REPORT-IT3180.md](./QUALITY-REPORT-IT3180.md), [QUALITY-REPORT-IT3120.md](./QUALITY-REPORT-IT3120.md)
- Thẩm định & kiểm thử: [INDEPENDENT-VERIFICATION-REPORT.md](./INDEPENDENT-VERIFICATION-REPORT.md), [CONTENT-TEST-REPORT.md](./CONTENT-TEST-REPORT.md), [evidence/verify-math-it3190-v11.txt](./evidence/verify-math-it3190-v11.txt), [evidence/se-python-verifications.md](./evidence/se-python-verifications.md)
- Tích hợp & Git: [CONTENT-INTEGRATION-NOTES.md](./CONTENT-INTEGRATION-NOTES.md), [DUPLICATE-ALIAS-MAP.json](./DUPLICATE-ALIAS-MAP.json), [GIT-DIFF-SUMMARY.md](./GIT-DIFF-SUMMARY.md)
