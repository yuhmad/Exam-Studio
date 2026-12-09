# Executive Summary — Exam Studio v1.2.0 (Cloud Sync Edition)

- **Status Protocol:** **`EXAM_STUDIO_V1_2_AWAITING_OWNER_AUTHENTICATION`**
- **Ngày lập hồ sơ:** `2026-12-09`
- **Repository:** `https://github.com/yuhmad/Exam-Studio`
- **Baseline Production v1.1.0 (UNCHANGED):** nhánh `main` `d162be605ee2da094d39ca589c7f7278fdc03287` · tag `v1.1.0` · Worker `exam-studio` (`https://exam-studio.exam-studio.workers.dev`) · Version ID `c923e68e-602f-45d4-8341-7c26d7cfd5a5`
- **Development Worktree / Branch:** nhánh `feature/cloud-sync` *(cô lập hoàn toàn khỏi `<main-repo>/` `main`; chưa merge, chưa push, chưa gắn tag `v1.2.0`)*
- **Live Preview URL (Isolated):** `https://exam-studio-sync-preview.exam-studio.workers.dev` · Version ID `5505a324-5501-4ea6-ae5d-348bf243e6f3`
- **Preview D1 Database (Isolated):** `exam-studio-sync-preview-db` (binding `DB`, region `APAC`, UUID `9f838e39-e361-4998-be92-dbe06b1febbe`)
- **Cloudflare Account (masked):** `S***@icloud.com's Account (...026e)` — **100% Free Tier (`$0`, 0 paid bindings)**

---

## 1. Tóm tắt kết quả thực thi

Toàn bộ kiến trúc và mã nguồn **Exam Studio v1.2.0 — Cloud Sync Edition** đã được triển khai thực tế bởi Native Swarm (6 worker chuyên trách: `architect`, `auth-dev`, `backend-dev`, `sync-dev`, `ux-dev`, `qa-release` + passive `monitor`), kiểm thử tự động toàn diện và triển khai lên **preview Worker + D1 cô lập** mà **không làm gián đoạn production v1.1.0**:

1. **Wave S0 & S1 — Audit & Shared Contracts (`G-S0: PASS`):**
   - Audit đầy đủ 13 object stores trong `exam_studio_v1` (Dexie 4), 6 `localStorage` key/prefix và `BroadcastChannel`; phát hiện sớm 6 edge case thực tế của v1.1.0 (hoàn tác Bookmark dùng `updatedAt` cũ, các write không spread `...existing`, `mistakes.history` ngược chiều trong `PracticePage`, lọc `readingProgress.isCustomPdf === true`, v.v.).
   - Chốt hợp đồng nguồn chân lý duy nhất `shared/sync-contract.ts` (pure ESM + Zod v4, `SYNC_PROTOCOL_VERSION = 1`, 13 `SYNC_ENTITY_TYPES` loại trừ tuyệt đối `customPdfs`, Hybrid Logical Clock 27 ký tự cố định, giới hạn batch `50` / body `512 KiB` / record `256 KiB` / pull `100`).
   - Ghi nhận **ADR-014..018** trong `docs/DECISIONS.md` và mô hình hóa dung lượng/quota Cloudflare Workers & D1 Free Tier (`FREE-TIER-COST-ANALYSIS.md`).

2. **Wave S2 — Google OIDC Authentication (`G-S1: PARTIAL — chờ OAuth secrets thật`):**
   - Dùng **`oauth4webapi@3.8.9`** (OpenID Certified, thay thế `arctic@3.7.0` đã deprecated) + **`jose@6.3.1`** (`RS256` pinned, remote JWKS cached).
   - Authorization Code Flow + PKCE `S256`, scope tối giản `openid email profile`, không lưu Google access/refresh token, định danh nội bộ UUID theo `(provider='google', provider_sub)` (không dùng email làm khóa chính).
   - Bảo vệ Login CSRF bằng cookie `HttpOnly` ràng buộc cùng `state` (`oauth_states` single-use `DELETE ... RETURNING`, TTL 10 phút); phiên opaque 32-byte lưu `SHA-256(token)` trong D1 (`__Host-es_session` trên HTTPS / `es_session` trên localhost, `HttpOnly`, `Secure`, `SameSite=Lax`, `Path=/`, TTL 14 ngày / nhàn rỗi 7 ngày, xoay token tại 50% idle window).
   - Guest không có cookie gọi `GET /api/auth/session` trả `200 { authenticated: false }` với **0 lượt đọc D1**. Khi thiếu secrets, hệ thống fail-closed (`503 AUTH_NOT_CONFIGURED` cho JSON, `302 /?auth_error=not_configured` cho HTML) — tuyệt đối không dùng mock auth.

