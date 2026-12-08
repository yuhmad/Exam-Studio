# Exam Studio v1.0.0 — Content Pack Schema & Authoring Guide

Hướng dẫn chuẩn hóa dữ liệu dành cho các worker biên soạn nội dung Wave 3 (`ml-content` / `it3190`, `se-content` / `it3180`, `sad-content` / `it3120`) và script kiểm định `scripts/validate-content.mjs`.

- **Source of Truth (Zod v3):** `src/core/schemas/content.schema.ts`
- **Exported TypeScript Types:** `src/core/types/content.ts`
- **Schema Version:** `1.0.0` (`CONTENT_SCHEMA_VERSION`)
- **Smoke Fixture:** `src/data/fixtures/smoke-pack.ts`

---

## 1. Quy tắc ID bất biến (Stable ID Rules)

Mọi ID **bắt buộc** khớp regex `^[a-z0-9][a-z0-9-]*$` (chữ thường ASCII, chữ số, dấu `-`, dài 2–120 ký tự), được sinh tất định và **tuyệt đối không đánh số lại** sau khi phát hành:

| Entity | Format chuẩn | Ví dụ hợp lệ |
| :--- | :--- | :--- |
| Subject | `it3190` \| `it3180` \| `it3120` | `it3190` |
| Source Material | `<subjectId>-mat-<3-digit>` | `it3190-mat-001` |
| Chapter | `<subjectId>-ch-<2-digit>` | `it3180-ch-03` |
| Topic | `<subjectId>-tp-<slug>` | `it3120-tp-use-case` |
| Lesson | `<subjectId>-les-<2-digit>-<slug>` | `it3190-les-04-svm` |
| Shared Context | `<subjectId>-ctx-<slug>` | `it3120-ctx-library-case` |
| Original Exam | `<subjectId>-exam-<term>-<slug>` | `it3120-exam-20211-final` |
| Question | `<subjectId>-q-<sourceShort>-<seq>` | `it3180-q-lms242-014` |
| Option | `opt-a` \| `opt-b` \| ... (hoặc `opt-true`/`opt-false`) | `opt-a` |
| Figure / Diagram | `<subjectId>-fig-<matShort>-p<page>-<seq>` | `it3120-fig-m04-p12-01` |
| Cheat Sheet | `<subjectId>-cs-<slug>` | `it3190-cs-final` |
| Flashcard | `<subjectId>-fc-<ch>-<seq>` | `it3190-fc-02-007` |

> **Lưu ý mở rộng:** `SubjectIdSchema` hiện khóa ở 3 môn (`it3190`, `it3180`, `it3120`) theo phạm vi cứng v1.0.0. Khi mở rộng ở v1.1+, chỉ cần thêm mã môn mới vào `SUBJECT_IDS` & `SUBJECT_REGISTRY`.

---

## 2. Cấu trúc phân mảnh JSON theo môn (Split Pack Shards)

Mỗi môn học được chia thành 9 tệp JSON độc lập để nạp lười (lazy-load) đúng môn đang học:

```text
public/packs/<subjectId>/
  ├── manifest.json     # SubjectManifestSchema (counts + shard paths + defaultMockBlueprint)
  ├── chapters.json     # ChapterSchema[] (mỗi chapter chứa topics: TopicSchema[])
  ├── lessons.json      # LessonSchema[]
  ├── questions.json    # QuestionSchema[]
  ├── exams.json        # OriginalExamSchema[]
  ├── cheatsheets.json  # CheatSheetSchema[]
  ├── flashcards.json   # FlashcardSchema[]
  ├── materials.json    # MaterialRecordSchema[]
  └── contexts.json     # SharedContextSchema[]
```

---

## 3. Quy tắc cứng & Cấm kỵ (Hard Invariants)

1. **CẤM trộn `GENERATED_PRACTICE` vào `OriginalExam.questionOrder`!**
   - `OriginalExam` chỉ được chứa câu hỏi trích từ đề/quiz gốc (`ORIGINAL_FINAL_EXAM`, `ORIGINAL_QUIZ`, `ORIGINAL_OTHER_SOURCE`, hoặc `ADAPTED_SOURCE` đã ghi chú). `validateSubjectPackIntegrity()` sẽ báo lỗi `GENERATED_IN_ORIGINAL_EXAM` và fail build nếu vi phạm.
