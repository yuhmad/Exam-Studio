# Production Release Summary — Exam Studio v1.1.0 (Final Exam Edition)

- **Final Status Protocol:** **`EXAM_STUDIO_V1_1_PRODUCTION_DEPLOYED_AND_VERIFIED`**
- **Ngày phát hành (UTC / +07):** `2026-12-09T13:08:41.930Z` (`2026-12-09 20:08:41 +07`)
- **Live Production URL:** **https://exam-studio.exam-studio.workers.dev**
- **Source Repository (Public GitHub):** **https://github.com/yuhmad/Exam-Studio** *(tài khoản `yuhmad`, nhãn keyring `gh` cũ `StayCooI`; nhánh `main`, `release/v1.1.0-integration`, annotated tag `v1.1.0`; **0 PDF/DOCX gốc được lưu trên GitHub**)*
- **Owner Authorization Timestamp:** `2026-12-09T20:00:00+07:00` *(phê duyệt tường minh Option B+, nhóm tài liệu `G1–G6` [`139` PDF sạch/sanitized/redacted/DOCX→PDF], `G7` `it3120-mat-019` giữ `LOCAL_ONLY`, `G8` `it3180-mat-069` alias → `it3180-mat-060`, `D1` giữ nguyên toàn bộ nội dung phái sinh, và `A4` merge `main` + tag `v1.1.0` + tạo/push repo công khai `yuhmad/Exam-Studio` — xác nhận đổi tên từ nhãn keyring `gh` cũ `StayCooI`)*

> **Ghi chú vệ sinh công khai:** Tài liệu này chỉ sử dụng định danh tài khoản Cloudflare đã che mờ (`S***@icloud.com's Account`, đuôi `...026e`), không chứa email cá nhân nguyên bản, không chứa Account ID 32 ký tự, không chứa OAuth/API token hay bất kỳ PII thô nào.

---

## 1. Thông số triển khai Production (Cloudflare)

| Thuộc tính | Giá trị đã xác minh |
| :--- | :--- |
| **Production URL** | `https://exam-studio.exam-studio.workers.dev` |
| **Worker Name** | `exam-studio` |
| **Cloudflare Account** | `S***@icloud.com's Account` (`...026e`) |
| **Version / Deployment ID** | `c923e68e-602f-45d4-8341-7c26d7cfd5a5` |
| **Deployed At (UTC)** | `2026-12-09T13:08:41.930Z` (`100%` traffic) |
| **Architecture** | **Option B+ — Cloudflare Workers Static Assets with Original Materials** (`wrangler.jsonc` + `worker/index.ts`, `assets.not_found_handling: "none"`, `ADR-013`) |
| **Hosting Cost / Tier** | **`$0` — Free Tier eligible** (`0` R2 / D1 / KV / Durable Objects / paid bindings) |
| **Static Assets Footprint** | **`868`** served assets / **`870 / 20,000`** `dist/` files (**`4.35%`** quota) · **`277.16 MiB`** tổng dung lượng · tệp lớn nhất **`17.79 MiB <= 25 MiB`** (`it3180-mat-064`) |
| **Static Match Billing** | Asset tĩnh khớp đường dẫn đi thẳng qua Workers Static Assets (**`0` Worker invocation**); chỉ route miss mới qua `worker/index.ts` (trả `404 text/plain; charset=utf-8` cho asset/PDF/JSON thiếu, trả `/index.html` cho route SPA hợp lệ) |
| **Chi tiết triển khai & vận hành** | [CLOUDFLARE-DEPLOYMENT-REPORT.md](./CLOUDFLARE-DEPLOYMENT-REPORT.md) · [CLOUDFLARE-DEPLOY.md](../deployment/CLOUDFLARE-DEPLOY.md) · [ROLLBACK-RUNBOOK.md](../deployment/ROLLBACK-RUNBOOK.md) · [MAINTENANCE-GUIDE.md](../deployment/MAINTENANCE-GUIDE.md) |

---

## 2. Tổng hợp nội dung & tài liệu gốc (`D1` giữ nguyên + `139` PDF công khai)

