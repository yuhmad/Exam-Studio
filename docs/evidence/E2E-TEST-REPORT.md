# Exam Studio v1.0.0 — Wave 6 End-to-End Verification & Screenshot Report (`W6-RUN-E2E`)

- **Ngày thực thi:** `2026-12-09 05:11 +07`
- **Tác nhân thực hiện:** `dbstudio-auditor` (`#113`)
- **Phạm vi kiểm tra:** Toàn bộ ứng dụng production (`dist/` sau `npm run build`, gồm đủ **27/27** shards của `it3190`, `it3180`, `it3120` sau khi đóng toàn bộ `P1` Wave 4 `#111`/`#112`/`#116`)
- **Môi trường trình duyệt:**
  - **Chromium engine:** System `Google Chrome 159.0.8154.59` (`/Applications/Google Chrome.app/Contents/MacOS/Google Chrome`, tự động detect qua `playwright.config.ts`), chạy tuần tự `--workers=1` (an toàn RAM trên Apple M1 Pro `16 GiB`).
  - **WebKit engine:** **Không có cached Playwright WebKit binary** trên máy (`~/Library/Caches/ms-playwright` và `~/.cache/ms-playwright` đều không tồn tại). Không tải hàng trăm MB nhị phân mới theo chỉ thị `#113`; chưa chạy smoke test WebKit và **không** suy diễn hay tuyên bố kiểm thử Safari gốc từ kết quả Chromium.
- **Kết luận tổng thể:** **PASS (0 failed / 0 app bugs trong `src/` / 0 console errors / 0 asset 404s / 18/18 mandatory screenshots verified)**

---

## 1. Tóm tắt cổng kiểm tra (Gate Summary)

| Hạng mục | Lệnh chạy | Kết quả | Thời gian | Ghi chú |
| :--- | :--- | :--- | :--- | :--- |
| Unit & Integrity Suite | `npm run test` (`vitest run`, post-`#116`) | **PASS (`6/6` files, `103/103` tests)** | `2.19s` | 0 skipped, 0 failed |
| Production Build | `npm run build` (`tsc --noEmit && vite build`, post-`#116`) | **PASS (`2,336` modules)** | `3.51s` | 0 TS errors, 0 raw PDFs/Office docs |
| Playwright E2E + Regressions | `npx playwright test tests/e2e/critical-flows.spec.ts tests/e2e/regressions.spec.ts --workers=1 --reporter=list` | **PASS (`34 passed`, `6 skipped`, `0 failed`)** | `47.9s` | `desktop-chromium` `20/20` + `mobile-chromium` `14/14` (`6` desktop-only skipped có chủ đích) |
| 18 Mandatory Screenshots | `npx playwright test --project=desktop-chromium tests/e2e/screenshots.spec.ts --workers=1 --reporter=list` | **PASS (`14/14 passed`, `0 failed`)** | `11.6s` | Sinh đủ `18/18` PNG (`3.82 MiB` tổng), đã kiểm toán `PIL` |
| E2E Lint & Strict Typecheck | `npx eslint --max-warnings=0 tests/e2e` + `npx tsc --noEmit --strict --noUncheckedIndexedAccess ... tests/e2e/*.ts` | **PASS (`0 errors`, `0 warnings`)** | `< 5s` | Không sửa bất kỳ file nào trong `src/` hay `public/packs/` |
| Handover Bundle Dry-Run | `node scripts/pack_handover.mjs --dry-run` | **PASS (`51` files staged, `5.27 MiB`)** | `< 1s` | `Missing req docs: 0`, `Policy violations: 0`, **`18/18` screenshots present** |

---

## 2. Kết quả Vitest Unit & Content Integrity (`103/103 PASS`)

| File test | Số test | Trạng thái | Thời gian |
| :--- | :---: | :---: | :---: |
| `tests/unit/css-contracts.test.ts` | `10 / 10` | PASS | `338ms` |
| `tests/unit/content-integrity.test.ts` | `22 / 22` | PASS | `365ms` |
| `tests/unit/storage.test.ts` | `8 / 8` | PASS | `133ms` |
| `tests/unit/components.test.tsx` | `12 / 12` | PASS | `190ms` |
| `tests/unit/engine.test.ts` | `18 / 18` | PASS | `22ms` |
| `tests/unit/utils.test.ts` | `33 / 33` | PASS | `17ms` |
| **Tổng** | **`103 / 103`** | **PASS** | **`2.19s`** |

*(Đã re-run lần 2 sau khi `W4-FIX-IT3190` `#116` hạ cánh: vẫn **6/6 files, 103/103 PASS** trong `2.19s`.)*

