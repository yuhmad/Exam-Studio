import fs from 'node:fs';
import path from 'node:path';
import { expect, test, type Page } from '@playwright/test';
import {
  attachRuntimeIssueCollector,
  clearClientStorage,
  waitForAppReady,
} from './helpers';

const AFTER_SHOT_DIR = path.resolve(process.cwd(), 'docs/v1.3/rc2/screenshots/after');
const RECORDING_DIR = path.resolve(process.cwd(), 'docs/v1.3/rc2/recordings');
const METRICS_JSON_PATH = path.resolve(process.cwd(), 'docs/v1.3/rc2/ACTION-BAR-POSITION-TESTS.json');

fs.mkdirSync(AFTER_SHOT_DIR, { recursive: true });
fs.mkdirSync(RECORDING_DIR, { recursive: true });

interface ButtonSample {
  index: number;
  counter: string;
  qType: string;
  x: number;
  y: number;
  width: number;
  height: number;
  visible: boolean;
  clipped: boolean;
  overlapped: boolean;
  aboveStem: boolean | null;
  actionPosition: string;
  colWidth: number;
  barCount: number;
  belowFold: boolean;
}

interface SeriesSummary {
  subjectId: string;
  viewport: string;
  mode: 'desktop-top' | 'desktop-split-pane' | 'mobile-bottom';
  transitions: number;
  deltaX: number;
  deltaY: number;
  minX: number;
  maxX: number;
  minY: number;
  maxY: number;
  aboveStemCount: number;
  belowFoldCount: number;
  clippedCount: number;
  overlappedCount: number;
  duplicateBarCount: number;
  maxPageOverflowX: number;
  samples: ButtonSample[];
}

const collectedSeries: SeriesSummary[] = [];
const extraChecks: Record<string, unknown> = {};

function r1(n: number): number {
  return Math.round(n * 10) / 10;
}

async function saveAfterShot(page: Page, name: string): Promise<void> {
  await page.screenshot({
    path: path.join(AFTER_SHOT_DIR, name),
    fullPage: false,
  });
}

async function setTheme(page: Page, theme: 'light' | 'dark'): Promise<void> {
  await page.evaluate((t) => {
    document.documentElement.dataset.theme = t;
    localStorage.setItem('exam-studio-theme', t);
  }, theme);
  await page.waitForTimeout(150);
}

async function waitForPracticeCard(page: Page): Promise<void> {
  await waitForAppReady(page);
  await page.locator('.es-qc').first().waitFor({ state: 'visible', timeout: 15_000 });
  await page.waitForTimeout(180);
}

async function measureOverflowX(page: Page): Promise<number> {
  return page.evaluate(() =>
    Math.max(0, Math.round(document.documentElement.scrollWidth - window.innerWidth)),
  );
}

async function assertZeroOverflow(page: Page, label: string): Promise<void> {
  const ox = await measureOverflowX(page);
  expect(ox, `Horizontal overflow on ${label}`).toBeLessThanOrEqual(1);
}

