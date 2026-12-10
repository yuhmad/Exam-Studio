# Implementation Plan — Exam Studio v1.3.0 RC2 (Global UI/UX Polish, Materials Restoration & Functional Integrity)

- **Ngày lập kế hoạch:** `2026-12-10`
- **Nhánh:** `feature/oop-expansion` (khởi đầu từ RC1 HEAD `f29ef86218d8cd5d86ed6aca0a2d87869e165897`)
- **Mục tiêu cốt lõi RC2:**
  1. Khôi phục **139/139** PDF nền `APPROVED_PUBLIC` (`IT3190`, `IT3180`, `IT3120`) vào pipeline staging/build với cơ chế worktree-aware, không hard-code đường dẫn cá nhân, fail-closed tuyệt đối.
  2. Thẩm định quyền công bố & ẩn danh hóa (sanitization + tối ưu `< 20 MiB` cho `m002`, `m011`) các tài liệu sạch hợp lệ của môn **`IT3100`**, giữ nguyên chính sách đạo đức bản quyền & zero-PII.
  3. Kiểm toán & tinh chỉnh UI/UX toàn cục trên cả **4 môn** (trọng tâm: cố định vị trí nút hành động chính trên desktop Practice, tối ưu split-pane/trạng thái PDF không khả dụng, chống lệch layout, bảo toàn 100% UX mobile và thiết kế gốc — zero redesign).
  4. Xác minh toàn diện không hồi quy (unit, integration, content, dist hygiene, Playwright E2E desktop+mobile, before/after screenshots) và triển khai lại preview cô lập `exam-studio-oop-preview` với kiểm thử trực tuyến đầy đủ.

---

## 1. Phân Quyền Sở Hữu Tệp Theo 5 Worker (Strict File Ownership)

Không có 2 worker nào chỉnh sửa chung một tệp cùng lúc; chỉ `coordinator` chạy `git add` / `git commit` và triển khai `wrangler deploy` cho preview tại checkpoint sạch:

| Worker | Vai trò | Phạm vi tệp sở hữu | Không được chạm |
| --- | --- | --- | --- |
| **`qa-integration-engineer`** | Wave R0.1 baseline audit, Wave R8 full QA/E2E/before-after regression, Wave R9 live preview smoke & `R0`–`R21` Release Gates | `docs/v1.3/rc2/RC1-BASELINE-AUDIT.md`, `RC1-CONTENT-MANIFEST.json`, `RC2-IMPLEMENTATION-PLAN.md`, `RC2-REGRESSION-REPORT.md`, `RC2-LIVE-PREVIEW-REPORT.md`, `RC2-FINAL-RELEASE-GATES.md`, `tests/e2e/*`, `logs/workers/qa-integration-engineer.log` | Không sửa `src/`, `shared/`, `worker/`, `PUBLICATION-MANIFEST.json`, không chạy `git commit`/deploy prod |
| **`legacy-materials`** | Wave R1 khôi phục 139 PDF nền & fail-closed staging | `scripts/stage-static-materials.mjs`, `scripts/lib/material-roots.mjs` *(nếu tạo)*, `scripts/check-dist-hygiene.mjs`, `package.json` *(chỉ thêm script staging nếu cần)*, `docs/v1.3/rc2/LEGACY-MATERIALS-RESTORATION-REPORT.md`, `LEGACY-PDF-VERIFICATION-RESULTS.json`, `logs/workers/legacy-materials.log` | Không sửa `PUBLICATION-MANIFEST.json`, không sửa tài liệu gốc trong `Subjects/` hay `.sanitized-materials/` gốc |
| **`oop-publication`** | Wave R2 thẩm định quyền công bố, ẩn danh hóa PII, tối ưu PDF lớn & JPG→PDF cho `IT3100` | `scripts/it3100_publish_materials.py`, `.sanitized-materials/it3100/*.pdf`, `docs/content/PUBLICATION-MANIFEST.json` *(CHỈ 56 dòng `it3100`)*, `public/packs/it3100/materials.json`, `public/packs/it3100/manifest.json`, `docs/v1.3/rc2/OOP-PUBLICATION-FINAL-REPORT.md`, `OOP-SANITIZATION-REPORT.md`, `OOP-PUBLIC-MATERIAL-MANIFEST.json`, `OOP-MATERIALS-OWNER-REVIEW.md`, `logs/workers/oop-publication.log` | Không sửa 141 dòng nền trong `PUBLICATION-MANIFEST.json`, không sửa `src/`, không sửa file gốc trong `Subjects/OOP IT3100/` |
| **`global-ux-auditor`** | Wave R0.2–R0.3 & Wave R3 rà soát video PO (nếu có) + kiểm toán UI/UX 4 môn + đo `getBoundingClientRect()` + chụp `before/*.png` | `docs/v1.3/rc2/GLOBAL-UI-UX-AUDIT.md`, `UI-ISSUE-REGISTER.md`, `docs/v1.3/rc2/screenshots/before/*.png`, `scripts/rc2-before-audit.mjs`, `logs/workers/global-ux-auditor.log` | Read-only hoàn toàn với `src/`, `shared/`, `worker/`, `public/` |
| **`frontend-engineer`** *(Wave R4–R7)* | Thực thi khắc phục các lỗi P0/P1/P2 an toàn đã được xác nhận từ `UI-ISSUE-REGISTER.md` (shared components trên cả 4 môn, bảo toàn mobile UX & design tokens) | `src/features/practice/*`, `src/features/exams/*`, `src/features/library/*`, `src/components/*`, `src/styles/*` *(theo danh sách phạm vi đã chốt sau Wave R3)*, `logs/workers/frontend-engineer.log` | Không sửa `public/packs/`, `docs/content/PUBLICATION-MANIFEST.json`, `worker/`, `migrations/` |

