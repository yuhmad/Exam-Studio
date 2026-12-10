# Subject Architecture Report — Exam Studio v1.3.0 (Extensible Multi-Subject & IT3100 OOP)

- **Phiên bản thiết kế:** `1.3.0-implemented` (Phase O0.2 Design + Phase O2 Core & Sync Implementation Complete)
- **Tác giả:** `architecture-engineer`
- **Mục tiêu:** Chuyển đổi Exam Studio từ mô hình cứng hóa 3 học phần (`it3190`, `it3180`, `it3120`) và câu hỏi thuần trắc nghiệm sang **Kiến trúc Học phần Hướng Cấu hình (Configuration-Driven Subject Architecture)**, mở rộng trơn tru cho **`IT3100 — Lập trình hướng đối tượng (Object-Oriented Programming)`** và các học phần tương lai mà **không phá vỡ** dữ liệu, pack v1.0.0, Dexie v2, D1 hoặc Cloud Sync v1.2.0.

---

## 1. Kiến trúc Registry Học phần Hướng Cấu hình (`shared/subjects.ts`)

### 1.1. Nguồn chân lý duy nhất (Single Source of Truth)

Thay vì lặp lại danh sách 3 môn ở `shared/sync-contract.ts`, `src/core/schemas/content.schema.ts`, `src/core/types/content.ts`, `src/app/routes.ts`, `src/storage/*`, và UI, v1.3.0 giới thiệu module thuần ESM không phụ thuộc DOM/Node: **`shared/subjects.ts`** (có thể import từ `shared/`, `worker/`, `src/` qua alias `@shared/subjects`, và đọc/đối chiếu trực tiếp từ Node scripts).

```ts
// shared/subjects.ts (Proposed Shared Contract — Phase O2)
export const SUBJECT_IDS = ['it3190', 'it3180', 'it3120', 'it3100'] as const;
export type SubjectId = (typeof SUBJECT_IDS)[number];

export const COURSE_CODES = ['IT3190', 'IT3180', 'IT3120', 'IT3100'] as const;
export type CourseCode = (typeof COURSE_CODES)[number];

export const QUESTION_TYPES = [
  'single_choice',
  'multiple_choice',
  'true_false',
  'short_answer',
  'written_code',
] as const;
export type QuestionType = (typeof QUESTION_TYPES)[number];

export interface SubjectCapabilities {
  readonly mathLatex: boolean;
  readonly umlDiagrams: boolean;
  readonly codeAnalysis: boolean;
  readonly codeLanguages: readonly string[];
  readonly hasShortAnswer: boolean;
  readonly hasWrittenSelfCheck: boolean;
}

export interface SubjectMockExamProfile {
  /** Luôn là true đối với cấu hình mô phỏng nội bộ; UI bắt buộc gắn nhãn rõ. */
  readonly isSimulatedConfig: boolean;
  readonly labelVi: string;
  readonly disclaimerVi: string;
  readonly defaultMcqCount: number;
  readonly mcqRange: { readonly min: number; readonly max: number };
  readonly defaultWrittenCount: number;
  readonly writtenRange: { readonly min: number; readonly max: number };
  readonly defaultDurationMinutes: number;
  readonly durationRange: { readonly min: number; readonly max: number };
}

export interface SubjectRegistryEntry {
  readonly subjectId: SubjectId;
  readonly courseCode: CourseCode;
  readonly nameVi: string;
  readonly nameEn: string;
  readonly shortName: string;
  readonly accentLabel: string;
  readonly defaultDailyMinutes: number;
  readonly supportedQuestionTypes: readonly QuestionType[];
  readonly capabilities: SubjectCapabilities;
  readonly mockExamProfile?: SubjectMockExamProfile;
}
```

### 1.2. Cấu hình 4 Học phần trong `SUBJECT_REGISTRY`

| `subjectId` | `courseCode` | `shortName` | Khả năng (`capabilities`) | Loại câu hỏi hỗ trợ | Accent Palette |
| --- | --- | --- | --- | --- | --- |
| `it3190` | `IT3190` | `ML & DM` | `mathLatex: true`, `umlDiagrams: false`, `codeAnalysis: false` | `single_choice`, `multiple_choice`, `true_false` | Analytical Indigo (`#2E4A7D` / `#6D96DE`) |
| `it3180` | `IT3180` | `CNPM` | `mathLatex: false`, `umlDiagrams: true`, `codeAnalysis: false` | `single_choice`, `multiple_choice`, `true_false` | Editorial Deep Teal (`#1F5E5B` / `#56BDB7`) |
| `it3120` | `IT3120` | `PTTKHT` | `mathLatex: false`, `umlDiagrams: true`, `codeAnalysis: false` | `single_choice`, `multiple_choice`, `true_false` | Muted Plum-Slate (`#643B69` / `#C08AC8`) |
| **`it3100`** | **`IT3100`** | **`OOP`** | `mathLatex: false`, `umlDiagrams: true`, `codeAnalysis: true` (`['java']`), `hasShortAnswer: true`, `hasWrittenSelfCheck: true` | `single_choice`, `multiple_choice`, `true_false`, `short_answer`, `written_code` | **Warm Terracotta** (`#8A4322` light / `#E09168` dark) |

