# Executive Summary — Exam Studio v1.1.0 Integration Release

- **Final Status Protocol:** **`EXAM_STUDIO_V1_1_PRODUCTION_READY_AWAITING_AUTHORIZATION`**
- **Ngày hoàn tất (UTC):** `2026-12-09`
- **Nhánh tích hợp:** `release/v1.1.0-integration` *(chưa gộp lên `main`, chưa gắn tag phát hành chính thức `v1.1.0`, chưa tạo remote/push GitHub, chưa deploy live)*
- **Production URL:** *Chưa triển khai (`null` — `liveDeployed: false`, chờ chủ dự án phê duyệt `G-F6` & `G-F7`)*
- **Gói bàn giao review:** `/Users/huy/Desktop/Exam-Studio-v1.1-Final-Integration-Review.zip` *(kèm `FINAL-COMMIT-SHA.txt`, `ZIP-MANIFEST.json` và tệp `.sha256` bên ngoài repo)*
- **Môi trường local được bảo toàn:** Vite dev server hiện hữu (`PID 70476`) không bị dừng; 3 thư mục tài liệu gốc (`CNPM IT3180/`, `ML&DM IT3190/`, `PTTKHT IT3120/`) và 2 repo DB Studio tham chiếu giữ nguyên **READ-ONLY** (`0` tệp raw trong Git/`dist/`/ZIP).

---

## 1. Release Gate Matrix (`G-F0` – `G-F7`)

| Gate | Hạng mục | Trạng thái | Bằng chứng chính |
| :---: | :--- | :---: | :--- |
| **G-F0** | Preflight & Safe Merge (`Swarm A 4f47293` + `Swarm B 697030d`) | **`PASS`** | Merge commit `05edfb4` (**0 xung đột**, 0 chỉnh sửa cưỡng bức), `1,185/1,185` ID v1.0.0 bảo toàn, `0` sai lệch trên toàn bộ chỉ số runtime ([INTEGRATION-REPORT.md](./INTEGRATION-REPORT.md), [GIT-INTEGRATION-EVIDENCE.md](./GIT-INTEGRATION-EVIDENCE.md)) |
| **G-F1** | Inline Original Exam Viewer (desktop split-view + mobile overlay) | **`PASS`** | Đóng mặc định (`isOpen=false`), `1,579` `Xem đề gốc` + `28` `Xem tài liệu tham khảo`, `EXAM_LOCKED` khi đang thi thử, RFC 9110 `206` Range + `zeroDuplicateFullFetch: true`; đã sửa & tái kiểm chứng P2 #1 (`×` ghim cố định, `clippedCount=0`) & P2 #2 (bỏ từ kỹ thuật `"IndexedDB"` cho người học) ([ORIGINAL-EXAM-VIEWER-REPORT.md](./ORIGINAL-EXAM-VIEWER-REPORT.md)) |
| **G-F2** | Content & Grading Policy + Canonical Mock Dedupe + Cheat Sheet Stats | **`PASS`** | 4 nhãn tiếng Việt chuẩn, Practice mặc định `VERIFIED`, Auto Mock chỉ lấy `VERIFIED` + gộp 16 cặp trùng cũ (`135 / 937 / 419 = 1,491`), đóng băng snapshot lịch sử thi thử (`buildReportFromSnapshot()`), IT3190 Cheat Sheet `12/12` chương `> 0` (tổng `63`) ([CONTENT-GRADING-POLICY.md](./CONTENT-GRADING-POLICY.md), [CONTENT-FINAL-SUMMARY.json](./CONTENT-FINAL-SUMMARY.json)) |
| **G-F3** | Security (`zod@^4.6.7`), Global KaTeX Remediation & Hygiene | **`PASS`** | `npm audit --omit=dev` **`0` lỗ hổng** (`zod@4.6.7`; dev-only `vitest@3.2.7` được giữ nguyên & công bố minh bạch theo `ADR-011`); `88` view sống (`2,811` `.katex`, `0` `.katex-error`, `0` raw LaTeX leak), `32/32` ký hiệu UML IT3120 nguyên vẹn ([SECURITY-DEPENDENCY-REPORT.md](./SECURITY-DEPENDENCY-REPORT.md), [MATH-RENDERING-AUDIT.md](./MATH-RENDERING-AUDIT.md), [REMEDIATION-REPORT.md](./REMEDIATION-REPORT.md)) |
| **G-F4** | Release Qualification (CLI, Chromium E2E, DOM Math, P2 Re-verify) | **`PASS`** *(Chrome only — xem §2.5)* | Pass 0 CLI **`11/11 PASS`**, Vitest **`10/10` file / `139/139` test**, Chrome `159.0.8154.59` **`55 passed / 0 failed / 19 skipped`**, P2 re-verify `7/7` + `REG-004/005` PASS, `29/29` PNG kiểm tra PIL hợp lệ ([FINAL-TEST-REPORT.md](./FINAL-TEST-REPORT.md), [UX-REGRESSION-METRICS.json](./UX-REGRESSION-METRICS.json)) |
| **G-F5** | Cloudflare Workers Static Assets, 404 Worker & Hygiene Scripts | **`PASS`** *(dry-run)* | `npm run build` (`2,432` modules, `3.23s`), `check-dist-hygiene.mjs` (`731/20,000` files, `42.58 MiB` / `44,650,551 B`, max `5.73 MiB`, `approvedPdfs=0`, `0` WARN), `worker/index.ts` strict non-HTML `404` (`11/11` assertions), `wrangler deploy --dry-run` exit `0` (`740` entries, `3.10 KiB` / `1.29 KiB` gz) ([BUILD-AND-DEPLOY-REPORT.md](./BUILD-AND-DEPLOY-REPORT.md), [CLOUDFLARE-DEPLOY.md](../deployment/CLOUDFLARE-DEPLOY.md)) |
| **G-F6** | Publication Rights & Privacy Sign-Off | **`BLOCKED_AWAITING_AUTHORIZATION`** | `PUBLICATION-MANIFEST.json` (`sha256: f3a4e8a9e539b4d86841b293ed1e4c870bc8405d4a1b8802afc2b905f9a30770`) giữ default-deny: **`0/141` `APPROVED_*`** (`132` `PENDING_OWNER_REVIEW` [`110` CLEAN + `22` `NEEDS_MANUAL_REVIEW`], `8` `HOLD_PRIVACY`, `1` `DUPLICATE_ALIAS`) ([OWNER-AUTHORIZATION-REQUIRED.md](../deployment/OWNER-AUTHORIZATION-REQUIRED.md)) |
| **G-F7** | Live Cloudflare Production Deploy & GitHub Remote Push | **`BLOCKED_AWAITING_AUTHORIZATION`** | `wrangler whoami` = `NOT_AUTHENTICATED` (`account_id` để trống), chưa chốt phương án R2/thẻ thanh toán nếu chọn Option A, và chưa có xác nhận visibility cho `StayCooI/Exam-Studio` |

