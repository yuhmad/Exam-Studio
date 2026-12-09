# Báo cáo Kiểm thử & Xác minh — Wave B7 (Swarm B v1.1)

- **Ngày chạy:** `2026-12-09` (kết quả tươi sau khi tích hợp đủ 14/14 batch vào `public/packs/`)
- **Nhánh / Baseline:** `feature/content-completion` @ `498a842`
- **Node modules:** bản sao cô lập APFS CoW (`cp -cR`) trong worktree; Python `/opt/anaconda3/bin/python3`.

## 1. Bảng tổng hợp kết quả cổng kiểm thử

| # | Lệnh kiểm thử | Exit Code | Kết quả tóm tắt |
| ---: | --- | :---: | --- |
| 1 | `node scripts/validate-content.mjs` | **0** | **PASS** — 0 error, 0 warning, 0 broken source link, 0 exam contamination (1.607 Q, 42 exams, 44 lessons, 245 cards, 7 sheets, 141 mats) |
| 2 | `node scripts/audit_content_quality.mjs` | **0** | **PASS** — `ERROR=0`, `WARN=16` (100% là `WARN:UNMERGED_DUPLICATE_QUESTION` cố ý do giữ nguyên ID v1.0.0 theo Option B `#49`), `INFO=3` (`UNUSED_FIGURES`), `KaTeX=5533 (err=0)`, `Figures=500 (26.7 MiB)`, `PDFTEX_KERNING_CANDIDATE: 2 → 0` |
| 3 | `/opt/anaconda3/bin/python3 scripts/verify_math_it3190.py --self-test` | **0** | **PASS** — `ALL 13 FORMULA SUITES PASSED (0 failures)` |
| 4 | `/opt/anaconda3/bin/python3 scripts/verify_math_it3190_v11.py` | **0** | **PASS** — `30/30 PASS, 0 FAIL (all 27 scriptVerified covered)` (sau khi bổ sung `verify_gk261_011_supervised_discretization` cho câu mới từ `ml-extractor`; log đầy đủ tại [verify-math-it3190-v11.txt](./evidence/verify-math-it3190-v11.txt)) |
| 5 | `npm run test` (`vitest run`) | **0** | **PASS** — `7/7` test files, `111/111` tests passed trong `2.00s` (gồm 22 test Zod/markdown `content-integrity.test.ts` + 8 test mới `swarm-b-content-regression.test.ts`) |
| 6 | `npm run typecheck` (`tsc --noEmit`) | **0** | **PASS** — `0` lỗi TypeScript |
| 7 | `npm run build` (`tsc --noEmit && vite build`) | **0** | **PASS** — `built in 2.95s`, tạo `dist/` sạch (chạy tuần tự 1 tiến trình; bỏ qua Playwright E2E theo chỉ thị `#71`) |

> **Lưu ý về exit code của `audit_content_quality.mjs`:** script thoát `0` khi `ERROR === 0` (chỉ thoát `1` trên `WARN` khi truyền cờ `--fail-on-warn`). Lần chạy đầu của `verify_math_it3190_v11.py` thoát `1` do phát hiện `['it3190-q-gk261-011']` (câu `PROVISIONAL` mới do `ml-extractor` bổ sung song song có cờ `scriptVerified: true`); sau khi thêm hàm kiểm chứng `verify_gk261_011_supervised_discretization` và chạy lại, script đạt `30/30 PASS (exit 0)`.

---

## 2. Output nguyên văn (verbatim)

### 2.1. `node scripts/validate-content.mjs` (exit `0`)

```text
=== Exam Studio Content Pack Validation ===

| Subject | Unique Q | Source Q |  VER | PROV | CONF | UNVER | Gen Q |    DupRefs | Exams(C/P/E) | Lessons | Cards | Sheets | Mats | BrokenSrc |
|---------|--------:-|--------:-|----:-|----:-|----:-|-----:-|-----:-|----------:-|------------:-|-------:-|-----:-|------:-|----:-|---------:-|
| IT3190  |      141 |      123 |  135 |    3 |    2 |     1 |    18 |   63 (+93) |        0/5/0 |      14 |    77 |      2 |   20 |         0 |
| IT3180  |     1003 |     1003 |  943 |   38 |    6 |    16 |     0 |   74 (+84) |       15/4/0 |      16 |    84 |      3 |   83 |         0 |
| IT3120  |      463 |      458 |  429 |   26 |    6 |     2 |     5 |   41 (+45) |       14/2/2 |      14 |    84 |      2 |   38 |         0 |
| TOTAL   |     1607 |     1584 | 1507 |   67 |   14 |    19 |    23 | 178 (+222) |      29/11/2 |      44 |   245 |      7 |  141 |         0 |

Result: PASS — 0 error(s), 0 warning(s), 0 broken source link(s), 0 exam contamination(s).
```

### 2.2. `node scripts/audit_content_quality.mjs` (exit `0`)

```text
=== Content Quality Audit [packs-strict] ===
  it3190: shards=9/9 | Q=141 L=14 E=5 CS=2 FC=77 M=20 | katex=4780 (err=0) | figs=5 ref / 11 disk (1.43 MiB, 6 unused)
  it3180: shards=9/9 | Q=1003 L=16 E=19 CS=3 FC=84 M=83 | katex=652 (err=0) | figs=103 ref / 168 disk (9.26 MiB, 65 unused)
  it3120: shards=9/9 | Q=463 L=14 E=18 CS=2 FC=84 M=38 | katex=101 (err=0) | figs=218 ref / 321 disk (16.01 MiB, 103 unused)
  TOTALS: ERROR=0 | WARN=16 | INFO=3 | KaTeX=5533 | Figures=500 (26.7 MiB)
  Checks triggered:
    - INFO:UNUSED_FIGURES: 3
        * it3190/figures: 6/11 files in public/figures/it3190/ are unreferenced.
        * it3180/figures: 65/168 files in public/figures/it3180/ are unreferenced.
        * it3120/figures: 103/321 files in public/figures/it3120/ are unreferenced.
    - WARN:UNMERGED_DUPLICATE_QUESTION: 16
```

