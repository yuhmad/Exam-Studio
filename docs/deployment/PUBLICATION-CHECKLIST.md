# Publication, Privacy & Deployment Sign-Off Checklist — Exam Studio v1.1.0

- **Trạng thái Gate `G-F6` (Publication & Privacy):** **FULFILLED FOR OPTION B+ (`2026-12-09T20:00:00+07:00`)** — Chủ dự án đã phê duyệt tường minh phát hành công khai **`139` PDF duy nhất** (`G1–G6`) + nội dung phái sinh **`Option D1`** nguyên trạng. **Không** có tệp nào được tự động duyệt trước khi có quyết định của Chủ dự án; `0/141` tệp khai báo sai open license.
- **Tài liệu đối chiếu:** [PUBLICATION-FINAL-REPORT.md](../evidence/PUBLICATION-FINAL-REPORT.md) · [OWNER-AUTHORIZATION-REQUIRED.md](OWNER-AUTHORIZATION-REQUIRED.md) · [MATERIALS-REDACTION-REPORT.md](../evidence/MATERIALS-REDACTION-REPORT.md) · [MATERIAL-SOURCE-MAPPING.md](../evidence/MATERIAL-SOURCE-MAPPING.md) · [FLAGGED-FIGURES-VISUAL-AUDIT.md](../evidence/FLAGGED-FIGURES-VISUAL-AUDIT.md) · `docs/content/PUBLICATION-MANIFEST.json`.
- **Bảo mật PII:** **`0`** raw MSSV, email, số điện thoại, họ tên sinh viên hay token LMS trong tệp này và trong toàn bộ gói sản phẩm/derivative.

---

## 1. Tổng quan trạng thái `141` tệp tài liệu gốc (Post-Wave P3B)

| Học phần | Tổng | Unique | `APPROVED_PUBLIC` (`CLEAN` / `REDACTED_VERIFIED`) | `APPROVED_OPEN_LICENSE` | `LOCAL_ONLY` | `DUPLICATE_ALIAS` | Staged (MiB) | `< 25 MiB`? |
| --- | ---: | ---: | :---: | ---: | ---: | ---: | ---: | :---: |
| `it3190` | 20 | 20 | **20** (`15` / `5`) | 0 | 0 | 0 | 51.77 | Có |
| `it3180` | 83 | 82 | **82** (`70` / `12`) | 0 | 0 | 1 *(`mat-069` → `mat-060`)* | 148.18 | Có |
| `it3120` | 38 | 38 | **37** (`29` / `8`) | 0 | 1 *(`mat-019` → `mat-038`)* | 0 | 34.63 | Có |
| **Tổng cộng** | **141** | **140** | **139** (`114` / `25`) | **0** | **1** | **1** | **234.57** | **100% (max 17.79 MiB)** |

---

## 2. Checklist `8` tệp `HOLD_PRIVACY` ban đầu (`G6` + `G7`)

