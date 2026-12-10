# Exam Studio v1.3.0 — Final Release Summary (Closure Edition)

- **Release:** Exam Studio `v1.3.0` — OOP Expansion & Global UX Update
- **Closure Date (Local / UTC):** `2026-12-10T07:36:51+07:00` (`2026-12-10`)
- **Production Worker:** `exam-studio` *(public URL omitted from public repo docs per README masking preference; recorded in private Closure ZIP)*
- **Active Worker Version ID:** `62c53de7-132a-415e-a41a-9554db6841f0` (Deployment `1862fe7c-50ff-4218-86d8-72fa291c589c`, `2026-12-10T00:15:22Z` — **NOT redeployed** during closure; runtime source identical to verified deployment)
- **Rollback Baseline (`v1.2.0`) Version ID:** `5b3da42c-1053-4ae9-9798-91326261f137` *(prefer forward hotfix now that `v1.3.0` has real-user usage; see `V1.3-ROLLBACK-RUNBOOK.md`)*
- **RC2 Preview Worker (preserved untouched):** `exam-studio-oop-preview` (Version `64d93b61-e35f-45d8-b1e2-6c43631f9f73`)
- **Production D1:** `exam-studio-sync-db` (`1` migration `0001_init.sql`, never reset, zero schema changes)
- **Previous `main` Baseline:** `3dc81438f6a83cec2d1e405b4c95102ece3e0479` (`tag: v1.2.0`)
- **Final `main` SHA, Tag `v1.3.0` SHA & GitHub Release Verification:** Recorded post-publish in `FINAL-GIT-VERIFICATION.md`, `GITHUB-RELEASE-VERIFICATION.md`, `FINAL-MAIN-SHA.txt`, `RELEASE-TAG-SHA.txt`, and `GITHUB-RELEASE-URL.txt` inside the private Closure ZIP (`Exam-Studio-v1.3-Final-Release-Closure.zip`) without amending or retagging `v1.3.0`.

## Verified Content & Quality Totals

- **4 subjects** (`IT3190`, `IT3180`, `IT3120`, `IT3100`) · **2,092** unique questions (**1,920** `VERIFIED`, `130` `PROVISIONAL`, `23` `CONFLICTING`, `19` `UNVERIFIED`) · **60** exams/quizzes · **57** lessons · **371** flashcards · **172** Cheat Sheet entries (`10` sheets) · **500** figures · **`176` approved public PDFs** (`139` legacy + `37` IT3100 canonical HUST, `423.72 MiB`).
- **IT3100 Additions:** `485` unique questions (`413 VERIFIED`, `63 PROVISIONAL`, `9 CONFLICTING`, `0 UNVERIFIED`), `12` chapters, `36` topics, `13` lessons, `18` exams/quizzes, `126` flashcards, `41` Cheat Sheet entries, `210` Java snippets verified locally with `javac 25.0.1` + `--release 17`, `37` canonical HUST PDFs published (`19` sanitized/optimized/JPG-converted derivatives).
- **Global UI/UX:** `16/16` RC2 issues resolved across all 4 subjects (`UX-001`–`UX-016`), Desktop sticky TOP action bar (`ΔX = 0.0px`, `ΔY = 0.0px` across `310` measured transitions), Mobile fixed-bottom bar preserved verbatim.
- **Automated Regression:** `18/18` Vitest files, `233/233` tests PASS; `typecheck`, `lint` (`0` errors), `validate:content` (`0` errors/warnings, `0` broken links), `compare-baseline-manifest` (`27/27` pack SHA-256, `2,186` stable IDs, `1,507` `VERIFIED`, `failures=0`), `npm audit --omit=dev` (`0` vulnerabilities).
- **Owner Manual Acceptance (`2026-12-10`):** Google Login, existing 3-subject progress preservation, and bidirectional MacBook ↔ mobile `IT3100` OOP Cloud Sync all **`PASS — PRODUCT_OWNER_MANUAL_VERIFICATION`**.
- **Cloudflare Free Tier (`$0/month`):** `916 / 20,000` static files (`4.58%`), `469.21 MiB`, max file `19.17 MiB <= 25 MiB`.
