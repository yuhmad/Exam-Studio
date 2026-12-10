# Learning Content Report — IT3100 OOP Expansion (Phase O4)

- **Chủ sở hữu:** `learning-engineer`
- **Học phần:** `IT3100` — Lập trình hướng đối tượng (*Object-Oriented Programming*, HUST)
- **Nhánh:** `feature/oop-expansion` (Exam Studio `v1.3.0`, pack `schemaVersion: "1.1.0"`)
- **Trình sinh tự động:** [`scripts/it3100_build_learning_content.py`](../../scripts/it3100_build_learning_content.py)
- **Đầu ra staging (gitignored):**
  - `.extracted/it3100/staging/taxonomy.json` (`59,648` B) — định dạng `ChapterSchema[]` (sẵn sàng hợp nhất thành `public/packs/it3100/chapters.json`)
  - `.extracted/it3100/staging/lessons.json` (`207,964` B) — định dạng `LessonSchema[]`
  - `.extracted/it3100/staging/flashcards.json` (`105,865` B) — định dạng `FlashcardSchema[]`
  - `.extracted/it3100/staging/cheatsheets.json` (`53,157` B) — định dạng `CheatSheetSchema[]`

---

## 1. Tổng hợp Chỉ số Nội dung (Exact Counts)

| Thành phần | Số lượng | Ghi chú chi tiết |
| --- | ---: | --- |
| **Chapters (`taxonomy.json`)** | **12** | Khớp chính xác 12 bài giảng chính thức HUST (`it3100-ch-01`..`it3100-ch-12`), tổng `examWeightPercent = 100%` |
| **Topics (`taxonomy.json`)** | **36** | Các chủ đề hạt mịn `it3100-tp-<slug>` phủ đủ 100% mục lục slide + 1 chủ đề tổng hợp Java Trap Library |
| **Lessons (`lessons.json`)** | **13** | 12 bài giảng theo chương (`it3100-les-01-*`..`12-*`) + 1 chuyên đề **Java Trap Library** (`it3100-les-13-java-traps`) |
| **Java Traps Covered** | **17** | Đầy đủ 17 nhóm bẫy Java & OOP theo đề cương HUST trong `it3100-les-13-java-traps` và Cheat Sheet 3 |
| **Java Code Demos trong Lessons** | **22** | 21 tệp Java chuẩn biên dịch PASS bằng `javac 25.0.1` (`19` chạy `java 25.0.1` khớp output 100%) + 1 ví dụ JavaFX chuẩn API `Bài 11` |
| **Comparison Tables trong Lessons** | **20** | Bao quát đầy đủ các bảng đối chiếu kinh điển (`m001`–`m012` & `m016`) |
| **Worked Trace Walkthroughs** | **14** | Truy vết từng bước: Promotion, Access Matrix, GC, Static, Constructor Chaining, Overloading/Binding, ArrayList, Catch Order, JavaFX Event Flow, Multiplicity |
| **Flashcards (`flashcards.json`)** | **126** | ID chuẩn `it3100-fc-<ch>-<seq>`, 0 trùng lặp nội dung (`CONFUSABLE: 70`, `CONCEPT: 36`, `TERM: 11`, `DIAGRAM: 8`, `FORMULA: 1`) |
| **Cheat Sheets (`cheatsheets.json`)** | **3** | Tổng **20 nhóm**, **41 mục** (`10` bảng ma trận `tableData`, `5` khối mã `codeBlock` bẫy Java) |

---

## 2. Ánh xạ 12 Chương Chính thức & Độ phủ Nội dung

Toàn bộ cấu trúc được kiểm chứng trực tiếp từ 12 tệp văn bản trích xuất của slide chính thức HUST (`.extracted/it3100/text/it3100-mat-001.txt`..`012.txt`), bản tổng hợp 12 bài (`it3100-mat-015.txt`) và tập bài tập/bẫy luyện tập (`it3100-mat-016.txt`). Không có chủ đề Java ngoài đề cương IT3100.

