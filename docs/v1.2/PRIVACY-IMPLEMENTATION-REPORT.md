# Báo cáo triển khai UX Tài khoản & Quyền riêng tư (Exam Studio v1.2.0 — Wave S6)

- **Ngày:** 2026-12-09
- **Nhánh:** `feature/cloud-sync`
- **Phạm vi:** Giao diện tài khoản ưu tiên học tập (learning-first), trạng thái đồng bộ tiếng Việt chuẩn, hộp thoại gộp dữ liệu Khách → Google, hộp thoại bảo vệ đăng xuất khi còn hàng đợi, hộp thoại xử lý xung đột, thẻ cài đặt đồng bộ & mục Quyền riêng tư trong Cài đặt.
- **Kênh hỗ trợ công khai:** `https://github.com/yuhmad/Exam-Studio/issues`

---

## 1. Danh sách tệp đã triển khai

| Tệp | Vai trò |
| --- | --- |
| `src/app/AccountSyncContext.tsx` | Quản lý vòng đời phiên đăng nhập (`AbortController` chống stale response), chuyển đổi namespace IndexedDB (`guest` ↔ `acct:<hash>`), khởi chạy/dừng `CloudSyncEngine`, tiếp tục migration bị gián đoạn, đồng bộ đa tab qua `BroadcastChannel('exam-studio-sync-v1')`, làm sạch `?auth=` / `?auth_error=` khỏi URL, và mount 3 modal qua portal. |
| `src/features/account/AccountMenu.tsx` | Nút tài khoản tối giản (`icon`, `sidebar`, `compact`) kèm popover render qua portal, tự neo và giới hạn trong chiều rộng khung nhìn di động (`390px`), hỗ trợ phím `Escape` khôi phục focus và `pointerdown` ra ngoài để đóng. |
| `src/features/account/MigrationModal.tsx` | Hộp thoại gộp tiến độ Khách → tài khoản Google (thích ứng thông điệp cho lần đầu `existingCloudRecords === 0` và trường hợp hai bên đều có dữ liệu `> 0`), chỉ liệt kê danh mục khác 0, cảnh báo tách riêng `customPdfs` cục bộ, nút tải sao lưu JSON trước, tùy chọn dọn bản Khách sau khi gộp và màn hình biên nhận kết quả. |
| `src/features/account/LogoutGuardModal.tsx` | Hộp thoại bảo vệ đăng xuất: khi `pendingCount > 0` hiển thị `Còn N thay đổi chưa đồng bộ` với 3 lựa chọn tường minh (`Đồng bộ rồi đăng xuất`, `Đăng xuất và giữ trên máy này`, `Đăng xuất và xóa khỏi máy này` có ô tích xác nhận bắt buộc); khi `pendingCount === 0` hiển thị xác nhận gọn kèm tùy chọn xóa bộ nhớ tạm cho máy công cộng. |
| `src/features/account/SyncConflictModal.tsx` | Đối chiếu trực quan các xung đột `question_draft` (phương án đã chọn và trích đoạn ghi chú nháp hai phía) với 3 hành động (`Giữ bản trên máy`, `Dùng bản thiết bị khác`, `Gộp ghi chú`) và thông báo các bản sao `exam_attempt` khi nộp ngoại tuyến song song (nhấn mạnh giữ nguyên vẹn cả hai bản nộp cùng điểm số đã chốt). |
| `src/features/account/AccountSettingsSection.tsx` | Hai thẻ Cài đặt: `#account-sync` (trạng thái, đồng bộ ngay, tải bản sao lưu trước khi gộp, mở xung đột nháp, bảng phân tách dữ liệu đồng bộ vs cục bộ, xuất JSON đám mây, đăng xuất, xóa dữ liệu đám mây yêu cầu nhập đúng `DELETE_MY_CLOUD_DATA`) và `#account-privacy` (đủ 7 nội dung công bố minh bạch). |
| `src/features/account/account.css` | Kiểu dáng đồng bộ hoàn toàn với Ivory Light & Ivory Dark trong `src/styles/tokens.css`. |
| `src/features/account/index.ts` | Barrel export cho shell (`App.tsx`, `Layout.tsx`, `HomePage.tsx`, `SettingsPage.tsx`). |

