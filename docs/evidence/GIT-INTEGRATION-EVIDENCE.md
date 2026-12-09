# Exam Studio v1.1 — Git Integration Evidence (Wave F0)

- **Workspace Path (macOS APFS NFD preserved on disk):** `/Users/huy/Documents/Web ôn thi/Exam Web`
- **Worktree B (intact, verified clean):** `/Users/huy/.gemini/antigravity/worktrees/Exam Web/content_completion_swarm`
- **Recorded Date (UTC):** `2026-12-09`
- **Existing User Vite Process:** `PID 70476` (`node /Users/huy/Documents/Web ôn thi/Exam Web/node_modules/.bin/vite`) — untouched.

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
| `release/v1.1.0-integration` | Branch (active) | 2-parent `--no-ff` merge of `4f47293` + `697030d` | *(HEAD)* | Wave F0 integration commit (run `git rev-parse release/v1.1.0-integration` for its commit SHA; also reported in `logs/workers/integration-lead.log` and coordinator board completion post) |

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

## 5. Preserved Untracked Files (Not Staged)

- `logs/workers/exams-mock.log` (Swarm A)
- `logs/workers/home-overview.log` (Swarm A)
- `logs/workers/integration-lead.log` (Wave F0 — this worker)
- `logs/workers/library-pdf.log` (Swarm A)
- `logs/workers/practice-core.log` (Swarm A)
- `logs/workers/qa-auditor.log` (Swarm A)
- `logs/workers/review-notes.log` (Swarm A)
- `logs/workers/settings-guide.log` (Swarm A)
- `logs/workers/study-theory.log` (Swarm A)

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
