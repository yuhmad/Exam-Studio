# Independent Wave 4 Verification Report — IT3120 (PTTKHT)

- **Subject:** `it3120` — Phân tích & Thiết kế Hệ thống (Systems Analysis & Design)
- **Verified (UTC):** `2026-12-08T21:35:00Z`
- **Verifier:** `source-auditor` (strictly independent & **read-only** on `public/packs/it3120/`)
- **Pack Version:** `1.0.0` (updated `2026-12-08T21:30:19Z`, **9/9 shards** present)
- **Verdict:** **`PASS_WITH_P1_POLISH`** (**0 `P0_BLOCKER`**, **5 `P1_QUALITY`**, **3 `INFO`**)

---

## 1. Automated Gate Summary

| Check Command | Exit | Key Result |
| --- | :---: | --- |
| `node scripts/validate-content.mjs --subject it3120 --json` | `0` | `ok: true`, `brokenSourceLinks: 0`, `missingFigures: 0`, `examContaminations: 0` |
| `node scripts/audit_content_quality.mjs --subject it3120` | `0` | **`ERROR: 0`**, `WARN: 12`, `INFO: 3` — **66/66** KaTeX render OK (`throwOnError: true`), **0** zero-width/PUA/control chars, **0** Hint-1 spoilers (`REG-015`), **0** anti-shuffle hardcoded letters (`REG-016`), **0** raw PII leaks, **207** referenced figures verified valid magic bytes |
| `scripts/update_coverage_ledger.py --subject it3120 --allow-partial --dry-run` | `0` | `38` files (`34` actionable): `EXTRACTED=23`, `PARTIAL=6`, `ESSAY/RUBRIC=5`, `NEAR_DUP=2`, `ADMIN=2`, **`NOT_YET=0`** (`82.4%` full, **`100.0%` touched**) |

### Pack Counts (`public/packs/it3120/`)

- **Chapters / Topics / Lessons:** `10` chapters, `19` topics, `14` lessons (`selfCheckQuestionIds: []` on all 14 — see §4)
- **Questions:** **`321`** unique (`318` source + `3` `GENERATED_PRACTICE`; `279` `single_choice`, `42` `multiple_choice` [36 `VERIFIED` multi-select, all with 2 correct options], `0` `true_false`; `33` multi-exam questions / `35` cross-exam appearances)
  - Verification tiers: `VERIFIED: 129` (`40.2%`), `PROVISIONAL: 137` (`42.7%`), `CONFLICTING: 11` (`3.4%`), `UNVERIFIED: 44` (`13.7%`)
  - Provenance basis: `OFFICIAL_KEY: 36`, `EMBEDDED_LMS_KEY: 90`, `LECTURER_SLIDE_PROOF: 3`, `COMMUNITY_OR_STUDENT_KEY: 137`, `CONFLICTING_SOURCES: 11`, `NO_KEY_AVAILABLE: 44`
  - Source types: `ORIGINAL_FINAL_EXAM: 184`, `ORIGINAL_QUIZ: 88`, `ORIGINAL_OTHER_SOURCE: 46`, `ADAPTED_SOURCE: 0`, `GENERATED_PRACTICE: 3`
- **Exams / CheatSheets / Flashcards / Materials / Contexts:** `18` exams (`11 COMPLETE`, `5 PARTIAL`, `2 EXCERPT`), `2` cheatsheets, `80` flashcards, `38` materials, `0` contexts
- **Mock Blueprint Pool Check (`20` Qs / `35` min):** **10/10 chapters PASS** — every chapter has `VERIFIED >= 5` vs quota `1–3` (0 shortfalls).

---

## 2. Independent Answer-Key & Provenance Spot-Check (Raw PDFs)

Total verified against raw PDF text layers / official tables / `.work/ocr/vector-keys.json`: **61 Tier-1 questions + 11 `CONFLICTING` + 3 `GENERATED_PRACTICE` = 75 questions (`100%` key agreement, `0` wrong keys!)**.

