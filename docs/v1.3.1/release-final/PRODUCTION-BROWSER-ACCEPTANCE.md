# Production Browser Acceptance — v1.3.1

Date: 2026-12-12. Target: `https://exam-studio.exam-studio.workers.dev`. Verified in guest mode; no account data modified.

- Homepage returned HTTP 200 and showed IT3190, IT3180, IT3120, IT3100.
- IT3190 practice loaded the verified question bank: 231 VERIFIED / 286 total, across 12 chapters. Math rendering active; option filters and provenance categories displayed.
- Exam bank listed 15 exams (5 final + 10 reconstructed/sample). Reconstructed exam detail linked to original material; guest mock grading ran client-side and did not send network requests.
- Anonymous PDF viewer for redacted `it3190-mat-021` loaded the materials JSON and PDF. Canvas/text layer rendered pages 1, 17, and 33; linked-question details opened.
- Browser HUD showed no `ConsoleErrors:`. Network showed 48 HTTP 200 and two assets logged status 0 in one final snapshot; PDF rendered successfully. No 4xx/5xx failures were observed.
- In-viewer page changes update page state in place while URL query may retain the original page value; pages ultimately rendered correctly.
- Limitations: browser sandbox does not expose raw console listeners. Google sign-in and cross-device sync were not tested; they remain owner-driven manual acceptance.