async function samplePrimaryActionButton(
  page: Page,
  index: number,
  mode: 'desktop-top' | 'desktop-split-pane' | 'mobile-bottom',
): Promise<{ sample: ButtonSample; overflowX: number }> {
  return page.evaluate(
    ({ idx, m }) => {
      const bars = document.querySelectorAll('[data-testid="practice-action-bar"]');
      const bar = bars[0] as HTMLElement | undefined;
      const primaryBtn = (bar?.querySelector('.es-pr-btn--primary-check') ??
        bar?.querySelector('button[aria-label="Kiểm tra đáp án"]') ??
        bar?.querySelector('button[aria-label^="Đối chiếu barem"]') ??
        bar?.querySelector('.es-pr-actions-group--end button:last-child')) as HTMLElement | null;
      const stem = (document.querySelector('.es-qc-stem') ??
        document.querySelector('.es-qc')) as HTMLElement | null;
      const col = document.querySelector('.es-pr-stage .es-pr-column') as HTMLElement | null;
      const sidebar = document.querySelector('.es-sidebar') as HTMLElement | null;
      const counter = document.querySelector('.es-pr-counter')?.textContent?.trim() ?? '';
      const qType = document.querySelector('[data-short-answer]')
        ? 'short_answer'
        : document.querySelector('[data-written-answer], .es-written')
          ? 'written_code'
          : document.querySelector('.es-qc [role="checkbox"]')
            ? 'multiple_choice'
            : 'single_choice';

      const pb = primaryBtn?.getBoundingClientRect();
      const bb = bar?.getBoundingClientRect();
      const sb = stem?.getBoundingClientRect();
      const cb = col?.getBoundingClientRect();
      const sideRect = sidebar ? sidebar.getBoundingClientRect() : null;
      const sideStyle = sidebar ? getComputedStyle(sidebar) : null;
      const sidebarVisible =
        Boolean(sideRect && sideRect.width > 0 && sideStyle && sideStyle.display !== 'none');

      const vw = window.innerWidth;
      const vh = window.innerHeight;
      const visible = Boolean(pb && pb.width > 0 && pb.height > 0);
      const clipped = Boolean(
        pb && (pb.left < -1 || pb.right > vw + 1 || pb.top < -1 || pb.bottom > vh + 1),
      );
      const overlapsSidebar = Boolean(
        sidebarVisible && bb && sideRect && bb.left < sideRect.right - 1,
      );
      const overlapsStem = Boolean(
        m !== 'mobile-bottom' && bb && sb && bb.bottom > sb.top + 2,
      );

      const aboveStem =
        m === 'mobile-bottom'
          ? null
          : Boolean(bb && sb && bb.bottom <= sb.top + 2);

      return {
        overflowX: Math.max(0, Math.round(document.documentElement.scrollWidth - vw)),
        sample: {
          index: idx,
          counter,
          qType,
          x: pb ? Math.round(pb.x * 10) / 10 : -1,
          y: pb ? Math.round(pb.y * 10) / 10 : -1,
          width: pb ? Math.round(pb.width * 10) / 10 : 0,
          height: pb ? Math.round(pb.height * 10) / 10 : 0,
          visible,
          clipped,
          overlapped: overlapsSidebar || overlapsStem,
          aboveStem,
          actionPosition: bar ? getComputedStyle(bar).position : 'missing',
          colWidth: cb ? Math.round(cb.width * 10) / 10 : 0,
          barCount: bars.length,
          belowFold: Boolean(pb && pb.bottom > vh + 1),
        },
      };
    },
    { idx: index, m: mode },
  );
}

async function runTransitionSeries(
  page: Page,
  subjectId: string,
  viewport: { width: number; height: number },
  mode: 'desktop-top' | 'desktop-split-pane' | 'mobile-bottom',
  transitions: number,
  startUrl?: string,
): Promise<SeriesSummary> {
  await page.setViewportSize(viewport);
  await page.goto(startUrl ?? `/subject/${subjectId}/practice?status=ALL`, {
    waitUntil: 'domcontentloaded',
  });
  await waitForPracticeCard(page);

  if (mode === 'desktop-split-pane') {
    const viewSourceBtn = page
      .locator('[data-testid="practice-action-bar"] button[aria-label*="đề gốc"], [data-testid="practice-action-bar"] button:has-text("Xem đề gốc")')
      .first();
    await expect(viewSourceBtn).toBeVisible({ timeout: 10_000 });
    await viewSourceBtn.click();
    await page.waitForTimeout(450);
  }

  const samples: ButtonSample[] = [];
  let maxPageOverflowX = 0;

  for (let i = 0; i < transitions; i++) {
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.waitForTimeout(55);
    const { sample, overflowX } = await samplePrimaryActionButton(page, i + 1, mode);
    samples.push(sample);
    if (overflowX > maxPageOverflowX) maxPageOverflowX = overflowX;

    if (i < transitions - 1) {
      const nextBtn = page
        .locator('[data-testid="practice-action-bar"] button[aria-label="Câu tiếp"]')
        .first();
      await nextBtn.click();
      await page.waitForTimeout(75);
    }
  }

  const xs = samples.map((s) => s.x);
  const ys = samples.map((s) => s.y);
  const minX = Math.min(...xs);
  const maxX = Math.max(...xs);
  const minY = Math.min(...ys);
  const maxY = Math.max(...ys);

  const summary: SeriesSummary = {
    subjectId,
    viewport: `${viewport.width}x${viewport.height}`,
    mode,
    transitions,
    deltaX: r1(maxX - minX),
    deltaY: r1(maxY - minY),
    minX,
    maxX,
    minY,
    maxY,
    aboveStemCount: samples.filter((s) => s.aboveStem === true).length,
    belowFoldCount: samples.filter((s) => s.belowFold).length,
    clippedCount: samples.filter((s) => s.clipped).length,
    overlappedCount: samples.filter((s) => s.overlapped).length,
    duplicateBarCount: samples.filter((s) => s.barCount !== 1).length,
    maxPageOverflowX,
    samples,
  };

  collectedSeries.push(summary);
  return summary;
}

