# Question Quality & Verification Audit Report — IT3100 (`v1.3.0`)

- **Generated (UTC):** `2026-12-09T19:40:19Z`
- **Scope:** All assembled questions in `public/packs/it3100/questions.json` (`schemaVersion: "1.1.0"`).

## 1. Overall Verification & Quality Scorecard

| Quality Indicator | Result |
| --- | --- |
| Total Canonical IT3100 Questions | **485** (`HUST: 261`, `Supplementary: 224`) |
| `VERIFIED` Rate | **413 / 485 (85.2%)** (`HUST: 256/261`, `Supp: 157/224`) |
| `PROVISIONAL` | **63** (`HUST: 0`, `Supp: 63`) — clearly badged in UI |
| `CONFLICTING` | **9** (`HUST: 5`, `Supp: 4`) — `correctOptionIds: []`, `competingAnswers >= 2`, excluded from auto-graded mock pools |
| `UNVERIFIED` | **0** — excluded from auto-graded mock pools |
| `javac 25.0.1` Script-Verified Questions (`scriptVerified: true`) | **210** |
| Multi-Source Provenance (`sourceRefs.length >= 2`) | **355 / 485** |
| Full Per-Option Explanations (`optionExplanations` complete) | **485 / 485** |
| Progressive Hints Present (`hints.length >= 1`) | **485 / 485** |
| `written_code` `SELF_CHECK` + Model Solution + Rubric (`>= 2` items) | **32 / 32** |
| `short_answer` Java-Aware Policies | `{'JAVA_OUTPUT': 14, 'WHITESPACE_COLLAPSE': 1, 'CASE_INSENSITIVE': 1, 'JAVA_IDENTIFIER': 5}` (`caseSensitive`: `{True: 20, False: 1}`) |
| `GENERATED_PRACTICE` Contamination in `exams.json` | **0** |
| Raw PII / Studocu / Ligature Artifacts | **0** |

## 2. Cross-Pool Semantic Deduplication Log (HUST ↔ Supplementary)

- **Deduplication policy:** Conservative exact-code-token + prose Jaccard (`>= 0.90`) + option Jaccard (`>= 0.85`). Two Java snippets differing in ANY operator, access modifier, type, or output are **NEVER** merged.
- **Questions merged across pools:** **0**

> Zero exact cross-pool duplicates were found between the curated HUST pool (`261` questions) and the Supplementary pool (`224` questions); all Java code variants with distinct operators, modifiers, types, or outputs were intentionally preserved as separate questions.

## 3. Confirmed `CONFLICTING` Questions (Excluded from Official Auto-Grading)

| Question ID | Type | Primary Source | Competing Answers | Summary of Conflict |
| --- | --- | --- | ---: | --- |
| `it3100-q-hk251d2-001` | `single_choice` | `it3100-mat-042` | 2 | [needsJavaVerification: true] Bảng đáp án gốc m042 p.1 để trống `__` ở Q1; dự kiến `javac/java` in ra `122` (không khớp A-E, dẫn tới phương án F hoặc cần đánh giá CONFLICTING). Đã… |
| `it3100-q-hk251d2-016` | `single_choice` | `it3100-mat-042` | 2 | [needsJavaVerification: true] Bảng đáp án gốc m042 ghi `A | D`; cần javac kiểm chứng `readFile` biên dịch thành công mà không cần `throws NullPointerException` (chứng minh D sai).… |
| `it3100-q-hk251d2-025` | `single_choice` | `it3100-mat-042` | 2 | [needsJavaVerification: true] Bảng đáp án m042 ghi E, nhưng câu hỏi hỏi 'không đúng' và D sai về OOP (has-a vs is-a), đồng thời mã nguồn có lỗi cú pháp ở OTo/OToKhach; chờ kiểm ch… |
| `it3100-q-hk251d6-029` | `single_choice` | `it3100-mat-043` | 2 | [needsJavaVerification: true] Bảng đáp án m043 ghi A (`falsetrue`) theo Integer Cache [-128, 127], NHƯNG mã nguyên văn `(a == b) + (c == d)` bị compile error `boolean + boolean` t… |
| `it3100-q-ck242-013` | `single_choice` | `it3100-mat-030` | 2 | [needsJavaVerification: true] Đối chiếu m030 Câu 13 (highlight vàng sinh viên ở Dòng 5, cần kiểm tra dòng báo lỗi chính xác của javac 25.0.1 giữa Dòng 5 vs Dòng 2+5). Đã xác nhận… |
| `it3100-q-ext-ptit-061` | `single_choice` | `it3100-mat-044` | 2 | Đề tham khảo trường ngoài PTIT INT1332 (Câu 61, tr. 13, bảng đáp án tr. 21 chọn B). Mâu thuẫn giữa đáp án tài liệu PTIT (Aggregation) và đặc tả UML (Dependency là quan hệ yếu nhất… |
| `it3100-q-ext-tdtu-009` | `multiple_choice` | `it3100-mat-051` | 2 | Đề tham khảo trường ngoài TDTU (Câu 10, tr. 4). Mâu thuẫn giữa đáp án sinh viên TDTU và đặc tả Java — gắn CONFLICTING (chờ javac 25.0.1 xác minh thực thi). Đã xác nhận mâu thuẫn b… |
| `it3100-q-ext-tdtu-014` | `single_choice` | `it3100-mat-051` | 2 | Đề tham khảo trường ngoài TDTU (Câu 15, tr. 5). Mâu thuẫn giữa đáp án sinh viên TDTU và đặc tả Java — gắn CONFLICTING (chờ javac 25.0.1 xác minh thực thi). Đã xác nhận mâu thuẫn b… |
| `it3100-q-ext-tdtu-017` | `single_choice` | `it3100-mat-051` | 2 | Đề tham khảo trường ngoài TDTU (Câu 21, tr. 7). Mâu thuẫn giữa đáp án sinh viên TDTU và đặc tả Java — gắn CONFLICTING. |

## 5. Verification Gates Executed on Assembled Pack

Run and verified with **EXIT 0** after assembly:
1. `npm run validate:content` — full schema, cross-shard ID integrity, anti-contamination, and PII check across all 4 subjects (`it3190`, `it3180`, `it3120`, `it3100`).
2. `node scripts/audit_content_quality.mjs` — KaTeX, Unicode/ligature, hint spoiler, option-letter, duplicate stem, figure, and source page-bound audit.
3. `node scripts/compare-baseline-manifest.mjs` — confirms 100% byte-identical preservation of all 27 baseline pack shards, 2,186 baseline stable IDs, 1,507 baseline VERIFIED answers, and 141 baseline publication manifest records.
