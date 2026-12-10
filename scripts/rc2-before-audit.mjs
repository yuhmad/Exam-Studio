#!/usr/bin/env node
/* global window, document, getComputedStyle */
/**
 * Exam Studio v1.3.0 RC2 — Read-Only RC1 Baseline UI/UX Audit,
 * Action-Bar Geometry Measurement, and BEFORE Screenshot Collector.
 *
 * Launches a local `vite preview` server serving current RC1 `dist/`,
 * runs a single Playwright Chromium instance (obeying local RAM throttle),
 * measures primary action button drift across 20 consecutive PracticePage
 * question transitions for all 4 subjects (`it3190`, `it3180`, `it3120`, `it3100`),
 * audits all key screens across desktop/mobile + light/dark themes,
 * and captures ZERO-PII BEFORE screenshots into `docs/v1.3/rc2/screenshots/before/`.
 */

import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { chromium } from '@playwright/test';

const ROOT = process.cwd();
const PORT = Number(process.env.RC2_AUDIT_PORT ?? 4183);
const BASE_URL = `http://127.0.0.1:${PORT}`;
const SCREENSHOT_DIR = path.join(ROOT, 'docs/v1.3/rc2/screenshots/before');
const METRICS_OUT = path.join(ROOT, '.extracted/rc2-before-metrics.json');

const SUBJECTS = ['it3190', 'it3180', 'it3120', 'it3100'];

fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
fs.mkdirSync(path.dirname(METRICS_OUT), { recursive: true });

function resolveChrome() {
  const macChrome = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
  if (fs.existsSync(macChrome)) return macChrome;
  return undefined;
}

async function waitForServer(url, timeoutMs = 20000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    try {
      const res = await fetch(url);
      if (res.ok) return;
    } catch {
      // retry
    }
    await new Promise((r) => setTimeout(r, 250));
  }
  throw new Error(`Preview server at ${url} did not start within ${timeoutMs}ms`);
}

function round1(n) {
  return typeof n === 'number' && Number.isFinite(n) ? Math.round(n * 10) / 10 : null;
}

async function setTheme(page, theme) {
  await page.evaluate((t) => {
    document.documentElement.dataset.theme = t;
    localStorage.setItem('exam-studio-theme', t);
  }, theme);
  await page.waitForTimeout(120);
}

async function waitForPracticeReady(page) {
  await page.waitForSelector('.es-qc', { timeout: 15000 });
  await page.waitForTimeout(200);
}

async function inspectViewportHealth(page, label) {
  return page.evaluate((lbl) => {
    const docEl = document.documentElement;
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const scrollW = docEl.scrollWidth;
    const overflowX = Math.max(0, scrollW - vw);

    // Check broken images
    const brokenImgs = [];
    for (const img of document.querySelectorAll('img')) {
      if (img.complete && img.naturalWidth === 0) {
        brokenImgs.push(img.getAttribute('src') || img.alt || 'unknown');
      }
    }

    // Check badges or elements overflowing their parent container
    const clippedBadges = [];
    for (const el of document.querySelectorAll('.ex-badge, .es-qc-type-pill, .es-pr-oop-quickchip')) {
      const r = el.getBoundingClientRect();
      const parent = el.parentElement;
      if (!parent || r.width === 0) continue;
      const pr = parent.getBoundingClientRect();
      if (r.right > pr.right + 4 || r.left < pr.left - 4) {
        clippedBadges.push({
          text: (el.textContent || '').trim().slice(0, 70),
          elRight: Math.round(r.right),
          parentRight: Math.round(pr.right),
          overflowPx: Math.round(r.right - pr.right),
        });
      }
    }

    // Check horizontal scroll wrappers that actually overflow
    const overflowingTables = [];
    for (const wrap of document.querySelectorAll('.table-scroll, .ex-history-table-wrap')) {
      if (wrap.scrollWidth > wrap.clientWidth + 4) {
        overflowingTables.push({
          className: wrap.className,
          clientWidth: wrap.clientWidth,
          scrollWidth: wrap.scrollWidth,
          overflowPx: wrap.scrollWidth - wrap.clientWidth,
        });
      }
    }

    return {
      label: lbl,
      vw,
      vh,
      scrollW,
      overflowX,
      brokenImgCount: brokenImgs.length,
      brokenImgs: brokenImgs.slice(0, 5),
      clippedBadges,
      overflowingTables,
    };
  }, label);
}