> **Lưu ý trung thực về trình duyệt & phát hành:** Báo cáo này **KHÔNG** tuyên bố đạt kiểm thử trên Safari/WebKit (Playwright WebKit `27.2` gặp `ENV_CRASH / SIGSEGV` trên `macOS 26.0.1 arm64`; native `Safari.app 26.0.1` ở trạng thái `NOT_RUN` do `AllowRemoteAutomation` đang tắt) và **KHÔNG** có live deployment cho tới khi chủ dự án hoàn tất `G-F6` & `G-F7`.

---

## 2. Tóm tắt kết quả từng Wave

### 2.1 Wave F0 — Preflight & Safe Merge (`05edfb4`)
- Ghép `--no-ff` hai nhánh hoàn toàn tách biệt (`main @ 4f47293` — 49 tệp UX redesign; `feature/content-completion @ 697030d` — 101 tệp nội dung/hình ảnh/báo cáo; merge-base v1.0.0 `498a842`): **`0` merge conflict**, `0` code override.
- Tạo đầy đủ nhánh + annotated tag rollback (`checkpoint/v1.1-swarm-a-ux` → `4f47293`, `checkpoint/v1.1-swarm-b-content` → `697030d`), giữ nguyên `checkpoint/v1.0.0-pre-ux-redesign` (`498a842`), `main`, `feature/content-completion`, và worktree B (`/Users/huy/.gemini/antigravity/worktrees/Exam Web/content_completion_swarm`).
- Đối khớp trực tiếp **0 sai lệch** trên toàn bộ chỉ số nội dung runtime (`public/packs/`, `packVersion: 1.1.0`, `schemaVersion: 1.0.0`; `src/data/` chỉ chứa fixture `smoke-pack.ts`):
  - **IT3190 (ML&DM):** `141` câu (`123` nguồn / `18` tự biên soạn) · **`135` `VERIFIED` (`95.74%`)** · `3P / 2C / 1U` · `5` đề (`0/5/0`) · `14` bài (`42/42 V` self-check) · `77` flashcards · `2` cheat sheet (`63` mục) · `11` hình (`1.43 MiB`).
  - **IT3180 (CNPM):** `1,003` câu (`1,003` nguồn / `0` tự biên soạn) · **`943` `VERIFIED` (`94.02%`)** · `38P / 6C / 16U` · `19` đề (`15/4/0`) · `16` bài (`48/48 V` self-check) · `84` flashcards · `3` cheat sheet (`39` mục) · `168` hình (`9.26 MiB`).
  - **IT3120 (PTTKHT):** `463` câu (`458` nguồn / `5` tự biên soạn) · **`429` `VERIFIED` (`92.66%`)** · `26P / 6C / 2U` · `18` đề (`14/2/2`) · `14` bài (`28/28 V` self-check) · `84` flashcards · `2` cheat sheet (`29` mục) · `321` hình (`16.01 MiB`).
  - **Tổng cộng:** **`1,607` câu** (`1,584` nguồn / `23` tự biên soạn; `1,445` single / `125` multi / `37` TF) · **`1,507` `VERIFIED` (`93.78%`)** · **`67` `PROVISIONAL` · `14` `CONFLICTING` (`[]`) · `19` `UNVERIFIED` (`[]`)** · **`42` đề/quiz (`29` `COMPLETE`, `11` `PARTIAL`, `2` `EXCERPT`)** · **`44` bài học (`118/118 V` self-check)** · **`245` flashcards** · **`131` mục Cheat Sheet (`7` bảng)** · **`500` hình (`26.70 MiB`, `0` thiếu tham chiếu)**.
  - **Độ phủ nguồn (ledger v1.1 chuẩn `docs/swarm-b/SOURCE-COVERAGE-LEDGER-FINAL.json`):** **`93.9%` full** (`124/132` actionable) · **`100.0%` touched** (`132/132`) · **`0` `NOT_YET_EXTRACTED`** · `8` `PARTIALLY_EXTRACTED`. *(Tệp `docs/audit/SOURCE-COVERAGE-LEDGER.json` v1.0.0 được giữ nguyên `85.6% / 95.5% / 6 NOT_YET` để bảo toàn `materialDispositions` đã thẩm định.)*
  - **Tương thích v1.0.0 (`498a842`):** **`1,185/1,185` (`100%`) ID bảo toàn** (`0` xóa/đổi tên, `+422` câu mới, `409` câu gốc cập nhật).

