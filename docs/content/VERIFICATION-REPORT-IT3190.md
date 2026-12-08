# Independent Wave 4 Verification Report — IT3190 (ML&DM)

- **Subject:** `it3190` — Nhập môn Học máy & Khai phá dữ liệu (Machine Learning & Data Mining)
- **Verified (UTC):** `2026-12-08T22:00:26Z`
- **Verifier:** `source-auditor` (strictly independent & **read-only** on `public/packs/it3190/` and raw `ML&DM IT3190/`)
- **Pack Version:** `1.0.0` (manifest `updatedAt: 2026-12-09T04:45:00+07:00`, **9/9 shards** present; re-verified after `#112` `lessons.json` self-check update)
- **Verdict:** **`PASS_WITH_P1_POLISH`** (**0 `P0_BLOCKER`**, **2 `P1_QUALITY`**, **3 `INFO`**)

---

## 1. Automated Gate Summary

| Check Command | Exit | Key Result |
| --- | :---: | --- |
| `node scripts/validate-content.mjs --subject it3190 --json` *(+ post-`#112` re-run)* | `0` | `ok: true`, `0 error(s), 0 warning(s)`, `brokenSourceLinks: 0`, `missingFigures: 0`, `examContaminations: 0` |
| `node scripts/audit_content_quality.mjs --subject it3190` *(post-`#112` re-run)* | `0` | **`ERROR: 0`**, **`WARN: 0`**, **`INFO: 1`** — **`4,383 / 4,383`** KaTeX exprs OK (`err=0`), **0** zero-width/PUA/control chars, **0** kerning issues, **0** Hint-1 spoilers (`REG-015`), **0** anti-shuffle hardcoded letters (`REG-016`), **0** boilerplate/repetitive explanations, **0** duplicate option texts, **0** raw PII leaks, **5** referenced figures valid (`10` on disk, `1.35 MiB`) |
| `/opt/anaconda3/bin/python3 -B scripts/update_coverage_ledger.py --subject it3190 --dry-run` | `0` | `20` files (`19` actionable): `EXTRACTED=15`, `PARTIAL=4`, `ESSAY=0`, `NEAR_DUP=0`, `DUP=0`, `ADMIN=1`, **`NOT_YET=0`** (**`78.9%` full**, **`100.0%` touched**; `ocrWorkPages=74`) |
| `/opt/anaconda3/bin/python3 -B .work/it3190/math-verification.py` | `0` | **`23/23 PASS`** (author script reproduced) |
| Independent Python recomputation via `scripts/verify_math_it3190.py` | `0` | **`23/23 PASS, 0 FAIL`** (independent library, exact fractions/tolerances, reading directly from `questions.json` & `contexts.json` tables) |

### Pack Counts (`public/packs/it3190/`)

- **Chapters / Topics / Lessons:** `12` chapters (`it3190-ch-01`..`12`), `24` topics, `14` lessons (**`14/14` populated** with **`42/42` unique `VERIFIED` `selfCheckQuestionIds`** — `3`/lesson, `100%` matching `chapterId` AND present in `q.relatedLessonIds`, `0` invalid refs, verified post-`#112`)
- **Questions:** **`140`** unique (`122` source + `18` `GENERATED_PRACTICE`; `63` multi-exam questions / `+93` duplicate appearances; `196` total final-exam slots)
  - Verification tiers: **`VERIFIED: 125` (`89.3%`)**, `PROVISIONAL: 10` (`7.1%`), **`CONFLICTING: 4` (`2.9%`)**, **`UNVERIFIED: 1` (`0.7%`)**
  - Auto-grade safety: **`0`** `CONFLICTING`/`UNVERIFIED` entries have non-empty `correctOptionIds`
  - Question types: `single_choice: 104`, `multiple_choice: 29` (all `21` `VERIFIED` multi-select have `2` correct options; `7` `PROVISIONAL` have `2–3` options; `1` `CONFLICTING` has `[]`), `true_false: 7`
  - Source types: `ORIGINAL_FINAL_EXAM: 103`, `ORIGINAL_QUIZ: 0`, `ORIGINAL_OTHER_SOURCE: 15`, `ADAPTED_SOURCE: 4` (`gk261-001/009/024/034`), `GENERATED_PRACTICE: 18`
  - Provenance basis: `LECTURER_SLIDE_PROOF: 99`, `TEXTBOOK_OR_MATH_PROOF: 26` (`23` `scriptVerified`), `INDEPENDENT_SOLVE: 10`, `CONFLICTING_SOURCES: 4`, `NO_KEY_AVAILABLE: 1`
  - Difficulty: `FOUNDATION: 92`, `STANDARD: 41`, `ADVANCED: 6`, `UNCLASSIFIED: 1` (`it3190-q-ck222-045` truncated PDF item)
