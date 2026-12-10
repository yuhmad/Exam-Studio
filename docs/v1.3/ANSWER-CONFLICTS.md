# IT3100 OOP — Answer Conflicts Registry (`CONFLICTING`)

> **Nguyên tắc bất di bất dịch:** Tuyệt đối **KHÔNG** âm thầm ghi đè đáp án nguồn khi `javac`/thực thi mâu thuẫn với đáp án trong tài liệu gốc. Mọi câu hỏi mâu thuẫn đều giữ trạng thái `CONFLICTING`, xóa `correctOptionIds = []` (với câu trắc nghiệm Java mâu thuẫn) và lưu tối thiểu 2 phương án trong `answerProvenance.competingAnswers` để loại khỏi ngân hàng chấm điểm tự động chính thức.

- **Môi trường kiểm chứng cục bộ:** `javac 25.0.1` trên `macOS-26.0.1-arm64-arm-64bit` (không phải JDK thi chính thức HUST).
- **Tổng số câu `CONFLICTING` trong phạm vi đã kiểm tra:** **9** (trong đó **7** câu có bằng chứng biên dịch/thực thi Java trực tiếp).

## 1. Mâu thuẫn xác nhận bằng biên dịch / thực thi Java (`javac 25.0.1`)

### `it3100-q-ext-tdtu-009` (`supplementary` — `multiple_choice`)

- **Trạng thái:** `CONFLICTING` (loại khỏi auto-grade chính thức).
- **Đáp án nguồn gốc:** `['opt-a']` — Đáp án sinh viên trong tài liệu TDTU (it3100-mat-054, tr. 4, Câu 10)
  - *Lý do nguồn:* Tài liệu TDTU ghi Ans: A (thêm `int size` vào `Hotel.book()`), bỏ sót lời gọi `super.book();` trong `SuperHotel.book(int)`.
- **Đề xuất hiệu chỉnh theo `javac/java 25.0.1`:** `['opt-b', 'opt-c']`
  - *Bằng chứng thực thi:* Kiểm chứng javac 25.0.1: phương án A lỗi biên dịch (SuperHotel.java:15: error: method book in class Hotel cannot be applied to given types;); phương án B biên dịch và chạy sạch (stdout: `1`); phương án C biên dịch và chạy sạch (stdout: `2`).

```json
{
  "original": {
    "safe": true,
    "safetyViolations": [],
    "release": null,
    "compiled": false,
    "javacReturnCode": 1,
    "javacStderr": "SuperHotel.java:21: error: method book in class Hotel cannot be applied to given types;\n        hotel.book(2);\n             ^\n  required: no arguments\n  found:    int\n  reason: actual and formal argument lists differ in length\n1 error",
    "executed": false,
    "mainClass": null,
    "javaReturnCode": null,
    "stdout": "",
    "stderr": "",
    "timedOut": false,
    "exceptionClass": null
  },
  "opt-a": {
    "safe": true,
    "safetyViolations": [],
    "release": null,
    "compiled": false,
    "javacReturnCode": 1,
    "javacStderr": "SuperHotel.java:15: error: method book in class Hotel cannot be applied to given types;\n        super.book();\n             ^\n  required: int\n  found:    no arguments\n  reason: actual and formal argument lists differ in length\n1 error",
    "executed": false,
    "mainClass": null,
    "javaReturnCode": null,
    "stdout": "",
    "stderr": "",
    "timedOut": false,
    "exceptionClass": null
  },
  "opt-b": {
    "safe": true,
    "safetyViolations": [],
    "release": null,
    "compiled": true,
    "javacReturnCode": 0,
    "javacStderr": "",
    "executed": true,
    "mainClass": "SuperHotel",
    "javaReturnCode": 0,
    "stdout": "1",
    "stderr": "",
    "timedOut": false,
    "exceptionClass": null
  },
  "opt-c": {
    "safe": true,
    "safetyViolations": [],
    "release": null,
    "compiled": true,
    "javacReturnCode": 0,
    "javacStderr": "",
    "executed": true,
    "mainClass": "SuperHotel",
    "javaReturnCode": 0,
    "stdout": "2",
    "stderr": "",
    "timedOut": false,
    "exceptionClass": null
  }
}
```

### `it3100-q-ext-tdtu-014` (`supplementary` — `single_choice`)

- **Trạng thái:** `CONFLICTING` (loại khỏi auto-grade chính thức).
- **Đáp án nguồn gốc:** `['opt-c']` — Đáp án sinh viên trong tài liệu TDTU (it3100-mat-054, tr. 5, Câu 15)
  - *Lý do nguồn:* Tài liệu TDTU ghi nhầm `Ans: C` (`Long a`) và suy luận sai rằng phép nhân tràn `int` tự nâng thành `long`.