| Source Material | Scope Checked | Result | Verified Samples / Notes |
| --- | --- | :---: | --- |
| `it3120-mat-024` (CK 20232, p6 `Lời giải tham chiếu`) | **Full 20/20** programmatic | **20/20 MATCH** | `Q1:A, Q2:C, Q3:C, Q4:A, Q5:C ... Q19:B, Q20:A` — `0` diffs |
| `it3120-mat-025` (CK 20241, p5 `Đáp án`) | **Full 16/16** programmatic | **16/16 MATCH** | `Q1:B, Q2:C, Q3:A, Q4:C, Q5:A ... Q15:D, Q16:D` — `0` diffs |
| `it3120-mat-027` (CK 20251, Moodle 4.00/4.00) | **Full 11/11** radio-dot MCQs | **11/11 MATCH** | Incl. **`it3120-q-ck251-002` (Q2 p2 → `C` diagram option)**, `Q1:B, Q5:B, Q6:D, Q9:B, Q10:B, Q11:B, Q13:B, Q14:B, Q15:D, Q16:D` (`Q3,4,7,8,12` are non-radio interactive drag-drop/diagram items) |
| `it3120-mat-026` (CK 20242, Kíp 3/4/5, `60 VERIFIED`) | **10** verbatim PDF spot-checks incl. **all 3 geometry fixes** | **10/10 MATCH** | **p4 Q6** (`ck242k3-006` → `B: Chọn Sản Phẩm`) ✅; **p5 Q8** (`ck242k3-008` → `A: Sách, B: Phiếu mượn sách`) ✅; **p28 Q17** (`ck242k4-017` → `A: Nút bấm., B: Liên kết (Web).`) ✅; plus `p1 Q1 (A)`, `p4 Q5 (A,D)`, `p10 Q16 (B,D)`, `p19 Q1 (B,C)`, `p19 Q2 (D)`, `p28 Q16 (B)`, `p37 Q1 (A,B)`, `p47 Q20 (C,D)` |
| `it3120-mat-036` (Tổng ôn 1, `20 VERIFIED`) | **4** verbatim PDF spot-checks | **4/4 MATCH** | `to242a-001` (`C,D`: *Giới hạn truy cập, Kiểu dữ liệu*), `002` (`C`), `003` (`B`), `004` (`D`) |
| Tier 2 `CONFLICTING` (`mat-023` ×2, `mat-022`/`oosad-pp2` ×9) | **Full 11/11** | **11/11 VALID** | All 11 have `competingAnswers.length === 2`, `correctOptionIds: []` (never auto-graded!), `0` invalid `optionIds`, distinct cited sources |
| `GENERATED_PRACTICE` (`gen-001`, `gen-002`, `gen-006`) | **Full 3/3** vs raw slides + `exams.json` | **3/3 ISOLATED** | **0/3** inside any `OriginalExam.questionOrder`. Answers & arithmetic (`gen-002` ROI = `(1200-1000)/1000 = 20%`) verified exact. *(See P1-5: `gen-006` slide page is `p17`, not `p16`.)* |

---

## 3. Findings by Severity

### `P0_BLOCKER` (0 items)
None. Safe for release gate schema, grading integrity, KaTeX, and privacy checks.

### `P1_QUALITY` (5 items — worth fixing in polish pass)

1. **`P1-1` — Stray placeholder option `'Phương án A'` & unmerged duplicate pair (`mat-023`):**
   - `it3120-q-ck222a-013` (`mat-023` p8, Câu 20, `PROVISIONAL`) has **5 options** where `opt-a` is literal placeholder **`"Phương án A"`** (with `figureRefs: []` — the *only* such placeholder across all 321 questions!), while `opt-b..e` are identical to the 4 options of `it3120-q-ck222b-011` (`mat-023` p15, Câu 8, `PROVISIONAL`): *"Các sơ đồ nào thể hiện khía cạnh động của hệ thống?"*.
   - **Recommended fix:** Remove stray `opt-a` and merge `it3120-q-ck222a-013` ↔ `it3120-q-ck222b-011` into one canonical question preserving both `originalExamRefs` (`20222-kip3-a` Q20 & `20222-kip3-b` Q8).
2. **`P1-2` — Minor keyword-based chapter misclassifications (`it3120-ch-09` spot-check):**
   - `it3120-q-ck242k3-008` (*"chọn các tên lớp lĩnh vực"* — `Sách`, `Phiếu mượn sách`) is placed in `it3120-ch-09` (`UI Design`) because distractor C mentions `"Giao diện"`; should move to `it3120-ch-05` (`it3120-tp-oo-fundamentals`) or `it3120-ch-06` (`it3120-tp-bce-analysis`).
   - `it3120-q-to242a-019` (*"thiết kế lưu trữ cố định"*) is placed in `it3120-ch-09` (`UI Design`); should move to `it3120-ch-10` (`it3120-tp-or-mapping`).
   - Recommend also glancing at `it3120-q-ck242k5-015` & `it3120-q-ck242k4-016` (`ch-04` mentions interface).
3. **`P1-3` — Off-by-1 slide page citation on `it3120-q-gen-006`:**
   - Question asks about **OCP (Open–Closed Principle)** and cites `it3120-mat-010` (`l08-Design.pdf`) **`pdfPage: 16`**, which covers *Single Responsibility Principle (SRP)*. Actual **Open/Close** slide is **`pdfPage: 17`**.
4. **`P1-4` — Repetitive chapter-template `correctReasoning` (`95 / 321` = `29.6%`):**
   - `audit_content_quality.mjs` flagged `11` clusters (`5–15` questions each, totaling `95` questions) sharing verbatim chapter-level `"Cơ sở lý thuyết: ..."` text without question-specific rationale (largest clusters: `15` & `10` Qs on Sequence/Communication diagrams, `13` & `6` Qs on Use Case diagrams, `11` Qs on class relationships, `9` Qs on OO basics). Still substantive Vietnamese theory (not lazy `"theo khóa"`), but adding 1 question-specific sentence improves learning value.