### 2.2 Wave F1 — Original Exam Viewer (`ADR-008` + P2 #1 & #2)
- Xây dựng `sourceViewer.ts`, `scrollLock.ts`, `SourceTriggerButton`, `InlineSourceViewer`, `SourceViewerSplitLayout` và tái sử dụng `PdfViewer` trên 4 bề mặt (Practice, Original Exam Reader, Mistakes, post-submit Mock Review).
- Panel **đóng mặc định** (`isOpen` không bao giờ persist); tỷ lệ chia cột lưu theo viewport bucket (`exam-studio.sourceViewerSplit.v1`). Trên `1,607` câu hỏi pre-check: **`1,579` `Xem đề gốc`**, **`28` `Xem tài liệu tham khảo`**, `0` nhãn/bbox giả, ẩn nút khi không có PDF khả dụng.
- Active closed-book Mock áp `EXAM_LOCKED` (`0` source trigger trong khi làm bài; chỉ mở trong tab `review` sau nộp bài). Live PDF.js kiểm chứng `GET /local-materials/it3190-mat-015` → RFC 9110 `206 Partial Content`, chuyển trang cùng PDF `ck211-002 → ck211-008` đạt `zeroDuplicateFullFetch: true` (`full200: 1→1`, `totalRequests: 2→2`).
- **Hoàn tất fix & tái kiểm chứng P2:**
  - **P2 #1:** Ghim nút đóng desktop `×` (`[data-source-close]`) cố định góc phải hàng tiêu đề `.es-sv-pane-bar` + cho phép compact toolbar tự xuống dòng — kiểm tra hình học live trên `1440×900` (`556px` mặc định, `380px` tối thiểu, `778px` mở rộng) và `1280×720` (`519px`): **`closeInside = true`**, **`12/12` controls hiển thị đủ**, **`clippedCount = 0`**, **`pageOverflowPx = 0`**. Mobile `390×844` hiển thị đúng `1` nút `Quay lại câu hỏi`, `overflowPx = 0`.
  - **P2 #2:** Loại bỏ hoàn toàn từ kỹ thuật `"IndexedDB"` trong thông báo restricted PDF panel hướng người học (chuyển sang tiếng Việt tự nhiên).

