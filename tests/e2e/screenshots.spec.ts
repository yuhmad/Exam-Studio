import fs from 'node:fs';
import { expect, test } from '@playwright/test';
import {
  MANDATORY_SCREENSHOT_FILES,
  assertNoHorizontalOverflow,
  assertZeroKatexErrors,
  attachRuntimeIssueCollector,
  buildSamplePdfBuffer,
  clearClientStorage,
  getOptionButtonByIndex,
  hasMathMarkup,
  loadSubjectExams,
  loadSubjectLessons,
  loadSubjectMaterials,
  loadSubjectQuestions,
  readIndexedDbRecord,
  resolveEvidenceScreenshotPath,
  setThemeViaSettings,
  setThemeViaToggle,
  waitForAppReady,
  waitForVisibleImages,
  type PackQuestionLite,
  type SubjectId,
} from './helpers';

const DESKTOP_VP = { width: 1440, height: 900 } as const;
const MOBILE_VP = { width: 390, height: 844 } as const;

/**
 * Generates ALL 18 mandatory evidence screenshots into `docs/evidence/screenshots/`
 * matching the exact `MANDATORY_SCREENSHOTS` manifest inside `scripts/pack_handover.mjs`.
 *
 * All user state (mistakes, notes, hints, checked answers, mock exam attempt, local PDF)
 * is created authentically through real UI interactions against the running app.
 *
 * Run with:
 *   npx playwright test --project=desktop-chromium tests/e2e/screenshots.spec.ts
 */