### 1.3. Helper loại bỏ hoàn toàn Boilerplate theo Môn

```ts
export function isSubjectId(value: unknown): value is SubjectId {
  return typeof value === 'string' && (SUBJECT_IDS as readonly string[]).includes(value);
}

export function createSubjectRecord<T>(factory: (id: SubjectId) => T): Record<SubjectId, T> {
  const out = {} as Record<SubjectId, T>;
  for (const id of SUBJECT_IDS) {
    out[id] = factory(id);
  }
  return out;
}

export function createDefaultExamDates(): Record<SubjectId, string | null> {
  return createSubjectRecord(() => null);
}

export function createDefaultDailyMinutes(): Record<SubjectId, number> {
  return createSubjectRecord((id) => SUBJECT_REGISTRY[id].defaultDailyMinutes);
}

export function normalizeExamDates(
  raw: Partial<Record<string, string | null>> | undefined,
): Record<SubjectId, string | null> {
  return createSubjectRecord((id) => {
    const val = raw?.[id];
    return typeof val === 'string' ? val : null;
  });
}

export function normalizeDailyMinutes(
  raw: Partial<Record<string, number>> | undefined,
): Record<SubjectId, number> {
  return createSubjectRecord((id) => {
    const val = raw?.[id];
    return typeof val === 'number' && Number.isInteger(val) && val >= 10 && val <= 720
      ? val
      : SUBJECT_REGISTRY[id].defaultDailyMinutes;
  });
}
```

> **Lợi ích dài hạn:** Thêm môn học thứ 5 trong v1.4+ chỉ cần thêm 1 bản ghi vào `SUBJECT_REGISTRY`, 1 khối CSS token trong `src/styles/tokens.css`, và pack JSON tương ứng — không cần sửa 36 tệp ứng dụng như trước.

### 1.4. Hệ thống Token màu & Bố cục 4 Môn (WCAG AA/AAA)

- **Token màu cho `it3100` (`src/styles/tokens.css`):**
  - **Light (`#FFFEFB` / `#F5F4EF`):**
    - `--subject-it3100-accent: #8A4322` *(contrast `#FFFEFB` trên `#8A4322` = `6.78:1`, đạt AA Large/Normal & gần AAA)*
    - `--subject-it3100-dot: #8A4322`
    - `--subject-it3100-text: #6E3419` *(contrast trên `#F7ECE6` = `8.32:1`, đạt AAA)*
    - `--subject-it3100-tint: #F7ECE6`
    - `--subject-it3100-border: #DFB9A6`
  - **Dark (`#101211` / `#1A1E1C`):**
    - `--subject-it3100-accent: #A8552E`
    - `--subject-it3100-dot: #E09168`
    - `--subject-it3100-text: #F2B494` *(contrast trên `#2F1F18` = `8.15:1`, đạt AAA)*
    - `--subject-it3100-tint: #2F1F18`
    - `--subject-it3100-border: #8C4E30`
- **Tách biệt thị giác:** Hue cam đất/gốm (`~19°`) tách biệt rõ với Indigo (`218°`), Deep Teal (`177°`), Plum (`293°`), Oxford Slate (`197°`), đồng thời không trùng đỏ lỗi (`#8E1F19`) hay vàng cảnh báo (`#7B4C08`).
- **Lưới trang chủ (`src/features/overview/overview-v11.css`):** `.ov-subject-grid` chuyển từ `repeat(3, minmax(0, 1fr))` sang `repeat(2, minmax(0, 1fr))` trên desktop (`>= 768px`, `1fr` trên mobile) để 4 thẻ môn học xếp thành lưới 2×2 cân đối, giữ chiều cao đồng đều và không sinh thẻ lẻ hàng cuối.

---

## 2. Mở rộng Tương thích Ngược Schema Câu hỏi & Đáp án (`content.schema.ts`)

### 2.1. Chiến lược Versioning

- `CONTENT_SCHEMA_VERSIONS = ['1.0.0', '1.1.0'] as const`
- Toàn bộ 3 pack hiện hữu (`it3190`, `it3180`, `it3120`) **giữ nguyên `schemaVersion: "1.0.0"` và không thay đổi byte nào**.
- Pack mới `it3100` dùng `schemaVersion: "1.1.0"` (hoặc `"1.0.0"` nếu muốn đồng nhất, khuyến nghị `"1.1.0"` để báo hiệu rõ pack có thể chứa `short_answer`, `written_code`, `codeBlocks`, và `mockExamProfile`).