2. **CẤM bịa trạng thái `VERIFIED`!**
   - `VERIFIED`: phải có `correctOptionIds.length >= 1` (đúng `1` với `single_choice`/`true_false`) và `answerProvenance.basis` **không** được là `NO_KEY_AVAILABLE` hoặc `CONFLICTING_SOURCES`.
   - `PROVISIONAL`: có `correctOptionIds` tạm tính (được hiển thị tách riêng khỏi điểm chính thức).
   - `CONFLICTING`: **bắt buộc** có `answerProvenance.competingAnswers.length >= 2`, mọi `optionId` đều tồn tại trong `options`. Không auto-grade.
   - `UNVERIFIED`: `correctOptionIds` được phép là `[]`. Không auto-grade.
3. **Provenance bắt buộc:** Mọi câu hỏi có `sourceType !== 'GENERATED_PRACTICE'` phải có ít nhất 1 `sourceRefs` (`materialId` tồn tại trong `materials.json`, `pdfPage` nguyên dương 1-based nếu là PDF).
4. **Chống lỗi xáo trộn phương án (Anti-Shuffle Bug, `REG-016`):**
   - Trong `explanation` và `hints`, **KHÔNG** viết cứng *"Chọn đáp án B"* hoặc `opt-b` khi có thể trộn thứ tự; hãy gọi theo nội dung/giá trị phương án.
   - Nếu câu hỏi có phương án phụ thuộc vị trí (*"Tất cả các đáp án trên"*, *"Cả A và B đều đúng"*), hoặc là `true_false`, hãy đặt `"disableOptionShuffle": true`.
5. **Chống lộ đáp án sớm (Anti-Spoiler, `REG-015`):**
   - `hints` sắp xếp tăng dần `level: 1 -> 2 -> 3` không trùng cấp. **Hint cấp 1 tuyệt đối không tiết lộ trực tiếp đáp án.**
   - Không đưa đáp án vào `sourceRefs[].quote` hiển thị trước khi nộp bài.
6. **Chống lỗi escape LaTeX trong JSON (`REG-017`):**
   - Luôn nhân đôi dấu gạch chéo ngược trong JSON (`"\\frac{1}{2}"`, `"\\times"`, `"\\beta"`), không để lọt ký tự điều khiển ASCII (`\f`, `\t`, `\b`).
   - Inline math dùng `$...$`; block math dùng `$$...$$`.
7. **Khử trùng câu hỏi đa học kỳ:**
   - Nếu cùng một câu xuất hiện ở nhiều kỳ thi/quiz, chỉ lưu **1 câu hỏi canonical** trong `questions.json` và liệt kê đủ tất cả các lần xuất hiện trong `originalExamRefs[]`.
8. **Version hợp đồng đáp án (`answerContractVersion`, `REG-013`):**
   - Khởi đầu bằng `1`. Chỉ tăng lên `2, 3...` nếu thay đổi cấu trúc/ý nghĩa phương án (để client tự lưu trữ đáp án nháp cũ vào `legacyAnswers` thay vì chấm sai).

---

## 4. Tra cứu nhanh các Enum cốt lõi

- **`questionType`:** `single_choice` | `multiple_choice` | `true_false` *(bắt buộc đúng 2 options)*
- **`sourceType` (Question):** `ORIGINAL_FINAL_EXAM` | `ORIGINAL_QUIZ` | `ORIGINAL_OTHER_SOURCE` | `ADAPTED_SOURCE` | `GENERATED_PRACTICE`
- **`verificationStatus`:** `VERIFIED` | `PROVISIONAL` | `CONFLICTING` | `UNVERIFIED`
- **`answerProvenance.basis`:** `OFFICIAL_KEY` | `LECTURER_SLIDE_PROOF` | `TEXTBOOK_OR_MATH_PROOF` | `EMBEDDED_LMS_KEY` | `COMMUNITY_OR_STUDENT_KEY` | `INDEPENDENT_SOLVE` | `CONFLICTING_SOURCES` | `NO_KEY_AVAILABLE`
- **`difficulty`:** `FOUNDATION` | `STANDARD` | `ADVANCED` | `UNCLASSIFIED`
- **`evidenceType`:** `EXAM_PAPER` | `ANSWER_KEY` | `SLIDE` | `QUIZ` | `SUMMARY` | `DIAGRAM` | `COMPUTATION`
- **`publicationStatus` (Material):** `APPROVED_PUBLIC` | `APPROVED_OPEN_LICENSE` | `PENDING_OWNER_REVIEW` | `HOLD_PRIVACY` | `REDACTION_REQUIRED` | `DUPLICATE_ALIAS` | `LOCAL_ONLY`
  - *Ánh xạ từ `PROJECT_CONTRACT.md` §6.3:* `APPROVED_OWNER_CONFIRMED` → `APPROVED_PUBLIC`; `HOLD_COPYRIGHT` → `PENDING_OWNER_REVIEW` (hoặc `LOCAL_ONLY` nếu chỉ giữ cục bộ).