test.describe.serial('Mandatory 18 Evidence Screenshots (§21)', () => {
  test.beforeEach(async ({ browserName: _browserName }, testInfo) => {
    test.skip(
      testInfo.project.name !== 'desktop-chromium',
      'Runs all 18 captures (incl. mobile 390×844) once under desktop-chromium to avoid overwrites',
    );
  });

  test('Capture 01–02: Hub Desktop Ivory Light & Ivory Dark', async ({ page }) => {
    await page.setViewportSize(DESKTOP_VP);
    await clearClientStorage(page);

    const collector = attachRuntimeIssueCollector(page);
    try {
      await setThemeViaSettings(page, 'light');
      await page.goto('/', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await waitForVisibleImages(page);
      await assertNoHorizontalOverflow(page, '01-hub-desktop-light');
      await page.screenshot({
        path: resolveEvidenceScreenshotPath(MANDATORY_SCREENSHOT_FILES.hubLight),
        fullPage: false,
      });

      await setThemeViaToggle(page, 'dark');
      await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
      await page.screenshot({
        path: resolveEvidenceScreenshotPath(MANDATORY_SCREENSHOT_FILES.hubDark),
        fullPage: false,
      });

      // Restore light theme for subsequent daylight captures.
      await setThemeViaToggle(page, 'light');
      collector.assertClean('Screenshots 01–02');
    } finally {
      collector.dispose();
    }
  });

  test('Capture 03–05: Subject Overviews (IT3190, IT3180, IT3120)', async ({ page }) => {
    await page.setViewportSize(DESKTOP_VP);
    const collector = attachRuntimeIssueCollector(page);
    try {
      const targets: ReadonlyArray<{ sid: SubjectId; file: string }> = [
        { sid: 'it3190', file: MANDATORY_SCREENSHOT_FILES.overviewIt3190 },
        { sid: 'it3180', file: MANDATORY_SCREENSHOT_FILES.overviewIt3180 },
        { sid: 'it3120', file: MANDATORY_SCREENSHOT_FILES.overviewIt3120 },
      ];

      for (const item of targets) {
        await page.goto(`/subject/${item.sid}`, { waitUntil: 'domcontentloaded' });
        await waitForAppReady(page);
        await expect(page.locator('.es-shell')).toHaveAttribute('data-subject', item.sid);
        await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
        await expect(page.locator('[aria-label^="Tiến độ chương"]').first()).toBeVisible({
          timeout: 15_000,
        });
        await assertNoHorizontalOverflow(page, item.file);
        await page.screenshot({
          path: resolveEvidenceScreenshotPath(item.file),
          fullPage: false,
        });
      }

      collector.assertClean('Screenshots 03–05');
    } finally {
      collector.dispose();
    }
  });

  test('Capture 06: Roadmap & Coverage', async ({ page }) => {
    await page.setViewportSize(DESKTOP_VP);
    const collector = attachRuntimeIssueCollector(page);
    try {
      await page.goto('/subject/it3190/roadmap', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
      await assertNoHorizontalOverflow(page, MANDATORY_SCREENSHOT_FILES.roadmapCoverage);
      await page.screenshot({
        path: resolveEvidenceScreenshotPath(MANDATORY_SCREENSHOT_FILES.roadmapCoverage),
        fullPage: false,
      });
      collector.assertClean('Screenshot 06');
    } finally {
      collector.dispose();
    }
  });

  test('Capture 07: Theory Lesson with KaTeX Formulas (IT3190)', async ({ page, request }) => {
    await page.setViewportSize(DESKTOP_VP);
    const lessons = await loadSubjectLessons(request, 'it3190');
    const target =
      lessons.find((l) => l.formulas.length >= 2) ??
      lessons.find((l) => l.formulas.length >= 1) ??
      lessons[0];
    test.skip(!target, 'No IT3190 lesson available for screenshot 07');
    if (!target) return;

    const collector = attachRuntimeIssueCollector(page);
    try {
      await page.goto(`/subject/it3190/knowledge/${encodeURIComponent(target.id)}`, {
        waitUntil: 'domcontentloaded',
      });
      await waitForAppReady(page);
      if (target.formulas.length > 0) {
        const firstFormula = page.locator('.katex-display, .katex').first();
        await expect(firstFormula).toBeVisible();
        await firstFormula.scrollIntoViewIfNeeded();
        await assertZeroKatexErrors(page, MANDATORY_SCREENSHOT_FILES.theoryKatexLesson);
      }
      await assertNoHorizontalOverflow(page, MANDATORY_SCREENSHOT_FILES.theoryKatexLesson);
      await page.screenshot({
        path: resolveEvidenceScreenshotPath(MANDATORY_SCREENSHOT_FILES.theoryKatexLesson),
        fullPage: false,
      });
      collector.assertClean('Screenshot 07');
    } finally {
      collector.dispose();
    }
  });

  test('Capture 08: UML / Diagram Figure Lightbox Zoom (prefer IT3120)', async ({
    page,
    request,
  }) => {
    await page.setViewportSize(DESKTOP_VP);
    let targetUrl: string | null = null;

    for (const sid of ['it3120', 'it3180', 'it3190'] as const) {
      const qs = await loadSubjectQuestions(request, sid);
      const figQ =
        qs.find((q) => q.figureRefs.some((f) => f.kind === 'UML_DIAGRAM')) ??
        qs.find((q) => q.figureRefs.length > 0);
      if (figQ) {
        targetUrl = `/subject/${sid}/practice?q=${encodeURIComponent(figQ.id)}`;
        break;
      }
    }

    if (!targetUrl) {
      for (const sid of ['it3120', 'it3180', 'it3190'] as const) {
        const ls = await loadSubjectLessons(request, sid);
        const figL = ls.find((l) => l.diagrams.length > 0);
        if (figL) {
          targetUrl = `/subject/${sid}/knowledge/${encodeURIComponent(figL.id)}`;
          break;
        }
      }
    }

    test.skip(!targetUrl, 'No question or lesson figure available for screenshot 08');
    if (!targetUrl) return;

    const collector = attachRuntimeIssueCollector(page);
    try {
      await page.goto(targetUrl, { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await waitForVisibleImages(page);

      const zoomBtn = page.locator('button[aria-label^="Phóng to hình:"]').first();
      await expect(zoomBtn).toBeVisible();
      await zoomBtn.click();

      const lightbox = page.getByRole('dialog');
      await expect(lightbox).toBeVisible();
      await waitForVisibleImages(page);
      await lightbox.getByRole('button', { name: 'Phóng to (+)' }).click();

      await page.screenshot({
        path: resolveEvidenceScreenshotPath(MANDATORY_SCREENSHOT_FILES.figureDiagramZoom),
        fullPage: false,
      });

      await page.keyboard.press('Escape');
      await expect(lightbox).toBeHidden();
      collector.assertClean('Screenshot 08');
    } finally {
      collector.dispose();
    }
  });

  test('Capture 09: Cheat Sheet Print-Ready Layout', async ({ page }) => {
    await page.setViewportSize(DESKTOP_VP);
    const collector = attachRuntimeIssueCollector(page);
    try {
      await page.goto('/subject/it3190/cheatsheet', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(
        page.getByRole('heading', { level: 1, name: /Cheat Sheet/i }),
      ).toBeVisible({ timeout: 15_000 });
      await expect(page.locator('article, .cheat-card, .katex').first()).toBeVisible({
        timeout: 15_000,
      });
      await assertZeroKatexErrors(page, MANDATORY_SCREENSHOT_FILES.cheatSheetPrint);

      await page.emulateMedia({ media: 'print' });
      await page.screenshot({
        path: resolveEvidenceScreenshotPath(MANDATORY_SCREENSHOT_FILES.cheatSheetPrint),
        fullPage: false,
      });
      await page.emulateMedia({ media: 'screen' });
      collector.assertClean('Screenshot 09');
    } finally {
      collector.dispose();
    }
  });

  test('Capture 10: Active Flashcard (Flipped Back w/ SM-2 Rating Controls)', async ({ page }) => {
    await page.setViewportSize(DESKTOP_VP);
    const collector = attachRuntimeIssueCollector(page);
    try {
      await page.goto('/subject/it3190/flashcards', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(
        page.getByRole('heading', { level: 1, name: /Flashcard/i }),
      ).toBeVisible({ timeout: 15_000 });

      const stage = page.locator('section[aria-label="Khu vực lật thẻ"]');
      await expect(stage).toBeVisible({ timeout: 15_000 });
      await page.keyboard.press('Space');
      await expect(
        page.locator('[aria-label="Tự đánh giá mức độ ghi nhớ"]'),
      ).toBeVisible({ timeout: 10_000 });
      await assertNoHorizontalOverflow(page, MANDATORY_SCREENSHOT_FILES.flashcardsActive);
      await page.screenshot({
        path: resolveEvidenceScreenshotPath(MANDATORY_SCREENSHOT_FILES.flashcardsActive),
        fullPage: false,
      });
      collector.assertClean('Screenshot 10');
    } finally {
      collector.dispose();
    }
  });

  test('Capture 11: Practice VERIFIED Formula Question w/ Incremental Hint & Checked Solution', async ({
    page,
    request,
  }) => {
    await page.setViewportSize(DESKTOP_VP);
    await clearClientStorage(page);

    const mlQs = await loadSubjectQuestions(request, 'it3190');
    const seQs = mlQs.length > 0 ? [] : await loadSubjectQuestions(request, 'it3180');
    const pool = mlQs.length > 0 ? mlQs : seQs;
    const sid: SubjectId = mlQs.length > 0 ? 'it3190' : 'it3180';

    const target =
      pool.find(
        (q) =>
          q.verificationStatus === 'VERIFIED' &&
          q.correctOptionIds.length >= 1 &&
          q.hints.length >= 2 &&
          hasMathMarkup(q.stem),
      ) ??
      pool.find(
        (q) =>
          q.verificationStatus === 'VERIFIED' &&
          q.correctOptionIds.length >= 1 &&
          q.hints.length >= 1,
      ) ??
      pool.find((q) => q.verificationStatus === 'VERIFIED' && q.correctOptionIds.length >= 1);

    test.skip(!target, 'No VERIFIED question available for screenshot 11');
    if (!target) return;

    const collector = attachRuntimeIssueCollector(page);
    try {
      await page.goto(`/subject/${sid}/practice?q=${encodeURIComponent(target.id)}`, {
        waitUntil: 'domcontentloaded',
      });
      await waitForAppReady(page);

      // Reveal hint level 1 (and level 2 if present) before checking the correct option(s).
      const sortedHints = [...target.hints].sort((a, b) => a.level - b.level);
      for (const h of sortedHints.filter((item) => item.level <= 2)) {
        const hintBtn = page.getByRole('button', { name: /Gợi ý tiếp theo/i });
        if ((await hintBtn.count()) > 0 && (await hintBtn.isVisible())) {
          await hintBtn.click();
          await expect(
            page.locator('.es-pr-hint-level', { hasText: `Mức ${h.level}` }),
          ).toBeVisible();
        }
      }

      for (const cid of target.correctOptionIds) {
        const idx = target.options.findIndex((o) => o.id === cid);
        if (idx >= 0) await getOptionButtonByIndex(page, idx).click();
      }
      await page.getByRole('button', { name: 'Kiểm tra đáp án' }).click();
      await expect(page.locator('.es-qc-verdict--success')).toBeVisible();
      await assertZeroKatexErrors(page, MANDATORY_SCREENSHOT_FILES.practiceVerifiedHint);

      await page.screenshot({
        path: resolveEvidenceScreenshotPath(MANDATORY_SCREENSHOT_FILES.practiceVerifiedHint),
        fullPage: true,
      });
      collector.assertClean('Screenshot 11');
    } finally {
      collector.dispose();
    }
  });

  test('Capture 12: Practice CONFLICTING Honest Side-by-Side Comparison', async ({
    page,
    request,
  }) => {
    await page.setViewportSize(DESKTOP_VP);
    let chosen: { sid: SubjectId; q: PackQuestionLite } | null = null;

    for (const status of ['CONFLICTING', 'UNVERIFIED', 'PROVISIONAL'] as const) {
      if (chosen) break;
      for (const sid of ['it3180', 'it3120', 'it3190'] as const) {
        const qs = await loadSubjectQuestions(request, sid);
        const found = qs.find((q) => q.verificationStatus === status);
        if (found) {
          chosen = { sid, q: found };
          break;
        }
      }
    }

    test.skip(!chosen, 'No CONFLICTING/UNVERIFIED/PROVISIONAL question available for screenshot 12');
    if (!chosen) return;

    const collector = attachRuntimeIssueCollector(page);
    try {
      await page.goto(
        `/subject/${chosen.sid}/practice?q=${encodeURIComponent(chosen.q.id)}`,
        { waitUntil: 'domcontentloaded' },
      );
      await waitForAppReady(page);
      await getOptionButtonByIndex(page, 0).click();
      await page.getByRole('button', { name: 'Kiểm tra đáp án' }).click();
      await expect(page.locator('.es-qc-verdict')).toBeVisible();

      if (chosen.q.verificationStatus === 'CONFLICTING') {
        await expect(page.locator('.es-qc-conflict-card').first()).toBeVisible();
      }

      await page.screenshot({
        path: resolveEvidenceScreenshotPath(
          MANDATORY_SCREENSHOT_FILES.practiceConflictingHonest,
        ),
        fullPage: true,
      });
      collector.assertClean('Screenshot 12');
    } finally {
      collector.dispose();
    }
  });

  test('Capture 13–14: Timed Mock Exam Active (No Spoiler) & Submitted Score Report', async ({
    page,
    request,
  }) => {
    await page.setViewportSize(DESKTOP_VP);
    await clearClientStorage(page);

    const qs = await loadSubjectQuestions(request, 'it3190');
    test.skip(qs.length < 3, 'Need >= 3 IT3190 questions for mock exam screenshots');

    const collector = attachRuntimeIssueCollector(page);
    try {
      await page.goto('/subject/it3190/mock', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);

      const customTab = page.getByRole('tab', { name: /Tùy chỉnh/i });
      if ((await customTab.count()) > 0 && (await customTab.isVisible())) {
        await customTab.click();
        const countInput = page.getByLabel('Nhập số câu hỏi');
        if ((await countInput.count()) > 0 && (await countInput.isVisible())) {
          await countInput.fill(String(Math.min(10, qs.length)));
        }
      }
      await page.getByRole('button', { name: /Bắt đầu thi/i }).first().click();
      await expect(page).toHaveURL(/\/subject\/it3190\/mock\/.+/);
      await waitForAppReady(page);
      await expect(page.locator('.es-qc[data-mode="exam"]')).toBeVisible();

      // Answer first 2 questions cleanly and flag question 2 to show realistic nav grid states.
      await getOptionButtonByIndex(page, 0).click();
      const nextBtn = page.getByRole('button', { name: /Câu tiếp/i }).first();
      if (await nextBtn.isEnabled()) {
        await nextBtn.click();
        await getOptionButtonByIndex(page, 1).click();
        const flagBtn = page.getByRole('button', { name: /Phân vân|Đánh dấu/i }).first();
        if ((await flagBtn.count()) > 0 && (await flagBtn.isVisible())) {
          await flagBtn.click();
        }
      }

      // Confirm zero spoilers before screenshot 13.
      await expect(page.locator('.es-qc-verdict')).toHaveCount(0);
      await page.screenshot({
        path: resolveEvidenceScreenshotPath(MANDATORY_SCREENSHOT_FILES.mockExamActive),
        fullPage: false,
      });

      // Submit attempt and capture scorecard + chapter breakdown (screenshot 14).
      await page.getByRole('button', { name: /^Nộp bài$/i }).first().click();
      const dialog = page.getByRole('dialog');
      await expect(dialog).toBeVisible();
      await dialog.getByRole('button', { name: /Xác nhận nộp bài/i }).click();
      await expect(page.locator('section[aria-label="Bảng điểm tổng hợp"]')).toBeVisible();

      await page.screenshot({
        path: resolveEvidenceScreenshotPath(MANDATORY_SCREENSHOT_FILES.mockExamReport),
        fullPage: true,
      });

      collector.assertClean('Screenshots 13–14');
    } finally {
      collector.dispose();
    }
  });

  test('Capture 15: Original Final Exam Viewer', async ({ page, request }) => {
    await page.setViewportSize(DESKTOP_VP);
    let targetExamUrl: string | null = null;

    for (const sid of ['it3180', 'it3120', 'it3190'] as const) {
      const exams = await loadSubjectExams(request, sid);
      const nonEmpty = exams.find((ex) => ex.actualQuestionCount > 0) ?? exams[0];
      if (nonEmpty) {
        targetExamUrl = `/subject/${sid}/exams/${encodeURIComponent(nonEmpty.id)}`;
        break;
      }
    }
    test.skip(!targetExamUrl, 'No original exam available for screenshot 15');
    if (!targetExamUrl) return;

    const collector = attachRuntimeIssueCollector(page);
    try {
      await page.goto(targetExamUrl, { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
      await assertNoHorizontalOverflow(page, MANDATORY_SCREENSHOT_FILES.originalExamViewer);
      await page.screenshot({
        path: resolveEvidenceScreenshotPath(MANDATORY_SCREENSHOT_FILES.originalExamViewer),
        fullPage: false,
      });
      collector.assertClean('Screenshot 15');
    } finally {
      collector.dispose();
    }
  });

  test('Capture 16–17: Original PDF Document Viewer & Local Custom PDF in IndexedDB', async ({
    page,
    request,
  }) => {
    await page.setViewportSize(DESKTOP_VP);
    await clearClientStorage(page);

    const materials = await loadSubjectMaterials(request, 'it3190');
    const samplePdfMat =
      materials.find((m) => m.extension.toLowerCase() === '.pdf' && (m.pageCount ?? 0) >= 3) ??
      materials.find((m) => m.extension.toLowerCase() === '.pdf');

    const collector = attachRuntimeIssueCollector(page);
    try {
      // 16: Catalog document viewer at exact page with return-to-question link.
      if (samplePdfMat) {
        const targetPage = Math.min(3, samplePdfMat.pageCount ?? 1);
        const returnTo = '/subject/it3190/practice';
        await page.goto(
          `/subject/it3190/library/${encodeURIComponent(samplePdfMat.materialId)}?page=${targetPage}&returnTo=${encodeURIComponent(returnTo)}&returnLabel=${encodeURIComponent('Câu 1 (IT3190)')}`,
          { waitUntil: 'domcontentloaded' },
        );
        await waitForAppReady(page);
        await expect(page.locator('.ln-viewer-topbar__heading')).toBeVisible({
          timeout: 15_000,
        });
        await expect(
          page.locator('.ln-viewer-topbar__heading'),
        ).toContainText(samplePdfMat.displayTitle.slice(0, 12));
        // Wait for PDF.js canvas if local dev proxy / public R2 serves the PDF.
        const pdfCanvas = page.locator('.es-pdf canvas').first();
        if ((await page.locator('.es-pdf').count()) > 0) {
          await pdfCanvas.waitFor({ state: 'visible', timeout: 10_000 }).catch(() => undefined);
        }
      } else {
        await page.goto('/subject/it3190/library', { waitUntil: 'domcontentloaded' });
        await waitForAppReady(page);
      }
      await page.screenshot({
        path: resolveEvidenceScreenshotPath(MANDATORY_SCREENSHOT_FILES.pdfDocumentViewer),
        fullPage: false,
      });

      // 17: Upload authentic local PDF into IndexedDB and capture Library custom PDFs list + viewer.
      await page.goto('/subject/it3190/library', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      const customTab = page.getByRole('tab', { name: /PDF cá nhân/i });
      if ((await customTab.count()) > 0 && (await customTab.isVisible())) {
        await customTab.click();
      }
      await page.locator('input[type="file"]').first().setInputFiles({
        name: 'IT3190-Tom-tat-cong-thuc-ca-nhan.pdf',
        mimeType: 'application/pdf',
        buffer: buildSamplePdfBuffer('IT3190 Personal Cheat Notes'),
      });
      await expect(
        page.getByText('IT3190-Tom-tat-cong-thuc-ca-nhan.pdf').first(),
      ).toBeVisible();

      await page.screenshot({
        path: resolveEvidenceScreenshotPath(
          MANDATORY_SCREENSHOT_FILES.localCustomPdfIndexedDb,
        ),
        fullPage: false,
      });

      collector.assertClean('Screenshots 16–17');
    } finally {
      collector.dispose();
    }
  });

  test('Capture 18: Mobile 390×844 Mistake Notebook (populated via real UI flow)', async ({
    browser,
    request,
    baseURL,
  }) => {
    const qs = await loadSubjectQuestions(request, 'it3190');
    const verified = qs.find(
      (q) =>
        q.verificationStatus === 'VERIFIED' &&
        q.questionType === 'single_choice' &&
        q.correctOptionIds.length === 1 &&
        q.options.length >= 2,
    );

    const mobileContext = await browser.newContext({
      baseURL,
      viewport: MOBILE_VP,
      isMobile: true,
      hasTouch: true,
      locale: 'vi-VN',
    });
    const page = await mobileContext.newPage();
    const collector = attachRuntimeIssueCollector(page);
    try {
      await clearClientStorage(page);

      if (verified) {
        const wrongIdx = verified.options.findIndex((o) => o.id !== verified.correctOptionIds[0]);
        await page.goto(`/subject/it3190/practice?q=${encodeURIComponent(verified.id)}`, {
          waitUntil: 'domcontentloaded',
        });
        await waitForAppReady(page);
        await getOptionButtonByIndex(page, wrongIdx).click();
        await page.getByRole('button', { name: 'Kiểm tra đáp án' }).click();
        await expect(page.locator('.es-qc-verdict--error')).toBeVisible();
      }

      await page.goto('/subject/it3190/mistakes', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);

      const textarea = page.locator('textarea.ln-textarea').first();
      if ((await textarea.count()) > 0 && (await textarea.isVisible()) && verified) {
        const sampleNote = 'Cần ôn lại công thức chuẩn hóa trước ngày thi cuối kỳ.';
        await textarea.fill(sampleNote);
        await page.getByRole('button', { name: 'Lưu ghi chú' }).first().click();
        await expect
          .poll(async () => {
            const rec = await readIndexedDbRecord<{ personalNote?: string }>(
              page,
              'mistakes',
              `it3190:${verified.id}`,
            );
            return rec?.personalNote ?? '';
          })
          .toBe(sampleNote);
      }

      await assertNoHorizontalOverflow(page, MANDATORY_SCREENSHOT_FILES.mistakesBackupMobile);
      await page.screenshot({
        path: resolveEvidenceScreenshotPath(MANDATORY_SCREENSHOT_FILES.mistakesBackupMobile),
        fullPage: true,
      });

      collector.assertClean('Screenshot 18 (mobile 390×844)');
    } finally {
      collector.dispose();
      await mobileContext.close();
    }
  });

  test('Verify all 18 mandatory screenshot files exist and are non-empty (< 5 MiB)', async () => {
    const missing: string[] = [];
    const oversized: string[] = [];
    const maxBytes = 5 * 1024 * 1024;

    for (const fileName of Object.values(MANDATORY_SCREENSHOT_FILES)) {
      const fullPath = resolveEvidenceScreenshotPath(fileName);
      if (!fs.existsSync(fullPath)) {
        missing.push(fileName);
        continue;
      }
      const stat = fs.statSync(fullPath);
      if (stat.size === 0) {
        missing.push(`${fileName} (0 bytes)`);
      } else if (stat.size > maxBytes) {
        oversized.push(`${fileName} (${stat.size} bytes)`);
      }
    }

    expect(missing, 'Missing or empty mandatory screenshots').toEqual([]);
    expect(oversized, 'Screenshots exceeding 5 MiB handover limit').toEqual([]);
  });
});
