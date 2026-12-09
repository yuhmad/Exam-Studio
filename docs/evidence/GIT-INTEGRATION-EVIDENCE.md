# Exam Studio v1.1 — Git Integration Evidence (Waves F0–F6)

- **Workspace Path (macOS APFS NFD preserved on disk):** `/Users/huy/Documents/Web ôn thi/Exam Web`
- **Worktree B (intact, verified clean):** `/Users/huy/.gemini/antigravity/worktrees/Exam Web/content_completion_swarm` (`feature/content-completion` @ `697030d5db9c1d051376d60bccfa9d637619866a`)
- **Updated Date (UTC):** `2026-12-09`
- **Final Status Protocol:** `EXAM_STUDIO_V1_1_PRODUCTION_READY_AWAITING_AUTHORIZATION`
- **Official Release Tag `v1.1.0`:** **NOT CREATED** *(deferred until release policy & Gate `G-F6` receive explicit owner authorization)*
- **Existing User Vite Process:** `PID 70476` (`node /Users/huy/Documents/Web ôn thi/Exam Web/node_modules/.bin/vite`) — untouched.
- **GitHub Identity & Remote Status:** `gh auth status` logged in as **`StayCooI`** (`https`, keyring; scopes `gist`, `read:org`, `repo`, `workflow`, raw token redacted); **`0` Git remotes configured** (`git remote -v` empty); **no remote created and no `git push` performed**.

---

## 1. Ref & Checkpoint Map

| Ref Name | Kind | Target Commit (Full SHA) | Short SHA | Purpose |
| --- | --- | --- | :---: | --- |
| `checkpoint/v1.0.0-pre-ux-redesign` | Branch | `498a8423e2ec6121e1603823ba8fa905500a3286` | `498a842` | Pre-existing v1.0.0 baseline / merge-base |
| `checkpoint-v1.0.0-pre-ux-redesign` | Tag | `498a8423e2ec6121e1603823ba8fa905500a3286` | `498a842` | Pre-existing v1.0.0 tag |
| `content_completion_swarm` | Branch | `498a8423e2ec6121e1603823ba8fa905500a3286` | `498a842` | Pre-existing Swarm B base branch (untouched) |
| `main` | Branch | `4f47293f3feff3d086d8200554879948541c95c8` | `4f47293` | Swarm A UX redesign HEAD (untouched) |
| `checkpoint/v1.1-swarm-a-ux` | Branch | `4f47293f3feff3d086d8200554879948541c95c8` | `4f47293` | New rollback branch for Swarm A UX |
| `checkpoint-v1.1-swarm-a-ux` | Annotated Tag | `4f47293f3feff3d086d8200554879948541c95c8` | `4f47293` | New rollback tag for Swarm A UX |
| `feature/content-completion` | Branch (worktree B) | `697030d5db9c1d051376d60bccfa9d637619866a` | `697030d` | Swarm B content completion HEAD (untouched) |
| `checkpoint/v1.1-swarm-b-content` | Branch | `697030d5db9c1d051376d60bccfa9d637619866a` | `697030d` | New rollback branch for Swarm B content |
| `checkpoint-v1.1-swarm-b-content` | Annotated Tag | `697030d5db9c1d051376d60bccfa9d637619866a` | `697030d` | New rollback tag for Swarm B content |
| `release/v1.1.0-integration` (Wave F0 merge) | Commit | `05edfb46a977449fb22b3c692ffab804098ab7a9` | `05edfb4` | 2-parent `--no-ff` merge of `4f47293` + `697030d` (0 conflicts) |
| `release/v1.1.0-integration` (`HEAD`) | Branch (active) | `docs(release)` commit atop `887922a2a9658a62c0954089a94db4b5df0f410c` | *(HEAD)* | Final integrated branch SHA recorded in `FINAL-COMMIT-SHA.txt` inside the Desktop Review ZIP and in `logs/workers/integration-lead.log` (run `git rev-parse release/v1.1.0-integration`) |

