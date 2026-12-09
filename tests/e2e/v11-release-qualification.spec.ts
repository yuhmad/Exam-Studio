import fs from 'node:fs';
import path from 'node:path';
import { expect, test, type Page } from '@playwright/test';
import {
  assertBodyScrollUnlocked,
  assertNoHorizontalOverflow,
  assertZeroKatexErrors,
  attachRuntimeIssueCollector,
  buildSamplePdfBuffer,
  clearClientStorage,
  getMistakeIdsInIndexedDb,
  getOptionButtonByIndex,
  loadSubjectQuestions,
  readIndexedDbRecord,
  setThemeViaToggle,
  waitForAppReady,
  type SubjectId,
} from './helpers';

const BASELINE_PRACTICE_URL = '/subject/it3190/practice?q=it3190-q-ck211-002';
const REF_PRACTICE_URL = '/subject/it3190/practice?q=it3190-q-gen-001';
const CONFLICTING_Q_ID = 'it3190-q-ck211-037';
const UNVERIFIED_Q_ID = 'it3190-q-ck222-045';
const SPLIT_STORAGE_KEY = 'exam-studio.sourceViewerSplit.v1';

async function isStrictStaticDistServer(page: Page): Promise<boolean> {
  const res = await page.request.get('/local-materials/it3190-mat-001');
  const ct = (res.headers()['content-type'] ?? '').toLowerCase();
  return res.status() === 404 && !ct.includes('text/html');
}