---

## 2. Lộ Trình Thực Thi Theo Đồ Thị Phụ Thuộc (`Wave R0` – `Wave R10`)

```mermaid
flowchart TD
    R0["Wave R0: RC1 Baseline Audit (R0.1) + Video & RC1 UI Audit (R0.2-R0.3)"]
    R1["Wave R1: Restore 139 Legacy Baseline PDFs (stage-static-materials + fail-closed hygiene)"]
    R2["Wave R2: IT3100 Publication Review, Permanent PII Redaction & <20 MiB Optimization"]
    R3["Wave R3: Global 4-Subject UI/UX Audit, Drift Metrics & Before Screenshots"]
    R4["Wave R4: Practice & Action Bar Stability Fix (Desktop Fixed/Stable + Mobile Preserved)"]
    R5["Wave R5: Split-Pane, Unavailable PDF State & Material Viewer Polish"]
    R6["Wave R6: Exam, Review, CodeBlock, Dark Mode & Narrow-Viewport Polish"]
    R7["Wave R7: Integrated Build + Full Materials Staging (139 Legacy + Approved IT3100)"]
    R8["Wave R8: Full Automated QA, E2E Playwright (4 Subjects), Before/After Screenshots & Security"]
    R9["Wave R9: Redeploy Isolated Preview (exam-studio-oop-preview) + Live HTTP & Playwright Smoke"]
    R10["Wave R10: Final RC2 Release Gates (R0-R21) & Owner Handoff (Prod Gated)"]

    R0 --> R3
    R3 --> R4
    R3 --> R5
    R4 --> R6
    R5 --> R6
    R1 --> R7
    R2 --> R7
    R6 --> R7
    R7 --> R8
    R8 --> R9
    R9 --> R10
```

- **Song song hóa thực tế:** `Wave R0.1` (`qa-integration-engineer`), `Wave R1` (`legacy-materials`), `Wave R2` (`oop-publication`), và `Wave R0.2/R0.3/R3` (`global-ux-auditor`) khởi chạy đồng thời ngay từ đầu vì quyền sở hữu tệp hoàn toàn rời nhau.
- **Tiết lưu máy cục bộ (`M1 Pro 16 GiB RAM`):** Tối đa `<= 2` tiến trình nặng chạy song song (Playwright `--workers=1`, PyMuPDF redaction/compression, `vite build`).

---

## 3. Ma Trận 22 Cổng Nghiệm Thu RC2 (`Gate R0` – `Gate R21`)