*(Annotated tag naming `checkpoint-v1.1-*` follows the repository's existing `checkpoint-v1.0.0-pre-ux-redesign` convention to avoid ambiguous Git short-ref names alongside `checkpoint/v1.1-*` branches.)*

---

## 2. Preflight Commit Graph Verification

```text
*   release/v1.1.0-integration  merge(v1.1): integrate Swarm A UX (4f47293) + Swarm B content (697030d)
|\
| * 697030d (feature/content-completion, checkpoint/v1.1-swarm-b-content, tag: checkpoint-v1.1-swarm-b-content)
| |         feat(content): complete v1.1 verification, extraction, and QA across IT3190/IT3180/IT3120 (Swarm B)
* | 4f47293 (main, checkpoint/v1.1-swarm-a-ux, tag: checkpoint-v1.1-swarm-a-ux)
| |         docs: record Exam Studio v1.1 UX redesign summary and metrics
* | eef218f feat: deliver Exam Studio v1.1 learning-first UX redesign
|/
*   498a842 (checkpoint/v1.0.0-pre-ux-redesign, tag: checkpoint-v1.0.0-pre-ux-redesign, content_completion_swarm)
            chore: record v1.0.0 checkpoint SHA and handover ZIP manifest
```

- `git merge-base main feature/content-completion` → `498a8423e2ec6121e1603823ba8fa905500a3286`
- Worktree B `git status --short` → *(empty, exit 0)*, `HEAD = 697030d5db9c1d051376d60bccfa9d637619866a`
- Active write-worker process check (`ps aux`) → none running against the repo (only idle user Vite server PID `70476`).

---

## 2A. Complete Commit Chain on `release/v1.1.0-integration` (Post-`498a842`)

| # | Short SHA | Full SHA | Wave | Files | Subject |
| :---: | :---: | :--- | :---: | ---: | :--- |
| 0a | `eef218f` | `eef218f` *(ancestor via `main`)* | Swarm A | — | `feat: deliver Exam Studio v1.1 learning-first UX redesign` |
| 0b | `4f47293` | `4f47293f3feff3d086d8200554879948541c95c8` | Swarm A | 49 *(vs `498a842`)* | `docs: record Exam Studio v1.1 UX redesign summary and metrics` |
| 0c | `697030d` | `697030d5db9c1d051376d60bccfa9d637619866a` | Swarm B | 101 *(vs `498a842`)* | `feat(content): complete v1.1 verification, extraction, and QA across IT3190/IT3180/IT3120 (Swarm B)` |
| F0 | `05edfb4` | `05edfb46a977449fb22b3c692ffab804098ab7a9` | Wave F0 | 104 *(87 A, 17 M vs `4f47293`)* | `merge(v1.1): integrate Swarm A UX (4f47293) and Swarm B content (697030d) with Wave F0 evidence` |
| 1 | `3284e9d` | `3284e9d04beb39ba525b83d3f0f5124da2b136d6` | Wave F3 | 16 | `fix(math): remediate global KaTeX rendering, upgrade zod to 4.6.7, and add math/PII validators` |
| 2 | `3975dfe` | `3975dfe29899697a4dec910e6abdf38ae019c83d` | Wave F2 *(+ F3 shared)* | 17 | `feat(grading): enforce VERIFIED-only defaults, frozen snapshots, labels, and cheat sheet stats` |
| 3 | `0551aff` | `0551affb5f6fec4524c71cc5fd1938cc8e18bc23` | Wave F1 *(+ P2 #1/#2, F2 shared)* | 15 | `feat(viewer): add Original Exam Viewer split-view, mobile overlay, and closed-book lock` |
| 4 | `887922a` | `887922a2a9658a62c0954089a94db4b5df0f410c` | Wave F5 *(+ Zod v4 `packLoader`)* | 9 | `chore(deploy): harden Workers Static Assets 404 worker, staging/hygiene scripts, and publication gate` |
| 5 | *(HEAD)* | *(see `FINAL-COMMIT-SHA.txt`)* | Release Docs & E2E | *(this commit)* | `docs(release): record Exam Studio v1.1 final integration evidence, reports, and E2E tests` |

- `docs/evidence/screenshots-v11/` (`29` PIL-verified PNGs + `before-math-dom.json` + `after-math-dom.json`) is committed in commit #5 following the existing repository convention (`docs/evidence/screenshots/` tracks 19 v1.0.0 PNG files).
- `docs/content/PUBLICATION-MANIFEST.json` was **never modified** in any commit above (`sha256: f3a4e8a9e539b4d86841b293ed1e4c870bc8405d4a1b8802afc2b905f9a30770`, `0/141` `APPROVED_*`).

---

## 3. Diff Scope & Overlap Check

- **Swarm A (`git diff --stat 498a842..4f47293`):** `49 files changed, 19396 insertions(+), 14172 deletions(-)`
  - `docs/evidence/UX-REDESIGN-SUMMARY.md` (1)
  - `index.html` (1)
  - `src/app/` (4), `src/components/` (8), `src/core/utils/studentText.ts` (1)
  - `src/features/` (24), `src/pages/` (5), `src/styles/` (2)
  - `tests/e2e/` (3)
- **Swarm B (`git diff --stat 498a842..697030d`):** `101 files changed, 140863 insertions(+), 6650 deletions(-)`
  - `public/packs/{it3190,it3180,it3120}/` (17 modified shards; `chapters.json`, `materials.json`, `contexts.json` untouched)
  - `public/figures/{it3190,it3180,it3120}/v11-*.png` (40 added PNGs: 1 IT3190, 31 IT3180, 8 IT3120)
  - `docs/swarm-b/` (25 added reports/JSON ledgers/verification logs)
  - `logs/workers/` (17 added Swarm B worker logs, PII-clean)
  - `scripts/verify_math_it3190_v11.py` (1 added)
  - `tests/unit/swarm-b-content-regression.test.ts` (1 added)
- **Overlapping tracked files (`comm -12`):** `0` files.
- **Overlap between Swarm B tracked files and Swarm A untracked files:** `0` files.
- **Disallowed extension/path scan on `498a842..697030d`** (`.pdf`, `.doc*`, `.ppt*`, `.xls*`, `.env`, `.pem`, `.key`, `node_modules`, raw source dirs): `0` matches (`CLEAN`).
- **Wave F0 added evidence files (3):**
  - `docs/evidence/INTEGRATION-REPORT.md`
  - `docs/evidence/GIT-INTEGRATION-EVIDENCE.md`
  - `docs/evidence/CONTENT-FINAL-SUMMARY.json`

---

## 4. Merge Commands Executed

```bash
git branch checkpoint/v1.1-swarm-a-ux 4f47293f3feff3d086d8200554879948541c95c8
git branch checkpoint/v1.1-swarm-b-content 697030d5db9c1d051376d60bccfa9d637619866a
git tag -a checkpoint-v1.1-swarm-a-ux 4f47293f3feff3d086d8200554879948541c95c8 -m "Preservation checkpoint: Exam Studio v1.1 Swarm A UX redesign (main @ 4f47293)"
git tag -a checkpoint-v1.1-swarm-b-content 697030d5db9c1d051376d60bccfa9d637619866a -m "Preservation checkpoint: Exam Studio v1.1 Swarm B content completion (feature/content-completion @ 697030d)"
git checkout -b release/v1.1.0-integration 4f47293f3feff3d086d8200554879948541c95c8
git merge --no-ff --no-commit feature/content-completion
# Result: "Automatic merge went well; stopped before committing as requested"
# Staged before evidence docs: 84 A, 17 M, 0 U
git add docs/evidence/INTEGRATION-REPORT.md docs/evidence/GIT-INTEGRATION-EVIDENCE.md docs/evidence/CONTENT-FINAL-SUMMARY.json
git commit -m "merge(v1.1): integrate Swarm A UX (4f47293) and Swarm B content (697030d) with Wave F0 evidence"
```

---

## 5. Preserved Untracked Files (Not Staged — 14 Worker Logs)

**Swarm A (8 preserved logs):**
- `logs/workers/exams-mock.log`
- `logs/workers/home-overview.log`
- `logs/workers/library-pdf.log`
- `logs/workers/practice-core.log`
- `logs/workers/qa-auditor.log`
- `logs/workers/review-notes.log`
- `logs/workers/settings-guide.log`
- `logs/workers/study-theory.log`

**v1.1 Integration Swarm (6 preserved logs):**
- `logs/workers/cloudflare-pub.log`
- `logs/workers/content-grading.log`
- `logs/workers/exam-viewer.log`
- `logs/workers/integration-lead.log`
- `logs/workers/math-remediation.log`
- `logs/workers/qa-release.log`

*(Raw course directories `CNPM IT3180/`, `ML&DM IT3190/`, `PTTKHT IT3120/`, `node_modules/`, `dist/`, `.env*`, `playwright-report/`, and `test-results/` remain completely excluded/untracked — `0` `.pdf`/`.docx`/`.env` files tracked in `git ls-files`.)*

---

## 6. Desktop Review ZIP Cross-Check

- `/Users/huy/Desktop/Exam-Studio-v1.1-UX-Redesign-Review.zip` (`40M`, 195 entries incl. 178 PNGs, `UX-REDESIGN-SUMMARY.md`, `BEFORE-AFTER-METRICS.json`, `git-diff-summary.txt`): `UX-REDESIGN-SUMMARY.md` is **byte-identical** to `docs/evidence/UX-REDESIGN-SUMMARY.md` in `4f47293`.
- `/Users/huy/Desktop/Exam-Studio-v1.1-Content-Completion-Review.zip` (`2.0M`, 78 entries): `FINAL-COMMIT-SHA.txt` confirms `697030d5db9c1d051376d60bccfa9d637619866a`; all `27/27` `packs/*.json` entries are **byte-identical** (SHA-256) to merged `public/packs/`.

---

## 7. Rollback Instructions

No history was rewritten. To roll back cleanly at any time without losing integration work:
- Swarm A UX only: `git checkout checkpoint/v1.1-swarm-a-ux` (or `git checkout main`, still at `4f47293`)
- Swarm B content only: inspect worktree `/Users/huy/.gemini/antigravity/worktrees/Exam Web/content_completion_swarm` or `checkpoint/v1.1-swarm-b-content` (`697030d`)
- Pre-v1.1 baseline: `git checkout checkpoint/v1.0.0-pre-ux-redesign` (`498a842`)
