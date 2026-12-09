import { expect, test, type Page } from '@playwright/test';
import {
  assertBodyScrollUnlocked,
  assertNoHorizontalOverflow,
  assertZeroKatexErrors,
  attachRuntimeIssueCollector,
  clearClientStorage,
  getOptionButtonByIndex,
  waitForAppReady,
  waitForVisibleImages,
} from './helpers';

const BASELINE_PRACTICE_URL = '/subject/it3190/practice?q=it3190-q-ck211-002'; // opt-b (index 1) is VERIFIED correct
const IT3120_UML_PRACTICE_URL = '/subject/it3120/practice?q=it3120-q-ck242k3-001';
const PDF_VIEWER_URL =
  '/subject/it3190/library/it3190-mat-001?returnTo=%2Fsubject%2Fit3190%2Flibrary';

const FORBIDDEN_JARGON_RULES: ReadonlyArray<{ readonly key: string; readonly re: RegExp }> = [
  { key: 'SHA-256', re: /SHA-256/i },
  { key: 'math-verification.py', re: /math-verification\.py/i },
  { key: 'scriptVerified', re: /scriptVerified/i },
  { key: 'PII:', re: /PII\s*:/i },
  { key: 'originalExamRefs', re: /originalExamRefs/ },
  { key: 'IndexedDB', re: /IndexedDB/i },
  { key: 'Zod', re: /\bZod\b/ },
  { key: 'schemaVersion', re: /schemaVersion/ },
  { key: 'Cloudflare', re: /Cloudflare/i },
  { key: '10 MiB', re: /10\s*MiB/i },
  { key: 'deadlineAt', re: /deadlineAt/ },
  { key: 'rawVerificationEnum', re: /\b(VERIFIED|PROVISIONAL|CONFLICTING|UNVERIFIED)\b/ },
  { key: 'X/M', re: /\bX\/M\b/ },
];

async function countVisibleMatchingText(page: Page, selector: string, pattern: RegExp): Promise<number> {
  return page.evaluate(
    ({ sel, src, flags }) => {
      const re = new RegExp(src, flags);
      return Array.from(document.querySelectorAll<HTMLElement>(sel)).filter((el) => {
        if (el.closest('[hidden], [inert], [role="dialog"]')) return false;
        const st = getComputedStyle(el);
        if (st.display === 'none' || st.visibility === 'hidden' || Number.parseFloat(st.opacity || '1') <= 0) {
          return false;
        }
        const r = el.getBoundingClientRect();
        if (r.width <= 1 || r.height <= 1) return false;
        const label = (
          el.getAttribute('aria-label') ||
          el.innerText ||
          el.textContent ||
          el.getAttribute('title') ||
          ''
        )
          .replace(/\s+/g, ' ')
          .trim();
        return re.test(label);
      }).length;
    },
    { sel: selector, src: pattern.source, flags: pattern.flags },
  );
}

