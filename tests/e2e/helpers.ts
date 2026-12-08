import fs from 'node:fs';
import path from 'node:path';
import {
  expect,
  type APIRequestContext,
  type Locator,
  type Page,
  type Response,
} from '@playwright/test';

export type SubjectId = 'it3190' | 'it3180' | 'it3120';
export const SUBJECT_IDS: readonly SubjectId[] = ['it3190', 'it3180', 'it3120'] as const;

export const MANDATORY_SCREENSHOT_DIR = path.resolve(
  process.cwd(),
  'docs/evidence/screenshots',
);

/**
 * Exact 18 mandatory screenshot filenames matching `scripts/pack_handover.mjs`.
 */
export const MANDATORY_SCREENSHOT_FILES = {
  hubLight: '01-hub-desktop-light.png',
  hubDark: '02-hub-desktop-dark.png',
  overviewIt3190: '03-subject-it3190-overview.png',
  overviewIt3180: '04-subject-it3180-overview.png',
  overviewIt3120: '05-subject-it3120-overview.png',
  roadmapCoverage: '06-roadmap-coverage.png',
  theoryKatexLesson: '07-theory-katex-lesson.png',
  figureDiagramZoom: '08-figure-diagram-zoom.png',
  cheatSheetPrint: '09-cheat-sheet-print.png',
  flashcardsActive: '10-flashcards-active.png',
  practiceVerifiedHint: '11-practice-verified-hint.png',
  practiceConflictingHonest: '12-practice-conflicting-honest.png',
  mockExamActive: '13-mock-exam-active.png',
  mockExamReport: '14-mock-exam-report.png',
  originalExamViewer: '15-original-exam-viewer.png',
  pdfDocumentViewer: '16-pdf-document-viewer.png',
  localCustomPdfIndexedDb: '17-local-custom-pdf-indexeddb.png',
  mistakesBackupMobile: '18-mistakes-backup-mobile.png',
} as const;

export interface PackQuestionLite {
  id: string;
  subjectId: SubjectId;
  chapterId: string;
  topicId: string;
  questionType: 'single_choice' | 'multiple_choice' | 'true_false';
  stem: string;
  sharedContextId?: string;
  options: Array<{
    id: string;
    label: string;
    text: string;
    figureId?: string;
  }>;
  correctOptionIds: string[];
  verificationStatus: 'VERIFIED' | 'PROVISIONAL' | 'CONFLICTING' | 'UNVERIFIED';
  hints: Array<{ level: 1 | 2 | 3; title: string; content: string }>;
  figureRefs: Array<{
    id: string;
    src: string;
    alt: string;
    kind: string;
  }>;
  sourceRefs: Array<{
    materialId: string;
    pdfPage?: number;
  }>;
  answerProvenance?: {
    competingAnswers?: Array<{
      optionIds: string[];
      sourceLabel: string;
      rationale: string;
    }>;
  };
}

export interface PackLessonLite {
  id: string;
  subjectId: SubjectId;
  title: string;
  formulas: Array<{ name: string; latex: string }>;
  diagrams: Array<{ id: string; src: string; alt: string; kind: string }>;
  sourceRefs: Array<{ materialId: string; pdfPage?: number }>;
}

export interface PackExamLite {
  id: string;
  subjectId: SubjectId;
  title: string;
  semester: string;
  actualQuestionCount: number;
  sourceMaterialId: string;
  questionOrder: string[];
}

export interface PackMaterialLite {
  materialId: string;
  subjectId: SubjectId;
  displayTitle: string;
  extension: string;
  mimeType: string;
  publicationStatus: string;
  pageCount: number | null;
  relativePath?: string;
}

export interface RuntimeIssueCollector {
  readonly consoleErrors: string[];
  readonly pageErrors: string[];
  readonly failedRequests: string[];
  readonly httpErrors: string[];
  assertClean: (contextLabel?: string) => void;
  reset: () => void;
  dispose: () => void;
}