- **Exams / Contexts / CheatSheets / Flashcards / Materials:** `5` exams (`0C / 5P / 0E` — all `PARTIAL`, honestly reflecting missing/truncated original items), `3` `SharedContext` (`knn-8rows`, `tx6-apriori`, `ols-4pts`, each linked by `2` questions), `2` cheatsheets, `72` flashcards, `20` materials
- **PDF page bounds check:** **`0`** out-of-bounds `pdfPage` references across all `140` questions against the `20` raw PDFs in `ML&DM IT3190/` (`20/20` files referenced).
- **`GENERATED_PRACTICE` & `ADAPTED_SOURCE` isolation:** **`0 / 18`** `GENERATED_PRACTICE` and **`0 / 4`** `ADAPTED_SOURCE` appear inside any `OriginalExam.questionOrder` (`20211-final`: `44/45`, `20212-final`: `39/40`, `20221-final`: `29/45`, `20222-final`: `45/45`, `20242-final`: `39/40`).

### `defaultMockBlueprint` Pool Feasibility (`40` Qs / `60` min — Quota Sum `= 40`)

**12/12 chapters PASS** (`0` shortfalls; minimum headroom `+3` on `it3190-ch-09`):

| Chapter | Quota | `VERIFIED` | Total | Margin | Status |
| --- | :---: | :---: | :---: | :---: | :---: |
| `it3190-ch-01` | 4 | 15 | 16 | +11 | PASS |
| `it3190-ch-02` | 3 | 8 | 9 | +5 | PASS |
| `it3190-ch-03` | 4 | 13 | 15 | +9 | PASS |
| `it3190-ch-04` | 4 | 14 | 14 | +10 | PASS |
| `it3190-ch-05` | 4 | 12 | 13 | +8 | PASS |
| `it3190-ch-06` | 4 | 16 | 16 | +12 | PASS |
| `it3190-ch-07` | 4 | 12 | 13 | +8 | PASS |
| `it3190-ch-08` | 3 | 8 | 9 | +5 | PASS |
| `it3190-ch-09` | 2 | 5 | 5 | +3 | PASS |
| `it3190-ch-10` | 3 | 7 | 10 | +4 | PASS |
| `it3190-ch-11` | 3 | 8 | 10 | +5 | PASS |
| `it3190-ch-12` | 2 | 7 | 10 | +5 | PASS |
| **Total** | **40** | **125** | **140** | **+85** | **12/12 PASS** |

---

## 2. Independent Math Verification (`23/23 PASS` via `scripts/verify_math_it3190.py`)

All **23** `scriptVerified` questions were recomputed independently using `scripts/verify_math_it3190.py` (separate codebase from `.work/it3190/math-verification.py`), covering all 10 required domains (**0 arithmetic, sign, inequality, or rounding discrepancies**):

