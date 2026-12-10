# IT3100 OOP — Java Answer Verification Report (v1.3.0)

## 1. Môi trường kiểm chứng cục bộ (Local Verification Environment)

> **Lưu ý quan trọng về phiên bản JDK:** Môi trường kiểm chứng cục bộ dưới đây dùng **JDK 25.0.1** trên macOS arm64 — **KHÔNG khẳng định đây là JDK thi chính thức của HUST** (chương trình IT3100 HUST giảng dạy & ra đề theo chuẩn Java 8/11/17/21 LTS). Mọi câu hỏi có ngữ nghĩa nhạy cảm theo phiên bản Java (ví dụ **JEP 513 — Flexible Constructor Bodies** được chính thức hóa trong JDK 25) đều được kiểm chứng chéo bằng `javac --release 17` và gắn cờ rõ ràng ở Mục 4.

| Thuộc tính | Giá trị |
| --- | --- |
| Thời điểm chạy (UTC) | `2026-12-09T19:30:49Z` |
| `javac -version` | `javac 25.0.1` |
| `java -version` | `java version "25.0.1" 2025-10-21 LTS` |
| Hệ điều hành / Kiến trúc | `macOS-26.0.1-arm64-arm-64bit` (`arm64`) |
| Sandbox an toàn | `tempfile.TemporaryDirectory`, không mạng, không secrets, `javac` timeout `15s`, `java -Xmx128m` timeout `5s` |

## 2. Tổng hợp theo tập dữ liệu (Dataset Summary)

| Tập dữ liệu | Tổng câu hỏi | Kiểm chứng Java | Lên `VERIFIED` (`javac_execution`) | `CONFLICTING` (Java) | Chưa giải quyết | Phân bố trạng thái sau kiểm chứng |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `supplementary` | 224 | 65 | 63 | 2 | 0 | `CONFLICTING`: 4, `PROVISIONAL`: 63, `VERIFIED`: 157 |
| `hust` | 261 | 145 | 140 | 5 | 0 | `CONFLICTING`: 5, `VERIFIED`: 256 |

## 3. Phân bố theo chế độ kiểm chứng (Verification Modes)

| Chế độ kiểm chứng | Số câu |
| --- | ---: |
| `COMPILE_CHECK` | 1 |
| `COMPILE_ERROR` | 34 |
| `COMPILE_ERROR_CONFLICT` | 2 |
| `CONCEPTUAL_WITH_ILLUSTRATION` | 3 |
| `MULTI_PROBE` | 52 |
| `MULTI_PROBE_CONFLICT` | 3 |
| `PREDICT_OUTPUT` | 86 |
| `PREDICT_OUTPUT_CONFLICT` | 2 |
| `RUNTIME_EXCEPTION` | 5 |
| `WRITTEN_MODEL_SOLUTION` | 22 |

## 4. Cảnh báo ngữ nghĩa nhạy cảm theo phiên bản Java (Java Version Sensitivity)

- **`it3100-q-ext-uet-027`** (`supplementary`, `MULTI_PROBE`): Inherited `public static void main(String[] args)` works identically in Java 8/11/17/21/25. Note: JDK 25 (JEP 512) also permits instance `void main()` without `public static String[] args`, which does NOT apply to classic HUST exam JDK (Java 8-21); option A remains uniquely correct under classic Java.
- **`it3100-q-ext-uet-048`** (`supplementary`, `WRITTEN_MODEL_SOLUTION`): CRITICAL JAVA VERSION DIFFERENCE (JEP 513 — Flexible Constructor Bodies, finalized in JDK 25): The statement sequence `id = sid; super(n);` in `Employee(String n, String sid)` is a COMPILE ERROR in Java 8/11/17/21 (verified with `javac --release 17`: `call to super must be first statement in constructor`), which matches the original UET-VNU 2020-2021 exam and HUST IT3100 Java curriculum. Under local JDK 25.0.1, JEP 513 permits initializing own fields in the constructor prologue before `super(n)`, so isolated `IsoSuper.java` compiles under JDK 25! The model solution puts `super(n)` first and compiles cleanly on BOTH `--release 17` and JDK 25.0.1.
- **`it3100-q-ex16-010`** (`supplementary`, `COMPILE_ERROR`): Even with JEP 513 (Flexible Constructor Bodies in JDK 25), a constructor can contain at most ONE explicit constructor invocation (`super(...)` OR `this(...)`, never both). Diagnostic wording changed slightly from Java 17 (`call to this must be first statement in constructor`) to JDK 25 (`redundant explicit constructor invocation`).
- **`it3100-q-dm202-033`** (`hust`, `MULTI_PROBE`): CRITICAL JAVA VERSION DIFFERENCE (JEP 441 — Pattern Matching for switch, finalized in JDK 21): Under Java 7–17 (`javac --release 17`, matching HUST IT3100 exam standard), `switch (Long x)` FAILS to compile (`selector type Long is not allowed`), so ONLY `char`, `byte`, `String`, `int` (B, C, D, E) are valid. Under local JDK 25.0.1 (Java 21+), `switch` accepts any reference type including `Long` when a `default:` branch is present (`double` still fails without preview JEP 507).
- **`it3100-q-ot35-047`** (`hust`, `MULTI_PROBE`): Both JDK 25 (JEP 513: `redundant explicit constructor invocation`) and Java 17 (`call to this must be first statement in constructor`) reject calling both `super()` and `this(10)` in the same constructor.

## 5. Bảng kết quả kiểm chứng từng câu hỏi Java