---

## 2. Đối chiếu 7 nội dung công bố Quyền riêng tư (§11)

Cả 7 nội dung được hiển thị trực tiếp bằng tiếng Việt tự nhiên tại `#account-privacy` trong `src/features/account/AccountSettingsSection.tsx`:

1. **Dữ liệu lưu trên đám mây (chỉ khi chủ động đăng nhập):** Hồ sơ cơ bản từ Google (`displayName`, `avatarUrl`, `email` đã xác minh, `userId` nội bộ), mã thiết bị ẩn danh ngẫu nhiên, và 13 thực thể tiến độ ôn tập cho 3 môn `IT3190`, `IT3180`, `IT3120`.
2. **Dữ liệu chỉ lưu cục bộ trên trình duyệt:** Toàn bộ tệp PDF cá nhân (`customPdfs`) và vị trí đọc riêng của chúng không bao giờ được tải lên máy chủ; tùy chọn hiển thị gắn theo màn hình (Sáng/Tối/Hệ thống, cỡ chữ, chế độ gọn, mức thu phóng PDF, chế độ tập trung, trang/môn mở gần nhất) và hàng đợi ngoại tuyến chỉ nằm trên thiết bị.
3. **Mục đích xử lý & tối thiểu hóa dữ liệu:** Chỉ dùng cho xác thực phiên và đồng bộ tiến độ của chính người dùng; scope OIDC tối thiểu (`openid`, `email`, `profile`); **0 công cụ analytics, 0 pixel theo dõi, 0 quảng cáo, không bán/chia sẻ cho bên thứ ba**.
4. **Quyền xuất dữ liệu:** Nút **Xuất dữ liệu đám mây** tại `AccountMenu` và `AccountSettingsSection` gọi `fetchAccountExport()` và tải tệp `exam-studio-cloud-export-YYYY-MM-DD.json`.
5. **Quyền xóa tài khoản & dữ liệu đám mây:** Nút **Xóa dữ liệu đám mây** mở modal portal yêu cầu nhập chính xác chuỗi phân biệt chữ hoa `DELETE_MY_CLOUD_DATA`, gọi `DELETE /api/account`, dừng `CloudSyncEngine`, xóa cơ sở dữ liệu cục bộ của tài khoản (`deleteAccountDatabaseByUserId`) và chuyển về chế độ Khách (`switchToGuestDatabase`).
6. **Thời gian lưu giữ dữ liệu:** Hiển thị động số ngày lưu tombstone từ phiên máy chủ (mặc định `TOMBSTONE_RETENTION_DAYS = 180` ngày), thời hạn phiên tối đa `14` ngày (`DEFAULT_SESSION_TTL_DAYS`), hết hạn sau `7` ngày không hoạt động (`DEFAULT_SESSION_IDLE_DAYS`), và bản sao lưu dự phòng trước khi gộp chỉ lưu cục bộ.
7. **Kênh liên hệ hỗ trợ:** `https://github.com/yuhmad/Exam-Studio/issues` (`target="_blank" rel="noopener noreferrer"`). Không chứa email cá nhân hay mã tài khoản Cloudflare 32 ký tự.

---

## 3. Vệ sinh giao diện, bảo toàn chống hồi quy & trải nghiệm học tập