| Mã chương | Tên chương chính thức | Nguồn slide | Trọng số | Topics | Lessons | Flashcards |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| `it3100-ch-01` | Tổng quan về lập trình hướng đối tượng | `m001` (50 tr.) | 6% | 3 | 1 | 10 |
| `it3100-ch-02` | Cơ bản về Java và UML | `m002` (98 tr.) | 10% | 4 | 1 | 12 |
| `it3100-ch-03` | Trừu tượng hóa và Đóng gói | `m003` (46 tr.) | 8% | 3 | 1 | 9 |
| `it3100-ch-04` | Khởi tạo và sử dụng đối tượng | `m004` (51 tr.) | 9% | 2 | 1 | 10 |
| `it3100-ch-05` | Các kỹ thuật xây dựng lớp và sử dụng đối tượng | `m005` (81 tr.) | 10% | 4 | 1 | 12 |
| `it3100-ch-06` | Kết tập và kế thừa | `m006` (53 tr.) | 9% | 3 | 1 | 10 |
| `it3100-ch-07` | Một số kỹ thuật trong kế thừa | `m007` (71 tr.) | 11% | 3 | 1 | 13 |
| `it3100-ch-08` | Đa hình | `m008` (39 tr.) | 10% | 2 | 1 | 10 |
| `it3100-ch-09` | Lập trình tổng quát | `m009` (70 tr.) | 9% | 3 | 1 | 12 |
| `it3100-ch-10` | Ngoại lệ và xử lý ngoại lệ | `m010` (63 tr.) | 8% | 3 | 1 | 10 |
| `it3100-ch-11` | Lập trình giao diện GUI với JavaFX | `m011` (101 tr.) | 4% | 3 | 1 | 8 |
| `it3100-ch-12` | Phân tích thiết kế hướng đối tượng và biểu đồ lớp | `m012` (71 tr.) | 6% | 3 | 2* | 10 |
| **Tổng** | **12 Chương chính thức HUST** | **`m001`–`m012`, `m015`, `m016`** | **100%** | **36** | **13** | **126** |

> *Ghi chú:* `it3100-les-13-java-traps` (order `13`) gắn vào topic chuyên đề `it3100-tp-java-traps-synthesis` của `it3100-ch-12` để bảo toàn đúng 12 chương chính thức, vượt qua 100% kiểm tra tham chiếu `validateSubjectPackIntegrity()`, đồng thời luôn hiển thị cuối lộ trình học trong `LessonDetailPage` (sắp xếp theo `(chapter.order, lesson.order)`).

---

## 3. Thư viện 17 Bẫy Java & OOP (`it3100-les-13-java-traps`)

1. **`==` vs `equals()` & Integer Cache (`[-128, 127]`)** — `m004` tr. 36–40
2. **Primitive vs Reference, Numeric Promotion (`short+short → int`) & Pass-by-Value (`swap`)** — `m002` tr. 35; `m005` tr. 32–40
3. **`String` Immutability, String Pool & `StringBuilder.equals()`** — `m005` tr. 58–70
4. **`static` vs Instance Members (`this` cấm trong `static`, static hiding)** — `m005` tr. 20–29; `m008` tr. 19
5. **Constructor Chaining (`implicit super()`, mất default constructor, cấm `super()` + `this()`)** — `m006` tr. 43–48; `m016` tr. 36–38
6. **`this` vs `super` (`this(...)` vs `super(...)`)** — `m007` tr. 20; `m016` tr. 8
7. **Access Modifiers (`public`/`protected`/`default`/`private` & top-level class)** — `m003` tr. 28–30; `m006` tr. 32–33
8. **Overloading vs Overriding (chữ ký, widening/varargs, compile-time overload)** — `m005` tr. 6–13; `m007` tr. 7–16
9. **Field Hiding & Static Method Hiding (luôn theo kiểu khai báo)** — `m008` tr. 18–19
10. **Dynamic Dispatch / Polymorphism (`Parent ref = new Child()`)** — `m008` tr. 20–28
11. **`abstract class` vs `interface` (tổ hợp `abstract` cấm, quên `public` khi `implements`, Java 8 `default` conflict)** — `m007` tr. 25–65
12. **Upcasting vs Downcasting & `instanceof` (`ClassCastException`, `null instanceof X == false`)** — `m008` tr. 8–14, 22
13. **Từ khóa `final` (tham chiếu `final` khả biến, method `final` vẫn overload được, class `final`)** — `m005` tr. 27–28; `m007` tr. 17–19
14. **Exception Handling (Checked vs Unchecked, `catch` con trước cha, `finally` + `return`, `throws` khi override)** — `m010` tr. 22–52; `m016` tr. 39
15. **Generics & Type Erasure (bất biến `List<Dog>`, cấm primitive, cấm `List<?>.add()`, `new T()`)** — `m009` tr. 18, 57–65
16. **JavaFX Lifecycle, Event Capturing/Bubbling (`consume()`) & FXML/Properties** — `m011` tr. 34–39, 75–98
17. **UML Class Diagram Relationships (Aggregation `◇──` vs Composition `◆──`, Generalization vs Realization, Dependency, Visibility, Multiplicity)** — `m012` tr. 24–61

---

## 4. Chi tiết 3 Tờ Cheat Sheet (`cheatsheets.json`)

