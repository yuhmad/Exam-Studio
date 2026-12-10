# Cloud Sync Compatibility & Non-Regression Report — Exam Studio v1.3.0 RC2

- **Ngày kiểm tra:** `2026-12-10`
- **Nhánh:** `feature/oop-expansion` (RC2)
- **Trạng thái kiểm chứng:** **PASS (Automated Integration Suites — `S1`–`S20`)** · **Live Authenticated Preview Sync: `NOT_TESTED_IN_GUEST_MODE_PREVIEW`** *(nêu trung thực: preview cô lập `exam-studio-oop-preview` chạy chế độ Guest-mode không gắn D1/Google OAuth để cô lập 100% khỏi production).*

---

## 1. Hằng Số Hợp Đồng Đồng Bộ (Bất Biến Trong RC2)

| Hằng số | Giá trị | Vị trí nguồn | Trạng thái RC2 |
| --- | :---: | --- | :---: |
| `DB_SCHEMA_VERSION` | `2` | `src/storage/db.ts:69` | **Không đổi** (0 nâng cấp phá hủy Dexie) |
| `SYNC_PROTOCOL_VERSION` | `1` | `shared/sync-contract.ts:29` | **Không đổi** (tương thích 100% v1.2 ↔ v1.3) |
| `SYNC_CAPABILITIES_HEADER` | `X-Exam-Studio-Sync-Caps` | `shared/sync-contract.ts:34` | **Không đổi** (additive capability negotiation) |
| D1 Schema (`migrations/0001_init.sql`) | `subject_id TEXT` | `migrations/0001_init.sql` | **Không đổi** (0 D1 migration mới) |

---

## 2. Kết Quả Bộ Kiểm Thử Tích Hợp Tự Động (`npm run test`)

Tất cả 6 bộ kiểm thử tích hợp Cloud Sync & Auth đều đạt **PASS 100%** sau toàn bộ thay đổi RC2:

| Suite | File | Kết quả | Nội dung kiểm chứng |
| --- | --- | :---: | --- |
| v1.2 ↔ v1.3 OOP Sync Compatibility | `tests/integration/v13-sync-compat.test.ts` | **8 / 8 PASS (`S1`–`S18`)** | Tương thích 2 chiều client v1.2 (3 môn) ↔ client v1.3 (4 môn + `selectedOptionIds[]` / `textAnswer` / `selfCheck`), không làm mất bản ghi `it3100` khi client v1.2 đồng bộ, cách ly tài khoản Alice ↔ Bob (`S14`), bất biến `exam_attempt` đã nộp + cập nhật `savePostExamSelfCheck()` |
| Multi-Device Sync Scenarios | `tests/integration/sync-scenarios.test.ts` | **14 / 14 PASS** | Đồng bộ 2 thiết bị, loại trừ `customPdf`/`theme`/`zoomPercent`, merge tất định cho practice/flashcard SM-2/mistakes |
| Worker Auth, OIDC & CSRF | `tests/integration/worker-auth.test.ts` | **26 / 26 PASS** | OIDC PKCE `S256`, `state`/`nonce`, Login CSRF bind cookie, open-redirect clamp |
| Worker Sync & Isolation | `tests/integration/worker-sync.test.ts` | **16 / 16 PASS** | Cách ly Account A ↔ Account B, chống giả mạo `userId`, fail-closed CSRF trên `/api/sync/push` & `DELETE /api/account` |
| Quota Protection & Fault Injection | `tests/integration/quota-protection.test.ts` | **6 / 6 PASS** | Bảo toàn 100% `_syncOutbox` qua reload khi `QUOTA_EXCEEDED`, backoff + jitter, chặn vòng lặp cross-tab |
| Existing v1.1 → v2 Data Migration | `tests/integration/data-migration-v11.test.ts` | **5 / 5 PASS** | Nâng cấp không phá hủy 13 stores, hợp nhất Guest → Account có sao lưu cục bộ |

---

## 3. Phạm Vi Kiểm Thử Trực Tuyến & Giới Hạn Ghi Nhận Trung Thực

- **Guest Mode Zero-Sync Traffic (Automated E2E + Live Preview):** Xác nhận **`0` request** tới `/api/sync/*` ở chế độ Khách; `GET /api/auth/session` trả `200` (`authenticated: false, authConfigured: false`); `POST /api/sync/push` fail-closed `403 CSRF_INVALID`.
- **Live Authenticated Multi-Device Sync trên Preview:** **CHƯA kiểm thử trực tuyến** vì bản preview `exam-studio-oop-preview` cố ý chạy ở chế độ Guest-mode cô lập (không gắn D1 hay Google OAuth secrets). Muốn test đăng nhập Google thật trên preview cần làm theo mục 3 trong `docs/v1.3/OWNER-ACTION-REQUIRED.md` (tạo D1 riêng thứ 3 `exam-studio-oop-preview-db`).
- **Tác động từ `UX-003` (Anti-Double-Submit):** Việc khóa chặn double-submit trên `PracticePage` giúp giảm các đột biến ghi trùng không cần thiết vào `_syncOutbox`, gián tiếp bảo vệ thêm hạn mức D1 Writes/ngày khi người dùng đăng nhập.
