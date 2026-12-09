# Rollback & Incident Recovery Runbook — Exam Studio v1.2.0 (Cloud Sync Edition)

- **Ngày ban hành:** 2026-12-09
- **Tài khoản Cloudflare (đã che):** `S***@icloud.com's Account (...026e)`
- **Production Worker:** `exam-studio` (`https://exam-studio.exam-studio.workers.dev`, `wrangler.jsonc`)
  - Production D1: **`exam-studio-sync-db`** (`APAC`, binding `DB`, UUID `586430f9-fa3a-49a6-b1cc-8c5d0916e0b5`)
  - Verified v1.1.0 fallback version ID: **`c923e68e-602f-45d4-8341-7c26d7cfd5a5`** (commit `d162be605ee2da094d39ca589c7f7278fdc03287`, `868` static assets gồm `139` PDF)
- **Preview Worker:** `exam-studio-sync-preview` (`https://exam-studio-sync-preview.exam-studio.workers.dev`, config `wrangler.preview.jsonc`, Version ID **`697862ff-7e64-4ecb-a231-7c26d7cfd5a5`**, commit `d741da4`)
  - Preview D1: **`exam-studio-sync-preview-db`** (`APAC`, binding `DB`, UUID `9f838e39-e361-4998-be92-dbe06b1febbe`)
- **Tài liệu liên quan:** Xem thêm `docs/deployment/ROLLBACK-RUNBOOK.md` cho danh sách Git preservation checkpoint v1.0/v1.1 (`c765a27`, `05edfb4`, `4f47293`, `697030d`, `498a842`) và quy trình **gỡ bỏ khẩn cấp từng tài liệu PDF (single-material takedown) + Cloudflare Cache Purge**; `docs/v1.2/QUOTA-MONITORING-GUIDE.md` và `docs/v1.2/MAINTENANCE-GUIDE.md` cho giám sát hạn mức & vận hành Day-2.

> **QUY TẮC VÀNG — KHÔNG BAO GIỜ XÓA DỮ LIỆU NGƯỜI DÙNG KHI ROLLBACK:**
> - **TUYỆT ĐỐI KHÔNG** rollback bằng lệnh `wrangler d1 delete`, `DROP TABLE`, `TRUNCATE`, hay `DELETE FROM users` / `DELETE FROM sync_records` / `DELETE FROM user_sync_state`!
> - Mọi migration D1 trong `migrations/` được thiết kế **additive-only (tương thích xuôi/ngược)** — giữ nguyên database giúp khôi phục lại toàn bộ tiến độ đám mây ngay khi triển khai bản sửa lỗi.
> - **TUYỆT ĐỐI KHÔNG** dùng `git reset --hard` hoặc `git push --force` lên `main`.

---

## 1. Ma trận chọn phương án khôi phục nhanh

| Tình huống sự cố | Phương án ưu tiên | Thời gian khôi phục | Tác động người dùng |
| --- | --- | ---: | --- |
| Lỗi Google OAuth / rò rỉ `GOOGLE_CLIENT_SECRET` / nghi ngờ lỗi sync | **Mục 2** (Tắt đăng nhập Google qua `secret delete`) + **Mục 4** (Revoke sessions nếu nghi lộ phiên) | ~15–30 giây | **An toàn nhất.** Ứng dụng về 100% offline/local-first ngay lập tức; giữ `DB_SCHEMA_VERSION = 2` nên **không** dính `VersionError` trên trình duyệt đã mở v1.2.0. |
| Lỗi UI/Worker nghiêm trọng ngay sau deploy (rất ít người vừa mở v1.2.0) | **Mục 3** (`wrangler rollback` về `c923e68e-602f-45d4-8341-7c26d7cfd5a5`) | ~15–30 giây | Phục hồi tức thì toàn bộ v1.1.0 kèm `139` PDF. Lưu ý xem Mục 6 về `VersionError` cho trình duyệt đã nâng IndexedDB lên v2. |
| Nghi ngờ chiếm đoạt cookie phiên / lỗ hổng auth callback | **Mục 4** (Thu hồi toàn bộ `sessions` & `oauth_states` trong D1) + xoay `GOOGLE_CLIENT_SECRET` | ~15 giây | Bắt buộc đăng nhập lại sau khi vá lỗi; **0** mất dữ liệu học tập cục bộ hay cloud. |
| Sự cố bản quyền / phát hiện PII trong **1 tệp PDF** | **`docs/deployment/ROLLBACK-RUNBOOK.md` §3** (Fix-forward + takedown + purge cache) | ~3–5 phút | **KHÔNG** rollback về phiên bản từng chứa PDF vi phạm PII/bản quyền. |
| Vượt hạn mức Cloudflare Free Tier (100k req/ngày hoặc 100k D1 writes/ngày) | **Không cần rollback / không bật billing** | Tự hồi lúc `00:00 UTC` (`07:00 VN`) | Client tự backoff & lưu toàn bộ bài làm cục bộ trong `_syncOutbox`; static assets vẫn phục vụ bình thường. |

