# Content Quality & Coverage Report — IT3190 (it3190)

- **Subject:** Nhập môn Học máy & Khai phá dữ liệu / *Machine Learning & Data Mining*
- **Generated At (UTC):** `2026-12-09T11:37:45.034Z`
- **Pack Status:** `PRESENT` (version `1.1.0`, updated `2026-12-09T10:09:01Z`)
- **Raw PII Policy:** Zero raw student IDs, emails, phone numbers, or tokens emitted in this report.

---

## 1. Source Inventory & Publication Posture

| Metric | Value |
| --- | ---: |
| Total source files in ledger | 20 |
| Unique canonical files | 20 |
| Exact duplicate aliases (SHA-256) | 0 |
| Total PDF pages (all / unique) | 573 / 573 |
| Estimated OCR pages (unique) | 74 |

### Unique Files by Priority (`SOURCE-COVERAGE-LEDGER.json`)

| Priority | Files | Share |
| --- | ---: | ---: |
| `P2_SLIDE` | 13 | 65.0% |
| `P0_EXAM` | 6 | 30.0% |
| `P4_ADMIN` | 1 | 5.0% |

### Extraction Status (All Rows)

| Extraction Status | Files | Share |
| --- | ---: | ---: |
| `EXTRACTED` | 15 | 75.0% |
| `PARTIALLY_EXTRACTED` | 4 | 20.0% |
| `ADMIN_OR_SYLLABUS` | 1 | 5.0% |

### Text Layer Status (Unique Files)

| Text Layer | Files | Share |
| --- | ---: | ---: |
| `FULL_TEXT` | 16 | 80.0% |
| `SCANNED_IMAGE_ONLY` | 3 | 15.0% |
| `PARTIAL_TEXT` | 1 | 5.0% |

### Publication Rights Status *(source: `PUBLICATION-MANIFEST.json`)*

| Publication Status | Files | Share |
| --- | ---: | ---: |
| `PENDING_OWNER_REVIEW` | 18 | 90.0% |
| `HOLD_PRIVACY` | 2 | 10.0% |

---

## 2. Executive Quality Snapshot

| Metric | Count | Share / Note |
| --- | ---: | --- |
| **Unique Questions** | **141** | 100% canonical IDs |
| Source-backed Questions | 123 | 87.2% |
| Generated Practice Questions | 18 | 12.8% *(never inside Original Exams)* |
| `VERIFIED` (official auto-grade) | 135 | 95.7% |
| `PROVISIONAL` (separate tier) | 3 | 2.1% |
| `CONFLICTING` (no auto-grade) | 2 | 1.4% |
| `UNVERIFIED` (no auto-grade) | 1 | 0.7% |
| Script-verified Math/Logic Qs | 27 | 19.1% |
| Raw Exam Appearances | 196 | 63 Qs appear in ≥2 exams (+93 merged dups) |
| Original Exams / Quiz Sets | 5 | COMPLETE: 0, PARTIAL: 5, EXCERPT: 0 |
| Chapters / Topics | 12 / 24 | CORE: 19, IMPORTANT: 5, SUPPORTING: 0 |
| Lessons | 14 | ~560 study min total |
| Cheat Sheets / Entries | 2 / 63 | 50 high-yield, ~8 print pages |
| Flashcards | 77 | Active recall deck |
| Shared Contexts | 3 | Case studies / passages / shared figures |
| Materials Indexed / Cited | 20 / 20 | 100.0% cited by Qs/lessons/exams |
| Broken Source Links | **0** | Out of 881 total sourceRefs |
| Missing Disk Figures | **0** | Out of 5 unique figures |
| Original Exam Contaminations | **0** | Must be `0` |

---

## 3. Question Bank Breakdown & Pedagogical Depth

### By Verification Status

| Status | Questions | Share |
| --- | ---: | ---: |
| `VERIFIED` | 135 | 95.7% |
| `PROVISIONAL` | 3 | 2.1% |
| `CONFLICTING` | 2 | 1.4% |
| `UNVERIFIED` | 1 | 0.7% |

### By Source Type