---

## 3. Kiểm toán Production Build (`dist/`)

- **Build command:** `npm run build` (`tsc --noEmit && vite build`) — Vite `v6.4.6`, **`2,336` modules**, **`✓ built in 3.51s`**.
- **Tổng dung lượng `dist/`:** `684` files, **`36.98 MiB`**
  - `dist/packs/**/*.json`: **`27 / 27` shards** (`7.71 MiB`)
  - `dist/figures/**/*`: **`460` files** (`23.84 MiB`)
  - Raw PDF / Office binaries (`.pdf`, `.doc`, `.docx`, `.ppt`, `.pptx`, `.xls`, `.xlsx`): **`0` files**
- **Cô lập `pdfjs-dist` (Lazy-Only):**
  - `dist/index.html` references `pdfjs`: **`[]` (0)**
  - Static JS import tới `pdfjs-Be6aZI0i.js`: **DUY NHẤT `MaterialViewerPage-Cgx66aFb.js`** (`pdfjs-Be6aZI0i.js` tự nạp `pdf.worker.min-CIqJB0yW.mjs`).
  - Tham chiếu duy nhất trong `index-DSKZ8Pro.js` là bảng chuỗi đường dẫn preload động `__vitePreload` của Vite (`["assets/MaterialViewerPage-Cgx66aFb.js","assets/pdfjs-Be6aZI0i.js",...]`), không có static `import` khi vào `/` hay các trang luyện tập/thi thử.
- **Kiểm tra leak `localhost` / `127.0.0.1`:**
  - `0` trong app chunks (`index`, `PracticePage`, `MockExam*`, `LibraryPage`, `MaterialViewerPage`, `SettingsPage`, ...).
  - Duy nhất `react-vendor-BYMoU_K9.js` chứa chuỗi base URL nội bộ mặc định của `react-router` (`new URL("http://localhost")` không có port, không phải dev proxy leak).
- **Top chunks chính (`dist/assets/`):**
  - `pdf.worker.min-CIqJB0yW.mjs`: `1,271.92 kB` (lazy worker)
  - `pdfjs-Be6aZI0i.js`: `449.71 kB` │ gzip `135.11 kB` (chỉ nạp khi mở `MaterialViewerPage`)
  - `react-vendor-BYMoU_K9.js`: `263.61 kB` │ gzip `83.71 kB`
  - `katex-DkaDG2PN.js`: `261.81 kB` │ gzip `77.88 kB`
  - `index-DSKZ8Pro.js`: `138.66 kB` │ gzip `38.59 kB`
  - `index-Dc4a7TSj.css`: `104.62 kB` │ gzip `27.74 kB`
  - `dexie-C1s-naok.js`: `99.65 kB` │ gzip `32.60 kB`
  - `PracticePage-DkkHbmcx.js`: `60.95 kB` │ gzip `17.67 kB`
  - `MaterialViewerPage-Cgx66aFb.js`: `59.67 kB` │ gzip `16.56 kB`
  - `SettingsPage-C7kj5Wlz.js`: `49.81 kB` │ gzip `13.66 kB`
  - `MockExamPage-TJC0qy7Y.js`: `43.78 kB` │ gzip `11.42 kB`
  - `MockExamRunnerPage-C0GAmyIe.js`: `43.15 kB` │ gzip `12.32 kB`
  - `katex-C-EwFotM.css`: `30.25 kB` │ gzip `8.09 kB`

---

## 4. Chi tiết Playwright E2E & Anti-Regression (`34 passed, 6 skipped, 0 failed`)

Tất cả các test đều chạy kèm `attachRuntimeIssueCollector(page)` xác nhận **0 console errors**, **0 uncaught `pageerror`**, **0 failed network requests** (trừ `ERR_ABORTED` do `AbortController` khi chuyển route), và **0 HTTP `>= 400` asset failures** trên bản `vite preview` phục vụ `dist/` (`http://127.0.0.1:4173`).

### 4.1 Critical Flows (`tests/e2e/critical-flows.spec.ts` — 11 specs × 2 projects = `22/22 PASS`)

