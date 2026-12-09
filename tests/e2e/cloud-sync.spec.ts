import fs from 'node:fs';
import path from 'node:path';
import { expect, test, type BrowserContext, type Locator, type Page } from '@playwright/test';
import { ACCOUNT_DELETE_CONFIRMATION, ACCOUNT_EXPORT_FORMAT_ID } from '../../shared/sync-contract';
import { startSyncTestServer, type SyncTestServer } from './helpers-sync-server';

const SCREENSHOT_DIR = path.resolve(process.cwd(), 'docs/v1.2/screenshots');
const DESKTOP_VP = { width: 1280, height: 800 } as const;
const MOBILE_VP = { width: 390, height: 844 } as const;

const MINH_AN = {
  sub: 'sub-minh-an-001',
  email: 'an.student@example.com',
  name: 'Minh An',
} as const;

const BAO_CHAU = {
  sub: 'sub-bao-chau-002',
  email: 'chau.student@example.com',
  name: 'Bao Chau',
} as const;

interface PageErrorGuard {
  allowNetworkErrors: boolean;
  assertClean(label: string): void;
  clear(): void;
  dispose(): void;
}

function attachErrorGuard(page: Page): PageErrorGuard {
  const consoleErrors: string[] = [];
  const pageErrors: string[] = [];
  const guard: PageErrorGuard = {
    allowNetworkErrors: false,
    assertClean(label: string): void {
      expect(pageErrors, `${label}: unexpected pageerror`).toEqual([]);
      expect(consoleErrors, `${label}: unexpected console.error`).toEqual([]);
    },
    clear(): void {
      consoleErrors.length = 0;
      pageErrors.length = 0;
    },
    dispose(): void {
      page.off('console', onConsole);
      page.off('pageerror', onPageError);
    },
  };

  const onConsole = (msg: { type(): string; text(): string }): void => {
    if (msg.type() !== 'error') return;
    const text = msg.text();
    if (
      guard.allowNetworkErrors &&
      /(?:Failed to load resource|ERR_INTERNET_DISCONNECTED|ERR_FAILED|status of (?:401|429|503)|NetworkError)/i.test(
        text,
      )
    ) {
      return;
    }
    consoleErrors.push(text);
  };

  const onPageError = (err: Error): void => {
    pageErrors.push(err.message);
  };

  page.on('console', onConsole);
  page.on('pageerror', onPageError);
  return guard;
}

function visibleAccountTrigger(page: Page): Locator {
  return page.locator('[data-testid="account-menu-trigger"]:visible').first();
}

async function openAccountMenu(page: Page): Promise<Locator> {
  const panel = page.getByTestId('account-menu-panel');
  if (await panel.isVisible()) {
    return panel;
  }
  const trigger = visibleAccountTrigger(page);
  await expect(trigger).toBeVisible();
  await trigger.click();
  await expect(panel).toBeVisible();
  return panel;
}

async function closeAccountMenu(page: Page): Promise<void> {
  const panel = page.getByTestId('account-menu-panel');
  if (await panel.isVisible()) {
    await page.keyboard.press('Escape');
    await expect(panel).toBeHidden();
  }
}

async function waitForSettledUi(page: Page): Promise<void> {
  await page.evaluate(async () => {
    if (document.fonts && document.fonts.ready) {
      await document.fonts.ready;
    }
  });
  await page.waitForTimeout(250);
}

async function assertNoHorizontalOverflow(page: Page, label: string): Promise<void> {
  const metrics = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    innerWidth: window.innerWidth,
  }));
  expect(
    metrics.scrollWidth,
    `${label}: horizontal overflow detected (${metrics.scrollWidth} > ${metrics.innerWidth})`,
  ).toBeLessThanOrEqual(metrics.innerWidth + 1);
}

async function saveScreenshot(page: Page, filename: string): Promise<void> {
  await waitForSettledUi(page);
  await page.screenshot({
    path: path.join(SCREENSHOT_DIR, filename),
    fullPage: false,
  });
}

