# Architecture Blueprint — Exam Studio v1.0.0

- **Status:** Frozen Wave 1 Architecture (`W1-SCAFFOLD` — `2026-12-08`)
- **Scope:** Static-first multi-subject web SPA ôn thi cuối kỳ cho **3 môn duy nhất**: `it3190` (ML&DM), `it3180` (CNPM), `it3120` (PTTKHT).
- **Target Hosting:** Cloudflare Workers Static Assets (`wrangler.jsonc`, `not_found_handling: "single-page-application"`) + tùy chọn Cloudflare R2 cho PDF gốc đã duyệt quyền công bố.

---

## 1. Pinned Technology Stack

| Layer | Package | Version Policy | Notes |
| --- | --- | --- | --- |
| UI Framework | `react`, `react-dom` | `^19.3` | StrictMode, React 19 JSX transform |
| Routing | `react-router-dom` | `^7.18` | `BrowserRouter` SPA deep links + Cloudflare fallback |
| Type Safety | `typescript` | `^5.9` | `strict: true`, `noUncheckedIndexedAccess: true`, `noUnusedLocals/Parameters: true` |
| Runtime Validation | `zod` | **`^3.24` (`3.25.76`, Zod v3 API)** | Khóa nhánh `3.x` để tối đa ổn định (root import `'zod'` dùng chuẩn Zod v3 API). *Lưu ý `GHSA-mrhx-c7xc-m3w5` (`zod <4.6.6`): bắt buộc giới hạn dung lượng JSON import (vd `<= 10 MiB`) trước khi parse.* |
| Local Persistence | `dexie` | `^4.4` | IndexedDB versioned schema, cô lập cứng theo `subjectId` |
| Math Rendering | `katex` | `>=0.18.2` (`^0.19.1`) | Vá `GHSA-238p-pmpm-9mq7`; font/CSS bundle local |
| PDF Viewer | `pdfjs-dist` | `^6.5` (`6.5.438`) | Vá `GHSA-hq66-cqwq-w95j` (arbitrary JS in malicious PDF); worker bundle local qua `?url` import, không phụ thuộc CDN |
| Icons & Fonts | `lucide-react`, `@fontsource/{be-vietnam-pro,lora,jetbrains-mono}` | latest `^1` / `^5` | Tiếng Việt chuẩn dấu, offline-safe |
| Build & Dev | `vite`, `@vitejs/plugin-react` | `^6.4`, `^4.7` | Rollup `manualChunks` + dev/preview middleware `/local-materials/` |
| Unit / E2E Testing | `vitest` (`jsdom`, `fake-indexeddb`, Testing Library), `@playwright/test` | `^3.2`, `^1.65` | Giới hạn workers cho máy 16 GiB RAM |
| Cloudflare CLI | `wrangler` (project-local devDep) | `^4.172` | Dùng `wrangler.jsonc`, không trộn `cf` CLI beta |

---

## 2. Repository & Source Layout

```text
Exam Web/
├── index.html                    # lang="vi", zero-FOUC inline theme bootstrap
├── wrangler.jsonc                # Cloudflare Workers Static Assets SPA config
├── vite.config.ts                # @ alias, manualChunks, local-materials middleware
├── vitest.config.ts              # jsdom unit test config (maxForks: 2)
├── playwright.config.ts          # Desktop 1440x900 + Mobile 390x844, cached Chromium reuse
├── eslint.config.js              # ESLint 9 flat config + react-hooks + react-refresh
├── tsconfig.json                 # strict browser TS (@/* -> src/*)
├── tsconfig.node.json            # strict Node TS for config & build helpers
├── public/
│   ├── favicon.svg               # Oxford Slate #264653 + Ivory #F5F4EF geometric monogram
│   ├── _headers                  # Security & cache headers (Wave 5/8)
│   ├── figures/<subjectId>/      # Optimized cropped ML/UML diagrams (webp/png/svg)
│   └── packs/<subjectId>/        # Lazy-loaded sharded JSON subject packs
├── scripts/
│   ├── check-css-tokens.mjs      # Prevents REG-020 undefined CSS custom properties
│   ├── vite-local-materials.ts   # Read-only HTTP 206 Range middleware (dev/preview only)
│   └── validate-content.mjs      # Zod pack & integrity validator (added before W3 gate)
├── src/
│   ├── main.tsx                  # Fontsource imports, CSS layers, BrowserRouter root
│   ├── app/                      # Shell, SubjectGuard, router, error boundaries
│   ├── components/               # Reusable accessible UI primitives (MathText, DiagramLightbox, ...)
│   ├── core/                     # Zod schemas, TypeScript types, scoring/shuffle/grading engines
│   ├── storage/                  # Dexie 4 DB (`db.ts`), versioned backup/import (`backup.ts`)
│   ├── styles/                   # `tokens.css`, `base.css`, `print.css`, component/layout CSS
│   ├── features/                 # Domain screens (hub, roadmap, knowledge, practice, exams, mock, ...)
│   └── data/                     # Pack loader (`packLoader.ts`) & unit-test fixtures
├── tests/
│   ├── unit/                     # Schema, grading, storage, middleware tests
│   └── e2e/                      # Playwright E2E + DB Studio regression + 18 screenshot specs
├── content/schemas/              # Authoring documentation for Wave 3 workers
├── docs/                         # Governance, audits, architecture, content manifest
└── [READ-ONLY, GITIGNORED]: CNPM IT3180/, ML&DM IT3190/, PTTKHT IT3120/
```