### 2.2. 5 Loại câu hỏi (`QuestionType`) & Hợp đồng Chấm điểm

| `questionType` | Cấu trúc đầu vào | Luật chấm điểm (`gradeQuestion`) | Chế độ chấm (`gradingMode`) | Ghi vào Sổ lỗi (`shouldRecordMistake`) |
| --- | --- | --- | --- | --- |
| `single_choice` | `options` (`>=2`), `correctOptionIds` (`len=1` khi `VERIFIED`/`PROVISIONAL`) | Khớp chính xác 1 option ID | `AUTO_OBJECTIVE` (nếu `VERIFIED`/`PROVISIONAL`), `UNGRADED` (nếu `CONFLICTING`/`UNVERIFIED`) | Chỉ khi `VERIFIED` sai |
| `multiple_choice` | `options` (`>=2`), `correctOptionIds` (`len>=1`) | **Tập hợp không phụ thuộc thứ tự (order-independent set), khớp chính xác mặc định** (`matched`, `missed`, `extra`, `isPartial` chỉ để chẩn đoán — không cộng điểm lẻ) | `AUTO_OBJECTIVE` / `UNGRADED` | Chỉ khi `VERIFIED` sai |
| `true_false` | `options` (`===2`), `correctOptionIds` (`len=1`) | Khớp chính xác 1 option ID | `AUTO_OBJECTIVE` / `UNGRADED` | Chỉ khi `VERIFIED` sai |
| **`short_answer`** | `options: []`, `correctOptionIds: []`, **`shortAnswerConfig`** (bắt buộc) | Chuẩn hóa theo chính sách từng câu (`ShortAnswerNormalizationPolicy`) rồi so khớp với `acceptedAnswers` | `AUTO_OBJECTIVE` (khi `VERIFIED`/`PROVISIONAL`), `UNGRADED` (khi `CONFLICTING`/`UNVERIFIED`) | Chỉ khi `VERIFIED` sai |
| **`written_code`** | `options: []`, `correctOptionIds: []`, **`writtenConfig`** (bắt buộc: `modelSolution`, `rubric >= 1`) | **KHÔNG bao giờ auto-grade điểm chính thức.** Luôn trả về `outcome: 'SELF_CHECK'`; hiển thị barem + lời giải mẫu để sinh viên tự đánh dấu rubric và tự chọn mức đạt (`pass` / `partial` / `fail`) | **`SELF_CHECK`** | Không tự động trừ điểm; cho phép đánh dấu ôn lại nếu tự chấm `fail`/`partial` (tùy chọn không làm bẩn tỉ lệ MCQ) |

### 2.3. Schema chi tiết cho `short_answer` (Java-Aware Normalization)

```ts
export const ShortAnswerNormalizationPolicySchema = z.enum([
  'EXACT',               // So khớp tuyệt đối từng ký tự (kể cả hoa/thường & khoảng trắng)
  'TRIM_ONLY',           // Chỉ cắt khoảng trắng đầu/cuối; giữ nguyên hoa/thường và khoảng trắng bên trong
  'JAVA_OUTPUT',         // Chuẩn hóa \r\n -> \n, bỏ trailing spaces mỗi dòng, giữ nguyên hoa/thường & cấu trúc dòng
  'JAVA_IDENTIFIER',     // Trim đầu/cuối, phân biệt hoa/thường tuyệt đối (ví dụ `String` != `string`, `ArrayList<Integer>`)
  'WHITESPACE_COLLAPSE', // Trim + gộp nhiều khoảng trắng liên tiếp thành 1 dấu cách; vẫn phân biệt hoa/thường theo `caseSensitive`
  'CASE_INSENSITIVE',    // Trim + gộp khoảng trắng + không phân biệt hoa/thường (chỉ dùng cho thuật ngữ lý thuyết, KHÔNG mặc định cho Java)
  'NUMERIC_TOLERANCE',   // So khớp số thực/nguyên với sai số `numericTolerance`
]);

export const ShortAnswerConfigSchema = z.object({
  acceptedAnswers: z.array(z.string().min(1)).max(50),
  normalizationPolicy: ShortAnswerNormalizationPolicySchema.default('JAVA_OUTPUT'),
  /** Mặc định true cho Java (String != string, null != NULL). */
  caseSensitive: z.boolean().default(true),
  /** Giữ khoảng trắng/xuống dòng bên trong chuỗi đầu ra Java. */
  preserveInternalWhitespace: z.boolean().default(true),
  /** Cắt khoảng trắng dư cuối mỗi dòng (mặc định true). */
  trimLineEnds: z.boolean().default(true),
  /** Chuẩn hóa CRLF -> LF (mặc định true). */
  normalizeLineEndings: z.boolean().default(true),
  numericTolerance: z.number().nonnegative().optional(),
  multiline: z.boolean().default(false),
  inputMode: z.enum(['java_output', 'java_code', 'text']).default('java_output'),
  placeholder: z.string().trim().min(1).max(200).optional(),
  gradingHintVi: z.string().trim().min(1).max(400).optional(),
});
```