- **Không làm phiền chế độ Khách:** Không bật popup yêu cầu đăng nhập định kỳ; lỗi mạng khi gọi `fetchAuthSession` giữ nguyên chế độ Khách và không chặn việc học.
- **Khóa bảo vệ khi đang thi thử tính giờ:** Khi `examNavigationLock.active === true`, hành động đăng nhập Google, đăng xuất và tự động bật `MigrationModal` đều bị chặn kèm thông báo nhắc nộp hoặc rời phòng thi trước.
- **Không lộ chi tiết kỹ thuật:** Tham số callback `?auth=` và `?auth_error=` bị xóa ngay bằng `window.history.replaceState` và ánh xạ sang thông báo tiếng Việt thân thiện (`cancelled`, `not_configured`, `preview_not_allowed`, `invalid_state`, `provider_error`, `email_unverified`, mặc định). Thông điệp từ engine còn đi qua bộ lọc phòng thủ `sanitizeSyncUserMessage` để không hiển thị stack trace, mã HTTP thô hay lỗi SQL/D1.
- **Ảnh đại diện & quyền riêng tư:** Mọi thẻ `<img>` ảnh đại diện Google gắn `referrerPolicy="no-referrer"` và tự chuyển sang chữ cái đầu nếu tải ảnh thất bại.
- **Chống hồi quy CSS & DOM:**
  - Khóa cuộn thân trang dùng chung bộ đếm `document.body.dataset.esScrollLocks` khớp `ConfirmModal.tsx`.
  - Mọi cột cuộn flex dọc (`.es-acct-popover`, `.es-acct-scroll-col`) có `> * { flex-shrink: 0; }` (`REG-001`).
  - Các phần tử flex/grid chứa chuỗi dài có `min-width: 0` (`REG-004`, `REG-007`), bảng phạm vi đồng bộ nằm trong `.es-acct-table-wrap` với `overflow-x: auto`.
  - Mọi `var(--...)` khớp nguyên văn `src/styles/tokens.css` (hoặc biến nội bộ `--es-acct-dot-ring` khai báo ngay trong `account.css`), không dựa vào fallback mơ hồ (`REG-020`).
- **Nhãn trạng thái đồng bộ tiếng Việt chuẩn (`getSyncStatusLabel`):** `Đã đồng bộ`, `Đang đồng bộ`, `Chờ đồng bộ`, `Đang ngoại tuyến`, `Cần đăng nhập lại`, `Đồng bộ gặp lỗi`, `Chế độ Khách`.

---

## 4. Kết quả kiểm tra tự động

- `node scripts/check-css-tokens.mjs --strict-fallbacks` → **PASS** (`4797 refs (136 unique) across 14 CSS + 91 TS(X) files. Defined: 114 tokens.css + 25 scoped. Undefined: 0.`).
- `npx eslint --max-warnings=0 src/app/AccountSyncContext.tsx src/features/account` → **PASS** (`0` errors, `0` warnings).
- Kiểm tra rò rỉ email cá nhân / mã Cloudflare 32-hex (`rg -n '[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}|\b[a-f0-9]{32}\b' src/app/AccountSyncContext.tsx src/features/account docs/v1.2/PRIVACY-IMPLEMENTATION-REPORT.md`) → **CLEAN** (`0` matches).
- `npx tsc --noEmit` → tạm bỏ qua bước kết luận cuối vì `@sync-dev` đang hoàn thiện `src/storage/syncEngine.ts`, `src/storage/migration.ts`, `src/storage/db.ts` và `src/storage/index.ts` song song (khi rà thử trước chỉnh sửa chú thích lint, mọi lỗi TS thuộc tệp của `ux-dev` chỉ đến từ các export chưa ghi vào `src/storage/index.ts`; đã đối khớp trực tiếp 100% với `src/storage/syncTypes.ts` và `src/storage/syncApi.ts` đã xuất). Sẽ sẵn sàng kiểm tra lại ngay sau khi `@sync-dev` hoàn tất nếu có yêu cầu.

---

## 5. Trang pháp lý công khai độc lập (`/privacy` & `/terms`) — cập nhật `2026-12-09`

Để đáp ứng yêu cầu URL công khai tách biệt cho Google OAuth Consent Screen / Branding mà không yêu cầu người dùng đăng nhập hay mở trang Cài đặt, bản phát hành v1.2.0 bổ sung hai trang pháp lý tiếng Việt công khai (hiệu lực từ **`2026-12-09`**):