| ID | Kịch bản (§15) | Desktop `1440×900` | Mobile `390×844` |
| :--- | :--- | :---: | :---: |
| `CF-01` | Hub `/` 0 console/404 errors, 3 subject cards, zero SQL Lab scope leaks, `data-subject` isolation | PASS | PASS |
| `CF-02` | Bài học lý thuyết render KaTeX (0 `.katex-error`), nhảy đúng trang PDF gốc + nút `Quay lại` | PASS | PASS |
| `CF-03` | Practice `single_choice`, KaTeX, gợi ý tăng dần `1→2→3` (`ConfirmModal` mức 3), chấm đúng/sai, giữ nháp qua chuyển câu & reload | PASS | PASS |
| `CF-04` | Practice `multiple_choice` (`role="checkbox"`), không cho điểm khi chọn thiếu (`is-missed`), đúng khi khớp đủ | PASS | PASS |
| `CF-05` | `FigureViewer` sơ đồ UML/hình mở lightbox, zoom `+` / reset `100%`, `Escape` đóng & trả `body` scroll | PASS | PASS |
| `CF-06` | Chấm điểm trung thực: `CONFLICTING` (≥2 `.es-qc-conflict-card`) & `UNVERIFIED` **không** ghi vào `mistakes` | PASS | PASS |
| `CF-07` | Sổ tay lỗi sai (`Lưu ghi chú`, `Đánh dấu đã khắc phục` sống sót qua reload) tách biệt hoàn toàn với `Bookmarks` | PASS | PASS |
| `CF-08` | Thi thử tính giờ chống spoiler (`data-mode="exam"`), khôi phục reload (timer + đáp án), nộp bài qua `ConfirmModal`, báo cáo & tab xem lại | PASS | PASS |
| `CF-09` | Export backup JSON (`schemaVersion: 1`), `replace` import có `ConfirmModal` cảnh báo (test cả `Hủy` & `Ghi đè dữ liệu`), giữ theme Dark qua reload | PASS | PASS |
| `CF-10` | Chuyển môn `IT3190` ↔ `IT3180`: 0 rò rỉ bộ lọc tìm kiếm, câu hỏi, hay bookmark | PASS | PASS |
| `CF-11` | Nạp PDF cá nhân 2 trang vào IndexedDB + PDF.js `<canvas>` sống sót qua reload + deep-link catalog viewer reload *(lưu ý: `206 Range` `/local-materials/` chỉ kích hoạt ở dev server; `vite preview` phục vụ production build không chứa raw PDF)* | PASS | PASS |

### 4.2 Anti-Regression Suite (`tests/e2e/regressions.spec.ts` — `12 passed, 6 skipped, 0 failed`)

| ID | Kiểm tra chống hồi quy | Desktop `1440×900` | Mobile `390×844` |
| :--- | :--- | :---: | :---: |
| `REG-001` | Không flexbox collapse (`height > 20px`), `.scroll-region > *` có `flex-shrink: 0`, wheel scroll hoạt động | PASS | SKIP *(sweep desktop-only)* |
| `REG-002` | Collapse vs close tách biệt cho gợi ý & lời giải, giữ nguyên per-question qua Q1→Q2→Q1 | PASS | PASS |
| `REG-004/005` | Lọc 0 kết quả giữ nguyên độ rộng `.es-pr-stage`, `overflow-anchor: none`, không nhảy `scrollTop` | PASS | SKIP *(desktop flex check)* |
| `REG-006` | `IssueReportModal`, `QuestionJumpDrawer`, mobile nav drawer đóng & xóa `body.dataset.esScrollLocks` | PASS | PASS |
| `REG-007` | Viewport thấp `1280×600` (`≤ 620px`) unstick `.es-pr-actions` (`position: static`) | PASS | SKIP *(desktop 1280×600)* |
| `REG-008` | Đổi phương án sau khi kiểm tra xóa ngay verdict cũ & lưu `previousCheck` sống sót qua reload | PASS | PASS |
| `REG-009/010` | Thi thử đang chạy bật `ConfirmModal` khóa chuyển môn trên desktop Subject Switcher (`Hủy` giữ nguyên / `Vẫn rời` chuyển môn) | PASS | SKIP *(desktop sidebar switcher)* |
| `REG-021` | Cheat Sheet `@media print` ẩn `.es-sidebar.no-print` & mở khóa `body` overflow | PASS | SKIP *(chạy 1 lần desktop)* |
| Responsive 4× | Ma trận `1440×900`, `1280×800`, `768×1024`, `390×844` trên 8 route + 3 trang Stats: **0 horizontal overflow**, touch targets **`≥ 40px`** trên tablet/mobile | PASS | SKIP *(đã quét đủ 4 viewport)* |

### 4.3 Sửa lỗi test harness trong `tests/e2e/*.ts` (0 bug `src/`, 0 nới lỏng assertion)

