# Tóm tắt Kiểm chứng Python cho Câu hỏi Kỹ thuật / Kiểm thử IT3180 (`mat-075` & `theory-editor`)

- **Thời điểm tổng hợp:** `2026-12-09T10:09:17Z`
- **Nguồn:** Kết quả tái kiểm độc lập do `se-m75-1`, `se-m75-2`, `se-m75-3`, `reviewer-se-m75` (`.work/swarm-b/reviews/review-se-m75-{1,2,3}.json`), và `reviewer-ml-se` (`review-theory-editor.json`) thực hiện.

| Câu / Mục | Nguồn | Loại kiểm chứng | Kết quả tính toán xác nhận | Trạng thái |
| --- | --- | --- | --- | :---: |
| `it3180-q-m75v11-052` (`#53`) | `mat-075` | Statement coverage | Tối thiểu `3` test case: `(2,3)`, `(2,-1)`, `(-2,3)` | `VERIFIED` |
| `it3180-q-m75v11-057` (`#58`) | `mat-075` | Password validation trace | `len("ABC1234!") == 8`, có ký tự không phải chữ/số `'!'` | `VERIFIED` |
| `it3180-q-m75v11-071` (`#72`) | `mat-075` | Semantic Versioning | Breaking change nâng major → `v4.0.0` | `VERIFIED` |
| `it3180-q-m75v11-091` (`#92`) | `mat-075` | Equivalence Partitioning | Weak Robust `4` TC phủ `5/5` lớp (Strong Robust cần thêm 2 cặp dual-invalid không loại trừ rõ) | `PROVISIONAL` |
| `it3180-q-m75v11-096` (`#97`) | `mat-075` | Equivalence Partitioning | `3 + 2 = 5` lớp tương đương (`it3180-mat-048` p.12/19) | `VERIFIED` |
| `it3180-q-m75v11-112` (`#113`) | `mat-075` | Statement vs Branch coverage | `3/3` câu lệnh vs `1/2` nhánh (còn nhánh `else` ẩn) | `VERIFIED` |
| `it3180-q-m75v11-148` (`#149`) | `mat-075` | Branch coverage (`calculate(x,y)`) | 2 điều kiện quyết định, tối thiểu `3` TC: `(1,1)`, `(1,0)`, `(0,1)` | `VERIFIED` |
| `it3180-q-m75v11-160` (`#161`) | `mat-075` | Boundary / condition trace | `age = 12` rơi vào nhánh người lớn | `VERIFIED` |
| `it3180-q-m75v11-166` (`#167`) | `mat-075` | CPM critical path | `45 + 3 = 48` | `VERIFIED` |
| `it3180-q-m75v11-176` (`#177`) | `mat-075` | 3 `if` độc lập (giữ nguyên typo gốc p.77) | $2^3 = 8$ đường thi hành, tối thiểu `2` branch TC (`TTT`/`FFF`) | `PROVISIONAL` |
| `it3180-q-m75v11-192` (`#193`) | `mat-075` p.85 | `login("admin","password1",true)` | Bỏ qua `return false;` cuối → `4/5` stmt (`80%`), `3/6` branch (`50%`), `1/4` path (`25%`) | `PROVISIONAL` |
| `it3180-les-06` (CPM `H=5`) | `C4.3` p.23–24 | Forward/backward pass | Thời gian dự án `= 40`, đường găng `A→B→D→H→I`, `H = 5` (ghi chú typo Hình 4.1 ghi `6`) | `VERIFIED` |