| Source Type | Questions | Share |
| --- | ---: | ---: |
| `ORIGINAL_FINAL_EXAM` | 103 | 73.0% |
| `GENERATED_PRACTICE` | 18 | 12.8% |
| `ORIGINAL_OTHER_SOURCE` | 15 | 10.6% |
| `ADAPTED_SOURCE` | 5 | 3.5% |
| `ORIGINAL_QUIZ` | 0 | 0.0% |

### By Answer Provenance Basis

| Basis | Questions | Share |
| --- | ---: | ---: |
| `LECTURER_SLIDE_PROOF` | 103 | 73.0% |
| `TEXTBOOK_OR_MATH_PROOF` | 32 | 22.7% |
| `INDEPENDENT_SOLVE` | 3 | 2.1% |
| `CONFLICTING_SOURCES` | 2 | 1.4% |
| `NO_KEY_AVAILABLE` | 1 | 0.7% |

### By Question Type

| Type | Questions | Share |
| --- | ---: | ---: |
| `single_choice` | 105 | 74.5% |
| `multiple_choice` | 29 | 20.6% |
| `true_false` | 7 | 5.0% |

### By Difficulty

| Difficulty | Questions | Share |
| --- | ---: | ---: |
| `FOUNDATION` | 92 | 65.2% |
| `STANDARD` | 42 | 29.8% |
| `ADVANCED` | 6 | 4.3% |
| `UNCLASSIFIED` | 1 | 0.7% |

### Pedagogical Richness

| Quality Attribute | Questions | Coverage |
| --- | ---: | ---: |
| Full per-option explanations (all options) | 141 | 100.0% |
| Step-by-step calculation steps | 27 | 19.1% |
| Common pitfalls noted | 61 | 43.3% |
| Key takeaway included | 141 | 100.0% |
| Incremental hints (0 / 1 / 2 / 3 levels) | 0 / 0 / 0 / 141 | ≥1 hint: 100.0% |
| Linked to ≥1 theory lesson | 141 | 100.0% |
| Contains KaTeX math | 118 | 83.7% |
| Contains figure(s) | 7 | 5.0% |
| Contains structured table | 3 | 2.1% |
| Contains code / pseudocode block | 0 | 0.0% |
| Uses shared context passage | 6 | 4.3% |

---

## 4. Chapter & Syllabus Coverage Matrix

| # | Chapter ID | Title | Weight | Topics | Lessons | Qs (Src/Gen) | VER | PROV | CONF | UNVER | Cards | CS Entries |
| ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | `it3190-ch-01` | Tổng quan Học máy & Khai phá dữ liệu | 8% | 2 | 2 | 16 (16/0) | 16 | 0 | 0 | 0 | 6 | 5 |
| 2 | `it3190-ch-02` | Tiền xử lý & Rời rạc hóa dữ liệu | 6% | 2 | 1 | 10 (9/1) | 9 | 1 | 0 | 0 | 6 | 4 |
| 3 | `it3190-ch-03` | Hồi quy tuyến tính & Điều chuẩn | 9% | 2 | 1 | 15 (14/1) | 13 | 1 | 1 | 0 | 7 | 8 |
| 4 | `it3190-ch-04` | Phân cụm dữ liệu | 10% | 2 | 1 | 14 (13/1) | 14 | 0 | 0 | 0 | 6 | 4 |
| 5 | `it3190-ch-05` | Đánh giá & Lựa chọn mô hình | 11% | 2 | 1 | 13 (11/2) | 12 | 1 | 0 | 0 | 7 | 9 |
| 6 | `it3190-ch-06` | Phân lớp theo láng giềng gần nhất — k-NN | 9% | 2 | 1 | 16 (15/1) | 16 | 0 | 0 | 0 | 6 | 4 |
| 7 | `it3190-ch-07` | Cây quyết định & Rừng ngẫu nhiên | 10% | 2 | 2 | 13 (13/0) | 13 | 0 | 0 | 0 | 6 | 5 |
| 8 | `it3190-ch-08` | Mô hình xác suất & Naive Bayes | 8% | 2 | 1 | 9 (7/2) | 9 | 0 | 0 | 0 | 6 | 9 |
| 9 | `it3190-ch-09` | Thuật toán EM & Hỗn hợp Gaussian — GMM | 4% | 2 | 1 | 5 (0/5) | 5 | 0 | 0 | 0 | 6 | 3 |
| 10 | `it3190-ch-10` | Mạng nơ-ron nhân tạo | 9% | 2 | 1 | 10 (9/1) | 10 | 0 | 0 | 0 | 7 | 4 |
| 11 | `it3190-ch-11` | Máy vector hỗ trợ — SVM | 9% | 2 | 1 | 10 (8/2) | 9 | 0 | 1 | 0 | 7 | 4 |
| 12 | `it3190-ch-12` | Khai phá luật kết hợp | 7% | 2 | 1 | 10 (8/2) | 9 | 0 | 0 | 1 | 7 | 4 |

