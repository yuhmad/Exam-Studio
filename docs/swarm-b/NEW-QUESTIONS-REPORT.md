# Báo cáo Câu hỏi Mới được Trích xuất (Swarm B v1.1)

- **Thời điểm tạo:** `2026-12-09T10:09:17Z`
- **Tổng câu hỏi mới:** **422** (đã khử trùng lặp tuyệt đối với 1.185 câu baseline v1.0.0 và giữa các extractor; 0 câu trùng bỏ qua ở bước merge: `0`).
- **Phân bố trạng thái:** `CONFLICTING`: **4**, `PROVISIONAL`: **58**, `VERIFIED`: **360**
- **Chi tiết machine-readable:** `.work/swarm-b/handover-diffs/new-questions.json`

## 1. Bảng tổng hợp theo môn / nguồn / worker

| Môn | Worker | Nguồn chính | `sourceType` | Tổng mới | VER | PROV | CONF | UNVER | Có hình |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| IT3120 | `sad-extractor` | `it3120-mat-020` | `ORIGINAL_FINAL_EXAM` | **28** | 21 | 7 | 0 | 0 | 8 |
| IT3120 | `sad-extractor` | `it3120-mat-029` | `ORIGINAL_OTHER_SOURCE` | **113** | 95 | 14 | 4 | 0 | 3 |
| IT3180 | `se-extractor-a` | `it3180-mat-068` | `ORIGINAL_OTHER_SOURCE` | **8** | 7 | 1 | 0 | 0 | 7 |
| IT3180 | `se-extractor-b` | `it3180-mat-062` | `ORIGINAL_QUIZ` | **54** | 52 | 2 | 0 | 0 | 27 |
| IT3180 | `se-extractor-b` | `it3180-mat-072` | `ORIGINAL_FINAL_EXAM,ORIGINAL_QUIZ` | **21** | 15 | 6 | 0 | 0 | 10 |
| IT3180 | `se-m75-1` | `it3180-mat-075` | `ORIGINAL_OTHER_SOURCE` | **66** | 61 | 5 | 0 | 0 | 0 |
| IT3180 | `se-m75-2` | `it3180-mat-075` | `ORIGINAL_OTHER_SOURCE` | **66** | 54 | 12 | 0 | 0 | 0 |
| IT3180 | `se-m75-3` | `it3180-mat-075` | `ORIGINAL_OTHER_SOURCE` | **65** | 55 | 10 | 0 | 0 | 0 |
| IT3190 | `ml-extractor` | `it3190-mat-020` | `ADAPTED_SOURCE` | **1** | 0 | 1 | 0 | 0 | 0 |

## 2. Hình ảnh mới trích xuất (`public/figures/*/v11-*`)

- **IT3190 (1 ảnh):** `v11-mv-ck211-033-table.png`
- **IT3180 (31 ảnh):** `v11-sea-m68-p02-q03.png`, `v11-sea-m68-p02-q04.png`, `v11-sea-m68-p03-q05.png`, `v11-sea-m68-p03-q06-opt1.png`, `v11-sea-m68-p03-q06-opt2.png`, `v11-sea-m68-p03-q06-opt3.png`, `v11-sea-m68-p03-q06-opt4.png`, `v11-sea-m68-p04-q06-opt5.png`, `v11-sea-m68-p04-q07.png`, `v11-sea-m68-p04-q08.png`, `v11-sea-m68-p05-q09.png`, `v11-seb-m62-p01-uc-profile.png`, `v11-seb-m62-p06-uc-abyz.png`, `v11-seb-m62-p09-uc-delivery.png`, `v11-seb-m62-p10-orderprocessor.png`, `v11-seb-m62-p16-uc-actort.png`, `v11-seb-m62-p18-uc-include.png`, `v11-seb-m62-p23-uc-exam.png`, `v11-seb-m72-p11-uc-b.png`, `v11-seb-m72-p12-uc-c.png`, `v11-seb-m72-p17-cls-restaurant.png`, `v11-seb-m72-p20-cls-team.png`, `v11-seb-m72-p23-cls-abcd.png`, `v11-seb-m72-p25-cls-comp.png`, `v11-seb-m72-p26-cls-talk.png`, `v11-seb-m72-p27-cls-abc.png`, `v11-seb-m72-p28-cls-abcde.png`, `v11-seb-m72-p29-cls-date.png`, `v11-sv-f71-006-p04.png`, `v11-sv-f71-009-p06.png`, `v11-sv-f71-037-m64-p153.png`
- **IT3120 (8 ảnh):** `v11-ext-m20-p02-01.png`, `v11-ext-m20-p08-01.png`, `v11-ext-m20-p14-01.png`, `v11-ext-m20-p15-01.png`, `v11-ext-m20-p27-01.png`, `v11-ext-m20-p42-01.png`, `v11-ext-m20-p43-01.png`, `v11-ext-m20-p46-01.png`