| Cheat Sheet ID | Tiêu đề | Nhóm | Mục | Bảng `tableData` | Mã `codeBlock` |
| --- | --- | ---: | ---: | ---: | ---: |
| `it3100-cs-master-12ch` | Tờ tổng hợp toàn diện 12 Chương ôn thi cuối kỳ | 12 | 24 | 0 | 0 |
| `it3100-cs-comparisons-matrices` | Bảng so sánh & Ma trận tra nhanh (High-Yield Tables) | 5 | 10 | 10 | 0 |
| `it3100-cs-java-trap-checklist` | Sổ tay 17 Bẫy Java & Dự đoán Output (Quick-Check) | 3 | 7 | 0 | 5 |
| **Tổng** | **3 Cheat Sheets** | **20** | **41** | **10** | **5** |

---

## 5. Xử lý Lỗi Ligature PowerPoint & Kiểm chứng Độc lập (Verification Evidence)

- **Chuẩn hóa Unicode & PowerPoint Ligature (`EXTRACTION-ISSUES.md` Issue 1):** Toàn bộ lỗi mã hóa font PowerPoint trong 12 slide (`Mục $êu`, `Mục %êu`, `h4ps`, `upcas/ng`, `collec<on`, `thuộc +nh`, `liên kết =nh`, `Phân ,ch`) đã được chuẩn hóa sạch sang tiếng Việt NFC; trình kiểm tra tự động xác nhận `0` chuỗi ligature hỏng và `0` chuỗi non-NFC trong cả 4 tệp JSON.
- **Kết quả chạy kiểm chứng thực tế:**
  1. **Builder + Bounds + PII + Java Verification:**
     - Lệnh: `/opt/anaconda3/bin/python3 scripts/it3100_build_learning_content.py --verify-java`
     - Kết quả: `exit 0` — `Chapters: 12`, `Topics: 36`, `Lessons: 13`, `Java Traps: 17`, `Lesson Java Demos: 22`, `Flashcards: 126`, `Cheat Sheets: 3 (20 groups, 41 entries)`, `Java Verification: compiled=21, executed=19, failures=0`.
     - Toàn bộ `materialId` và `1 <= pdfPage <= pageCount` khớp `docs/v1.3/MATERIAL-INVENTORY.json`; `0` rò rỉ PII/đường dẫn cục bộ.
  2. **Kiểm chứng Zod trực tiếp trên `src/core/schemas/content.schema.ts`:**
     - `z.array(ChapterSchema).parse(taxonomy)` — **PASS**
     - `z.array(LessonSchema).parse(lessons)` — **PASS**
     - `z.array(FlashcardSchema).parse(flashcards)` — **PASS**
     - `z.array(CheatSheetSchema).parse(cheatsheets)` — **PASS**
     - `SubjectPackSchema.parse(pack)` + `validateSubjectPackIntegrity(pack)` — **PASS (`0` issues)**
  3. **Kiểm chứng KaTeX (`katex.renderToString`, `throwOnError: true`):**
     - `25` biểu thức toán học kiểm thử: **`0` KaTeX errors**, **`0` stray `$` warnings**.
  4. **Đối chiếu STDOUT thực thi thực tế (`javac 25.0.1` / `java 25.0.1`):**
     - Toàn bộ `19/19` chương trình có `main()` (`Bike`, `HelloWorld`, `CastingAndOperatorsDemo`, `JaggedArrayDemo`, `EquivalenceDemo`, `ObjectArrayDemo`, `PassByValueDemo`, `StringVsBuilderDemo`, `ChildBox`, `Circle`, `HybridPrinter`, `Boy`, `PolymorphismArrayDemo`, `GenericsWildcardDemo`, `CollectionComparatorDemo`, `ExceptionFlowDemo`, `UmlRelationshipsDemo`, `MasterJavaTrapDemo`, `SubtleTrapsDemo`) in ra đúng từng dòng kết quả đã nêu trong bài học; `2/2` lớp thư viện không `main()` (`BankAccount`, `TuGiac`) biên dịch sạch không lỗi.

---

## 6. Ghi chú bàn giao cho Phase hợp nhất Pack (O5 / O7)

- Khi hợp nhất thành `public/packs/it3100/`:
  - `.extracted/it3100/staging/taxonomy.json` → `public/packs/it3100/chapters.json`
  - `.extracted/it3100/staging/lessons.json` → `public/packs/it3100/lessons.json` (có thể tùy chọn điền thêm `selfCheckQuestionIds` từ tập câu hỏi `VERIFIED` của từng chương sau khi Phase O3/O4 câu hỏi hoàn tất)
  - `.extracted/it3100/staging/flashcards.json` → `public/packs/it3100/flashcards.json`
  - `.extracted/it3100/staging/cheatsheets.json` → `public/packs/it3100/cheatsheets.json`
