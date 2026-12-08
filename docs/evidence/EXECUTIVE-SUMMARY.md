# EXECUTIVE SUMMARY — Exam Studio v1.0.0 (Final Exam Edition)

- **Report Date (UTC):** `2026-12-08T22:16:02Z` (`2026-12-09 05:16 +07`)
- **Product:** **Exam Studio v1.0.0 — Final Exam Edition** *(Web app ôn thi cuối kỳ static-first cho Cloudflare Workers Static Assets + optional R2)*
- **Final Status Protocol (§22):**

> **`EXAM_STUDIO_V1_0_0_PRODUCTION_READY_AWAITING_AUTHORIZATION`**

- **Release Gates:** `G0: PASS` · `G1: PASS` · `G2: PASS` · `G3: PASS` · `G4: PASS` · `G5: PASS` · **`G6: BLOCKED_AWAITING_AUTHORIZATION`**
- **Live Production URL:** *Chưa triển khai* (`null` — chờ chủ dự án cung cấp Cloudflare credentials, ký duyệt quyền công bố tài liệu và xác nhận đẩy mã nguồn).

---

## 1. Phạm vi Sản phẩm & Tuân thủ Hợp đồng (`PROJECT_CONTRACT.md`)

- **3 môn học cuối kỳ duy nhất (100% hoàn chỉnh `27/27` pack shards):**
  1. **`IT3190`** — Nhập môn Học máy & Khai phá dữ liệu (*Machine Learning & Data Mining*)
  2. **`IT3180`** — Nhập môn Công nghệ phần mềm (*Software Engineering*)
  3. **`IT3120`** — Phân tích & Thiết kế Hệ thống (*Systems Analysis & Design*)
- **Loại trừ tuyệt đối (đã xác minh `0` rò rỉ trong app & E2E `CF-01`):** không có nội dung DB/CSDL, SQL Lab, MySQL sandbox, chế độ thi thực hành/giữa kỳ/tự luận độc lập, online code runner, thanh toán/subscription, chatbot AI trả phí, hay bộ cài desktop đa OS.
- **Bảo toàn dữ liệu gốc (Read-Only 100%):**
  - 3 thư mục tài liệu gốc (`CNPM IT3180/`, `ML&DM IT3190/`, `PTTKHT IT3120/` — `141` files, `245.39 MiB`) **nguyên vẹn tuyệt đối** (mtime mới nhất `2026-12-09T02:41:04+07:00`), bị ignore trong `.gitignore`, và **`0` file lọt vào `dist/`**.
  - 2 repo tham chiếu DB Studio **nguyên vẹn tuyệt đối**, khớp baseline Wave 0 (`#6`):
    - `Database-exam-sql-lab`: `HEAD = 2d96c0e`, `19` dòng `git status --short`.
    - `Database-exam-main`: `HEAD = 2a723e2`, `2` dòng `git status --short`.

---

## 2. Tổng hợp Học liệu Số hóa & Xác minh Đáp án

Nguồn sự thật: [`CONTENT-SUMMARY.json`](../content/CONTENT-SUMMARY.json) & [`CONTENT-AUDIT-SUMMARY.md`](../content/CONTENT-AUDIT-SUMMARY.md).

| Môn học | Câu duy nhất | Gốc / Sinh thêm | `VERIFIED` | `PROVISIONAL` | `CONFLICTING` | `UNVERIFIED` | Đề gốc (C/P/E) | Chương / Chủ đề | Bài học (`selfCheck`) | Flashcards | Cheat Sheets (mục) | Contexts |
| :--- | ---: | :---: | ---: | ---: | ---: | ---: | :---: | :---: | :---: | ---: | :---: | ---: |
| **IT3190** | 140 | 122 / 18 | 125 *(89.3%)* | 10 | 4 | 1 | 5 *(0/5/0)* | 12 / 24 | 14 *(42 `VER`)* | 72 | 2 *(63)* | 3 |
| **IT3180** | 723 | 723 / 0 | 683 *(94.5%)* | 11 | 6 | 23 | 17 *(13/4/0)* | 9 / 23 | 16 *(48 `VER`)* | 81 | 3 *(39)* | 0 |
| **IT3120** | 322 | 317 / 5 | 131 *(40.7%)* | 136 | 11 | 44 | 18 *(11/5/2)* | 10 / 19 | 14 *(28 `VER`)* | 80 | 2 *(27)* | 0 |
| **TỔNG** | **1,185** | **1,162 / 23** | **939 *(79.2%)*** | **157 *(13.2%)*** | **21 *(1.8%)*** | **68 *(5.7%)*** | **40 *(24/14/2)*** | **31 / 66** | **44 *(118 `VER`)*** | **233** | **7 *(129)*** | **3** |