---

## 3. Route Tree (`BrowserRouter`)

Tất cả deep links được Cloudflare Workers Static Assets fallback về `/index.html` (`not_found_handling: "single-page-application"`).

### Global Routes
| Route | Screen | Notes |
| --- | --- | --- |
| `/` | Multi-Subject Hub | Tổng quan 3 môn (`it3190`, `it3180`, `it3120`), readiness, quick resume, bộ đếm ngày thi |
| `/settings` | Settings & Backup | Theme (`light`/`dark`/`system`), font scale, compact mode, JSON backup export/import (Zod + confirm modal), storage quota, reset theo từng môn |
| `/guide` | User Guide & Methodology | Hướng dẫn sử dụng, phím tắt toàn cục, giải thích 4 nhãn xác minh đáp án & quyền công bố PDF |

### Subject-Scoped Routes (`/subject/:subjectId/*`)
`SubjectShell` validate `subjectId ∈ {'it3190', 'it3180', 'it3120'}` (redirect về `/` hoặc 404 thân thiện nếu không hợp lệ) và gắn attribute `data-subject="<subjectId>"` lên container gốc để kích hoạt accent token riêng. Trong lúc đang làm **strict mock exam**, khóa chuyển môn/rời trang bằng guard xác nhận (`REG-010`).

| Sub-route | Screen | Query Params / Deep Links |
| --- | --- | --- |
| `/subject/:subjectId` | Redirect → `overview` | — |
| `/subject/:subjectId/overview` | Subject Dashboard | KPI ôn tập, tiếp tục nhanh, phân bố `verificationStatus` |
| `/subject/:subjectId/roadmap` | Study Roadmap | Lộ trình theo chương/chủ đề, trọng số cuối kỳ, lọc tiến độ |
| `/subject/:subjectId/knowledge` | Knowledge Library | Danh mục bài học lý thuyết theo chương |
| `/subject/:subjectId/knowledge/:lessonId` | Lesson Detail | KaTeX scroll-safe, sơ đồ zoomable, worked calculations, self-check |
| `/subject/:subjectId/practice` | Practice Engine | `?chapter=&topic=&status=&source=&difficulty=&filter=wrong\|bookmarked\|unanswered&q=` |
| `/subject/:subjectId/exams` | Original Exams List | Danh sách đề cuối kỳ gốc, đề mẫu, quiz LMS |
| `/subject/:subjectId/exams/:examId` | Original Exam Viewer | Đối chiếu đề gốc & câu số hóa (`?q=&page=`), nút mở PDF + quay lại câu |
| `/subject/:subjectId/mock` | Mock Exam Launcher & History | Chọn đề/sinh đề theo ma trận chương, lịch sử & so sánh lần thi |
| `/subject/:subjectId/mock/:attemptId` | Active Mock Exam / Report | `?mode=take\|review`; tách bạch điểm `VERIFIED` / `PROVISIONAL` / không auto-grade |
| `/subject/:subjectId/mistakes` | Mistake Notebook | Tự động thu thập câu sai, lọc chương, ôn lại 1-click, đánh dấu resolved |
| `/subject/:subjectId/bookmarks` | Bookmarks | Câu hỏi/bài học đã lưu kèm ghi chú cá nhân theo môn |
| `/subject/:subjectId/cheatsheet` | Printable Cheat Sheet | Bảng công thức/định nghĩa/sơ đồ + `@media print` sạch sẽ |
| `/subject/:subjectId/flashcards` | Flashcards Active Recall | Lật thẻ 2 mặt, phím tắt, chấm độ nhớ, chế độ ôn thẻ yếu |
| `/subject/:subjectId/library` | Source Materials & Custom PDFs | Tab tài liệu môn học + tab PDF cá nhân lưu local IndexedDB |
| `/subject/:subjectId/library/:materialId` | PDF.js Document Viewer | `?page=1&search=&returnTo=/subject/...` (chỉ nhận relative path nội bộ cho `returnTo`!) |
| `/subject/:subjectId/stats` | Analytics & Readiness | Phân tích độ chính xác theo chương, lịch sử điểm, phân bố xác minh |

---

## 4. Lazy Subject Pack Loading