**Giải trình toàn bộ 16/16 `WARN:UNMERGED_DUPLICATE_QUESTION`** (`allBothBase=True`, `jaccard=1.0`, `16/16 VERIFIED ↔ VERIFIED`, `16/16 keyParity=True`, `0` câu mới v1.1; xuất hiện do các verifier đã làm sạch đuôi UI Moodle `"Correct"`/`"1.00"`, timer `"1:07:10"`, ghi chú đè và gắn lại ảnh gốc bị thiếu — **cố ý giữ nguyên ID v1.0.0 theo quyết định Option B `#49`** để không làm hỏng bookmark/tiến độ Dexie trước khi v1.2 hỗ trợ `aliasIds`):

- **IT3180 (6 cặp):** `lms-197 ↔ lms-202`, `lms-198 ↔ lms-206`, `lms-199 ↔ lms-200`, `lms-201 ↔ lms-205`, `lms-203 ↔ lms-204` (5 cặp Quiz 0701 sau khi dọn suffix Moodle), `lms-249 ↔ f71-023` (sau khi gắn lại `it3180-fig-m64-p175-01.png`).
- **IT3120 (10 cặp):** `ck222a-002 ↔ ck222b-013`, `ck222a-003 ↔ ck211-002`, `ck222a-004 ↔ ck222b-017`, `ck222a-006 ↔ ck222b-009`, `ck222a-007 ↔ ck222b-018`, `ck222a-008 ↔ ck222b-010`, `ck222a-010 ↔ ck222b-016`, `ck222a-012 ↔ ck222b-014`, `ck222a-014 ↔ ck222b-012`, `ck222b-007 ↔ ck211-001` (8 cặp kíp 3 + 2 cặp liên kỳ `mat-020` sau khi dọn timer `1:07:10` / khôi phục stem đầy đủ).
- Chi tiết đầy đủ cả 25 cặp (16 exact + 9 semantic/variant) nằm tại [DUPLICATE-ALIAS-MAP.json](./DUPLICATE-ALIAS-MAP.json).
- *Ghi chú `INFO:UNUSED_FIGURES` (IT3190 tăng `5 → 6`):* `it3190-q-ck211-033` chuyển sang ảnh bảng sạch `v11-mv-ck211-033-table.png`, giữ lại ảnh Moodle card v1.0.0 cũ trên đĩa (không xóa asset v1.0.0). IT3120 giảm `106 → 103` do tái sử dụng 3 ảnh `it3120-fig-m29-{p10-02,p11-01,p14-01}.png`.

### 2.3. Kiểm chứng toán học IT3190 (exit `0` cả hai)

```text
verify_math_it3190.py --self-test: ALL 13 FORMULA SUITES PASSED (0 failures).
SUMMARY: 30/30 PASS, 0 FAIL (all 27 scriptVerified covered)
```

*(Chi tiết 30/30 bài kiểm tra: [evidence/verify-math-it3190-v11.txt](./evidence/verify-math-it3190-v11.txt).)*

### 2.4. `npm run test` (`vitest run`, exit `0`)

```text
 ✓ tests/unit/css-contracts.test.ts (10 tests) 284ms
 ✓ tests/unit/content-integrity.test.ts (22 tests) 283ms
 ✓ tests/unit/swarm-b-content-regression.test.ts (8 tests) 119ms
 ✓ tests/unit/storage.test.ts (8 tests) 101ms
 ✓ tests/unit/components.test.tsx (12 tests) 149ms
 ✓ tests/unit/engine.test.ts (18 tests) 20ms
 ✓ tests/unit/utils.test.ts (33 tests) 15ms

 Test Files  7 passed (7)
      Tests  111 passed (111)
   Duration  2.00s
```

### 2.5. `npm run typecheck` (exit `0`) & `npm run build` (exit `0`)

```text
> exam-studio@1.0.0 typecheck
> tsc --noEmit
(exit 0 — 0 errors)

> exam-studio@1.0.0 build
> tsc --noEmit && vite build
✓ built in 2.95s
```

### 2.6. Kiểm tra Regression Suite mới (`tests/unit/swarm-b-content-regression.test.ts`)

Cả 8/8 kiểm tra hồi quy đều `PASS`:
- `(a)` Bảo toàn 1.185/1.185 ID câu hỏi baseline v1.0.0.
- `(b)` `0` câu `CONFLICTING` / `UNVERIFIED` có `correctOptionIds` khác rỗng.
- `(c)` 100% câu `CONFLICTING` (14/14) có `answerProvenance.competingAnswers.length >= 2`.
- `(d)` 100% `lesson.selfCheckQuestionIds` (118/118) tồn tại và ở trạng thái `VERIFIED`.
- `(e)` `0` câu `GENERATED_PRACTICE` trong `OriginalExam.questionOrder`.
- `(f)` `0` chuỗi rò rỉ UI Moodle (`Correct Mark 1.00`, trailing ` Correct`, `\n1.00`) hay lưới OMR (`⚪`).
- `(g)` `0` ứng viên MSSV 8 chữ số, email thật (ngoài domain mẫu) hay `fbclid` trong `public/packs/`.
- `(h)` `0` mục `APPROVED_PUBLIC` hoặc `APPROVED_OPEN_LICENSE` trong `docs/content/PUBLICATION-MANIFEST.json`.
