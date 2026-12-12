# Local Browser Acceptance — v1.3.1

Final built preview browser checks completed on localhost port 4182.

- Three targeted Playwright desktop Chromium specs passed (question/exam bank, reconstructed exam grading, and staging/screenshots).
- The staging acceptance was rerun after correcting its filter interaction to open the “Bộ lọc” drawer and select the exam type from `#ex-exam-secondary-filters`; 1/1 passed.
- Screenshots are in `docs/v1.3.1/release-final/screenshots-local/`.
- The tests cover rendering/practice, verified answer grading, reconstructed exam denominator, and exam filtering. Authenticated Google sign-in and two-device Cloud Sync acceptance require owner-driven interactive credentials and were not claimed as locally verified.