**Chứng minh tính đúng đắn cho Java:**
- Đề hỏi output của đoạn mã có `System.out.println("A"); System.out.println("B");`: dùng `policy: 'JAVA_OUTPUT'`, `caseSensitive: true`, `multiline: true`. Nếu người dùng gõ `"A\nB "` → chuẩn hóa thành `"A\nB"` → khớp. Nếu gõ `"a\nb"` hoặc `"A B"` → **không khớp** (đúng ngữ nghĩa Java).
- Đề hỏi tên kiểu/từ khóa Java (`extends`, `implements`, `super`, `NullPointerException`): dùng `policy: 'JAVA_IDENTIFIER'`, `caseSensitive: true`. Gõ `"Super"` hoặc `"nullpointerexception"` → **không khớp**.

### 2.4. Schema chi tiết cho `written_code` (`SELF_CHECK` + Rubric + Model Solution)

```ts
export const WrittenRubricItemSchema = z.object({
  id: StableIdSchema,
  criterion: z.string().trim().min(1).max(400),
  detail: z.string().trim().min(1).max(800).optional(),
  pointsWeight: z.number().positive().max(100).optional(),
  required: z.boolean().default(true),
});

export const WrittenAnswerConfigSchema = z.object({
  responseFormat: z.enum(['java_code', 'explanation', 'uml_text', 'mixed']).default('java_code'),
  starterCode: z.string().optional(),
  modelSolution: z.string().trim().min(1),
  modelCodeBlock: CodeBlockSchema.optional(),
  rubric: z.array(WrittenRubricItemSchema).min(1).max(20),
  commonErrors: z.array(z.string().trim().min(1)).optional(),
  suggestedMinutes: z.number().int().min(1).max(60).optional(),
  placeholder: z.string().trim().min(1).max(200).optional(),
});
```

### 2.5. Khả năng Phân tích Mã Java (`Java Code Analysis` — Trực giao với `QuestionType`)

Một câu hỏi phân tích mã Java có thể ở **bất kỳ dạng nào**: chọn 1 đáp án (output là gì? lỗi biên dịch ở dòng nào?), chọn nhiều đáp án (những phương thức nào override hợp lệ?), điền đáp án ngắn (ghi chính xác stdout), hoặc tự luận (viết lại lớp cài đặt `Comparable`). Do đó, Java Code Analysis được thiết kế như **năng lực nội dung (content capability)** thay vì nhốt vào một `questionType` đơn lẻ:

1. **Mở rộng `CodeBlockSchema` (hoàn toàn additive):**
   ```ts
   export const CodeBlockSchema = z.object({
     language: z.string().trim().min(1).max(40).default('text'),
     code: z.string().min(1),
     caption: z.string().trim().min(1).max(300).optional(),
     filename: z.string().trim().min(1).max(120).optional(),
     highlightLines: z.array(z.number().int().min(1)).optional(),
     showLineNumbers: z.boolean().optional(),
   });
   ```
2. **Hỗ trợ đa tệp / đa lớp Java:** Thêm `codeBlocks: z.array(CodeBlockSchema).optional()` trên `QuestionSchema`, `SharedContextSchema`, và `LessonExampleSchema` (giữ nguyên `codeBlock?: CodeBlock` để 100% tương thích ngược).
3. **Thẻ năng lực câu hỏi:** Thêm trường tùy chọn trên `QuestionSchema`:
   ```ts
   export const QuestionCapabilitySchema = z.enum([
     'CODE_ANALYSIS',
     'JAVA_OUTPUT_TRACE',
     'COMPILE_ERROR_CHECK',
     'UML_READING',
     'OOP_DESIGN',
   ]);
   // capabilities?: QuestionCapability[]
   ```
4. **Trình hiển thị mã Java (`CodeBlockView`):** Tách component dùng chung từ `StructuredCodeBlock` trong `QuestionCard.tsx` sang `src/components/CodeBlockView.tsx`:
   - Tokenizer Java nhẹ (thuần TypeScript, 0 dependency ngoài, <150 dòng) tô màu keywords (`class`, `interface`, `extends`, `implements`, `abstract`, `final`, `static`, `super`, `this`, `try`, `catch`, `throws`, `new`, `override`), annotations (`@Override`), strings, comments, numbers, types (`String`, `Object`, `List`, `ArrayList`, `Exception`), sử dụng CSS token hỗ trợ cả Light & Dark.
   - Đánh số dòng rõ ràng (bắt buộc cho câu hỏi "dòng nào gây lỗi biên dịch?"), tô nổi `highlightLines`, nút sao chép mã, cuộn ngang `overflow-x: auto` (chống tràn mobile / REG-006), **không bao giờ** chạy KaTeX hoặc `sanitizeStudentText` lên nội dung bên trong `code`.