Mỗi môn học xuất ra bộ JSON shard tĩnh tại `public/packs/<subjectId>/` (copy vào `dist/packs/<subjectId>/` lúc build, tải động bằng `fetch()` khi người dùng mở đúng môn/màn hình):

- `public/packs/index.json` — lightweight catalog cho Multi-Subject Hub (tải ở `/`).
- `public/packs/<subjectId>/manifest.json` — metadata môn, bộ đếm theo trạng thái xác minh, danh sách shard & hash/version.
- `chapters.json` — chương & chủ đề.
- `lessons.json` — nội dung bài học lý thuyết.
- `questions.json` — ngân hàng câu hỏi (có `answerContractVersion`, `verificationStatus`, `answerProvenance`).
- `contexts.json` — ngữ cảnh dùng chung (`SharedContext`) cho cụm câu hỏi.
- `exams.json` — danh sách `OriginalExam` (`questionOrder` chỉ chứa câu nguồn gốc, **cấm** trộn `GENERATED_PRACTICE`).
- `cheatsheets.json` — bảng tóm tắt in ấn.
- `flashcards.json` — bộ thẻ ghi nhớ.
- `materials.json` — metadata tài liệu đồng bộ từ `SOURCE-INVENTORY.json` + `PUBLICATION-MANIFEST.json`.

**Async Safety Rules (`REG-003`):**
- Cache shard đã tải theo `Map<string, Promise<T>>` (xóa entry nếu `fetch` thất bại để cho phép retry).
- Mọi hook load dữ liệu dùng `AbortController` + monotonic `requestId` để loại bỏ stale response khi người dùng chuyển môn/câu nhanh.
- Validate pack bằng Zod lúc build/CI (`npm run validate:content`); runtime parse nhanh kèm báo lỗi thân thiện nếu shard lỗi mạng/schema.

---

## 5. Material URL Resolution & `publicationStatus` Runtime Gate

Hàm resolver tập trung (`resolveMaterialSource(material)`) áp dụng thứ tự ưu tiên nghiêm ngặt:

1. **Local Custom User PDF (`publicationStatus === 'LOCAL_ONLY'`):**
   - Đọc `Blob` từ bảng Dexie `customPdfs` → tạo `URL.createObjectURL(blob)` (bắt buộc `URL.revokeObjectURL` khi unmount/đổi file). **Không bao giờ** gọi mạng hoặc upload lên Cloudflare.