---

## 2. Phương án A (Khuyến nghị ưu tiên) — Tắt Google Login & Sync an toàn (Kill-Switch, giữ Guest mode)

Vì `worker/auth.ts` thiết kế **fail-closed** khi thiếu credentials Google:
- `GET /api/auth/session` lập tức trả `200 { authenticated: false, authConfigured: false, ... }`.
- `GET /api/auth/google/start` trả `503 AUTH_NOT_CONFIGURED` (hoặc redirect `302` kèm `?auth_error=not_configured`).
- Giao diện SPA vẫn giữ **`DB_SCHEMA_VERSION = 2`**, người dùng Khách học bình thường 100% cùng `139` PDF, và người dùng đã đăng nhập giữ nguyên dữ liệu cùng `_syncOutbox` trong `exam_studio_acct_<sha256_24(userId)>`.

### Thực thi trên Production (`exam-studio`)

```bash
# 1. Xóa tạm OAuth secrets để khóa ngay luồng đăng nhập mới (KHÔNG xóa D1)
npx --no-install wrangler secret delete GOOGLE_CLIENT_ID --config wrangler.jsonc
npx --no-install wrangler secret delete GOOGLE_CLIENT_SECRET --config wrangler.jsonc

# 2. (Tùy chọn — nếu cần chặn luôn các phiên đang còn hiệu lực đẩy/kéo sync)
#    Chạy lệnh thu hồi sessions tại Mục 4 bên dưới.

# 3. Xác minh nhanh (kỳ vọng authConfigured: false, dbConnected: true)
curl -sS "https://exam-studio.exam-studio.workers.dev/api/health"
curl -sS "https://exam-studio.exam-studio.workers.dev/api/auth/session"
```

### Thực thi trên Preview (`exam-studio-sync-preview`)

```bash
npx --no-install wrangler secret delete GOOGLE_CLIENT_ID --config wrangler.preview.jsonc
npx --no-install wrangler secret delete GOOGLE_CLIENT_SECRET --config wrangler.preview.jsonc
curl -sS "https://exam-studio-sync-preview.exam-studio.workers.dev/api/health"
```

*Để mở lại sau khi khắc phục:* chỉ cần nạp lại `GOOGLE_CLIENT_ID` và `GOOGLE_CLIENT_SECRET` bằng `npx --no-install wrangler secret put ...`.

---

## 3. Phương án B — Rollback tức thì Cloudflare Worker về v1.1.0 (`c923e68e-602f-45d4-8341-7c26d7cfd5a5`)

Áp dụng khi Worker v1.2.0 lỗi crash diện rộng hoặc hồi quy nghiêm trọng trên giao diện/static routing:

```bash
# 1. Kiểm tra lịch sử deployments & versions hiện có
npx --no-install wrangler deployments list --name exam-studio
npx --no-install wrangler versions list --name exam-studio

# 2. Rollback đích danh về bản v1.1.0 Option B+ đã kiểm chứng (đủ 139 PDF)
npx --no-install wrangler rollback c923e68e-602f-45d4-8341-7c26d7cfd5a5 \
  --name exam-studio \
  --message "Emergency rollback from v1.2.0 to verified v1.1.0 baseline"

# 3. Xác minh lại ngay sau rollback
PROD="https://exam-studio.exam-studio.workers.dev"
curl -sS -I "$PROD/"
# Trên v1.1.0, các route /api/* chưa tồn tại và non-navigate fetch sẽ trả plain-text 404
curl -sS -i -H "Accept: application/json" "$PROD/api/health"
# Xác minh không rơi về HTML trên đường dẫn /materials/* không tồn tại
curl -sS -i -H "Sec-Fetch-Mode: navigate" "$PROD/materials/it3180/nonexistent-00000000.pdf"
```

### Rollback riêng môi trường Preview

```bash
npx --no-install wrangler versions list --name exam-studio-sync-preview --config wrangler.preview.jsonc
npx --no-install wrangler rollback <PREVIOUS_PREVIEW_VERSION_ID> \
  --name exam-studio-sync-preview \
  --config wrangler.preview.jsonc \
  --message "Rollback preview deployment"
```

