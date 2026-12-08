# Independent Wave 4 Verification Report — IT3180 (CNPM)

- **Subject:** `it3180` — Nhập môn Công nghệ phần mềm (Software Engineering)
- **Verified (UTC):** `2026-12-08T21:49:27Z`
- **Verifier:** `source-auditor` (strictly independent & **read-only** on `public/packs/it3180/` and raw `CNPM IT3180/`)
- **Pack Version:** `1.0.0` (manifest `updatedAt: 2026-12-08T21:41:33Z`, **9/9 shards** present; re-verified after `#103` `lessons.json` self-check update)
- **Verdict:** **`PASS_WITH_P1_POLISH`** (**0 `P0_BLOCKER`**, **3 `P1_QUALITY`**, **4 `INFO`**)

---

## 1. Automated Gate Summary

| Check Command | Exit | Key Result |
| --- | :---: | --- |
| `node scripts/validate-content.mjs --subject it3180 --json` *(+ post-`#103` re-run)* | `0` | `ok: true`, `0 error(s), 0 warning(s)`, `brokenSourceLinks: 0`, `missingFigures: 0`, `examContaminations: 0` |
| `node scripts/audit_content_quality.mjs --subject it3180` *(post-`#103` re-run)* | `0` | **`ERROR: 0`**, **`WARN: 4`**, **`INFO: 1`** — **501/501** KaTeX render OK (`err=0`), **0** zero-width/PUA/control chars, **0** kerning issues, **0** Hint-1 spoilers (`REG-015`), **0** lazy boilerplate/repetitive explanations, **0** duplicate option text, **0** unmerged duplicate questions, **0** raw PII leaks, **72** referenced figures verified valid (`137` on disk, `7.87 MiB`) |
| `/opt/anaconda3/bin/python3 scripts/update_coverage_ledger.py --subject it3180 --allow-partial --dry-run` | `0` | `83` files (`79` actionable): `EXTRACTED=66`, `PARTIAL=3`, `ESSAY=4`, `NEAR_DUP=3`, `DUP=1`, `ADMIN=0`, `NOT_YET=6` (**`88.6%` full**, **`92.4%` touched**; `ocrWorkPages=218`) |

### Pack Counts (`public/packs/it3180/`)

- **Chapters / Topics / Lessons:** `9` chapters (`it3180-ch-01`..`09`), `23` topics, `16` lessons (**`16/16` populated** with **`48/48` unique `VERIFIED` `selfCheckQuestionIds`** — `3`/lesson, `100%` matching `chapterId`, `0` invalid refs, verified post-`#103`)
- **Questions:** **`723`** unique (`723` source, `0` generated; `62` multi-exam questions / `+69` duplicate appearances; `65` questions with figures)
  - Verification tiers: **`VERIFIED: 683` (`94.5%`)**, `PROVISIONAL: 11` (`1.5%`), **`CONFLICTING: 6` (`0.8%`)**, `UNVERIFIED: 23` (`3.2%`)
  - Question types: `single_choice: 655`, `multiple_choice: 40` (`VERIFIED` key counts: 4 keys × `7`, 3 keys × `19`, 2 keys × `11`, 1 key × `3` — see `P1-1`), `true_false: 28`
  - Source types: `ORIGINAL_FINAL_EXAM: 64`, `ORIGINAL_QUIZ: 488`, `ORIGINAL_OTHER_SOURCE: 171`, `ADAPTED_SOURCE: 0`, `GENERATED_PRACTICE: 0`
  - Provenance basis: `EMBEDDED_LMS_KEY: 516`, `OFFICIAL_KEY: 146`, `NO_KEY_AVAILABLE: 23`, `LECTURER_SLIDE_PROOF: 15`, `COMMUNITY_OR_STUDENT_KEY: 10`, `CONFLICTING_SOURCES: 6`, `TEXTBOOK_OR_MATH_PROOF: 6`, `INDEPENDENT_SOLVE: 1`
  - Difficulty: `FOUNDATION: 284`, `STANDARD: 396`, `ADVANCED: 43`
- **Exams / CheatSheets / Flashcards / Materials / Contexts:** `17` exams (`13 COMPLETE`, `4 PARTIAL`, `0 EXCERPT`), `3` cheatsheets, `81` flashcards, `83` materials, `0` contexts

### `defaultMockBlueprint` Pool Feasibility (`40` Qs / `60` min — Quota Sum `= 40`)

**9/9 chapters PASS** with wide headroom (every chapter has `VERIFIED >= 12×` its quota; `0` shortfalls):