- [x] **`it3120-mat-019` (`G7`, `4.01 MiB`):** **KHÔNG CÔNG BỐ — đã chuyển `LOCAL_ONLY` / `REDACTION_REQUIRED`**, `r2ObjectKey: null`, `replacedBy: "it3120-mat-038"` (`p.1→p.1` & `p.2→p.2` Jaccard `1.000`; `p.3–14` bài viết tay SV bị loại; `0` pack refs).
- [x] **`it3190-mat-019` (`G6`, `0.37 MiB` staged):** True-redacted p.1–13 (email/MSSV/StuDocu/links) → `APPROVED_PUBLIC` / `REDACTED_VERIFIED` (`d8b41276`, OCR `0`, `VISUAL_PASS`).
- [x] **`it3190-mat-020` (`G6`, `0.53 MiB` staged):** True-redacted p.1 greeting + links → `APPROVED_PUBLIC` / `REDACTED_VERIFIED` (`6cb3cf40`, OCR `0`, `VISUAL_PASS`).
- [x] **`it3180-mat-066` (`G6`, `3.02 MiB` staged):** Pixel-redacted p.1, p.9, p.12 (họ tên/MSSV scan) → `APPROVED_PUBLIC` / `REDACTED_VERIFIED` (`4fb67fd4`, OCR `0`, `VISUAL_PASS`).
- [x] **`it3180-mat-072` (`G6`, `2.98 MiB` staged):** True-redacted p.1, p.30, p.31–61 footer + metadata; slug ASCII trung tính `materials/it3180/it3180-mat-072-2c85ebdf.pdf` → `APPROVED_PUBLIC` / `REDACTED_VERIFIED` (OCR `0`, `VISUAL_PASS`).
- [x] **`it3180-mat-078` (`G6`, `0.27 MiB` staged):** True-redacted p.1–3 (email + StuDocu/Studeersnel, mở rộng `x=0.23..0.77` vòng 2b) → `APPROVED_PUBLIC` / `REDACTED_VERIFIED` (`1afc198c`, OCR `0`, `VISUAL_PASS`).
- [x] **`it3120-mat-001` (`G6`, `0.83 MiB` staged):** True-redacted p.3 (SĐT/email/tên GV) + gỡ `StructTreeRoot` → `APPROVED_PUBLIC` / `REDACTED_VERIFIED` (`b4cd941d`, OCR `0`, `VISUAL_PASS`).
- [x] **`it3120-mat-035` (`G6`, `2.12 MiB` staged):** True-redacted 20 trang SEB overlay + links → `APPROVED_PUBLIC` / `REDACTED_VERIFIED` (`bde44c91`, OCR `0`, `VISUAL_PASS`).

---

## 3. Checklist `22` tệp unique `NEEDS_MANUAL_REVIEW` + `1` `DUPLICATE_ALIAS` + `110` `CLEAN`

- [x] **`17` tệp sanitized derivative (`G3`/`G4`):** Đã làm sạch URL/token LMS/MOOC/LAN, tiêu đề in trình duyệt, breadcrumb `it3120-mat-026`/`037` (vòng 2b), watermark StuDocu (`it3190-mat-016`), links & metadata/XMP → `APPROVED_PUBLIC` / `REDACTED_VERIFIED` (`62/62` ảnh PDF kiểm tra độc lập đạt `VISUAL_PASS`, `piiHitsAfter: 0`).
- [x] **`5` tệp PDF ảnh đã xác minh sạch bằng Apple Vision OCR tuần tự:** `it3190-mat-017`, `it3180-mat-070`, `it3180-mat-075`, `it3180-mat-079`, `it3120-mat-020` (`0` PII/URL/link/author) → `APPROVED_PUBLIC` / `CLEAN` (`raw_clean`).
- [x] **`109` tệp baseline `CLEAN` PDF:** Đã deep-sweep PyMuPDF (`0` PII/URL/embedded/widgets/titled annots) → `APPROVED_PUBLIC` / `CLEAN` (`raw_clean`).
- [x] **`1` tệp DOCX (`it3120-mat-013`, `G5`):** Chuyển PDF offline 1 trang UTF-8 NFC A4 (`Be Vietnam Pro`, `45,233 B`, `0821a29a`, `VISUAL_PASS`) → `APPROVED_PUBLIC` / `REDACTED_VERIFIED` (cấm stage `.docx`).
- [x] **`1` `DUPLICATE_ALIAS` (`it3180-mat-069`, `G8`):** Giữ `DUPLICATE_ALIAS` → ánh xạ chuẩn về `it3180-mat-060` (`materials/it3180/it3180-mat-060-82021218.pdf`), không stage trùng lặp.

---

## 4. Checklist Nội dung phái sinh (`Option D1`) & Hình ảnh crop