5. **`P1-5` — Empty `selfCheckQuestionIds: []` across all `14 / 14` lessons:**
   - Inline lesson self-check widgets won't show questions until wired. Suggested `VERIFIED` pairs provided in §4 below.

### `INFO` (3 items)

1. **Minor pdfTeX kerning missing space (2 questions):** `"dịch vụcó thể là người"` in `it3120-q-ck221l-021.stem` and `it3120-q-ck221c-012.stem` (fix → `"dịch vụ có thể là người"`).
2. **Unreferenced figures (`106 / 313` files):** `public/figures/it3120/` holds `313` files (`14.61 MiB`); `207` are actively referenced in the pack, `106` are unused slide/exam crops (consider pruning or attaching unused high-value UML crops before final production build to trim deploy footprint).
3. **Source coverage ledger status (`6` `PARTIALLY_EXTRACTED`):** `mat-015` (5 refs — near-dup of `mat-022`), `mat-017` (4 refs — near-dup of `mat-022`), `mat-020` (5/46p OCR sample), `mat-023` (33/48 candidates), `mat-027` (11/16 — other 5 are non-MCQ drag-drop), `mat-029` (46/158 supplementary midterm pool). All accurately marked `PARTIAL` in `exams.json`; `0` files left `NOT_YET_EXTRACTED`.

---

## 4. Suggested `selfCheckQuestionIds` (2 `VERIFIED` Qs per Lesson — 28 unique IDs)

All 28 IDs below exist in `public/packs/it3120/questions.json` and have `verificationStatus === "VERIFIED"`:

| Lesson ID | Chapter | Suggested `selfCheckQuestionIds` | Notes |
| --- | --- | --- | --- |
| `it3120-les-01-system-sdlc-rup` | `ch-01` | `["it3120-q-ck242k3-020", "it3120-q-ck242k4-020"]` | Exact topic `it3120-tp-system-sdlc` |
| `it3120-les-02-feasibility-planning` | `ch-02` | `["it3120-q-ck242k3-007", "it3120-q-ck242k4-006"]` | Exact topic `it3120-tp-feasibility-planning` |
| `it3120-les-03-requirements-engineering` | `ch-03` | `["it3120-q-ck242k3-005", "it3120-q-ck242k4-005"]` | Exact topic `it3120-tp-req-classification` |
| `it3120-les-04-business-activity-diagram` | `ch-04` | `["it3120-q-to242a-017", "it3120-q-ck242k3-006"]` | `tp-activity-diagram` has 0 direct `VERIFIED`; ch-04 flow/event match |
| `it3120-les-05-use-case-modeling` | `ch-04` | `["it3120-q-ck242k4-001", "it3120-q-ck242k4-007"]` | Exact topic `it3120-tp-use-case` |
| `it3120-les-06-oo-class-fundamentals` | `ch-05` | `["it3120-q-ck242k3-002", "it3120-q-ck242k3-009"]` | Exact topic `it3120-tp-oo-fundamentals` |
| `it3120-les-07-class-relationships-ad` | `ch-05` | `["it3120-q-ck242k4-002", "it3120-q-ck242k4-008"]` | Exact topic `it3120-tp-class-relationships` |
| `it3120-les-08-uc-structural-bce` | `ch-06` | `["it3120-q-ck242k3-003", "it3120-q-ck242k3-004"]` | `tp-bce-analysis` has 0 direct `VERIFIED`; ch-06 match *(also `ck242k3-008` once moved!)* |
| `it3120-les-09-interaction-sequence-comm` | `ch-06` | `["it3120-q-ck242k3-010", "it3120-q-ck242k3-011"]` | Exact topic `it3120-tp-interaction-diagrams` |
| `it3120-les-10-state-machine-diagram` | `ch-06` | `["it3120-q-ck232-002", "it3120-q-ck232-003"]` | Exact topic `it3120-tp-state-machine` |
| `it3120-les-11-architecture-views-patterns` | `ch-07` | `["it3120-q-ck242k3-012", "it3120-q-ck242k3-013"]` | Exact topic `it3120-tp-arch-views-patterns` |
| `it3120-les-12-system-design-solid-patterns` | `ch-08` | `["it3120-q-ck242k4-018", "it3120-q-ck251-001"]` | Exact topic `it3120-tp-design-principles` |
| `it3120-les-13-ui-interface-design` | `ch-09` | `["it3120-q-ck242k3-016", "it3120-q-ck242k3-017"]` | True UI questions (avoided misclassified `ck242k3-008`) |
| `it3120-les-14-detailed-class-db-mapping` | `ch-10` | `["it3120-q-ck242k3-015", "it3120-q-ck242k4-014"]` | Exact topic `it3120-tp-or-mapping` |