Trong 2 lượt chạy đầu trước lượt cuối **100% xanh**, phát hiện và sửa 5 lỗi **thuần test-harness** trong `tests/e2e/` (không chỉnh sửa bất kỳ file nào trong `src/`):
1. `CF-08` & `screenshots.spec.ts`: đổi regex nút xác nhận modal nộp bài từ `/Nộp bài & xem kết quả/i` (modal expired) sang đúng label thật `/Xác nhận nộp bài/i` (`MockExamRunnerPage.tsx:1590`).
2. `REG-009/010`: đổi `expect(page.url()).toMatch(...)` (đọc đồng bộ) sang `await expect(page).toHaveURL(...)`.
3. `CF-09` / `CF-07` / `CF-10`: chờ IndexedDB `put` commit qua toast `Đã lưu vào mục Đánh dấu ôn lại` và bổ sung helper `readIndexedDbRecord` (`expect.poll`, không dùng `sleep`) trong `tests/e2e/helpers.ts` trước khi gọi `page.reload()` / `page.goto()` (tránh browser abort giao dịch IndexedDB đang in-flight khi hard-reload; riêng `CF-07` `textarea.onBlur` tự lưu với `showToastOnSave=false` ngay trước `onClick` nên poll trực tiếp `mistakes.personalNote` & `reviewStatus`).
4. `CF-07` (mobile): đổi `bmLinks.evaluateAll(...)` đồng bộ sang auto-retry `await expect(locator).toBeVisible()` / `toHaveCount(0)`.
5. `screenshots.spec.ts`: audit Python `PIL` phát hiện 6 ảnh chụp sớm khi lazy route/pack đang loading skeleton (`03–05` ~51 KiB, `09` 7.4 KiB, `10` 51.8 KiB, `16` 49.5 KiB). Đã bổ sung explicit locator waits chờ nội dung thật render xong (KPI/chương, thẻ Cheat Sheet + KaTeX, stage Flashcard + lật mặt sau SM-2, heading `MaterialViewerPage`) và chụp lại toàn bộ 18/18 PNG.

---

## 5. Kiểm toán 18 Screenshot bắt buộc (`docs/evidence/screenshots/`)

Kiểm tra tự động bằng Python `PIL` (valid `\x89PNG\r\n\x1a\n` header, `0 < size < 5 MiB`, độ sáng trung bình `luma`, độ lệch chuẩn pixel `rgb_std` chứng minh **0 ảnh trắng/đen/skeleton trống**):