- **Chapters without questions:** None (`0`)
- **Chapters without lessons:** None (`0`)
- **Topics without questions:** None (`0`)

---

## 5. Original Exams & Quiz Sets

| Exam ID | Semester | Type | Completeness | Qs (Act/Exp) | Key Status | VER | PROV | CONF | UNVER | GenQ | Source Material |
| --- | --- | --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | --- |
| `it3190-exam-20211-final` | 20211 | `ORIGINAL_FINAL_EXAM` | `PARTIAL` | 44/45 | `COMMUNITY_KEY` | 41 | 2 | 1 | 0 | 0 | `it3190-mat-015` |
| `it3190-exam-20212-final` | 20212 | `ORIGINAL_FINAL_EXAM` | `PARTIAL` | 39/40 | `COMMUNITY_KEY` | 37 | 1 | 1 | 0 | 0 | `it3190-mat-016` |
| `it3190-exam-20221-final` | 20221 | `ORIGINAL_FINAL_EXAM` | `PARTIAL` | 29/45 | `COMMUNITY_KEY` | 28 | 0 | 1 | 0 | 0 | `it3190-mat-017` |
| `it3190-exam-20222-final` | 20222 | `ORIGINAL_FINAL_EXAM` | `PARTIAL` | 45/45 | `NO_KEY` | 43 | 1 | 0 | 1 | 0 | `it3190-mat-018` |
| `it3190-exam-20242-final` | 20242 | `ORIGINAL_FINAL_EXAM` | `PARTIAL` | 39/40 | `NO_KEY` | 38 | 1 | 0 | 0 | 0 | `it3190-mat-019` |

---

## 6. Study Library Depth (Lessons, Cheat Sheets, Flashcards)

| Artifact Metric | Count |
| --- | ---: |
| Lessons | 14 |
| Total Objectives | 56 |
| Definitions | 62 |
| Key Points | 73 |
| KaTeX Formulas | 44 |
| Worked Examples | 15 |
| Worked Calculations | 19 |
| Comparison Tables | 17 |
| Diagrams / Figures in Lessons | 2 |
| Common Mistakes / MCQ Traps | 42 / 53 |
| Self-Check Question Links | 42 |
| Cheat Sheet Groups / Entries | 15 / 63 |
| Flashcards | 77 |

---

## 7. Multi-Exam Deduplicated Questions (Top 25)