3. **Wave S3 — Cloudflare D1 & Sync API (`G-S2: PASS`):**
   - `migrations/0001_init.sql` (8 bảng, 7 chỉ mục, `CHECK` constraints, `ON DELETE CASCADE`) đã chạy thành công (`16` lệnh, `2.45 ms`) trên cả local D1 và remote preview D1 `exam-studio-sync-preview-db`.
   - Đầy đủ API same-origin JSON (`GET /api/health`, `GET /api/auth/session`, `GET /api/auth/google/start`, `GET /api/auth/google/callback`, `POST /api/auth/logout`, `GET /api/sync/bootstrap`, `POST /api/sync/push`, `GET /api/sync/pull`, `GET /api/account/export`, `DELETE /api/account`).
   - 42/42 truy vấn D1 dùng `.bind(...)` parameterized, chia lô `<= 20` khóa (`<= 41` tham số `< 100` giới hạn D1), `userId` lấy duy nhất từ phiên phía server, bảo vệ CSRF (`Origin`/`Sec-Fetch-Site` + `X-Exam-Studio-Sync: 1`), `Cache-Control: no-store, no-cache, must-revalidate, private`, không có CORS wildcard, chặn raw path traversal trước `new URL(request.url)`, và map lỗi quota D1 sang `503 QUOTA_EXCEEDED`.

4. **Wave S4 & S5 — Offline-First Sync Engine & v1.1.0 Data Migration (`G-S3: PASS automated`, `G-S4: PASS`):**
   - Cô lập IndexedDB vật lý theo namespace: Guest giữ nguyên `exam_studio_v1` (nâng cấp additive Dexie `version(1) -> version(2)` không xóa/đổi 13 bảng v1.1.0), mỗi tài khoản dùng `exam_studio_acct_<sha256_24(userId)>` qua transparent `db` Proxy + `<Routes key={storageNamespace}>`.
   - Dexie 4 DBCore middleware ghi `_syncOutbox` + `_syncEntityMeta` + `_syncTombstones` nguyên tử trong cùng transaction `readwrite` (`WeakSet` chống echo loop, luôn mint `tickHlc()` mới, lọc tuyệt đối `customPdfs`, `readingProgress.isCustomPdf === true`, `zoomPercent`, và UI settings cục bộ `theme`/`fontSize`/`compactMode`).
   - Chính sách merge tất định riêng cho từng loại bản ghi (không blanket LWW, không thay toàn bộ DB): replay SM-2 cho flashcards, `attemptKey` DESC cho sổ lỗi, đóng băng bất biến `exam_attempt` đã nộp (clone `--conflict-<deviceShort8>` nếu nộp phân kỳ offline), không ghi đè im lặng `question_draft` đang sửa cục bộ (`SyncConflictModal`), tombstone 180 ngày + `410 CURSOR_EXPIRED` forced merge-bootstrap.
   - Migration v1.1.0 tự động tạo backup `BackupPayloadV1` trước khi gộp, journal idempotent chống sập tab (`init -> backup_saved -> merging -> enqueued -> completed`), deterministic `mig:` keys, hỗ trợ cả gộp lẫn giữ dữ liệu riêng.

5. **Wave S6 — Account UX & Privacy (`G-S5: PASS`):**
   - Chỉ thêm 1 nút tài khoản gọn nhẹ (`AccountMenu`, `data-account-trigger="true"`) trên header trang chủ, thanh tiện ích chung, topbar mobile và footer sidebar (không redesign, không thêm module sidebar lớn, không popup ép đăng nhập).
   - Hiển thị đúng 6 trạng thái tiếng Việt (`Đã đồng bộ`, `Đang đồng bộ`, `Chờ đồng bộ`, `Đang ngoại tuyến`, `Cần đăng nhập lại`, `Đồng bộ gặp lỗi`), `MigrationModal`, `LogoutGuardModal` (3 lựa chọn an toàn khi còn thay đổi chờ gửi), `SyncConflictModal`, và khu vực tài khoản + 7 mục công bố quyền riêng tư §11 trong `/settings` (hỗ trợ xuất JSON đám mây, xóa tài khoản yêu cầu nhập đúng `DELETE_MY_CLOUD_DATA`, không analytics theo dõi).

6. **Wave S7 & S8 — Security, Dependency Remediation, Testing & Preview (`G-S6: PASS`, `G-S7: PARTIAL`):**
   - **Xử lý dứt điểm 4/4 dev-only advisories từ v1.1.0:** nâng `vitest` & `@vitest/ui` lên `5.1.2` (`ADR-018`) và thay `arctic@3.7.0` deprecated bằng `oauth4webapi@3.8.9`. Kết quả `npm audit` và `npm audit --omit=dev` đều **`0` lỗ hổng**.
   - **Defensive security review 12/12 domain:** **`0` P0, `0` P1** (`3` P2/Low đều đã được vá gọn hoặc ghi nhận lộ trình CSP cho GA).
   - **Lỗi thực tế tự phát hiện & đã vá trong quá trình QA:**
     1. Raw dot-segment traversal `/api/../secret` bị `new URL()` chuẩn hóa trước `isApiPath()` trong `worker/index.ts` → đã vá trước `new URL()`.
     2. `CloudSyncEngine.stop()` khi `syncNow()` chạy độc lập không chặn vòng lặp push kế tiếp trong `src/storage/syncEngine.ts` → đã khởi tạo lười `stopController` và thêm guard `if (this.stopped)`.
     3. Race lý thuyết `nextCursor` trong `worker/sync.ts` `handleSyncPull` & bù counter `racedPlans` trong `handleSyncPush` → đã vá và re-verify.
     4. Xóa nốt per-hash `localStorage` hint `exam-studio:guest-migration:<hash24>` khi `wipe_local` / `deleteCloudAccount` trong `src/app/AccountSyncContext.tsx` → đã vá.
     5. AC-11 fold-density `1440×900` tăng đúng `23 -> 24` nút hiển thị do `+1 [data-account-trigger="true"]` (giữ nguyên `22` non-source non-account) → đã cập nhật tường minh trong `tests/e2e/v11-ux-redesign.spec.ts`.