2. **Local Dev / Preview Middleware:**
   - Khi `import.meta.env.DEV === true` (hoặc `VITE_ENABLE_LOCAL_MATERIALS === 'true'`) và `VITE_ENABLE_LOCAL_MATERIALS !== 'false'`:
   - Trả URL `/local-materials/<materialId>` (xử lý bởi `scripts/vite-local-materials.ts`).
   - Hỗ trợ **HTTP `206 Partial Content`**, `Accept-Ranges: bytes`, `HEAD`, `ETag`, `Content-Disposition` (`inline` mặc định, `attachment` khi `?download=1`), tự động hóa giải macOS APFS NFD/NFC, chặn tuyệt đối path traversal (`..`, `\`, `\0`) và symlink ngoài 3 thư mục nguồn.
   - `vite build` **không** copy 3 thư mục nguồn (~245 MB) vào `dist/`.
3. **Production Public PDF (Cloudflare R2 / Approved Static):**
   - Chỉ kích hoạt khi **đồng thời** thỏa:
     - `material.publicationStatus` thuộc `['APPROVED_PUBLIC', 'APPROVED_OPEN_LICENSE']`
     - `import.meta.env.VITE_MATERIALS_BASE_URL` không rỗng
     - `material.r2ObjectKey` hợp lệ
   - Trả `${baseUrl.replace(/\/+$/, '')}/${material.r2ObjectKey}`.
4. **Restricted / Pending Fallback (Default Safe State):**
   - Nếu `PENDING_OWNER_REVIEW`, `HOLD_PRIVACY`, `REDACTION_REQUIRED`, `DUPLICATE_ALIAS`, hoặc thiếu `VITE_MATERIALS_BASE_URL`:
   - **Không** gọi HTTP tới URL 404. Trả trạng thái `{ kind: 'restricted', status, reason }` để UI hiển thị thẻ giải thích minh bạch + nút mở bản PDF cá nhân qua **Local Custom PDF Uploader (IndexedDB)**.
   - Với `DUPLICATE_ALIAS`, điều hướng/hiển thị liên kết tới `duplicateOf` (canonical `materialId`).

---

## 6. PDF.js Bundling & Runtime Discipline (`REG-019`)

- Không dùng `<iframe src="...pdf">` (gãy nhảy trang/tìm kiếm trên Safari/mobile).
- Import worker trực tiếp từ package local để Vite đóng gói thành asset tĩnh trong `dist/assets/`:
  ```ts
  import pdfWorkerUrl from 'pdfjs-dist/build/pdf.worker.min.mjs?url';
  GlobalWorkerOptions.workerSrc = pdfWorkerUrl;
  ```
- Bật range requests (`disableRange: false`, `disableStream: false`, `rangeChunkSize: 65536`) để đọc các file lớn tới `18.61 MiB` mượt mà.
- Hủy `renderTask.cancel()` khi đổi trang/zoom nhanh; gọi `pdfDoc.destroy()` khi đóng viewer để tránh rò rỉ RAM trên mobile.

---

## 7. Local Persistence (Dexie 4 / IndexedDB)

- Defined in `src/storage/db.ts` (owned by `W1-CONTRACTS`).
- **Mọi bảng dữ liệu học tập đều có index `subjectId`** để cô lập tuyệt đối 3 môn và hỗ trợ `resetSubjectData(subjectId)`:
  `questionProgress`, `questionDrafts`, `practiceSessions`, `examAttempts`, `mistakes`, `bookmarks`, `lessonProgress`, `flashcardProgress`, `roadmapPlans`, `readingProgress`, `issueReports`, `customPdfs`.
- `appSettings`: singleton record cho UI/mục tiêu ôn thi (`theme`, `fontSize`, `compactMode`, `examDates`, `dailyMinutes`, `lastVisitedRoute`, `lastSubjectId`).
- Theme bootstrap key trên `localStorage`: **`exam-studio-theme`** (`'light' | 'dark' | 'system'`), đọc đồng bộ trong `index.html` trước first paint để tránh FOUC và đồng bộ với `appSettings.theme`.
- Backup (`src/storage/backup.ts`): định dạng JSON `format: 'exam-studio-backup'`, `schemaVersion: 1`, kiểm tra bằng Zod trước khi ghi; không nhúng binary `customPdfs` vào file JSON nhỏ (chỉ xuất metadata/cảnh báo); giao dịch `db.transaction('rw', ...)` cho cả `replace` (bắt buộc modal xác nhận) và `merge`.

---

## 8. Bundle Splitting (`vite.config.ts`)

Rollup `manualChunks` tách riêng các thư viện nặng để trang chủ (`/`) tải nhanh và không kéo `pdfjs-dist` khi chưa mở PDF:
- `react-vendor`: `react`, `react-dom`, `react-router`, `react-router-dom`, `scheduler`
- `katex`: `katex` (chỉ cần khi render toán)
- `pdfjs`: `pdfjs-dist` (lazy chunk theo route `/library/:materialId` & Original Exam Viewer)
- `dexie`: `dexie`
- `lucide`: `lucide-react`

---

## 9. Security Headers (`public/_headers` Specification)

Cloudflare Workers Static Assets hỗ trợ `public/_headers` (tạo ở Wave 5/8 sau khi chốt CSP hash của script bootstrap `index.html`):

```text
/*
  X-Content-Type-Options: nosniff
  X-Frame-Options: SAMEORIGIN
  Referrer-Policy: strict-origin-when-cross-origin
  Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=(), usb=()
  Cross-Origin-Opener-Policy: same-origin

/assets/*
  Cache-Control: public, max-age=31536000, immutable

/packs/*
  Cache-Control: public, max-age=300, stale-while-revalidate=86400

/figures/*
  Cache-Control: public, max-age=604800, stale-while-revalidate=86400
```

- **CSP note:** không dùng `'unsafe-eval'`; tính SHA-256 hash cho script theme-bootstrap inline trong `index.html`; cho phép `worker-src 'self' blob:`, `object-src 'none'`, `base-uri 'self'`, `form-action 'self'`, và `connect-src 'self' <R2_ORIGIN>` (nếu bật `VITE_MATERIALS_BASE_URL`).
- **Sanitization:** mọi query param `returnTo` phải kiểm tra bắt đầu bằng `/` và **không** bắt đầu bằng `//` (chống open redirect).

---

## 10. Verification & Anti-Regression Commands

| Script | Purpose |
| --- | --- |
| `npm run typecheck` | `tsc --noEmit` (strict browser TS) |
| `npm run lint` | ESLint 9 flat config + React hooks/refresh |
| `npm run check:tokens` | Quét toàn bộ `var(--*)` trong `src/` chống `REG-020` |
| `npm run validate:content` | Validate 3 subject packs + stable IDs bằng Zod (Wave 3+) |
| `npm run test` | Vitest unit & schema/storage/middleware suite |
| `npm run build` | `tsc --noEmit && vite build` → `dist/` |
| `npm run cf:deploy:dry-run` | `wrangler deploy --dry-run` (kiểm đóng gói Workers Static Assets, không deploy) |
| `npm run test:e2e` | Playwright Desktop (`1440x900`) + Mobile (`390x844`) |
