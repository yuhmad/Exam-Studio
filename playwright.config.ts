import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { defineConfig, devices } from '@playwright/test';

/**
 * Reuse an already-cached Chromium binary from `~/Library/Caches/ms-playwright`
 * (or system Google Chrome on macOS) when available, avoiding gigabytes of
 * redundant browser downloads on local developer machines.
 */
function resolveCachedChromiumExecutable(): string | undefined {
  const fromEnv = process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH;
  if (fromEnv && fs.existsSync(fromEnv)) {
    return fromEnv;
  }

  const cacheRoot =
    process.env.PLAYWRIGHT_BROWSERS_PATH &&
    process.env.PLAYWRIGHT_BROWSERS_PATH !== '0'
      ? process.env.PLAYWRIGHT_BROWSERS_PATH
      : path.join(os.homedir(), 'Library', 'Caches', 'ms-playwright');

  if (fs.existsSync(cacheRoot)) {
    try {
      const dirs = fs
        .readdirSync(cacheRoot)
        .filter((name) => name.startsWith('chromium-'))
        .sort()
        .reverse();

      for (const dir of dirs) {
        const candidates = [
          path.join(
            cacheRoot,
            dir,
            'chrome-mac-arm64',
            'Google Chrome for Testing.app',
            'Contents',
            'MacOS',
            'Google Chrome for Testing',
          ),
          path.join(
            cacheRoot,
            dir,
            'chrome-mac',
            'Chromium.app',
            'Contents',
            'MacOS',
            'Chromium',
          ),
          path.join(cacheRoot, dir, 'chrome-linux', 'chrome'),
        ];
        for (const candidate of candidates) {
          if (fs.existsSync(candidate)) {
            return candidate;
          }
        }
      }
    } catch {
      // Ignore unreadable cache dir and fall through.
    }
  }

  const macChrome = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
  if (process.platform === 'darwin' && fs.existsSync(macChrome)) {
    return macChrome;
  }

  return undefined;
}

const cachedExecutable = resolveCachedChromiumExecutable();
const port = Number(process.env.PW_PORT ?? 4173);
const baseURL = `http://127.0.0.1:${port}`;
const useDevServer = process.env.PW_USE_DEV === '1';

export default defineConfig({
  testDir: './tests/e2e',
  outputDir: './test-results',
  fullyParallel: false,
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 1 : 0,
  // Keep 1 worker by default for 16 GiB RAM budget (override with --workers=2).
  workers: 1,
  timeout: 45_000,
  expect: {
    timeout: 10_000,
  },
  reporter: [
    ['list'],
    ['html', { open: 'never', outputFolder: 'playwright-report' }],
  ],
  use: {
    baseURL,
    locale: 'vi-VN',
    trace: 'on-first-retry',
    screenshot: 'only-on-failure',
    video: 'off',
    launchOptions: cachedExecutable
      ? { executablePath: cachedExecutable }
      : undefined,
  },
  projects: [
    {
      name: 'desktop-chromium',
      use: {
        ...devices['Desktop Chrome'],
        viewport: { width: 1440, height: 900 },
      },
    },
    {
      name: 'mobile-chromium',
      use: {
        ...devices['Pixel 7'],
        viewport: { width: 390, height: 844 },
        isMobile: true,
        hasTouch: true,
      },
    },
  ],
  webServer: {
    command: useDevServer
      ? `npm run dev -- --host 127.0.0.1 --port ${port}`
      : `npm run preview -- --host 127.0.0.1 --port ${port}`,
    url: baseURL,
    reuseExistingServer: !process.env.CI,
    timeout: 60_000,
  },
});