---

## 3. Tái sử dụng Hệ thống Xác minh (`VerificationStatus`) & Tích hợp `SELF_CHECK`

### 3.1. Nguyên tắc Tách bạch "Độ tin cậy nguồn" vs "Chế độ chấm điểm"

- **`VerificationStatus` (4 mức giữ nguyên 100%):**
  - `VERIFIED`: có đáp án chính thức / barem chính thức / biên dịch & chạy kiểm chứng Java độc lập khớp slide gốc.
  - `PROVISIONAL`: đáp án cộng đồng / sinh viên hoặc lời giải độc lập thiếu key chính thức.
  - `CONFLICTING`: nhiều nguồn mâu thuẫn; bắt buộc `competingAnswers.length >= 2`.
  - `UNVERIFIED`: chưa có đáp án xác nhận hoặc ảnh mờ/thiếu dữ kiện.
- **Chế độ chấm (`GradingMode`):**
  - `AUTO_OBJECTIVE`: áp dụng cho `single_choice`, `multiple_choice`, `true_false`, `short_answer` khi `verificationStatus` là `VERIFIED` (điểm chính thức) hoặc `PROVISIONAL` (điểm tham khảo tách riêng).
  - `SELF_CHECK`: áp dụng cho **mọi** câu `written_code` (bất kể barem là `VERIFIED` hay `PROVISIONAL`). Kết quả trả về `outcome: 'SELF_CHECK'`, `countsTowardOfficialScore: false`, `countsTowardProvisionalScore: false`, `shouldRecordMistake: false`.
  - `UNGRADED`: áp dụng cho câu `CONFLICTING` hoặc `UNVERIFIED` ở mọi dạng.

### 3.2. Cập nhật `QuestionGradeResult` & `ScorecardSummary` (`src/core/engine/grading.ts`)

```ts
export interface QuestionAnswerInput {
  readonly selectedOptionIds?: readonly string[];
  readonly textAnswer?: string;
  readonly selfCheckCheckedRubricIds?: readonly string[];
  readonly selfCheckRating?: 'pass' | 'partial' | 'fail';
}

// Overload tương thích ngược hoàn toàn:
export function gradeQuestion(
  question: Question,
  input: readonly string[] | QuestionAnswerInput,
): QuestionGradeResult;
```

- Mọi lời gọi cũ `gradeQuestion(q, selectedOptionIds)` tiếp tục chạy không cần sửa.
- `GradeOutcome` thêm `'SELF_CHECK'` (và `QuestionCheckVerdict` thêm `'self_check_pending' | 'self_checked_pass' | 'self_checked_partial' | 'self_checked_fail'`).
- `ScorecardSummary` thêm các trường additive (mặc định `0` cho 3 môn cũ):
  - `selfCheckTotal`, `selfCheckAnswered`, `selfCheckCompleted`, `selfCheckPass`, `selfCheckPartial`, `selfCheckFail`.
- `SimulatedTenPointScale` chỉ tính trên tập **câu trắc nghiệm/điền ngắn `VERIFIED`** (`verifiedTotal`) và hiển thị chú thích rõ nếu đề có kèm phần tự luận `SELF_CHECK` (*"Điểm quy đổi chỉ tính phần trắc nghiệm đã xác minh; phần tự luận/viết mã tự đối chiếu theo barem riêng"*).

---

## 4. Kiến trúc Đề Thi thử Mô phỏng IT3100 (`MockExamProfile`)

### 4.1. Cấu hình Mặc định & Dải Tùy chỉnh

Đính kèm trong `SUBJECT_REGISTRY.it3100.mockExamProfile` và `public/packs/it3100/manifest.json` (`mockExamProfile` tùy chọn):

- **Nhãn hiển thị bắt buộc:** `"Đề thi thử mô phỏng IT3100 (cấu hình tham khảo)"`
- **Cấu hình mặc định:** **`45` câu trắc nghiệm (`single_choice` / `multiple_choice` / `true_false` / `short_answer` đã `VERIFIED`) + `2` câu tự luận/viết mã (`written_code`)**, thời gian **`70` phút**.
- **Dải tùy chỉnh hợp lệ trong preset IT3100:**
  - Số câu trắc nghiệm: `40–45` câu (cho phép chọn tự do thêm trong chế độ Tùy chỉnh nâng cao).
  - Số câu tự luận/viết mã: `1–2` câu (hoặc `0` nếu người dùng muốn chỉ luyện trắc nghiệm).
  - Thời gian: `60–70` phút (mặc định `70`).