- **Đề xuất hiệu chỉnh theo `javac/java 25.0.1`:** `['opt-a']`
  - *Bằng chứng thực thi:* Kiểm chứng thực thi javac/java 25.0.1: biên dịch thành công (rc=0) và chạy in chính xác `int a` (opt-a). Theo JLS §15.17.1, `9 * 1000000000` là phép nhân `int * int` có kiểu tĩnh `int` (tràn 32-bit thành `410065408`), nên chọn overload `test(int a)`.

```json
{
  "safe": true,
  "safetyViolations": [],
  "release": null,
  "compiled": true,
  "javacReturnCode": 0,
  "javacStderr": "",
  "executed": true,
  "mainClass": "Main",
  "javaReturnCode": 0,
  "stdout": "int a\n",
  "stderr": "",
  "timedOut": false,
  "exceptionClass": null
}
```

### `it3100-q-hk251d2-001` (`hust` — `single_choice`)

- **Trạng thái:** `CONFLICTING` (loại khỏi auto-grade chính thức).
- **Đáp án nguồn gốc:** `['opt-f']` — Bảng đáp án gốc HUST m042 (p.1, Q1 để trống `__`, fallback opt-f)
  - *Lý do nguồn:* Bảng đáp án m042 bỏ trống Q1; phương án F ghi 'Đáp án tùy thuộc vào phiên bản Java (nếu không có tùy chọn này thì đề này sai)' do các phương án A–E không có `122`.
- **Đề xuất hiệu chỉnh theo `javac/java 25.0.1`:** `['opt-f']`
  - *Bằng chứng thực thi:* Kiểm chứng thực thi javac/java 25.0.1 và `--release 17`: chương trình in chính xác `122` (không đổi giữa Java 17 và Java 25 theo JLS §15.12.2). Đề gốc bị thiếu đáp án đúng `122` trong A–E nên không đạt chuẩn auto-grade.

```json
{
  "jdk25": {
    "safe": true,
    "safetyViolations": [],
    "release": null,
    "compiled": true,
    "javacReturnCode": 0,
    "javacStderr": "Main.java:9: warning: non-varargs call of varargs method with inexact argument type for last parameter;\n        print(arr);\n              ^\n  cast to Object for a varargs call\n  cast to Object[] for a non-varargs call and to suppress this warning\n1 warning",
    "executed": true,
    "mainClass": "Main",
    "javaReturnCode": 0,
    "stdout": "122",
    "stderr": "",
    "timedOut": false,
    "exceptionClass": null
  },
  "release17": {
    "safe": true,
    "safetyViolations": [],
    "release": 17,
    "compiled": true,
    "javacReturnCode": 0,
    "javacStderr": "Main.java:9: warning: non-varargs call of varargs method with inexact argument type for last parameter;\n        print(arr);\n              ^\n  cast to Object for a varargs call\n  cast to Object[] for a non-varargs call and to suppress this warning\n1 warning",
    "executed": true,
    "mainClass": "Main",
    "javaReturnCode": 0,
    "stdout": "122",
    "stderr": "",
    "timedOut": false,
    "exceptionClass": null
  }
}
```

### `it3100-q-hk251d2-016` (`hust` — `single_choice`)

- **Trạng thái:** `CONFLICTING` (loại khỏi auto-grade chính thức).
- **Đáp án nguồn gốc:** `['opt-a', 'opt-d']` — Bảng đáp án gốc HUST m042 (p.1, Q16 ghi `A | D`)
  - *Lý do nguồn:* Bảng đáp án gốc m042 ghi đồng thời `A` ('Không có phương án nào sai cả') và `D` — tự mâu thuẫn logic.
- **Đề xuất hiệu chỉnh theo `javac/java 25.0.1`:** `['opt-d']`
  - *Bằng chứng thực thi:* Kiểm chứng javac/java 25.0.1: `FileManager.readFile` biên dịch thành công (rc=0) không cần `throws NullPointerException`, đồng thời B và C đều biên dịch/chạy đúng -> duy nhất phương án D là phát biểu SAI.

```json
{
  "checkedCompileAndCatch": {
    "safe": true,
    "safetyViolations": [],
    "release": null,
    "compiled": true,
    "javacReturnCode": 0,
    "javacStderr": "",
    "executed": true,
    "mainClass": "Caller",
    "javaReturnCode": 0,
    "stdout": "caught\n",
    "stderr": "",
    "timedOut": false,
    "exceptionClass": null
  },
  "runtimeSubclassProbe": {
    "safe": true,
    "safetyViolations": [],
    "release": null,
    "compiled": true,
    "javacReturnCode": 0,
    "javacStderr": "",
    "executed": true,
    "mainClass": "Caller2",
    "javaReturnCode": 0,
    "stdout": "",
    "stderr": "",
    "timedOut": false,
    "exceptionClass": null
  }
}
```