async function measurePracticeFold(page: Page) {
  return page.evaluate(() => {
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const isVisible = (el: Element | null): el is HTMLElement => {
      if (!el || !(el instanceof HTMLElement)) return false;
      if (el.closest('[hidden], [inert]')) return false;
      const st = getComputedStyle(el);
      if (st.display === 'none' || st.visibility === 'hidden' || Number.parseFloat(st.opacity || '1') <= 0) {
        return false;
      }
      if (el.classList.contains('sr-only')) return false;
      if (st.clip === 'rect(0px, 0px, 0px, 0px)' || st.clipPath.includes('inset(50%)')) return false;
      const r = el.getBoundingClientRect();
      return r.width > 1 && r.height > 1;
    };
    const isAboveFold = (el: HTMLElement): boolean => {
      const r = el.getBoundingClientRect();
      return r.right > 0 && r.left < vw && r.bottom > 0 && r.top < vh;
    };
    const overlaps = (a: DOMRect, b: DOMRect): boolean =>
      Math.min(a.right, b.right) - Math.max(a.left, b.left) > 1 &&
      Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 1;

    const stem = document.querySelector('.es-qc-stem');
    const stemTop = stem && isVisible(stem) ? Math.round(stem.getBoundingClientRect().top * 10) / 10 : null;

    const optionRects = Array.from(document.querySelectorAll('.es-qc-option-trigger'))
      .filter(isVisible)
      .map((el) => el.getBoundingClientRect());

    const actions = Array.from(document.querySelectorAll('.es-pr-actions')).find(isVisible) ?? null;
    const actionsStyle = actions ? getComputedStyle(actions) : null;
    const actionsFloating =
      actionsStyle?.position === 'sticky' || actionsStyle?.position === 'fixed';
    const actionsRect = actions ? actions.getBoundingClientRect() : null;

    const bottomNav = Array.from(document.querySelectorAll('.es-bottom-nav')).find(isVisible) ?? null;
    const bottomNavRect = bottomNav ? bottomNav.getBoundingClientRect() : null;

    const stickyOverlapsOption = Boolean(
      (actionsFloating && actionsRect && optionRects.some((r) => overlaps(actionsRect, r))) ||
        (bottomNavRect && optionRects.some((r) => overlaps(bottomNavRect, r))),
    );

    const interactiveSel =
      'a, button, input:not([type="hidden"]), select, textarea, [role="button"], [role="radio"], [role="checkbox"]';
    const interactiveAboveFold = Array.from(document.querySelectorAll(interactiveSel))
      .filter(isVisible)
      .filter(isAboveFold);
    const mainInteractiveAboveFold = interactiveAboveFold.filter((el) =>
      Boolean(el.closest('#main-content, main')),
    );
    const sidebarInteractiveAboveFold = interactiveAboveFold.filter((el) =>
      Boolean(el.closest('.es-sidebar')),
    );
    const sourceTriggerAboveFold = interactiveAboveFold.filter((el) =>
      el.hasAttribute('data-source-trigger'),
    );
    const accountTriggerAboveFold = interactiveAboveFold.filter(
      (el) => el.getAttribute('data-account-trigger') === 'true',
    );
    const nonSourceInteractiveAboveFold = interactiveAboveFold.filter(
      (el) => !el.hasAttribute('data-source-trigger'),
    );
    const nonSourceNonAccountInteractiveAboveFold = interactiveAboveFold.filter(
      (el) =>
        !el.hasAttribute('data-source-trigger') &&
        el.getAttribute('data-account-trigger') !== 'true',
    );

    const badgesAboveFold = Array.from(document.querySelectorAll('[class], [data-badge-kind]'))
      .filter(isVisible)
      .filter(isAboveFold)
      .filter((el) => {
        if (el.hasAttribute('data-badge-kind')) return true;
        const cls = typeof el.className === 'string' ? el.className : el.getAttribute('class') ?? '';
        return /(?:badge|pill)/i.test(cls);
      });

    return {
      stemTop,
      optionsCount: optionRects.length,
      stickyOverlapsOption,
      interactiveAboveFoldCount: interactiveAboveFold.length,
      nonSourceInteractiveAboveFoldCount: nonSourceInteractiveAboveFold.length,
      nonSourceNonAccountInteractiveAboveFoldCount: nonSourceNonAccountInteractiveAboveFold.length,
      sourceTriggerAboveFoldCount: sourceTriggerAboveFold.length,
      accountTriggerAboveFoldCount: accountTriggerAboveFold.length,
      mainInteractiveAboveFoldCount: mainInteractiveAboveFold.length,
      sidebarInteractiveAboveFoldCount: sidebarInteractiveAboveFold.length,
      badgesAboveFoldCount: badgesAboveFold.length,
    };
  });
}