### 2.1 Ngân hàng học liệu số hóa (`public/packs/`, 27/27 shards, `packVersion: 1.1.0`)
- **Câu hỏi:** **`1,607`** câu unique (`1,584` nguồn gốc / `23` `GENERATED_PRACTICE`; `1,445` chọn một / `125` chọn nhiều / `37` đúng/sai):
  - **`VERIFIED`:** **`1,507`** (**`93.78%`**) — *IT3190: `135/141` (`95.74%`), IT3180: `943/1,003` (`94.02%`), IT3120: `429/463` (`92.66%`)*
  - **`PROVISIONAL`:** **`67`** (`Đáp án tham khảo` — loại khỏi Auto Mock & mẫu số chính thức đề gốc)
  - **`CONFLICTING`:** **`14`** (`Đáp án còn mâu thuẫn` — `correctOptionIds: []`, không auto-grade)
  - **`UNVERIFIED`:** **`19`** (`Chưa đủ dữ kiện` — `correctOptionIds: []`, không auto-grade)
  - **Quỹ Auto Mock chuẩn hóa (`ADR-009` / `ADR-010`):** **`1,491`** câu `VERIFIED` distinct sau gộp `16` cặp trùng chính xác v1.0.0 (`IT3190: 135`, `IT3180: 937 [-6]`, `IT3120: 419 [-10]`).
  - **Bảo toàn ID v1.0.0 (`498a842`):** **`1,185 / 1,185` (`100%`)** ID bảo toàn (`0` xóa/đổi tên); `220` câu tăng `answerContractVersion: 1 → 2` (bao phủ `105/105` thay đổi `correctOptionIds`, `0` flip `VERIFIED → VERIFIED`), lịch sử thi cũ được đóng băng qua `buildReportFromSnapshot()`.
- **Đề thi / bộ quiz:** **`42`** (`29 COMPLETE`, `11 PARTIAL`, `2 EXCERPT`).
- **Bài học lý thuyết:** **`44`** bài (**`118 / 118`** `selfCheckQuestionIds` đều `VERIFIED`).
- **Flashcards:** **`245`** thẻ (`77` IT3190 · `84` IT3180 · `84` IT3120).
- **Cheat Sheets:** **`7`** bảng / **`131`** mục (**`12 / 12`** chương IT3190 `> 0` tổng **`63`**; `9 / 9` chương IT3180 = **`39`**; `8 / 10` chương IT3120 = **`29`**).
- **Hình ảnh nhúng (`public/figures/`):** **`500`** tệp (`26.70 MiB`, `0` thiếu tham chiếu; **`29 / 29`** hình cờ/bonus đạt `VISUAL_CLEAN` — [FLAGGED-FIGURES-VISUAL-AUDIT.md](./FLAGGED-FIGURES-VISUAL-AUDIT.md)).
- **Độ phủ nguồn tác nghiệp (ledger v1.1 `docs/swarm-b/SOURCE-COVERAGE-LEDGER-FINAL.json`):** **`93.9%` full** (`124/132` actionable) · **`100.0%` touched** (`132/132`) · **`0` `NOT_YET_EXTRACTED`** · `8` `PARTIALLY_EXTRACTED`.

### 2.2 Tài liệu PDF gốc (`docs/content/PUBLICATION-MANIFEST.json` — `141` mục / `140` tệp unique)
- **`139` `APPROVED_PUBLIC`** (tổng **`234.57 MiB`**, `245,969,066` bytes; tối đa **`17.79 MiB`** / `it3180-mat-064`; `0` PII sót lại):
  - `114` `raw_clean` (`piiStatus: CLEAN`)
  - `17` sanitized derivative (`piiStatus: REDACTED_VERIFIED` — gỡ URL LMS có token/MOOC/LAN/browser-print/StuDocu footer/metadata)
  - `7` true-redacted derivative (`piiStatus: REDACTED_VERIFIED` — phá hủy glyph text + pixel vùng PII trên `it3190-mat-019`, `it3190-mat-020`, `it3180-mat-066`, `it3180-mat-072`, `it3180-mat-078`, `it3120-mat-001`, `it3120-mat-035`)
  - `1` offline DOCX → PDF derivative (`it3120-mat-013`, `piiStatus: REDACTED_VERIFIED`, render cục bộ font `Be Vietnam Pro`)
  - **Kiểm tra trực quan độc lập:** **`62 / 62` trang đạt `VISUAL_PASS`**, `0` PII sót lại ([MATERIALS-REDACTION-REPORT.md](./MATERIALS-REDACTION-REPORT.md)).