- **`textLayerStatus`:** `FULL_TEXT` | `PARTIAL_TEXT` | `SCANNED_IMAGE_ONLY` | `NON_PDF`
- **`hasAnswers`:** `NONE` | `OFFICIAL` | `EMBEDDED_IN_QUIZ` | `COMMUNITY_OR_STUDENT` | `UNKNOWN`
- **`piiStatus`:** `CLEAN` | `NEEDS_MANUAL_REVIEW` | `REDACTION_REQUIRED`

---

## 5. Tóm tắt trường theo Entity

### 5.1 `Question` (`questions.json`)
- **Định danh & phân loại:** `id`, `subjectId`, `chapterId`, `topicId`, `questionType`, `difficulty`, `sourceType`, `tags[]`, `contentVersion`, `answerContractVersion`.
- **Nội dung:** `stem` (Markdown + KaTeX), `sharedContextId?`, `options[{ id, label, text, figureId? }]` (`>= 2`), `correctOptionIds[]`, `disableOptionShuffle?`, `figureRefs[]`, `tableData?`, `codeBlock?`.
- **Xác minh:** `verificationStatus`, `answerProvenance{ basis, primarySource?, verifiedBy?, verifiedAt?, verificationNotes, scriptVerified?, competingAnswers? }`.
- **Hỗ trợ học:** `explanation{ summary, correctReasoning, calculationSteps?, commonPitfalls?, keyTakeaway? }`, `optionExplanations{ [optionId]: string }`, `hints[{ level, title, content }]`, `relatedLessonIds[]`.
- **Nguồn gốc:** `sourceRefs[]`, `originalExamRefs[{ examId, questionNumber, section? }]`.

### 5.2 `Lesson` (`lessons.json`)
`id`, `subjectId`, `chapterId`, `topicId`, `order`, `title`, `summary`, `examPriority?`, `objectives[]`, `foundations[]`, `definitions[{ term, definition, symbol?, note? }]`, `keyPoints[]`, `formulas[{ name, latex, variables[{ symbol, meaning, unit? }], conditions?, note? }]`, `examples[{ title, context, analysis, takeaway? }]`, `workedCalculations[{ title, problem, steps[], result, note? }]`, `comparisonTables[{ title, headers[], rows[][], note? }]`, `diagrams[]`, `commonMistakes[]`, `mcqTraps[]`, `selfCheckQuestionIds[]`, `sourceRefs[]`, `practiceTopicFilter{ chapterId?, topicId?, tags? }`, `estimatedMinutes`, `contentVersion`.

### 5.3 `OriginalExam` (`exams.json`)
`id`, `subjectId`, `title`, `semester`, `academicYear?`, `examCode?`, `completeness` (`COMPLETE`|`PARTIAL`|`EXCERPT`), `expectedQuestionCount?`, `actualQuestionCount` *(phải bằng `questionOrder.length`)*, `answerKeyStatus` (`COMPLETE_OFFICIAL`|`PARTIAL_KEY`|`COMMUNITY_KEY`|`NO_KEY`|`MIXED`), `durationMinutes?`, `durationIsEstimated?`, `gradingNote`, `sourceMaterialId`, `pdfPageStart?`, `pdfPageEnd?`, `questionOrder[]` *(unique, KHÔNG chứa `GENERATED_PRACTICE`)*, `missingQuestionNotes?`, `sourceType` (`ORIGINAL_FINAL_EXAM`|`SAMPLE_EXAM`|`ORIGINAL_QUIZ`).

### 5.4 `CheatSheet` (`cheatsheets.json`) & `Flashcard` (`flashcards.json`)
- **CheatSheet:** `id`, `subjectId`, `chapterId?`, `title`, `subtitle?`, `printColumnsDefault` (`1`|`2`), `estimatedPrintPages?`, `groups[{ id, topicId?, title, order, entries[{ id, kind, title, body, latex?, tableData?, codeBlock?, figureRef?, sourceRef?, tags?, highYield? }] }]`.
- **Flashcard:** `id`, `subjectId`, `chapterId`, `topicId`, `kind` (`FORMULA`|`CONCEPT`|`TERM`|`CONFUSABLE`|`DIAGRAM`), `front`, `back`, `hint?`, `figureRef?`, `sourceRef?`, `tags?`, `difficulty?`.

---

## 6. Ví dụ JSON hợp lệ