### 2.3 Wave F2 — Content & Grading Policy (`ADR-009`, `ADR-010`)
- Chuẩn hóa **4 nhãn tiếng Việt** toàn app: `Đã xác minh`, `Đáp án tham khảo`, `Đáp án còn mâu thuẫn`, `Chưa đủ dữ kiện`.
- **Practice:** mặc định lọc `VERIFIED` (`countActiveFilters = 0`), mở rộng tự động khi mở deep-link `?q=<non-verified>`, `BOOKMARKED` hoặc `IN_MISTAKES`.
- **Auto Mock:** khóa chặt **`VERIFIED`-only** (gỡ bỏ công tắc `includeProvisional`), hiện banner thiếu hụt `mock-shortfall-banner` vô hiệu hóa nút Start với lựa chọn tường minh thay vì tự bù câu. Áp dụng khử trùng **16 cặp trùng chính xác cũ** (`canonicalDuplicates.ts`, chỉ trong Auto Mock): quỹ `VERIFIED` chuẩn hóa **`135` IT3190 · `937` IT3180 `(-6)` · `419` IT3120 `(-10)` = `1,491` câu** (toàn ngân hàng giữ đủ `1,607` ID / `1,507` `VERIFIED`).
- **Bảo toàn lịch sử thi thử cũ:** `buildReportFromSnapshot()` đóng băng `attempt.snapshot` qua **`105` câu gốc đổi `correctOptionIds` / `220` câu tăng `answerContractVersion: 1 → 2`** (`0` `VERIFIED → VERIFIED` flip; `3` hạ cấp trung thực từ `VERIFIED`: `it3180-q-m67-017`, `it3180-q-lms-185`, `it3120-q-ck242k5-008`), kèm tùy chọn chỉ-đọc so sánh đáp án mới nhất.
- **Original Exam & Cheat Sheet stats:** `getEffectiveExamCompleteness()` ngăn đề thiếu câu (`actual < expected`) mang nhãn `Đủ đề`; gỡ hậu tố `" — Một phần"` cũ trên `it3120-exam-20211-final` (`40/40 COMPLETE`); sửa tổng hợp `csEntriesByChapter` trong `scripts/generate-content-reports.mjs` & `CheatSheetPage.tsx` — **`IT3190` đạt `12/12` chương `> 0` tổng `63` mục** (`IT3180` `9/9` = `39`; `IT3120` `8/10` = `29`; tổng `131`).

### 2.4 Wave F3 — Global Math Remediation, Hygiene & Security (`ADR-011`, `ADR-012`)
- **Bảo mật dependency:** nâng `zod@^4.6.7` (gỡ `GHSA-mrhx-c7xc-m3w5`, high, CVSS 7.5, CWE-770) → `npm audit --omit=dev` đạt **`0` lỗ hổng** trên 19 prod deps. `vitest@3.2.7` / `@vitest/ui@3.2.7` (chỉ dev-only, không bundle vào `dist/`, `4` advisory dev-only gồm `2` critical & `2` moderate cần nâng semver-major `vitest@5.1.2`) được giữ nguyên có chủ đích và công bố minh bạch trong [SECURITY-DEPENDENCY-REPORT.md](./SECURITY-DEPENDENCY-REPORT.md) *(cập nhật đánh giá cuối Wave P6.2: [SECURITY-FINAL-REPORT.md](./SECURITY-FINAL-REPORT.md))*.
- **Render toán KaTeX toàn cục:** bổ sung `wrapDisplayLatex()` / `wrapMathSymbol()` trong `MathText.tsx` kèm bộ chặn nghiêm ngặt ký pháp UML `IT3120`, vá 9 shard JSON hiển thị/toán/văn phong (`0` thay đổi số câu, trạng thái hay `correctOptionIds`), và tích hợp rule math + PII/path vào `scripts/validate-content.mjs`.
- **Quét DOM trực tiếp độc lập (`after-math-dom.json`):** **`88` live views**, **`2,811` `.katex`**, **`0` `.katex-error`**, **`0` `#cc0000` fallback**, **`0` raw LaTeX leaks**, **`0` dấu `$` lệch cặp**. Bài repro PO `it3190-les-01-ml-intro-overfitting`: `.katex` **`66 → 76`**, raw hits `#sec-formulas` **`5 → 0`** (đủ `5/5` token PO, giữ nguyên dấu ngoặc nhọn `D = \{x_i\}`). **`32/32` IT3120 UML `definitions[].symbol` giữ nguyên văn**; IT3180 `$ git branch dev` giữ nguyên văn.