*(Để đồng bộ mã nguồn Git sau rollback production mà không phá lịch sử, xem thêm `docs/deployment/ROLLBACK-RUNBOOK.md` §1 — sử dụng `git revert -m 1 <merge-commit-sha>` hoặc tạo nhánh từ `checkpoint-v1.1.0-pre-cloud-sync`.)*

---

## 4. Thu hồi phiên khẩn cấp (Emergency Session Revocation) & Xoay Secret

Khi nghi ngờ lộ session cookie, lỗi xác thực OIDC, hoặc sự cố bảo mật tài khoản (các tên bảng khớp chính xác `migrations/0001_init.sql`):

### 4.1. Thu hồi **toàn bộ** phiên đang hoạt động + trạng thái OIDC đang chờ

```bash
# Thay <DB_NAME> bằng `exam-studio-sync-db` (production) hoặc `exam-studio-sync-preview-db` (preview)
# Thay <WRANGLER_CFG> bằng `wrangler.jsonc` hoặc `wrangler.preview.jsonc`

# Thu hồi toàn bộ cookie sessions (mọi thiết bị lập tức nhận 401 ở request kế tiếp)
npx --no-install wrangler d1 execute <DB_NAME> --remote --config <WRANGLER_CFG> \
  --command "DELETE FROM sessions;"

# Hủy toàn bộ OIDC state/PKCE đang dở dang (TTL 10 phút)
npx --no-install wrangler d1 execute <DB_NAME> --remote --config <WRANGLER_CFG> \
  --command "DELETE FROM oauth_states;"

# Xác nhận số phiên còn lại = 0
npx --no-install wrangler d1 execute <DB_NAME> --remote --config <WRANGLER_CFG> \
  --command "SELECT (SELECT COUNT(*) FROM sessions) AS active_sessions, (SELECT COUNT(*) FROM oauth_states) AS pending_oauth;"
```

### 4.2. Thu hồi phiên của **1 tài khoản cụ thể** (theo `user_id` nội bộ)

```bash
# Kiểm tra user_id mà không xuất toàn bộ bảng ra log chia sẻ
npx --no-install wrangler d1 execute <DB_NAME> --remote --config <WRANGLER_CFG> \
  --command "DELETE FROM sessions WHERE user_id = '<USER_UUID>';"
```

### 4.3. Xoay `GOOGLE_CLIENT_SECRET` (nếu nghi ngờ lộ secret OAuth)
1. Mở **Google Cloud Console → APIs & Services → Credentials → OAuth 2.0 Client ID** của Exam Studio.
2. Nhấn **Add secret** (tạo client secret mới) → nạp ngay vào Worker bằng `npx --no-install wrangler secret put GOOGLE_CLIENT_SECRET --config <WRANGLER_CFG>`.
3. Xác minh đăng nhập thành công bằng secret mới.
4. Quay lại Google Cloud Console → **Disable / Delete** client secret cũ bị nghi lộ.
5. Chạy lệnh `DELETE FROM sessions; DELETE FROM oauth_states;` ở Mục 4.1 để ép tạo lại phiên sạch.

---

## 5. Bảo toàn & Sao lưu Cloudflare D1 (Additive Migration Compatibility)

- Schema `migrations/0001_init.sql` (và mọi migration `000N_*.sql` tương lai) tuân thủ nguyên tắc **expand-and-contract / additive-only**:
  - Chỉ bổ sung bảng mới, index mới, hoặc cột nullable / có `DEFAULT`.
  - Worker cũ (v1.1.0) hoàn toàn **không đọc** binding `DB`, nên việc giữ nguyên `exam-studio-sync-db` khi rollback về v1.1.0 không gây bất kỳ xung đột nào.
  - Worker v1.2.x cũ hơn vẫn bỏ qua cột mới thêm từ `000N` miễn không dùng `SELECT *` phụ thuộc vị trí cột.
- **Trước mọi can thiệp DB thủ công**, xuất snapshot cục bộ ra thư mục **ngoài repository Git** (tuyệt đối **không** commit file `.sql` export vì chứa email và dữ liệu học tập của người dùng!):

```bash
# Lưu ngoài repo Git và xóa an toàn sau khi đóng sự cố
npx --no-install wrangler d1 export exam-studio-sync-db --remote --config wrangler.jsonc \
  --output /tmp/exam-studio-sync-db-backup-$(date +%Y%m%d-%H%M%S).sql
chmod 600 /tmp/exam-studio-sync-db-backup-*.sql
```

- **Kiểm tra sức khỏe nhanh D1 (chỉ đọc, không in PII):**