- **Tuyên bố minh bạch (`isSimulatedConfig: true`):** Luôn hiển thị thông báo rõ rằng đây là cấu hình mô phỏng dựa trên cấu trúc phổ biến của học phần IT3100, không phải khẳng định cố định cho mọi học kỳ; khi thiếu đủ câu `written_code` hoặc `VERIFIED`, `shortfallCount` báo rõ số câu thực có (không bao giờ bịa hoặc nhân bản câu trùng).

### 4.2. Phân tách Phần I & Phần II trong `MockExamRunnerPage`

- `questionOrder` giữ thứ tự tuyến tính: `[...mcqQuestionIds, ...writtenQuestionIds]` (tương thích hoàn toàn với mọi bảng điều hướng câu hỏi, đánh dấu phân vân, và đồng bộ).
- Trong giao diện làm bài & báo cáo kết quả:
  - Phân nhóm trực quan **Phần I — Trắc nghiệm & Phân tích mã (Chấm tự động)** và **Phần II — Tự luận / Viết mã Java (Tự đối chiếu barem sau khi nộp)**.
  - Nháp `textAnswers[qid]` tự động lưu tức thì vào `ExamAttemptRecord` (Dexie + outbox sync) để reload trang không mất dòng mã đang viết (tuân thủ Anti-Regression **Draft preservation**).
  - Sau khi nộp bài: phần MCQ được đóng băng điểm chính thức ngay lập tức; phần Tự luận cho phép mở barem + lời giải mẫu để tự tick rubric (`selfCheckRubrics`) mà không làm thay đổi điểm MCQ đã đóng băng.

---

## 5. Hợp đồng Lưu trữ & Tương thích Cloud Sync (`db.ts`, `backup.schema.ts`, `shared/sync-contract.ts`)

### 5.1. Mở rộng Dữ liệu Additive (Zero Destructive Migration)

| Bản ghi | Trường hiện hữu (giữ nguyên 100%) | Trường bổ sung tùy chọn (v1.3.0) | Tác động Dexie & D1 |
| --- | --- | --- | --- |
| `AppSettingsRecord` / `SyncedAppSettingsPayload` | `examDates`, `dailyMinutes`, `fieldClocks` | Thêm khóa `it3100` (mặc định `null` / `60` khi thiếu từ v1.2) | Zero Dexie version bump |
| `QuestionDraftRecord` / `SyncedQuestionDraftPayload` | `selectedOptionIds`, `scratchpad`, `lastVerdict`, ... | `textAnswer?: string` (`<= 32_000`), `selfCheckCheckedRubricIds?: string[]`, `selfCheckRating?: 'pass' \| 'partial' \| 'fail'` | Zero Dexie version bump |
| `QuestionProgressRecord` / `SyncedQuestionProgressPayload` | `attemptCount`, `correctCount`, `wrongCount`, `lastSelectedOptionIds`, ... | `lastTextAnswer?: string` (`<= 4_000`), `lastSelfCheckRating?: 'pass' \| 'partial' \| 'fail'` | Zero Dexie version bump |
| `PracticeAttemptRecord` / `SyncedPracticeAttemptPayload` | `selectedOptionIds`, `verdict`, `countsAsOfficialCorrect`, ... | `textAnswer?: string`, `selfCheckCheckedRubricIds?: string[]`, `selfCheckRating?: 'pass' \| 'partial' \| 'fail'` | Zero Dexie version bump |
| `ExamAttemptRecord` / `SyncedExamAttemptPayload` | `answers: Record<string, string[]>`, `snapshot` | `textAnswers?: Record<string, string>`, `selfCheckRubrics?: Record<string, { checkedIds: string[]; rating?: 'pass' \| 'partial' \| 'fail' }>` | Zero Dexie version bump; `MAX_SINGLE_RECORD_BYTES = 256 KiB` vẫn dư dả (2 bài viết mã ~4–8 KiB) |
| `ExamScoreSnapshot` | Các bộ đếm `verified*`, `provisional*`, `conflictingCount`, `unverifiedCount` | `selfCheckTotal?: number`, `selfCheckAnswered?: number`, `selfCheckCompleted?: number`, `selfCheckPass?: number` | Tương thích ngược 100% với snapshot v1.2 đã đóng băng |

### 5.2. Phối hợp Tương thích Client v1.2 ↔ v1.3

Các quy tắc chi tiết được thống nhất cùng `qa-integration-engineer` trong [`docs/v1.3/CLOUD-SYNC-COMPATIBILITY-REPORT.md`](./CLOUD-SYNC-COMPATIBILITY-REPORT.md):
1. **D1 DDL không đổi (`migrations/0001_init.sql`):** `sync_records.subject_id` là `TEXT` mở, `schema_version` là `INTEGER`.
2. **An toàn cho client cũ v1.2:**
   - Mọi bản ghi mới thuộc `subjectId === 'it3100'` hoặc dùng trường v1.3 (`textAnswer`, `selfCheck*`) ghi `schema_version = 2` (hoặc giữ `schema_version = 1` cho bản ghi 3 môn cũ không dùng trường mới).
   - Client v1.3 gửi header/query năng lực (ví dụ `clientProtocol=1.3` hoặc `supportedSubjects`) hoặc Worker đảm bảo bản ghi `app_settings` & `pull` không làm v1.2 crash/mất dữ liệu IT3100; đồng thời khi client v1.3 đọc bản ghi v1.2 thiếu `it3100` trong `examDates`/`dailyMinutes`, tự điền mặc định `null`/`60` mà không ghi đè mất field clock của các môn khác.