function buildSignInUrl(
  baseUrl: string,
  user: { sub: string; email: string; name: string },
  returnTo = '/',
): string {
  const url = new URL('/__test/signin', baseUrl);
  url.searchParams.set('sub', user.sub);
  url.searchParams.set('email', user.email);
  url.searchParams.set('name', user.name);
  url.searchParams.set('returnTo', returnTo);
  return url.toString();
}

async function waitForPracticeQuestionReady(page: Page): Promise<void> {
  const bookmarkBtn = page
    .locator('button[aria-label="Đánh dấu ôn lại"], button[aria-label="Bỏ đánh dấu câu hỏi"]')
    .first();
  await expect(bookmarkBtn).toBeVisible({ timeout: 20_000 });
}

async function bookmarkCurrentQuestion(page: Page): Promise<void> {
  const addBtn = page.locator('button[aria-label="Đánh dấu ôn lại"]').first();
  await expect(addBtn).toBeVisible();
  await addBtn.click();
  await expect(page.locator('button[aria-label="Bỏ đánh dấu câu hỏi"]').first()).toBeVisible();
}

async function advanceToNextUnbookmarkedQuestion(page: Page): Promise<void> {
  const nextBtn = page.getByRole('button', { name: 'Câu tiếp' }).first();
  const addBtn = page.locator('button[aria-label="Đánh dấu ôn lại"]').first();
  for (let step = 0; step < 10; step += 1) {
    await expect(nextBtn).toBeVisible();
    await nextBtn.click();
    await waitForPracticeQuestionReady(page);
    if (await addBtn.isVisible()) {
      return;
    }
  }
  throw new Error('Could not find an unbookmarked question within 10 steps');
}

async function waitUntilSyncIdle(page: Page): Promise<void> {
  const trigger = visibleAccountTrigger(page);
  await expect(trigger).not.toHaveAttribute('aria-label', /Đang đồng bộ/, { timeout: 15_000 });
}

async function waitUntilSignedIn(page: Page, displayName: string): Promise<void> {
  const trigger = visibleAccountTrigger(page);
  await expect(trigger).toHaveAttribute('aria-label', new RegExp(displayName), {
    timeout: 15_000,
  });
}