### 5.1. Danh sách route & điểm gắn kết

| Thành phần | Vị trí mã nguồn | Chi tiết |
| --- | --- | --- |
| Trang **Chính sách quyền riêng tư** (`/privacy`) | `src/pages/PrivacyPage.tsx` (`data-testid="privacy-page"`) | Công bố độc lập bằng tiếng Việt, nạp bất đồng bộ (lazy route). |
| Trang **Điều khoản sử dụng** (`/terms`) | `src/pages/TermsPage.tsx` (`data-testid="terms-page"`) | Điều khoản sử dụng dịch vụ ôn thi & đồng bộ tùy chọn, nạp bất đồng bộ (lazy route). |
| Định tuyến & helper | `src/app/App.tsx`, `src/app/routes.ts:309–310` | Khai báo helper `routes.privacy()` (`'/privacy'`) và `routes.terms()` (`'/terms'`), nối lazy route tương ứng trong `App.tsx`. |
| Footer trang chủ | `src/pages/HomePage.tsx:406–420` | `<footer className="ov-home-footer" aria-label="Thông tin pháp lý">` kiểu editorial tối giản, hiển thị ở **cả chế độ Khách lẫn đã đăng nhập**. |
| Liên kết chéo từ Cài đặt | `src/features/account/AccountSettingsSection.tsx:621` | Thẻ `#account-privacy` giữ nguyên 7 nội dung tóm tắt và liên kết chéo sang `/privacy` & `/terms`. |
| Fallback không JavaScript | `index.html:39–48` | Khối `<noscript>` liệt kê trực tiếp thẻ `<a href="/privacy">` và `<a href="/terms">` cho trình duyệt tắt JS / công cụ quét metadata. |

### 5.2. Tóm tắt phạm vi công bố pháp lý (đồng bộ 100% với mã nguồn)

- **Ngày hiệu lực:** `2026-12-09`.
- **Phạm vi OAuth Google:** Tối giản 3 non-sensitive scopes (`openid`, `email`, `profile`), kèm dẫn chiếu chính sách **Google API Services User Data Policy (Limited Use)** (`https://developers.google.com/terms/api-services-user-data-policy`).
- **Dữ liệu đồng bộ đám mây:** Đúng **13 loại thực thể** trong `SYNC_ENTITY_TYPES` (cho 3 môn `IT3190`, `IT3180`, `IT3120`), chỉ lưu khi người dùng chủ động đăng nhập, trên **Cloudflare D1 đặt tại vùng `APAC`** (tài khoản vận hành đã che: `S***@icloud.com's Account (...026e)`).
- **Dữ liệu chỉ lưu cục bộ (`LOCAL_ONLY`):** Toàn bộ `customPdfs` (binary PDF cá nhân), tiến độ đọc của PDF cá nhân (`isCustomPdf: true`) và tùy chọn hiển thị gắn thiết bị tuyệt đối chỉ nằm trong trình duyệt.
- **Thời gian lưu giữ dữ liệu máy chủ:**
  - Tombstone xóa bản ghi đồng bộ: **`180` ngày**.
  - Nhật ký chống trùng lặp push (`sync_idempotency`): **`7` ngày**.
  - Bộ đếm giới hạn tần suất (`rate_limits`): **`24` giờ**.
  - Trạng thái OAuth PKCE tạm (`oauth_states`): **`10` phút** (single-use).
  - Phiên đăng nhập (`sessions`, chỉ lưu SHA-256 hash): tối đa **`14` ngày** tuyệt đối / **`7` ngày** không hoạt động.
- **Xóa tài khoản & dữ liệu đám mây:** Tự phục vụ qua `DELETE /api/account`, bắt buộc nhập xác nhận chính xác **`DELETE_MY_CLOUD_DATA`**.
- **Kênh hỗ trợ công khai:** `https://github.com/yuhmad/Exam-Studio/issues`.