const DISPLAY_MATH_RE = /\$\$[\s\S]+?\$\$/;
const INLINE_MATH_RE = /(^|[^\\$])\$(?!\s*\d+(?:[.,]\d+)?(?:\s|$|[.,;:!?)]))([^$\n]+?)\$(?!\$)/;

export function hasMathMarkup(text: string): boolean {
  return DISPLAY_MATH_RE.test(text) || INLINE_MATH_RE.test(text);
}

/**
 * Attaches console error, uncaught pageerror, network requestfailed, and HTTP >= 400
 * asset failure listeners to a Playwright `Page`.
 *
 * Optionally accepts URL regexes to ignore (e.g. intentionally probed optional PDF routes).
 */
export function attachRuntimeIssueCollector(
  page: Page,
  options: { ignoreUrlPatterns?: readonly RegExp[] } = {},
): RuntimeIssueCollector {
  const ignorePatterns = options.ignoreUrlPatterns ?? [];
  const consoleErrors: string[] = [];
  const pageErrors: string[] = [];
  const failedRequests: string[] = [];
  const httpErrors: string[] = [];

  const isIgnoredUrl = (url: string): boolean =>
    ignorePatterns.some((pattern) => pattern.test(url));

  const onConsole = (msg: { type: () => string; text: () => string; location: () => { url?: string } }) => {
    if (msg.type() !== 'error') return;
    const locUrl = msg.location().url ?? '';
    if (locUrl && isIgnoredUrl(locUrl)) return;
    const text = msg.text();
    // Ignore benign network 404 console log when its URL is explicitly allowlisted.
    if (ignorePatterns.length > 0 && /Failed to load resource.*404/.test(text)) {
      return;
    }
    consoleErrors.push(text);
  };

  const onPageError = (err: Error) => {
    pageErrors.push(`${err.name}: ${err.message}`);
  };

  const onRequestFailed = (req: { url: () => string; failure: () => { errorText: string } | null }) => {
    const url = req.url();
    if (isIgnoredUrl(url)) return;
    const reason = req.failure()?.errorText ?? 'unknown failure';
    // Ignore navigation/shard aborts initiated cleanly by AbortController on fast route switch (REG-003).
    if (reason.includes('ERR_ABORTED')) return;
    failedRequests.push(`${url} (${reason})`);
  };

  const onResponse = (res: Response) => {
    const status = res.status();
    if (status < 400) return;
    const url = res.url();
    if (isIgnoredUrl(url)) return;
    httpErrors.push(`HTTP ${status} ${url}`);
  };

  page.on('console', onConsole);
  page.on('pageerror', onPageError);
  page.on('requestfailed', onRequestFailed);
  page.on('response', onResponse);

  return {
    consoleErrors,
    pageErrors,
    failedRequests,
    httpErrors,
    assertClean(contextLabel = 'page session') {
      const problems: string[] = [];
      if (consoleErrors.length > 0) {
        problems.push(`Console errors (${consoleErrors.length}):\n  - ${consoleErrors.join('\n  - ')}`);
      }
      if (pageErrors.length > 0) {
        problems.push(`Uncaught page errors (${pageErrors.length}):\n  - ${pageErrors.join('\n  - ')}`);
      }
      if (failedRequests.length > 0) {
        problems.push(`Failed requests (${failedRequests.length}):\n  - ${failedRequests.join('\n  - ')}`);
      }
      if (httpErrors.length > 0) {
        problems.push(`HTTP >= 400 responses (${httpErrors.length}):\n  - ${httpErrors.join('\n  - ')}`);
      }
      expect(problems, `Unexpected runtime errors during ${contextLabel}`).toEqual([]);
    },
    reset() {
      consoleErrors.length = 0;
      pageErrors.length = 0;
      failedRequests.length = 0;
      httpErrors.length = 0;
    },
    dispose() {
      page.off('console', onConsole);
      page.off('pageerror', onPageError);
      page.off('requestfailed', onRequestFailed);
      page.off('response', onResponse);
    },
  };
}