| # | Tên file | Kích thước (px) | Dung lượng | SHA-256 (12) | Mean Luma | RGB Std | Trạng thái |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| 01 | `01-hub-desktop-light.png` | `1440×900` | `183.0 KiB` (`187,399 B`) | `9c9575456de1` | `238.7` | `39.0` | PASS (Ivory Light) |
| 02 | `02-hub-desktop-dark.png` | `1440×900` | `178.5 KiB` (`182,826 B`) | `16f5f298727d` | `43.3` | `44.9` | PASS (Ivory Dark) |
| 03 | `03-subject-it3190-overview.png` | `1440×900` | `191.6 KiB` (`196,243 B`) | `8ae9c938b166` | `243.2` | `32.1` | PASS (hydrated) |
| 04 | `04-subject-it3180-overview.png` | `1440×900` | `192.4 KiB` (`196,996 B`) | `0061da5bebb4` | `243.3` | `32.3` | PASS (hydrated) |
| 05 | `05-subject-it3120-overview.png` | `1440×900` | `187.5 KiB` (`192,018 B`) | `a0e7288b2b2d` | `243.5` | `31.1` | PASS (hydrated) |
| 06 | `06-roadmap-coverage.png` | `1440×900` | `170.6 KiB` (`174,655 B`) | `61727d28922c` | `241.1` | `26.9` | PASS |
| 07 | `07-theory-katex-lesson.png` | `1440×900` | `272.3 KiB` (`278,833 B`) | `7080fe927dad` | `236.5` | `38.5` | PASS (0 `.katex-error`) |
| 08 | `08-figure-diagram-zoom.png` | `1440×900` | `43.2 KiB` (`44,249 B`) | `5f3d3eabbb65` | `233.9` | `17.8` | PASS (UML lightbox zoomed) |
| 09 | `09-cheat-sheet-print.png` | `1440×900` | `173.2 KiB` (`177,388 B`) | `3532f2066aff` | `243.9` | `39.7` | PASS (`media: 'print'`) |
| 10 | `10-flashcards-active.png` | `1440×900` | `156.1 KiB` (`159,838 B`) | `6888189548d5` | `242.9` | `25.8` | PASS (lật mặt sau SM-2) |
| 11 | `11-practice-verified-hint.png` | `1440×2138` | `400.8 KiB` (`410,452 B`) | `c24332e9ac7b` | `241.7` | `29.1` | PASS (fullPage, hints + verdict) |
| 12 | `12-practice-conflicting-honest.png` | `1440×2619` | `675.9 KiB` (`692,115 B`) | `23c128ffd912` | `239.3` | `35.3` | PASS (fullPage, side-by-side) |
| 13 | `13-mock-exam-active.png` | `1440×900` | `159.6 KiB` (`163,426 B`) | `c3b240adf79f` | `243.0` | `30.4` | PASS (0 spoilers) |
| 14 | `14-mock-exam-report.png` | `1440×1561` | `273.2 KiB` (`279,707 B`) | `715745b0af60` | `240.4` | `27.5` | PASS (fullPage scorecard) |
| 15 | `15-original-exam-viewer.png` | `1440×900` | `202.9 KiB` (`207,782 B`) | `8b16f9f11746` | `242.8` | `29.5` | PASS |
| 16 | `16-pdf-document-viewer.png` | `1440×900` | `308.3 KiB` (`315,737 B`) | `68fef331d8fd` | `236.2` | `47.5` | PASS (PDF.js `<canvas>` `727×545`, `it3190-mat-008` tr. `15/24`, HTTP `206 Range`, nút `Quay lại bài học L3`, `piiStatus: CLEAN`) |
| 16b | `16b-pdf-viewer-prod-gate.png` | `1440×900` | `107.5 KiB` (`110,103 B`) | `dddd11e0e6ac` | `245.5` | `21.0` | PASS *(bổ sung §17)*: cổng `PENDING_OWNER_REVIEW` của production build (`vite preview`, `0` raw PDF) |
| 17 | `17-local-custom-pdf-indexeddb.png` | `1440×900` | `184.3 KiB` (`188,691 B`) | `113969f5b30c` | `241.1` | `28.3` | PASS (local IndexedDB PDF) |
| 18 | `18-mistakes-backup-mobile.png` | `390×2006` | `161.7 KiB` (`165,615 B`) | `0de4c16b86c0` | `235.0` | `39.1` | PASS (mobile fullPage w/ note) |
| — | **Tổng (`18` bắt buộc + `1` bổ sung `16b` = `19` PNG)** | — | **`4.02 MiB` (`4.12 MiB` gồm `16b`)** | — | — | — | **100% `< 5 MiB`, 0 missing** |

---

## 6. Ghi chú trung thực & Giới hạn đã kiểm chứng

1. **WebKit / Safari:** Không có binary Playwright WebKit được cache sẵn trên máy nên toàn bộ E2E chạy trên Chromium (`Google Chrome 159.0.8154.59`). Không tuyên bố kiểm thử Safari gốc khi chưa chạy trên Safari/WebKit.
2. **HTTP `206 Partial Content` Range & PDF.js cho tài liệu gốc (`16` vs `16b`):**
   - `16-pdf-document-viewer.png` (chụp qua Vite dev proxy `/local-materials/it3190-mat-008` — slide `L3-linear-regression.pdf`, `piiStatus: "CLEAN"`): đã xác minh **HTTP `206 Partial Content`** (`Content-Range: bytes 0-1023/3796076`, `Accept-Ranges: bytes`, `Content-Type: application/pdf`), **PDF.js `<canvas>` `727×545`** render trang **`15/24`** (công thức Ridge `L3`) kèm nút **`Quay lại bài học L3`** (`0` console/HTTP errors).
   - `16b-pdf-viewer-prod-gate.png` (chụp từ production preview `vite preview` / `dist/`): bảo toàn bằng chứng cổng bản quyền §17 — tất cả `132` tài liệu `PENDING_OWNER_REVIEW` và `8` tài liệu `HOLD_PRIVACY` đều **không** đóng gói vào `dist/` (`0` raw PDFs). Ngoài ra `CF-11` cũng kiểm chứng PDF.js `<canvas>` trên tệp PDF cá nhân 2 trang nạp vào IndexedDB (sống sót qua hard reload).
3. **Không sửa `src/` hay `public/packs/`:** Toàn bộ các chỉnh sửa trong `W6-RUN-E2E` chỉ giới hạn trong `tests/e2e/*.ts`, `docs/evidence/screenshots/*.png`, `docs/evidence/E2E-TEST-REPORT.md`, và `logs/workers/dbstudio-auditor.log`. Không thực hiện `git add`, `git commit`, hay deploy live.