### 2.5 Wave F3.4 — Browser Compatibility
| Trình duyệt / Engine | Môi trường | Trạng thái | Ghi chú |
| :--- | :--- | :---: | :--- |
| **Google Chrome `159.0.8154.59`** (Playwright Chromium) | `macOS 26.0.1 arm64` | **`PASS`** | **`55 passed / 0 failed / 19 skipped`** (filter desktop/mobile có chủ đích); tái kiểm chứng P2 #1/#2/#3 pass (`7 passed / 7 skipped / 0 failed` + `REG-004/005` `1 passed` sau bổ sung chờ `.es-qc-stem`); `0` lỗi console/page/HTTP `>= 400` |
| **Playwright WebKit `27.2`** (`webkit-2388`) | `macOS 26.0.1 arm64` | **`ENV_CRASH / NOT_VERIFIED`** | `browserContext.newPage()` thoát bằng `Segmentation fault: 11` (`SIGSEGV`) trong `webkit-2388/pw_run.sh` trước khi mở URL *(tái xác nhận Wave P6.3 ở cả `headless` + `JSC_useJIT=0` và `headless: false`)* |
| **Native `Safari.app 26.0.1`** | `macOS 26.0.1 arm64` | **`NOT_RUN`** | `com.apple.Safari AllowRemoteAutomation` đang tắt; đính kèm checklist test tay 7 bước cho URL Cloudflare thực tế trong [BROWSER-COMPATIBILITY-REPORT.md](./BROWSER-COMPATIBILITY-REPORT.md) §5 |

### 2.6 Wave F4 — UX Regression Delta (`UX-REGRESSION-METRICS.json`, mẫu `it3190-q-ck211-002`)
- **Điểm bắt đầu thân câu hỏi `y`:** **`124px`** desktop `1440×900` & laptop `1280×720` *(ngưỡng `<= 150px`)*; **`148px`** mobile `390×844` & `375×667` *(ngưỡng `<= 160px`)*.
- **Phần tử tương tác above-the-fold (Practice):** **`22` phi-nguồn** *(ngưỡng `<= 22`)* / **`23` tổng cộng** *(ngưỡng `<= 23` theo `ADR-008` Option B cho `+1` `[data-source-trigger]`)* · **Badges:** **`0`** *(ngưỡng `<= 4`)* · **Sidebar:** `6` link / `372.5px` *(ngưỡng `<= 720px`)*.
- **Overflow ngang:** **`0px`** trên mọi viewport (cả closed, split-view desktop/laptop, mobile fullscreen overlay `390×844` & `375×667`).
- **Tồn đọng nhỏ không chặn:** `4` cảnh báo ESLint lành tính `react-refresh/only-export-components` (`MathText.tsx` ×3, `SourceViewerSplitLayout.tsx` ×1) và trạng thái WebKit/Safari ở §2.5.

