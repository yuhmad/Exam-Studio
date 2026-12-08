# Exam Studio v1.0.0 — Wave 4 Combined Content Audit Summary

- **Generated (UTC):** `2026-12-08T22:07:35Z`
- **Auditor:** `source-auditor` (independent, strictly read-only on `public/packs/` and raw source directories)
- **Scope:** All **3** in-scope final-exam subjects (`it3190`, `it3180`, `it3120` — **27/27 shards** present)
- **Overall Gate Verdict:** **`PASS`** — **`ERROR = 0 | WARN = 0 | INFO = 5`** across all 3 packs; **`0` `P0_BLOCKER`**; **`433 / 433` (`100%`) independent spot-checks valid (`0` wrong answer keys)**; all key `P1_QUALITY` polish items closed (`#98`, `#102`, `#103`, `#107`, `#111`, `#112`, `#116`).

---

## 1. Linked Verification Reports & Coverage Ledger

- **IT3190 (ML&DM):** [VERIFICATION-REPORT-IT3190.md](./VERIFICATION-REPORT-IT3190.md)
- **IT3180 (CNPM):** [VERIFICATION-REPORT-IT3180.md](./VERIFICATION-REPORT-IT3180.md)
- **IT3120 (PTTKHT):** [VERIFICATION-REPORT-IT3120.md](./VERIFICATION-REPORT-IT3120.md)
- **Honest 141-File Coverage Ledger:** [COVERAGE-LEDGER-SUMMARY.md](../audit/COVERAGE-LEDGER-SUMMARY.md) · [SOURCE-COVERAGE-LEDGER.json](../audit/SOURCE-COVERAGE-LEDGER.json)
- **Byte-Level Source Inventory:** [SOURCE-INVENTORY.md](../audit/SOURCE-INVENTORY.md) · [PUBLICATION-REVIEW.md](./PUBLICATION-REVIEW.md)

---

## 2. Strict Automated Gate Results (Post-Polish Snapshot)

| Command | Mode | Exit | Summary |
| --- | --- | :---: | --- |
| `node scripts/validate-content.mjs` | Strict (no `--allow-partial`) | `0` | **PASS** — `0` errors, `0` warnings, `0` broken source links, `0` missing figures, `0` exam contaminations |
| `node scripts/audit_content_quality.mjs` | Strict (`packs-strict`, all 3 subjects) | `0` | **PASS** — **`ERROR=0 \| WARN=0 \| INFO=5`**, **`4,954/4,954`** KaTeX OK (`err=0`), `0` PII/spoilers/hardcoded letters/kerning errors/boilerplate/dup options, **`284`** referenced / **`460`** disk figures (`23.84 MiB`) |
| `/opt/anaconda3/bin/python3 -B scripts/update_coverage_ledger.py` | Strict honest ledger write | `1`* | **WRITTEN** — `141/141` files recorded (`SOURCE-COVERAGE-LEDGER.json` valid JSON, PII-clean). *Intentional non-zero exit because `6` files are `NOT_YET_EXTRACTED` and `13` are `PARTIALLY_EXTRACTED` (guard against claiming false 100% coverage).* |

---

## 3. Final Content Inventory (27 / 27 Shards)

### 3.1 Questions, Exams & Learning Assets

| Subject | Unique Q | Source Q | `VER` | `PROV` | `CONF` | `UNVER` | `GEN` | DupRefs | Exams (C/P/E) | Chapters / Topics | Lessons (Self-Check) | Cards | Sheets | Contexts | Mats |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: | :---: | :---: | ---: | ---: | ---: | ---: |
| **IT3190** | 140 | 122 | 125 | 10 | 4 | 1 | 18 | 63 (+93) | 5 (0/5/0) | 12 / 24 | 14 (**42/42** `VER`) | 72 | 2 | 3 | 20 |
| **IT3180** | 723 | 723 | 683 | 11 | 6 | 23 | 0 | 62 (+69) | 17 (13/4/0) | 9 / 23 | 16 (**48/48** `VER`) | 81 | 3 | 0 | 83 |
| **IT3120** | 322 | 317 | 131 | 136 | 11 | 44 | 5 | 34 (+36) | 18 (11/5/2) | 10 / 19 | 14 (**28/28** `VER`) | 80 | 2 | 0 | 38 |
| **TOTAL** | **1,185** | **1,162** | **939** *(79.2%)* | **157** *(13.2%)* | **21** *(1.8%)* | **68** *(5.7%)* | **23** *(1.9%)* | **159 (+198)** | **40 (24/14/2)** | **31 / 66** | **44 (118/118 `VER`)** | **233** | **7** | **3** | **141** |