test.describe.serial('Exam Studio v1.2.0 Cloud Sync E2E & Screenshot Qualification', () => {
  let server: SyncTestServer;
  let contextA: BrowserContext;
  let contextB: BrowserContext;
  let pageA: Page;
  let pageB: Page;
  let guardA: PageErrorGuard;
  let guardB: PageErrorGuard;

  test.beforeAll(async ({ browser }) => {
    fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
    server = await startSyncTestServer();

    contextA = await browser.newContext({ viewport: DESKTOP_VP, locale: 'vi-VN' });
    pageA = await contextA.newPage();
    guardA = attachErrorGuard(pageA);

    contextB = await browser.newContext({ viewport: DESKTOP_VP, locale: 'vi-VN', acceptDownloads: true });
    pageB = await contextB.newPage();
    guardB = attachErrorGuard(pageB);
  });

  test.afterAll(async () => {
    guardA?.dispose();
    guardB?.dispose();
    await contextA?.close();
    await contextB?.close();
    await server?.close();
  });

  test('01–04: Guest home, Google sign-in entry, unconfigured state, and guest-to-account migration', async () => {
    await pageA.goto(`${server.baseUrl}/`, { waitUntil: 'domcontentloaded' });
    await expect(visibleAccountTrigger(pageA)).toBeVisible();
    await assertNoHorizontalOverflow(pageA, '01-guest-home');
    await saveScreenshot(pageA, '01-guest-home.png');

    const guestPanel = await openAccountMenu(pageA);
    await expect(guestPanel.getByTestId('account-sync-status')).toContainText('Chế độ Khách');
    const signInBtn = guestPanel.getByTestId('account-google-signin-btn');
    await expect(signInBtn).toBeVisible();
    await expect(signInBtn).toBeEnabled();
    await expect(signInBtn).toContainText('Đăng nhập với Google');
    await saveScreenshot(pageA, '02-google-login-entry.png');

    // Verify fail-closed UI button disabled when backend auth secrets are unset.
    await pageA.request.get(`${server.baseUrl}/__test/config?authConfigured=0`);
    await pageA.reload({ waitUntil: 'domcontentloaded' });
    const uncfgPanel = await openAccountMenu(pageA);
    await expect(uncfgPanel.getByTestId('account-google-signin-btn')).toBeDisabled();
    await pageA.request.get(`${server.baseUrl}/__test/config?authConfigured=1`);
    await closeAccountMenu(pageA);

    // Create real guest progress (bookmark Q1 in IT3190 practice).
    await pageA.goto(`${server.baseUrl}/subject/it3190/practice`, { waitUntil: 'domcontentloaded' });
    await waitForPracticeQuestionReady(pageA);
    await bookmarkCurrentQuestion(pageA);

    // Sign in as Minh An via real start -> callback handshake -> MigrationModal opens.
    await pageA.goto(buildSignInUrl(server.baseUrl, MINH_AN, '/'), {
      waitUntil: 'domcontentloaded',
    });
    const migrationModal = pageA.getByTestId('migration-modal');
    await expect(migrationModal).toBeVisible({ timeout: 15_000 });
    await saveScreenshot(pageA, '04-migration-dialog.png');

    await migrationModal.getByTestId('migration-merge-btn').click();
    await expect(migrationModal.getByTestId('migration-result')).toBeVisible({ timeout: 15_000 });
    await migrationModal.getByRole('button', { name: 'Tiếp tục học' }).click();
    await expect(migrationModal).toBeHidden();

    // Wait for merged guest bookmark to flush and capture signed-in AccountMenu.
    const authedPanel = await openAccountMenu(pageA);
    await expect(authedPanel).toContainText(MINH_AN.name);
    await expect(authedPanel).toContainText(MINH_AN.email);
    const syncNowBtn = authedPanel.getByTestId('account-sync-now-btn');
    if (await syncNowBtn.isEnabled()) {
      await syncNowBtn.click();
    }
    await expect(authedPanel.getByTestId('account-sync-status')).toContainText('Đã đồng bộ', {
      timeout: 15_000,
    });
    await saveScreenshot(pageA, '03-account-menu.png');
    await closeAccountMenu(pageA);
    guardA.assertClean('01-04');
  });

  test('05–06: Pending sync badge before flush and synced state after clicking Đồng bộ ngay', async () => {
    await pageA.goto(`${server.baseUrl}/subject/it3190/practice`, { waitUntil: 'domcontentloaded' });
    await waitForPracticeQuestionReady(pageA);
    await waitUntilSyncIdle(pageA);

    // Pause /api/sync/push briefly so the queued pending state cannot race past the screenshot.
    const releaseWaiters: Array<() => void> = [];
    const holdPushRoute = async (route: { continue(): Promise<void> }) => {
      await new Promise<void>((resolve) => {
        releaseWaiters.push(resolve);
      });
      await route.continue();
    };
    await pageA.route('**/api/sync/push', holdPushRoute);

    await advanceToNextUnbookmarkedQuestion(pageA);
    await bookmarkCurrentQuestion(pageA);

    const panel = await openAccountMenu(pageA);
    await expect(panel.getByTestId('account-sync-status')).toContainText('Chờ đồng bộ');
    await expect(panel).toContainText(/\d+\s+chờ gửi/);
    await saveScreenshot(pageA, '05-sync-pending.png');

    await pageA.unroute('**/api/sync/push', holdPushRoute);
    while (releaseWaiters.length > 0) {
      releaseWaiters.shift()?.();
    }

    const syncNowBtn = panel.getByTestId('account-sync-now-btn');
    if (await syncNowBtn.isEnabled()) {
      await syncNowBtn.click();
    }
    await expect(panel.getByTestId('account-sync-status')).toContainText('Đã đồng bộ', {
      timeout: 15_000,
    });
    await expect(panel).toContainText('Cập nhật:');
    await saveScreenshot(pageA, '06-sync-success.png');
    await closeAccountMenu(pageA);
    guardA.assertClean('05-06');
  });

  test('07: Offline mode retains local edits and displays Đang ngoại tuyến', async () => {
    guardA.allowNetworkErrors = true;
    try {
      await contextA.setOffline(true);
      await pageA.evaluate(() => window.dispatchEvent(new Event('offline')));

      await advanceToNextUnbookmarkedQuestion(pageA);
      await bookmarkCurrentQuestion(pageA);

      const panel = await openAccountMenu(pageA);
      await expect(panel.getByTestId('account-sync-status')).toContainText('Đang ngoại tuyến', {
        timeout: 10_000,
      });
      await expect(panel).toContainText(/\d+\s+chờ gửi/);
      await saveScreenshot(pageA, '07-offline-mode.png');

      // Reconnect and flush the offline bookmark to the server.
      await contextA.setOffline(false);
      await pageA.evaluate(() => window.dispatchEvent(new Event('online')));
      await expect(panel.getByTestId('account-sync-status')).not.toContainText('Đang ngoại tuyến', {
        timeout: 10_000,
      });
      const syncNowBtn = panel.getByTestId('account-sync-now-btn');
      if (await syncNowBtn.isEnabled()) {
        await syncNowBtn.click();
      }
      await expect(panel.getByTestId('account-sync-status')).toContainText('Đã đồng bộ', {
        timeout: 15_000,
      });
      await closeAccountMenu(pageA);
    } finally {
      await contextA.setOffline(false);
      guardA.allowNetworkErrors = false;
    }

    guardA.assertClean('07-offline-mode');
  });

  test('08: Second isolated browser context (Device B) pulls synced bookmarks from Device A', async () => {
    await pageB.goto(buildSignInUrl(server.baseUrl, MINH_AN, '/subject/it3190/bookmarks'), {
      waitUntil: 'domcontentloaded',
    });
    await waitUntilSignedIn(pageB, MINH_AN.name);

    const panelB = await openAccountMenu(pageB);
    await expect(panelB).toContainText(MINH_AN.email);
    await expect(panelB.getByTestId('account-sync-status')).toContainText('Đã đồng bộ', {
      timeout: 15_000,
    });
    await closeAccountMenu(pageB);

    // Wait for all 3 synced bookmarks from Context A to render in Context B.
    await expect(pageB.getByRole('button', { name: 'Bỏ lưu' })).toHaveCount(3, { timeout: 15_000 });
    await assertNoHorizontalOverflow(pageB, '08-cross-device-sync');
    await saveScreenshot(pageB, '08-cross-device-sync.png');
    guardB.assertClean('08-cross-device-sync');
  });

  test('09: Logout guard preserves pending local edits and switching to Account B isolates data completely', async () => {
    const holdWaiters: Array<() => void> = [];
    const holdPush = async (route: { continue(): Promise<void> }) => {
      await new Promise<void>((resolve) => {
        holdWaiters.push(resolve);
      });
      await route.continue();
    };

    // Queue a 4th bookmark that stays unsynced while opening logout modal.
    await pageA.goto(`${server.baseUrl}/subject/it3190/practice`, { waitUntil: 'domcontentloaded' });
    await waitForPracticeQuestionReady(pageA);
    await waitUntilSyncIdle(pageA);
    await pageA.route('**/api/sync/push', holdPush);
    await advanceToNextUnbookmarkedQuestion(pageA);
    await bookmarkCurrentQuestion(pageA);

    const panelBeforeLogout = await openAccountMenu(pageA);
    await expect(panelBeforeLogout).toContainText(/\d+\s+chờ gửi/);
    await panelBeforeLogout.getByTestId('account-logout-btn').click();

    const logoutModal = pageA.getByTestId('logout-modal');
    await expect(logoutModal).toBeVisible();
    await expect(logoutModal.getByTestId('logout-sync-btn')).toBeVisible();
    await expect(logoutModal.getByTestId('logout-keep-btn')).toBeVisible();
    await expect(logoutModal.getByTestId('logout-wipe-btn')).toBeVisible();

    // Keep Minh An's pending local DB intact and switch active view back to Guest.
    await logoutModal.getByTestId('logout-keep-btn').click();
    await expect(logoutModal).toBeHidden({ timeout: 10_000 });

    const guestPanel = await openAccountMenu(pageA);
    await expect(guestPanel.getByTestId('account-sync-status')).toContainText('Chế độ Khách');
    await closeAccountMenu(pageA);

    // Guest must see 0 of Minh An's bookmarks.
    await pageA.goto(`${server.baseUrl}/subject/it3190/bookmarks`, { waitUntil: 'domcontentloaded' });
    await waitForSettledUi(pageA);
    await expect(pageA.getByRole('button', { name: 'Bỏ lưu' })).toHaveCount(0);

    // Release push hold and sign in as Bao Chau (Account B) on the same browser context.
    await pageA.unroute('**/api/sync/push', holdPush);
    while (holdWaiters.length > 0) {
      holdWaiters.shift()?.();
    }

    await pageA.goto(buildSignInUrl(server.baseUrl, BAO_CHAU, '/subject/it3190/bookmarks'), {
      waitUntil: 'domcontentloaded',
    });
    await waitUntilSignedIn(pageA, BAO_CHAU.name);
    const chauPanel = await openAccountMenu(pageA);
    await expect(chauPanel).toContainText(BAO_CHAU.name);
    await expect(chauPanel).toContainText(BAO_CHAU.email);
    await expect(chauPanel.getByTestId('account-sync-status')).toContainText('Đã đồng bộ', {
      timeout: 15_000,
    });
    await expect(pageA.getByRole('button', { name: 'Bỏ lưu' })).toHaveCount(0);
    await assertNoHorizontalOverflow(pageA, '09-account-switching');
    await saveScreenshot(pageA, '09-account-switching.png');

    // Log out Bao Chau and sign back into Minh An to confirm pending Q4 bookmark survived logout.
    await chauPanel.getByTestId('account-logout-btn').click();
    const chauLogoutModal = pageA.getByTestId('logout-modal');
    await expect(chauLogoutModal).toBeVisible();
    await chauLogoutModal.getByTestId('logout-keep-btn').click();
    await expect(chauLogoutModal).toBeHidden({ timeout: 10_000 });

    await pageA.goto(buildSignInUrl(server.baseUrl, MINH_AN, '/subject/it3190/bookmarks'), {
      waitUntil: 'domcontentloaded',
    });
    await waitUntilSignedIn(pageA, MINH_AN.name);
    const anPanelAgain = await openAccountMenu(pageA);
    await expect(anPanelAgain.getByTestId('account-sync-status')).toContainText('Đã đồng bộ', {
      timeout: 15_000,
    });
    await closeAccountMenu(pageA);
    await expect(pageA.getByRole('button', { name: 'Bỏ lưu' })).toHaveCount(4, { timeout: 15_000 });
    guardA.assertClean('09-account-switching');
  });

  test('10–11: Mobile viewport (390×844) clamped AccountMenu popover and Practice page with 0 overflow', async ({
    browser,
  }) => {
    const mobileCtx = await browser.newContext({
      viewport: MOBILE_VP,
      isMobile: true,
      hasTouch: true,
      locale: 'vi-VN',
    });
    const mobilePage = await mobileCtx.newPage();
    const mobileGuard = attachErrorGuard(mobilePage);
    try {
      await mobilePage.goto(buildSignInUrl(server.baseUrl, MINH_AN, '/'), {
        waitUntil: 'domcontentloaded',
      });
      await waitUntilSignedIn(mobilePage, MINH_AN.name);
      const panel = await openAccountMenu(mobilePage);
      await expect(panel).toContainText(MINH_AN.email);
      await expect(panel.getByTestId('account-sync-status')).toContainText('Đã đồng bộ', {
        timeout: 15_000,
      });

      const box = await panel.boundingBox();
      expect(box).not.toBeNull();
      if (box) {
        expect(box.x).toBeGreaterThanOrEqual(0);
        expect(box.x + box.width).toBeLessThanOrEqual(MOBILE_VP.width + 1);
      }
      await assertNoHorizontalOverflow(mobilePage, '10-mobile-account-ux');
      await saveScreenshot(mobilePage, '10-mobile-account-ux.png');

      await closeAccountMenu(mobilePage);
      await mobilePage.goto(`${server.baseUrl}/subject/it3190/practice`, {
        waitUntil: 'domcontentloaded',
      });
      await waitForPracticeQuestionReady(mobilePage);
      await assertNoHorizontalOverflow(mobilePage, '11-mobile-practice');
      await saveScreenshot(mobilePage, '11-mobile-practice.png');
      mobileGuard.assertClean('10-11-mobile');
    } finally {
      mobileGuard.dispose();
      await mobileCtx.close();
    }
  });

  test('12: Original Exam Viewer renders cleanly on desktop (1280×800)', async () => {
    await pageB.goto(`${server.baseUrl}/subject/it3190/exams/it3190-exam-20211-final`, {
      waitUntil: 'domcontentloaded',
    });
    await expect(pageB.getByRole('heading', { level: 1 })).toBeVisible({ timeout: 20_000 });
    await assertNoHorizontalOverflow(pageB, '12-original-exam-viewer');
    await saveScreenshot(pageB, '12-original-exam-viewer.png');
    guardB.assertClean('12-original-exam-viewer');
  });

  test('13: Transient 503 resilience, cloud JSON export, delete confirmation modal, and session expiry', async () => {
    // 1. Simulated 503 transient failure surfaces calm UI state without crashing or throwing raw SQL.
    guardB.allowNetworkErrors = true;
    try {
      await pageB.request.get(`${server.baseUrl}/__test/fail-next-sync?status=503&count=1`);
      const panel = await openAccountMenu(pageB);
      await panel.getByTestId('account-sync-now-btn').click();
      await expect(panel.getByTestId('account-sync-status')).toContainText('Đồng bộ gặp lỗi', {
        timeout: 10_000,
      });
      await expect(panel).not.toContainText(/SQLITE|SELECT\s+/i);
      await pageB.request.get(`${server.baseUrl}/__test/fail-next-sync?status=0`);
      await panel.getByTestId('account-sync-now-btn').click();
      await expect(panel.getByTestId('account-sync-status')).toContainText('Đã đồng bộ', {
        timeout: 15_000,
      });
      await closeAccountMenu(pageB);
    } finally {
      guardB.allowNetworkErrors = false;
    }

    // 2. Navigate to /settings#account-sync and verify Account Export download payload.
    await pageB.goto(`${server.baseUrl}/settings#account-sync`, { waitUntil: 'domcontentloaded' });
    const accountSection = pageB.getByTestId('settings-account-section');
    const privacySection = pageB.getByTestId('settings-privacy-section');
    await expect(accountSection).toBeVisible({ timeout: 15_000 });
    await expect(privacySection).toBeVisible();

    const downloadPromise = pageB.waitForEvent('download');
    await accountSection.getByTestId('settings-export-cloud-btn').click();
    const download = await downloadPromise;
    expect(download.suggestedFilename()).toMatch(/^exam-studio-cloud-export-.*\.json$/);
    const downloadPath = await download.path();
    expect(downloadPath).toBeTruthy();
    const rawExport = fs.readFileSync(downloadPath!, 'utf8');
    expect(rawExport).not.toContain('provider_sub');
    expect(rawExport).not.toContain('token_hash');
    expect(rawExport).not.toContain(MINH_AN.sub);
    const parsedExport = JSON.parse(rawExport) as {
      format: string;
      user: { email: string };
      records: Array<{ entityType: string }>;
    };
    expect(parsedExport.format).toBe(ACCOUNT_EXPORT_FORMAT_ID);
    expect(parsedExport.user.email).toBe(MINH_AN.email);
    expect(parsedExport.records.length).toBeGreaterThanOrEqual(4);

    // Capture export button, delete danger zone, and privacy section cleanly.
    const deleteBtn = accountSection.getByTestId('settings-delete-cloud-btn');
    await deleteBtn.scrollIntoViewIfNeeded();
    await pageB.evaluate(() => window.scrollBy(0, 120));
    await assertNoHorizontalOverflow(pageB, '13-data-export-delete-ui');
    await saveScreenshot(pageB, '13-data-export-delete-ui.png');

    // 3. Delete cloud account modal requires exact uppercase confirmation phrase.
    await deleteBtn.click();
    const deleteModal = pageB.getByTestId('delete-account-modal');
    await expect(deleteModal).toBeVisible();
    const input = deleteModal.getByTestId('delete-account-confirm-input');
    const submitBtn = deleteModal.getByTestId('delete-account-submit-btn');

    await expect(submitBtn).toBeDisabled();
    await input.fill('delete_my_cloud_data');
    await expect(submitBtn).toBeDisabled();
    await input.fill(ACCOUNT_DELETE_CONFIRMATION);
    await expect(submitBtn).toBeEnabled();
    await submitBtn.click();

    await expect(deleteModal).toBeHidden({ timeout: 15_000 });
    const postDeletePanel = await openAccountMenu(pageB);
    await expect(postDeletePanel.getByTestId('account-sync-status')).toContainText('Chế độ Khách', {
      timeout: 10_000,
    });
    await closeAccountMenu(pageB);

    const sessionAfterDelete = (await (
      await pageB.request.get(`${server.baseUrl}/api/auth/session`)
    ).json()) as { authenticated: boolean };
    expect(sessionAfterDelete.authenticated).toBe(false);

    // Bao Chau's user row remains strictly untouched in D1 after Minh An deletes their account.
    const remainingEmails = (
      server.getHarness().rawDb.prepare('SELECT email FROM users').all() as Array<{ email: string }>
    ).map((r) => r.email);
    expect(remainingEmails).toEqual([BAO_CHAU.email]);

    // 4. Verify expired server session transitions UI cleanly to Cần đăng nhập lại.
    guardB.allowNetworkErrors = true;
    try {
      await pageB.goto(buildSignInUrl(server.baseUrl, BAO_CHAU, '/'), {
        waitUntil: 'domcontentloaded',
      });
      await waitUntilSignedIn(pageB, BAO_CHAU.name);
      const chauPanel = await openAccountMenu(pageB);
      await expect(chauPanel.getByTestId('account-sync-status')).toContainText('Đã đồng bộ', {
        timeout: 15_000,
      });
      await pageB.request.get(
        `${server.baseUrl}/__test/expire-sessions?email=${encodeURIComponent(BAO_CHAU.email)}`,
      );
      await chauPanel.getByTestId('account-sync-now-btn').click();
      await expect(chauPanel.getByTestId('account-sync-status')).toContainText(
        'Cần đăng nhập lại',
        { timeout: 10_000 },
      );
    } finally {
      guardB.allowNetworkErrors = false;
    }

    guardB.assertClean('13-export-delete-session-expiry');
  });
});
