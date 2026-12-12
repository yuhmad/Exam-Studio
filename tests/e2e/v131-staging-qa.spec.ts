import { test, expect } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const OUT = path.resolve('docs/v1.3.1/release-final/screenshots-local');
const REPO_ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const PACK = JSON.parse(fs.readFileSync(path.join(REPO_ROOT, 'public/packs/it3190/questions.json'), 'utf8')) as QuestionRecord[];
const EXAMS = JSON.parse(fs.readFileSync(path.join(REPO_ROOT, 'public/packs/it3190/exams.json'), 'utf8')) as Array<{ id: string; title: string; sourceType: string; questionOrder: string[]; actualQuestionCount: number }>;
const MANIFEST = JSON.parse(fs.readFileSync(path.join(REPO_ROOT, 'public/packs/it3190/manifest.json'), 'utf8')) as { counts: { questions: number; exams: number; questionsByVerification: Record<string, number> } };


async function ready(page: import('@playwright/test').Page) {
  await page.goto('/', { waitUntil: 'domcontentloaded' });
  await page.waitForSelector('.es-shell', { timeout: 30_000 });
}
async function gotoPractice(page: import('@playwright/test').Page, q: QuestionRecord) {
  await page.goto(`/subject/it3190/practice?q=${encodeURIComponent(q.id)}`, { waitUntil: 'domcontentloaded' });
  await page.waitForSelector(`.es-qc[data-question-id="${q.id}"]`, { timeout: 30_000 });
  await page.waitForTimeout(700);
}
type QuestionRecord = {
  id: string;
  questionType: string;
  verificationStatus: string;
  correctOptionIds: string[];
  options: Array<{ id: string }>;
  hints?: unknown[];
  explanation?: unknown;
  stem: string;
};
const QUESTIONS = PACK as QuestionRecord[];
function choose(type: string, pred: (q: QuestionRecord) => boolean = () => true) {
  return QUESTIONS.find((q) => q.questionType === type && q.verificationStatus === 'VERIFIED' && pred(q));
}

test('v1.3.1 IT3190 local preview evidence screenshots', async ({ page }) => {
  expect(EXAMS).toHaveLength(15);
  expect(PACK).toHaveLength(286);
  expect(MANIFEST.counts.questionsByVerification.VERIFIED).toBe(231);
  fs.mkdirSync(OUT, { recursive: true });
  await ready(page);

  // IT3190 overview links to practice and exam/original viewer banks.
  await page.goto('/subject/it3190/practice', { waitUntil: 'domcontentloaded' });
  await page.waitForSelector('.es-qc', { timeout: 30_000 });
  await page.screenshot({ path: path.join(OUT, '01-ml-question-bank.png'), fullPage: true });

  await page.goto('/subject/it3190/exams', { waitUntil: 'domcontentloaded' });
  await page.waitForSelector('.ex-exam-card', { timeout: 30_000 });
  await page.getByRole('button', { name: /Bộ lọc/ }).click();
  await page.locator('#ex-exam-secondary-filters select').nth(1).selectOption('SAMPLE_EXAM');
  await expect(page.locator('.ex-exam-card')).toHaveCount(10);
  await page.screenshot({ path: path.join(OUT, '02-ml-new-exams.png'), fullPage: true });

  const de1 = EXAMS.find((exam) => exam.id === 'it3190-exam-onth1-de1');
  expect(de1?.actualQuestionCount).toBe(42);
  expect(de1?.questionOrder).toHaveLength(42);
  await page.goto(`/subject/it3190/exams/${encodeURIComponent(de1!.id)}`, { waitUntil: 'domcontentloaded' });
  await expect(page.getByRole('heading', { level: 1, name: /Đề ôn tổng hợp ML&DM — Đề 1/i })).toBeVisible();
  await expect(page.locator('.ex-detail-header__meta')).toContainText('40/42');
  await page.screenshot({ path: path.join(OUT, '07-reconstructed-exam-1.png'), fullPage: true });
  const examQuestion = page.locator('.es-qc').first();
  const examQuestionId = await examQuestion.getAttribute('data-question-id');
  const examRecord = QUESTIONS.find((question) => question.id === examQuestionId);
  expect(examRecord?.verificationStatus).toBe('VERIFIED');
  const examCorrectIndex = examRecord!.options.findIndex((option) => examRecord!.correctOptionIds.includes(option.id));
  await examQuestion.locator('.es-qc-option-trigger').nth(examCorrectIndex).click();
  await page.getByRole('button', { name: /Kiểm tra đáp án/ }).click();
  await expect(examQuestion.locator('.es-qc-verdict--success')).toBeVisible();
  await expect(page.locator('.ex-detail-header__meta')).toContainText('Đúng 1/1 câu xác minh');
  await page.screenshot({ path: path.join(OUT, '08-reconstructed-exam-score.png'), fullPage: true });


  const single = choose('single_choice', (q) => q.hints?.length > 0);
  expect(single, 'verified single_choice exists').toBeTruthy();
  await gotoPractice(page, single);
  await page.screenshot({ path: path.join(OUT, '03-single-choice.png'), fullPage: true });
  const bookmark = page.getByRole('button', { name: /Đánh dấu ôn lại/ }).first();
  if (await bookmark.count()) await bookmark.click();
  await expect(page.getByRole('button', { name: /Bỏ đánh dấu câu hỏi/ }).first()).toBeVisible();
  const hintButton = page.getByRole('button', { name: /Gợi ý tiếp theo/ }).first();
  if (await hintButton.count()) await hintButton.click();
  const correctIndex = single.options.findIndex((o) => single.correctOptionIds.includes(o.id));
  await page.locator('.es-qc-option-trigger').nth(correctIndex).click();
  await page.getByRole('button', { name: 'Kiểm tra đáp án' }).click();
  await expect(page.locator('.es-qc-verdict--success')).toBeVisible();

  const multi = choose('multiple_choice', (q) => q.correctOptionIds?.length >= 2);
  expect(multi, 'verified multiple_choice exists').toBeTruthy();
  await gotoPractice(page, multi);
  await page.screenshot({ path: path.join(OUT, '04-multiple-choice.png'), fullPage: true });
  for (const id of multi.correctOptionIds) {
    const idx = multi.options.findIndex((o) => o.id === id);
    await page.locator('.es-qc-option-trigger').nth(idx).click();
  }
  await page.getByRole('button', { name: 'Kiểm tra đáp án' }).click();
  await expect(page.locator('.es-qc-verdict--success')).toBeVisible();

  const math = choose('single_choice', (q) => /\$/.test(q.stem) && q.hints?.length > 0 && q.explanation);
  expect(math, 'verified math single_choice exists').toBeTruthy();
  await gotoPractice(page, math);
  await expect(page.locator('.es-qc-stem .katex').first()).toBeVisible();
  const revealSolution = page.getByRole('button', { name: /Lời giải|Xem lời giải|Giải thích/i }).first();
  if (await revealSolution.count()) await revealSolution.click();
  await page.screenshot({ path: path.join(OUT, '05-calculation-explanation.png'), fullPage: true });

  const tf = choose('true_false');
  expect(tf, 'verified true_false exists').toBeTruthy();
  await gotoPractice(page, tf);
  await page.screenshot({ path: path.join(OUT, '06-practice-result.png'), fullPage: true });
  const tfCorrect = tf.options.findIndex((o) => tf.correctOptionIds.includes(o.id));
  await page.locator('.es-qc-option-trigger').nth(tfCorrect).click();
  await page.getByRole('button', { name: 'Kiểm tra đáp án' }).click();
  await expect(page.locator('.es-qc-verdict--success')).toBeVisible();
});