| # | Question ID | Domain / Function | Independent Output | Pack Answer | Status |
| :-: | --- | --- | --- | --- | :---: |
| 1 | `it3190-q-ck211-002` | K-means (`kmeans_run`, 3 pts init `A,B`) | `(0, 2)` & `(0.5, 0.5)` | `$A$ và trung điểm $BC$` | PASS |
| 2 | `it3190-q-ck211-018` | k-NN Euclid `k=7` (`knn_classify`) | `c2` (`c2=4, c1=3`) | `$c_2$` | PASS |
| 3 | `it3190-q-ck212-017` | k-NN Euclid `k=3` (`knn_classify`) | `c1` (`c1=3`) | `$c_1$` | PASS |
| 4 | `it3190-q-ck211-033` | Apriori pruning (`minsup=6`) | `{i1, i4}` count `4 < 6` | `$\{i_1, i_2, i_4\}$` | PASS |
| 5 | `it3190-q-ck242-028` | ID3 Entropy/IG (`information_gain`, `gain_ratio`) | `IG(Inc)=0.6100 > IG(Age)=0.1710` (`GR: 0.6100 > 0.1123`) | `` `Income` `` | PASS |
| 6 | `it3190-q-ck221-022` | Confusion Matrix (`confusion_metrics`, `N=10,000`) | `(6954+2588)/10000 = 0.9542` | `$(6954 + 2588) / 10000$` | PASS |
| 7 | `it3190-q-ck222-041` | K-means update (`kmeans_update_centroids`, 7 pts) | `(3,3), (4,4), (6,6)` | `$C_1:(3,3), C_2:(4,4), C_3:(6,6)$` | PASS |
| 8 | `it3190-q-ck242-015` | Euclidean distance (`(1,7)→(4,3)`) | `5.0` | `$5$` | PASS |
| 9 | `it3190-q-gk261-002` | OLS 6 pts (`ols_1d`) | `w0=-0.9709, w1=0.7506` | `opt-d: [-1,-0.5]; [0.7,0.8]` | PASS |
| 10 | `it3190-q-gk261-001` | Gaussian MLE std *(verified raw `mat-020` p1 Q1)* | `mu=1.758, std_mle=0.074404` | `$0.074$` | PASS |
| 11 | `it3190-q-gk261-009` | k-NN Manhattan `k=3` *(verified raw `mat-020` p4 Q9)* | `+1` (`+1: 2, -1: 1` at `[1.70, 1.75]`) | `Nhãn dương (+1)` | PASS |
| 12 | `it3190-q-gk261-024` | Ridge `λ=0.4` (`ridge_fit`, `penalize_intercept=True` per raw `L3` p15 `∑_{j=0}^n w_j^2` & `mat-020` p9–10 Q24) | `J=7.109867`, `w=(1.9419, 0.1120)` *(slope-only `4.7541`)* | `$7.110$` | PASS |
| 13 | `it3190-q-gk261-034` | OLS 4 pts RSS *(verified raw `mat-020` p13 Q34)* | `RSS=166/35=4.742857` | `$4.743$` | PASS |
| 14 | `it3190-q-gen-001` | Min-Max norm (`x=25` in `[10, 60]`) | `0.3` | `$0.3$` | PASS |
| 15 | `it3190-q-gen-004` | Bootstrap coverage (`1 - e^{-1}`) | `63.21%` | `$63.2\%$` | PASS |
| 16 | `it3190-q-gen-005` | P/R/F1 (`TP=40, FP=10, FN=30, TN=120`) | `P=0.800, R=4/7≈0.571, F1=2/3≈0.667` | `opt-a` exact | PASS |
| 17 | `it3190-q-gen-007` | Bayes posterior (`0.2×0.6 / (0.12+0.08)`) | `0.6000` | `$0.60$` | PASS |
| 18 | `it3190-q-gen-009` | EM/GMM E-step (`gaussian_pdf`, `x=0`, `μ=0,2`) | `γ1 = 1/(1+e^{-2}) = 0.880797` | `$0.881$` | PASS |
| 19 | `it3190-q-gen-010` | EM/GMM M-step (`x=[0,2,4], γ=[0.8,0.2,0]`) | `μ1=0.400, π1=1/3` | `opt-a` exact | PASS |
| 20 | `it3190-q-gen-012` | Sigmoid/Backprop deriv (`_act_deriv` at `z=0`) | `σ=0.5, σ'=0.25` | `$0.25$` | PASS |
| 21 | `it3190-q-gen-013` | Polynomial kernel (`poly_kernel`, `d=2, c=1`) | `(1·3 + 2·1 + 1)^2 = 36.0` | `$36$` | PASS |
| 22 | `it3190-q-gen-014` | SVM margin (`svm_margin([3,4])`) | `2/‖w‖ = 2/5 = 0.4000` | `$0.4$ (2/5)` | PASS |
| 23 | `it3190-q-gen-015` | Apriori `A→B` on `tx6` (`apriori_metrics`) | `sup=3/6=0.50, conf=3/5=0.60` | `opt-a` exact | PASS |