- **Đa dạng loại câu hỏi:** `single_choice: 1,042` · `multiple_choice: 108` · `true_false: 35`.
- **Phân loại nguồn gốc:** `ORIGINAL_FINAL_EXAM: 350` · `ORIGINAL_QUIZ: 576` · `ORIGINAL_OTHER_SOURCE: 232` · `ADAPTED_SOURCE: 4` · `GENERATED_PRACTICE: 23` (**`0/23`** trong `OriginalExam.questionOrder`).
- **Khử trùng lặp đa kỳ:** `1,080` lượt câu thô → `159` câu đa kỳ (`+198` lượt trùng được hợp nhất, giữ nguyên `originalExamRefs`).
- **Kiểm chứng độc lập (`source-auditor`):** **`433 / 433` (`100%`)** câu spot-check khớp với PDF/slide gốc (`IT3190: 58/58` gồm `23/23` phép tính Python recompute, `IT3180: 300/300`, `IT3120: 75/75`) — **`0` đáp án sai, `0` câu bịa `VERIFIED`**.
- **Chấm điểm trung thực:** `0` câu `CONFLICTING` (`21`) hoặc `UNVERIFIED` (`68`) có `correctOptionIds` khác rỗng; toàn bộ `21` câu `CONFLICTING` trình bày đủ `2` `competingAnswers` đối chiếu song song và không trừ điểm / không đẩy vào Sổ lỗi sai.
- **Công thức & Hình ảnh:** **`4,954 / 4,954`** biểu thức KaTeX compile không lỗi (`err=0`); **`4,397`** `sourceRefs` (`0` broken); **`284`** hình tham chiếu / `460` PNG trên disk (`0` missing).

### Độ phủ Tài liệu Gốc (Trung thực — Không tuyên bố 100%)

- Tổng `141` file (`140` duy nhất + `1` bản trùng SHA-256 `it3180-mat-069` = `it3180-mat-060`; `4,000` trang duy nhất; `354` trang scan đã OCR bằng Swift Vision `vi-VT`).
- Trên `132` file actionable (`141 - 5 NEAR_DUP - 1 DUP_ALIAS - 3 ADMIN`):
  - **Độ phủ đầy đủ (Full):** `104 EXTRACTED + 9 ESSAY/RUBRIC = 113 / 132` (**`85.6%`**).
  - **Độ phủ đã chạm (Touched):** `113 + 13 PARTIAL = 126 / 132` (**`95.5%`**).
  - **Chưa trích xuất (`NOT_YET_EXTRACTED`):** **`6` file** (chi tiết ở mục 4).

---

## 3. Tóm tắt Kiểm định Chất lượng & Kỹ thuật (`G3`–`G5 PASS`)

