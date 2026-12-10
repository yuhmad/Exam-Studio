> Production Release Fresh Run (`2026-12-10`): `npm run validate:content` PASS (`2,092` unique Qs, `1,920 VERIFIED`, `60` exams, `57` lessons, `371` flashcards, `10` cheat sheets / `172` entries, `197` materials, `0` errors/warnings/broken links); `audit_content_quality.mjs` PASS (`ERROR=0`, `KaTeX=5,574`, `Figures=500`); `compare-baseline-manifest.mjs` PASS (`27/27` pack SHA-256 unchanged, `2,186` stable IDs, `1,507` `VERIFIED`, `139` baseline PDFs, `failures=0`). Only additive owner confirmation metadata (`it3100OwnerAuthorization` & 37 `APPROVED_PUBLIC` `it3100` entries) updated in `docs/content/PUBLICATION-MANIFEST.json`.

---

# Content Integrity & Baseline Non-Regression Report — Exam Studio v1.3.0 RC2

- **Ngày kiểm tra:** `2026-12-10`
- **Nhánh:** `feature/oop-expansion` (RC2)
- **Kết luận:** **PASS** — Toàn bộ `2,092` câu hỏi, `36` pack JSON shards, `500` hình vẽ, `176/176` tài liệu PDF `APPROVED_PUBLIC` (`139` nền + `37` IT3100) và toàn bộ `2,186` stable IDs nền vượt qua mọi cổng kiểm chứng với `0` lỗi.

---

## 1. Kết Quả Các Cổng Kiểm Chứng Nội Dung Tự Động

| Cổng kiểm tra | Lệnh thực thi | Exit Code | Kết quả mới nhất |
| --- | --- | :---: | --- |
| Schema & Cross-Ref Validation | `npm run validate:content` | `0` | **PASS** — `2,092` câu hỏi, `0` errors, `0` warnings, `0` broken source links, `0` exam contamination |
| Content Quality & KaTeX Audit | `node scripts/audit_content_quality.mjs` | `0` | **PASS** — `ERROR=0 \| WARN=16 \| INFO=3 \| KaTeX=5,574 (err=0) \| Figures=500 (26.7 MiB)`; riêng `it3100`: `ERROR=0 \| WARN=0 \| INFO=0 \| KaTeX=35` |
| Baseline 3-Subject Non-Regression | `node scripts/compare-baseline-manifest.mjs` | `0` | **PASS** — `27/27` baseline pack SHA-256 bất biến 100%, `2,186` stable IDs bảo toàn, `1,507` đáp án `VERIFIED` không đổi, `139` baseline approvedPdfs nguyên vẹn, `failures=0` |
| Publication Manifest Fail-Closed Unit Suite | `tests/unit/swarm-b-content-regression.test.ts` | `0` | **PASS (`8/8`)** — khóa chặt `141` baseline (`139 APPROVED_PUBLIC`, `25 REDACTED_VERIFIED VISUAL_PASS`, `1 LOCAL_ONLY`, `1 DUPLICATE_ALIAS`) + `56` IT3100 (`37 APPROVED_PUBLIC`, `19` unapproved với `r2ObjectKey === null`, `0` rò rỉ) |
| Full Content & Materials Staging | `npm run build:with-materials` | `0` | **PASS** — `176/176` PDFs staged (`139` legacy + `37` IT3100), `0` missing, `0` corrupt, mọi file `%PDF-` và `<= 25 MiB` |

---

## 2. Thống Kê Toàn Hệ Thống 4 Môn Học (RC2)

| Môn học | Câu hỏi | `VERIFIED` | `PROVISIONAL` | `CONFLICTING` | `UNVERIFIED` | Đề thi | Bài học | Flashcards | Cheat Sheets | Hình vẽ | Tài liệu (`APPROVED_PUBLIC` / Tổng) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| **`IT3190`** (ML&DM) | 141 | 135 | 3 | 2 | 1 | 5 | 14 | 77 | 2 | 11 | **20** / 20 |
| **`IT3180`** (CNPM) | 1,003 | 943 | 38 | 6 | 16 | 19 | 16 | 84 | 3 | 168 | **82** / 83 |
| **`IT3120`** (PTTKHT) | 463 | 429 | 26 | 6 | 2 | 18 | 14 | 84 | 2 | 321 | **37** / 38 |
| **`IT3100`** (OOP) | 485 | 413 | 63 | 9 | 0 | 18 | 13 | 126 | 3 | 0 | **37** / 56 |
| **TỔNG** | **2,092** | **1,920** | **130** | **23** | **19** | **60** | **57** | **371** | **10 (`172` mục)** | **500** | **176** / **197** |

---

## 3. Tóm Tắt Toàn Vẹn Tài Liệu PDF RC2 (`176 / 197`)

- **3 môn nền (`139 / 141` `APPROVED_PUBLIC`):** `114 raw_clean` + `17 sanitized` + `7 redacted` + `1 docx_pdf` (`234.57 MiB`, khớp SHA-256 và byte-identical 100% với v1.2.0 `main`, `0` thay đổi trên 141 dòng manifest nền).
- **Môn `IT3100` (`37 / 56` `APPROVED_PUBLIC`):**
  - `18 raw_clean` (10 slide HUST chuẩn + 8 đề thi HUST sạch).
  - `2 optimized_derivative` (`it3100-mat-002`: `46.92 -> 9.06 MiB`, 98p; `it3100-mat-011`: `44.65 -> 6.82 MiB`, 101p — giữ nguyên 100% vector text & sơ đồ UML).
  - `7 image_pdf_derivative` (6 ảnh đề thi sạch + `m019` xóa vĩnh viễn PII viết tay → PDF 1 trang).
  - `4 redacted_derivative` (`m026`, `m027`, `m029`, `m034` — 0 PII sau redaction & OCR kiểm chứng 20/20 trang).
  - `6 sanitized_derivative` (`m016`, `m023`, `m035`, `m036`, `m045`, `m049`).
  - `19` tệp loại trừ nghiêm ngặt (`8 LOCAL_ONLY`, `8 HOLD_PRIVACY`, `2 PENDING_OWNER_REVIEW`, `1 DUPLICATE_ALIAS` `m028 -> m029`), tất cả đều có `r2ObjectKey: null` và **không** được stage vào `dist/materials/`.
- **Kiểm tra `sourceRefs`:** `968` tham chiếu nguồn trong gói `it3100` (`765` HUST được duyệt + `203` nguồn ngoài giữ cục bộ), **`0` broken source links**.