- **`1` `DUPLICATE_ALIAS`:** `it3180-mat-069` → ánh xạ sang bản canonical `it3180-mat-060`.
- **`1` `LOCAL_ONLY`:** `it3120-mat-019` (chứa bài viết tay sinh viên trang `3–14`, `0` pack ref còn trỏ trực tiếp) — đề thi sạch trang `1–2` được phục vụ qua `it3120-mat-038` (**Jaccard `1.000`**; [MATERIAL-SOURCE-MAPPING.md](./MATERIAL-SOURCE-MAPPING.md)).

> **Tuyên bố pháp lý trung thực:** Trong `141` tài liệu gốc có **`0 / 141` tài liệu mang giấy phép mở toàn văn (open-license)** (bao gồm `3` tệp có nguồn gốc StuDocu đã được sanitize/true-redact watermark/footer). Toàn bộ `139` PDF phục vụ trên Cloudflare Workers Static Assets được phát hành theo **ủy quyền tường minh của Chủ dự án lúc `2026-12-09T20:00:00+07:00`** ([OWNER-AUTHORIZATION-REQUIRED.md](../deployment/OWNER-AUTHORIZATION-REQUIRED.md), [PUBLICATION-FINAL-REPORT.md](./PUBLICATION-FINAL-REPORT.md)). **Tuyệt đối `0` tệp PDF/DOCX thô hay `.sanitized-materials/` được lưu trên GitHub public repository `yuhmad/Exam-Studio`.** Quy trình gỡ bỏ khẩn cấp từng tài liệu có sẵn tại [ROLLBACK-RUNBOOK.md](../deployment/ROLLBACK-RUNBOOK.md).

---

## 3. Kiểm chứng chất lượng & Smoke Test Production

### 3.1 Wave P7 — Pre-Deploy Quality Gates (PASS toàn bộ)
- `npm run typecheck` → exit **`0`** (`0` lỗi TypeScript strict).
- `npm run lint` → exit **`0`** (`0` lỗi, `4` cảnh báo `react-refresh/only-export-components` lành tính).
- `npm run validate:content` → exit **`0`** (`0` lỗi, `0` cảnh báo, `0` broken source refs, `0` exam contamination, đã bao gồm math + PII/path gate).
- `node scripts/audit_content_quality.mjs` → exit **`0`** (`ERROR=0`, `16` expected legacy duplicate pairs deduped trong Auto Mock).
- `npm run test` (Vitest) → exit **`0`** (**`10 / 10` files, `140 / 140` tests PASS**).
- `npm audit --omit=dev` → exit **`0`** (**`0` production vulnerabilities**, `zod@4.6.7`).
- `node scripts/check-dist-hygiene.mjs` → exit **`0`** (`870/20,000` files, `277.16 MiB`, max `17.79 MiB`, **`0` errors, `0` warnings**).
- `npm run cf:deploy:dry-run` → exit **`0`**.

### 3.2 Wave P9 — Live Production Smoke Tests (`https://exam-studio.exam-studio.workers.dev`)
Xem chi tiết tại [PRODUCTION-SMOKE-TEST-REPORT.md](./PRODUCTION-SMOKE-TEST-REPORT.md) và `17` ảnh chụp thực tế tại `docs/evidence/screenshots-v11-prod/`:
- **Runtime sạch:** `0` console error, `0` page error, `0` failed network request, `0` HTTP `>= 400` ngoài dự kiến.
- **Tài liệu PDF live:**
  - PDF lớn nhất (**`17.79 MiB`**, `it3180-mat-064`): tải & render thành công trong **`4,562 ms`** (single `GET 200 OK`).
  - PDF true-redacted **`it3180-mat-072` trang 31:** **`0 / 4`** footer token sót lại, **`email = False`**.
  - Duplicate alias **`it3180-mat-069 → it3180-mat-060`:** mở đúng PDF canonical.
  - Tài liệu khóa **`it3120-mat-019` (`LOCAL_ONLY`):** **`0` network fetch** tới `mat-019`; đề sạch chuyển tiếp qua **`it3120-mat-038`** hoạt động bình thường.