/**
 * Deletes the app's Dexie IndexedDB database (`exam_studio_v1`) and clears Web Storage.
 * Safe to invoke before navigating or right after loading origin `/`.
 */
export async function clearClientStorage(page: Page): Promise<void> {
  if (!page.url().startsWith('http')) {
    await page.goto('/', { waitUntil: 'domcontentloaded' });
  }
  await page.evaluate(async () => {
    localStorage.clear();
    sessionStorage.clear();
    const deleteDb = (name: string) =>
      new Promise<void>((resolve) => {
        const req = indexedDB.deleteDatabase(name);
        req.onsuccess = () => resolve();
        req.onerror = () => resolve();
        req.onblocked = () => resolve();
      });
    await deleteDb('exam_studio_v1');
    if (typeof indexedDB.databases === 'function') {
      const dbs = await indexedDB.databases().catch(() => []);
      for (const info of dbs) {
        if (info.name && info.name !== 'exam_studio_v1') {
          await deleteDb(info.name);
        }
      }
    }
  });
}

/**
 * Waits for web fonts, primary `h1` heading, and active loading skeletons to settle.
 * Strictly event-driven (no arbitrary fixed `sleep`, per `REG-022`).
 */
export async function waitForAppReady(page: Page): Promise<void> {
  await page.waitForLoadState('domcontentloaded');
  await expect(page.locator('#main-content, main').first()).toBeVisible();
  await page.evaluate(async () => {
    if (document.fonts && typeof document.fonts.ready?.then === 'function') {
      await document.fonts.ready;
    }
  });
  // Wait for any busy skeleton indicators to disappear if present.
  const busySkeletons = page.locator('[aria-busy="true"].es-skeleton, .es-skeleton[role="status"]');
  const count = await busySkeletons.count();
  if (count > 0) {
    await expect(busySkeletons.first()).toBeHidden({ timeout: 15_000 });
  }
}

/**
 * Switches theme cleanly via the UI (`SettingsPage` radio or `ThemeToggle` button),
 * then verifies `<html data-theme="light|dark">`.
 */
export async function setThemeViaSettings(
  page: Page,
  target: 'light' | 'dark',
): Promise<void> {
  await page.goto('/settings', { waitUntil: 'domcontentloaded' });
  await waitForAppReady(page);
  const labelPattern = target === 'dark' ? /Tối/i : /Sáng/i;
  const radioGroup = page.getByRole('radiogroup', { name: /Chọn giao diện hiển thị/i });
  await expect(radioGroup).toBeVisible();
  await radioGroup.getByRole('radio', { name: labelPattern }).click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', target);
  await expect
    .poll(async () => {
      const rec = await readIndexedDbRecord<{ theme?: string }>(
        page,
        'appSettings',
        'singleton',
      );
      return rec?.theme ?? null;
    })
    .toBe(target);
}

/**
 * Toggles theme in-place using the sidebar/topbar `ThemeToggle` cycle control until
 * `<html data-theme>` equals `target` (max 3 clicks: light -> dark -> system).
 */
export async function setThemeViaToggle(
  page: Page,
  target: 'light' | 'dark',
): Promise<void> {
  const html = page.locator('html');
  const current = await html.getAttribute('data-theme');
  if (current === target) return;

  const radioGroup = page.getByRole('radiogroup', { name: /Chọn giao diện hiển thị/i });
  if ((await radioGroup.count()) > 0 && (await radioGroup.first().isVisible())) {
    const labelPattern = target === 'dark' ? /Tối/i : /Sáng/i;
    await radioGroup.first().getByRole('radio', { name: labelPattern }).click();
    await expect(html).toHaveAttribute('data-theme', target);
    return;
  }

  const cycleBtn = page.locator('button[data-theme-pref]:visible').first();
  await expect(cycleBtn).toBeVisible();
  for (let i = 0; i < 4; i += 1) {
    await cycleBtn.click();
    const resolved = await html.getAttribute('data-theme');
    if (resolved === target) break;
  }
  await expect(html).toHaveAttribute('data-theme', target);
}