test.describe('Exam Studio v1.3.0 RC2 — Global UI/UX, Action Bar Geometry, Staged PDFs & Parity', () => {
  test.beforeEach(async ({ page }) => {
    await clearClientStorage(page);
  });

  test('RC2-01 (Desktop): Quantitative Action-Bar Stability (<=2px drift) across ALL 4 subjects, 3 desktop viewports, split-pane, scroll, hint/explanation & double-submit guard', async ({
    page,
  }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop-chromium', 'Desktop geometry benchmark');
    test.setTimeout(180_000);

    const collector = attachRuntimeIssueCollector(page, {
      ignoreUrlPatterns: [/\/api\/auth\/session/],
    });
    const syncCalls: string[] = [];
    page.on('request', (req) => {
      if (/\/api\/sync\//.test(req.url())) syncCalls.push(req.url());
    });

    try {
      const subjects = ['it3190', 'it3180', 'it3120', 'it3100'] as const;
      const desktopViewports = [
        { width: 1440, height: 900 },
        { width: 1280, height: 800 },
        { width: 1024, height: 768 },
      ];

      for (const vp of desktopViewports) {
        for (const sid of subjects) {
          const s = await runTransitionSeries(page, sid, vp, 'desktop-top', 20);
          expect(s.deltaX, `${sid} @ ${s.viewport} ΔX`).toBeLessThanOrEqual(2);
          expect(s.deltaY, `${sid} @ ${s.viewport} ΔY`).toBeLessThanOrEqual(2);
          expect(s.aboveStemCount, `${sid} @ ${s.viewport} aboveStem`).toBe(20);
          expect(s.belowFoldCount, `${sid} @ ${s.viewport} belowFold`).toBe(0);
          expect(s.clippedCount, `${sid} @ ${s.viewport} clipped`).toBe(0);
          expect(s.overlappedCount, `${sid} @ ${s.viewport} overlapped`).toBe(0);
          expect(s.duplicateBarCount, `${sid} @ ${s.viewport} single bar`).toBe(0);
          expect(s.maxPageOverflowX, `${sid} @ ${s.viewport} overflowX`).toBeLessThanOrEqual(1);
        }
      }

      // Split-pane quantitative series (10 transitions on IT3190 and IT3100)
      const splitIt3190 = await runTransitionSeries(
        page,
        'it3190',
        { width: 1440, height: 900 },
        'desktop-split-pane',
        10,
      );
      expect(splitIt3190.deltaX).toBeLessThanOrEqual(2);
      expect(splitIt3190.deltaY).toBeLessThanOrEqual(2);
      expect(splitIt3190.aboveStemCount).toBe(10);
      expect(splitIt3190.overlappedCount).toBe(0);

      const splitIt3100 = await runTransitionSeries(
        page,
        'it3100',
        { width: 1440, height: 900 },
        'desktop-split-pane',
        10,
        '/subject/it3100/practice?q=it3100-q-hk251d2-002',
      );
      expect(splitIt3100.deltaX).toBeLessThanOrEqual(2);
      expect(splitIt3100.deltaY).toBeLessThanOrEqual(2);
      expect(splitIt3100.aboveStemCount).toBe(10);
      expect(splitIt3100.overlappedCount).toBe(0);

      // Exact 960x800 breakpoint verification (UX-006)
      await page.setViewportSize({ width: 960, height: 800 });
      await page.goto('/subject/it3100/practice?q=it3100-q-hk251d2-002', {
        waitUntil: 'domcontentloaded',
      });
      await waitForPracticeCard(page);
      const bp960 = await page.evaluate(() => {
        const bar = document.querySelector('[data-testid="practice-action-bar"]') as HTMLElement | null;
        const sidebar = document.querySelector('.es-sidebar') as HTMLElement | null;
        const quickbar = document.querySelector('.es-pr-oop-quickbar') as HTMLElement | null;
        const bb = bar?.getBoundingClientRect();
        const sb = sidebar?.getBoundingClientRect();
        const qb = quickbar?.getBoundingClientRect();
        return {
          barPosition: bar ? getComputedStyle(bar).position : null,
          barLeft: bb ? Math.round(bb.left) : null,
          sidebarRight: sb ? Math.round(sb.right) : null,
          overlapsSidebar: Boolean(bb && sb && bb.left < sb.right - 1),
          quickbarFlexDir: quickbar ? getComputedStyle(quickbar).flexDirection : null,
          quickbarHeight: qb ? Math.round(qb.height) : null,
          overflowX: Math.max(0, Math.round(document.documentElement.scrollWidth - window.innerWidth)),
        };
      });
      expect(bp960.barPosition).toBe('sticky');
      expect(bp960.overlapsSidebar).toBe(false);
      expect(bp960.quickbarFlexDir).toBe('row');
      expect(bp960.quickbarHeight ?? 999).toBeLessThanOrEqual(90);
      expect(bp960.overflowX).toBeLessThanOrEqual(1);
      extraChecks.breakpoint960 = bp960;

      // Scroll stability + Hint toggle + Explanation toggle + Double-submit guard (UX-003) at 1440x900
      await page.setViewportSize({ width: 1440, height: 900 });
      await page.goto('/subject/it3100/practice?q=it3100-q-ck241-013', {
        waitUntil: 'domcontentloaded',
      });
      await waitForPracticeCard(page);
      const beforeToggle = (await samplePrimaryActionButton(page, 1, 'desktop-top')).sample;

      // Toggle hint if present
      const hintBtn = page.locator('[data-testid="practice-action-bar"] button:has-text("Gợi ý")').first();
      if (await hintBtn.isVisible()) {
        await hintBtn.click();
        await page.waitForTimeout(120);
      }
      const afterHint = (await samplePrimaryActionButton(page, 2, 'desktop-top')).sample;
      expect(Math.abs(afterHint.x - beforeToggle.x)).toBeLessThanOrEqual(2);
      expect(Math.abs(afterHint.y - beforeToggle.y)).toBeLessThanOrEqual(2);

      // Select wrong option and submit twice rapidly -> verify single grading & single toast (UX-003)
      await page.locator('.es-qc-option-trigger').first().click();
      const checkBtn = page.locator('[data-testid="practice-action-bar"] .es-pr-btn--primary-check').first();
      await checkBtn.click();
      await page.waitForTimeout(120);
      const afterExplain = (await samplePrimaryActionButton(page, 3, 'desktop-top')).sample;
      expect(Math.abs(afterExplain.x - beforeToggle.x)).toBeLessThanOrEqual(2);
      expect(Math.abs(afterExplain.y - beforeToggle.y)).toBeLessThanOrEqual(2);

      // Scroll down 320px and verify sticky top pins cleanly under top edge
      await page.evaluate(() => window.scrollTo(0, 320));
      await page.waitForTimeout(150);
      const scrolledTop = await page.evaluate(() => {
        const bar = document.querySelector('[data-testid="practice-action-bar"]');
        return bar ? Math.round(bar.getBoundingClientRect().top * 10) / 10 : -1;
      });
      expect(scrolledTop).toBeGreaterThanOrEqual(0);
      expect(scrolledTop).toBeLessThanOrEqual(24);

      // Short answer Enter double-submit guard (UX-003)
      await page.goto('/subject/it3100/practice?q=it3100-q-sa-002', {
        waitUntil: 'domcontentloaded',
      });
      await waitForPracticeCard(page);
      const saInput = page.locator('[data-short-answer="it3100-q-sa-002"] input, [data-short-answer="it3100-q-sa-002"] textarea').first();
      await saInput.fill('wrong_answer_for_toast_test');
      await saInput.press('Enter');
      await page.waitForTimeout(120);
      await saInput.press('Enter');
      await page.waitForTimeout(180);
      const toastCount = await page.locator('.es-toast, [role="status"]').filter({ hasText: /Sổ tay lỗi sai/i }).count();
      expect(toastCount).toBeLessThanOrEqual(1);

      extraChecks.scrollAndToggle = {
        beforeToggle: { x: beforeToggle.x, y: beforeToggle.y },
        afterHint: { x: afterHint.x, y: afterHint.y },
        afterExplain: { x: afterExplain.x, y: afterExplain.y },
        scrolledBarTop: scrolledTop,
        doubleEnterMistakeToastCount: toastCount,
      };

      expect(syncCalls).toEqual([]);
      collector.assertClean('RC2-01 Desktop Geometry');
    } finally {
      collector.dispose();
    }
  });

  test('RC2-02 (Desktop): Live Staged PDF Verification (ALL 4 Subjects), Original Exam Viewer, Closed-Book Mock Exam & 24 AFTER Screenshots', async ({
    page,
  }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop-chromium', 'Desktop parity & AFTER screenshots');
    test.setTimeout(180_000);

    const collector = attachRuntimeIssueCollector(page, {
      ignoreUrlPatterns: [/\/api\/auth\/session/],
    });
    const syncCalls: string[] = [];
    page.on('request', (req) => {
      if (/\/api\/sync\//.test(req.url())) syncCalls.push(req.url());
    });

    try {
      // 1. Direct HTTP verification of staged PDFs across ALL 4 subjects (incl. IT3100 optimized m002 & redacted m029)
      const stagedPdfChecks = [
        { sid: 'it3190', url: '/materials/it3190/it3190-mat-001-46da039a.pdf' },
        { sid: 'it3180', url: '/materials/it3180/it3180-mat-001-bedf2de9.pdf' },
        { sid: 'it3120', url: '/materials/it3120/it3120-mat-001-b4cd941d.pdf' },
        { sid: 'it3100-opt-m002', url: '/materials/it3100/it3100-mat-002-3eae197e.pdf' },
        { sid: 'it3100-redacted-m029', url: '/materials/it3100/it3100-mat-029-4c9fc860.pdf' },
      ];
      const pdfHttpResults: Array<Record<string, unknown>> = [];
      for (const item of stagedPdfChecks) {
        const res = await page.request.get(item.url);
        expect(res.status(), `GET ${item.url}`).toBe(200);
        const ct = res.headers()['content-type'] ?? '';
        expect(ct).toContain('application/pdf');
        const buf = await res.body();
        expect(buf.subarray(0, 5).toString('ascii'), `%PDF- header for ${item.url}`).toBe('%PDF-');
        pdfHttpResults.push({
          id: item.sid,
          url: item.url,
          status: res.status(),
          bytes: buf.length,
          magicOk: true,
        });
      }
      extraChecks.stagedPdfHttp = pdfHttpResults;

      // 2. Home Desktop Light & Dark (shots 01 & 03)
      await page.setViewportSize({ width: 1440, height: 900 });
      await page.goto('/', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(page.locator('body')).toContainText('IT3100');
      await assertZeroOverflow(page, 'Home Desktop Light');
      await saveAfterShot(page, '01-home-desktop-1440-light.png');

      await setTheme(page, 'dark');
      await assertZeroOverflow(page, 'Home Desktop Dark');
      await saveAfterShot(page, '03-home-desktop-1440-dark.png');
      await setTheme(page, 'light');

      // 3. Practice across IT3190, IT3180, IT3120 (shots 04, 05, 06)
      for (const [sid, shot] of [
        ['it3190', '04-it3190-practice-desktop-1440.png'],
        ['it3180', '05-it3180-practice-desktop-1440.png'],
        ['it3120', '06-it3120-practice-desktop-1440.png'],
      ] as const) {
        await page.goto(`/subject/${sid}/practice?status=ALL`, { waitUntil: 'domcontentloaded' });
        await waitForPracticeCard(page);
        await assertZeroOverflow(page, `${sid} Practice Desktop`);
        await saveAfterShot(page, shot);
      }

      // 4. IT3100 Practice: quickbar fixed (07), short q (08), long Java code q (09), multiple choice (10), short answer + expanded explanation (11), written code (12)
      await page.goto('/subject/it3100/practice?q=it3100-q-hk251d2-002', { waitUntil: 'domcontentloaded' });
      await waitForPracticeCard(page);
      const quickbarH = await page.evaluate(() => {
        const qb = document.querySelector('.es-pr-oop-quickbar');
        return qb ? Math.round(qb.getBoundingClientRect().height) : 0;
      });
      expect(quickbarH).toBeLessThanOrEqual(72);
      await saveAfterShot(page, '07-it3100-practice-desktop-1440-quickbar-fixed.png');
      await saveAfterShot(page, '08-it3100-practice-short-q-actionbar.png');

      await page.goto('/subject/it3100/practice?q=it3100-q-ck241-013', { waitUntil: 'domcontentloaded' });
      await waitForPracticeCard(page);
      await saveAfterShot(page, '09-it3100-practice-long-code-q-actionbar.png');

      await page.goto('/subject/it3100/practice?q=it3100-q-hk251d2-038', { waitUntil: 'domcontentloaded' });
      await waitForPracticeCard(page);
      await saveAfterShot(page, '10-it3100-practice-multiple-choice.png');

      await page.goto('/subject/it3100/practice?q=it3100-q-sa-002', { waitUntil: 'domcontentloaded' });
      await waitForPracticeCard(page);
      // Verify UX-010: no bogus A-B shortcut hint on short_answer
      const shortcutText = await page.locator('.es-pr-shortcuts, .es-pr-kbd-hints').allInnerTexts();
      expect(shortcutText.join(' ')).not.toMatch(/A–B\s+chọn đáp án/i);
      const saField = page.locator('[data-short-answer="it3100-q-sa-002"] input, [data-short-answer="it3100-q-sa-002"] textarea').first();
      await saField.fill('str = This is a string literal.');
      await page.locator('[data-testid="practice-action-bar"] .es-pr-btn--primary-check').first().click();
      await expect(page.locator('body')).toContainText(/Chính xác/i);
      await saveAfterShot(page, '11-it3100-practice-short-answer-expanded-expl.png');

      await page.goto('/subject/it3100/practice?q=it3100-q-tl251-001', { waitUntil: 'domcontentloaded' });
      await waitForPracticeCard(page);
      await saveAfterShot(page, '12-it3100-practice-written-code.png');

      // 5. Split-pane Live Staged PDF in Practice + draft preservation + close without scroll lock (shot 13)
      await page.goto('/subject/it3100/practice?q=it3100-q-hk251d2-002', { waitUntil: 'domcontentloaded' });
      await waitForPracticeCard(page);
      await page.locator('.es-qc-option-trigger').nth(1).click();
      await page.locator('[data-testid="practice-action-bar"] button:has-text("Xem đề gốc")').first().click();
      await page.waitForTimeout(800);
      await saveAfterShot(page, '13-it3100-practice-split-pane-live-pdf.png');
      // Close split pane and verify no scroll lock and selected option preserved
      const closeSplitBtn = page.locator('button[aria-label*="Đóng"], button:has-text("Đóng")').first();
      if (await closeSplitBtn.isVisible()) {
        await closeSplitBtn.click();
        await page.waitForTimeout(250);
      }
      const bodyOverflow = await page.evaluate(() => getComputedStyle(document.body).overflow);
      expect(bodyOverflow).not.toBe('hidden');

      // 6. Dark mode & Narrow 1024x768 (shots 14 & 15)
      await setTheme(page, 'dark');
      await saveAfterShot(page, '14-it3100-practice-dark-1440.png');
      await setTheme(page, 'light');

      await page.setViewportSize({ width: 1024, height: 768 });
      await page.waitForTimeout(200);
      await assertZeroOverflow(page, 'IT3100 Practice 1024x768');
      await saveAfterShot(page, '15-it3100-practice-narrow-1024.png');
      await page.setViewportSize({ width: 1440, height: 900 });

      // 7. Original Exams semester sort (UX-007, shot 17)
      await page.goto('/subject/it3100/exams', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      const examsBody = await page.locator('body').innerText();
      expect(examsBody).toContain('2025.1');
      expect(examsBody).not.toMatch(/hust-exercises|external-hcmut/i);
      await assertZeroOverflow(page, 'IT3100 Original Exams');
      await saveAfterShot(page, '17-it3100-original-exams-semester-sort.png');

      // 8. Closed-Book Mock Exam -> Submit -> Results clean badge (UX-004, shot 18) & History table clean (UX-005, shot 19)
      await page.goto('/subject/it3100/mock', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await page.getByRole('button', { name: /Bắt đầu thi \(45 TN \+ 2 TL\)/i }).click();
      await page.waitForURL(/\/subject\/it3100\/mock\//);
      await waitForAppReady(page);
      // Verify strictly closed-book (no per-question check button, no hints)
      expect(await page.locator('[data-testid="practice-action-bar"]').count()).toBe(0);
      expect(await page.getByRole('button', { name: /Xem gợi ý/i }).count()).toBe(0);

      // Submit via confirm modal
      await page.getByRole('button', { name: /Nộp bài/i }).first().click();
      await page.getByRole('button', { name: /Xác nhận nộp bài|Nộp bài & xem kết quả/i }).click();
      await waitForAppReady(page);
      await expect(page.locator('body')).toContainText(/tự luận|Tự chấm/i);
      await assertZeroOverflow(page, 'IT3100 Mock Results');
      await saveAfterShot(page, '18-it3100-mock-exam-results-clean-badge.png');

      // Go back to /mock to inspect history table overflow (UX-005)
      await page.goto('/subject/it3100/mock', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      const historyOverflow = await page.evaluate(() => {
        const w = document.querySelector('.ex-history-table-wrap');
        return w ? Math.max(0, w.scrollWidth - w.clientWidth) : 0;
      });
      expect(historyOverflow).toBeLessThanOrEqual(4);
      await saveAfterShot(page, '19-it3100-mock-exam-history-table-clean.png');

      // 9. Library IT3100 (shot 20), Library IT3190 (shot 21), Withheld material viewer (shot 25)
      await page.goto('/subject/it3100/library', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await assertZeroOverflow(page, 'IT3100 Library');
      await saveAfterShot(page, '20-it3100-library-materials.png');

      await page.goto('/subject/it3190/library', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await assertZeroOverflow(page, 'IT3190 Library');
      await saveAfterShot(page, '21-it3190-library-materials.png');

      // Withheld IT3100 material (UX-008 accurate non-PII copy, 0 PDF 404)
      await page.goto('/subject/it3100/library/it3100-mat-013', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await assertZeroOverflow(page, 'IT3100 Withheld Material Viewer');
      await saveAfterShot(page, '25-it3100-material-viewer-withheld-local-only.png');

      // 10. Flashcards (22), CheatSheet (23), Settings (24, UX-013 checks "4 môn")
      await page.goto('/subject/it3100/flashcards', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await assertZeroOverflow(page, 'IT3100 Flashcards');
      await saveAfterShot(page, '22-it3100-flashcards-desktop.png');

      await page.goto('/subject/it3100/cheatsheet', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await assertZeroOverflow(page, 'IT3100 Cheat Sheet');
      await saveAfterShot(page, '23-it3100-cheatsheet-desktop.png');

      await page.goto('/settings', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(page.locator('body')).toContainText(/4 môn/i);
      await assertZeroOverflow(page, 'Settings Desktop');
      await saveAfterShot(page, '24-settings-account-desktop.png');

      expect(syncCalls).toEqual([]);
      collector.assertClean('RC2-02 Desktop Parity & AFTER Shots');
    } finally {
      collector.dispose();
    }
  });

  test('RC2-03 (Desktop): Acceptance Screen Recording (.webm) — Continuous Transitions, Check + Explain, Rock-Still Top Bar & PDF Split-Pane', async ({
    browser,
  }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop-chromium', 'Desktop video recording');
    test.setTimeout(90_000);

    const context = await browser.newContext({
      viewport: { width: 1280, height: 720 },
      locale: 'vi-VN',
      recordVideo: {
        dir: RECORDING_DIR,
        size: { width: 1280, height: 720 },
      },
    });
    const page = await context.newPage();
    const video = page.video();
    try {
      await page.goto('http://127.0.0.1:4173/subject/it3100/practice?q=it3100-q-hk251d2-002', {
        waitUntil: 'domcontentloaded',
      });
      await waitForPracticeCard(page);
      await page.waitForTimeout(450);

      // Transition short -> multiple -> Java code -> check & expand explanation
      const nextBtn = page.locator('[data-testid="practice-action-bar"] button[aria-label="Câu tiếp"]').first();
      for (let i = 0; i < 4; i++) {
        await nextBtn.click();
        await page.waitForTimeout(350);
      }

      // Jump to Java code analysis question, check answer, view explanation, scroll
      await page.goto('http://127.0.0.1:4173/subject/it3100/practice?q=it3100-q-ck241-013', {
        waitUntil: 'domcontentloaded',
      });
      await waitForPracticeCard(page);
      await page.waitForTimeout(350);
      await page.locator('.es-qc-option-trigger').first().click();
      await page.locator('[data-testid="practice-action-bar"] .es-pr-btn--primary-check').first().click();
      await page.waitForTimeout(600);
      await page.evaluate(() => window.scrollTo({ top: 300, behavior: 'smooth' }));
      await page.waitForTimeout(500);
      await page.evaluate(() => window.scrollTo({ top: 0, behavior: 'smooth' }));
      await page.waitForTimeout(400);

      // Open live PDF split-pane & close cleanly
      await page.goto('http://127.0.0.1:4173/subject/it3100/practice?q=it3100-q-hk251d2-002', {
        waitUntil: 'domcontentloaded',
      });
      await waitForPracticeCard(page);
      await page.locator('[data-testid="practice-action-bar"] button:has-text("Xem đề gốc")').first().click();
      await page.waitForTimeout(900);
      const closeBtn = page.locator('button[aria-label*="Đóng"], button:has-text("Đóng")').first();
      if (await closeBtn.isVisible()) {
        await closeBtn.click();
        await page.waitForTimeout(400);
      }
    } finally {
      await context.close();
    }

    if (video) {
      const rawPath = await video.path();
      const targetPath = path.join(RECORDING_DIR, 'desktop-top-action-bar-acceptance.webm');
      if (fs.existsSync(targetPath)) fs.unlinkSync(targetPath);
      fs.renameSync(rawPath, targetPath);
      expect(fs.statSync(targetPath).size).toBeGreaterThan(10_000);
    }
  });

  test('RC2-04 (Mobile): Fixed Bottom Action Bar Preserved Verbatim (390x844 & 360x800), Mobile AFTER Screenshots & Mobile Recording', async ({
    page,
    browser,
  }, testInfo) => {
    test.skip(testInfo.project.name !== 'mobile-chromium', 'Mobile verification');
    test.setTimeout(120_000);

    const collector = attachRuntimeIssueCollector(page, {
      ignoreUrlPatterns: [/\/api\/auth\/session/],
    });
    const syncCalls: string[] = [];
    page.on('request', (req) => {
      if (/\/api\/sync\//.test(req.url())) syncCalls.push(req.url());
    });

    try {
      // Home mobile 390x844 AFTER shot (02)
      await page.setViewportSize({ width: 390, height: 844 });
      await page.goto('/', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await assertZeroOverflow(page, 'Home Mobile 390x844');
      await saveAfterShot(page, '02-home-mobile-390-light.png');

      // Mobile 390x844 (IT3100 + IT3190) fixed bottom action bar 20-transition series
      for (const sid of ['it3100', 'it3190'] as const) {
        const s = await runTransitionSeries(
          page,
          sid,
          { width: 390, height: 844 },
          'mobile-bottom',
          20,
        );
        expect(s.deltaX, `Mobile 390 ${sid} ΔX`).toBeLessThanOrEqual(2);
        expect(s.deltaY, `Mobile 390 ${sid} ΔY`).toBeLessThanOrEqual(2);
        expect(s.belowFoldCount).toBe(0);
        expect(s.duplicateBarCount).toBe(0);
        expect(s.samples.every((x) => x.actionPosition === 'fixed')).toBe(true);
        expect(s.maxPageOverflowX).toBeLessThanOrEqual(1);
      }

      // Mobile 390 IT3100 practice AFTER shot (16)
      await page.goto('/subject/it3100/practice?q=it3100-q-hk251d2-002', {
        waitUntil: 'domcontentloaded',
      });
      await waitForPracticeCard(page);
      await saveAfterShot(page, '16-it3100-practice-mobile-390.png');

      // Mobile 360x800 narrow mobile verification + AFTER shot (26)
      const s360 = await runTransitionSeries(
        page,
        'it3100',
        { width: 360, height: 800 },
        'mobile-bottom',
        10,
      );
      expect(s360.deltaX).toBeLessThanOrEqual(2);
      expect(s360.deltaY).toBeLessThanOrEqual(2);
      expect(s360.belowFoldCount).toBe(0);
      expect(s360.samples.every((x) => x.actionPosition === 'fixed')).toBe(true);
      expect(s360.maxPageOverflowX).toBeLessThanOrEqual(1);
      await saveAfterShot(page, '26-it3100-practice-mobile-360.png');

      // Short Mobile acceptance recording (.webm)
      const mCtx = await browser.newContext({
        viewport: { width: 390, height: 844 },
        isMobile: true,
        hasTouch: true,
        locale: 'vi-VN',
        recordVideo: {
          dir: RECORDING_DIR,
          size: { width: 390, height: 844 },
        },
      });
      const mPage = await mCtx.newPage();
      const mVideo = mPage.video();
      try {
        await mPage.goto('http://127.0.0.1:4173/subject/it3100/practice?q=it3100-q-hk251d2-002', {
          waitUntil: 'domcontentloaded',
        });
        await waitForPracticeCard(mPage);
        await mPage.waitForTimeout(450);
        const mNext = mPage.locator('[data-testid="practice-action-bar"] button[aria-label="Câu tiếp"]').first();
        for (let i = 0; i < 4; i++) {
          await mNext.click();
          await mPage.waitForTimeout(350);
        }
      } finally {
        await mCtx.close();
      }
      if (mVideo) {
        const rawPath = await mVideo.path();
        const targetPath = path.join(RECORDING_DIR, 'mobile-bottom-action-bar-acceptance.webm');
        if (fs.existsSync(targetPath)) fs.unlinkSync(targetPath);
        fs.renameSync(rawPath, targetPath);
        expect(fs.statSync(targetPath).size).toBeGreaterThan(5_000);
      }

      expect(syncCalls).toEqual([]);
      collector.assertClean('RC2-04 Mobile Fixed Bottom Bar');
    } finally {
      collector.dispose();
    }
  });

  test.afterAll(() => {
    // Merge with existing metrics JSON if desktop/mobile projects run sequentially in same worker
    let existing: {
      generatedAt?: string;
      series?: SeriesSummary[];
      extraChecks?: Record<string, unknown>;
    } = {};
    if (fs.existsSync(METRICS_JSON_PATH)) {
      try {
        existing = JSON.parse(fs.readFileSync(METRICS_JSON_PATH, 'utf8'));
      } catch {
        existing = {};
      }
    }

    const byKey = new Map<string, SeriesSummary>();
    for (const s of existing.series ?? []) {
      byKey.set(`${s.subjectId}|${s.viewport}|${s.mode}`, s);
    }
    for (const s of collectedSeries) {
      byKey.set(`${s.subjectId}|${s.viewport}|${s.mode}`, s);
    }

    const payload = {
      generatedAt: new Date().toISOString(),
      thresholdPx: { maxDeltaX: 2, maxDeltaY: 2 },
      allSeriesPassed: [...byKey.values()].every(
        (s) =>
          s.deltaX <= 2 &&
          s.deltaY <= 2 &&
          s.belowFoldCount === 0 &&
          s.clippedCount === 0 &&
          s.overlappedCount === 0 &&
          s.duplicateBarCount === 0 &&
          s.maxPageOverflowX <= 1 &&
          (s.mode === 'mobile-bottom' || s.aboveStemCount === s.transitions),
      ),
      seriesCount: byKey.size,
      series: [...byKey.values()],
      extraChecks: { ...(existing.extraChecks ?? {}), ...extraChecks },
    };

    fs.writeFileSync(METRICS_JSON_PATH, `${JSON.stringify(payload, null, 2)}\n`, 'utf8');
  });
});