## 3. Phân nhóm chi tiết theo nguồn

- **IT3190 (+1):** `it3190-q-gk261-011` (`it3190-mat-020` p.4 Câu 11, `ADAPTED_SOURCE`, `PROVISIONAL`, `originalExamRefs: []` — rời rạc hóa có giám sát; giữ `PROVISIONAL` do thiếu khóa đáp án chính thức và tiêu chí dừng).
- **IT3180 `mat-068` (+8):** `it3180-q-m68v11-001, 003..009` (7V / 1P, `ORIGINAL_OTHER_SOURCE`, `originalExamRefs: []` — 8 MCQ tiếng Anh UML2 Use Case từ đề GK 20231, kèm 11 ảnh lossless sạch không khoanh đỏ; Q-2 trùng `m76-051` chỉ bổ sung `sourceRef`).
- **IT3180 `mat-062` (+54):** `it3180-q-m62v11-001..054` (52V / 2P — MS Forms có tick xanh `#3–#60`, khuyết `#1–#2` ở file gốc).
- **IT3180 `mat-072` (+21):** `it3180-q-m72v11-001..009` (Part A, tick xanh, 8V/1P) và `it3180-q-m72v11-010..021` (Part B UML Class, 7V/5P; đã hợp nhất chéo 3 câu từ `HOLD_PRIVACY` `mat-066` Q3/Q7/Q8 mà không cắt ảnh từ `mat-066`).
- **IT3180 `mat-075` (+197):** `it3180-q-m75v11-001..197` (`SAMPLE_EXAM` `ôn tập cuối kì 20252.pdf`, form trắng `hasAnswers: NONE`, loại `#1` tự luận E-Learning) — gán **170V / 27P** qua 3 slice độc lập (`se-m75-1/2/3`), `reviewer-se-m75` kiểm tra 100% + quét lỗi rớt đuôi OCR trên toàn bộ 985 lựa chọn (`0` lỗi sót).
- **IT3120 `mat-020` (+28):** `it3120-q-m20v11-001..028` (`ORIGINAL_FINAL_EXAM` CK 20211, nâng `it3120-exam-20211-final` từ `5 → 40/40 COMPLETE`), kèm 8 ảnh UML sạch `v11-ext-m20-*.png`.
- **IT3120 `mat-029` (+113):** `it3120-q-m29v11-001..113` (`ORIGINAL_OTHER_SOURCE`, `originalExamRefs: []`, bổ trợ từ 4 đề GK 20242 sau khi loại 46 câu nền `gk242-*` và 1 câu trùng nội bộ `D2-Q2`).

## 4. Lưu ý câu mới `CONFLICTING` (nếu có)

- **`it3120-q-m29v11-010`** (IT3120, `it3120-mat-029` p.2): MÂU THUẪN TRỰC TIẾP: Highlight vàng (#ffff00) trên đề cộng đồng it3120-mat-029 tr. 2 chọn 'SalaryAssignment là lớp thuộc nhóm dữ liệu', nhưng phân tích độc lập theo slide HUST IT3120 (it3120-mat-007 tr. 12, 14, 17) chỉ ra 'Lớp Inspector là…
- **`it3120-q-m29v11-072`** (IT3120, `it3120-mat-029` p.10): Câu hỏi có mâu thuẫn ngữ nghĩa giữa chuẩn UML 2.x nghiêm ngặt (NamedElement::name có bội số 0..1 — tùy chọn, khiến mệnh đề về Association sai và còn 3 mệnh đề đơn cùng đúng: opt-b, opt-d, opt-e) với cách hiểu lỏng trong một số đề trắc nghi…
- **`it3120-q-m29v11-086`** (IT3120, `it3120-mat-029` p.14): Mâu thuẫn trực tiếp giữa biểu đồ lớp gốc it3120-fig-m29-p14-01.png (chứng minh opt-a là phát biểu sai duy nhất; còn B, C, D, E đều đúng theo sơ đồ) với đánh dấu tô vàng cộng đồng #ffff00 tại nhãn F ('Tất cả đều sai') trong it3120-mat-029 t…
- **`it3120-q-m29v11-112`** (IT3120, `it3120-mat-029` p.16): Mâu thuẫn trực tiếp giữa slide chính thức HUST IT3120 it3120-mat-007 tr. 25 (khẳng định nguyên văn: chỉ đối tượng thực thể mới chỉ gửi thông điệp tới đối tượng thực thể khác → opt-c; lưu ý bản PDF còn giữ dấu chấm gốc sau 'Đối tượng thực t…