/**
 * Verifies zero unwanted document-level horizontal overflow (`REG-007`).
 * Allows a 1px subpixel rounding tolerance.
 */
export async function assertNoHorizontalOverflow(
  page: Page,
  contextLabel: string,
  tolerancePx = 1,
): Promise<void> {
  const metrics = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
    innerWidth: window.innerWidth,
    bodyScrollWidth: document.body.scrollWidth,
  }));
  expect(
    metrics.scrollWidth,
    `Horizontal overflow detected on ${contextLabel}: scrollWidth=${metrics.scrollWidth} > innerWidth=${metrics.innerWidth} (clientWidth=${metrics.clientWidth}, bodyScrollWidth=${metrics.bodyScrollWidth})`,
  ).toBeLessThanOrEqual(metrics.innerWidth + tolerancePx);
}

/**
 * Verifies that `document.body` scroll lock counter (`esScrollLocks`) is cleanly cleared
 * and `overflow: hidden` is not stuck after closing modals/drawers/lightboxes (`REG-006`).
 */
export async function assertBodyScrollUnlocked(
  page: Page,
  contextLabel: string,
): Promise<void> {
  const lockState = await page.evaluate(() => ({
    overflow: document.body.style.overflow,
    computedOverflowY: getComputedStyle(document.body).overflowY,
    esScrollLocks: document.body.dataset.esScrollLocks ?? null,
  }));
  expect(
    lockState.esScrollLocks,
    `Stale body.dataset.esScrollLocks after ${contextLabel}`,
  ).toBeNull();
  expect(
    lockState.overflow,
    `Stuck inline body.style.overflow="hidden" after ${contextLabel}`,
  ).not.toBe('hidden');
}

/**
 * Fetches a subject pack shard JSON via Playwright `APIRequestContext`.
 * Returns `null` when the shard does not exist (`404`) so specs can report clear skips/messages.
 */
export async function fetchPackShard<T>(
  request: APIRequestContext,
  subjectId: SubjectId,
  shard: 'manifest' | 'chapters' | 'lessons' | 'questions' | 'exams' | 'cheatsheets' | 'flashcards' | 'materials' | 'contexts',
): Promise<T | null> {
  const res = await request.get(`/packs/${subjectId}/${shard}.json`);
  if (!res.ok()) return null;
  try {
    return (await res.json()) as T;
  } catch {
    return null;
  }
}

/**
 * Unwraps shard payloads whether serialized as a bare JSON array or `{ items: [...] }` / `{ <key>: [...] }`.
 */
export function extractArrayPayload<T>(raw: unknown, preferredKey: string): T[] {
  if (Array.isArray(raw)) return raw as T[];
  if (raw && typeof raw === 'object') {
    const obj = raw as Record<string, unknown>;
    const candidate = obj[preferredKey] ?? obj.items;
    if (Array.isArray(candidate)) return candidate as T[];
  }
  return [];
}

export async function loadSubjectQuestions(
  request: APIRequestContext,
  subjectId: SubjectId,
): Promise<PackQuestionLite[]> {
  const raw = await fetchPackShard<unknown>(request, subjectId, 'questions');
  return extractArrayPayload<PackQuestionLite>(raw, 'questions');
}

export async function loadSubjectLessons(
  request: APIRequestContext,
  subjectId: SubjectId,
): Promise<PackLessonLite[]> {
  const raw = await fetchPackShard<unknown>(request, subjectId, 'lessons');
  return extractArrayPayload<PackLessonLite>(raw, 'lessons');
}

export async function loadSubjectExams(
  request: APIRequestContext,
  subjectId: SubjectId,
): Promise<PackExamLite[]> {
  const raw = await fetchPackShard<unknown>(request, subjectId, 'exams');
  return extractArrayPayload<PackExamLite>(raw, 'exams');
}

