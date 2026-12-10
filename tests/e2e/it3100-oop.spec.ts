import fs from 'node:fs';
import path from 'node:path';
import { expect, test, type Page } from '@playwright/test';
import {
  attachRuntimeIssueCollector,
  assertBodyScrollUnlocked,
  assertZeroKatexErrors,
  clearClientStorage,
  getOptionButtonByIndex,
  setThemeViaSettings,
  waitForAppReady,
} from './helpers';

const SCREENSHOT_DIR = path.resolve(process.cwd(), 'docs/v1.3/screenshots');

function ensureScreenshotDir(): void {
  fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
}

async function saveShot(page: Page, filename: string, fullPage = false): Promise<void> {
  ensureScreenshotDir();
  await page.screenshot({
    path: path.join(SCREENSHOT_DIR, filename),
    fullPage,
    animations: 'disabled',
  });
}

async function assertNoHorizontalOverflow(page: Page, label: string): Promise<void> {
  const metrics = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
  }));
  expect(
    metrics.scrollWidth,
    `Horizontal overflow detected on ${label}: scrollWidth=${metrics.scrollWidth} > clientWidth=${metrics.clientWidth}`,
  ).toBeLessThanOrEqual(metrics.clientWidth + 1);
}

test.describe('Exam Studio v1.3.0 — IT3100 OOP E2E & Cross-Subject Non-Regression', () => {
  test.beforeEach(async ({ page }) => {
    await clearClientStorage(page);
  });

  test('E2E-01: 4-Subject Home (Desktop & Mobile 390px), OOP Overview, and Learning Path (12 chapters + Java Traps)', async ({
    page,
  }, testInfo) => {
    const isMobile = testInfo.project.name === 'mobile-chromium';
    const collector = attachRuntimeIssueCollector(page, {
      ignoreUrlPatterns: [/\/api\/auth\/session/],
    });
    const syncCalls: string[] = [];
    page.on('request', (req) => {
      if (/\/api\/sync\//.test(req.url())) {
        syncCalls.push(`${req.method()} ${req.url()}`);
      }
    });

    try {
      await page.goto('/', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);

      for (const sid of ['it3190', 'it3180', 'it3120', 'it3100']) {
        await expect(page.locator(`[data-subject-card="${sid}"]`)).toBeVisible();
      }
      await expect(page.locator('[data-subject-card="it3100"]')).toContainText(/IT3100|Lập trình hướng đối tượng/i);
      await assertNoHorizontalOverflow(page, `Home (${testInfo.project.name})`);
      await assertBodyScrollUnlocked(page, 'Home');

      if (isMobile) {
        await saveShot(page, '02-home-4-subjects-mobile.png');
      } else {
        await saveShot(page, '01-home-4-subjects-desktop.png');
      }

      // OOP Overview
      await page.goto('/subject/it3100', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(page.locator('.es-shell')).toHaveAttribute('data-subject', 'it3100');
      await expect(page.getByTestId('subject-overview-page')).toBeVisible();
      await assertNoHorizontalOverflow(page, `OOP Overview (${testInfo.project.name})`);
      if (!isMobile) {
        await saveShot(page, '03-oop-overview.png');
      }

      // Learning Path (12 chapters + Java Trap Library)
      await page.goto('/subject/it3100/knowledge', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(page.getByTestId('knowledge-page')).toBeVisible();
      await expect(page.locator('body')).toContainText(/JavaFX|Biểu đồ lớp|Đa hình/i);
      await assertNoHorizontalOverflow(page, `OOP Learning Path (${testInfo.project.name})`);
      if (!isMobile) {
        await saveShot(page, '04-oop-learning-path.png');
      }

      // Open Java Trap Library lesson explicitly
      await page.goto('/subject/it3100/knowledge/it3100-les-13-java-traps', {
        waitUntil: 'domcontentloaded',
      });
      await waitForAppReady(page);
      await expect(page.getByTestId('lesson-detail-page')).toBeVisible();
      await expect(page.locator('.es-codeview').first()).toBeVisible();
      await assertNoHorizontalOverflow(page, `Java Trap Library (${testInfo.project.name})`);

      // Guest mode MUST make 0 /api/sync/* background traffic
      expect(syncCalls, 'Guest mode must not emit /api/sync/* traffic').toEqual([]);
      collector.assertClean(`E2E-01 (${testInfo.project.name})`);
    } finally {
      collector.dispose();
    }
  });

  test('E2E-02: Practice Flows — Single Choice, Multiple Choice, Java Code Analysis (<Generics>), Short Answer + Reload, Written SELF_CHECK + Reload, Wrong-Answer Review', async ({
    page,
  }, testInfo) => {
    const isMobile = testInfo.project.name === 'mobile-chromium';
    const collector = attachRuntimeIssueCollector(page, {
      ignoreUrlPatterns: [/\/api\/auth\/session/],
    });

    try {
      // 1. Single Choice (first submit wrong to populate Wrong-Answer Review, then correct)
      await page.goto('/subject/it3100/practice?q=it3100-q-hk251d2-002', {
        waitUntil: 'domcontentloaded',
      });
      await waitForAppReady(page);
      await expect(page.locator('[data-subject-scope="it3100"]')).toBeVisible();
      const firstOpt = getOptionButtonByIndex(page, 0);
      await firstOpt.click();
      await page.getByRole('button', { name: /Kiểm tra/i }).first().click();
      await expect(page.locator('body')).toContainText(/Chưa chính xác|Đáp án đúng|Giải thích/i);

      // Select correct option (opt-b = index 1) and re-check
      await getOptionButtonByIndex(page, 1).click();
      await page.getByRole('button', { name: /Kiểm tra/i }).first().click();
      await expect(page.locator('body')).toContainText(/Chính xác/i);
      await assertNoHorizontalOverflow(page, `Single Choice (${testInfo.project.name})`);
      if (!isMobile) {
        await saveShot(page, '05-oop-single-choice.png');
      }

      // 2. Multiple Choice (it3100-q-hk251d2-038, correct = opt-b & opt-d -> indices 1 & 3)
      await page.goto('/subject/it3100/practice?q=it3100-q-hk251d2-038', {
        waitUntil: 'domcontentloaded',
      });
      await waitForAppReady(page);
      await expect(page.locator('body')).toContainText(/Chọn tất cả|nhiều đáp án/i);
      await getOptionButtonByIndex(page, 1).click();
      await getOptionButtonByIndex(page, 3).click();
      await page.getByRole('button', { name: /Kiểm tra/i }).first().click();
      await expect(page.locator('body')).toContainText(/Chính xác/i);
      await assertNoHorizontalOverflow(page, `Multiple Choice (${testInfo.project.name})`);
      if (!isMobile) {
        await saveShot(page, '06-oop-multiple-choice.png');
      }

      // 3. Java Code Analysis with generics <B> / <A> intact + syntax tokens + copy button
      await page.goto('/subject/it3100/practice?q=it3100-q-ck241-013', {
        waitUntil: 'domcontentloaded',
      });
      await waitForAppReady(page);
      const codeBlock = page.locator('.es-codeview').first();
      await expect(codeBlock).toBeVisible();
      const codeText = await codeBlock.locator('code').innerText();
      expect(codeText).toContain('ArrayList<B>');
      expect(codeText).toContain('ArrayList<A>');
      expect(await codeBlock.locator('code span').count()).toBeGreaterThan(5);
      const copyBtn = codeBlock.locator('.es-codeview__copy');
      await expect(copyBtn).toBeVisible();
      await copyBtn.click();
      await assertNoHorizontalOverflow(page, `Java Code Analysis (${testInfo.project.name})`);
      if (!isMobile) {
        await saveShot(page, '07-oop-java-code-analysis.png');
      }

      // 4. Short Answer grading & reload persistence (it3100-q-sa-002)
      await page.goto('/subject/it3100/practice?q=it3100-q-sa-002', {
        waitUntil: 'domcontentloaded',
      });
      await waitForAppReady(page);
      const shortWrap = page.locator('[data-short-answer="it3100-q-sa-002"]');
      await expect(shortWrap).toBeVisible();
      const shortField = shortWrap.locator('input, textarea').first();
      await shortField.fill('str = This is a string literal.');
      await page.getByRole('button', { name: /Kiểm tra/i }).first().click();
      await expect(page.locator('body')).toContainText(/Chính xác/i);
      // Wait for debounced draft persistence then reload and verify preserved
      await page.waitForTimeout(1_300);
      if (!isMobile) {
        await saveShot(page, '08-oop-short-answer.png');
      }
      await page.reload({ waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(
        page.locator('[data-short-answer="it3100-q-sa-002"]').locator('input, textarea').first(),
      ).toHaveValue('str = This is a string literal.');

      // 5. Written Code SELF_CHECK rubric & reload persistence (it3100-q-tl251-001)
      await page.goto('/subject/it3100/practice?q=it3100-q-tl251-001', {
        waitUntil: 'domcontentloaded',
      });
      await waitForAppReady(page);
      const writtenWrap = page.locator('[data-written-answer="it3100-q-tl251-001"]');
      await expect(writtenWrap).toBeVisible();
      const writtenTextarea = writtenWrap.locator('textarea.es-written__textarea');
      const sampleJava = 'public class Solution {\n    public static void main(String[] args) {}\n}';
      await writtenTextarea.fill(sampleJava);
      await page.waitForTimeout(1_300);

      // Reveal rubric & model solution, tick first rubric item, choose outcome, save self-check
      await page.getByRole('button', { name: /Kiểm tra|Barem|Xem lời giải/i }).first().click();
      const selfCheckWrap = page.locator('[data-written-self-check="it3100-q-tl251-001"]');
      await expect(selfCheckWrap).toBeVisible();
      const firstRubricCheckbox = selfCheckWrap.locator('input[type="checkbox"]').first();
      if ((await firstRubricCheckbox.count()) > 0) {
        await firstRubricCheckbox.check();
      }
      await selfCheckWrap.locator('[role="radio"]').first().click();
      await selfCheckWrap.locator('.es-written__save-btn').click();
      await expect(selfCheckWrap).toContainText(/Đã lưu/i);
      await assertNoHorizontalOverflow(page, `Written Code SELF_CHECK (${testInfo.project.name})`);
      if (!isMobile) {
        await saveShot(page, '09-oop-written-code.png');
      }

      // Reload & confirm written code + self-check state persist
      await page.reload({ waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(
        page.locator('[data-written-answer="it3100-q-tl251-001"] textarea.es-written__textarea'),
      ).toHaveValue(sampleJava);

      // 6. Wrong-Answer Review populated from step 1 wrong check
      await page.goto('/subject/it3100/mistakes', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(page.locator('body')).toContainText(/Sổ tay lỗi sai|Lỗi sai/i);
      // At least 1 mistake item should be listed (it3100-q-hk251d2-002)
      await expect(page.locator('body')).not.toContainText(/Chưa có câu làm sai nào/i);
      await assertNoHorizontalOverflow(page, `Wrong Answer Review (${testInfo.project.name})`);
      if (!isMobile) {
        await saveShot(page, '16-oop-wrong-answer-review.png');
      }

      collector.assertClean(`E2E-02 (${testInfo.project.name})`);
    } finally {
      collector.dispose();
    }
  });

  test('E2E-03: OOP Simulated Mock Setup (45 MCQ + 2 Written / 70m), Runner Closed-Book + Reload Resume, and Separated Results', async ({
    page,
  }, testInfo) => {
    const isMobile = testInfo.project.name === 'mobile-chromium';
    // Keep desktop full mock lifecycle & mobile setup overflow verification fast and reliable
    const collector = attachRuntimeIssueCollector(page, {
      ignoreUrlPatterns: [/\/api\/auth\/session/],
    });

    try {
      await page.goto('/subject/it3100/mock', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(page.locator('body')).toContainText(/45 câu|45 TN/i);
      await expect(page.locator('body')).toContainText(/2 câu tự luận|2 TL/i);
      await expect(page.locator('body')).toContainText(/70 phút/i);
      await expect(page.locator('body')).toContainText(/mô phỏng/i);
      await assertNoHorizontalOverflow(page, `OOP Mock Setup (${testInfo.project.name})`);
      if (!isMobile) {
        await saveShot(page, '10-oop-mock-setup.png');
      }

      if (isMobile) {
        collector.assertClean('E2E-03 mobile setup');
        return;
      }

      // Start simulated mock exam
      await page.getByRole('button', { name: /Bắt đầu thi \(45 TN \+ 2 TL\)/i }).click();
      await page.waitForURL(/\/subject\/it3100\/mock\//);
      await waitForAppReady(page);

      // Verify closed-book: timer visible, NO hint button or model solution before submit
      await expect(page.locator('body')).toContainText(/\d{2}:\d{2}/);
      expect(await page.locator('[data-written-self-check]').count()).toBe(0);
      expect(await page.getByRole('button', { name: /Xem gợi ý/i }).count()).toBe(0);

      // Answer Question 1 (handles single_choice [role="radio"], multiple_choice [role="checkbox"], or short_answer)
      const q1Choice = page.locator('article [role="radio"], article [role="checkbox"]').first();
      const q1Short = page.locator('[data-short-answer] input, [data-short-answer] textarea').first();
      await expect(q1Choice.or(q1Short).first()).toBeVisible();
      const isQ1Choice = (await q1Choice.count()) > 0 && (await q1Choice.isVisible());
      if (isQ1Choice) {
        await q1Choice.click();
      } else {
        await q1Short.fill('byte, short, char, int, long, float, double');
        await page.waitForTimeout(1_300);
      }
      await page.waitForTimeout(400);
      await saveShot(page, '11-oop-mock-exam.png');

      // Reload mid-exam & verify timer + Q1 answer resume cleanly
      await page.reload({ waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(page.locator('body')).toContainText(/\d{2}:\d{2}/);
      if (isQ1Choice) {
        await expect(
          page.locator('article [role="radio"], article [role="checkbox"]').first(),
        ).toHaveAttribute('aria-checked', 'true');
      } else {
        await expect(
          page.locator('[data-short-answer] input, [data-short-answer] textarea').first(),
        ).toHaveValue('byte, short, char, int, long, float, double');
      }

      // Jump to last question (Written question #46/#47) and enter a short Java answer
      const writtenNavBtn = page.locator('button[aria-label*="(Tự luận)"]').first();
      await expect(writtenNavBtn).toBeVisible();
      await writtenNavBtn.click();
      const examWrittenArea = page.locator('textarea.es-written__textarea').first();
      await expect(examWrittenArea).toBeVisible();
      await examWrittenArea.fill('public class Demo extends Base {}');
      await page.waitForTimeout(1_300);

      // Submit mock exam via confirmation dialog
      await page.getByRole('button', { name: /Nộp bài/i }).first().click();
      await page.getByRole('button', { name: /Xác nhận nộp bài|Nộp bài & xem kết quả/i }).click();
      await waitForAppReady(page);

      // Results screen MUST separate objective MCQ score from written SELF_CHECK items
      await expect(page.locator('body')).toContainText(/tự luận|Tự chấm/i);
      await expect(page.locator('body')).toContainText(/45|trắc nghiệm/i);
      await assertNoHorizontalOverflow(page, 'OOP Mock Results (desktop)');
      await saveShot(page, '12-oop-exam-results.png');

      collector.assertClean('E2E-03 desktop mock lifecycle');
    } finally {
      collector.dispose();
    }
  });

  test('E2E-04: Original Exam Viewer (LOCAL_ONLY provenance, 0 PDF 404), Flashcards, Cheat Sheet, Dark Mode, Cloud Sync Guest Status, and Existing-Subject Regression', async ({
    page,
  }, testInfo) => {
    const isMobile = testInfo.project.name === 'mobile-chromium';
    const collector = attachRuntimeIssueCollector(page, {
      ignoreUrlPatterns: [/\/api\/auth\/session/],
    });
    const syncCalls: string[] = [];
    page.on('request', (req) => {
      if (/\/api\/sync\//.test(req.url())) {
        syncCalls.push(`${req.method()} ${req.url()}`);
      }
    });

    try {
      // 1. Original Exam Viewer (IT3100 non-public material shows clean provenance, 0 broken PDF 404)
      await page.goto('/subject/it3100/exams/it3100-exam-20251-d2', {
        waitUntil: 'domcontentloaded',
      });
      await waitForAppReady(page);
      await expect(page.locator('body')).toContainText(/2025\.1|IT3100/i);
      await assertNoHorizontalOverflow(page, `Original Exam Viewer (${testInfo.project.name})`);
      if (!isMobile) {
        await saveShot(page, '13-oop-original-exam-viewer.png');
      }

      // 2. Flashcards
      await page.goto('/subject/it3100/flashcards', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(page.getByTestId('flashcards-page')).toBeVisible();
      await assertNoHorizontalOverflow(page, `Flashcards (${testInfo.project.name})`);
      if (!isMobile) {
        await saveShot(page, '14-oop-flashcards.png');
      }

      // 3. Cheat Sheet
      await page.goto('/subject/it3100/cheatsheet', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(page.getByTestId('cheatsheet-page')).toBeVisible();
      await assertNoHorizontalOverflow(page, `Cheat Sheet (${testInfo.project.name})`);
      if (!isMobile) {
        await saveShot(page, '15-oop-cheatsheet.png');
      }

      // 4. Cloud Sync Status (Guest mode via Settings -> Account/Sync section, 0 /api/sync/* traffic)
      await page.goto('/settings', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(page.getByTestId('settings-account-section')).toBeVisible();
      await expect(page.locator('body')).toContainText(/IT3100/i);
      await assertNoHorizontalOverflow(page, `Settings Cloud Sync (${testInfo.project.name})`);
      if (!isMobile) {
        await page.getByTestId('settings-account-section').scrollIntoViewIfNeeded();
        await saveShot(page, '18-cloud-sync-status.png');
      }

      // 5. Dark Mode on IT3100 Overview
      await setThemeViaSettings(page, 'dark');
      await page.goto('/subject/it3100', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
      await assertNoHorizontalOverflow(page, `Dark Mode OOP (${testInfo.project.name})`);
      if (!isMobile) {
        await saveShot(page, '17-oop-dark-mode.png');
      }
      // Restore light theme for clean existing-subject regression shot
      await setThemeViaSettings(page, 'light');

      // 6. Existing Subject Regression (IT3190, IT3180, IT3120 + KaTeX 0 errors)
      for (const sid of ['it3190', 'it3180', 'it3120'] as const) {
        await page.goto(`/subject/${sid}`, { waitUntil: 'domcontentloaded' });
        await waitForAppReady(page);
        await expect(page.locator('.es-shell')).toHaveAttribute('data-subject', sid);
        await expect(page.getByTestId('subject-overview-page')).toBeVisible();
      }
      await page.goto('/subject/it3190/practice', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await assertZeroKatexErrors(page, '/subject/it3190/practice');
      await assertNoHorizontalOverflow(page, `IT3190 Regression (${testInfo.project.name})`);
      if (!isMobile) {
        await saveShot(page, '19-existing-subject-regression.png');
      }

      expect(syncCalls, 'Guest mode must not emit /api/sync/* traffic').toEqual([]);
      collector.assertClean(`E2E-04 (${testInfo.project.name})`);
    } finally {
      collector.dispose();
    }
  });
});