| Question ID | Chapter | Appearances | Exam IDs | Stem Preview |
| --- | --- | ---: | --- | --- |
| `it3190-q-ck211-028` | `it3190-ch-07` | 5 | `it3190-exam-20211-final`, `it3190-exam-20212-final`, `it3190-exam-20221-final`, `it3190-exam-20222-final`, `it3190-exam-20242-final` | Với một cây quyết định học được, nhãn phân loại đối với $1$ ví dụ mới được xác định … |
| `it3190-q-ck211-008` | `it3190-ch-01` | 4 | `it3190-exam-20211-final`, `it3190-exam-20212-final`, `it3190-exam-20222-final`, `it3190-exam-20242-final` | Hãy chọn phát biểu đúng về **Quá khớp (Overfitting)**. |
| `it3190-q-ck211-012` | `it3190-ch-03` | 4 | `it3190-exam-20211-final`, `it3190-exam-20212-final`, `it3190-exam-20222-final`, `it3190-exam-20242-final` | Trong hồi quy tuyến tính, ta thường muốn tìm một hàm $f(\mathbf{x}; \mathbf{w}) = w_… |
| `it3190-q-ck211-042` | `it3190-ch-08` | 4 | `it3190-exam-20211-final`, `it3190-exam-20212-final`, `it3190-exam-20221-final`, `it3190-exam-20242-final` | Phân loại Bayes (Bayesian classifiers) là gì? |
| `it3190-q-ck211-043` | `it3190-ch-01` | 4 | `it3190-exam-20211-final`, `it3190-exam-20212-final`, `it3190-exam-20221-final`, `it3190-exam-20242-final` | Nhận định sau đúng hay sai? *“Học máy (Machine Learning) cung cấp các phương pháp để… |
| `it3190-q-ck211-002` | `it3190-ch-04` | 3 | `it3190-exam-20211-final`, `it3190-exam-20222-final`, `it3190-exam-20242-final` | Cho tập dữ liệu gồm các điểm dữ liệu sau: $A = (0; 2)$, $B = (0; 1)$ và $C = (1; 0)$… |
| `it3190-q-ck211-004` | `it3190-ch-07` | 3 | `it3190-exam-20211-final`, `it3190-exam-20221-final`, `it3190-exam-20222-final` | Cây quyết định (Decision Tree) ... |
| `it3190-q-ck211-005` | `it3190-ch-08` | 3 | `it3190-exam-20211-final`, `it3190-exam-20221-final`, `it3190-exam-20242-final` | Trong mô hình hóa xác suất, một biến quan sát được (observed variable) có thể biểu d… |
| `it3190-q-ck211-009` | `it3190-ch-03` | 3 | `it3190-exam-20211-final`, `it3190-exam-20222-final`, `it3190-exam-20242-final` | Phương pháp bình phương tối thiểu (OLS) chỉ có thể áp dụng được khi hàm hồi quy có đ… |
| `it3190-q-ck211-011` | `it3190-ch-11` | 3 | `it3190-exam-20211-final`, `it3190-exam-20221-final`, `it3190-exam-20242-final` | Với soft-margin SVM (ràng buộc $y_i(\langle \mathbf{w}, \mathbf{x}_i \rangle + b) \g… |
| `it3190-q-ck211-013` | `it3190-ch-03` | 3 | `it3190-exam-20211-final`, `it3190-exam-20222-final`, `it3190-exam-20242-final` | Mô hình hồi quy sau đây thuộc lớp nào? $f(\mathbf{x}) = w_0 + w_1 x_1 + \dots + w_n … |
| `it3190-q-ck211-014` | `it3190-ch-02` | 3 | `it3190-exam-20211-final`, `it3190-exam-20212-final`, `it3190-exam-20222-final` | Trong thống kê mô tả và tiền xử lý dữ liệu, định nghĩa **"mode"** (yếu vị / mốt) là … |
| `it3190-q-ck211-017` | `it3190-ch-05` | 3 | `it3190-exam-20211-final`, `it3190-exam-20222-final`, `it3190-exam-20242-final` | Cái gì là nhược điểm của phương pháp Hold-out ngẫu nhiên, nhưng lại có thể được giải… |
| `it3190-q-ck211-018` | `it3190-ch-06` | 3 | `it3190-exam-20211-final`, `it3190-exam-20212-final`, `it3190-exam-20222-final` | Xét tập học $8$ điểm dữ liệu dưới đây, trong đó $x_1, x_2$ là hai thuộc tính đầu vào… |
| `it3190-q-ck211-023` | `it3190-ch-01` | 3 | `it3190-exam-20211-final`, `it3190-exam-20222-final`, `it3190-exam-20242-final` | Hãy chọn phát biểu đúng về **Kém khớp (Underfitting)**. |
| `it3190-q-ck211-025` | `it3190-ch-08` | 3 | `it3190-exam-20211-final`, `it3190-exam-20222-final`, `it3190-exam-20242-final` | Cực đại hóa khả năng (Maximum Likelihood Estimation — MLE) có thể được sử dụng để là… |
| `it3190-q-ck211-032` | `it3190-ch-02` | 3 | `it3190-exam-20211-final`, `it3190-exam-20221-final`, `it3190-exam-20222-final` | Rời rạc hóa dữ liệu (Data discretization) là gì? |
| `it3190-q-ck211-034` | `it3190-ch-03` | 3 | `it3190-exam-20211-final`, `it3190-exam-20212-final`, `it3190-exam-20242-final` | Phương pháp bình phương tối thiểu (OLS) học một hàm $f(\mathbf{x}) = w_0 + w_1 x_1 +… |
| `it3190-q-ck211-035` | `it3190-ch-06` | 3 | `it3190-exam-20211-final`, `it3190-exam-20212-final`, `it3190-exam-20222-final` | Đối với giải thuật học láng giềng gần nhất (k-NN), điều gì xảy ra nếu sử dụng một số… |
| `it3190-q-ck212-006` | `it3190-ch-04` | 3 | `it3190-exam-20212-final`, `it3190-exam-20221-final`, `it3190-exam-20242-final` | Những phát biểu nào sau đây **SAI** về thuật toán K-means? |
| `it3190-q-ck212-015` | `it3190-ch-05` | 3 | `it3190-exam-20212-final`, `it3190-exam-20222-final`, `it3190-exam-20242-final` | Công việc của bạn yêu cầu xây dựng một bộ phân loại phán đoán một email cho trước là… |
| `it3190-q-ck212-022` | `it3190-ch-02` | 3 | `it3190-exam-20212-final`, `it3190-exam-20221-final`, `it3190-exam-20222-final` | Tiền xử lý dữ liệu (Data preprocessing) có thể xem như ... |
| `it3190-q-ck212-039` | `it3190-ch-05` | 3 | `it3190-exam-20212-final`, `it3190-exam-20222-final`, `it3190-exam-20242-final` | Phát biểu nào sau đây là **SAI** về đánh giá mô hình và lựa chọn mô hình? |
| `it3190-q-ck221-038` | `it3190-ch-07` | 3 | `it3190-exam-20221-final`, `it3190-exam-20222-final`, `it3190-exam-20242-final` | Giải thuật học cây quyết định **ID3** nguyên bản ... |
| `it3190-q-ck211-003` | `it3190-ch-10` | 2 | `it3190-exam-20211-final`, `it3190-exam-20221-final` | Trong mạng nơ-ron nhân tạo, đâu là lợi ích của hàm kích hoạt ReLU so với hàm kích ho… |

---

## 8. Honest Verification Triage (`CONFLICTING` & `UNVERIFIED`)

### `CONFLICTING` Questions (2)

| Question ID | Chapter | Competing Sources | Stem Preview |
| --- | --- | --- | --- |
| `it3190-q-ck211-037` | `it3190-ch-11` | Slide L11 tr. 27 — Hiệu chỉnh lambda = 1/C trong Hinge loss → [opt-b] vs Slide L11 tr. 32 & bài làm sinh viên CK 20221 p.38 (Q15) → [opt-c] | Nhắc lại hàm mục tiêu của soft-margin SVM có dạng $\\|\mathbf{w}\\|^2 + C \sum_i \xi_i$. Giảm … |
| `it3190-q-ck212-010` | `it3190-ch-03` | Giáo trình tham khảo ESL (2009, Ch. 4 §4.2, L0 tr. 10) & ghi chú SV CK 20212 tr. 4 → [opt-c] vs Slide bài giảng nhập môn L1 tr. 22 & L3 tr. 4–5 → [opt-e] | Cho các phát biểu về hồi quy tuyến tính: - **A.** Một mô hình hồi quy tuyến tính được học bằng… |

### `UNVERIFIED` Questions (1)

| Question ID | Chapter | Basis | Verification Note | Stem Preview |
| --- | --- | --- | --- | --- |
| `it3190-q-ck222-045` | `it3190-ch-12` | `NO_KEY_AVAILABLE` | File PDF nguồn `it3190-mat-018` (`Học máy - cuối kì 20222.pdf`, tr. 14, Open edX `#352277… | *(IT3191E EN — **BỊ CẮT CỤT TRONG PDF GỐC**)* Consider a set of $6$ transactions as shown in t… |

---

## 9. Referential Integrity & Figure Assets

- **Total `sourceRefs` checked:** 881
- **Broken `sourceRefs`:** `0`
- **Non-generated questions missing `sourceRefs`:** `0`
- **Original exams contaminated with `GENERATED_PRACTICE`:** `0`
- **Unique figures referenced:** 5 (original crop refs: 10, derivative refs: 1)
- **Missing figure files under `public/`:** `0`
