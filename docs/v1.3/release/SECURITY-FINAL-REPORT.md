> Production Release Fresh Verification (`2026-12-10`): `npm audit --omit=dev` → `0 vulnerabilities`; `npm run check:dist:materials` → PASS (`0` warnings/failures, `VITE_MATERIALS_BASE_URL=/`, `VITE_ENABLE_LOCAL_MATERIALS=false`, `176/176` approved PDFs); `0` raw PDFs/secrets/PII staged in Git or `dist/`; `10/10` withheld/missing live URLs on `<production-worker>.workers.dev` return strict non-HTML `404`; `GET /api/sync/pull` → `401`, `POST /api/sync/push` → `403`; Google OAuth secrets untouched (`GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`); `README.md` retains `0` `workers.dev` URLs.

---

# Security, Privacy & Publication Hygiene Report — Exam Studio v1.3.0 RC2

- **Ngày kiểm tra:** `2026-12-10`
- **Nhánh:** `feature/oop-expansion` (RC2)
- **Kết luận:** **PASS** — `0` vulnerabilities trong runtime dependencies, `176/176` PDF `APPROVED_PUBLIC` sạch PII & hợp lệ `%PDF-`, `0` tệp chưa duyệt (`LOCAL_ONLY`/`HOLD_PRIVACY`/`PENDING_OWNER_REVIEW`/`DUPLICATE_ALIAS`) lọt vào `dist/`, `0` rò rỉ secret/PII trong mã nguồn và packs, và `0` lỗ hổng XSS mới.

---

## 1. Dependency Audit & Dist Hygiene (Full 4-Subject Staged Build)

| Kiểm tra | Lệnh thực thi | Kết quả | Chi tiết |
| --- | --- | :---: | --- |
| Runtime Dependencies | `npm audit --omit=dev` | **PASS (`EXIT 0`)** | `found 0 vulnerabilities` |
| Staged Dist Hygiene | `node scripts/check-dist-hygiene.mjs --dir dist --allow-approved-materials --json` | **PASS (`EXIT 0`)** | `ok: true`, `fileCount: 916 / 20,000`, `totalMiB: 469.21 MiB`, `maxFile: materials/it3100/it3100-mat-005-3e7ebf3e.pdf` (`19.17 MiB <= 25 MiB`), **`approvedPdfCount: 176 / 176`**, `warnings: []`, `failures: []` |
| Fail-Closed Staging Guard | `stage-static-materials.mjs` negative tests (`#52`) | **PASS (`EXIT 1` on missing)** | Tự động fail-closed nếu thiếu bất kỳ PDF `APPROVED_PUBLIC` nào, thiếu `%PDF-`, sai SHA-256, hoặc vượt `25 MiB` |

---

## 2. Kiểm Chứng Quyền Riêng Tư & Ẩn Danh Hóa Tài Liệu (`176` Public / `21` Restricted)

- **3 môn nền (`139/141` `APPROVED_PUBLIC`):**
  - Toàn bộ `139` PDF trùng SHA-256 và byte-identical với bản phát hành đã kiểm chứng `v1.2.0` (`25` tệp `REDACTED_VERIFIED` có `visualVerification.status === "VISUAL_PASS"`).
  - `2` tệp bị loại (`it3120-mat-019` `LOCAL_ONLY`, `it3180-mat-069` `DUPLICATE_ALIAS`) có `r2ObjectKey: null`, không xuất hiện trong `dist/materials/`.
- **Môn `IT3100` (`37/56` `APPROVED_PUBLIC`, `19/56` bị giữ lại cục bộ):**
  - Mọi tệp chứa PII (`m019`, `m026`, `m027`, `m029`, `m034`) được biên tập **xóa vĩnh viễn** bằng PyMuPDF `apply_redactions(images=fitz.PDF_REDACT_IMAGE_PIXELS)` + xóa Author/XMP/StructTreeRoot/annotations/links trong `.sanitized-materials/it3100/` (đã gitignore).
  - Hậu kiểm Apple Vision OCR tuần tự trên `20/20` trang đã redaction (`m019` 1p, `m026` 1p, `m034` 18p): **`0` PII hits (`VISUAL_PASS`)**.
  - **Đạo đức bản quyền:** **0** watermark bản quyền bị bóc xóa (`8` tệp `HOLD_PRIVACY` nguồn Studocu/TailieuVNU, `2` tệp `PENDING_OWNER_REVIEW` [`m024`, `m044`], `8` tệp `LOCAL_ONLY` gồm bản C++ UIT `m052` & trùng lặp, `1` `DUPLICATE_ALIAS` `m028` đều bị khóa `r2ObjectKey: null` và không được stage).
- **Bảo toàn tệp nguồn gốc:** Thư mục `Subjects/` và `.sanitized-materials/` tại main repo hoàn toàn chỉ đọc (read-only), không commit PDF gốc vào Git, không chứa đường dẫn tuyệt đối cá nhân (`/Users/...`) trong mã nguồn committed (`scripts/lib/material-roots.mjs` phát hiện động qua CLI/env/`git --git-common-dir`).

---

## 3. An Toàn Mã Nguồn, XSS & Cách Ly Hạ Tầng

- **XSS Surface:**
  - `src/components/CodeBlockView.tsx` hiển thị mã Java (bao gồm generics `ArrayList<B>`) hoàn toàn bằng React JSX text nodes — **0** `dangerouslySetInnerHTML`.
  - `src/components/MathText.tsx` giữ nguyên `katex.renderToString(..., { trust: false, strict: false })`.
  - Toàn bộ thay đổi UI/UX RC2 (`UX-001`–`UX-016`) không thêm bất kỳ `dangerouslySetInnerHTML`, `innerHTML`, hay `eval` nào.
- **Account & Preview Isolation:**
  - Cách ly Account A ↔ Account B xác minh qua `worker-sync.test.ts` (16/16) và `v13-sync-compat.test.ts` (S14).
  - Preview `exam-studio-oop-preview` chạy hoàn toàn cô lập với `X-Robots-Tag: noindex, nofollow`, ZERO D1 binding production, ZERO OAuth secret production, và `/api/sync/push` fail-closed `403`.
- **Custom PDF cục bộ:** Mọi PDF do học viên tự nạp chỉ lưu tại IndexedDB trình duyệt, không bao giờ gửi lên Cloudflare.