| Chapter | Quota | `VERIFIED` Pool | Total Qs | Margin | Status |
| --- | :---: | :---: | :---: | :---: | :---: |
| `it3180-ch-01` | 2 | 35 | 36 | +33 | PASS |
| `it3180-ch-02` | 4 | 70 | 71 | +66 | PASS |
| `it3180-ch-03` | 4 | 65 | 66 | +61 | PASS |
| `it3180-ch-04` | 4 | 48 | 50 | +44 | PASS |
| `it3180-ch-05` | 4 | 81 | 84 | +77 | PASS |
| `it3180-ch-06` | 7 | 112 | 129 | +105 | PASS |
| `it3180-ch-07` | 6 | 112 | 125 | +106 | PASS |
| `it3180-ch-08` | 3 | 54 | 54 | +51 | PASS |
| `it3180-ch-09` | 6 | 106 | 108 | +100 | PASS |
| **Total** | **40** | **683** | **723** | **+643** | **9/9 PASS** |

### Honest Coverage Ledger Breakdown (`83` files, `--dry-run`)

- **`EXTRACTED` (66):** core slides, official AMC exams, Moodle LMS `mat-060`/`063`/`064`, MS Forms `mat-071`, MOOC `mat-067`, `mat-082`/`083`, etc.
- **`PARTIALLY_EXTRACTED` (3):** `it3180-mat-061` (`320` Qs + `2` lessons, unioned with `mat-064`), `it3180-mat-068` (GK 20231, `0` Qs / `1` lesson), `it3180-mat-074` (thi thử 20221, `24` Qs).
- **`ESSAY_OR_RUBRIC_REFERENCE` (4):** `it3180-mat-070`, `it3180-mat-077`, `it3180-mat-078` (`1` lesson), `it3180-mat-079`.
- **`NEAR_DUPLICATE_SKIPPED` (3):** `it3180-mat-065`, `it3180-mat-073`, `it3180-mat-081`.
- **`DUPLICATE_ALIAS` (1):** `it3180-mat-069` (`→ it3180-mat-060`, exact SHA-256 duplicate).
- **`NOT_YET_EXTRACTED` (6):** `it3180-mat-035` (`C7.4-Ex`), `it3180-mat-043` (`C8.4-Ex`), `it3180-mat-062` (`Quiz.pdf`, 35p scan), `it3180-mat-066` (`CK 20211`, 25p `HOLD_PRIVACY`), `it3180-mat-072` (`quiz cô Mai Anh`, 61p `HOLD_PRIVACY`), `it3180-mat-075` (`ôn tập CK 20252`, 88p scan).

---

## 2. Independent Answer-Key & Provenance Spot-Check

Verified **`273` keyed questions programmatically** (against `.work/ocr/vector-keys.json` & `.work/parsed/*.json`, de-duplicated across `mat-080` Q1/`mat-076` Q16 overlap and excluding `m80-043` counted once under `CONFLICTING`: `53 + 93 + 42 + 85 = 273`) **+ `15` `mat-071` `UNVERIFIED` diagram items + `27` manual / raw-PDF verbatim checks** (`21` content spot-checks + all `6` `CONFLICTING` entries). **Result: `0` wrong answer keys (`300/300` = `100%` agreement on keyed/conflict checks; `0` false `VERIFIED` promotions).**