### Ví dụ A — Câu `VERIFIED` có công thức KaTeX (`single_choice`)
```json
{
  "id": "it3190-q-ck231-001",
  "subjectId": "it3190",
  "chapterId": "it3190-ch-02",
  "topicId": "it3190-tp-decision-tree",
  "questionType": "single_choice",
  "stem": "Một tập dữ liệu nhị phân có $p_+ = 0.5$ và $p_- = 0.5$. Giá trị Entropy $H(S) = -\\sum p_i \\log_2 p_i$ bằng bao nhiêu?",
  "options": [
    { "id": "opt-a", "label": "A", "text": "$0$" },
    { "id": "opt-b", "label": "B", "text": "$0.5$" },
    { "id": "opt-c", "label": "C", "text": "$1$" },
    { "id": "opt-d", "label": "D", "text": "$2$" }
  ],
  "correctOptionIds": ["opt-c"],
  "verificationStatus": "VERIFIED",
  "answerProvenance": {
    "basis": "TEXTBOOK_OR_MATH_PROOF",
    "verifiedBy": "ml-content",
    "verifiedAt": "2026-12-08",
    "verificationNotes": "Tính trực tiếp bằng công thức Shannon Entropy trong slide Decision Trees; khớp Python script.",
    "scriptVerified": true
  },
  "explanation": {
    "summary": "Tập cân bằng 50/50 có độ hỗn loạn cực đại $H(S) = 1$ bit.",
    "correctReasoning": "Thay $p_+ = p_- = 0.5$ vào công thức $H(S) = -(0.5 \\log_2 0.5 + 0.5 \\log_2 0.5) = -(-0.5 - 0.5) = 1$.",
    "calculationSteps": [
      "$\\log_2(0.5) = -1$",
      "$H(S) = -(0.5 \\times (-1) + 0.5 \\times (-1)) = 1$"
    ],
    "keyTakeaway": "Với phân lớp nhị phân, $H(S) \\in [0, 1]$ đạt cực đại $1$ khi hai lớp bằng nhau."
  },
  "optionExplanations": {
    "opt-a": "Sai: $H(S)=0$ chỉ xảy ra khi tập thuần nhất hoàn toàn ($p_+=1$ hoặc $p_+=0$).",
    "opt-b": "Sai: $0.5$ là giá trị Gini impurity $1 - (0.5^2 + 0.5^2)$, không phải Entropy.",
    "opt-c": "Đúng: $H(0.5, 0.5) = 1$ bit.",
    "opt-d": "Sai: Entropy nhị phân không thể vượt quá $\\log_2(2) = 1$."
  },
  "hints": [
    { "level": 1, "title": "Nhắc công thức", "content": "Áp dụng $H(S) = -\\sum_{i} p_i \\log_2 p_i$ với logarit cơ số 2." },
    { "level": 2, "title": "Tránh nhầm chỉ số", "content": "Phân biệt Entropy (dùng $\\log_2$) với Gini impurity ($1 - \\sum p_i^2$)." }
  ],
  "difficulty": "FOUNDATION",
  "sourceType": "ORIGINAL_FINAL_EXAM",
  "sourceRefs": [
    { "materialId": "it3190-mat-001", "pdfPage": 3, "originalQuestionNumber": "Câu 1", "evidenceType": "EXAM_PAPER" }
  ],
  "relatedLessonIds": ["it3190-les-02-decision-tree"],
  "figureRefs": [],
  "originalExamRefs": [
    { "examId": "it3190-exam-20231-final", "questionNumber": "1" }
  ],
  "tags": ["entropy", "decision-tree"],
  "contentVersion": "1.0.0",
  "answerContractVersion": 1
}
```

### Ví dụ B — Câu `CONFLICTING` (bắt buộc `competingAnswers.length >= 2`)
```json
{
  "verificationStatus": "CONFLICTING",
  "correctOptionIds": [],
  "answerProvenance": {
    "basis": "CONFLICTING_SOURCES",
    "verificationNotes": "Hai tài liệu ôn tập sinh viên chọn hai phương án khác nhau; không auto-grade.",
    "competingAnswers": [
      {
        "optionIds": ["opt-a"],
        "sourceLabel": "Slide bài giảng L4 (tr. 12)",
        "materialId": "it3180-mat-004",
        "pdfPage": 12,
        "rationale": "Định nghĩa yêu cầu phi chức năng bao gồm ràng buộc hiệu năng và bảo mật."
      },
      {
        "optionIds": ["opt-b"],
        "sourceLabel": "Tổng hợp đáp án sinh viên K66",
        "materialId": "it3180-mat-064",
        "pdfPage": 45,
        "rationale": "Đánh dấu theo diễn giải khác về ràng buộc miền ứng dụng."
      }
    ]
  }
}
```