3. **Backup & Import (`src/storage/backup.ts`):**
   - Backup v1.2 (chỉ có 3 môn) nhập vào v1.3: `normalizeExamDates` / `normalizeDailyMinutes` tự điền `it3100: null` / `60`, giữ nguyên 100% dữ liệu 3 môn.
   - Backup v1.3 xuất theo phạm vi `single_subject` (`it3100`) cô lập tuyệt đối khỏi `it3190`/`it3180`/`it3120`.

---

## 6. Sơ đồ Kiến trúc Tổng thể v1.3.0

```mermaid
flowchart TD
    Registry["shared/subjects.ts (Single Source of Truth: 4 Subjects + Capabilities + MockProfile)"]
    SyncContract["shared/sync-contract.ts (Zod v4 Wire Contract + Additive v1.3 Fields)"]
    ContentSchema["src/core/schemas/content.schema.ts (5 QuestionTypes + CodeBlocks + SelfCheck)"]
    BackupSchema["src/core/schemas/backup.schema.ts (Normalized Subject Maps + Additive Draft/Exam)"]

    Registry --> SyncContract
    Registry --> ContentSchema
    Registry --> BackupSchema

    ContentSchema --> Grading["src/core/engine/grading.ts (Exact Set MC + Java ShortAnswer + SelfCheck)"]
    ContentSchema --> MockEngine["src/core/engine/mockExam.ts (Original + Custom + Simulated 45+2 IT3100)"]
    ContentSchema --> PackLoader["src/core/engine/packLoader.ts (Dynamic Shard Loader)"]

    SyncContract --> Worker["worker/sync.ts + D1 (Zero DDL Change)"]
    SyncContract --> SyncClient["src/storage/* (Dexie v2 Additive + Outbox + Merge)"]

    Grading --> UI["UI: QuestionCard + CodeBlockView + Practice + Mock + Knowledge + Home 2x2 Grid"]
    MockEngine --> UI
    PackLoader --> UI
    SyncClient --> UI
```

---

## 7. Trạng thái Triển khai Thực tế (Phase O2 Implementation & Verification)

Toàn bộ tầng kiến trúc cốt lõi v1.3.0 và lớp tương thích Cloud Sync v1.2 ↔ v1.3 đã được triển khai trên nhánh `feature/oop-expansion` mà không sửa đổi bất kỳ pack nào trong `public/packs/{it3190,it3180,it3120}/`:

### 7.1. Danh sách tệp tạo mới / cập nhật
- **Registry & Contracts:**
  - `shared/subjects.ts` *(MỚI)*: `SUBJECT_IDS`, `COURSE_CODES`, `QUESTION_TYPES`, `SUBJECT_REGISTRY` (4 học phần, token Warm Terracotta cho `it3100`, `capabilities`, `mockExamProfile` với `isSimulatedConfig: true`, mặc định `45 MCQ + 2 Tự luận / 70 phút`, dải `40–45 / 1–2 / 60–70`), `isSubjectId`, `createSubjectRecord`, `createDefaultExamDates`/`createDefaultDailyMinutes`, `normalizeExamDates`/`normalizeDailyMinutes`.
  - `shared/sync-contract.ts`: dùng chung `SUBJECT_IDS`/`QUESTION_TYPES`, thêm `SYNC_CAPABILITIES_HEADER = 'X-Exam-Studio-Sync-Caps'`, `SYNC_CAPABILITIES_V13_VALUE`, `CURRENT_SYNC_CAPABILITY_LEVEL = 2`, `MAX_TEXT_ANSWER_CHARS = 16_000`, `it3100` tùy chọn trên wire `app_settings`/`fieldClocks`, các trường additive `textAnswer`/`lastTextAnswer`/`textAnswers`/`selfCheckOutcome`/`selfCheckRubricIds`/`selfCheckCount`/`writtenAnsweredCount`, và helper `parseSyncClientCapabilities`, `projectAppSettingsForLegacyV12`, `preserveNonLegacyAppSettingsFields`.