| Source Material | Scope Checked | Result | Verified Details / Notes |
| --- | --- | :---: | --- |
| `it3180-mat-080` (AMC `A-32`, 54 Qs) | **Full 54/54** vs `vector-keys.json` | **54/54 VALID** | **53/54** exact option match; sole exception `it3180-q-m80-043` intentionally escalated to `CONFLICTING` (`[]`) vs `mat-064` p234 (`opt-d` vs `opt-b`, verified on raw `mat-080` p7 & `mat-064` p234). |
| `it3180-mat-076` (AMC `Corrected`, 94 Qs) | **Full 94/94** vs `vector-keys.json` | **94/94 MATCH** | **93/94** exact label match; sole label diff `it3180-q-m80-001` (merged with `mat-076` Q16) verified **identical answer text** (*"Khi dự án có yêu cầu rõ ràng, ít thay đổi"*, `A` in `mat-080` vs shuffled `D` in `mat-076`). |
| `it3180-mat-063` (Moodle LMS Final, 50 Qs) | **42/42** direct (+8 merged into canonical Qs) | **42/42 MATCH** | `40/42` auto-matched; `2/2` parser diffs (`m63-024`, `m63-025`) verified **verbatim against raw `mat-063` PDF p10** (`m63-024`: `A: Rủi ro là các yếu tố ngẫu nhiên...`; `m63-025`: `C: Là các yêu cầu về dữ liệu...` — `.work/parsed` had substring-overmatched a 2nd option). |
| `it3180-mat-071` (MS Forms `100/100` Sec A) | **Full 100/100** linked | **85/85 VERIFIED + 15/15 UNVERIFIED** | `73` exact prefix matches + **`12` wrapped-line semantic matches** (`f71-002, 007, 020, 039, 055, 069, 070, 072, 073, 076, 083, 097` — pack correctly de-interleaved wrapped PDF lines). Remaining **`15` diagram-dependent items** honestly kept `UNVERIFIED` (`[]`, `figureRefs: []`). |
| `mat-064` ∪ `mat-061` — `multiple_choice` | **4** raw PDF verbatim | **4/4 MATCH** | `lms-159` (`mat-064` p108, 3 keys), `lms-308` (p225, 3 keys), `lms-319` (p231, 4 keys), `lms-336` (p237, 3 keys) — all multi-key texts verified verbatim. |
| `mat-064` ∪ `mat-061` — `true_false` | **4** raw PDF verbatim | **4/4 MATCH** | `lms-006` (`mat-064` p4 → `Sai`), `lms-181` (p121 → `Đúng (True)`), `lms-348` (p247 → `Sai (False)`), `lms-366` (p262 → `Đúng (True)`). |
| `mat-064` ∪ `mat-061` — `single_choice` | **4** raw PDF verbatim | **4/4 MATCH** | `lms-010` (`mat-064` p5 → `Tất cả các yếu tố này`), `lms-169` (`mat-064` p114/142 & `mat-061` p97/125 — 4/4 identical `opt-c`), `lms-210` (p148 → `Mẫu thiết kế (Design patterns)`), `lms-325` (p232 → `Đáp ứng được các yêu cầu kĩ thuật của nó`). |
| `mat-061` — 3 flagged `WARN` Qs | **3/3** raw PDF verbatim | **3/3 KEY MATCH** *(type polish)* | `lms-293` (p193: `<1, 5, false>`), `lms-294` (p194: `<4, 8, true>`), `lms-296` (p196: `<2, 8, false>`). All 3 use singular `The correct answer is:` — **no missing 2nd key**; only `questionType` should change to `single_choice` (`P1-1`). |
| `mat-082`/`083`, `mat-067`, `mat-074` | **6** manual spot-checks + tier audit | **6/6 SOUND** | `m82-001/002`, `m67-001/004`, `m74-004/005`. Student red/blue marks are **not** blindly promoted (`mat-082`/`083`: `10V / 2C / 8P`; `mat-067`: `35V / 2C / 2P / 5U`; `mat-074`: `20V / 1P / 3U`). |
| All `CONFLICTING` questions | **Full 6/6** audit | **6/6 VALID** | Every entry has `correctOptionIds: []`, `answerProvenance.basis: "CONFLICTING_SOURCES"`, `competingAnswers.length === 2`, valid `optionIds`, and distinct real citations (see table below). |

### All 6 `CONFLICTING` Entries Verified

| Question ID | `correctOptionIds` | Competing Option Sets | Cited Sources (verified real & distinct) |
| --- | :---: | :---: | --- |
| `it3180-q-m80-043` | `[]` | `['opt-d']` vs `['opt-b']` | `it3180-mat-080` p7 Câu 43 (AMC `OFFICIAL_KEY`) vs `it3180-mat-064` p234 Câu 10 (Moodle `EMBEDDED_LMS_KEY`) |
| `it3180-q-m82-003` | `[]` | `['opt-a']` vs `['opt-d']` | `it3180-mat-083` Câu 7 + Slide C7.1 (`it3180-mat-032` p5) vs `it3180-mat-082` Câu 3 (student red mark) |
| `it3180-q-m82-015` | `[]` | `['opt-b']` vs `['opt-d']` | `it3180-mat-082` Câu 15 (student red mark) vs `it3180-mat-083` Câu 15 (student red mark) |
| `it3180-q-m67-005` | `[]` | `['opt-a']` vs `['opt-d']` | Red circle + Slide C4.1 (`it3180-mat-015` p5) vs ungraded student blue radio (`it3180-mat-067` p3) *(see `P1-2` for minor rationale wording note)* |
| `it3180-q-m67-011` | `[]` | `['opt-b']` vs `['opt-d']` | Scrum Guide + Slide C3.4 (`it3180-mat-014` p7) vs ungraded student blue radio (`it3180-mat-067` p5) |
| `it3180-q-lms-188` | `[]` | `['opt-b']` vs `['opt-c']` | Official sample CK 20252 (AMC) + Slide C6.5 p24 (UML 2.x `A «include» B`) vs Moodle LMS 20242 (`mat-064` p133, `mat-061`, `mat-060`) |

---

## 3. Findings by Severity

### `P0_BLOCKER` (0 items)

None. Schema validation, grading integrity (`0` `CONFLICTING`/`UNVERIFIED` auto-graded), shard URL resolution, KaTeX rendering (`501/501`), `defaultMockBlueprint` quotas (`9/9`), lesson self-check links (`48/48` `VERIFIED`), and PII hygiene (`0` raw leaks) all pass.