```bash
npx --no-install wrangler d1 execute exam-studio-sync-db --remote --config wrangler.jsonc \
  --command "SELECT (SELECT COUNT(*) FROM users) AS users_cnt, (SELECT COUNT(*) FROM sync_records WHERE deleted=0) AS active_records, (SELECT COUNT(*) FROM sync_records WHERE deleted=1) AS tombstones, (SELECT COUNT(*) FROM sessions) AS sessions_cnt;"
```

---

## 6. Bảo toàn IndexedDB Offline trên Trình duyệt trong lúc Rollback

1. **Khi dùng Phương án A (tắt Google Login, giữ `DB_SCHEMA_VERSION = 2`):**
   - **Không mất bất kỳ dữ liệu nào.**
   - Người dùng Khách tiếp tục dùng `exam_studio_v1` bình thường.
   - Người dùng đã đăng nhập tiếp tục ở namespace `exam_studio_acct_<sha256_24(userId)>`; khi nhận `401` hoặc `authConfigured: false`, sync engine chỉ dừng gọi cloud, giữ nguyên toàn bộ bản ghi và hàng đợi `_syncOutbox` để tự đẩy lên khi mở lại dịch vụ.
   - Người dùng luôn có thể vào **Cài đặt → Xuất sao lưu JSON** (`exam-studio-backup`, `schemaVersion: 1`) bất kỳ lúc nào.
2. **Khi dùng Phương án B (rollback hẳn Worker về v1.1.0 `c923e68e-602f-45d4-8341-7c26d7cfd5a5`):**
   - Trình duyệt **chưa từng mở** v1.2.0 vẫn ở `exam_studio_v1` version 1 → hoạt động 100% bình thường, không bị ảnh hưởng.
   - Trình duyệt **đã mở** v1.2.0 (khiến `exam_studio_v1` nâng lên `DB_SCHEMA_VERSION = 2`): trình duyệt sẽ giữ nguyên toàn bộ dữ liệu trên đĩa (IndexedDB không tự xóa), nhưng v1.1.0 mở DB với `version(1)` có thể gặp **`VersionError`** (do quy chuẩn W3C IndexedDB cấm hạ version).
   - **Cách khắc phục cho nhóm người dùng bị ảnh hưởng:**
     - **Ưu tiên:** Deploy nhanh một bản vá v1.2.x (fix-forward) vẫn khai báo `this.version(2).stores(...)` và tắt auth → mọi trình duyệt mở lại ngay lập tức **không** cần xóa cache và giữ đủ dữ liệu ở cả `exam_studio_v1` lẫn `exam_studio_acct_<sha256_24(userId)>`.
     - **Chỉ hướng dẫn người dùng xóa site data** như giải pháp cuối cùng nếu họ đã tải sẵn bản sao lưu JSON v1 trước đó (vì xóa site data sẽ xóa cả `customPdfs` cục bộ và dữ liệu chưa đồng bộ).

---

## 7. Gỡ bỏ khẩn cấp từng tệp PDF (Single-Material Takedown)

Mọi yêu cầu gỡ khẩn cấp một tài liệu PDF do bản quyền hoặc phát hiện PII tuân thủ **đúng quy trình 4 bước** tại [`docs/deployment/ROLLBACK-RUNBOOK.md`](../deployment/ROLLBACK-RUNBOOK.md) (Mục 3):
1. Hạ trạng thái `<materialId>` **và mọi duplicate alias cùng SHA-256** trong `docs/content/PUBLICATION-MANIFEST.json` + `public/packs/<subjectId>/materials.json` sang `HOLD_PRIVACY` / `REDACTION_REQUIRED` / `LOCAL_ONLY`.
2. Build lại production với cờ `VITE_APP_ENV=production VITE_ENABLE_LOCAL_MATERIALS=false VITE_MATERIALS_BASE_URL="/"`, chạy lại `scripts/stage-static-materials.mjs --out-dir dist --remediation-index .sanitized-materials/remediation-index.json --clean --execute --confirm-rights`, kiểm tra `node scripts/check-dist-hygiene.mjs --allow-approved-materials`, rồi `wrangler deploy`.
3. Purge Cloudflare Edge Cache cho URL PDF và `/packs/<subjectId>/materials.json`.
4. Xác nhận `curl -sS -I -H "Sec-Fetch-Mode: navigate"` trả `HTTP 404` (`text/plain`, không trả `index.html`) và ghi nhật ký sự cố không chứa raw PII/email/MSSV/token.

*(Ghi chú bổ sung cho v1.2.0: Dữ liệu PDF gốc **không** lưu trong Cloudflare D1; `sync_records` chỉ chứa `reading_progress` nhẹ gồm `materialId`, `lastPage`, và `pageBookmarks` do người dùng tự đánh dấu.)*