| ID câu hỏi | Tập | Loại | Chế độ | Trạng thái trước → sau | Tóm tắt bằng chứng `javac/java 25.0.1` |
| --- | --- | --- | --- | --- | --- |
| `it3100-q-ext-ptit-012` | `supplementary` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'null'` uniquely matches ['opt-b']. |
| `it3100-q-ext-ptit-013` | `supplementary` | `single_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Probed all 4 fixes: opt-a (`this.model = model;`) compiles & prints `Ford`; opt-b/c fail javac; opt-d throws StackOverflowError. |
| `it3100-q-ext-ptit-021` | `supplementary` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'B'` uniquely matches ['opt-b']. |
| `it3100-q-ext-ptit-027` | `supplementary` | `single_choice` | `CONCEPTUAL_WITH_ILLUSTRATION` | `PROVISIONAL` → `VERIFIED` | Snippet compiles & executes (`Got an int`), confirming same-class Method Overloading (display(int) vs display(String)). |
| `it3100-q-ext-ptit-035` | `supplementary` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'[B, A, C]'` uniquely matches ['opt-b']. |
| `it3100-q-ext-ptit-040` | `supplementary` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'2'` uniquely matches ['opt-b']. |
| `it3100-q-ext-ptit-044` | `supplementary` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'Finally block\n1'` uniquely matches ['opt-c']. |
| `it3100-q-ext-ptit-062` | `supplementary` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'true\nfalse'` uniquely matches ['opt-b']. |
| `it3100-q-ext-ptit-069` | `supplementary` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'[1]'` uniquely matches ['opt-b']. |
| `it3100-q-ext-ptit-070` | `supplementary` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'Hello World'` uniquely matches ['opt-c']. |
| `it3100-q-ext-ptit-074` | `supplementary` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'3'` uniquely matches ['opt-b']. |
| `it3100-q-ext-ptit-080` | `supplementary` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'ABC'` uniquely matches ['opt-d']. |
| `it3100-q-ext-ptit-086` | `supplementary` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'true\nfalse'` uniquely matches ['opt-b']. |
| `it3100-q-ext-ptit-093` | `supplementary` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'Hello'` uniquely matches ['opt-b']. |
| `it3100-q-ext-ptit-094` | `supplementary` | `single_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Original prints `Hello`; opt-a (`str = str.concat(" World");`) prints `Hello World`; opt-b (`str.append(...)`) fails javac. |
| `it3100-q-ext-ptit-099` | `supplementary` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'ACB'` uniquely matches ['opt-b']. |
| `it3100-q-ext-tdtu-004` | `supplementary` | `true_false` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Interface containing nested class compiles & prints `Nested inside interface`, disproving the claim (opt-b False). |
| `it3100-q-ext-tdtu-009` | `supplementary` | `multiple_choice` | `MULTI_PROBE_CONFLICT` | `CONFLICTING` → `CONFLICTING` | CONFLICT CONFIRMED by javac 25.0.1: Original fails at `hotel.book(2)`; TDTU student key opt-a ALSO fails javac (`super.book()` has no matching 0-arg method); opt-b compiles & prints `1`; opt-c compiles & prints `2`. |
| `it3100-q-ext-tdtu-014` | `supplementary` | `single_choice` | `PREDICT_OUTPUT_CONFLICT` | `CONFLICTING` → `CONFLICTING` | CONFLICT CONFIRMED by javac/java 25.0.1: `e.test(9 * 1000000000)` compiles cleanly and prints `int a` (opt-a), contradicting TDTU student key opt-c (`Long a`). |
| `it3100-q-ext-tdtu-015` | `supplementary` | `single_choice` | `CONCEPTUAL_WITH_ILLUSTRATION` | `PROVISIONAL` → `VERIFIED` | Snippet compiles & executes (`displaying shape\nmoving game piece`), proving PlayerPiece inherits public displayShape() from GameShape (opt-b). |
| `it3100-q-ext-tdtu-021` | `supplementary` | `single_choice` | `COMPILE_ERROR` | `PROVISIONAL` → `VERIFIED` | javac failed as expected matching key ['opt-c']: `Main.java:8: error: foo() in Derived cannot override foo() in Base` |
| `it3100-q-ext-tdtu-022` | `supplementary` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'Derived::show() called'` uniquely matches ['opt-a']. |
| `it3100-q-ext-tdtu-023` | `supplementary` | `single_choice` | `COMPILE_ERROR` | `PROVISIONAL` → `VERIFIED` | javac failed as expected matching key ['opt-c']: `Main.java:8: error: show() in Derived cannot override show() in Base` |
| `it3100-q-ext-tdtu-024` | `supplementary` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'Got the Test Exception\nInside finally block'` uniquely matches ['opt-a']. |
| `it3100-q-ext-tdtu-025` | `supplementary` | `single_choice` | `COMPILE_ERROR` | `PROVISIONAL` → `VERIFIED` | javac failed as expected matching key ['opt-a']: `Test.java:10: error: exception ArrayIndexOutOfBoundsException has already been caught` |
| `it3100-q-ext-tdtu-026` | `supplementary` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'a = 0\nDivide by zero error\ninside the finally block'` uniquely matches ['opt-c']. |
| `it3100-q-ext-tdtu-028` | `supplementary` | `single_choice` | `COMPILE_ERROR` | `PROVISIONAL` → `VERIFIED` | javac failed as expected matching key ['opt-d']: `Main.java:10: error: exception Derived has already been caught` |
| `it3100-q-ext-tdtu-030` | `supplementary` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'20'` uniquely matches ['opt-a']. |
| `it3100-q-ext-tdtu-031` | `supplementary` | `single_choice` | `COMPILE_ERROR` | `PROVISIONAL` → `VERIFIED` | javac failed as expected matching key ['opt-b']: `Main.java:5: error: variable i might already have been assigned` |
| `it3100-q-ext-uet-008` | `supplementary` | `multiple_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Probed `A obj = new B()`: `obj.m()` prints `B.m` (confirming opt-b, opt-d; disproving opt-c); `obj.onlyB()` fails javac (disproving opt-a). |
| `it3100-q-ext-uet-009` | `supplementary` | `multiple_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Execution of `A obj = new B()` prints `A constructor` then `B constructor`, proving opt-a and opt-d. |
| `it3100-q-ext-uet-011` | `supplementary` | `written_code` | `WRITTEN_MODEL_SOLUTION` | `PROVISIONAL` → `VERIFIED` | Compiled 1 model solution Java unit(s) cleanly and executed `main` with exit code 0. |
| `it3100-q-ext-uet-012` | `supplementary` | `written_code` | `WRITTEN_MODEL_SOLUTION` | `PROVISIONAL` → `VERIFIED` | Compiled 1 model solution Java unit(s) cleanly. |
| `it3100-q-ext-uet-013` | `supplementary` | `written_code` | `WRITTEN_MODEL_SOLUTION` | `PROVISIONAL` → `VERIFIED` | Compiled 1 model solution Java unit(s) cleanly. |
| `it3100-q-ext-uet-018` | `supplementary` | `single_choice` | `COMPILE_ERROR` | `PROVISIONAL` → `VERIFIED` | javac failed as expected matching key ['opt-a']: `Unit.java:5: error: m() in B cannot override m() in A` |
| `it3100-q-ext-uet-019` | `supplementary` | `single_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Cross-package static read (`Config.MAX_CONN` -> `20`) proves public+static; reassignment fails javac (`final`), proving opt-c. |
| `it3100-q-ext-uet-020` | `supplementary` | `multiple_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Generic invariance confirmed: `Pair<Person> = new Pair<Student>()` fails javac (opt-b); `Pair<? extends Person> = new Pair<Student>()` compiles & runs (opt-c). |
| `it3100-q-ext-uet-027` | `supplementary` | `single_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Running `java Child` executes inherited `Parent.main` and prints `Inherited main works!` on both JDK 25 and `--release 17` (opt-a). |
| `it3100-q-ext-uet-028` | `supplementary` | `short_answer` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Exact stdout matched acceptedAnswer `'Dog..'`. |
| `it3100-q-ext-uet-029` | `supplementary` | `written_code` | `WRITTEN_MODEL_SOLUTION` | `PROVISIONAL` → `VERIFIED` | Compiled 1 model solution Java unit(s) cleanly. |
| `it3100-q-ext-uet-030` | `supplementary` | `written_code` | `WRITTEN_MODEL_SOLUTION` | `PROVISIONAL` → `VERIFIED` | Compiled 1 model solution Java unit(s) cleanly. |
| `it3100-q-ext-uet-031` | `supplementary` | `written_code` | `WRITTEN_MODEL_SOLUTION` | `PROVISIONAL` → `VERIFIED` | Compiled 1 model solution Java unit(s) cleanly and executed `main` with exit code 0. |
| `it3100-q-ext-uet-047` | `supplementary` | `single_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Both `A a1 = new B()` and `A a2 = (A) new B()` compile identically, call `B.f()`, and share runtime class `B` (opt-c). |
| `it3100-q-ext-uet-048` | `supplementary` | `written_code` | `WRITTEN_MODEL_SOLUTION` | `PROVISIONAL` → `VERIFIED` | Broken code fails javac (both JDK 25 & --release 17); model solution compiles & runs cleanly (`My name is `). JEP 513 version sensitivity confirmed: isolated `id = sid; super(n);` fails --release 17, compiles on JDK 25 (True). |
| `it3100-q-ext-uet-049` | `supplementary` | `short_answer` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Exact stdout matched acceptedAnswer `'My name is Terry\nMy name is'`. |
| `it3100-q-ext-hcmut-004` | `supplementary` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'6'` uniquely matches ['opt-a']. |
| `it3100-q-ext-hcmut-005` | `supplementary` | `single_choice` | `COMPILE_ERROR` | `PROVISIONAL` → `VERIFIED` | javac failed as expected matching key ['opt-a']: `Rand.java:4: error: incompatible types: possible lossy conversion from double to int` |
| `it3100-q-ext-hcmut-007` | `supplementary` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'false'` uniquely matches ['opt-c']. |
| `it3100-q-ext-hcmut-014` | `supplementary` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'my son'` uniquely matches ['opt-b']. |
| `it3100-q-ex16-001` | `supplementary` | `multiple_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Probed all 4 identifiers: `$char` & `_int` compile; `1MyNumber` & `case` fail javac (opt-b, opt-c). |
| `it3100-q-ex16-002` | `supplementary` | `single_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Probed all 4 `char` declarations: only opt-a (`char my_char = 'c';`) compiles; opt-b/c/d fail javac. |
| `it3100-q-ex16-003` | `supplementary` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `' y= 42\n b=  48'` uniquely matches ['opt-b']. |
| `it3100-q-ex16-004` | `supplementary` | `single_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Probed all 7 primitive numeric types for `c = a * ++b`: only `int, long, float, double` compile (opt-d); `byte, short, char` fail with lossy conversion. |
| `it3100-q-ex16-005` | `supplementary` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'output: 1'` uniquely matches ['opt-b']. |
| `it3100-q-ex16-008` | `supplementary` | `single_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Probed all 5 method declarations: only opt-b (`void method2() { }`) compiles. |
| `it3100-q-ex16-009` | `supplementary` | `true_false` | `COMPILE_ERROR` | `PROVISIONAL` → `VERIFIED` | javac fails as expected when `import` precedes `package` (opt-b). |
| `it3100-q-ex16-010` | `supplementary` | `single_choice` | `COMPILE_ERROR` | `PROVISIONAL` → `VERIFIED` | Calling both `super()` and `this(10)` fails javac on both JDK 25 (JEP 513 still forbids 2 explicit ctor invocations) and `--release 17` (opt-b). |
| `it3100-q-ex16-011` | `supplementary` | `single_choice` | `COMPILE_ERROR` | `PROVISIONAL` → `VERIFIED` | javac failed as expected matching key ['opt-c']: `Main.java:10: error: exception Derived has already been caught` |
| `it3100-q-ex16-012` | `supplementary` | `short_answer` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Cross-package probe from `other.pkg`: only `m.j` compiles (`0`); `m.i` (package-private) and `m.l` (`private`) fail javac. |
| `it3100-q-ex16-013` | `supplementary` | `short_answer` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Exact stdout matched acceptedAnswer `'27'`. |
| `it3100-q-ex16-014` | `supplementary` | `short_answer` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Exact stdout matched acceptedAnswer `'12\nTest'`. |
| `it3100-q-ex16-017` | `supplementary` | `written_code` | `WRITTEN_MODEL_SOLUTION` | `PROVISIONAL` → `VERIFIED` | Compiled 1 model solution Java unit(s) cleanly. |
| `it3100-q-ex16-022` | `supplementary` | `written_code` | `WRITTEN_MODEL_SOLUTION` | `PROVISIONAL` → `VERIFIED` | Compiled 1 model solution Java unit(s) cleanly. |
| `it3100-q-ex16-023` | `supplementary` | `written_code` | `WRITTEN_MODEL_SOLUTION` | `PROVISIONAL` → `VERIFIED` | Compiled 1 model solution Java unit(s) cleanly. |
| `it3100-q-ex16-024` | `supplementary` | `written_code` | `WRITTEN_MODEL_SOLUTION` | `PROVISIONAL` → `VERIFIED` | Compiled 1 model solution Java unit(s) cleanly. |
| `it3100-q-hk251d2-001` | `hust` | `single_choice` | `PREDICT_OUTPUT_CONFLICT` | `PROVISIONAL` → `CONFLICTING` | CONFLICT CONFIRMED: compiles & prints `122` identically on BOTH JDK 25 and `--release 17`, absent from options A–E; m042 key left blank `__` and option F inaccurately claims version-dependence. |
| `it3100-q-hk251d2-003` | `hust` | `single_choice` | `COMPILE_CHECK` | `PROVISIONAL` → `VERIFIED` | A.java compiles with 0 errors (`private int y, z = 0;` and parameterized ctor without default ctor are valid) -> opt-a. |
| `it3100-q-hk251d2-005` | `hust` | `single_choice` | `RUNTIME_EXCEPTION` | `PROVISIONAL` → `VERIFIED` | Compiles cleanly and throws `java.lang.NullPointerException` inside `Test.plus(int... arr)` -> opt-i. |
| `it3100-q-hk251d2-007` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiles & prints `0` via `plus(int... arr)` (confirmed by instrumented probe `varargs:0`) -> opt-d. |
| `it3100-q-hk251d2-009` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'2'` uniquely matches ['opt-c']. |
| `it3100-q-hk251d2-011` | `hust` | `single_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | `obj.x = 3` compiles & prints `3`; `obj = new A()` fails javac (`final parameter obj may not be assigned`) -> opt-f. |
| `it3100-q-hk251d2-016` | `hust` | `single_choice` | `MULTI_PROBE_CONFLICT` | `PROVISIONAL` → `CONFLICTING` | CONFLICT CONFIRMED: split `FileCorrupException.java` + `FileManager.java` compiles cleanly without `throws NullPointerException` (proving opt-d is FALSE, opt-b/c TRUE), contradicting m042 self-contradictory key `A \| D`. |
| `it3100-q-hk251d2-017` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'12'` uniquely matches ['opt-a']. |
| `it3100-q-hk251d2-019` | `hust` | `single_choice` | `COMPILE_ERROR` | `PROVISIONAL` → `VERIFIED` | javac failed as expected matching key ['opt-a']: `Main.java:10: error: print() in Child cannot override print() in Parent` |
| `it3100-q-hk251d2-021` | `hust` | `single_choice` | `COMPILE_ERROR` | `PROVISIONAL` → `VERIFIED` | javac fails with `illegal combination of modifiers: abstract and static` -> opt-b. |
| `it3100-q-hk251d2-023` | `hust` | `single_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Verified BOTH modes: default `java Main` (no `-ea`, as specified in stem) exits 0 (opt-a); `java -ea Main` throws `java.lang.AssertionError` at Line Y (`Square.getArea()==100`, opt-b). |
| `it3100-q-hk251d2-024` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'false'` uniquely matches ['opt-b']. |
| `it3100-q-hk251d2-025` | `hust` | `single_choice` | `MULTI_PROBE_CONFLICT` | `PROVISIONAL` → `CONFLICTING` | CONFLICT CONFIRMED: verbatim snippet fails javac (`private int soLuongMax {}` & unimplemented abstract methods); fixed hierarchy prints `OToKhach instanceof PhuongTien=true`, `instanceof DongCo=false` (HAS-A, not inheritance) -> opt-d is FALSE, contradicting m042 key opt-e. |
| `it3100-q-hk251d2-027` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'01'` uniquely matches ['opt-b']. |
| `it3100-q-hk251d2-028` | `hust` | `single_choice` | `COMPILE_ERROR` | `PROVISIONAL` → `VERIFIED` | javac failed as expected matching key ['opt-b']: `Main.java:3: error: final parameter value may not be assigned` |
| `it3100-q-hk251d2-029` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'A012 \| A012'` uniquely matches ['opt-d']. |
| `it3100-q-hk251d2-030` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'Yes'` uniquely matches ['opt-d']. |
| `it3100-q-hk251d2-036` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'B -> A'` uniquely matches ['opt-d']. |
| `it3100-q-hk251d2-038` | `hust` | `multiple_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | `interface A extends B, C` compiles with matching `void print()` (opt-b) and fails javac with mismatched return types `void` vs `int` (opt-d). |
| `it3100-q-hk251d2-040` | `hust` | `single_choice` | `COMPILE_ERROR` | `PROVISIONAL` → `VERIFIED` | javac failed as expected matching key ['opt-f']: `A.java:1: error: illegal combination of modifiers: abstract and final` |
| `it3100-q-hk251d6-003` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'Double array'` uniquely matches ['opt-d']. |
| `it3100-q-hk251d6-006` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'X'` uniquely matches ['opt-c']. |
| `it3100-q-hk251d6-007` | `hust` | `single_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Original fails javac on `::` syntax typo (not because of `static int...`, disproving opt-a); fixed `:` compiles & prints `0` -> opt-e (`Đáp án khác`). |
| `it3100-q-hk251d6-009` | `hust` | `single_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Original fails javac on `int.. arr` (`illegal '.'`), disproving opt-a's reason; fixing to `int... arr` also fails (`already defined` vs `int[]`) -> opt-e. |
| `it3100-q-hk251d6-014` | `hust` | `single_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | `D arr[] = new D[100];` compiles & runs (`100:null`) without requiring a 0-arg constructor on `D` -> opt-d. |
| `it3100-q-hk251d6-018` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'Ex10Finish'` uniquely matches ['opt-b']. |
| `it3100-q-hk251d6-021` | `hust` | `single_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | `L extends N implements I` & `R extends T implements I` compiles & returns `L,R` via `foo(int)` (opt-d); extending both `N` and `A` fails javac (disproves opt-a/b/c). |
| `it3100-q-hk251d6-023` | `hust` | `single_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Probed A->B->C across packages: protected/public/final still accessible in C (p2); private blocked in B; default accessible in C if same pkg (p1) and blocked only when C is in p2 -> opt-e. |
| `it3100-q-hk251d6-024` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'truefalsetrue'` uniquely matches ['opt-b']. |
| `it3100-q-hk251d6-025` | `hust` | `single_choice` | `COMPILE_ERROR` | `PROVISIONAL` → `VERIFIED` | javac fails with `variable obj not initialized in the default constructor` -> opt-a. |
| `it3100-q-hk251d6-026` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'false'` uniquely matches ['opt-b']. |
| `it3100-q-hk251d6-027` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'1'` uniquely matches ['opt-a']. |
| `it3100-q-hk251d6-028` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'55'` uniquely matches ['opt-a']. |
| `it3100-q-hk251d6-029` | `hust` | `single_choice` | `COMPILE_ERROR_CONFLICT` | `PROVISIONAL` → `CONFLICTING` | CONFLICT CONFIRMED: verbatim `(a == b) + (c == d)` FAILS javac on both JDK 25 & --release 17 (`bad operand types for binary operator '+': boolean, boolean`); only patched `(a == b) + "" + (c == d)` prints `falsetrue` (m043 key opt-a). |
| `it3100-q-hk251d6-030` | `hust` | `single_choice` | `COMPILE_ERROR` | `PROVISIONAL` → `VERIFIED` | javac failed as expected matching key ['opt-f']: `Program.java:4: error: ']' expected` |
| `it3100-q-hk251d6-034` | `hust` | `single_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | All 4 casts compile; e1 and m1 throw `ClassCastException` at runtime while e2 and m2 succeed -> opt-c. |
| `it3100-q-hk251d6-036` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | 5 `instanceof` lines output `true, false, false, true, false`; only opt-c (`p3 instanceof Person` is `false`) matches -> opt-c. |
| `it3100-q-hk251d6-038` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'52'` uniquely matches ['opt-c']. |
| `it3100-q-ck241-001` | `hust` | `single_choice` | `COMPILE_ERROR` | `PROVISIONAL` → `VERIFIED` | javac failed as expected matching key ['opt-c']: `Test.java:6: error: incompatible types: possible lossy conversion from int to byte` |
| `it3100-q-ck241-002` | `hust` | `single_choice` | `COMPILE_ERROR` | `PROVISIONAL` → `VERIFIED` | javac fails only in `Manager` (`weaker access privileges; was public`) -> opt-c. |
| `it3100-q-ck241-003` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `' 5 6 7'` uniquely matches ['opt-d']. |
| `it3100-q-ck241-004` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'580'` uniquely matches ['opt-c']. |
| `it3100-q-ck241-005` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'1.0'` uniquely matches ['opt-a']. |
| `it3100-q-ck241-008` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'50250500'` uniquely matches ['opt-d']. |
| `it3100-q-ck241-009` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'100'` uniquely matches ['opt-a']. |
| `it3100-q-ck241-010` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'false false false true '` uniquely matches ['opt-a']. |
| `it3100-q-ck241-011` | `hust` | `single_choice` | `CONCEPTUAL_WITH_ILLUSTRATION` | `PROVISIONAL` → `VERIFIED` | `A a = new A(); B b = new B(); a = b;` compiles & runs cleanly (implicit upcasting B -> A) -> opt-a. |
| `it3100-q-ck241-012` | `hust` | `single_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Independent overload probes returned ['int', 'int', 'char', 'COMPILE_ERROR', 'long'] -> opt-b. |
| `it3100-q-ck241-013` | `hust` | `multiple_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Both `(ArrayList<A>) list1` (Line 2) and `(ArrayList<C>) list1` (Line 3) fail javac with `incompatible types` -> opt-c, opt-d. |
| `it3100-q-ck241-014` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'AAA'` uniquely matches ['opt-c']. |
| `it3100-q-ck241-015` | `hust` | `single_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | All 6 Java array declarations compile & execute cleanly -> opt-g (`Tất cả khai báo đều đúng`). |
| `it3100-q-ck241-019` | `hust` | `single_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Runs cleanly: prints nothing with 0 args, prints `2` with 2 args -> opt-a. |
| `it3100-q-ck241-020` | `hust` | `single_choice` | `COMPILE_ERROR` | `PROVISIONAL` → `VERIFIED` | javac failed as expected matching key ['opt-d']: `Test.java:4: error: cannot inherit from final A` |
| `it3100-q-ck241-021` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'16 20 '` uniquely matches ['opt-b']. |
| `it3100-q-ck241-025` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'1'` uniquely matches ['opt-a']. |
| `it3100-q-ck241-026` | `hust` | `multiple_choice` | `COMPILE_ERROR` | `PROVISIONAL` → `VERIFIED` | javac reports exactly 2 errors at Dòng 10 (`Printable is abstract`) and Dòng 12 (`cannot find symbol: method stringify()`) -> opt-c, opt-e. |
| `it3100-q-ck241-027` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'AbABAb dEEE'` uniquely matches ['opt-b']. |
| `it3100-q-ck241-028` | `hust` | `single_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Probed all 4 classes independently: only `CSVWriter` (opt-b) fails javac (`overridden method does not throw Exception`). |
| `it3100-q-ck241-029` | `hust` | `single_choice` | `COMPILE_ERROR` | `PROVISIONAL` → `VERIFIED` | javac failed as expected matching key ['opt-b']: `Hello.java:4: error: class HelloWorld is public, should be declared in a file named HelloWorld.java` |
| `it3100-q-ck241-030` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'a=Infinity b=0.0 c=NaN'` uniquely matches ['opt-e']. |
| `it3100-q-ck241-031` | `hust` | `single_choice` | `COMPILE_ERROR` | `PROVISIONAL` → `VERIFIED` | With `class Employee {}` declared, javac fails on BOTH uninitialized local `e` and unreachable `catch (RuntimeException)` after `catch (Exception)` -> opt-d. |
| `it3100-q-ck241-032` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'E M P '` uniquely matches ['opt-d']. |
| `it3100-q-ck241-034` | `hust` | `single_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Compiles & runs cleanly; instrumented constructor count confirms exactly 2 Student instances created (`s3` is uninstantiated reference) -> opt-c. |
| `it3100-q-ck241-035` | `hust` | `multiple_choice` | `COMPILE_ERROR` | `PROVISIONAL` → `VERIFIED` | javac reports duplicate method signature errors at Line 5 and Line 13 -> opt-c, opt-g. |
| `it3100-q-ck241-037` | `hust` | `single_choice` | `COMPILE_ERROR` | `PROVISIONAL` → `VERIFIED` | javac reports compile error at Line 7 (`Person is not abstract and does not override abstract method print()`) -> opt-c. |
| `it3100-q-ck241-038` | `hust` | `single_choice` | `COMPILE_ERROR` | `PROVISIONAL` → `VERIFIED` | javac reports compile error at Line 8 (`new Person(15)` fails because `public void Person(int)` is a method, not a constructor) -> opt-c. |
| `it3100-q-ck242-001` | `hust` | `multiple_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | javac flags exactly 3 narrowing conversions (`long->int`, `double->float`, `short->byte`); adding explicit casts compiles & prints `10` -> opt-a, opt-c, opt-d. |
| `it3100-q-ck242-003` | `hust` | `single_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | `print1` allows `list.add(new Employee())`, `print2(? extends Employee)` rejects it, and `print2` accepts both `ArrayList<Employee>` and `ArrayList<Manager>` -> opt-c. |
| `it3100-q-ck242-006` | `hust` | `multiple_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | 5 String comparisons output ['false', 'true', 'false', 'true', 'true']; `true` at B, D, E -> opt-b, opt-d, opt-e. |
| `it3100-q-ck242-008` | `hust` | `multiple_choice` | `COMPILE_ERROR` | `PROVISIONAL` → `VERIFIED` | javac fails on `Person` (abstract method with body) and `Manager` (not abstract, missing print()) while `Employee` has no error -> opt-a, opt-c. |
| `it3100-q-ck242-012` | `hust` | `single_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Same-package `p1.Group` probe: only `p.a1` (`private`) fails javac; `p.a2/a3/a4` compile -> opt-a. |
| `it3100-q-ck242-013` | `hust` | `single_choice` | `COMPILE_ERROR_CONFLICT` | `PROVISIONAL` → `CONFLICTING` | CONFLICT CONFIRMED: verbatim `Employee.java` emits ONLY 1 javac error at Line 5 (both JDK 25 & --release 17, matching m030 highlight opt-b), while deleting Line 5 surfaces Line 2 uninitialized error (supporting semantic opt-c). |
| `it3100-q-ck242-020` | `hust` | `single_choice` | `COMPILE_ERROR` | `PROVISIONAL` → `VERIFIED` | javac failed as expected matching key ['opt-d']: `Main.java:6: error: cannot find symbol` |
| `it3100-q-ck221-001` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'Begin Catch Finally End '` uniquely matches ['opt-c']. |
| `it3100-q-ck221-002` | `hust` | `single_choice` | `COMPILE_ERROR` | `PROVISIONAL` → `VERIFIED` | javac failed as expected matching key ['opt-a']: `SnippetRunner.java:6: error: cannot assign a value to final variable z` |
| `it3100-q-ck221-006` | `hust` | `multiple_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Cross-package subclass `p2.Employee` direct access: `a1` (private) & `a2` (package-private) fail javac; `a3` (protected) & `a4` (public) compile -> opt-a, opt-b. |
| `it3100-q-ck221-008` | `hust` | `multiple_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | `check1` and `check3` fail javac (`unreported exception Exception`); `check2` (unchecked `RuntimeException`) compiles -> opt-a, opt-c. |
| `it3100-q-ck221-011` | `hust` | `single_choice` | `RUNTIME_EXCEPTION` | `PROVISIONAL` → `VERIFIED` | Compiled cleanly and threw expected runtime exception `java.lang.ArithmeticException` matching ['opt-e']. |
| `it3100-q-ck221-014` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'int char double long '` uniquely matches ['opt-a']. |
| `it3100-q-ck221-015` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'6 7 8 '` uniquely matches ['opt-b']. |
| `it3100-q-ck221-017` | `hust` | `multiple_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | All 4 lines compile cleanly (opt-h); lines 1–3 succeed (`lines1to3_ok`), line 4 throws `ClassCastException` (disproving opt-i) -> opt-a,c,d,g,h. |
| `it3100-q-ck221-018` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'secondfirst'` uniquely matches ['opt-b']. |
| `it3100-q-ck221-020` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'QQQQPPPPPPPPQQQQ'` uniquely matches ['opt-a']. |
| `it3100-q-ck221-021` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'NumberFormatException NullPointerException '` uniquely matches ['opt-c']. |
| `it3100-q-ck221-022` | `hust` | `single_choice` | `COMPILE_ERROR` | `PROVISIONAL` → `VERIFIED` | javac failed as expected matching key ['opt-c']: `Test.java:7: error: non-static method increase() cannot be referenced from a static context` |
| `it3100-q-ck221-023` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'ii = 1, ff = 1.0, cc = a, bb = false'` uniquely matches ['opt-b']. |
| `it3100-q-ck221-024` | `hust` | `multiple_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | `print1` (private) compiles; `print2` (incompatible return type) and `print3` (weaker access) fail javac -> opt-b, opt-c. |
| `it3100-q-ck221-028` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'0 null 16 Huy'` uniquely matches ['opt-b']. |
| `it3100-q-ck221-029` | `hust` | `multiple_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | JLS §6.6.2 cross-package `p.a3` (`protected` via superclass ref `Person p`): `p.a1`, `p.a2`, AND `p.a3` all fail javac; only `p.a4` compiles -> opt-a, opt-b, opt-c. |
| `it3100-q-ck221-030` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'CHECK68.34CHECK68.34'` uniquely matches ['opt-a']. |
| `it3100-q-ck221-031` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'Method B'` uniquely matches ['opt-b']. |
| `it3100-q-dm202-001` | `hust` | `multiple_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Probed A–D inside `Sub`: opt-a (missing return) and opt-d (incompatible return type void vs String) fail javac; opt-b & opt-c compile -> opt-a, opt-d. |
| `it3100-q-dm202-008` | `hust` | `multiple_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Probed constructor overloads: opt-a (`Student()`) and opt-c (`private Student(int, String)`) compile & construct cleanly; opt-b/d/e declare return types (methods, not constructors; b/d also fail missing return). |
| `it3100-q-dm202-009` | `hust` | `multiple_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | `new B()` compiles (0-arg default ctor, opt-c) and invokes `A()` via implicit `super()` printing `A_ctor` (opt-d); non-public `class B` gets package-private ctor (disproving opt-b). |
| `it3100-q-dm202-010` | `hust` | `multiple_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Probed all 5 methods in subclass B: only opt-a (valid override) and opt-c (valid overload) compile; opt-b/d/e fail javac. |
| `it3100-q-dm202-012` | `hust` | `single_choice` | `COMPILE_ERROR` | `PROVISIONAL` → `VERIFIED` | javac failed as expected matching key ['opt-c']: `com/dan/chisholm/D.java:12: error: m2() has private access in D` |
| `it3100-q-dm202-025` | `hust` | `multiple_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Probed A–E with `@Override` in `SubClass`: only opt-c (`float getVar()`) and opt-d (`public float getVar()`) are valid overrides; opt-a/b/e fail javac. |
| `it3100-q-dm202-029` | `hust` | `multiple_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | `new A()` compiles via compiler-generated default ctor in opt-a and opt-c (`void A()` is a method, not ctor), fails in opt-b, while opt-d declares explicit ctor -> opt-a, opt-c. |
| `it3100-q-dm202-031` | `hust` | `single_choice` | `COMPILE_ERROR` | `PROVISIONAL` → `VERIFIED` | javac failed as expected matching key ['opt-a']: `Unit.java:4: error: constructor TestSuper in class TestSuper cannot be applied to given types;` |
| `it3100-q-dm202-033` | `hust` | `multiple_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Verified on `--release 17` (Java 7–17 HUST standard): valid switch types = ['opt-b', 'opt-c', 'opt-d', 'opt-e'] (`char, byte, String, int`; `Long` & `double` fail). JEP 441 JDK 25 difference detected: `Long` compiles under JDK 25 (True). |
| `it3100-q-ot35-022` | `hust` | `single_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Probed all 4 lines independently: only Line 2 (`List<Object> = new ArrayList<String>()`, opt-a) fails javac. |
| `it3100-q-ot35-023` | `hust` | `single_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Probed all 4 operations on `List<? extends Number>`: only `list.add(10);` (opt-d) fails javac. |
| `it3100-q-ot35-024` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiles & prints `List\nList` (`List<String>` is more specific than `Collection<String>` for both `data` and `null`) -> opt-c. |
| `it3100-q-ot35-025` | `hust` | `single_choice` | `COMPILE_ERROR` | `PROVISIONAL` → `VERIFIED` | javac failed as expected matching key ['opt-b']: `Test.java:4: error: name clash: g(List<Integer>) and g(List<Number>) have the same erasure` |
| `it3100-q-ot35-028` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiles & prints 2 lines of `[A, B, C]` (shared List reference) -> opt-a. |
| `it3100-q-ot35-031` | `hust` | `multiple_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Probed classes D–H: D, E, F, G compile; H (`T extends A & C`, class after interface) fails javac -> opt-a,b,c,d. |
| `it3100-q-ot35-032` | `hust` | `single_choice` | `COMPILE_ERROR` | `PROVISIONAL` → `VERIFIED` | javac failed as expected matching key ['opt-d']: `Test.java:19: error: incompatible types: int cannot be converted to CAP#1` |
| `it3100-q-ot35-039` | `hust` | `single_choice` | `RUNTIME_EXCEPTION` | `PROVISIONAL` → `VERIFIED` | Compiled cleanly and threw expected runtime exception `java.lang.ArithmeticException` matching ['opt-e']. |
| `it3100-q-ot35-040` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'-1'` uniquely matches ['opt-b']. |
| `it3100-q-ot35-041` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'true false'` uniquely matches ['opt-b']. |
| `it3100-q-ot35-042` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'-126'` uniquely matches ['opt-e']. |
| `it3100-q-ot35-043` | `hust` | `multiple_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | 4 println statements output `A`, `66`, `114`, `A1` -> opt-a, opt-c, opt-e, opt-g. |
| `it3100-q-ot35-044` | `hust` | `single_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Bounded IEEE-754 probe proves `x += 0.1` skips exact `10.0` (`hit10=false`, output: '99:9.89999999999998\n100:9.99999999999998\n101:10.09999999999998\nhit10=false') -> opt-c. |
| `it3100-q-ot35-045` | `hust` | `single_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Probed all 7 primitive types for `c = a * ++b`: only `int, long, float, double` compile -> opt-b. |
| `it3100-q-ot35-046` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiled & executed cleanly; stdout `'2\n2.6666666666666665\n2.0\n2.6666666666666665'` uniquely matches ['opt-e']. |
| `it3100-q-ot35-047` | `hust` | `multiple_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Original fails javac on both JDK 25 & --release 17 (opt-a); removing `this(10)` compiles (opt-b); removing `super()` compiles (opt-d); missing `main` is NOT a compile error (disproves opt-e). |
| `it3100-q-ot35-048` | `hust` | `multiple_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | `Demo d = null; d.hello();` compiles & prints `Hello static` with NO NullPointerException (opt-c; static call via class name `Demo.hello()` is best practice, opt-b). |
| `it3100-q-ot35-049` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Compiles & prints `Counter: 2` twice -> opt-d. |
| `it3100-q-ot35-050` | `hust` | `multiple_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Original fails ONLY on Line 2 (`final parameter sb may not be assigned`, opt-e); removing Line 2 compiles & prints `StartAdded` proving Line 1 is valid (opt-a). |
| `it3100-q-ot35-052` | `hust` | `single_choice` | `COMPILE_ERROR` | `PROVISIONAL` → `VERIFIED` | javac failed as expected matching key ['opt-d']: `Main.java:6: error: incompatible types: Object cannot be converted to CharSequence` |
| `it3100-q-ot35-053` | `hust` | `single_choice` | `RUNTIME_EXCEPTION` | `PROVISIONAL` → `VERIFIED` | Compiled cleanly and threw expected runtime exception `java.lang.ArrayStoreException` matching ['opt-c']. |
| `it3100-q-ot35-054` | `hust` | `single_choice` | `RUNTIME_EXCEPTION` | `PROVISIONAL` → `VERIFIED` | Compiled cleanly and threw expected runtime exception `java.lang.ClassCastException` matching ['opt-d']. |
| `it3100-q-ot35-055` | `hust` | `multiple_choice` | `MULTI_PROBE` | `PROVISIONAL` → `VERIFIED` | Probed all 5 interface field declarations: only opt-b (`private`) and opt-e (uninitialized `int answer;`) fail javac. |
| `it3100-q-ot35-060` | `hust` | `single_choice` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | `Arrays.sort` on `Double[]{3.0, Double.NaN, 2.0}` prints `[2.0, 3.0, NaN]` (`NaN` placed at end) -> opt-b. |
| `it3100-q-sa-001` | `hust` | `short_answer` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Exact stdout matched acceptedAnswer `'26\n42\n42\n42\n42'`. |
| `it3100-q-sa-002` | `hust` | `short_answer` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Exact stdout matched acceptedAnswer `'str = This is a string literal.'`. |
| `it3100-q-sa-003` | `hust` | `short_answer` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Exact stdout matched acceptedAnswer `'false\nfalse\ntrue\nfalse\ntrue\ntrue'`. |
| `it3100-q-sa-006` | `hust` | `short_answer` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Exact stdout matched acceptedAnswer `'NaN'`. |
| `it3100-q-sa-007` | `hust` | `short_answer` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Exact stdout matched acceptedAnswer `'false false false'`. |
| `it3100-q-sa-008` | `hust` | `short_answer` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Exact stdout matched acceptedAnswer `'2147483647'`. |
| `it3100-q-sa-013` | `hust` | `short_answer` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Exact stdout matched acceptedAnswer `'5 6 0 6 5 7'`. |
| `it3100-q-sa-014` | `hust` | `short_answer` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Exact stdout matched acceptedAnswer `'i = 3, j = 2'`. |
| `it3100-q-sa-015` | `hust` | `short_answer` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Exact stdout matched acceptedAnswer `'1'`. |
| `it3100-q-sa-016` | `hust` | `short_answer` | `PREDICT_OUTPUT` | `PROVISIONAL` → `VERIFIED` | Exact stdout matched acceptedAnswer `'false'`. |
| `it3100-q-tl251-001` | `hust` | `written_code` | `WRITTEN_MODEL_SOLUTION` | `PROVISIONAL` → `VERIFIED` | Compiled 1 model solution Java unit(s) cleanly and executed `main` with exit code 0. |
| `it3100-q-tl242-002` | `hust` | `written_code` | `WRITTEN_MODEL_SOLUTION` | `PROVISIONAL` → `VERIFIED` | Compiled 1 model solution Java unit(s) cleanly and executed `main` with exit code 0. |
| `it3100-q-tl192-001` | `hust` | `written_code` | `WRITTEN_MODEL_SOLUTION` | `PROVISIONAL` → `VERIFIED` | Compiled 1 model solution Java unit(s) cleanly. |
| `it3100-q-tl202e-001` | `hust` | `written_code` | `WRITTEN_MODEL_SOLUTION` | `PROVISIONAL` → `VERIFIED` | Compiled 1 model solution Java unit(s) cleanly and executed `main` with exit code 0. |
| `it3100-q-tl202e-002` | `hust` | `written_code` | `WRITTEN_MODEL_SOLUTION` | `PROVISIONAL` → `VERIFIED` | Compiled 1 model solution Java unit(s) cleanly and executed `main` with exit code 0. |
| `it3100-q-tl-mh-001` | `hust` | `written_code` | `WRITTEN_MODEL_SOLUTION` | `PROVISIONAL` → `VERIFIED` | Compiled 1 model solution Java unit(s) cleanly and executed `main` with exit code 0. |
| `it3100-q-tl241-001` | `hust` | `written_code` | `WRITTEN_MODEL_SOLUTION` | `PROVISIONAL` → `VERIFIED` | Compiled 1 model solution Java unit(s) cleanly and executed `main` with exit code 0. |
| `it3100-q-tl232-001` | `hust` | `written_code` | `WRITTEN_MODEL_SOLUTION` | `PROVISIONAL` → `VERIFIED` | Compiled 1 model solution Java unit(s) cleanly and executed `main` with exit code 0. |
| `it3100-q-tl172-001` | `hust` | `written_code` | `WRITTEN_MODEL_SOLUTION` | `PROVISIONAL` → `VERIFIED` | Compiled 1 model solution Java unit(s) cleanly. |
| `it3100-q-gk-001` | `hust` | `written_code` | `WRITTEN_MODEL_SOLUTION` | `PROVISIONAL` → `VERIFIED` | Compiled 1 model solution Java unit(s) cleanly and executed `main` with exit code 0. |
| `it3100-q-tl162-001` | `hust` | `written_code` | `WRITTEN_MODEL_SOLUTION` | `PROVISIONAL` → `VERIFIED` | Compiled 1 model solution Java unit(s) cleanly and executed `main` with exit code 0. |
