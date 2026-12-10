# Source Coverage & 12-Chapter Verification Report — IT3100 (Phase O1)

- **Generated (UTC):** `2026-12-09T18:40:43Z`
- **Scope:** Official HUST `IT3100` (Lập trình hướng đối tượng — Java) syllabus verification, exam semester coverage, HUST vs. external material boundary, and Phase O2–O4 readiness.

## 1. 12-Chapter Verification Against Actual Official Lecture Slides

All **12 / 12** expected chapters exist as dedicated HUST SoICT lecture slide PDFs (`Slide/Bai 01` through `Slide/Bai 12`, total **794 slide pages**, **245.06 MiB**). Every slide deck's cover title (page 2) and objectives/outline (page 3) were directly extracted and verified:

| # | Chapter ID | Material ID | Expected Title | Actual Slide Cover Title | Match | Pages | Size (MiB) | Core Topics Verified |
| ---: | --- | --- | --- | --- | --- | ---: | ---: | --- |
| 1 | `it3100-ch-01` | `it3100-mat-001` | Tổng quan OOP | Bài 1: Tổng quan về lập trình hướng đối tượng | `MATCH_EXPANDED_TITLE` | 50 | 15.30 | Công nghệ lập trình hướng đối tượng: khái niệm, ưu điểm, vai trò, lịch sử; Đối tượng (trạng thái, hành vi) và Lớp (thuộc tính, phương thức); Tương tác giữa các đối tượng (thông điệp, giao diện); Ngôn ngữ lập trình Java, nền tảng Java (JVM/JRE/JDK), mô hình biên dịch & thông dịch |
| 2 | `it3100-ch-02` | `it3100-mat-002` | Cơ bản về Java và UML | Bài 2: Cú pháp Java cơ bản | `MATCH_COVER_SHORT_OBJECTIVES_INCLUDE_UML` | 98 | **46.92 ⚠️** | Định danh, câu lệnh, chú thích, biến trong Java; Kiểu dữ liệu nguyên thủy, ép kiểu, toán tử; Cấu trúc điều khiển và mảng trong Java; Ngôn ngữ mô hình hóa thống nhất UML và các loại biểu đồ thông dụng |
| 3 | `it3100-ch-03` | `it3100-mat-003` | Trừu tượng hóa và đóng gói | Bài 3: Trừu tượng hóa và Đóng gói | `EXACT_MATCH` | 46 | 12.49 | Bản chất, vai trò trừu tượng hóa; so sánh lớp và đối tượng; Đóng gói, che giấu dữ liệu, chỉ định truy cập (public/protected/default/private); Phương thức getter/setter, xây dựng lớp và quản lý package trong Java; Biểu diễn đối tượng, lớp, gói trong UML |
| 4 | `it3100-ch-04` | `it3100-mat-004` | Khởi tạo và sử dụng đối tượng | Bài 4: Khởi tạo và sử dụng đối tượng | `EXACT_MATCH` | 51 | 12.66 | Phương thức khởi tạo (constructor) và các loại constructor (mặc định, có tham số, sao chép); Khai báo, khởi tạo và sử dụng đối tượng (từ khóa this); Quản lý bộ nhớ (Stack/Heap), so sánh đối tượng (== vs equals); Hủy bỏ đối tượng, Garbage Collection và finalize() |
| 5 | `it3100-ch-05` | `it3100-mat-005` | Các kỹ thuật xây dựng lớp và sử dụng đối tượng | Bài 5: Các kỹ thuật xây dựng lớp và sử dụng đối tượng | `EXACT_MATCH` | 81 | 19.17 | Chồng phương thức (Method Overloading) và varargs; Thành viên đối tượng và thành viên lớp (static, final); Truyền tham số cho phương thức (pass-by-value trong Java); Một số lớp tiện ích trong Java (String, StringBuffer/StringBuilder, Wrapper, Math) |
| 6 | `it3100-ch-06` | `it3100-mat-006` | Kết tập và kế thừa | Bài 6: Kết tập và kế thừa | `EXACT_MATCH` | 53 | 13.69 | Tái sử dụng mã nguồn: Kết tập (Aggregation/Composition) và Kế thừa (Inheritance); So sánh kết tập (has-a) và kế thừa (is-a); biểu diễn trên UML; Nguyên lý kế thừa (extends, super), phạm vi truy cập trong kế thừa; Thứ tự khởi tạo và hủy bỏ đối tượng trong cây kế thừa |
| 7 | `it3100-ch-07` | `it3100-mat-007` | Một số kỹ thuật trong kế thừa | Bài 7: Một số kỹ thuật trong kế thừa | `EXACT_MATCH` | 71 | 18.09 | Ghi đè phương thức (Method Overriding) và quy tắc định nghĩa lại; Đơn kế thừa và đa kế thừa; vai trò của lớp Object; Lớp trừu tượng (abstract class) và giao diện (interface); Từ khóa final với lớp, phương thức, thuộc tính |
| 8 | `it3100-ch-08` | `it3100-mat-008` | Đa hình | Bài 8: Đa hình | `EXACT_MATCH` | 39 | 10.74 | Chuyển kiểu lên (Upcasting) và chuyển kiểu xuống (Downcasting), toán tử instanceof; Liên kết tĩnh (Static/Early Binding) và liên kết động (Dynamic/Late Binding); Kỹ thuật đa hình trong Java và thiết kế mở rộng |
| 9 | `it3100-ch-09` | `it3100-mat-009` | Lập trình tổng quát | Bài 9: Lập trình tổng quát | `EXACT_MATCH` | 70 | 18.81 | Khái niệm lập trình tổng quát (Generics) trong Java; Java Collections Framework: List, Set, Map, HashMap, TreeSet, Vector, ArrayList, Iterator; Lớp/phương thức tổng quát (Generic class/method) và ký tự đại diện (Wildcard: ?, extends, super); Comparable và Comparator |
| 10 | `it3100-ch-10` | `it3100-mat-010` | Ngoại lệ và xử lý ngoại lệ | Bài 10: Ngoại lệ và xử lý ngoại lệ | `EXACT_MATCH` | 63 | 15.30 | Khái niệm ngoại lệ (Exception), phân cấp Throwable (Error, Checked vs Unchecked Exception); Khối try / catch / finally và thứ tự bắt ngoại lệ; Ủy nhiệm ngoại lệ (throws) và ném ngoại lệ (throw); Tạo và sử dụng ngoại lệ tự định nghĩa (Custom Exception) |
| 11 | `it3100-ch-11` | `it3100-mat-011` | JavaFX | Bài 11: Lập trình giao diện GUI với JavaFX | `MATCH_EXPANDED_TITLE` | 101 | **44.65 ⚠️** | Kiến trúc ứng dụng JavaFX (Application, Stage, Scene, Scene Graph, Node); Layout Panes (VBox, HBox, BorderPane, GridPane, StackPane) và Controls; Xử lý sự kiện (EventHandler, Lambda, Event Dispatching); FXML, Controller, Scene Builder và mô hình MVC trong JavaFX |
| 12 | `it3100-ch-12` | `it3100-mat-012` | Biểu đồ lớp | Bài 12. Phân tích thiết kế hướng đối tượng và biểu đồ lớp | `MATCH_EXPANDED_TITLE` | 71 | 17.27 | Quy trình phân tích thiết kế hướng đối tượng (OOAD); Cấu trúc biểu đồ lớp UML (tên lớp, thuộc tính, phương thức, visibility +, -, #, ~); Các mối quan hệ giữa các lớp: Association, Aggregation, Composition, Generalization, Realization, Dependency và bội số (Multiplicity); Chuyển đổi bài toán thực tế sang Biểu đồ lớp và mã nguồn Java |

### Verification Notes on Chapter Titles
- **8 exact title matches:** Chapters 3, 4, 5, 6, 7, 8, 9, 10 match expected Vietnamese titles verbatim.
- **3 expanded official slide titles:** Chapter 1 (`Bài 1: Tổng quan về lập trình hướng đối tượng`), Chapter 11 (`Bài 11: Lập trình giao diện GUI với JavaFX`), and Chapter 12 (`Bài 12. Phân tích thiết kế hướng đối tượng và biểu đồ lớp`).
- **1 short cover title with full topic alignment:** Chapter 2's cover page reads `Bài 2: Cú pháp Java cơ bản`, while its filename (`Bai 02 - Co ban ve Java va UML.pdf`) and page 3 objectives explicitly include UML (`Hiểu được ý nghĩa ngôn ngữ mô hình hóa thống nhất UML, biết các loại biểu đồ thông dụng`). Recommend displaying `Cơ bản về Java và UML` in the Learning Path while noting the slide cover title.
- **Secondary confirmation:** HUST student theory summary `it3100-mat-015` (`LiThuyetTongHop1.pdf`, 30p) independently mirrors the exact same 12-chapter sequence (`Bài 1`–`Bài 12`).

## 2. HUST Exam Semester & Format Coverage (20161 – 20261)

| Semester | Final Exams (MCQ/MOOC) | Final Exams (Written/Paper) | Mock / Sample Exams | Midterms (Supplementary) | Canonical Sources | Answer Key Status |
| --- | --- | --- | --- | --- | --- | --- |
| `20161` | — | `m017` (JPG, mixed MCQ+written) | — | `m032` (JPG) | `m017`, `m032` | `NONE` (requires compiler/slide verification) |
| `20162` | — | `m018` (JPG) | — | — | `m018` | `NONE` (written rubric authoring) |
| `20172` | — | `m019` (JPG, HOLD_PRIVACY) | — | — | `m019` | `NONE` (written rubric authoring) |
| `20182` | — | `m020` (JPG) | — | — | `m020` | `NONE` (String code-trace + written) |
| `20192` | — | `m045` *(in OtherSchool, verified HUST)* | — | — | `m045` | `NONE` (written rubric authoring) |
| `20201` | — | `m021` (JPG) | — | — | `m021` | `NONE` (code-trace + Narita UML) |
| `20202` | — | `m046` *(IT3100E, in OtherSchool, verified HUST)* | `m036` (36 MCQ; dup `m040`) | — | `m036`, `m046` | `NONE` (36 MCQ + English written) |
| `20211` | `m022` (21p Moodle scan) | — | — | — | `m022` | `NONE` (21 Moodle code-trace MCQs) |
| `20221` | `m023` (32 MOOC MCQ; dups `m013`, `m039`) | — | — | — | `m023` | `NONE` (clean full-text MOOC exam) |
| `20222` | `m024` (~66 MOOC MCQ; dups `m025`, `m038`) | — | `m034` (~43 MOOC MCQ scan) | `m047` *(JPG, in OtherSchool, verified HUST)* | `m024`, `m034`, `m047` | `NONE` (~109 MOOC MCQ + written midterm) |
| `20231` | — | `m026` (2p K66 scan, HOLD_PRIVACY) | — | `m014` (rumor w/ student sol) | `m026`, `m014` | `NONE` (final) / `COMMUNITY_OR_STUDENT` (midterm) |
| `20232` | — | — | `m027` (~100 MOOC analysis + 1 written; dup `m041`) | `m033` (25 MCQ; dup `m037`) | `m027`, `m033` | `COMMUNITY_OR_STUDENT` (`m027`) / `NONE` (`m033`) |
| `20241` | `m029` (38 MCQ + 1 written; exact dup `m028`) | — | — | — | `m029` | `COMMUNITY_OR_STUDENT` (with explanations) |
| `20242` | `m030` (25 MCQ, yellow highlights) | `m031` (2 exams: KHMT + TTĐ) | — | — | `m030`, `m031` | `COMMUNITY_OR_STUDENT` (vector highlight in `m030`) |
| `20251` | `m042` (40 MCQ, D9-105), `m043` (40 MCQ, IT3100-162252) | `m031` (K69 KHMT Mobile/Quote) | — | — | `m042`, `m043`, `m031` | `EMBEDDED_IN_QUIZ` (40+40 answer grids — verify via `javac`) |
| `20261` | — | — | — | `m048` *(2p Kíp 2, in OtherSchool, verified HUST)* | `m048` | `NONE` (written + blurry p.2 MCQ) |
| Undated | — | `m049` *(likely HUST sample, 90m)* | `m035` (387 MS Forms P1+P2) | — | `m035`, `m015`, `m016`, `m049` | `NONE` (`m035`, `m016`, `m049`) / `COMMUNITY_OR_STUDENT` (`m015`) |

## 3. HUST vs. External University Segregation Policy

1. **Primary HUST IT3100 Pool (46 unique files: 47 all − 1 exact dup; plus 1 likely-HUST `m049`):**
   - Includes the **4 misplaced HUST files** discovered inside `exams/OtherSchool/` (`it3100-mat-045` 20192 written, `it3100-mat-046` 20202 SE Dept English track, `it3100-mat-047` 20222 midterm, `it3100-mat-048` 20261 Kíp 2 midterm). Provenance must cite both original relative path and verified HUST origin.
   - Yields an estimated **~550–650 unique raw HUST MCQ items** (after deduplicating `m035` against `20221`/`20222`/`20202`/`20232` and removing duplicate wrappers) plus **~15 distinct written Java/UML final-exam tasks** (`m017`–`m021`, `m026`, `m027` p.95, `m029` p.36, `m031`, `m045`, `m046`, `m049`).
   - **Midterm rule (AGENTS.md Section 1):** The 7 midterm files (`m014`, `m032`, `m033`/`037`, `m047`, `m048`, `m055`) are tagged `MIDTERM_EXAM` for supplementary topic practice ONLY — never build a standalone midterm exam mode.
2. **External University Pool (8 unique files: `m044`, `m050`–`m056`) — Strict Separation:**
   - **Java-compatible external practice (`7` files):** PTIT `INT1332` (`m044`, 100q w/ key), HCMUT (`m050`, ~180q scan), TDTU (`m051`, 40q w/ key), UET-VNU `INT2204` (`m053`–`m056`, 4 exams). May ONLY be used as clearly badged *External Supplementary Practice* if needed — **NEVER** included in HUST Official Past Exam sets or default HUST Mock Exam pool.
   - **Out-of-language EXCLUDE (`1` file — CRITICAL):** `it3100-mat-052` (`ÔnCkiDHQG_HCM.pdf`, UIT VNU-HCM, 123 pages) is written in **C++** (`578` C++ markers vs `1` Java mention: pointers, destructors, `virtual`, `cout`). **DO NOT** extract C++ syntax questions into IT3100 (Java)!

## 4. Readiness & Coverage Gaps for Phase O2–O4

- **Strongest source coverage:** Chapters 1–10 and Chapter 12 (Java syntax, encapsulation, constructors/memory, `static`/`final`/overloading, inheritance/composition, abstract class/interface/overriding, polymorphism/casting, generics/collections, exceptions, UML class diagrams) are heavily represented across both slides and HUST past exams (`20202`–`20251`).
- **Lighter past-exam coverage (needs targeted slide-derived questions in Phase O3):** **Chapter 11 (JavaFX)** has a rich 101-page official slide deck (`it3100-mat-011`) but fewer MCQs in older paper exams; Phase O3 should ensure balanced Chapter 11 coverage grounded directly in `it3100-mat-011`.
- **Answer verification priority:** Only `2` unique HUST files (`it3100-mat-042`, `it3100-mat-043`) have embedded answer-key grids, and `7` unique HUST files have student/community answers (`m014`, `m015`, `m027`, `m029`, `m030`). **Every single Java code-tracing and theory MCQ promoted to `VERIFIED` in Phase O3 MUST be independently compiled/executed with `javac`/`java` (when code-based) and/or proven against official slides `it3100-mat-001`..`012`.**
- **Written-answer & rubric richness:** `it3100-mat-031` (3 recent 2024.2–2025.1 written exams), `it3100-mat-045` (20192), `it3100-mat-046` (20202 IT3100E), `it3100-mat-026` (20231 K66), and `it3100-mat-029` p.36 provide authentic HUST `written_code` (`SELF_CHECK` + rubric + model Java solution) items.