- **Question types (`1,185`):** `single_choice: 1,042` (`104 + 658 + 280`), `multiple_choice: 108` (`29 + 37 + 42`), `true_false: 35` (`7 + 28 + 0`).
- **Source types (`1,185`):** `ORIGINAL_FINAL_EXAM: 350`, `ORIGINAL_QUIZ: 576`, `ORIGINAL_OTHER_SOURCE: 232`, `ADAPTED_SOURCE: 4`, `GENERATED_PRACTICE: 23` (**`0/23`** inside any `OriginalExam.questionOrder`).
- **Auto-grade integrity:** **`0`** `CONFLICTING` (`21`) or `UNVERIFIED` (`68`) questions carry non-empty `correctOptionIds`. All `21` `CONFLICTING` items provide `competingAnswers.length === 2` with valid `optionIds` and distinct source citations.
- **Mock blueprint pool feasibility:** **31/31 chapters PASS** across all 3 subjects (`it3190`: `40Q/60m` min margin `+3`; `it3180`: `40Q/60m` min margin `+33`; `it3120`: `20Q/35m` all chapters `>= 5 VER`).
- **KaTeX & Figures:** **`4,954/4,954`** expressions (`it3190: 4,383`, `it3180: 501`, `it3120: 70`, `0` errors); **`284`** referenced figures / **`460`** disk files (`23.84 MiB`; `176` unused logged as `INFO:UNUSED_FIGURES`).

---

## 4. Honest 141-File Source Coverage Breakdown

| Subject | Total | Actionable | `EXTRACTED` | `PARTIAL` | `ESSAY/RUBRIC` | `NOT_YET` | `NEAR_DUP` | `DUP` | `ADMIN` | Full % | Touched % | OCR Pages |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **IT3190** | 20 | 19 | 15 | 4 | 0 | **0** | 0 | 0 | 1 | 78.9% | **100.0%** | 74 |
| **IT3180** | 83 | 79 | 66 | 3 | 4 | **6** | 3 | 1 | 0 | 88.6% | 92.4% | 218 |
| **IT3120** | 38 | 34 | 23 | 6 | 5 | **0** | 2 | 0 | 2 | 82.4% | **100.0%** | 62 |
| **TOTAL** | **141** | **132** | **104** | **13** | **9** | **6** | **5** | **1** | **3** | **85.6%** | **95.5%** | **354** |

> *Honesty Policy:* Do **not** claim 100% extraction coverage. The `6` `NOT_YET_EXTRACTED` files are all in `IT3180` (`mat-035`, `mat-043`, `mat-062` 35p scan, `mat-066` 25p `HOLD_PRIVACY`, `mat-072` 61p `HOLD_PRIVACY`, `mat-075` 88p scan); `13` files remain `PARTIALLY_EXTRACTED` (details per file in [COVERAGE-LEDGER-SUMMARY.md](../audit/COVERAGE-LEDGER-SUMMARY.md)). `Full % = (EXTRACTED + ESSAY/RUBRIC) / Actionable = 113 / 132 = 85.6%`; `Touched % = (113 + 13) / 132 = 95.5%`.

---

## 5. Independent Answer-Key Spot-Checks (`433 / 433` = `100%`)