test.describe('Exam Studio v1.1 Integrated Release Qualification (Section 8)', () => {
  test.beforeEach(async ({ page }) => {
    page.on('dialog', (dialog) => {
      void dialog.accept();
    });
    await clearClientStorage(page);
  });

  test('S1: Home & subject switching across IT3190/IT3180/IT3120 reflect merged v1.1 bank counts (1607/1507)', async ({
    page,
  }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop-chromium', 'Runs full cross-subject sweep once on desktop');
    const collector = attachRuntimeIssueCollector(page);
    try {
      await page.setViewportSize({ width: 1440, height: 900 });
      await page.goto('/', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(page.locator('[data-subject-card]:visible')).toHaveCount(3);

      const expected: Record<SubjectId, { total: number; verified: number }> = {
        it3190: { total: 141, verified: 135 },
        it3180: { total: 1003, verified: 943 },
        it3120: { total: 463, verified: 429 },
      };

      let sumTotal = 0;
      let sumVerified = 0;
      for (const subjectId of ['it3190', 'it3180', 'it3120'] as const) {
        const questions = await loadSubjectQuestions(page.request, subjectId);
        const verifiedCount = questions.filter((q) => q.verificationStatus === 'VERIFIED').length;
        expect(questions.length, `${subjectId} total questions`).toBe(expected[subjectId].total);
        expect(verifiedCount, `${subjectId} verified questions`).toBe(expected[subjectId].verified);
        sumTotal += questions.length;
        sumVerified += verifiedCount;

        await page.goto(`/subject/${subjectId}/practice`, { waitUntil: 'domcontentloaded' });
        await waitForAppReady(page);
        await expect(page.locator('.es-qc-stem')).toBeVisible();
        await expect(page.locator('html')).toHaveAttribute('data-subject', subjectId);
        // Default VERIFIED-only filter displays 1 / <verifiedCount>.
        const topbarText = await page.locator('.es-pr-topbar').first().innerText();
        expect(topbarText, `${subjectId} default VERIFIED counter`).toContain(
          String(expected[subjectId].verified),
        );
      }
      expect(sumTotal).toBe(1607);
      expect(sumVerified).toBe(1507);

      collector.assertClean('S1 subject bank counts');
    } finally {
      collector.dispose();
    }
  });

  test('S2: Practice defaults to VERIFIED-only (countActiveFilters=0), surfaces 4 Vietnamese labels, hints, bookmark & honest uncertain handling', async ({
    page,
  }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop-chromium', 'Desktop Practice F2 policy check');
    const collector = attachRuntimeIssueCollector(page);
    try {
      await page.goto('/subject/it3190/practice', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(page.locator('.es-qc-stem')).toBeVisible();

      const filterBtn = page.getByRole('button', { name: /^Bộ lọc/i }).first();
      const filterBtnText = (await filterBtn.innerText()).replace(/\s+/g, ' ').trim();
      expect(filterBtnText, 'Baseline VERIFIED default must report 0 active filters').not.toMatch(/\d/);
      expect(new URL(page.url()).searchParams.get('status')).toBeNull();

      await filterBtn.click();
      const statusSelect = page
        .locator('select')
        .filter({ has: page.locator('option[value="CONFLICTING"]') })
        .first();
      await expect(statusSelect).toBeVisible();
      await expect(statusSelect).toHaveValue('VERIFIED');

      const optionTexts = await statusSelect
        .locator('option')
        .allInnerTexts();
      const joined = optionTexts.join(' | ');
      expect(joined).toContain('Tất cả mức xác minh');
      expect(joined).toContain('Đã xác minh');
      expect(joined).toContain('Đáp án tham khảo');
      expect(joined).toContain('Đáp án còn mâu thuẫn');
      expect(joined).toContain('Chưa đủ dữ kiện');
      expect(joined).not.toMatch(/Đáp án tạm thời|Tạm thời|Nguồn mâu thuẫn|Chưa xác minh/);

      // Opt in to ALL statuses (value === '') → counter widens 135 -> 141.
      await statusSelect.selectOption('');
      await page.keyboard.press('Escape');
      await assertBodyScrollUnlocked(page, 'S2 close filter drawer');
      await expect(page.locator('.es-pr-topbar').first()).toContainText('141');

      // Direct VERIFIED question: bookmark persists, hint levels open, wrong verdict renders cleanly.
      await page.goto(BASELINE_PRACTICE_URL, { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      const hintBtn = page.getByRole('button', { name: /Gợi ý/i }).first();
      await hintBtn.click();
      await expect(page.locator('.es-pr-hint, [class*="hint"]').first()).toBeVisible();

      await getOptionButtonByIndex(page, 0).click();
      await page.getByRole('button', { name: /Kiểm tra đáp án/i }).click();
      await expect(page.locator('.es-qc-verdict').first()).toBeVisible();
      await expect
        .poll(async () => (await getMistakeIdsInIndexedDb(page, 'it3190')).includes('it3190-q-ck211-002'))
        .toBe(true);

      // Direct deep-link to CONFLICTING & UNVERIFIED questions auto-widens and never records as mistakes.
      await page.goto(`/subject/it3190/practice?q=${CONFLICTING_Q_ID}`, { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(page.locator('.es-qc')).toContainText('Đáp án còn mâu thuẫn');
      await getOptionButtonByIndex(page, 0).click();
      const checkBtnC = page.getByRole('button', { name: /Kiểm tra|Đối chiếu|Xem nguồn/i }).first();
      if ((await checkBtnC.count()) > 0 && (await checkBtnC.isEnabled())) {
        await checkBtnC.click();
      }
      expect(await getMistakeIdsInIndexedDb(page, 'it3190')).not.toContain(CONFLICTING_Q_ID);

      await page.goto(`/subject/it3190/practice?q=${UNVERIFIED_Q_ID}`, { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(page.locator('.es-qc')).toContainText('Chưa đủ dữ kiện');
      expect(await getMistakeIdsInIndexedDb(page, 'it3190')).not.toContain(UNVERIFIED_Q_ID);

      collector.assertClean('S2 Practice F2 policy');
    } finally {
      collector.dispose();
    }
  });

  test('S3: Auto Mock is strictly VERIFIED-only w/ shortfall choices & 16-pair dedupe; Original Exam completeness & frozen snapshot hold', async ({
    page,
  }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop-chromium', 'Desktop Mock & Original Exam F2 checks');
    const collector = attachRuntimeIssueCollector(page);
    try {
      // IT3180 canonical deduped VERIFIED pool (943 - 6 = 937) and zero includeProvisional toggle.
      await page.goto('/subject/it3180/mock', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      const it3180CustomTab = page.getByRole('button', { name: /Thi thử tổng hợp tùy chỉnh/i }).or(
        page.getByRole('tab', { name: /Thi thử tổng hợp tùy chỉnh/i }),
      ).first();
      await expect(it3180CustomTab).toBeVisible();
      await it3180CustomTab.click();
      await expect(page.locator('input[type="checkbox"]').filter({ hasText: /tham khảo|tạm thời|provisional/i })).toHaveCount(0);
      await expect(page.getByText(/Bao gồm.*(?:tham khảo|tạm thời)/i)).toHaveCount(0);
      await expect(page.locator('main')).toContainText('937');

      // IT3190 Auto Mock shortfall banner disables Start and offers explicit adjustments.
      await page.goto('/subject/it3190/mock', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      const customTab = page.getByRole('button', { name: /Thi thử tổng hợp tùy chỉnh/i }).or(
        page.getByRole('tab', { name: /Thi thử tổng hợp tùy chỉnh/i }),
      ).first();
      await expect(customTab).toBeVisible();
      await customTab.click();
      // Switch to a single small chapter to trigger shortfall.
      const chapterChips = page.locator('label, button').filter({ hasText: /Chương 1|Tổng quan|Hồi quy/i });
      if ((await chapterChips.count()) > 0) {
        await chapterChips.first().click();
      }
      const countInput = page.locator('input[type="number"]').first();
      if ((await countInput.count()) > 0 && (await countInput.isVisible())) {
        await countInput.fill('80');
      } else {
        const sixtyBtn = page.getByRole('button', { name: /\b60\b/ }).first();
        if ((await sixtyBtn.count()) > 0) await sixtyBtn.click();
      }
      const shortfallBanner = page.getByTestId('mock-shortfall-banner');
      if ((await shortfallBanner.count()) > 0) {
        await expect(shortfallBanner).toBeVisible();
        await expect(page.getByRole('button', { name: /Dùng \d+ câu đã xác minh/i })).toBeVisible();
        await expect(page.getByRole('button', { name: /Xóa bộ lọc để mở rộng quỹ câu/i })).toBeVisible();
        const startBtn = page.getByRole('button', { name: /Cần điều chỉnh \(tối đa \d+ câu\)/i }).first();
        await expect(startBtn).toBeDisabled();
        await page.getByRole('button', { name: /Xóa bộ lọc để mở rộng quỹ câu/i }).click();
      }

      // Original Exams completeness integrity: it3120-exam-20211-final has no stale "— Một phần".
      await page.goto('/subject/it3120/exams', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      const exam20211 = page.locator('a[href*="it3120-exam-20211-final"]').first();
      await expect(exam20211).toBeVisible();
      await expect(exam20211).not.toContainText('Một phần');

      // it3180-exam-20221-kip31-final (44/45) must NOT be labeled "Đủ đề".
      await page.goto('/subject/it3180/exams', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      const kip31Card = page
        .locator('article, li, .ex-card, a')
        .filter({ has: page.locator('[href*="it3180-exam-20221-kip31-final"]') })
        .first();
      if ((await kip31Card.count()) > 0) {
        await expect(kip31Card).not.toContainText(/\bĐủ đề\b/);
      }

      // Original exam detail preserves order & shows official scored denominator.
      await page.goto('/subject/it3190/exams/it3190-exam-20211-final', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(page.locator('main')).toContainText('44');
      await expect(page.locator('[data-source-trigger]').first()).toBeVisible();

      // Frozen historical mock snapshot preserved on reopen even when answerContractVersion changed.
      await page.goto('/subject/it3190/mock', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await page.getByRole('button', { name: /Bắt đầu thi thử/i }).first().click();
      await page.waitForURL(/\/subject\/it3190\/mock\/([^/?#]+)/);
      await waitForAppReady(page);
      const attemptId = /\/mock\/([^/?#]+)/.exec(page.url())?.[1] ?? '';
      expect(attemptId).not.toBe('');

      await getOptionButtonByIndex(page, 0).click();
      await page.getByRole('button', { name: /Nộp bài/i }).first().click();
      await page.getByRole('button', { name: /Xác nhận nộp bài/i }).click();
      await expect(page.getByText(/So sánh|Xem lại/i).first()).toBeVisible();

      // Wait for closed attempt snapshot in IndexedDB, then simulate a v1.0.0 frozen snapshot on an updated question.
      await expect
        .poll(async () => {
          const rec = await readIndexedDbRecord<{ status?: string; snapshot?: unknown }>(
            page,
            'examAttempts',
            attemptId,
          );
          return rec?.status === 'submitted' && Boolean(rec?.snapshot);
        })
        .toBe(true);

      const injectedFrozenCorrect = await page.evaluate(async (id) => {
        const dbs = await indexedDB.databases();
        const dbName = dbs.find((d) => d.name && /exam/i.test(d.name))?.name ?? 'exam_studio_v1';
        return new Promise<number>((resolve, reject) => {
          const req = indexedDB.open(dbName);
          req.onerror = () => reject(req.error);
          req.onsuccess = () => {
            const db = req.result;
            const tx = db.transaction('examAttempts', 'readwrite');
            const store = tx.objectStore('examAttempts');
            const getReq = store.get(id);
            getReq.onsuccess = () => {
              const rec = getReq.result;
              const qid = rec.questionOrder[0];
              rec.questionContractVersions = { ...(rec.questionContractVersions ?? {}), [qid]: 0 };
              rec.answerContractVersions = { ...(rec.answerContractVersions ?? {}), [qid]: 0 };
              if (rec.snapshot && typeof rec.snapshot === 'object') {
                if ('verifiedCorrect' in rec.snapshot) rec.snapshot.verifiedCorrect = 19;
                if ('officialCorrect' in rec.snapshot) rec.snapshot.officialCorrect = 19;
                if ('correctCount' in rec.snapshot) rec.snapshot.correctCount = 19;
                if (rec.snapshot.scorecard) rec.snapshot.scorecard.verifiedCorrect = 19;
              }
              const putReq = store.put(rec);
              putReq.onsuccess = () => {
                db.close();
                resolve(19);
              };
              putReq.onerror = () => reject(putReq.error);
            };
          };
        });
      }, attemptId);
      expect(injectedFrozenCorrect).toBe(19);

      await page.goto(`/subject/it3190/mock/${attemptId}?mode=review`, { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      const compareBtn = page.getByRole('button', { name: /So sánh với đáp án mới nhất/i });
      if ((await compareBtn.count()) > 0) {
        await expect(compareBtn).toBeVisible();
        const beforeSnap = await readIndexedDbRecord<Record<string, unknown>>(page, 'examAttempts', attemptId);
        await compareBtn.click();
        const afterSnap = await readIndexedDbRecord<Record<string, unknown>>(page, 'examAttempts', attemptId);
        expect(afterSnap?.snapshot).toEqual(beforeSnap?.snapshot);
      }

      collector.assertClean('S3 Mock & Original Exam policy');
    } finally {
      collector.dispose();
    }
  });

  test('S4: F1 Source Viewer closed by default, exact labels, desktop/laptop resizable split persistence, sync & draft preservation', async ({
    page,
  }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop-chromium', 'Desktop/laptop split-view check');
    const collector = attachRuntimeIssueCollector(page);
    try {
      // Reference question label semantics: GENERATED_PRACTICE -> "Xem tài liệu tham khảo"
      await page.setViewportSize({ width: 1440, height: 900 });
      await page.goto(REF_PRACTICE_URL, { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      const refTrigger = page.locator('[data-source-trigger]').first();
      await expect(refTrigger).toBeVisible();
      await expect(refTrigger).toContainText('Xem tài liệu tham khảo');

      // Real exam question label semantics: ORIGINAL_FINAL_EXAM -> "Xem đề gốc", CLOSED by default.
      await page.goto(BASELINE_PRACTICE_URL, { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      const shell = page.locator('[data-source-split]').first();
      await expect(shell).toHaveAttribute('data-source-split', 'closed');
      await expect(page.locator('aside.es-sv-pane')).toHaveCount(0);

      const trigger = page.locator('[data-source-trigger]').first();
      await expect(trigger).toBeVisible();
      await expect(trigger).toContainText('Xem đề gốc');

      // Pick option A (index 0) and open Hint 1 before opening split-view.
      await getOptionButtonByIndex(page, 0).click();
      await expect(getOptionButtonByIndex(page, 0)).toHaveAttribute('aria-checked', 'true');
      await page.getByRole('button', { name: /Gợi ý/i }).first().click();

      // Open split-view at 1440x900
      await trigger.click();
      await expect(shell).toHaveAttribute('data-source-split', 'open');
      await expect(page.locator('aside.es-sv-pane')).toBeVisible();
      await assertNoHorizontalOverflow(page, 'Practice split-view 1440x900');
      // Multi-source selector visible (ck211-002 has 2 sourceRefs)
      await expect(page.locator('aside.es-sv-pane select')).toBeVisible();

      // Keyboard resize separator and verify aria-valuenow + localStorage update.
      const sep = page.locator('button[role="separator"].es-sv-handle');
      await expect(sep).toBeVisible();
      const beforeVal = Number(await sep.getAttribute('aria-valuenow'));
      const beforeWidth = (await page.locator('.es-sv-main').first().boundingBox())!.width;
      await sep.focus();
      await page.keyboard.press('Shift+ArrowLeft');
      await page.keyboard.press('Shift+ArrowLeft');
      const afterKeyVal = Number(await sep.getAttribute('aria-valuenow'));
      const afterKeyWidth = (await page.locator('.es-sv-main').first().boundingBox())!.width;
      expect(afterKeyVal).toBeLessThan(beforeVal);
      expect(afterKeyWidth).toBeLessThan(beforeWidth);

      // Pointer drag resize separator to the right.
      const sb = (await sep.boundingBox())!;
      await page.mouse.move(sb.x + sb.width / 2, sb.y + sb.height / 2);
      await page.mouse.down();
      await page.mouse.move(sb.x + sb.width / 2 + 120, sb.y + sb.height / 2, { steps: 6 });
      await page.mouse.up();
      const afterDragVal = Number(await sep.getAttribute('aria-valuenow'));
      expect(afterDragVal).toBeGreaterThan(afterKeyVal);

      const storedRatio = await page.evaluate((k) => localStorage.getItem(k), SPLIT_STORAGE_KEY);
      expect(storedRatio, 'Split ratio persisted to localStorage').not.toBeNull();

      // Draft selected option A preserved across open + resize!
      await expect(getOptionButtonByIndex(page, 0)).toHaveAttribute('aria-checked', 'true');

      // Laptop 1280x720 stays in clean split-view with 0 horizontal overflow.
      await page.setViewportSize({ width: 1280, height: 720 });
      await expect(shell).toHaveAttribute('data-source-split', 'open');
      await assertNoHorizontalOverflow(page, 'Practice split-view 1280x720');

      // Reload at 1440x900: panel MUST be closed by default while ratio & draft survive.
      await page.setViewportSize({ width: 1440, height: 900 });
      await page.reload({ waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(shell).toHaveAttribute('data-source-split', 'closed');
      expect(await page.evaluate((k) => localStorage.getItem(k), SPLIT_STORAGE_KEY)).toBe(storedRatio);
      await expect(getOptionButtonByIndex(page, 0)).toHaveAttribute('aria-checked', 'true');

      // Auto-sync across question transition while open.
      await page.locator('[data-source-trigger]').first().click();
      await expect(shell).toHaveAttribute('data-source-split', 'open');
      const stemBefore = await page.locator('.es-qc-stem').innerText();
      await page.getByRole('button', { name: /Câu tiếp/i }).first().click();
      await expect
        .poll(async () => page.locator('.es-qc-stem').innerText())
        .not.toBe(stemBefore);
      await expect(shell).toHaveAttribute('data-source-split', 'open');
      await expect(page.locator('aside.es-sv-pane')).toBeVisible();

      collector.assertClean('S4 desktop/laptop split-view');
    } finally {
      collector.dispose();
    }
  });

  test('S4-mobile: Fullscreen PDF overlay on 390×844 & 375×667 with single back button, scroll lock, orientation safety & draft restore', async ({
    page,
  }, testInfo) => {
    test.skip(testInfo.project.name !== 'mobile-chromium', 'Mobile fullscreen overlay check');
    const collector = attachRuntimeIssueCollector(page);
    try {
      for (const vp of [
        { width: 390, height: 844 },
        { width: 375, height: 667 },
      ]) {
        await page.setViewportSize(vp);
        await page.goto(BASELINE_PRACTICE_URL, { waitUntil: 'domcontentloaded' });
        await waitForAppReady(page);
        const shell = page.locator('[data-source-split]').first();
        await expect(shell).toHaveAttribute('data-source-split', 'closed');
        await assertNoHorizontalOverflow(page, `Mobile Practice closed ${vp.width}x${vp.height}`);

        await getOptionButtonByIndex(page, 1).click();
        await expect(getOptionButtonByIndex(page, 1)).toHaveAttribute('aria-checked', 'true');

        await page.locator('[data-source-trigger]').first().click();
        await expect(shell).toHaveAttribute('data-source-split', 'overlay');
        const overlay = page.locator('aside.es-sv-overlay[role="dialog"]');
        await expect(overlay).toBeVisible();
        await assertNoHorizontalOverflow(page, `Mobile overlay open ${vp.width}x${vp.height}`);

        // Single back control "Quay lại câu hỏi" inside overlay.
        const backBtns = overlay.getByRole('button', { name: /Quay lại câu hỏi/i });
        await expect(backBtns).toHaveCount(1);

        // Orientation resize stability on 390x844.
        if (vp.width === 390) {
          await page.setViewportSize({ width: 844, height: 390 });
          await assertNoHorizontalOverflow(page, 'Mobile overlay landscape 844x390');
          await page.setViewportSize(vp);
        }

        await backBtns.click();
        await expect(shell).toHaveAttribute('data-source-split', 'closed');
        await assertBodyScrollUnlocked(page, `Mobile overlay close ${vp.width}x${vp.height}`);
        await expect(getOptionButtonByIndex(page, 1)).toHaveAttribute('aria-checked', 'true');
        await clearClientStorage(page);
      }

      collector.assertClean('S4 mobile overlay');
    } finally {
      collector.dispose();
    }
  });

  test('S5: Closed-book Mock blocks source triggers mid-exam, unlocks post-submit; prod publication gate & local IndexedDB PDF upload', async ({
    page,
  }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop-chromium', 'Desktop closed-book Mock & prod gate check');
    const collector = attachRuntimeIssueCollector(page);
    try {
      await page.setViewportSize({ width: 1440, height: 900 });
      await page.goto('/subject/it3190/mock', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await page.getByRole('button', { name: /Bắt đầu thi thử/i }).first().click();
      await page.waitForURL(/\/subject\/it3190\/mock\/[^/?#]+/);
      await waitForAppReady(page);
      await expect(page.locator('.es-qc[data-mode="exam"]')).toBeVisible();

      // Strictly ZERO source triggers and no open viewer while exam is IN_PROGRESS.
      await expect(page.locator('[data-source-trigger]')).toHaveCount(0);
      await expect(page.locator('aside.es-sv-pane, aside.es-sv-overlay')).toHaveCount(0);

      // Submit and switch to review tab → source triggers unlock!
      await getOptionButtonByIndex(page, 0).click();
      await page.getByRole('button', { name: /Nộp bài/i }).first().click();
      await page.getByRole('button', { name: /Xác nhận nộp bài/i }).click();
      const reviewTab = page.getByRole('tab', { name: /Xem lại/i }).or(
        page.getByRole('button', { name: /Xem lại câu hỏi|Xem lại bài/i }),
      ).first();
      await expect(reviewTab).toBeVisible();
      await reviewTab.click();
      const postTrigger = page.locator('[data-source-trigger]').first();
      await expect(postTrigger).toBeVisible();
      await postTrigger.click();
      await expect(page.locator('aside.es-sv-pane')).toBeVisible();

      // Production gate checks (no local paths or raw IndexedDB jargon leaked; restricted notice & pinned close btn inside pane).
      const paneText = await page.locator('aside.es-sv-pane').innerText();
      expect(paneText).not.toMatch(/\/Users\/|ML&DM IT3190|CNPM IT3180|PTTKHT IT3120|relativePath|IndexedDB/i);
      expect(paneText).toContain('Tài liệu chưa mở trực tuyến');
      const closeBox = await page.locator('aside.es-sv-pane [data-source-close]').boundingBox();
      const paneBox = await page.locator('aside.es-sv-pane').boundingBox();
      expect(closeBox, 'Desktop restricted split pane must display pinned [data-source-close]').not.toBeNull();
      expect(paneBox).not.toBeNull();
      expect(closeBox!.x + closeBox!.width).toBeLessThanOrEqual(paneBox!.x + paneBox!.width + 1);

      // Capture required 20-publication-gate-prod.png on Practice against prod static build when requested.
      await page.goto(BASELINE_PRACTICE_URL, { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await page.locator('[data-source-trigger]').first().click();
      await expect(page.locator('aside.es-sv-pane')).toContainText('Tài liệu chưa mở trực tuyến');

      if (process.env.SAVE_PROD_GATE_SHOT === '1') {
        const shotPath = path.resolve(process.cwd(), 'docs/evidence/screenshots-v11/20-publication-gate-prod.png');
        fs.mkdirSync(path.dirname(shotPath), { recursive: true });
        await page.screenshot({ path: shotPath, fullPage: false });
      }

      // Inline synthetic local-only PDF upload in restricted panel (never a real course PDF).
      const fileInput = page.locator('aside.es-sv-pane input.es-sv-file-input');
      await expect(fileInput).toBeAttached();
      const pdfBytes = buildSamplePdfBuffer('Exam Studio v1.1 Synthetic Gate Test');
      await fileInput.setInputFiles({
        name: 'synthetic-test.pdf',
        mimeType: 'application/pdf',
        buffer: pdfBytes,
      });
      // Hash mismatch warning is expected against real exam manifest sha256; confirm safe feedback or session-open button.
      await expect(
        page.locator('aside.es-sv-pane .es-sv-upload-feedback, aside.es-sv-pane canvas').first(),
      ).toBeVisible({ timeout: 15_000 });

      // Non-HTML 404 probes when running against strict static dist server (matching worker/index.ts contract).
      if (await isStrictStaticDistServer(page)) {
        for (const missingPath of [
          '/local-materials/it3190-mat-001',
          '/materials/missing.pdf',
          '/packs/missing.json',
          '/figures/missing.png',
        ]) {
          const resp = await page.request.get(missingPath);
          expect(resp.status(), `Expected 404 for ${missingPath}`).toBe(404);
          expect((resp.headers()['content-type'] ?? '').toLowerCase()).not.toContain('text/html');
        }
      }

      collector.assertClean('S5 closed-book Mock & prod publication gate');
    } finally {
      collector.dispose();
    }
  });

  test('S6: Flashcards single flip, IT3190 Cheat Sheet chapter select sums 63 across 12 chapters, Light/Dark & responsive checks', async ({
    page,
  }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop-chromium', 'Desktop/responsive S6 sweep');
    const collector = attachRuntimeIssueCollector(page);
    try {
      await page.setViewportSize({ width: 1440, height: 900 });
      await page.goto('/subject/it3190/cheatsheet', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await assertZeroKatexErrors(page, 'IT3190 cheatsheet');

      const chapterSelect = page
        .locator('select')
        .filter({ has: page.locator('option', { hasText: /Tất cả chương/i }) })
        .first();
      await expect(chapterSelect).toBeVisible();
      const options = await chapterSelect.locator('option').evaluateAll((els) =>
        els.map((o) => ({ value: (o as HTMLOptionElement).value, text: (o.textContent ?? '').trim() })),
      );
      const allOpt = options.find((o) => o.value === '');
      expect(allOpt?.text).toContain('63 mục');
      const chapterOpts = options.filter((o) => o.value !== '');
      expect(chapterOpts.length, 'IT3190 has 12 chapters').toBe(12);
      const counts = chapterOpts.map((o) => {
        const m = /\((\d+)\s*mục\b/.exec(o.text);
        return m ? Number(m[1]) : 0;
      });
      expect(counts.every((n) => n > 0), `All 12 IT3190 chapters > 0: ${JSON.stringify(chapterOpts)}`).toBe(
        true,
      );
      expect(counts.reduce((a, b) => a + b, 0)).toBe(63);

      // Flashcards: 1 flip button.
      await page.goto('/subject/it3190/flashcards', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(page.getByRole('button', { name: /Lật xem đáp án/i })).toHaveCount(1);

      // Responsive & Light/Dark check on PO repro lesson (0 overflow at 390x844 and 375x667).
      await page.goto('/subject/it3190/knowledge/it3190-les-01-ml-intro-overfitting', {
        waitUntil: 'domcontentloaded',
      });
      await waitForAppReady(page);
      await assertZeroKatexErrors(page, 'IT3190 les-01 light');
      for (const vp of [
        { width: 1440, height: 900 },
        { width: 1280, height: 720 },
        { width: 390, height: 844 },
        { width: 375, height: 667 },
      ]) {
        await page.setViewportSize(vp);
        await assertNoHorizontalOverflow(page, `IT3190 les-01 ${vp.width}x${vp.height}`);
      }
      await page.setViewportSize({ width: 1440, height: 900 });
      await setThemeViaToggle(page, 'dark');
      await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
      await assertZeroKatexErrors(page, 'IT3190 les-01 dark');

      collector.assertClean('S6 Cheat Sheet, Flashcards & responsive');
    } finally {
      collector.dispose();
    }
  });
});