| Cổng kiểm tra | Lệnh / Phạm vi | Kết quả |
| :--- | :--- | :--- |
| Content Contract Validator | `node scripts/validate-content.mjs` (strict) | **PASS** — `0` errors, `0` warnings, `0` broken links, `0` missing figures, `0` exam contaminations |
| Content Quality Audit | `node scripts/audit_content_quality.mjs` (strict) | **PASS** — `ERROR=0 \| WARN=0 \| INFO=5`, `4,954/4,954` KaTeX OK |
| Unit & Integrity Tests | `npm run test` (Vitest) | **PASS** — `6/6` files, **`103/103`** tests (`2.19s`) |
| Production Build | `npm run build` (`tsc --noEmit && vite build`) | **PASS** — `2,336` modules (`3.51s`), `dist/` = `684` files (`36.98 MiB`), `0` raw PDFs, `pdfjs` cô lập lazy-only |
| Cloudflare Dry-Run | `npx wrangler deploy --dry-run` (`wrangler@4.172.0`) | **PASS** — `693` entries (`684` files + `9` dirs), Worker upload `0.31 KiB` (`0.22 KiB` gz) |
| Playwright E2E + Regressions | `critical-flows.spec.ts` + `regressions.spec.ts` (`--workers=1`) | **PASS** — **`34 passed`**, `6 skipped` (desktop-only), **`0 failed`** (`47.9s`), `0` console/404 errors, `0` real `src/` bugs |
| Mandatory Screenshots | `screenshots.spec.ts` + `W7-PDF-SHOT` (`#125`) + Python `PIL` | **PASS** — **`18/18` PNG** bắt buộc (`4.02 MiB`, gồm `16` live PDF.js `<canvas>` `it3190-mat-008` p.15 qua HTTP `206` Range) + **`16b-pdf-viewer-prod-gate.png`** (`19` PNG / `4.12 MiB`, `0` ảnh trống) |
| Feature Parity Audit | `DB-STUDIO-FEATURE-PARITY.md` (`#126`) | **PASS** — `112` hàng (`95` in-scope): **`59 PASS_E2E` + `19 PASS_UNIT`** (`78/95 = 82.1%` automated), `4` unverified E2E, `11` partial (non-blocking), `2` not started, `17` N/A (`0` leak) |

---

## 4. Hạn chế Đã biết & Các Điểm Chặn (Ghi nhận Trung thực)

### 4.1 Hạn chế Kỹ thuật & Nội dung (Không chặn `G5`, cần biết rõ)
1. **6 file bổ trợ `IT3180` ở trạng thái `NOT_YET_EXTRACTED`:** `it3180-mat-035` (20p bài tập), `it3180-mat-043` (18p bài tập), `it3180-mat-062` (35p scan đã OCR trung gian), `it3180-mat-066` (25p `HOLD_PRIVACY` đã OCR 23p), `it3180-mat-072` (61p `HOLD_PRIVACY`), `it3180-mat-075` (88p scan đã OCR trung gian). Cộng thêm `13` file `PARTIALLY_EXTRACTED` (xem [`COVERAGE-LEDGER-SUMMARY.md`](../audit/COVERAGE-LEDGER-SUMMARY.md)).
2. **15 câu `it3180-mat-071` thiếu hình minh họa (`UNVERIFIED`):** Đều được gắn nhãn `UNVERIFIED` với `correctOptionIds: []` (gồm `Q6, Q9` chưa crop và `13` câu PDF gốc thiếu ảnh như `Q12, Q23, Q36, Q37, Q52, Q54, Q59, Q68, Q79, Q81, Q85, Q90, Q100`), không tự động chấm trừ điểm.
3. **Chưa kiểm thử trên WebKit / Safari gốc:** Máy host không có cached Playwright WebKit binary (`~/Library/Caches/ms-playwright` không tồn tại). Toàn bộ Playwright E2E chạy trên Chromium (`Google Chrome 159.0.8154.59`, desktop `1440×900` + mobile `390×844` + responsive 4 viewport); **không** tuyên bố đã verify Safari gốc.
4. **Cảnh báo `npm audit --omit=dev` trên `zod@3.25.76` (`1 high`, `0 critical`):** Advisory **`GHSA-mrhx-c7xc-m3w5`** (`zod <4.6.6` — memory exhaustion trên collection quá lớn). **Đã giảm thiểu** bằng chốt chặn dung lượng **`MAX_BACKUP_PAYLOAD_BYTES = 10 MiB`** (`'PAYLOAD_TOO_LARGE'`) trước `JSON.parse()` tại [`src/storage/backup.ts`](../../src/storage/backup.ts) (dòng 26) kèm unit test UTF-8 (`storage.test.ts` `8/8 PASS`). Nâng cấp lên Zod v4 được hoãn sau v1.0.0 để bảo toàn ổn định contract Zod v3.
5. **176 / 460 ảnh crop chưa tham chiếu (`INFO:UNUSED_FIGURES`):** Tồn tại trên disk (`it3190: 5/10`, `it3180: 65/137`, `it3120: 106/313`, tổng `23.84 MiB` cho cả 460 file) — có thể tỉa tùy chọn trong bản tối ưu dung lượng sau.