- **Worker Compatibility Layer:**
  - `worker/sync.ts`: lọc bản ghi ngoài 3 môn v1.2 và chiếu `app_settings` xuống 3 môn cho client v1.2 không gửi header capability trong khi vẫn đẩy `nextCursor` theo dòng cuối đã quét; tự bảo toàn khóa/clock `it3100` hiện có trên D1 khi client v1.2 đẩy `app_settings` thiếu `it3100`; giữ nguyên `is_immutable = 1` cho `exam_attempt` đã nộp.
  - `worker/account.ts`: chiếu tương thích cho SPA v1.2 JSON fetch trong khi giữ xuất đầy đủ 4 môn cho client v1.3 và tải tệp trực tiếp.
- **Content Schemas, Types & Core Engines:**
  - `src/core/schemas/content.schema.ts` & `src/core/types/content.ts` & `src/core/types/index.ts`: hỗ trợ `schemaVersion: '1.0.0' | '1.1.0'`, `short_answer` (`ShortAnswerConfigSchema` với `JAVA_OUTPUT`/`JAVA_IDENTIFIER`/`EXACT`/`TRIM_ONLY`/`WHITESPACE_COLLAPSE`/`CASE_INSENSITIVE`/`NUMERIC`/`NUMERIC_TOLERANCE`, `caseSensitive: true` mặc định), `written_code` (`WrittenAnswerConfigSchema` gồm `modelSolution` + `rubric[]`), `CodeBlock` mở rộng (`filename`/`highlightLines`/`showLineNumbers`), `codeBlocks[]`, `capabilities[]` (`CODE_ANALYSIS` / `java_code_analysis`, v.v.), `mockExamProfile`.
  - `src/core/engine/grading.ts`, `src/core/engine/mockExam.ts`, `src/core/engine/filters.ts`, `src/core/engine/index.ts`: chấm tập hợp `multiple_choice` không phụ thuộc thứ tự (khớp chính xác mặc định), `normalizeShortAnswer`/`matchesShortAnswer`, tách tuyệt đối `written_code` (`SELF_CHECK`) khỏi điểm chính thức MCQ & Sổ lỗi, `buildSimulatedMockExam` cho IT3100 từ chối điền câu `UNVERIFIED`/`CONFLICTING` khi thiếu ngân hàng.
- **Storage, Backup & Sync Client:**
  - `src/storage/db.ts`, `src/storage/backup.ts`, `src/core/schemas/backup.schema.ts`, `src/storage/migration.ts`, `src/storage/outboxMiddleware.ts`, `src/storage/syncMerge.ts`, `src/storage/syncApi.ts`, `src/storage/syncEngine.ts`, `src/storage/syncTypes.ts`: giữ nguyên Dexie `DB_SCHEMA_VERSION = 2`, nâng `BACKUP_SCHEMA_VERSION` `1 → 2` với `upgradeV1ToV2()`, suy xuất `isSubjectId` từ `SUBJECT_IDS`, gửi header `X-Exam-Studio-Sync-Caps` + chạy 1 lần additive bootstrap theo `_syncMeta.syncedCapabilityLevel`, lazy hydration cho `getAppSettings()`, mở rộng `computeDraftDivergence` & `mergeExamAttempt` cho `textAnswer`/`textAnswers`, thêm `savePostExamSelfCheck` lưu tự chấm sau thi qua `questionProgress`/`questionDrafts`/`practiceAttempts` mà không sửa `exam_attempt` đã đóng băng.
- **Routing, Text Hygiene & Minimal Compile-Fixes:**
  - `src/app/routes.ts`, `src/app/useSubjectPack.ts`, `src/core/utils/studentText.ts`, `src/app/AccountSyncContext.tsx`, `src/features/practice/QuestionCard.tsx`, `src/features/practice/PracticePage.tsx`, `src/pages/HomePage.tsx`, `src/pages/SettingsPage.tsx`.
- **Content & Packaging Scripts:**
  - `scripts/validate-content.mjs`, `scripts/audit_content_quality.mjs`, `scripts/stage-static-materials.mjs`, `scripts/check-dist-hygiene.mjs`.
- **Unit Tests:**
  - `tests/unit/v13-oop-architecture.test.ts` *(MỚI, 5 test cases)* và cập nhật `tests/unit/storage.test.ts:207` cho `examDates.it3100: null`.

### 7.2. Kết quả kiểm chứng sau khi hoàn tất
- `npm run typecheck`: **PASS** (`0` errors trên cả `tsconfig.json` và `tsconfig.worker.json`).
- `npm run lint`: **PASS** (`0` errors, `4` warnings sẵn có).
- `npm run test`: **PASS** (`16/16` files, **`212/212`** tests passed trong `7.99s`).
- `npm run validate:content`: **PASS** (`0` errors, `0` warnings, `0` broken source links, `0` exam contaminations).
- `node scripts/audit_content_quality.mjs`: **PASS** (`ERROR=0`, `KaTeX=5539`, `Figures=500`).
- `node scripts/compare-baseline-manifest.mjs`: **PASS** (`packFiles=27/27`, `stableIdsChecked=2186`, `verifiedAnswersChecked=1507`, `failures=0`).