| Gate | Tên cổng nghiệm thu | Tiêu chí đạt chuẩn (PASS) |
| :---: | :--- | :--- |
| **`R0`** | RC1 Baseline Snapshot & Clean Anchor | `RC1-BASELINE-AUDIT.md` & `RC1-CONTENT-MANIFEST.json` khớp 100% (`2,092` câu, `36` pack shards, `139` PDF nền), `main` `3dc8143` nguyên vẹn. |
| **`R1`** | Video Review & Global UI/UX Audit | Rà soát video PO (hoặc ghi nhận trung thực `VIDEO_NOT_FOUND`), đo `getBoundingClientRect()` độ lệch nút chính trên 4 môn, lập `UI-ISSUE-REGISTER.md` + chụp ảnh `before/*.png`. |
| **`R2`** | Worktree-Aware Material Root Discovery | `stage-static-materials.mjs` tự tìm `Subjects/` & `.sanitized-materials/` qua env/config + `--git-common-dir`, 0 hard-code path cá nhân, chuẩn NFD/NFC macOS. |
| **`R3`** | 139/139 Legacy Baseline PDFs Restored | Toàn bộ 139 PDF nền (`it3190: 20`, `it3180: 82`, `it3120: 37`) stage sạch vào `dist/materials/`, `%PDF-` hợp lệ, khớp SHA-256, `<= 25 MiB`, ghi `LEGACY-PDF-VERIFICATION-RESULTS.json`. |
| **`R4`** | Fail-Closed Staging & Dist Hygiene Guard | Negative test thiếu PDF trả exit code `!= 0` kèm ID thiếu; `check-dist-hygiene.mjs` xác minh 100% `APPROVED_PUBLIC` tồn tại và 0 file chưa duyệt trong `dist/materials/`. |
| **`R5`** | IT3100 Rights & Privacy Classification | Phân loại đủ 56 tệp IT3100 với cơ sở pháp lý/quyền phân phối trung thực; loại `m052` (C++), `m028`/`m038` trùng lặp; không xóa watermark bản quyền. |
| **`R6`** | Permanent PII Redaction Verification | Toàn bộ dẫn xuất PDF IT3100 được redaction vĩnh viễn (`apply_redactions` + `PDF_REDACT_IMAGE_PIXELS`), xóa metadata/XMP/annotations/URIs nhạy cảm, kiểm chứng 0 PII sót lại (text + rendered pixels). |
| **`R7`** | Large PDF Optimization & JPG→PDF Conversion | `it3100-mat-002` và `it3100-mat-011` tối ưu `< 20 MiB` giữ nguyên số trang & độ sắc nét text/UML; ảnh `.jpg` đề thi hợp lệ chuyển sang PDF chuẩn xem được trên PDF.js. |
| **`R8`** | IT3100 Material & SourceRef Consistency | `PUBLICATION-MANIFEST.json` (chỉ 56 dòng IT3100), `public/packs/it3100/materials.json` & `manifest.json` đồng bộ; `0` broken `sourceRefs[].pdfPage`; 141 dòng nền bất biến. |
| **`R9`** | Practice Desktop Primary Action Stability | Đo `getBoundingClientRect()` qua 20 câu liên tiếp trên cả 4 môn: độ lệch X/Y của nút hành động chính bằng `0px` (hoặc trong ngưỡng cố định mục tiêu) bất kể độ dài câu hỏi / mở giải thích. |
| **`R10`** | Mobile Action Bar & Touch Preservation | Mobile `390×844` & `360×800` giữ nguyên thanh hành động chạm thuận tay, `0px` tràn ngang, không che nội dung hay bàn phím nhập `short_answer`/`written_code`. |
| **`R11`** | Split-Pane & Unavailable PDF UX | Trình xem đề gốc & thư viện mở PDF đã duyệt mượt mà; với tài liệu `LOCAL_ONLY`/`PENDING` hiển thị trạng thái rõ ràng gọn gàng, không để khung PDF trống lỗi. |
| **`R12`** | Global 4-Subject Visual Polish & Dark Mode | Khắc phục toàn bộ P0/P1 đã chốt trong `UI-ISSUE-REGISTER.md`, giữ nguyên bản sắc thiết kế gốc, Light & Dark mode đạt chuẩn, `check:tokens` `0` undefined. |
| **`R13`** | TypeScript, Lint & Content Validation | `npm run typecheck`, `npm run lint` (`0` errors), `npm run validate:content` (`0` errors/warnings), `audit_content_quality.mjs` (`ERROR=0`). |
| **`R14`** | Unit, Grading & Cloud Sync Compatibility Tests | `npm run test` PASS 100% (bao gồm `it3100-grading` và `v13-sync-compat` S1–S18); hằng số `DB_SCHEMA_VERSION=2`, `SYNC_PROTOCOL_VERSION=1` bất biến. |
| **`R15`** | Baseline 3-Subject Non-Regression | `compare-baseline-manifest.mjs` PASS (`27/27` pack SHA-256 bất biến, `2,186` stable IDs, `1,507` `VERIFIED` nguyên vẹn). |
| **`R16`** | Production-Like Build + Full Materials Staging | `dist/` build sạch kèm đủ 139 PDF nền + toàn bộ PDF IT3100 `APPROVED_PUBLIC`, `fileCount < 20,000`, mọi file `<= 25 MiB`, `check-dist-hygiene` EXIT 0. |
| **`R17`** | Security, PII & Dependency Audit | `npm audit --omit=dev` (`0` vulnerabilities), 0 secrets/PII trong `src/`/`packs/`/`dist/`, 0 XSS sinks mới, 0 tài liệu `HOLD_PRIVACY`/`LOCAL_ONLY` trong `dist/`. |
| **`R18`** | Automated Playwright E2E + Before/After Evidence | Full Playwright E2E (4 môn, desktop + mobile Chromium) PASS (`0` console/page/404 errors, `0px` overflow) + bộ ảnh `after/*.png` đối chiếu `before/*.png`. |
| **`R19`** | Isolated RC2 Preview Deployment | Redeploy `exam-studio-oop-preview` với đủ assets đã stage, `X-Robots-Tag: noindex, nofollow`, ZERO D1/production bindings. |
| **`R20`** | Live RC2 Preview HTTP & Playwright Verification | Kiểm tra trực tuyến `200 application/pdf` cho 139/139 PDF nền + toàn bộ PDF IT3100 `APPROVED_PUBLIC`, `404` non-HTML cho mọi tài liệu `LOCAL_ONLY`/`HOLD_PRIVACY`, Playwright live smoke PASS desktop + mobile. |
| **`R21`** | Production Release Gating (Owner Approval) | `main`, `exam-studio` prod, `exam-studio-sync-db` prod giữ nguyên 100%; chỉ mở khóa sau khi Chủ sở hữu nghiệm thu preview RC2 và phê duyệt rõ ràng. |