### `it3100-q-hk251d2-025` (`hust` — `single_choice`)

- **Trạng thái:** `CONFLICTING` (loại khỏi auto-grade chính thức).
- **Đáp án nguồn gốc:** `['opt-e']` — Bảng đáp án gốc HUST m042 (p.1, Q25 ghi `E`)
  - *Lý do nguồn:* Bảng đáp án gốc m042 ghi E ('Tất cả các lựa chọn trên đều đúng') dù đề hỏi 'Lựa chọn nào KHÔNG đúng?' và D nhầm lẫn HAS-A (`DongCo dc`) thành kế thừa.
- **Đề xuất hiệu chỉnh theo `javac/java 25.0.1`:** `['opt-d']`
  - *Bằng chứng thực thi:* Kiểm chứng OOP & javac/java 25.0.1: `OToKhach` kế thừa `PhuongTien` (`instanceof` = `true`), chứa `DongCo` (`instanceof` = `false`, quan hệ HAS-A/Composition) nên D là phát biểu KHÔNG đúng. Ngoài ra mã gốc có lỗi biên dịch tại `soLuongMax {}` và thiếu override `di()/dungLai()`.

```json
{
  "originalCompile": {
    "safe": true,
    "safetyViolations": [],
    "release": null,
    "compiled": false,
    "javacReturnCode": 1,
    "javacStderr": "Unit.java:16: error: ';' expected\n    private int soLuongMax {}\n                          ^\n1 error",
    "executed": false,
    "mainClass": null,
    "javaReturnCode": null,
    "stdout": "",
    "stderr": "",
    "timedOut": false,
    "exceptionClass": null
  },
  "fixedInstanceofProbe": {
    "safe": true,
    "safetyViolations": [],
    "release": null,
    "compiled": true,
    "javacReturnCode": 0,
    "javacStderr": "",
    "executed": true,
    "mainClass": "Check",
    "javaReturnCode": 0,
    "stdout": "true,false\n",
    "stderr": "",
    "timedOut": false,
    "exceptionClass": null
  }
}
```

### `it3100-q-hk251d6-029` (`hust` — `single_choice`)

- **Trạng thái:** `CONFLICTING` (loại khỏi auto-grade chính thức).
- **Đáp án nguồn gốc:** `['opt-a']` — Bảng đáp án gốc HUST m043 (Q29 ghi `A: falsetrue`)
  - *Lý do nguồn:* Đề gốc m043 viết `System.out.print((a == b) + (c == d));` và chấm đáp án A (`falsetrue`) dựa trên Integer cache [-128, 127], bỏ sót toán tử nối chuỗi `""`.
- **Đề xuất hiệu chỉnh theo `javac/java 25.0.1`:** `['opt-a']`
  - *Bằng chứng thực thi:* Kiểm chứng javac 25.0.1 & `--release 17`: mã nguyên văn BỊ LỖI BIÊN DỊCH (`bad operand types for binary operator '+': boolean, boolean`). Bản đã vá `+ "" +` biên dịch và in đúng `falsetrue` (opt-a). Đánh dấu CONFLICTING để không auto-grade câu đề có lỗi cú pháp gốc.

```json
{
  "verbatimJdk25": {
    "safe": true,
    "safetyViolations": [],
    "release": null,
    "compiled": false,
    "javacReturnCode": 1,
    "javacStderr": "SnippetRunner.java:7: error: bad operand types for binary operator '+'\n        System.out.print((a == b) + (c == d)); // Lưu ý: boolean + boolean lỗi biên dịch nếu không có \"\"\n                                  ^\n  first type:  boolean\n  second type: boolean\n1 error",
    "executed": false,
    "mainClass": null,
    "javaReturnCode": null,
    "stdout": "",
    "stderr": "",
    "timedOut": false,
    "exceptionClass": null
  },
  "verbatimRelease17": {
    "safe": true,
    "safetyViolations": [],
    "release": 17,
    "compiled": false,
    "javacReturnCode": 1,
    "javacStderr": "SnippetRunner.java:7: error: bad operand types for binary operator '+'\n        System.out.print((a == b) + (c == d)); // Lưu ý: boolean + boolean lỗi biên dịch nếu không có \"\"\n                                  ^\n  first type:  boolean\n  second type: boolean\n1 error",
    "executed": false,
    "mainClass": null,
    "javaReturnCode": null,
    "stdout": "",
    "stderr": "",
    "timedOut": false,
    "exceptionClass": null
  },
  "patchedStringConcat": {
    "safe": true,
    "safetyViolations": [],
    "release": null,
    "compiled": true,
    "javacReturnCode": 0,
    "javacStderr": "",
    "executed": true,
    "mainClass": "SnippetRunner",
    "javaReturnCode": 0,
    "stdout": "falsetrue",
    "stderr": "",
    "timedOut": false,
    "exceptionClass": null
  }
}
```