async function measureActionBarDrift(page, subjectId, viewport, transitions = 20) {
  await page.setViewportSize(viewport);
  await page.goto(`${BASE_URL}/subject/${subjectId}/practice?status=ALL`, {
    waitUntil: 'networkidle',
  });
  await waitForPracticeReady(page);
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.waitForTimeout(100);

  const samples = [];
  for (let i = 0; i < transitions; i++) {
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.waitForTimeout(60);

    const m = await page.evaluate(() => {
      const primaryBtn =
        document.querySelector('.es-pr-actions button[aria-label="Kiểm tra đáp án"]') ||
        document.querySelector('.es-pr-actions button[aria-label^="Đối chiếu barem"]') ||
        document.querySelector('.es-pr-actions .es-pr-actions-group--end button:last-child');
      const nextBtn = document.querySelector('.es-pr-actions button[aria-label="Câu tiếp"]');
      const actionBar = document.querySelector('.es-pr-actions');
      const col = document.querySelector('.es-pr-stage .es-pr-column');
      const qc = document.querySelector('.es-qc');
      const counter = document.querySelector('.es-pr-counter')?.textContent?.trim() || '';
      const qHasCode = Boolean(document.querySelector('.es-qc pre, .es-code-block'));
      const qHasFigure = Boolean(document.querySelector('.es-qc img'));
      const qType = document.querySelector('[data-short-answer]')
        ? 'short_answer'
        : document.querySelector('[data-written-answer], .es-written')
          ? 'written_code'
          : 'choice';
      const isWide = Boolean(col?.classList.contains('es-pr-column--wide'));

      const pb = primaryBtn?.getBoundingClientRect();
      const nb = nextBtn?.getBoundingClientRect();
      const ab = actionBar?.getBoundingClientRect();
      const cb = col?.getBoundingClientRect();
      const qb = qc?.getBoundingClientRect();

      return {
        counter,
        qType,
        qHasCode,
        qHasFigure,
        isWide,
        actionPosition: actionBar ? getComputedStyle(actionBar).position : null,
        colWidth: cb ? Math.round(cb.width * 10) / 10 : null,
        qcHeight: qb ? Math.round(qb.height * 10) / 10 : null,
        primaryBtn: pb
          ? {
              x: Math.round(pb.x * 10) / 10,
              y: Math.round(pb.y * 10) / 10,
              width: Math.round(pb.width * 10) / 10,
              height: Math.round(pb.height * 10) / 10,
              bottom: Math.round(pb.bottom * 10) / 10,
              belowFold: pb.bottom > window.innerHeight,
            }
          : null,
        nextBtn: nb
          ? {
              x: Math.round(nb.x * 10) / 10,
              y: Math.round(nb.y * 10) / 10,
              width: Math.round(nb.width * 10) / 10,
              height: Math.round(nb.height * 10) / 10,
            }
          : null,
        actionBar: ab
          ? {
              x: Math.round(ab.x * 10) / 10,
              y: Math.round(ab.y * 10) / 10,
              width: Math.round(ab.width * 10) / 10,
              height: Math.round(ab.height * 10) / 10,
            }
          : null,
      };
    });

    samples.push({ step: i + 1, ...m });

    const nextLocator = page.locator('.es-pr-actions button[aria-label="Câu tiếp"]');
    const isDisabled = await nextLocator.isDisabled().catch(() => true);
    if (isDisabled) break;
    await nextLocator.click({ force: true });
    await page.waitForTimeout(90);
  }

  const valid = samples.filter((s) => s.primaryBtn);
  const xs = valid.map((s) => s.primaryBtn.x);
  const ys = valid.map((s) => s.primaryBtn.y);
  const nextXs = valid.filter((s) => s.nextBtn).map((s) => s.nextBtn.x);
  const nextYs = valid.filter((s) => s.nextBtn).map((s) => s.nextBtn.y);
  const colWidths = [...new Set(valid.map((s) => s.colWidth).filter((v) => v !== null))];

  let maxStepDeltaX = 0;
  let maxStepDeltaY = 0;
  let xJumpCount = 0;
  let yJumpCount = 0;
  for (let i = 1; i < valid.length; i++) {
    const dx = Math.abs(valid[i].primaryBtn.x - valid[i - 1].primaryBtn.x);
    const dy = Math.abs(valid[i].primaryBtn.y - valid[i - 1].primaryBtn.y);
    if (dx > maxStepDeltaX) maxStepDeltaX = dx;
    if (dy > maxStepDeltaY) maxStepDeltaY = dy;
    if (dx > 2) xJumpCount++;
    if (dy > 2) yJumpCount++;
  }

  return {
    subjectId,
    viewport,
    totalSamples: valid.length,
    actionPosition: valid[0]?.actionPosition ?? null,
    colWidths,
    primaryBtn: {
      minX: round1(Math.min(...xs)),
      maxX: round1(Math.max(...xs)),
      rangeX: round1(Math.max(...xs) - Math.min(...xs)),
      minY: round1(Math.min(...ys)),
      maxY: round1(Math.max(...ys)),
      rangeY: round1(Math.max(...ys) - Math.min(...ys)),
      maxStepDeltaX: round1(maxStepDeltaX),
      maxStepDeltaY: round1(maxStepDeltaY),
      xJumpCount,
      yJumpCount,
      belowFoldCount: valid.filter((s) => s.primaryBtn.belowFold).length,
    },
    nextBtn: {
      minX: round1(Math.min(...nextXs)),
      maxX: round1(Math.max(...nextXs)),
      rangeX: round1(Math.max(...nextXs) - Math.min(...nextXs)),
      minY: round1(Math.min(...nextYs)),
      maxY: round1(Math.max(...nextYs)),
      rangeY: round1(Math.max(...nextYs) - Math.min(...nextYs)),
    },
    samples,
  };
}