### `P1_QUALITY` (3 items — recommended for quick polish pass)

1. **`P1-1` — `WARN:MULTI_CHOICE_SINGLE_KEY` on 3 `mat-061` questions (`it3180-q-lms-293`, `lms-294`, `lms-296`):**
   - Verified directly against raw `it3180-mat-061` PDF: p193 (`<1, 5, false>`), p194 (`<4, 8, true>`), and p196 (`<2, 8, false>`) all display singular **`The correct answer is:`** — the single `correctOptionId` is **complete** (not truncated).
   - **Recommended fix:** Change `questionType` from `"multiple_choice"` to `"single_choice"` on these 3 questions (eliminates 3/4 audit WARNs and renders radio buttons instead of checkboxes).
2. **`P1-2` — `it3180-q-m67-005` rationale inaccuracy & false-positive `WARN:ANTISHUFFLE_HARDCODED_LETTER`:**
   - **False-positive audit WARN explained:** `m67-005` does **not** hardcode an option letter `A–F`. `HARDCODED_LETTER_REF_RE` (`scripts/audit_content_quality.mjs:219-220`) uses `/i` + ASCII `\b`, so `"chọn phương án có"` triggers a false match on lowercase `c` before accented `ó` (`U+00F3`).
   - **Actual minor wording bug spotted during inspection:** `answerProvenance.competingAnswers[1].rationale` states that `opt-d` *"không nêu rõ cụm 'có thời hạn' ở đầu câu như PMBOK"*, whereas `opt-d.text` actually begins *"Một dự án là một tập công việc **có thời hạn** nhằm tạo ra..."*.
   - **Recommended fix:** Fix `competingAnswers[1].rationale` to state accurately that `opt-d` extends the PMBOK core definition with the triple-constraint clause (`chất lượng, thời hạn và kinh phí`). In parallel, tighten `HARDCODED_LETTER_REF_RE` in `scripts/audit_content_quality.mjs` (remove `/i` on `[A-F]` and replace `\b` with `(?![A-Za-zÀ-ỹ])`) or rephrase `"chọn phương án có"` → `"chọn phương án nêu"` to clear the last audit WARN (`WARN: 4 → 0`).
3. **`P1-3` — 15 `it3180-q-f71-*` diagram-dependent questions lack cropped images (`UNVERIFIED`):**
   - Properly marked `UNVERIFIED` with `correctOptionIds: []` so mock exams never auto-grade them.
   - **Notable UX gap:** `it3180-q-f71-059` (`it3180-mat-071` p27) displays literal placeholder option texts `['Option 3', 'Option 4', 'Option 2', 'Option 1']` with `figureRefs: []` because the 4 choices are a 2×2 UML diagram grid in the source PDF (`Option 4` was detected selected at `[318.7, 452.3, 333.8, 467.3]` in `.work/parsed/it3180-mat-071.json`).
   - **Recommended fix:** Crop & attach the p27 diagram (and remaining 14 `mat-071` figures) when running a figure enrichment pass, or temporarily hide figure-less placeholder-option items from default study browse.

### `INFO` (4 items)

1. **Unused disk figures (`INFO:UNUSED_FIGURES`):** `65/137` image files in `public/figures/it3180/` (`7.87 MiB` total) are currently unreferenced by any pack JSON; consider pruning unused crops before final Cloudflare deployment.
2. **`manifest.shards` path format consistency:** `public/packs/it3180/manifest.json` uses relative filenames (`"chapters.json"`), whereas `public/packs/it3120/manifest.json` uses root-relative paths (`"/packs/it3120/chapters.json"`). Verified `resolveShardUrl()` in `src/core/engine/packLoader.ts:255-273` handles **both** safely (`${cleanBase}/${subjectId}/${cleanRel}`), so there is **no runtime bug**; align convention across all 3 subjects only if desired for cleanliness.
3. **Cleared `.work/parsed` conflict candidate (`it3180-q-lms-169`):** `.work/parsed/conflicts-detected.json` had flagged the `actor–usecase association` question as `POTENTIAL_TRUE_ANSWER_CONFLICT`. Direct raw-PDF inspection across all 4 appearances (`mat-064` p114 & p142, `mat-061` p97 & p125) confirms **4/4 identical keys** (`opt-c`, `cardinalities`), so keeping `VERIFIED` is accurate.
4. **Honest partial coverage:** `6` files remain `NOT_YET_EXTRACTED` (including 2 `HOLD_PRIVACY` quiz/exam files and 2 large scanned PDFs) and `3` are `PARTIALLY_EXTRACTED`; all are accurately tracked without overstating coverage (`88.6%` full, `92.4%` touched).