### `it3100-q-ck242-013` (`hust` — `single_choice`)

- **Trạng thái:** `CONFLICTING` (loại khỏi auto-grade chính thức).
- **Đáp án nguồn gốc:** `['opt-b']` — Highlight m030 Câu 13 & chẩn đoán trực tiếp javac 25.0.1 / --release 17
  - *Lý do nguồn:* Tài liệu m030 Câu 13 tô vàng phương án 'Chỉ Dòng 5' (opt-b); biên dịch nguyên văn trên cả javac 25.0.1 và `--release 17` thực sự chỉ in 1 lỗi duy nhất tại `Employee.java:5: error: cannot assign a value to static final variable COMPANY`.
- **Đề xuất hiệu chỉnh theo `javac/java 25.0.1`:** `['opt-c']`
  - *Bằng chứng thực thi:* Phân tích 2 khuyết tật ngữ nghĩa (opt-c): sau khi loại bỏ lệnh gán sai ở Dòng 5, javac báo thêm lỗi `Employee.java:2: error: variable COMPANY might not have been initialized` vì hằng `static final` không được khởi tạo tại khai báo hoặc khối `static {}`.

```json
{
  "verbatimJdk25": {
    "safe": true,
    "safetyViolations": [],
    "release": null,
    "compiled": false,
    "javacReturnCode": 1,
    "javacStderr": "Employee.java:5: error: cannot assign a value to static final variable COMPANY\n        COMPANY = \"FPT\";                     // Dòng 5\n        ^\n1 error",
    "executed": false,
    "mainClass": null,
    "javaReturnCode": null,
    "stdout": "",
    "stderr": "",
    "timedOut": false,
    "exceptionClass": null
  },
  "verbatimRelease17": {
    "safe": true,
    "safetyViolations": [],
    "release": 17,
    "compiled": false,
    "javacReturnCode": 1,
    "javacStderr": "Employee.java:5: error: cannot assign a value to static final variable COMPANY\n        COMPANY = \"FPT\";                     // Dòng 5\n        ^\n1 error",
    "executed": false,
    "mainClass": null,
    "javaReturnCode": null,
    "stdout": "",
    "stderr": "",
    "timedOut": false,
    "exceptionClass": null
  },
  "withoutLine5": {
    "safe": true,
    "safetyViolations": [],
    "release": null,
    "compiled": false,
    "javacReturnCode": 1,
    "javacStderr": "Employee.java:2: error: variable COMPANY might not have been initialized\n    public static final String COMPANY;      // Dòng 2\n                               ^\n1 error",
    "executed": false,
    "mainClass": null,
    "javaReturnCode": null,
    "stdout": "",
    "stderr": "",
    "timedOut": false,
    "exceptionClass": null
  }
}
```

## 2. Mâu thuẫn lý thuyết / khái niệm khác đã có sẵn trong staging (Non-Java)

| ID câu hỏi | Tập | Loại | Phương án tranh chấp (`competingAnswers`) | Ghi chú |
| --- | --- | --- | --- | --- |
| `it3100-q-ext-ptit-061` | `supplementary` | `single_choice` | `['opt-b']` (Bảng đáp án tài liệu PTIT INT1332 (tr. 21)); `['opt-d']` (Đặc tả biểu đồ lớp UML 2.x & Slide IT3100 Ch.12) | Câu hỏi có mâu thuẫn giữa đáp án tài liệu PTIT (`B. Aggregation`) và chuẩn UML (`D. Dependency` là quan hệ yếu nhất). |
| `it3100-q-ext-tdtu-017` | `supplementary` | `single_choice` | `['opt-a']` (Đáp án tài liệu TDTU (tr. 7)); `['opt-c']` (Đặc tả ngôn ngữ Java & chuẩn SCJP/OCP (Head First / Kathy Sierra)) | Câu hỏi có điểm tranh luận: đáp án TDTU chọn A (Kế thừa lớp), trong khi theo đặc tả Java OOP hiện đại cả `extends` lẫn `implements` đều tạo quan hệ kiểu con IS-A (C). |
