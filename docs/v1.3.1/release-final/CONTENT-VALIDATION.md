# Content Validation — v1.3.1

- `npm run validate:content`: PASS, 0 errors, 0 warnings, 0 broken source links, 0 exam contamination.
- IT3190: 286 questions (231 VERIFIED, 52 PROVISIONAL, 2 CONFLICTING, 1 UNVERIFIED); 15 exam IDs preserved.
- `npm run build:with-materials`: PASS; 177/177 approved PDFs staged, including redacted `it3190-mat-021` (33 pages, 250,955 bytes, SHA-256 `27c7a8f67868772444dfd11be21b17ad52e8f69fe5e249cd30c6d9738aab7a54`).
- Dist hygiene: PASS (917 files; 469.95 MiB; approvedPdfs=177/177).
- Production browser acceptance: PASS in guest/read-only mode; homepage, IT3190 practice/exams, and PDF pages 1/17/33 rendered. See `PRODUCTION-BROWSER-ACCEPTANCE.md`.
- Production deployment: Worker `exam-studio`, version `b79adff4-ee2b-4d61-89b7-4ad4f4845f6f`, traffic 100%; D1 binding remained `exam-studio-sync-db`.