async function scanRouteForJargon(page: Page, routePath: string): Promise<string[]> {
  const { bodyText, placeholders } = await page.evaluate(() => ({
    bodyText: document.body?.innerText ?? '',
    placeholders: Array.from(
      document.querySelectorAll<HTMLInputElement | HTMLTextAreaElement>(
        'input[placeholder], textarea[placeholder]',
      ),
    )
      .filter((el) => {
        const st = getComputedStyle(el);
        const r = el.getBoundingClientRect();
        return st.display !== 'none' && st.visibility !== 'hidden' && r.width > 0 && r.height > 0;
      })
      .map((el) => el.placeholder),
  }));

  const combined = `${bodyText}\n${placeholders.join('\n')}`;
  const hits: string[] = [];
  for (const rule of FORBIDDEN_JARGON_RULES) {
    const match = rule.re.exec(combined);
    if (match) {
      hits.push(`${routePath}: matched ${rule.key} ("${match[0]}")`);
    }
  }
  if (routePath.startsWith('/subject/it3190') && /it3180-mat-076/i.test(combined)) {
    hits.push(`${routePath}: matched cross-subject reference "it3180-mat-076"`);
  }
  return hits;
}

async function startIt3190MockAttempt(page: Page): Promise<string> {
  await page.goto('/subject/it3190/mock', { waitUntil: 'domcontentloaded' });
  await waitForAppReady(page);
  await page.getByRole('button', { name: /Bắt đầu thi thử/i }).first().click();
  await page.waitForURL(/\/subject\/it3190\/mock\/[^/?#]+/);
  await waitForAppReady(page);
  await expect(page.locator('.es-qc[data-mode="exam"]')).toBeVisible();
  const parsed = new URL(page.url());
  return `${parsed.pathname}${parsed.search}`;
}

test.describe('Exam Studio v1.1 Learning-First UX Redesign Suite', () => {
  test.beforeEach(async ({ page }) => {
    page.on('dialog', (dialog) => {
      void dialog.accept();
    });
    await clearClientStorage(page);
  });

  test('Home hides sidebar, renders 3 aligned subject cards above fold, and launches Practice in 1 click', async ({
    page,
  }, testInfo) => {
    test.skip(
      testInfo.project.name !== 'desktop-chromium',
      'Runs explicit desktop + laptop viewport assertions under desktop-chromium',
    );
    const collector = attachRuntimeIssueCollector(page);
    try {
      for (const vp of [
        { width: 1440, height: 900 },
        { width: 1280, height: 720 },
      ]) {
        await page.setViewportSize(vp);
        await page.goto('/', { waitUntil: 'domcontentloaded' });
        await waitForAppReady(page);
        await assertNoHorizontalOverflow(page, `Home ${vp.width}x${vp.height}`);

        await expect(page.locator('h1').first()).toContainText('Exam Studio');
        await expect(page.locator('.es-sidebar:visible')).toHaveCount(0);

        const cards = page.locator('[data-subject-card]:visible');
        await expect(cards).toHaveCount(3);

        const allAboveFold = await cards.evaluateAll(
          (els, vh) => els.every((el) => el.getBoundingClientRect().bottom <= vh + 1),
          vp.height,
        );
        expect(allAboveFold, `All 3 subject cards should fit above fold at ${vp.width}x${vp.height}`).toBe(
          true,
        );
      }

      // 1-click transition from Home IT3190 card directly to Practice.
      await page
        .locator('[data-subject-card="it3190"]')
        .locator('a, button')
        .filter({ hasText: /Luyện tập ngay/i })
        .first()
        .click();
      await expect(page).toHaveURL(/\/subject\/it3190\/practice/);
      collector.assertClean('Home v1.1 check');
    } finally {
      collector.dispose();
    }
  });

  test('Sidebar shows exactly 6 primary nav links and all fit above 720px on laptop 1280×720', async ({
    page,
  }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop-chromium', 'Desktop sidebar test');
    const collector = attachRuntimeIssueCollector(page);
    try {
      await page.setViewportSize({ width: 1280, height: 720 });
      await page.goto('/subject/it3190/overview', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await assertNoHorizontalOverflow(page, 'Overview 1280x720');

      const navLinks = page.locator('.es-sidebar .es-nav-link:visible');
      await expect(navLinks).toHaveCount(6);

      const bottoms = await navLinks.evaluateAll((els) =>
        els.map((el) => Math.round(el.getBoundingClientRect().bottom * 10) / 10),
      );
      expect(Math.max(...bottoms), `Sidebar nav links overflow 720px: ${bottoms.join(', ')}`).toBeLessThanOrEqual(
        720,
      );
      collector.assertClean('Sidebar 6-link fit');
    } finally {
      collector.dispose();
    }
  });

  test('ThemeToggle switches immediately from system (emulated light) -> dark on click 1 and light on click 2', async ({
    page,
  }) => {
    const collector = attachRuntimeIssueCollector(page);
    try {
      await page.emulateMedia({ colorScheme: 'light' });
      await page.goto('/', { waitUntil: 'domcontentloaded' });
      await page.evaluate(() => {
        localStorage.setItem('exam-studio-theme', 'system');
      });
      await page.reload({ waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);

      const html = page.locator('html');
      await expect(html).toHaveAttribute('data-theme', 'light');

      const toggleBtn = page.locator('button[data-theme-pref]:visible').first();
      await expect(toggleBtn).toBeVisible();

      await toggleBtn.click();
      await expect(html, 'First click from system(light) must immediately activate dark').toHaveAttribute(
        'data-theme',
        'dark',
      );

      await toggleBtn.click();
      await expect(html, 'Second click must immediately switch back to light').toHaveAttribute(
        'data-theme',
        'light',
      );
      collector.assertClean('ThemeToggle 1-click switch');
    } finally {
      collector.dispose();
    }
  });

  test('Practice desktop (1440×900 & 1280×720) fold density, stem position, focus mode, filter drawer & wrong feedback', async ({
    page,
  }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop-chromium', 'Desktop Practice criteria');
    const collector = attachRuntimeIssueCollector(page);
    try {
      for (const vp of [
        { width: 1440, height: 900 },
        { width: 1280, height: 720 },
      ]) {
        await page.setViewportSize(vp);
        await page.goto(BASELINE_PRACTICE_URL, { waitUntil: 'domcontentloaded' });
        await waitForAppReady(page);
        await expect(page.locator('.es-qc-stem')).toBeVisible();
        await assertNoHorizontalOverflow(page, `Practice ${vp.width}x${vp.height}`);
        await assertZeroKatexErrors(page, `Practice ${vp.width}x${vp.height}`);

        const fold = await measurePracticeFold(page);
        expect(fold.stemTop, `stemTop on ${vp.width}x${vp.height}`).not.toBeNull();
        expect(fold.stemTop as number, `stemTop <= 150px on ${vp.width}x${vp.height}`).toBeLessThanOrEqual(
          150,
        );
        expect(fold.optionsCount).toBe(4);
        expect(fold.stickyOverlapsOption, `sticky overlap on ${vp.width}x${vp.height}`).toBe(false);

        if (vp.width === 1440) {
          // AC-11 Option B + v1.2.0 Account trigger: preserve <=22 baseline controls strictly;
          // permit +1 for compact [data-source-trigger] and +1 for sidebar footer [data-account-trigger="true"].
          expect(
            fold.nonSourceNonAccountInteractiveAboveFoldCount,
            `non-source non-account interactive above fold <= 22 (sidebar=${fold.sidebarInteractiveAboveFoldCount}, main=${fold.mainInteractiveAboveFoldCount}, sourceTrigger=${fold.sourceTriggerAboveFoldCount}, accountTrigger=${fold.accountTriggerAboveFoldCount})`,
          ).toBeLessThanOrEqual(22);
          expect(
            fold.accountTriggerAboveFoldCount,
            'exactly 1 visible compact [data-account-trigger="true"] above fold in sidebar footer',
          ).toBe(1);
          expect(
            fold.sourceTriggerAboveFoldCount,
            'at most 1 visible compact [data-source-trigger] above fold when closed',
          ).toBeLessThanOrEqual(1);
          expect(
            fold.interactiveAboveFoldCount,
            `total interactive above fold <= 24 with source + account triggers (sidebar=${fold.sidebarInteractiveAboveFoldCount}, main=${fold.mainInteractiveAboveFoldCount}, sourceTrigger=${fold.sourceTriggerAboveFoldCount}, accountTrigger=${fold.accountTriggerAboveFoldCount})`,
          ).toBeLessThanOrEqual(24);
          expect(
            fold.badgesAboveFoldCount,
            'visible badges/pills above fold <= 4',
          ).toBeLessThanOrEqual(4);
        }
      }

      // Focus Mode hotkey Z hides desktop sidebar cleanly.
      await page.setViewportSize({ width: 1440, height: 900 });
      await page.goto(BASELINE_PRACTICE_URL, { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(page.locator('.es-qc-stem')).toBeVisible();
      await page.keyboard.press('z');
      await expect(page.locator('.es-sidebar:visible')).toHaveCount(0);
      await page.keyboard.press('z');
      await expect(page.locator('.es-sidebar:visible')).toHaveCount(1);

      // Filter drawer opens with search input and releases body scroll lock on close.
      await page.getByRole('button', { name: /^Bộ lọc/i }).first().click();
      await expect(page.locator('.es-pr-search-input').first()).toBeVisible();
      await page.keyboard.press('Escape');
      await assertBodyScrollUnlocked(page, 'closing Practice filter drawer');

      // Single-choice wrong answer feedback & dashed green missed border (opt-b is correct, pick index 0 = A).
      await getOptionButtonByIndex(page, 0).click();
      await page.getByRole('button', { name: /Kiểm tra đáp án/i }).click();
      const verdict = page.locator('.es-qc-verdict').first();
      await expect(verdict).toBeVisible();
      const verdictText = (await verdict.innerText()).trim();
      expect(verdictText).not.toMatch(/Bỏ sót:|Chọn thừa/i);

      const missedBorder = await page
        .locator('.es-qc-option.is-missed')
        .first()
        .evaluate((el) => getComputedStyle(el).borderTopStyle);
      expect(missedBorder).toBe('dashed');

      // Toast triggered by bookmarking must not overlap action bar or options.
      const bookmarkBtn = page
        .locator('.es-qc button, .es-pr-topbar button')
        .filter({ hasText: /Đánh dấu/i })
        .or(page.locator('button[aria-label*="Đánh dấu"]'))
        .first();
      if ((await bookmarkBtn.count()) > 0 && (await bookmarkBtn.isVisible())) {
        await bookmarkBtn.click();
        const toast = page.locator('.es-toast').first();
        await expect(toast).toBeVisible();
        const overlapsUi = await page.evaluate(() => {
          const hit = (a: DOMRect, b: DOMRect) =>
            Math.min(a.right, b.right) - Math.max(a.left, b.left) > 1 &&
            Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 1;
          const toasts = Array.from(document.querySelectorAll<HTMLElement>('.es-toast')).map((e) =>
            e.getBoundingClientRect(),
          );
          const targets = Array.from(
            document.querySelectorAll<HTMLElement>('.es-pr-actions, .es-qc-option-trigger'),
          ).map((e) => e.getBoundingClientRect());
          return toasts.some((t) => targets.some((r) => hit(t, r)));
        });
        expect(overlapsUi, 'Toast must not overlap Practice actions or answer options').toBe(false);
      }

      collector.assertClean('Practice desktop v1.1 checks');
    } finally {
      collector.dispose();
    }
  });

  test('Practice IT3120 UML question renders a 2×2 option grid on desktop', async ({
    page,
  }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop-chromium', 'Desktop UML 2x2 grid check');
    const collector = attachRuntimeIssueCollector(page);
    try {
      await page.setViewportSize({ width: 1440, height: 900 });
      await page.goto(IT3120_UML_PRACTICE_URL, { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(page.locator('.es-qc-option-trigger')).toHaveCount(4);
      await waitForVisibleImages(page);

      const distinctCols = await page
        .locator('.es-qc-option-trigger')
        .evaluateAll((els) => new Set(els.map((e) => Math.round(e.getBoundingClientRect().left / 12))).size);
      expect(distinctCols, 'Image-based UML options should render in 2 columns on desktop').toBe(2);
      collector.assertClean('IT3120 UML option grid');
    } finally {
      collector.dispose();
    }
  });

  test('Flashcards renders a single flip button and keeps the card inside the mobile fold', async ({
    page,
  }) => {
    const collector = attachRuntimeIssueCollector(page);
    try {
      await page.goto('/subject/it3190/flashcards', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(page.getByRole('button', { name: /Lật xem đáp án/i }).first()).toBeVisible();

      const flipCount = await countVisibleMatchingText(
        page,
        'button, [role="button"]',
        /Lật xem đáp án/i,
      );
      expect(flipCount, 'Must render exactly 1 visible "Lật xem đáp án" button').toBe(1);

      for (const vp of [
        { width: 390, height: 844 },
        { width: 375, height: 667 },
      ]) {
        await page.setViewportSize(vp);
        await assertNoHorizontalOverflow(page, `Flashcards ${vp.width}x${vp.height}`);
        const cardPos = await page.evaluate(() => {
          const selectors = [
            '.es-fc-card',
            '.fc-card',
            '.rv-fc-card',
            '.rv-card',
            '.es-flashcard',
            '[data-flashcard-card]',
            '[data-flashcard]',
            'main article',
          ];
          for (const sel of selectors) {
            const el = document.querySelector<HTMLElement>(sel);
            if (!el) continue;
            const r = el.getBoundingClientRect();
            if (r.width >= 240 && r.height >= 120) {
              return { top: r.top, bottom: r.bottom, vh: window.innerHeight };
            }
          }
          const btn = Array.from(document.querySelectorAll<HTMLElement>('button')).find((b) =>
            /Lật xem đáp án/i.test(b.innerText),
          );
          if (!btn) return null;
          const r = btn.getBoundingClientRect();
          return { top: r.top, bottom: r.bottom, vh: window.innerHeight };
        });
        expect(cardPos, `Flashcard visible at ${vp.width}x${vp.height}`).not.toBeNull();
        expect(
          (cardPos as { top: number; vh: number }).top,
          `Flashcard top should sit cleanly in fold at ${vp.width}x${vp.height}`,
        ).toBeLessThan(vp.height * 0.72);
      }

      collector.assertClean('Flashcards v1.1 check');
    } finally {
      collector.dispose();
    }
  });

  test('PDF Material Viewer shows exactly 1 back control, closed info panel, and readable title', async ({
    page,
  }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop-chromium', 'Desktop Material Viewer layout check');
    const collector = attachRuntimeIssueCollector(page);
    try {
      await page.setViewportSize({ width: 1440, height: 900 });
      await page.goto(PDF_VIEWER_URL, { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(page.locator('.es-pdf__title, main h1, h1').first()).toBeVisible();
      await assertNoHorizontalOverflow(page, 'Material Viewer 1440x900');

      const backCount = await countVisibleMatchingText(
        page,
        'a, button, [role="button"]',
        /Quay lại/i,
      );
      expect(backCount, 'Must render exactly 1 visible "Quay lại" control').toBe(1);

      const viewerState = await page.evaluate(() => {
        const isVis = (el: Element | null): el is HTMLElement => {
          if (!el || !(el instanceof HTMLElement)) return false;
          const st = getComputedStyle(el);
          const r = el.getBoundingClientRect();
          return st.display !== 'none' && st.visibility !== 'hidden' && r.width > 0 && r.height > 0;
        };
        const infoToggle = Array.from(document.querySelectorAll('button')).find(
          (b) => isVis(b) && /Thông tin/i.test(b.innerText || b.getAttribute('aria-label') || ''),
        );
        const infoAsideOpen = Array.from(
          document.querySelectorAll(
            'main aside, main [role="complementary"], [class*="info-panel"], [class*="info-drawer"], .es-pdf-info',
          ),
        ).some(isVis);
        const titleEl =
          Array.from(document.querySelectorAll('.es-pdf__title, main h1, h1')).find(isVis) ?? null;
        return {
          infoOpen: infoAsideOpen || infoToggle?.getAttribute('aria-expanded') === 'true',
          titleText: (titleEl?.textContent ?? '').replace(/\s+/g, ' ').trim(),
          titleWidth: titleEl ? Math.round(titleEl.getBoundingClientRect().width) : 0,
        };
      });

      expect(viewerState.infoOpen, 'Info panel must start closed by default').toBe(false);
      expect(viewerState.titleText).not.toMatch(/^IT(\.{2,3}|…)$/i);
      expect(viewerState.titleWidth, 'Viewer title must not be crushed below 72px').toBeGreaterThanOrEqual(
        72,
      );

      collector.assertClean('Material Viewer v1.1 check');
    } finally {
      collector.dispose();
    }
  });

  test('Mock Runner has single "Nộp bài" button, no mobile right-edge overflow, and hides bottom nav', async ({
    page,
  }) => {
    const collector = attachRuntimeIssueCollector(page);
    try {
      await page.setViewportSize({ width: 1440, height: 900 });
      await startIt3190MockAttempt(page);

      const desktopSubmitCount = await countVisibleMatchingText(
        page,
        'button, [role="button"]',
        /Nộp bài/i,
      );
      expect(desktopSubmitCount, 'Desktop Mock Runner must show exactly 1 "Nộp bài" button').toBe(1);
      await expect(page.locator('.es-sidebar:visible')).toHaveCount(0);

      for (const vp of [
        { width: 390, height: 844 },
        { width: 375, height: 667 },
      ]) {
        await page.setViewportSize(vp);
        await assertNoHorizontalOverflow(page, `Mock Runner ${vp.width}x${vp.height}`);
        await expect(
          page.locator('.es-bottom-nav:visible'),
          `.es-bottom-nav must be hidden during active mock at ${vp.width}x${vp.height}`,
        ).toHaveCount(0);

        const mobileSubmitCount = await countVisibleMatchingText(
          page,
          'button, [role="button"]',
          /Nộp bài/i,
        );
        expect(mobileSubmitCount, `Single "Nộp bài" button at ${vp.width}x${vp.height}`).toBe(1);

        const fit = await page.evaluate(() => {
          const btn = Array.from(document.querySelectorAll<HTMLElement>('button')).find((b) => {
            if (b.closest('[role="dialog"]')) return false;
            const r = b.getBoundingClientRect();
            return r.width > 0 && r.height > 0 && /Nộp bài/i.test(b.innerText);
          });
          if (!btn) return null;
          const br = btn.getBoundingClientRect();
          const container = btn.closest<HTMLElement>(
            'header, [class*="topbar"], [class*="toolbar"], [class*="header"], [class*="bar"], section, article',
          );
          const cr = container?.getBoundingClientRect() ?? null;
          return {
            btnRight: Math.round(br.right * 10) / 10,
            cardRight: cr ? Math.round(cr.right * 10) / 10 : null,
            vw: window.innerWidth,
          };
        });
        expect(fit).not.toBeNull();
        expect(fit!.btnRight).toBeLessThanOrEqual(fit!.vw + 1);
        if (fit!.cardRight !== null) {
          expect(fit!.btnRight).toBeLessThanOrEqual(fit!.cardRight + 1);
        }
      }

      collector.assertClean('Mock Runner v1.1 check');
    } finally {
      collector.dispose();
    }
  });

  test('Mobile Practice (390×844 & 375×667) stem top <= 160px and zero sticky overlap', async ({
    page,
  }) => {
    const collector = attachRuntimeIssueCollector(page);
    try {
      for (const vp of [
        { width: 390, height: 844 },
        { width: 375, height: 667 },
      ]) {
        await page.setViewportSize(vp);
        await page.goto(BASELINE_PRACTICE_URL, { waitUntil: 'domcontentloaded' });
        await waitForAppReady(page);
        await expect(page.locator('.es-qc-stem')).toBeVisible();
        await assertNoHorizontalOverflow(page, `Mobile Practice ${vp.width}x${vp.height}`);

        const fold = await measurePracticeFold(page);
        expect(fold.stemTop).not.toBeNull();
        expect(fold.stemTop as number, `stemTop <= 160px on ${vp.width}x${vp.height}`).toBeLessThanOrEqual(
          160,
        );
        expect(fold.stickyOverlapsOption, `sticky overlap on ${vp.width}x${vp.height}`).toBe(false);
      }

      collector.assertClean('Mobile Practice fold check');
    } finally {
      collector.dispose();
    }
  });

  test('Student routes emit zero Dev/QA jargon leaks and Dark Mode tokens are layered cleanly', async ({
    page,
  }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop-chromium', 'Single cross-route text sweep');
    const collector = attachRuntimeIssueCollector(page);
    try {
      await page.setViewportSize({ width: 1440, height: 900 });
      const routesToScan = [
        '/',
        '/subject/it3190/overview',
        '/subject/it3190/roadmap',
        '/subject/it3190/knowledge',
        BASELINE_PRACTICE_URL,
        '/subject/it3190/exams',
        '/subject/it3190/mock',
        '/subject/it3190/mistakes',
        '/subject/it3190/bookmarks',
        '/subject/it3190/cheatsheet',
        '/subject/it3190/flashcards',
        '/subject/it3190/library',
        '/subject/it3190/stats',
        '/settings',
        '/guide',
      ];

      const allHits: string[] = [];
      for (const r of routesToScan) {
        await page.goto(r, { waitUntil: 'domcontentloaded' });
        await waitForAppReady(page);
        await page.locator('h1').first().waitFor({ state: 'attached', timeout: 15_000 });
        await assertNoHorizontalOverflow(page, `Desktop 1440x900 ${r}`);
        allHits.push(...(await scanRouteForJargon(page, r)));
      }
      // Also inspect the Library "PDF cá nhân" tab for jargon and file-input accessibility label.
      await page.goto('/subject/it3190/library', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      const customPdfTab = page.getByRole('tab', { name: /PDF cá nhân/i }).first();
      await expect(customPdfTab).toBeVisible();
      await customPdfTab.click();
      {
        allHits.push(...(await scanRouteForJargon(page, '/subject/it3190/library#custom-pdf')));
        const unlabeledFiles = await page.evaluate(() =>
          Array.from(document.querySelectorAll<HTMLInputElement>('input[type="file"]')).filter(
            (input) => {
              const aria = (input.getAttribute('aria-label') ?? '').trim();
              const labelledBy = (input.getAttribute('aria-labelledby') ?? '').trim();
              const hasFor =
                Boolean(input.id) &&
                Boolean(document.querySelector(`label[for="${CSS.escape(input.id)}"]`));
              return !aria && !labelledBy && !hasFor && !input.closest('label');
            },
          ).length,
        );
        expect(unlabeledFiles, 'Custom PDF file input must have an accessible label').toBe(0);
      }
      expect(allHits, `Dev/QA jargon leaked into student UI:\n${allHits.join('\n')}`).toEqual([]);

      // Verify distinct Dark Mode surface layering tokens.
      await page.goto('/', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await page.locator('button[data-theme-pref]:visible').first().click();
      await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
      const tokens = await page.evaluate(() => {
        const st = getComputedStyle(document.documentElement);
        return {
          canvas: st.getPropertyValue('--bg-canvas').trim().toLowerCase(),
          surface: st.getPropertyValue('--bg-surface').trim().toLowerCase(),
          subtle: st.getPropertyValue('--bg-subtle').trim().toLowerCase(),
        };
      });
      expect(tokens.canvas).not.toBe('');
      expect(tokens.surface).not.toBe('');
      expect(tokens.subtle).not.toBe('');
      expect(tokens.canvas).not.toBe(tokens.surface);
      expect(tokens.surface).not.toBe(tokens.subtle);

      collector.assertClean('Jargon sweep & Dark Mode tokens');
    } finally {
      collector.dispose();
    }
  });
});