### 2.7 Wave F5 — Cloudflare Workers Static Assets (`ADR-013`)
- `Option B+` khả thi kỹ thuật cho tệp PDF sau khi duyệt (`140` tệp nguồn unique, kích thước tối đa **`18.61 MiB < 25 MiB`** giới hạn asset Cloudflare; riêng `.docx` `it3120-mat-013` bị script PDF-only loại trừ).
- `wrangler.jsonc` + `worker/index.ts` (`not_found_handling: "none"`): asset khớp file phục vụ trực tiếp (**0 Worker invocation**); mọi đường dẫn thiếu (`/materials/*`, `/packs/*`, `/figures/*`, `/assets/*`, `/local-materials/*`, đuôi nhị phân/dữ liệu) trả strict **`404 text/plain; charset=utf-8`** (`nosniff`, `no-store`) — đã kiểm chứng `11/11` assertion + static HTTP `404` probe.
- Bản build `dist/` cuối sau P2: **`731 / 20,000` tệp**, **`42.58 MiB` (`44,650,551 B`)**, tệp lớn nhất `5.73 MiB` (`packs/it3180/questions.json`), **`approvedPdfs = 0`**, **`0` error / `0` WARN**; `stage-static-materials.mjs` (DRY_RUN) `eligible = 0 / 141`; `npm run cf:deploy:dry-run` exit `0` (`740` entries, `Total Upload: 3.10 KiB / gzip: 1.29 KiB`, binding `env.ASSETS`).

---

## 3. Quyết định cần Chủ dự án phê duyệt để mở khóa `G-F6` & `G-F7`

Chi tiết từng `materialId` và bước thực thi nằm tại [OWNER-AUTHORIZATION-REQUIRED.md](../deployment/OWNER-AUTHORIZATION-REQUIRED.md):

1. **Ký duyệt quyền công bố & quyền riêng tư (`G-F6` — `docs/content/PUBLICATION-MANIFEST.json` hiện `0/141` `APPROVED_*`):**
   - `110` tệp `PENDING_OWNER_REVIEW / CLEAN`: quyết định nhóm `APPROVED_PUBLIC` hay giữ `LOCAL_ONLY`.
   - `22` tệp `PENDING_OWNER_REVIEW / NEEDS_MANUAL_REVIEW`: rà soát theo [PUBLICATION-CHECKLIST.md](../deployment/PUBLICATION-CHECKLIST.md) (gồm `11` URL LMS có attempt/token, `2` URL MOOC, `1` watermark StuDocu, `14` cờ ảnh chưa OCR).
   - `8` tệp `HOLD_PRIVACY`: redact PII hoặc giữ `LOCAL_ONLY` cho `7` tệp; **tuyệt đối `DO NOT PUBLISH`** `it3120-mat-019`.
   - `1` tệp `DUPLICATE_ALIAS`: giữ nguyên không xuất bản trùng.
   - Phê duyệt nội dung phái sinh từ nguồn `HOLD_PRIVACY` (`6` câu hỏi `it3180` chỉ dẫn từ nguồn hold & `3` đề `PARTIAL`).
2. **Xác thực Cloudflare (`G-F7`):** chạy `npx wrangler login` hoặc cung cấp `CLOUDFLARE_API_TOKEN` (scoped) + `CLOUDFLARE_ACCOUNT_ID` (hiện `NOT_AUTHENTICATED`).
3. **Chọn mô hình hosting PDF gốc (`G-F7`):**
   - **Option B (mặc định an toàn nhất, 0 thẻ):** pure Workers Static Assets (`0` PDF gốc được host; người dùng nạp PDF cá nhân cục bộ trên trình duyệt).
   - **Option B+ (0 thẻ, giới hạn `<= 25 MiB`/PDF):** stage các PDF đã duyệt & sạch PII (SHA-keyed) vào `dist/materials/` bằng `node scripts/stage-static-materials.mjs --execute --confirm-rights`.
   - **Option A (cần thẻ thanh toán kích hoạt Cloudflare R2):** Workers Static Assets + R2 bucket (hỗ trợ native HTTP `206` Range).
4. **Phê duyệt GitHub remote & phát hành Git (`G-F7`):** xác nhận visibility (`private` vs `public`) cho `StayCooI/Exam-Studio` (CLI `gh` đã đăng nhập `StayCooI`, hiện `0` remote, chưa push), xác nhận merge `release/v1.1.0-integration` → `main` và gắn tag chính thức `v1.1.0`.
5. *(Khuyến nghị trước public launch)* Thực hiện checklist kiểm tra tay 5 phút trên native `Safari.app 26.0.1` trong [BROWSER-COMPATIBILITY-REPORT.md](./BROWSER-COMPATIBILITY-REPORT.md).
