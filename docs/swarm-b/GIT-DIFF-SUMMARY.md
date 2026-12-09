# Tóm tắt Git Diff — Exam Studio v1.1 Swarm B

- **Nhánh:** `feature/content-completion`
- **Baseline SHA (điểm tách nhánh):** `498a842`
- **Chính sách nhánh:** Chỉ commit cục bộ trên `feature/content-completion` — **không** merge vào `main`, **không** push, **không** tag, **không** xóa worktree. Repo chính `/Users/huy/Documents/Web ôn thi/Exam Web` được giữ read-only tuyệt đối bởi Swarm B (lưu ý `main` hiện ở `4f47293` do tiến trình bên ngoài/Swarm A, Swarm B không ghi hay mutate repo chính).

## 1. Thống kê tệp sửa đổi (`git diff --stat 498a842`)

```text
 public/packs/it3120/cheatsheets.json |    41 +-
 public/packs/it3120/exams.json       |    75 +-
 public/packs/it3120/flashcards.json  |    85 +
 public/packs/it3120/lessons.json     |    73 +-
 public/packs/it3120/manifest.json    |    20 +-
 public/packs/it3120/questions.json   | 26950 ++++++++++++++++++-----
 public/packs/it3180/cheatsheets.json |    28 +-
 public/packs/it3180/exams.json       |   284 +-
 public/packs/it3180/flashcards.json  |   171 +-
 public/packs/it3180/lessons.json     |   164 +-
 public/packs/it3180/manifest.json    |    22 +-
 public/packs/it3180/questions.json   | 37526 ++++++++++++++++++++++++++++++++-
 public/packs/it3190/cheatsheets.json |    35 +-
 public/packs/it3190/flashcards.json  |   127 +-
 public/packs/it3190/lessons.json     |    99 +-
 public/packs/it3190/manifest.json    |    16 +-
 public/packs/it3190/questions.json   |  1196 +-
 17 files changed, 60262 insertions(+), 6650 deletions(-)
```

*(Các shard không đổi: `chapters.json`, `materials.json`, `contexts.json` của cả 3 môn = 9 shard giữ nguyên SHA-256 baseline.)*

## 2. Tệp mới được thêm

| Nhóm | Số lượng | Đường dẫn |
| --- | ---: | --- |
| Báo cáo & dữ liệu Swarm B | 25 | `docs/swarm-b/*` (gồm `evidence/verify-math-it3190-v11.txt`, `evidence/se-python-verifications.md` và `GIT-DIFF-SUMMARY.md`) |
| Hình ảnh sạch trích xuất v1.1 | 40 | `public/figures/it3190/v11-mv-*` (1), `public/figures/it3180/v11-{sv,sea,seb}-*` (3 + 11 + 17 = 31), `public/figures/it3120/v11-ext-m20-*` (8) |
| Script kiểm chứng toán IT3190 v1.1 | 1 | `scripts/verify_math_it3190_v11.py` |
| Bộ test hồi quy nội dung v1.1 | 1 | `tests/unit/swarm-b-content-regression.test.ts` |
| Nhật ký worker Swarm B (PII-clean) | 17 | `logs/workers/{integrator,ml-extractor,ml-verifier,reviewer-ml-se,reviewer-sad-ext,reviewer-sad,reviewer-se-m75,sad-extractor,sad-verifier-a,sad-verifier-b,se-extractor-a,se-extractor-b,se-m75-1,se-m75-2,se-m75-3,se-verifier,theory-editor}.log` |
| **Tổng tệp sửa + thêm** | **101** | `17` modified + `84` added |

## 3. Kiểm tra loại trừ bắt buộc

- `.work/` tracked count: **`0`** (gồm `.work/swarm-b/ocr/it3180-mat-072.json`, `.work/ocr/`, `.work/parsed/`, `.work/swarm-b/patches/`, `.work/swarm-b/reviews/`).
- Raw PDF / DOCX / XLSX / PPTX / ZIP tracked: **`0`**.
- `node_modules/` / `dist/` / `.env*`: **`0`**.
- UI (`src/app`, `src/components`, `src/features`, `src/pages`, CSS), core engines, Dexie/persistence, Zod schemas: **`0` tệp chạm tới**.
- `docs/content/PUBLICATION-MANIFEST.json`, `docs/content/*`, `docs/audit/*`: **`0` tệp chạm tới** (`0 APPROVED_PUBLIC`).
- Quét PII & secret trên toàn bộ 80 tệp báo cáo/script/test/log/review/diff: **`CLEAN (0 hit)`**.