- [x] **Ngân hàng câu hỏi (`1,607` câu — `1,507 VERIFIED / 67 PROVISIONAL / 14 CONFLICTING / 19 UNVERIFIED`):** Chủ dự án chốt **Option `D1`** giữ nguyên (`it3180-q-m72v11-002` giữ nguyên văn; `6/6` câu hold-only đã xác minh `0` PII cá nhân).
- [x] **Đề thi (`42` đề — `29 COMPLETE / 11 PARTIAL / 2 EXCERPT`):** Đã giữ nguyên, `0` nhiễm câu `GENERATED_PRACTICE`. *(Đã sửa typo `2 EMPTY` → `2 EXCERPT`.)*
- [x] **Lý thuyết, Flashcards & Cheat Sheet:** `44` bài học (`118/118` self-check `VERIFIED`), `245` flashcards, `131` mục Cheat Sheet (`7` bảng), `3` shared contexts.
- [x] **Kiểm tra trực quan `26/26` ảnh crop trên trang gắn cờ (+ `3` bonus):** **`29/29 VISUAL_CLEAN`** (`3/3` `it3180-mat-078` p.1–2, `23/23` `it3120-mat-035` p.2–6, 8, 10, plus `v11-seb-m72-p28-cls-abcde.png` & `2` ảnh unref `it3190-mat-016`) + kiểm tra overlap trên `17` PDF `NEEDS_MANUAL_REVIEW` ([FLAGGED-FIGURES-VISUAL-AUDIT.md](../evidence/FLAGGED-FIGURES-VISUAL-AUDIT.md)).
- [x] **Chính sách bản quyền trung thực:** `distributionRights` giữ `UNKNOWN_REQUIRES_OWNER_CONFIRMATION` (`0/141` open license); `ownerAuthorization` ghi rõ `2026-12-09T20:00:00+07:00` trên mọi mục; raw dirs & `.sanitized-materials/` nằm ngoài Git.

---

## 5. Checklist Đồng bộ & Tiền triển khai (Wave P3B → Wave P7–P8)

- [x] `PiiStatusSchema` & `scripts/validate-content.mjs` bổ sung `'REDACTED_VERIFIED'` (Wave P3A, `#86`).
- [x] `docs/content/PUBLICATION-MANIFEST.json` & `public/packs/{it3190,it3180,it3120}/materials.json` đồng bộ `141/141` (`139 APPROVED_PUBLIC` / `1 LOCAL_ONLY` / `1 DUPLICATE_ALIAS`).
- [x] `node scripts/stage-static-materials.mjs --remediation-index .sanitized-materials/remediation-index.json --dry-run` → **PASS** (`eligible=139`, `234.57 MiB`, max `17.79 MiB`, `duplicateAliases=1`, `refused=1`, `errors=0`).
- [x] `npm run validate:content` → **PASS** (`0` errors, `0` warnings, `0` broken source links).
- [ ] **Wave P5 (Cloudflare auth):** Hoàn tất xác thực `wrangler` cho Worker **`exam-studio`** (Free Tier, Option B+).
- [ ] **Wave P7 (Build, Stage `--execute --confirm-rights`, Hygiene & Deploy):**
  - [ ] Cập nhật `tests/unit/swarm-b-content-regression.test.ts` test `(h)` phản ánh trạng thái đã được Chủ dự án duyệt (`139 APPROVED_PUBLIC / 1 LOCAL_ONLY / 1 DUPLICATE_ALIAS`).
  - [ ] `VITE_MATERIALS_BASE_URL="/" VITE_ENABLE_LOCAL_MATERIALS=false npm run build`
  - [ ] `node scripts/stage-static-materials.mjs --out-dir dist --remediation-index .sanitized-materials/remediation-index.json --clean --execute --confirm-rights`
  - [ ] `node scripts/check-dist-hygiene.mjs --allow-approved-materials`
  - [ ] Deploy live lên Worker `exam-studio` & chạy smoke test live (Wave P8).

| Trường | Xác nhận của Chủ dự án |
| --- | --- |
| Người phê duyệt | **Product Owner** |
| Thời điểm phê duyệt | **`2026-12-09T20:00:00+07:00`** |
| Phạm vi phê duyệt | **Option B+ Free Tier (`exam-studio`) · `139` PDF (`G1–G6`: `114` `raw_clean` + `25` derivatives vòng `2b`) · `it3120-mat-019` `LOCAL_ONLY` · `it3180-mat-069` `DUPLICATE_ALIAS` · Derived `Option D1` unchanged** |