| Subject | Spot-Checked | Key Match | Breakdown |
| --- | :---: | :---: | --- |
| **IT3120** | **75** | **75 / 75** | `61` Tier-1 (`mat-024` 20/20, `mat-025` 16/16, `mat-027` 11/11 radio MCQs, `mat-026` 10 raw PDF incl. 3 geometry fixes, `mat-036` 4 raw PDF) + `11/11` `CONFLICTING` + `3/3` `GENERATED_PRACTICE` |
| **IT3180** | **300** | **300 / 300** | `273` programmatic deduped (`mat-080` 53 exact, `mat-076` 93 additional [94/94 semantic], `mat-063` 42/42 incl. raw p10 `m63-024/025`, `mat-071` Sec A 85/85 `VERIFIED`) + `27` manual/raw-PDF (`mat-064/061` `4` MC, `4` TF, `4` SC incl. `lms-169` 4/4 identical, `3` WARN single-key, `mat-082/083/067/074` `6`, `6/6` `CONFLICTING`). *(Plus `15/15` `mat-071` diagram-dependent items verified honestly `UNVERIFIED`.)* |
| **IT3190** | **58** | **58 / 58** | `23/23` numeric `scriptVerified` independently recomputed via `scripts/verify_math_it3190.py` + `29` conceptual `VERIFIED` vs raw `L0–L12` slides (incl. `6` `ck-20212` fixes & `2` `ck-20222` banner recoveries) + `1` `ck-20212` Q9 `PROVISIONAL` + `4/4` `CONFLICTING` + `1/1` `UNVERIFIED` (`ck222-045` truncated p14) |
| **TOTAL** | **433** | **433 / 433** | **`0` wrong answer keys, `0` arithmetic/sign/rounding errors, `0` fake `VERIFIED` promotions** |

---

## 6. P1 Quality Polish Closure Log

| Subject / Tool | P1 Finding | Resolution & Status | Ref |
| --- | --- | --- | :---: |
| **IT3120** | Stray placeholder `opt-a` / dup merge (`mat-023`), 2 chapter moves, `gen-006` slide page `16→17`, template rationale clusters, `0/14` lesson self-checks | **CLOSED** — pack brought to `ERROR=0 \| WARN=0 \| INFO=3`; **`28/28`** unique `VERIFIED` `selfCheckQuestionIds` wired (`14/14` lessons). | `#98`, `#102` |
| **IT3180** | `0/16` lesson self-checks; `lms-293/294/296` single-key `multiple_choice`; `m67-005` rationale wording | **CLOSED** — **`48/48`** unique `VERIFIED` `selfCheckQuestionIds` wired; `lms-293/294/296` converted to `single_choice`; `m67-005` rationale corrected (`ERROR=0 \| WARN=0 \| INFO=1`). *(15 diagram-dependent `f71-*` items intentionally remain honest `UNVERIFIED` pending optional future crop pass.)* | `#103`, `#111` |
| **Audit Script** | False-positive `HARDCODED_LETTER_REF_RE` on Vietnamese `"chọn phương án có"` (`/i` + ASCII `\b`) | **CLOSED** — tightened `scripts/audit_content_quality.mjs:219-220` to case-sensitive `[A-F](?![\p{L}\p{N}])` with `/u`; ESLint `0` errors/warnings; 10/10 unit probes PASS. | `#107` |
| **IT3190** | `0/14` lesson self-checks; duplicate `question.tableData` on `6` `SharedContext` Qs; `opt-a` bias on `21` authored `single_choice` | **CLOSED** — **`42/42`** unique `VERIFIED` `selfCheckQuestionIds` wired; `6/6` duplicate `tableData` removed (`dup_ctx_tbl = []`); `21/21` authored `single_choice` balanced **`5A / 6B / 5C / 5D`** (`ERROR=0 \| WARN=0 \| INFO=1`). | `#112`, `#116` |

### Remaining Non-Blocking `INFO` Items (`5` total)

- `INFO:UNUSED_FIGURES` (`3`): unreferenced disk files (`it3190: 5/10`, `it3180: 65/137`, `it3120: 106/313`; `176/460` total) — optional asset pruning candidate.
- `INFO:PDFTEX_KERNING_CANDIDATE` (`2`): `it3120-q-ck221l-021.stem` & `it3120-q-ck221c-012.stem` (`"(HoTen-HọTên, CCCD-Căn C"` — camelCase identifier adjacent to Vietnamese text, benign).
- Optional future enhancement: crop the `15` missing UML diagrams in `it3180-mat-071` (notably `it3180-q-f71-059` p27 2×2 grid) — currently safely gated as `UNVERIFIED` (`correctOptionIds: []`).