async function main() {
  console.log(`Starting vite preview on port ${PORT}...`);
  const server = spawn(
    'npx',
    ['vite', 'preview', '--host', '127.0.0.1', '--port', String(PORT), '--strictPort'],
    { cwd: ROOT, stdio: ['ignore', 'pipe', 'pipe'] },
  );

  server.stdout.on('data', () => {});
  server.stderr.on('data', () => {});

  const consoleErrors = [];
  const pageErrors = [];
  const failedRequests = [];

  let browser;
  try {
    await waitForServer(BASE_URL);
    console.log('Preview server ready.');

    const executablePath = resolveChrome();
    browser = await chromium.launch({
      headless: true,
      executablePath,
    });

    const context = await browser.newContext({
      viewport: { width: 1440, height: 900 },
      locale: 'vi-VN',
    });
    const page = await context.newPage();

    page.on('console', (msg) => {
      if (msg.type() === 'error') {
        consoleErrors.push({ url: page.url(), text: msg.text() });
      }
    });
    page.on('pageerror', (err) => {
      pageErrors.push({ url: page.url(), text: String(err) });
    });
    page.on('response', (res) => {
      if (res.status() >= 400 && !res.url().includes('/api/')) {
        failedRequests.push({
          pageUrl: page.url(),
          url: res.url(),
          status: res.status(),
        });
      }
    });

    const report = {
      timestamp: new Date().toISOString(),
      baseURL: BASE_URL,
      driftMeasurements: {},
      quickbarAudit: null,
      breakpoint960Audit: null,
      duplicateToastRepro: null,
      screenAudits: [],
      screenshots: [],
      consoleErrors: [],
      pageErrors: [],
      failedRequests: [],
    };

    const snap = async (filename, opts = {}) => {
      const fullPath = path.join(SCREENSHOT_DIR, filename);
      await page.screenshot({ path: fullPath, fullPage: Boolean(opts.fullPage) });
      report.screenshots.push(filename);
      console.log(`  [shot] ${filename}`);
    };

    // 1. HOME DESKTOP LIGHT + DARK + MOBILE
    console.log('1. Auditing Home...');
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto(`${BASE_URL}/`, { waitUntil: 'networkidle' });
    await page.waitForTimeout(300);
    await setTheme(page, 'light');
    report.screenAudits.push(await inspectViewportHealth(page, 'home-desktop-1440-light'));
    await snap('01-home-desktop-1440-light.png');

    await setTheme(page, 'dark');
    report.screenAudits.push(await inspectViewportHealth(page, 'home-desktop-1440-dark'));
    await snap('03-home-desktop-1440-dark.png');

    await setTheme(page, 'light');
    await page.setViewportSize({ width: 390, height: 844 });
    await page.waitForTimeout(200);
    report.screenAudits.push(await inspectViewportHealth(page, 'home-mobile-390-light'));
    await snap('02-home-mobile-390-light.png');

    await page.setViewportSize({ width: 360, height: 800 });
    await page.waitForTimeout(150);
    report.screenAudits.push(await inspectViewportHealth(page, 'home-mobile-360-light'));

    // 2. PRACTICE ACTION-BAR DRIFT MEASUREMENTS ACROSS ALL 4 SUBJECTS (20 transitions each)
    console.log('2. Measuring Primary Action Button Drift across all 4 subjects (1440x900)...');
    for (const subj of SUBJECTS) {
      const m = await measureActionBarDrift(page, subj, { width: 1440, height: 900 }, 20);
      report.driftMeasurements[`${subj}_1440x900`] = m;
      console.log(
        `  [${subj} 1440x900] rangeX=${m.primaryBtn.rangeX}px, rangeY=${m.primaryBtn.rangeY}px, belowFold=${m.primaryBtn.belowFoldCount}/${m.totalSamples}, colWidths=${JSON.stringify(m.colWidths)}`,
      );
    }

    // Also measure IT3100 at 1280x800, 1024x768, and 390x844 (mobile baseline contract!)
    for (const vp of [
      { width: 1280, height: 800 },
      { width: 1024, height: 768 },
      { width: 390, height: 844 },
    ]) {
      const m = await measureActionBarDrift(page, 'it3100', vp, 20);
      report.driftMeasurements[`it3100_${vp.width}x${vp.height}`] = m;
      console.log(
        `  [it3100 ${vp.width}x${vp.height}] pos=${m.actionPosition} rangeX=${m.primaryBtn.rangeX}px, rangeY=${m.primaryBtn.rangeY}px, belowFold=${m.primaryBtn.belowFoldCount}/${m.totalSamples}`,
      );
    }

    // 3. MEASURE 960px BREAKPOINT MISMATCH (layout.css 959px vs practice.css 960px)
    console.log('3. Checking 960px exact breakpoint mismatch...');
    await page.setViewportSize({ width: 960, height: 800 });
    await page.goto(`${BASE_URL}/subject/it3100/practice`, { waitUntil: 'networkidle' });
    await waitForPracticeReady(page);
    report.breakpoint960Audit = await page.evaluate(() => {
      const sidebar = document.querySelector('.es-sidebar');
      const mobileNav = document.querySelector('.es-mobile-nav');
      const actions = document.querySelector('.es-pr-actions');
      const sbRect = sidebar?.getBoundingClientRect();
      const actRect = actions?.getBoundingClientRect();
      return {
        viewportWidth: window.innerWidth,
        sidebarVisible: sidebar ? getComputedStyle(sidebar).display !== 'none' : false,
        sidebarRight: sbRect ? Math.round(sbRect.right) : null,
        mobileNavVisible: mobileNav ? getComputedStyle(mobileNav).display !== 'none' : false,
        actionsPosition: actions ? getComputedStyle(actions).position : null,
        actionsLeft: actRect ? Math.round(actRect.left) : null,
        actionsBottomGap: actRect ? Math.round(window.innerHeight - actRect.bottom) : null,
        overlapsSidebar: Boolean(
          sidebar &&
            getComputedStyle(sidebar).display !== 'none' &&
            actions &&
            getComputedStyle(actions).position === 'fixed' &&
            actRect &&
            sbRect &&
            actRect.left < sbRect.right,
        ),
      };
    });
    console.log('  [960px audit]', JSON.stringify(report.breakpoint960Audit));

    // 4. CAPTURE PRACTICE BEFORE SCREENSHOTS ACROSS ALL 4 SUBJECTS + KEY STATES
    console.log('4. Capturing Practice BEFORE screenshots...');
    await page.setViewportSize({ width: 1440, height: 900 });
    await setTheme(page, 'light');

    for (const [subj, fname] of [
      ['it3190', '04-it3190-practice-desktop-1440.png'],
      ['it3180', '05-it3180-practice-desktop-1440.png'],
      ['it3120', '06-it3120-practice-desktop-1440.png'],
    ]) {
      await page.goto(`${BASE_URL}/subject/${subj}/practice`, { waitUntil: 'networkidle' });
      await waitForPracticeReady(page);
      report.screenAudits.push(await inspectViewportHealth(page, `${subj}-practice-1440`));
      await snap(fname);
    }

    // IT3100 Quickbar vertical tower audit + screenshot
    await page.goto(`${BASE_URL}/subject/it3100/practice`, { waitUntil: 'networkidle' });
    await waitForPracticeReady(page);
    report.quickbarAudit = await page.evaluate(() => {
      const bar = document.querySelector('.es-pr-oop-quickbar');
      if (!bar) return null;
      const r = bar.getBoundingClientRect();
      const cs = getComputedStyle(bar);
      const chips = Array.from(bar.querySelectorAll('.es-pr-oop-quickchip'));
      const distinctYs = new Set(chips.map((c) => Math.round(c.getBoundingClientRect().y)));
      return {
        className: bar.className,
        flexDirection: cs.flexDirection,
        heightPx: Math.round(r.height),
        widthPx: Math.round(r.width),
        chipCount: chips.length,
        rowCount: distinctYs.size,
      };
    });
    console.log('  [quickbar audit]', JSON.stringify(report.quickbarAudit));
    report.screenAudits.push(await inspectViewportHealth(page, 'it3100-practice-1440'));
    await snap('07-it3100-practice-desktop-1440-quickbar-tower.png');

    // Short theory question vs Long code question (action bar position comparison)
    await page.goto(`${BASE_URL}/subject/it3100/practice?focus=theory&type=single_choice`, {
      waitUntil: 'networkidle',
    });
    await waitForPracticeReady(page);
    await page.evaluate(() => {
      const qc = document.querySelector('.es-qc');
      if (qc) qc.scrollIntoView({ block: 'start' });
    });
    await page.waitForTimeout(120);
    await snap('08-it3100-practice-short-q-actionbar.png');

    await page.goto(`${BASE_URL}/subject/it3100/practice?focus=code&type=single_choice`, {
      waitUntil: 'networkidle',
    });
    await waitForPracticeReady(page);
    await page.evaluate(() => {
      const qc = document.querySelector('.es-qc');
      if (qc) qc.scrollIntoView({ block: 'start' });
    });
    await page.waitForTimeout(120);
    await snap('09-it3100-practice-long-code-q-actionbar.png');

    // Multiple choice
    await page.goto(`${BASE_URL}/subject/it3100/practice?type=multiple_choice`, {
      waitUntil: 'networkidle',
    });
    await waitForPracticeReady(page);
    await page.evaluate(() => {
      const qc = document.querySelector('.es-qc');
      if (qc) qc.scrollIntoView({ block: 'start' });
    });
    await page.waitForTimeout(120);
    await snap('10-it3100-practice-multiple-choice.png');

    // Short answer + Enter double-submit duplicate toast repro + expanded explanation!
    await page.goto(`${BASE_URL}/subject/it3100/practice?type=short_answer`, {
      waitUntil: 'networkidle',
    });
    await waitForPracticeReady(page);
    // Find a single-line short answer input to test Enter twice
    for (let step = 0; step < 5; step++) {
      const inp = page.locator('input.es-short-ans__input');
      if ((await inp.count()) > 0) {
        await inp.fill('wrong_answer_test');
        await inp.press('Enter');
        await page.waitForTimeout(300);
        await inp.press('Enter');
        await page.waitForTimeout(300);
        report.duplicateToastRepro = await page.evaluate(() => {
          const mistakeToasts = Array.from(document.querySelectorAll('*')).filter(
            (el) =>
              el.children.length === 0 &&
              (el.textContent || '').trim() === 'Đã ghi vào Sổ tay lỗi sai',
          );
          return {
            mistakeToastTitleCount: mistakeToasts.length,
            inputStillEnabled: !document.querySelector('input.es-short-ans__input')?.disabled,
            shortcutBarText:
              document.querySelector('.es-pr-shortcuts-bar')?.textContent?.trim() || '',
          };
        });
        console.log('  [duplicate toast repro]', JSON.stringify(report.duplicateToastRepro));
        await page.evaluate(() => {
          const qc = document.querySelector('.es-qc');
          if (qc) qc.scrollIntoView({ block: 'start' });
        });
        await page.waitForTimeout(120);
        await snap('11-it3100-practice-short-answer-expanded-expl.png');
        break;
      }
      await page.locator('.es-pr-actions button[aria-label="Câu tiếp"]').click({ force: true });
      await page.waitForTimeout(150);
    }

    // Written code
    await page.goto(`${BASE_URL}/subject/it3100/practice?type=written_code`, {
      waitUntil: 'networkidle',
    });
    await waitForPracticeReady(page);
    await page.evaluate(() => {
      const qc = document.querySelector('.es-qc');
      if (qc) qc.scrollIntoView({ block: 'start' });
    });
    await page.waitForTimeout(120);
    await snap('12-it3100-practice-written-code.png');

    // Split pane PDF unavailable state (click Xem đề gốc / Xem tài liệu gốc)
    await page.goto(`${BASE_URL}/subject/it3100/practice?type=short_answer`, {
      waitUntil: 'networkidle',
    });
    await waitForPracticeReady(page);
    const srcBtn = page.locator('.es-qc button', { hasText: /Xem đề gốc|Xem tài liệu gốc/i }).first();
    if ((await srcBtn.count()) > 0) {
      await srcBtn.click();
      await page.waitForTimeout(350);
      report.screenAudits.push(await inspectViewportHealth(page, 'it3100-practice-split-pane'));
      await snap('13-it3100-practice-split-pane-unavailable-pdf.png');
      // Close split pane
      const closeBtn = page.locator('.es-sv-pane button[aria-label*="Đóng"]').first();
      if ((await closeBtn.count()) > 0) await closeBtn.click();
    }

    // Dark mode Practice
    await setTheme(page, 'dark');
    await page.goto(`${BASE_URL}/subject/it3100/practice?focus=code`, {
      waitUntil: 'networkidle',
    });
    await waitForPracticeReady(page);
    await page.evaluate(() => {
      const qc = document.querySelector('.es-qc');
      if (qc) qc.scrollIntoView({ block: 'start' });
    });
    await page.waitForTimeout(150);
    report.screenAudits.push(await inspectViewportHealth(page, 'it3100-practice-dark-1440'));
    await snap('14-it3100-practice-dark-1440.png');
    await setTheme(page, 'light');

    // Narrow Desktop 1024x768 Practice
    await page.setViewportSize({ width: 1024, height: 768 });
    await page.goto(`${BASE_URL}/subject/it3100/practice?focus=code`, {
      waitUntil: 'networkidle',
    });
    await waitForPracticeReady(page);
    report.screenAudits.push(await inspectViewportHealth(page, 'it3100-practice-1024x768'));
    await snap('15-it3100-practice-narrow-1024.png');

    // Mobile 390x844 Practice
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(`${BASE_URL}/subject/it3100/practice?focus=code`, {
      waitUntil: 'networkidle',
    });
    await waitForPracticeReady(page);
    report.screenAudits.push(await inspectViewportHealth(page, 'it3100-practice-mobile-390'));
    await snap('16-it3100-practice-mobile-390.png');

    // 5. ORIGINAL EXAMS + MOCK EXAM SETUP + MOCK EXAM RUNNER + RESULTS + HISTORY OVERFLOW
    console.log('5. Auditing Original Exams & Mock Exam flow...');
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto(`${BASE_URL}/subject/it3100/exams`, { waitUntil: 'networkidle' });
    await page.waitForTimeout(300);
    report.screenAudits.push(await inspectViewportHealth(page, 'it3100-original-exams-1440'));
    await snap('17-it3100-original-exams-semester-sort.png');

    // Start a mock exam (HUST Exercise Deck — has 10 written self-check questions -> reproduces clipped badge!)
    await page.goto(`${BASE_URL}/subject/it3100/mock`, { waitUntil: 'networkidle' });
    await page.waitForTimeout(300);
    const byOriginalTab = page.locator('button[role="tab"]', { hasText: /Thi thử theo đề thật/i });
    if ((await byOriginalTab.count()) > 0) {
      await byOriginalTab.click();
      await page.waitForTimeout(200);
    }
    const exerciseDeckItem = page.locator('button, .ex-picker-item', {
      hasText: /HUST Exercise Deck/i,
    }).first();
    if ((await exerciseDeckItem.count()) > 0) {
      await exerciseDeckItem.click();
      await page.waitForTimeout(150);
    }
    const startBtn = page.locator('button', { hasText: /Bắt đầu thi thử/i }).first();
    if ((await startBtn.count()) > 0) {
      await startBtn.click();
      await page.waitForSelector('.ex-runner, .es-qc', { timeout: 10000 });
      await page.waitForTimeout(250);
      report.screenAudits.push(await inspectViewportHealth(page, 'it3100-mock-runner-1440'));

      // Answer 1 option and submit so we see Exam Results + History Table!
      const optBtn = page.locator('.es-qc-option-trigger').first();
      if ((await optBtn.count()) > 0) await optBtn.click();
      await page.waitForTimeout(120);
      const submitBtn = page.locator('button', { hasText: /Nộp bài/i }).first();
      if ((await submitBtn.count()) > 0) {
        await submitBtn.click();
        await page.waitForTimeout(200);
        const confirmSubmit = page.locator('button', { hasText: /Xác nhận nộp bài/i }).first();
        if ((await confirmSubmit.count()) > 0) {
          await confirmSubmit.click();
          await page.waitForSelector('.ex-score-dial', { timeout: 10000 });
          await page.waitForTimeout(300);
          report.screenAudits.push(await inspectViewportHealth(page, 'it3100-mock-results-1440'));
          await snap('18-it3100-mock-exam-results-clipped-badge.png');
        }
      }
    }

    // Return to Mock Exam setup page to capture History Table overflow!
    await page.goto(`${BASE_URL}/subject/it3100/mock`, { waitUntil: 'networkidle' });
    await page.waitForTimeout(300);
    await page.evaluate(() => {
      const tbl = document.querySelector('.ex-history-table-wrap');
      if (tbl) tbl.scrollIntoView({ block: 'center' });
    });
    await page.waitForTimeout(150);
    report.screenAudits.push(await inspectViewportHealth(page, 'it3100-mock-history-1440'));
    await snap('19-it3100-mock-exam-history-table-overflow.png');

    // 6. MATERIAL LIBRARY (IT3100 + IT3190), FLASHCARDS, CHEAT SHEET, OVERVIEW, ROADMAP, KNOWLEDGE, MISTAKES, SETTINGS
    console.log('6. Auditing Library, Flashcards, Cheat Sheet, Settings, and remaining screens...');
    await page.goto(`${BASE_URL}/subject/it3100/library`, { waitUntil: 'networkidle' });
    await page.waitForTimeout(250);
    report.screenAudits.push(await inspectViewportHealth(page, 'it3100-library-1440'));
    await snap('20-it3100-library-materials.png');

    await page.goto(`${BASE_URL}/subject/it3190/library`, { waitUntil: 'networkidle' });
    await page.waitForTimeout(250);
    report.screenAudits.push(await inspectViewportHealth(page, 'it3190-library-1440'));
    await snap('21-it3190-library-materials.png');

    await page.goto(`${BASE_URL}/subject/it3100/flashcards`, { waitUntil: 'networkidle' });
    await page.waitForTimeout(250);
    report.screenAudits.push(await inspectViewportHealth(page, 'it3100-flashcards-1440'));
    await snap('22-it3100-flashcards-desktop.png');

    await page.goto(`${BASE_URL}/subject/it3100/cheatsheet`, { waitUntil: 'networkidle' });
    await page.waitForTimeout(250);
    report.screenAudits.push(await inspectViewportHealth(page, 'it3100-cheatsheet-1440'));
    await snap('23-it3100-cheatsheet-desktop.png');

    await page.goto(`${BASE_URL}/settings`, { waitUntil: 'networkidle' });
    await page.waitForTimeout(250);
    report.screenAudits.push(await inspectViewportHealth(page, 'settings-1440'));
    await snap('24-settings-account-desktop.png');

    // Sweep remaining routes across all 4 subjects on desktop 1440, 1024, and mobile 390
    const extraRoutes = [
      '/subject/it3190',
      '/subject/it3180',
      '/subject/it3120',
      '/subject/it3100',
      '/subject/it3190/roadmap',
      '/subject/it3100/roadmap',
      '/subject/it3190/knowledge',
      '/subject/it3100/knowledge',
      '/subject/it3100/mistakes',
      '/subject/it3100/bookmarks',
      '/subject/it3100/stats',
      '/subject/it3180/exams',
      '/subject/it3120/exams',
      '/subject/it3190/exams',
    ];
    for (const r of extraRoutes) {
      await page.setViewportSize({ width: 1440, height: 900 });
      await page.goto(`${BASE_URL}${r}`, { waitUntil: 'networkidle' });
      await page.waitForTimeout(150);
      report.screenAudits.push(await inspectViewportHealth(page, `${r}@1440`));
    }

    // Mobile 390x844 sweep on key routes
    const mobileRoutes = [
      '/subject/it3100',
      '/subject/it3100/exams',
      '/subject/it3100/mock',
      '/subject/it3100/flashcards',
      '/subject/it3100/cheatsheet',
      '/subject/it3100/mistakes',
      '/subject/it3100/library',
      '/settings',
    ];
    await page.setViewportSize({ width: 390, height: 844 });
    for (const r of mobileRoutes) {
      await page.goto(`${BASE_URL}${r}`, { waitUntil: 'networkidle' });
      await page.waitForTimeout(150);
      report.screenAudits.push(await inspectViewportHealth(page, `${r}@390`));
    }

    report.consoleErrors = consoleErrors;
    report.pageErrors = pageErrors;
    report.failedRequests = failedRequests;

    fs.writeFileSync(METRICS_OUT, JSON.stringify(report, null, 2), 'utf8');
    console.log(`\nAudit complete! Metrics saved to ${METRICS_OUT}`);
    console.log(
      `Summary: screenshots=${report.screenshots.length}, consoleErrors=${consoleErrors.length}, pageErrors=${pageErrors.length}, failedRequests=${failedRequests.length}`,
    );
  } finally {
    if (browser) await browser.close();
    server.kill('SIGTERM');
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
