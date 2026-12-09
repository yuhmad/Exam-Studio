import { expect, test } from '@playwright/test';
import {
  assertBodyScrollUnlocked,
  assertNoHorizontalOverflow,
  attachRuntimeIssueCollector,
  clearClientStorage,
  getOptionButtonByIndex,
  loadSubjectQuestions,
  readIndexedDbRecord,
  waitForAppReady,
  type SubjectId,
} from './helpers';

const RESPONSIVE_VIEWPORTS = [
  { name: 'desktop-1440', width: 1440, height: 900, checkTouchTargets: false },
  { name: 'laptop-1280', width: 1280, height: 800, checkTouchTargets: false },
  { name: 'tablet-768', width: 768, height: 1024, checkTouchTargets: true },
  { name: 'mobile-390', width: 390, height: 844, checkTouchTargets: true },
] as const;

test.describe('Anti-Regression Layout, Scroll & State Guards (REG-001..REG-021)', () => {
  test.beforeEach(async ({ page }) => {
    await clearClientStorage(page);
  });

  test('REG-001: No flexbox collapse (height > 20px) & scrollable .scroll-region children have flex-shrink: 0', async ({
    page,
  }, testInfo) => {
    test.skip(
      testInfo.project.name !== 'desktop-chromium',
      'Runs explicit viewport sweep inside desktop-chromium project',
    );
    await page.setViewportSize({ width: 1280, height: 800 });

    const collector = attachRuntimeIssueCollector(page);
    try {
      await page.goto('/subject/it3190/practice', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);

      const report = await page.evaluate(() => {
        const collapsed: string[] = [];
        const shrinkViolations: string[] = [];

        const regions = Array.from(document.querySelectorAll<HTMLElement>('.scroll-region'));
        for (const region of regions) {
          const regionRect = region.getBoundingClientRect();
          if (regionRect.width === 0 || regionRect.height === 0) continue;
          for (const child of Array.from(region.children)) {
            if (!(child instanceof HTMLElement)) continue;
            const style = getComputedStyle(child);
            if (style.display === 'none' || style.visibility === 'hidden') continue;
            if (Number.parseFloat(style.flexShrink) !== 0) {
              shrinkViolations.push(
                `${child.tagName}.${child.className} (flex-shrink=${style.flexShrink})`,
              );
            }
            const rect = child.getBoundingClientRect();
            if (rect.height > 0 && rect.height <= 20 && child.textContent?.trim()) {
              collapsed.push(
                `${child.tagName}.${child.className} (height=${rect.height.toFixed(1)}px)`,
              );
            }
          }
        }

        const qc = document.querySelector<HTMLElement>('.es-qc');
        const qcHeight = qc ? qc.getBoundingClientRect().height : null;

        return {
          regionCount: regions.length,
          collapsed,
          shrinkViolations,
          qcHeight,
        };
      });

      expect(report.shrinkViolations, 'Direct children of .scroll-region must have flex-shrink: 0').toEqual([]);
      expect(report.collapsed, 'No visible content child inside .scroll-region may collapse <= 20px').toEqual([]);
      if (report.qcHeight !== null) {
        expect(report.qcHeight).toBeGreaterThan(120);
      }

      // Verify primary sidebar scroll-region actually scrolls with mouse wheel when overflowed.
      await page.setViewportSize({ width: 1280, height: 520 });
      const sidebarScroll = page.locator('.es-sidebar__nav.scroll-region').first();
      if ((await sidebarScroll.count()) > 0 && (await sidebarScroll.isVisible())) {
        const before = await sidebarScroll.evaluate((el) => ({
          scrollTop: el.scrollTop,
          scrollHeight: el.scrollHeight,
          clientHeight: el.clientHeight,
        }));
        if (before.scrollHeight > before.clientHeight + 8) {
          const box = await sidebarScroll.boundingBox();
          if (box) {
            await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
            await page.mouse.wheel(0, 180);
            await expect
              .poll(() => sidebarScroll.evaluate((el) => el.scrollTop))
              .toBeGreaterThan(before.scrollTop);
          }
        }
      }

      collector.assertClean('REG-001 Flexbox collapse & scroll-region');
    } finally {
      collector.dispose();
    }
  });

  test('REG-002: Decoupled hint & explanation panel collapse vs close, plus per-question state preservation', async ({
    page,
    request,
  }) => {
    const questions = await loadSubjectQuestions(request, 'it3190');
    const qWithHint = questions.find((q) => q.hints.length >= 1 && q.options.length >= 2);
    const otherQ = questions.find((q) => q.id !== qWithHint?.id);
    test.skip(!qWithHint || !otherQ, 'Need >= 2 IT3190 questions (with 1 having hints)');
    if (!qWithHint || !otherQ) return;

    const collector = attachRuntimeIssueCollector(page);
    try {
      await page.goto(`/subject/it3190/practice?q=${encodeURIComponent(qWithHint.id)}`, {
        waitUntil: 'domcontentloaded',
      });
      await waitForAppReady(page);

      // Reveal hint level 1 -> collapse -> expand -> close -> verify reopen button restores level 1.
      await page.getByRole('button', { name: /Gợi ý tiếp theo/i }).click();
      await expect(page.locator('.es-pr-hint-level', { hasText: 'Mức 1' })).toBeVisible();

      await page.getByRole('button', { name: 'Thu gọn gợi ý' }).click();
      await expect(page.locator('.es-pr-hint-level', { hasText: 'Mức 1' })).toBeHidden();

      await page.getByRole('button', { name: 'Mở rộng gợi ý' }).click();
      await expect(page.locator('.es-pr-hint-level', { hasText: 'Mức 1' })).toBeVisible();

      await page.getByRole('button', { name: 'Đóng panel gợi ý' }).click();
      const reopenHintBtn = page.getByRole('button', { name: /Mở lại gợi ý/i });
      await expect(reopenHintBtn).toBeVisible();

      // Check answer -> collapse -> close explanation -> switch Q1 -> Q2 -> Q1 -> verify closed state & reopen survive!
      await getOptionButtonByIndex(page, 0).click();
      await page.getByRole('button', { name: 'Kiểm tra đáp án' }).click();
      await expect(page.locator('.es-qc-expl')).toBeVisible();

      await page.getByRole('button', { name: 'Thu gọn lời giải' }).click();
      await expect(page.locator('.es-qc-expl')).toBeHidden();

      await page.getByRole('button', { name: 'Đóng panel lời giải' }).click();
      const reopenExplBtn = page.getByRole('button', { name: /Mở lại lời giải/i });
      await expect(reopenExplBtn).toBeVisible();

      // Switch to next/prev question and return without full reload.
      const nextBtn = page.getByRole('button', { name: 'Câu tiếp' });
      const prevBtn = page.getByRole('button', { name: 'Câu trước' });
      if (await nextBtn.isEnabled()) {
        await nextBtn.click();
        await expect(page.locator('.es-qc')).not.toHaveAttribute('data-question-id', qWithHint.id);
        await prevBtn.click();
      } else if (await prevBtn.isEnabled()) {
        await prevBtn.click();
        await expect(page.locator('.es-qc')).not.toHaveAttribute('data-question-id', qWithHint.id);
        await nextBtn.click();
      }

      await expect(page.locator(`.es-qc[data-question-id="${qWithHint.id}"]`)).toBeVisible();
      await expect(reopenHintBtn).toBeVisible();
      await expect(reopenExplBtn).toBeVisible();

      // Reopen both panels cleanly.
      await reopenHintBtn.click();
      await expect(page.locator('.es-pr-hint-level', { hasText: 'Mức 1' })).toBeVisible();
      await reopenExplBtn.click();
      await expect(page.locator('.es-qc-expl')).toBeVisible();

      collector.assertClean('REG-002 Decoupled collapsible panels');
    } finally {
      collector.dispose();
    }
  });

  test('REG-004 / REG-005: 0-match filter preserves full stage width & avoids scrollTop jump', async ({
    page,
    request,
  }, testInfo) => {
    test.skip(
      testInfo.project.name !== 'desktop-chromium',
      'Width stability check targets desktop flex container',
    );
    const questions = await loadSubjectQuestions(request, 'it3190');
    test.skip(questions.length === 0, 'IT3190 questions shard empty');

    await page.setViewportSize({ width: 1440, height: 900 });
    const collector = attachRuntimeIssueCollector(page);
    try {
      await page.goto('/subject/it3190/practice', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);

      await expect(page.locator('.es-qc-stem')).toBeVisible();
      const stage = page.locator('.es-pr-stage');
      await expect(stage).toBeVisible();
      const widthBefore = await stage.evaluate((el) => el.getBoundingClientRect().width);
      expect(widthBefore).toBeGreaterThan(500);

      // Filter to 0 matches via search input inside the FilterDrawer.
      await page.getByRole('button', { name: /^Bộ lọc/i }).click();
      const searchInput = page.locator('.es-pr-search-input');
      await expect(searchInput).toBeVisible();
      await searchInput.fill('zz-khong-ton-tai-reg004-005');
      await page.keyboard.press('Escape');
      await expect(
        page.getByText(/Không có câu hỏi nào khớp bộ lọc/i),
      ).toBeVisible();

      const widthEmpty = await stage.evaluate((el) => el.getBoundingClientRect().width);
      // Allow up to 16px only if an OS classic scrollbar appears/disappears.
      expect(Math.abs(widthEmpty - widthBefore)).toBeLessThanOrEqual(16);

      // Clear filters via 1-click button -> width restored cleanly, no scroll jump to weird position.
      await page.getByRole('button', { name: /Xóa toàn bộ bộ lọc/i }).first().click();
      await expect(page.locator('.es-qc')).toBeVisible();

      const widthAfter = await stage.evaluate((el) => el.getBoundingClientRect().width);
      expect(Math.abs(widthAfter - widthBefore)).toBeLessThanOrEqual(2);

      // Check `overflow-anchor: none` is applied to filter & stage containers.
      const anchorStyle = await page
        .locator('.es-pr-page')
        .evaluate((el) => getComputedStyle(el).overflowAnchor);
      expect(anchorStyle).toBe('none');

      // Check filter button click inside FilterDrawer at scrollTop=0 does not jump downward unexpectedly.
      await page.evaluate(() => window.scrollTo(0, 0));
      const scrollBefore = await page.evaluate(() => window.scrollY);
      await page.getByRole('button', { name: /^Bộ lọc/i }).click();
      await page.getByRole('button', { name: /Đề thi thật/i }).click();
      await page.keyboard.press('Escape');
      const scrollAfter = await page.evaluate(() => window.scrollY);
      expect(Math.abs(scrollAfter - scrollBefore)).toBeLessThanOrEqual(2);

      collector.assertClean('REG-004/005 Filter stability');
    } finally {
      collector.dispose();
    }
  });

  test('REG-006: Modals, jump drawer, and mobile navigation drawer restore body scroll on close', async ({
    page,
    request,
  }) => {
    const questions = await loadSubjectQuestions(request, 'it3190');
    test.skip(questions.length === 0, 'IT3190 questions shard empty');

    const collector = attachRuntimeIssueCollector(page);
    try {
      await page.goto('/subject/it3190/practice', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);

      // 1. IssueReportModal open via overflow menu -> lock active -> Escape close -> lock cleared.
      await page.getByRole('button', { name: 'Công cụ khác' }).click();
      await page.getByRole('menuitem', { name: /Báo lỗi/i }).click();
      const reportDialog = page.getByRole('dialog', { name: /Báo lỗi câu hỏi/i });
      await expect(reportDialog).toBeVisible();
      await page.keyboard.press('Escape');
      await expect(reportDialog).toBeHidden();
      await assertBodyScrollUnlocked(page, 'IssueReportModal close');

      // 2. QuestionJumpDrawer open via overflow menu -> Escape close -> lock cleared.
      await page.getByRole('button', { name: 'Công cụ khác' }).click();
      await page.getByRole('menuitem', { name: /Bảng câu hỏi/i }).click();
      const jumpDrawer = page.getByRole('dialog', { name: /Bảng câu hỏi/i });
      await expect(jumpDrawer).toBeVisible();
      await page.keyboard.press('Escape');
      await expect(jumpDrawer).toBeHidden();
      await assertBodyScrollUnlocked(page, 'QuestionJumpDrawer close');

      // 3. Mobile navigation drawer at 390×844 -> open -> close -> lock cleared.
      await page.setViewportSize({ width: 390, height: 844 });
      const menuBtn = page.getByRole('button', { name: 'Mở menu điều hướng' });
      await expect(menuBtn).toBeVisible();
      await menuBtn.click();
      const mobileDrawer = page.getByRole('dialog', { name: /Menu điều hướng Exam Studio/i });
      await expect(mobileDrawer).toBeVisible();
      await mobileDrawer.getByRole('button', { name: 'Đóng menu điều hướng' }).click();
      await expect(mobileDrawer).toBeHidden();
      await assertBodyScrollUnlocked(page, 'Mobile nav drawer close');

      collector.assertClean('REG-006 Body scroll lock restoration');
    } finally {
      collector.dispose();
    }
  });

  test('REG-007: Short viewport (1280×600 <= 620px) unsticks practice action bar & mock toolbar', async ({
    page,
    request,
  }, testInfo) => {
    test.skip(
      testInfo.project.name !== 'desktop-chromium',
      'Explicit short-viewport desktop check',
    );
    const questions = await loadSubjectQuestions(request, 'it3190');
    test.skip(questions.length === 0, 'IT3190 questions shard empty');

    await page.setViewportSize({ width: 1280, height: 600 });
    const collector = attachRuntimeIssueCollector(page);
    try {
      await page.goto('/subject/it3190/practice', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);

      const actionPosition = await page
        .locator('.es-pr-actions')
        .evaluate((el) => getComputedStyle(el).position);
      expect(actionPosition).toBe('static');

      await assertNoHorizontalOverflow(page, 'practice 1280×600');
      collector.assertClean('REG-007 Short viewport unstick');
    } finally {
      collector.dispose();
    }
  });

  test('REG-008: Editing selected option after checking clears stale verdict and shows previous-check note', async ({
    page,
    request,
  }) => {
    const questions = await loadSubjectQuestions(request, 'it3190');
    const q = questions.find(
      (item) => item.questionType === 'single_choice' && item.options.length >= 2,
    );
    test.skip(!q, 'No single_choice question with >= 2 options in IT3190');
    if (!q) return;

    const collector = attachRuntimeIssueCollector(page);
    try {
      await page.goto(`/subject/it3190/practice?q=${encodeURIComponent(q.id)}`, {
        waitUntil: 'domcontentloaded',
      });
      await waitForAppReady(page);

      await getOptionButtonByIndex(page, 0).click();
      await page.getByRole('button', { name: 'Kiểm tra đáp án' }).click();
      await expect(page.locator('.es-qc-verdict')).toBeVisible();

      // Change selection to option 1 -> stale verdict MUST vanish immediately, previousCheck notice appears.
      const opt1Id = q.options[1]?.id ?? '';
      await getOptionButtonByIndex(page, 1).click();
      await expect(page.locator('.es-qc-verdict')).toHaveCount(0);
      await expect(page.locator('.es-qc-notice--info')).toContainText(/lần kiểm tra trước/i);

      // Confirm IndexedDB draft write committed before reloading.
      await expect
        .poll(async () => {
          const draft = await readIndexedDbRecord<{
            selectedOptionIds?: string[];
            lastVerdict?: string;
          }>(page, 'questionDrafts', `it3190:${q.id}`);
          return {
            selected: draft?.selectedOptionIds ?? [],
            hasVerdict: Boolean(draft?.lastVerdict),
          };
        })
        .toEqual({ selected: [opt1Id], hasVerdict: false });

      // Reload confirms cleared verdict & preserved previousCheck survive persistence.
      await page.reload({ waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(getOptionButtonByIndex(page, 1)).toHaveAttribute('aria-checked', 'true');
      await expect(page.locator('.es-qc-verdict')).toHaveCount(0);
      await expect(page.locator('.es-qc-notice--info')).toContainText(/lần kiểm tra trước/i);

      collector.assertClean('REG-008 Stale verdict clearing');
    } finally {
      collector.dispose();
    }
  });

  test('REG-009 / REG-010: Active timed mock exam triggers navigation-lock ConfirmModal on subject switch', async ({
    page,
    request,
  }, testInfo) => {
    test.skip(
      testInfo.project.name !== 'desktop-chromium',
      'Checks desktop sidebar Subject Switcher lock cleanly',
    );
    const questions = await loadSubjectQuestions(request, 'it3190');
    test.skip(questions.length < 2, 'IT3190 needs >= 2 questions');

    await page.setViewportSize({ width: 1440, height: 900 });
    const collector = attachRuntimeIssueCollector(page);
    try {
      await page.goto('/subject/it3190/mock', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);

      const startBtn = page.getByRole('button', { name: /Bắt đầu thi/i }).first();
      await expect(startBtn).toBeEnabled();
      await startBtn.click();
      await expect(page).toHaveURL(/\/subject\/it3190\/mock\/.+/);
      await waitForAppReady(page);
      const activeAttemptUrl = page.url();

      // Open Subject Switcher dropdown inside `.es-exam-bar` and click IT3180 -> must open nav-lock ConfirmModal!
      const switcher = page.locator('.es-exam-bar').getByRole('group', { name: 'Chuyển học phần' });
      await expect(switcher).toBeVisible();
      await switcher.getByRole('button').first().click();
      await switcher.getByRole('menuitem', { name: /IT3180/i }).click();

      const lockModal = page.getByRole('dialog');
      await expect(lockModal).toBeVisible();
      await expect(lockModal).toContainText(/Rời khỏi phiên thi thử đang tính giờ/i);

      // Cancel -> stay inside active exam attempt!
      await lockModal.getByRole('button', { name: 'Tiếp tục làm bài' }).click();
      await expect(lockModal).toBeHidden();
      await expect(page).toHaveURL(activeAttemptUrl);
      await assertBodyScrollUnlocked(page, 'Exam nav-lock cancel');

      // Trigger again & confirm leaving -> navigates cleanly to IT3180.
      await switcher.getByRole('button').first().click();
      await switcher.getByRole('menuitem', { name: /IT3180/i }).click();
      await expect(lockModal).toBeVisible();
      await lockModal.getByRole('button', { name: 'Vẫn rời khỏi bài thi' }).click();
      await expect(lockModal).toBeHidden();
      await expect(page).toHaveURL(/\/subject\/it3180/);
      await assertBodyScrollUnlocked(page, 'Exam nav-lock confirm');

      collector.assertClean('REG-009/010 Active mock exam navigation lock');
    } finally {
      collector.dispose();
    }
  });

  test('REG-021: Cheat Sheet @media print hides .no-print chrome and unlocks overflow', async ({
    page,
  }, testInfo) => {
    test.skip(
      testInfo.project.name !== 'desktop-chromium',
      'Print emulation check runs once on desktop project',
    );
    await page.setViewportSize({ width: 1280, height: 900 });
    const collector = attachRuntimeIssueCollector(page);
    try {
      await page.goto('/subject/it3190/cheatsheet', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);

      await page.emulateMedia({ media: 'print' });
      const sidebarDisplay = await page
        .locator('.es-sidebar.no-print')
        .evaluate((el) => getComputedStyle(el).display);
      expect(sidebarDisplay).toBe('none');

      const bodyOverflow = await page.evaluate(() => getComputedStyle(document.body).overflow);
      expect(bodyOverflow).not.toBe('hidden');

      await page.emulateMedia({ media: 'screen' });
      collector.assertClean('REG-021 Print CSS');
    } finally {
      collector.dispose();
    }
  });

  test('Responsive matrix (1440×900, 1280×800, 768×1024, 390×844): zero horizontal overflow & touch targets >= 40px', async ({
    page,
  }, testInfo) => {
    test.skip(
      testInfo.project.name !== 'desktop-chromium',
      'Covers all 4 viewport breakpoints inside one deterministic sweep',
    );

    const routesToCheck: readonly { path: string; label: string }[] = [
      { path: '/', label: 'Hub' },
      { path: '/settings', label: 'Settings' },
      { path: '/subject/it3190', label: 'IT3190 Overview' },
      { path: '/subject/it3190/practice', label: 'IT3190 Practice' },
      { path: '/subject/it3180/exams', label: 'IT3180 Exams' },
      { path: '/subject/it3120/knowledge', label: 'IT3120 Knowledge' },
      { path: '/subject/it3190/library', label: 'IT3190 Library' },
      { path: '/subject/it3190/mistakes', label: 'IT3190 Mistakes' },
    ];

    const collector = attachRuntimeIssueCollector(page);
    try {
      for (const vp of RESPONSIVE_VIEWPORTS) {
        await page.setViewportSize({ width: vp.width, height: vp.height });

        for (const item of routesToCheck) {
          await page.goto(item.path, { waitUntil: 'domcontentloaded' });
          await waitForAppReady(page);
          await assertNoHorizontalOverflow(page, `${item.label} @ ${vp.name}`);

          // Verify interactive primary practice controls meet >= 40px touch target height on tablet/mobile.
          if (vp.checkTouchTargets && item.path === '/subject/it3190/practice') {
            const undersized = await page.evaluate(() => {
              const bad: string[] = [];
              const buttons = Array.from(
                document.querySelectorAll<HTMLElement>('.es-pr-actions .es-pr-btn, .es-pr-quick-row .es-pr-pill'),
              );
              for (const btn of buttons) {
                const rect = btn.getBoundingClientRect();
                if (rect.width === 0 || rect.height === 0) continue;
                if (rect.height < 39.5) {
                  bad.push(`${btn.textContent?.trim() ?? 'btn'} (${rect.height.toFixed(1)}px)`);
                }
              }
              return bad;
            });
            expect(
              undersized,
              `Touch targets < 40px on ${item.label} @ ${vp.name}`,
            ).toEqual([]);
          }
        }
      }

      // Bonus check: verify each subject's `data-subject` attribute reflects route accurately.
      for (const sid of ['it3190', 'it3180', 'it3120'] as readonly SubjectId[]) {
        await page.setViewportSize({ width: 1280, height: 800 });
        await page.goto(`/subject/${sid}/stats`, { waitUntil: 'domcontentloaded' });
        await waitForAppReady(page);
        await expect(page.locator('.es-shell')).toHaveAttribute('data-subject', sid);
        await assertNoHorizontalOverflow(page, `${sid} Stats @ 1280×800`);
      }

      collector.assertClean('Responsive 4-viewport matrix');
    } finally {
      collector.dispose();
    }
  });
});