---

## 2. Chỉ số kiểm chứng mới nhất

| Hạng mục | Kết quả |
| :--- | :--- |
| `npm run typecheck` (`app` + `worker` + `shared`) | **PASS** (`0` errors) |
| `npm run lint` | **PASS** (`0` errors, `4` pre-existing benign warnings) |
| `node scripts/check-css-tokens.mjs --strict-fallbacks` | **PASS** (`4,797` refs, **`0`** undefined) |
| `npm run validate:content` | **PASS** (`0` errors, `0` warnings) |
| `node scripts/audit_content_quality.mjs` | **PASS** (`ERROR=0`, `16` expected legacy dupes, `500` figures) |
| `npm audit` & `npm audit --omit=dev` | **PASS** (**`0`** prod vulns, **`0`** dev vulns) |
| Vitest tổng (`tests/unit` + `tests/integration`) | **PASS** (**`14/14` files, `198/198` tests**: `140` unit + `23` auth + `16` worker sync + `14` client sync scenarios + `5` migration v1.1.0) |
| Playwright Chromium `159.0.8154.59` (`--workers=1`) | **PASS** (**`62` passed, `0` real regressions**, `1` expected unstaged-PDF string mismatch do `dist/materials/` đã stage đủ `139` PDF, `19` viewport skips) |
| `check-dist-hygiene --allow-approved-materials` + bundle leak check | **PASS** (`868/20,000` files, `277.37 MiB`, `139` PDFs, `BUNDLE_LEAKS=0`) |
| Live Preview HTTP probes (`5505a324-5501-4ea6-ae5d-348bf243e6f3`) | **PASS** (**`14/14`**, `X-Robots-Tag: noindex, nofollow` mọi tuyến, `dbConnected: true`, `authConfigured: false` fail-closed) |
| Live Preview Chromium smoke (desktop `1280×800` + mobile `390×844` + live PDF) | **PASS** (`0` console/page/network errors, `0px` overflow) |
| Headless Playwright WebKit `27.2` (`macOS 26.0.1`) | **`BLOCKED_IN_HEADLESS_WEBKIT_ENV`** *(không tuyên bố PASS; chờ kiểm thử tay Safari)* |
| Edge / Windows | **`NOT_AVAILABLE_IN_MACOS_ENV`** |
| Screenshots nghiệm thu (`screenshots/01..13`) | **`13/13`** tệp PNG đầy đủ, đã kiểm tra trực quan |

---

## 3. Lý do dừng & Bước tiếp theo cho Product Owner

Không còn blocker kỹ thuật trong mã nguồn. Dự án dừng đúng quy trình tại **`EXAM_STUDIO_V1_2_AWAITING_OWNER_AUTHENTICATION`** vì 2 hạng mục cần trực tiếp Product Owner thao tác (chi tiết từng bước xem [OWNER-ACTION-REQUIRED.md](./OWNER-ACTION-REQUIRED.md)):

1. **Cấu hình Google OAuth 2.0 Web Client** trên Google Cloud Console (redirect URI preview: `https://exam-studio-sync-preview.exam-studio.workers.dev/api/auth/google/callback`) và nạp secrets trực tiếp trên terminal bằng `npx wrangler secret put GOOGLE_CLIENT_ID --config wrangler.preview.jsonc` & `npx wrangler secret put GOOGLE_CLIENT_SECRET --config wrangler.preview.jsonc` (tuyệt đối không dán secret vào chat). Khuyến nghị đặt thêm `PREVIEW_ALLOWED_EMAILS`.
2. **Chạy checklist kiểm thử đa thiết bị 7 bước** (MacBook Chrome/Safari ↔ iPhone Safari / Android Chrome) trên `https://exam-studio-sync-preview.exam-studio.workers.dev`.

Sau khi xác nhận Google Login + cross-device sync + Safari thật thành công, dự án sẽ cập nhật trạng thái sang `EXAM_STUDIO_V1_2_PREVIEW_VERIFIED_AWAITING_PRODUCTION_APPROVAL` và chờ phê duyệt **Gate `G-S8`** trước khi phát hành production v1.2.0 theo [PRODUCTION-RELEASE-PLAN.md](./PRODUCTION-RELEASE-PLAN.md).
