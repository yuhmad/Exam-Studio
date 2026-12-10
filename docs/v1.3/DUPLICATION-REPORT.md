# Duplication & Near-Duplicate Analysis Report — IT3100 (Phase O1)

- **Generated (UTC):** `2026-12-09T18:40:43Z`
- **Methods:** Exact byte-level SHA-256 hashing across all 56 files + cross-modal 4-shingle/5-shingle Jaccard & containment analysis (combining PyMuPDF extracted text AND Apple Vision OCR text) + exact page-text digest comparison.

## 1. Summary of Deduplication Impact

| Deduplication Tier | Groups | Redundant Files | Bytes Avoidable | Impact |
| --- | ---: | ---: | ---: | --- |
| Tier 1: Exact SHA-256 duplicate | 1 | 1 (`it3100-mat-028`) | 305,713 B (0.29 MiB) | Mark `DUPLICATE_ALIAS`, skip extraction & upload |
| Tier 2: Document-level near-duplicates (wrappers / re-exports / re-scans) | 5 | 7 (`m013`, `m025`, `m037`, `m038`, `m039`, `m040`, `m041`) | 80,238,362 B (76.52 MiB) | Eliminates `53.69 MiB` oversized `oop.pdf` + 4 Studocu PII wrappers + prevents ~300+ duplicate question extractions |
| Tier 3: Partial question-bank overlaps / supersets | 3 | 0 (keep canonicals, dedup per question) | 0 B | Phase O3 stem-level dedup with multi-source `sourceRefs` |
| **TOTAL REDUNDANT DOCUMENT FOOTPRINT** | **9** | **8 files** | **80,544,075 B (76.81 MiB)** | **48 non-redundant unique source documents** |

## 2. Exact SHA-256 Duplicate (1 Pair)

| Group ID | Canonical ID & Path | Duplicate Alias ID & Path | Size | SHA-256 (16 hex) |
| --- | --- | --- | ---: | --- |
| `exact-it3100-20241` | `it3100-mat-029` (`OOP IT3100/exams/HUST/OOP - cuối kì 20241.pdf`) | `it3100-mat-028` (`OOP IT3100/exams/HUST/OOP - cuối kì 20241 (1).pdf`) | 305,713 B | `f08cf044b2171378…` |

## 3. Document-Level Near-Duplicates (5 Groups — 7 Redundant Copies)

| Group ID | Relationship | Preferred Canonical | Redundant Member(s) | Redundant Size | Quantitative Evidence & Rule |
| --- | --- | --- | --- | ---: | --- |
| `ndup-it3100-20222-mooc-triplet` | `RECOMPRESSED_AND_OCR_TRIPLET` | `it3100-mat-024` (`OOP - cuối kì 20222-đã nén.pdf`) | `it3100-mat-025` (`OOP - cuối kì 20222.pdf`), `it3100-mat-038` (`oop.pdf`) | 67.21 MiB | All 3 files have exactly 117 pages of the same HUST 20222 MOOC exam camera capture (~66 unique MOOC hashes). mat-038 metadata title literally reads '_OOP - cuối kì 20222.pdf' (53.69 MiB, >25 MiB limit). mat-025 is raw image-only scan (13.52 MiB). mat-024 is compressed + OCR layer (14.28 MiB < 25 MiB). Aligned verified on pages 1, 2, 50, 117. **Rule:** Use it3100-mat-024 as primary extraction/staging candidate (after privacy check); mark it3100-mat-038 LOCAL_ONLY (oversized >25 MiB); keep it3100-mat-025 local visual backup only. |
| `ndup-it3100-20221-mooc` | `STUDOCU_WRAPPER_AND_SCAN_TRIPLET` | `it3100-mat-023` (`OOP - cuối kì 20221.pdf`) | `it3100-mat-013` (`CuoiKy20221.pdf`), `it3100-mat-039` (`TestCuoiKy.pdf`) | 3.34 MiB | All 3 capture the exact same 32-question HUST MOOC final exam 'Thi cuối kỳ 2022-1 (IT3100, IT3103, IT3100Q)'. Cross-modal 4-shingle containment: 023<->013 = 0.794 (Jaccard 0.621), 023<->039 = 0.739 (Jaccard 0.568), 013<->039 = 0.755 (Jaccard 0.591). mat-023 is clean full-text (17p, no Studocu email PII). **Rule:** Extract and stage only from canonical it3100-mat-023 (after stripping 4 MOOC URLs); do not double-extract or publicly upload Studocu copies it3100-mat-013 & it3100-mat-039. |
| `ndup-it3100-20232-mooc-analysis` | `STUDOCU_WRAPPER_NEAR_DUPLICATE` | `it3100-mat-027` (`OOP - cuối kì 20232.pdf`) | `it3100-mat-041` (`TNoOOP3(Mooc&CoPhanTichChiTiet).pdf`) | 4.67 MiB | 88/95 exact identical text pages, 4-shingle Jaccard 0.9319 (containment 0.9664). mat-041 is simply mat-027 + 1 Studocu cover page (96p vs 95p) + 96 downloader email footers. **Rule:** Use sanitized it3100-mat-027 (strip metadata_mssv); exclude Studocu copy it3100-mat-041 from extraction and public staging. |
| `ndup-it3100-20202-sample` | `STUDOCU_WRAPPER_NEAR_DUPLICATE` | `it3100-mat-036` (`OOP - đề mẫu kì 20202.pdf`) | `it3100-mat-040` (`TNoOOP2(chcogiai).pdf`) | 0.24 MiB | 7/7 exact identical text pages, 4-shingle Jaccard 0.9578 (containment 0.9864), identical Word creationDate D:20210827205140+07'00'. mat-040 is mat-036 + 1 Studocu cover + 8 email footers. **Rule:** Use it3100-mat-036 (strip author metadata); exclude Studocu copy it3100-mat-040 from extraction and public staging. |
| `ndup-it3100-20232-midterm` | `REENCODED_SCAN_NEAR_DUPLICATE` | `it3100-mat-033` (`OOP - giữa kì 20232.pdf`) | `it3100-mat-037` (`OOP-thầy-Thành.pdf`) | 1.05 MiB | Both are 5-page scans of 'ĐỀ THI GIỮA KỲ 20232 MÔN OOP IT3100 - ĐỀ: 2 KÍP 1 - 60 PHÚT' (7,795 vs 7,799 OCR chars, 4-shingle Jaccard 0.8719, containment 0.9341). mat-037 has 2 MuPDF flate warnings and lecturer name in filename. **Rule:** Prefer clean it3100-mat-033; do not double-extract or duplicate-deploy it3100-mat-037. |