### 4.2 Các Điểm Chặn Gate `G6` (Cần Chủ dự án Phê duyệt / Hành động)
1. **Cloudflare Authentication (`NOT_SET`):** `CLOUDFLARE_API_TOKEN` và `CLOUDFLARE_ACCOUNT_ID` chưa được thiết lập (`~/.wrangler` không tồn tại).
2. **Quyết định Cloudflare R2 vs Pure Static Assets:** R2 yêu cầu gắn thẻ thanh toán để kích hoạt ngay cả trong Free Tier (`10 GB-month`). Chọn **Option A** (Workers Static Assets + R2 cho PDF đã duyệt) hoặc **Option B** (Pure Workers Static Assets không cần R2; người dùng tự mở PDF cá nhân qua IndexedDB local viewer).
3. **Phê duyệt Bản quyền & Quyền riêng tư PDF gốc ([`PUBLICATION-REVIEW.md`](../content/PUBLICATION-REVIEW.md)):** `0` file mở bản quyền · **`132` `PENDING_OWNER_REVIEW`** (`110` `CLEAN`, `22` cần rà URL LMS / watermark / ảnh chụp) · **`8` `HOLD_PRIVACY`** bắt buộc che mờ PII (MSSV/email/SĐT/watermark) trước mọi hình thức công bố.
4. **Xác nhận GitHub Remote & Visibility:** `gh` CLI đã đăng nhập tài khoản `StayCooI` (`gist, read:org, repo, workflow`), nhưng chưa tạo remote hay `git push` — cần chủ dự án chọn `private` hoặc `public` và xác nhận.

---

## 5. Tài liệu Chính cho Chủ dự án

- **Build, Integrity & Deploy Readiness:** [`docs/evidence/BUILD-AND-DEPLOY-REPORT.md`](./BUILD-AND-DEPLOY-REPORT.md)
- **Runbook Deploy, R2 CORS, Takedown & Rollback:** [`docs/deployment/CLOUDFLARE-DEPLOY.md`](../deployment/CLOUDFLARE-DEPLOY.md)
- **Checklist Phát hành & Bản quyền:** [`docs/deployment/PUBLICATION-CHECKLIST.md`](../deployment/PUBLICATION-CHECKLIST.md) · [`docs/content/PUBLICATION-REVIEW.md`](../content/PUBLICATION-REVIEW.md)
- **Báo cáo E2E & 18 Screenshots:** [`docs/evidence/E2E-TEST-REPORT.md`](./E2E-TEST-REPORT.md) · `docs/evidence/screenshots/`
- **Kiểm định Nội dung & Độ phủ:** [`docs/content/CONTENT-AUDIT-SUMMARY.md`](../content/CONTENT-AUDIT-SUMMARY.md) · [`docs/audit/COVERAGE-LEDGER-SUMMARY.md`](../audit/COVERAGE-LEDGER-SUMMARY.md) · [`docs/content/QUALITY-REPORT-IT3190.md`](../content/QUALITY-REPORT-IT3190.md) · [`QUALITY-REPORT-IT3180.md`](../content/QUALITY-REPORT-IT3180.md) · [`QUALITY-REPORT-IT3120.md`](../content/QUALITY-REPORT-IT3120.md)
- **Parity & Rủi ro:** [`docs/architecture/DB-STUDIO-FEATURE-PARITY.md`](../architecture/DB-STUDIO-FEATURE-PARITY.md) · [`docs/RISK-REGISTER.md`](../RISK-REGISTER.md) · [`docs/PROGRESS.md`](../PROGRESS.md)