- **Hiển thị toán học & UML:** `#sec-formulas` đạt **`0` `.katex-error`**, **`0` raw LaTeX leak**, **`5 / 5` PO tokens** render trong `.katex`; **`5 / 5` mẫu UML IT3120** giữ nguyên văn.
- **Bảo mật & định tuyến Worker:** **`5 / 5`** direct navigate tới asset thiếu trả `404 text/plain`; **`26 / 26`** negative security `HEAD` probes trả `404 text/plain`.
- **Responsive:** **`24 / 24`** tổ hợp viewport/màn hình đạt **`0px`** overflow ngang.

---

## 4. Rủi ro tồn đọng & Disclosure trung thực

1. **Safari / iOS Safari (`NOT_RUN`):** Playwright WebKit `27.2` (`webkit-2388`) vẫn crash `SIGSEGV` (`Segmentation fault: 11`) trên `macOS 26.0.1 arm64` ở cả 2 chế độ headless (`JSC_useJIT=0`) và headed trước khi mở trang; native `Safari.app 26.0.1` chưa bật `AllowRemoteAutomation`. **Không** tuyên bố đạt kiểm thử tự động Safari/WebKit; chủ dự án nên chạy checklist tay 7 bước ngay trên `https://exam-studio.exam-studio.workers.dev` tại [BROWSER-COMPATIBILITY-REPORT.md](./BROWSER-COMPATIBILITY-REPORT.md) §5.
2. **4 dev-only advisories (`ZERO_REFS_IN_DIST`):** `vitest@3.2.7` / `tinypool@1.1.1` / `@vitest/mocker@3.2.7` có `4` lỗ hổng chỉ trong `devDependencies` (không có patch trên nhánh `3.x`, hoàn toàn không bundle vào `dist/`). Runtime prod (`npm audit --omit=dev`) có **`0` lỗ hổng**. Theo dõi nâng cấp trong **`v1.1.1`** ([SECURITY-FINAL-REPORT.md](./SECURITY-FINAL-REPORT.md), `ADR-011`).
3. **Header `x-content-type-options: nosniff` lặp lại vô hại trên `/materials/*`:** Cloudflare/response `_headers` phát sinh giá trị `nosniff` trùng lặp trên tuyến `/materials/*`; không ảnh hưởng bảo mật hay trình duyệt (trình duyệt vẫn áp dụng nghiêm ngặt `nosniff`).
4. **`displayTitle` biệt danh nhỏ trên `it3180-mat-072`:** Nhị phân PDF, public URL và canvas render đều **`0` PII**; chuỗi `displayTitle` trong danh mục được giữ nguyên theo chỉ thị `D1 unchanged` của Chủ dự án và có thể chỉnh sửa bất kỳ lúc nào theo [MAINTENANCE-GUIDE.md](../deployment/MAINTENANCE-GUIDE.md).
5. **Native Workers Static Assets `200 OK` không kèm `Accept-Ranges`:** Tệp PDF phục vụ qua Static Assets trả `200 OK` thay vì `206 Partial Content`. Thực nghiệm trên desktop Chrome xác nhận tệp lớn nhất `17.79 MiB` tải trọn vẹn trong **`4.56 s`** qua 1 request `GET`; nếu cần streaming theo byte range cho mạng di động yếu trong tương lai, có thể nâng cấp sang Option A (Cloudflare R2) theo [CLOUDFLARE-DEPLOY.md](../deployment/CLOUDFLARE-DEPLOY.md).