export async function loadSubjectMaterials(
  request: APIRequestContext,
  subjectId: SubjectId,
): Promise<PackMaterialLite[]> {
  const raw = await fetchPackShard<unknown>(request, subjectId, 'materials');
  return extractArrayPayload<PackMaterialLite>(raw, 'materials');
}

/**
 * Finds the 0-based index of an option inside `question.options` given its `optionId`,
 * then returns the corresponding Playwright option trigger locator inside `QuestionCard`.
 */
export function getOptionButtonByIndex(page: Page, index: number): Locator {
  return page.locator('.es-qc-option-trigger').nth(index);
}

/**
 * Opens the mobile navigation drawer when viewport width is `< 960px`.
 * Returns `true` if drawer was opened.
 */
export async function openMobileNavIfNeeded(page: Page): Promise<boolean> {
  const menuBtn = page.getByRole('button', { name: 'Mở menu điều hướng' });
  if ((await menuBtn.count()) > 0 && (await menuBtn.first().isVisible())) {
    await menuBtn.first().click();
    await expect(
      page.getByRole('dialog', { name: /Menu điều hướng Exam Studio/i }),
    ).toBeVisible();
    return true;
  }
  return false;
}

/**
 * Builds a minimal, standards-compliant 2-page PDF binary in memory (`%PDF-1.4`).
 * Avoids storing any binary `.pdf` fixture inside the Git repository while allowing
 * authentic PDF.js rendering and IndexedDB local custom PDF upload E2E tests.
 */
export function buildSamplePdfBuffer(title = 'Exam Studio Local Sample Note'): Buffer {
  const safeTitle = title.replace(/[()\\]/g, '');
  const stream1 = [
    'BT',
    '/F1 18 Tf',
    '56 740 Td',
    `(${safeTitle}) Tj`,
    '0 -28 Td',
    '/F1 12 Tf',
    '(Page 1 - IT3190 Machine Learning & Data Mining Summary) Tj',
    '0 -22 Td',
    '(SVM Margin: 2 / ||w||  |  OLS: w = (X^T X)^-1 X^T y) Tj',
    '0 -22 Td',
    '(Stored strictly inside browser IndexedDB - never uploaded.) Tj',
    'ET',
  ].join('\n');

  const stream2 = [
    'BT',
    '/F1 16 Tf',
    '56 740 Td',
    '(Page 2 - Entropy & Information Gain Checklist) Tj',
    '0 -24 Td',
    '/F1 12 Tf',
    '(H(S) = - sum p_i log2(p_i)  |  IG(S, A) = H(S) - H(S|A)) Tj',
    'ET',
  ].join('\n');

  const objects: string[] = [
    '1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n',
    '2 0 obj\n<< /Type /Pages /Kids [3 0 R 4 0 R] /Count 2 >>\nendobj\n',
    '3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 5 0 R >> >> /Contents 6 0 R >>\nendobj\n',
    '4 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 5 0 R >> >> /Contents 7 0 R >>\nendobj\n',
    '5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n',
    `6 0 obj\n<< /Length ${Buffer.byteLength(stream1, 'ascii')} >>\nstream\n${stream1}\nendstream\nendobj\n`,
    `7 0 obj\n<< /Length ${Buffer.byteLength(stream2, 'ascii')} >>\nstream\n${stream2}\nendstream\nendobj\n`,
  ];

  let body = '%PDF-1.4\n';
  const offsets: number[] = [0];
  for (const obj of objects) {
    offsets.push(Buffer.byteLength(body, 'ascii'));
    body += obj;
  }

  const xrefOffset = Buffer.byteLength(body, 'ascii');
  body += `xref\n0 ${objects.length + 1}\n`;
  body += '0000000000 65535 f \n';
  for (let i = 1; i < offsets.length; i += 1) {
    const off = offsets[i] ?? 0;
    body += `${String(off).padStart(10, '0')} 00000 n \n`;
  }
  body += `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xrefOffset}\n%%EOF\n`;

  return Buffer.from(body, 'ascii');
}

