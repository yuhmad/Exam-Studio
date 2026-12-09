# Báo cáo Chất lượng Nội dung — IT3190 — Nhập môn Học máy & Khai phá dữ liệu (Swarm B v1.1)

- **Thời điểm tạo:** `2026-12-09T10:09:17Z` | **Pack version:** `1.0.0` → **`1.1.0`**

## 1. Chỉ số trước / sau

| Chỉ số | Baseline v1.0.0 | Final v1.1.0 | Thay đổi |
| --- | ---: | ---: | ---: |
| Tổng câu hỏi | 140 | **141** | +1 |
| Câu hỏi từ nguồn gốc (`sourceQuestions`) | 122 | **123** | +1 |
| Câu hỏi luyện tập sinh (`GENERATED_PRACTICE`) | 18 | 18 | +0 |
| `VERIFIED` | 125 (89.3%) | **135 (95.7%)** | +10 |
| `PROVISIONAL` | 10 | 3 | -7 |
| `CONFLICTING` (auto-grade tắt, `[]`) | 4 | 2 | -2 |
| `UNVERIFIED` (auto-grade tắt, `[]`) | 1 | 1 | +0 |
| Đề thi/quiz (`C/P/E`) | 5 (0/5/0) | **5 (0/5/0)** | +0 |
| Bài học / Self-checks (tất cả `VERIFIED`) | 14 / 42 | 14 / 42 | +0 |
| Flashcards | 72 | **77** | +5 |
| Cheat sheets / Entries | 2 / 63 | 2 / **63** | +0 |
| Độ phủ nguồn Full % / Touched % | 78.9% / 100.0% | **73.7% / 100.0%** | -5.2pp / +0.0pp |
| Câu hỏi thay đổi `correctOptionIds` | — | **2** | — |
| Ảnh mới trích xuất (`v11-*`) | — | **1** | — |

## 2. Ma trận chuyển trạng thái câu baseline

- `CONFLICTING->CONFLICTING`: **2**
- `CONFLICTING->VERIFIED`: **2**
- `PROVISIONAL->PROVISIONAL`: **2**
- `PROVISIONAL->VERIFIED`: **8**
- `UNVERIFIED->UNVERIFIED`: **1**
- `VERIFIED->VERIFIED`: **125**

## 3. Phân bố theo chương (hiện tại)

| Chapter ID | Tiêu đề | Tổng Q | VER | PROV | CONF | UNVER | Tỷ lệ VER |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `it3190-ch-01` | Tổng quan Học máy & Khai phá dữ liệu | 16 | 16 | 0 | 0 | 0 | 100.0% |
| `it3190-ch-02` | Tiền xử lý & Rời rạc hóa dữ liệu | 10 | 9 | 1 | 0 | 0 | 90.0% |
| `it3190-ch-03` | Hồi quy tuyến tính & Điều chuẩn | 15 | 13 | 1 | 1 | 0 | 86.7% |
| `it3190-ch-04` | Phân cụm dữ liệu | 14 | 14 | 0 | 0 | 0 | 100.0% |
| `it3190-ch-05` | Đánh giá & Lựa chọn mô hình | 13 | 12 | 1 | 0 | 0 | 92.3% |
| `it3190-ch-06` | Phân lớp theo láng giềng gần nhất — k-NN | 16 | 16 | 0 | 0 | 0 | 100.0% |
| `it3190-ch-07` | Cây quyết định & Rừng ngẫu nhiên | 13 | 13 | 0 | 0 | 0 | 100.0% |
| `it3190-ch-08` | Mô hình xác suất & Naive Bayes | 9 | 9 | 0 | 0 | 0 | 100.0% |
| `it3190-ch-09` | Thuật toán EM & Hỗn hợp Gaussian — GMM | 5 | 5 | 0 | 0 | 0 | 100.0% |
| `it3190-ch-10` | Mạng nơ-ron nhân tạo | 10 | 10 | 0 | 0 | 0 | 100.0% |
| `it3190-ch-11` | Máy vector hỗ trợ — SVM | 10 | 9 | 0 | 1 | 0 | 90.0% |
| `it3190-ch-12` | Khai phá luật kết hợp | 10 | 9 | 0 | 0 | 1 | 90.0% |

## 4. Thay đổi Lý thuyết / Cheat sheet / Flashcard

- Bài học cập nhật: **8** (`it3190-les-04-linear-regression-regularization`, `it3190-les-05-kmeans-clustering`, `it3190-les-06-model-assessment-metrics`, `it3190-les-07-knn`, `it3190-les-08-decision-trees-id3`, `it3190-les-12-neural-networks-backprop`, `it3190-les-13-svm-kernels`, `it3190-les-14-association-rules-apriori`)
- Mục cheat sheet cập nhật/thêm: **8**
- Flashcard cập nhật / thêm mới: **4** / **5**
- Self-check chưa `VERIFIED`: **0**

## 5. Cặp trùng lặp baseline được giữ ID ổn định (Option B)

- Tổng cặp ghi nhận trong [`DUPLICATE-ALIAS-MAP.json`](./DUPLICATE-ALIAS-MAP.json): **0** (trong đó **0** cặp kích hoạt `WARN:UNMERGED_DUPLICATE_QUESTION` do đã làm sạch đuôi OCR/timer/hình; 100% ID v1.0.0 được bảo toàn).

## 6. Câu mới bổ sung: **1** (chi tiết xem [`NEW-QUESTIONS-REPORT.md`](./NEW-QUESTIONS-REPORT.md))

- `it3190-mat-020`: **+1** (`0V / 1P / 0C / 0U`)