---

## 3. Independent Conceptual, Correction & Conflict Spot-Check

Combined total uniquely audited: **`23` numeric `scriptVerified` + `29` conceptual `VERIFIED` + `1` `PROVISIONAL` (`ck-20212` Q9) + `4` `CONFLICTING` + `1` `UNVERIFIED` = `58 / 140` unique questions (`41.4%` of entire pack) → `58/58` valid (`100%`, `0` wrong keys).**

| Group Checked | Count | Result | Verified Details / Raw Evidence |
| --- | :---: | :---: | --- |
| Conceptual `VERIFIED` across all 12 chapters vs raw `L0`–`L12` slides | **21** | **21/21 MATCH** | `ch-01`: `ck211-008/023` (`L1` p33); `ch-02`: `ck211-032` (`L2` p18); `ch-03`: `ck211-009` (`L3` p11), `ck211-013` (`L3` p7); `ch-04`: `ck211-007/027`, `ck212-006`; `ch-05`: `ck211-017` (`L6` p11); `ch-06`: `ck211-019` (`L7` p17); `ch-07`: `ck211-004` (`L8` p13), `ck211-006` (`L8` p34), `ck211-028`; `ch-08`: `ck211-005` (`L9` p33), `ck211-020`; `ch-09`: `gen-011` (`L9.1` p12); `ch-10`: `ck211-003` (`L10` p13), `ck211-036` (`L10` p29); `ch-11`: `ck211-011` (`L11` p25, `ξ_i > 0` for misclassified + inside margin), `ck211-041` (`L11` p20); `ch-12`: `ck211-024` (`L12` p13). *(Also verified `ck211-014` mode & `ck211-039` false.)* |
| `ck-20212` `23/40` student-error corrections (`Q9/22/23/24/31/35/38`) | **7** (`6 VER + 1 PROV`) | **7/7 SOUND** | `Q9` (`ck211-012`): honestly kept `PROVISIONAL` (`opt-d`); `Q22` (`ck212-022`): data preprocessing transforms raw data (`L2` p6–7); `Q23` (`ck212-023`): false that preprocessing keeps all info (`L2` p17); `Q24` (`ck212-024`): uncertainty in `D`, `θ`, and `H` (verified raw `L9` p6); `Q31` (`ck212-031`): `C` ↑ lowers train error & narrows margin, **not** `C=0` hard-margin (verified raw `L11` p27); `Q35` (`ck212-035`): RF uses **unpruned** trees to reduce overfitting (verified raw `L8` p39); `Q38` (`ck212-038`): `RSS=0` asks **SAI** statements (`opt-a` underfitting, `opt-d` guaranteed best linear generalization). |
| `ck-20222` (`IT3191E` EN) Open edX banner recoveries (`Q34`, `Q38`) | **2** | **2/2 MATCH** | `Q34` (`ck222-034`, p11): data augmentation reduces overfitting (`opt-a`); `Q38` (`ck222-038`, p12): K-means depends on init & sensitive to outliers (`opt-b, opt-c`), **not** global optimum. Cross-checked `.work/ocr/it3190-mat-018.json` p11–12. |
| All `CONFLICTING` entries (`ck211-010`, `ck211-037`, `ck212-010`, `ck221-003`) | **4/4** | **4/4 VALID** | All 4 have `correctOptionIds: []`, `basis: "CONFLICTING_SOURCES"`, `competingAnswers.length === 2`, **`0` invalid `optionIds`**, and substantive competing citations (e.g., `ck211-037` Moodle `Select one` where lowering `C` genuinely yields both less overfitting `opt-b` and lower outlier sensitivity `opt-c`). |
| `UNVERIFIED` entry (`ck222-045`) | **1/1** | **1/1 VALID** | Verified against `.work/ocr/it3190-mat-018.json` p14/14: raw PDF genuinely cuts off after the 6-transaction table (`correctOptionIds: []`, `basis: "NO_KEY_AVAILABLE"`, not auto-graded). |