/**
 * Ensures `docs/evidence/screenshots/` exists and returns the full output path for a screenshot.
 */
export function resolveEvidenceScreenshotPath(fileName: string): string {
  fs.mkdirSync(MANDATORY_SCREENSHOT_DIR, { recursive: true });
  return path.join(MANDATORY_SCREENSHOT_DIR, fileName);
}

/**
 * Waits for every visible `<img>` inside `scope` (defaulting to document) to finish loading
 * without failing (`complete === true`).
 */
export async function waitForVisibleImages(page: Page): Promise<void> {
  await page.evaluate(async () => {
    const imgs = Array.from(document.querySelectorAll('img')).filter((img) => {
      const rect = img.getBoundingClientRect();
      return rect.width > 0 && rect.height > 0;
    });
    await Promise.all(
      imgs.map(
        (img) =>
          new Promise<void>((resolve) => {
            if (img.complete) {
              resolve();
              return;
            }
            img.addEventListener('load', () => resolve(), { once: true });
            img.addEventListener('error', () => resolve(), { once: true });
          }),
      ),
    );
  });
}

/**
 * Verifies every visible KaTeX element rendered without `.katex-error` (`REG-017`).
 */
export async function assertZeroKatexErrors(page: Page, contextLabel: string): Promise<void> {
  const errCount = await page.locator('.katex-error').count();
  expect(errCount, `Found ${errCount} .katex-error elements on ${contextLabel}`).toBe(0);
}

/**
 * Reads a single record by primary key from `exam_studio_v1` IndexedDB store.
 * Used with `expect.poll(...)` so E2E tests confirm async Dexie writes commit
 * before calling `page.reload()` without arbitrary `waitForTimeout` sleeps.
 */
export async function readIndexedDbRecord<T = Record<string, unknown>>(
  page: Page,
  storeName: string,
  key: string,
): Promise<T | null> {
  return page.evaluate(
    async ({ sName, k }) => {
      return new Promise<T | null>((resolve) => {
        const req = indexedDB.open('exam_studio_v1');
        req.onerror = () => resolve(null);
        req.onsuccess = () => {
          const db = req.result;
          if (!db.objectStoreNames.contains(sName)) {
            db.close();
            resolve(null);
            return;
          }
          const tx = db.transaction(sName, 'readonly');
          const store = tx.objectStore(sName);
          const getReq = store.get(k);
          getReq.onerror = () => {
            db.close();
            resolve(null);
          };
          getReq.onsuccess = () => {
            const val = (getReq.result ?? null) as T | null;
            db.close();
            resolve(val);
          };
        };
      });
    },
    { sName: storeName, k: key },
  );
}

/**
 * Reads Dexie `mistakes` record count for a specific `subjectId` directly from IndexedDB.
 */
export async function getMistakeIdsInIndexedDb(
  page: Page,
  subjectId: SubjectId,
): Promise<string[]> {
  return page.evaluate(async (sid) => {
    return new Promise<string[]>((resolve) => {
      const req = indexedDB.open('exam_studio_v1');
      req.onerror = () => resolve([]);
      req.onsuccess = () => {
        const db = req.result;
        if (!db.objectStoreNames.contains('mistakes')) {
          db.close();
          resolve([]);
          return;
        }
        const tx = db.transaction('mistakes', 'readonly');
        const store = tx.objectStore('mistakes');
        const getAllReq = store.getAll();
        getAllReq.onerror = () => {
          db.close();
          resolve([]);
        };
        getAllReq.onsuccess = () => {
          const rows = (getAllReq.result ?? []) as Array<{
            subjectId?: string;
            questionId?: string;
          }>;
          const ids = rows
            .filter((r) => r.subjectId === sid && typeof r.questionId === 'string')
            .map((r) => r.questionId as string);
          db.close();
          resolve(ids);
        };
      };
    });
  }, subjectId);
}