## 4. Partial Question-Bank Overlaps & Supersets (3 Groups — Phase O3 Stem Dedup)

| Group ID | Relationship | Primary Anchor | Overlapping Sources | Quantitative Evidence & Phase O3 Guidance |
| --- | --- | --- | --- | --- |
| `ndup-it3100-forms-superset` | `QUESTION_BANK_PARTIAL_SUPERSET` | `it3100-mat-035` (`OOP - ôn tập.pdf`) | `it3100-mat-023` (`OOP - cuối kì 20221.pdf`), `it3100-mat-024` (`OOP - cuối kì 20222-đã nén.pdf`), `it3100-mat-036` (`OOP - đề mẫu kì 20202.pdf`) | 387-question Microsoft Forms bank (it3100-mat-035) overlaps 43.5% with 20221 (mat-023), ~36% with 20222 (mat-024/025), and 30.8% with 20202 sample (mat-036), while also contributing ~200+ unique questions. **Rule:** Keep all canonical sources, and perform strict question-stem deduplication in Phase O3 (preserving multi-source provenance refs). |
| `ndup-it3100-midterm-written-overlap` | `PARTIAL_QUESTION_OVERLAP` | `it3100-mat-014` (`DeGiuaKyOOP20231_rumor.pdf`) | `it3100-mat-047` (`OOP - giữa kì 20222.jpg`), `it3100-mat-048` (`OOP - giữa kì 20261.pdf`) | 55.8% of it3100-mat-047 (giữa kì 20222.jpg) text appears in it3100-mat-014 (DeGiuaKyOOP20231_rumor); it3100-mat-048 (giữa kì 20261) repeats the same 4 core OOP theory questions while adding distinct Java coding/MCQ items. **Rule:** Deduplicate shared theory prompts in Phase O3 while retaining unique coding/MCQ questions from each semester. |
| `ndup-it3100-20192-exercise-overlap` | `PARTIAL_QUESTION_OVERLAP` | `it3100-mat-016` (`OOP - bài tập tổng hợp.pdf`) | `it3100-mat-045` (`OOP - cuối kì 20192.pdf`) | Bài 1a and Bài 2b of it3100-mat-045 (cuối kì 20192) appear verbatim as Câu 1 & Câu 2 on p.2 of HUST exercise slide pack it3100-mat-016. **Rule:** Deduplicate overlapping theory questions in Phase O3; keep Bài 3 (Formation UML/Java design) from it3100-mat-045. |

## 5. Canonical Extraction Allowlist Rule for Phase O3

To guarantee zero duplicated questions and minimal PII exposure during Phase O3 ingestion:
- **SKIP completely (8 redundant copies):** `it3100-mat-028` (exact dup), `it3100-mat-013` & `it3100-mat-039` (use `m023`), `it3100-mat-025` & `it3100-mat-038` (use `m024`; consult `m025` pixels only when `m024` OCR garbles a code line), `it3100-mat-037` (use `m033`), `it3100-mat-040` (use `m036`), `it3100-mat-041` (use `m027`).
- **DEDUPLICATE BY NORMALIZED STEM + CODE AST:** When ingesting `it3100-mat-035` (387 MS Forms items), match normalized question stems and Java code blocks against `m023`, `m024`, `m027`, `m029`, `m030`, `m034`, `m036`, `m042`, `m043` and attach all matching `materialId` + `page` citations to the single canonical question record.