---

## 4. Findings by Severity

### `P0_BLOCKER` (0 items)

None. All automated validators (`validate-content.mjs`, `audit_content_quality.mjs`), KaTeX expressions (`4,383/4,383`), independent math recomputations (`23/23`), `GENERATED_PRACTICE`/`ADAPTED_SOURCE` exam isolation (`0` leaks), `defaultMockBlueprint` quotas (`12/12`), lesson self-checks (`42/42` `VERIFIED`), auto-grade safety on `CONFLICTING`/`UNVERIFIED`, and PII hygiene pass cleanly.

### `P1_QUALITY` (2 items — optional polish)

1. **`P1-1` — Duplicate `StructuredTable` rendering on 6 `SharedContext` questions:**
   - Six questions carry **both** a `sharedContextId` whose `SharedContext.tableData` defines the dataset **and** an identical `question.tableData`: `it3190-q-ck211-018`, `it3190-q-ck212-017`, `it3190-q-ck222-045`, `it3190-q-gk261-024`, `it3190-q-gk261-034`, `it3190-q-gen-015`.
   - Verified `src/features/practice/QuestionCard.tsx:709-711` renders `sharedContext.tableData` and `:753` independently renders `question.tableData`, so learners see the same table **twice** whenever `sharedContext` is mounted.
   - **Recommended fix:** Omit duplicate `question.tableData` when `sharedContextId` already supplies the identical table (or guard in `QuestionCard.tsx` against rendering an identical table twice).
2. **`P1-2` — `opt-a` position bias on `GENERATED_PRACTICE` (`17/17`) & `ADAPTED_SOURCE` (`4/4`) `single_choice` questions:**
   - `100%` of authored `single_choice` items (`17/17` `GENERATED_PRACTICE` + `4/4` `ADAPTED_SOURCE`) place the correct answer at `opt-a` (driving overall `VERIFIED` `single_choice` distribution to `opt-a: 49, opt-b: 20, opt-c: 17, opt-d: 8, opt-e: 3`, i.e., `50.5%` `opt-a`).
   - All 21 have `disableOptionShuffle` unset/false, so shuffled exam sessions randomize options; however, unshuffled browse/study order exposes `A` as the key.
   - **Recommended fix:** Deterministically rotate option order across `opt-a..d` (updating `correctOptionIds` & `optionExplanations` keys) during the next rebuild of `scripts/build_it3190_exams.py`.

### `INFO` (3 items)

1. **Unused disk figures (`INFO:UNUSED_FIGURES`):** `5/10` files in `public/figures/it3190/` (`1.35 MiB` total) are unreferenced; per `#108` these are dirty student-marked/blurry Moodle screenshots intentionally excluded from the pack — can be pruned before final bundle freeze if unused.
2. **Source answer-key provenance transparency:** None of the 5 original HUST final exam PDFs in `ML&DM IT3190/` contain an official publisher answer sheet (all are student Moodle/Open edX captures). `VERIFIED` keys are anchored explicitly via `LECTURER_SLIDE_PROOF` (`99`) and `TEXTBOOK_OR_MATH_PROOF` (`26`, incl. `23` Python `scriptVerified`), while genuinely ambiguous questions are conservatively classified `PROVISIONAL` (`10`) or `CONFLICTING` (`4`).
3. **Honest partial coverage & exam completeness:** `20/20` files are referenced (`100.0%` touched, **`0` `NOT_YET_EXTRACTED`**, `15 EXTRACTED`, `4 PARTIAL`, `1 ADMIN` [`L0-intro.pdf`], `78.9%` full), and all `5/5` exams are accurately flagged `PARTIAL` (missing `20211` Q1, `20212` Q30, `20221` 16/45 uncaptured, `20222` Q45 truncated, `20242` Q40).
