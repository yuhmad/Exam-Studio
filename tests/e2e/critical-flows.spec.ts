import fs from 'node:fs';
import { expect, test } from '@playwright/test';
import {
  SUBJECT_IDS,
  assertBodyScrollUnlocked,
  assertZeroKatexErrors,
  attachRuntimeIssueCollector,
  buildSamplePdfBuffer,
  clearClientStorage,
  getMistakeIdsInIndexedDb,
  getOptionButtonByIndex,
  hasMathMarkup,
  loadSubjectLessons,
  loadSubjectMaterials,
  loadSubjectQuestions,
  readIndexedDbRecord,
  setThemeViaSettings,
  waitForAppReady,
  waitForVisibleImages,
  type PackQuestionLite,
  type SubjectId,
} from './helpers';

test.describe('Critical End-to-End Flows (§15)', () => {
  test.beforeEach(async ({ page }) => {
    await clearClientStorage(page);
  });

  test('CF-01: Hub loads cleanly with 0 console errors, 0 failed assets, and all 3 subject cards', async ({
    page,
  }) => {
    const collector = attachRuntimeIssueCollector(page);
    try {
      await page.goto('/', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);

      await expect(page.getByRole('heading', { level: 1, name: /Exam Studio/i })).toBeVisible();
      // Global routes must NOT carry a subject override so Oxford Slate accent is active.
      await expect(page.locator('.es-shell')).not.toHaveAttribute('data-subject', /.+/);

      for (const sid of SUBJECT_IDS) {
        const card = page.locator(`[data-subject-card="${sid}"]`);
        await expect(card).toBeVisible();
      }

      // Ensure strict scope: no SQL Lab / MySQL / DB Studio leftover labels on Hub.
      const bodyText = await page.locator('body').innerText();
      expect(bodyText).not.toMatch(/\b(SQL Lab|SQL Runner|MySQL sandbox)\b/i);

      // Navigate into each of the 3 subjects and confirm subject attribute isolation.
      for (const sid of SUBJECT_IDS) {
        await page.goto(`/subject/${sid}`, { waitUntil: 'domcontentloaded' });
        await waitForAppReady(page);
        await expect(page.locator('.es-shell')).toHaveAttribute('data-subject', sid);
        await expect(page.getByRole('heading', { level: 1 }).first()).toBeVisible();
      }

      collector.assertClean('CF-01 Hub & 3-subject entry');
    } finally {
      collector.dispose();
    }
  });

  test('CF-02: Theory lesson renders KaTeX & jumps to exact source PDF page with return button', async ({
    page,
    request,
  }) => {
    const lessons = await loadSubjectLessons(request, 'it3190');
    test.skip(lessons.length === 0, 'IT3190 lessons shard not populated yet');

    const lessonWithSource =
      lessons.find((l) => l.formulas.length > 0 && l.sourceRefs.some((r) => Boolean(r.pdfPage))) ??
      lessons.find((l) => l.sourceRefs.length > 0) ??
      lessons[0];
    test.skip(!lessonWithSource, 'No IT3190 lesson available');
    if (!lessonWithSource) return;

    const collector = attachRuntimeIssueCollector(page);
    try {
      const lessonUrl = `/subject/it3190/knowledge/${encodeURIComponent(lessonWithSource.id)}`;
      await page.goto(lessonUrl, { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);

      await expect(page.getByRole('heading', { level: 1 })).toContainText(lessonWithSource.title);

      if (lessonWithSource.formulas.length > 0) {
        await expect(page.locator('.katex').first()).toBeVisible();
        await assertZeroKatexErrors(page, lessonUrl);
      }

      const sourceLink = page.locator('a[href*="/subject/it3190/library/"]').first();
      if ((await sourceLink.count()) > 0 && (await sourceLink.isVisible())) {
        const href = await sourceLink.getAttribute('href');
        expect(href).toContain('/subject/it3190/library/');
        await sourceLink.click();
        await waitForAppReady(page);

        await expect(page).toHaveURL(/\/subject\/it3190\/library\//);
        const returnLink = page
          .getByRole('link', { name: /Quay lại/i })
          .or(page.getByRole('button', { name: /Quay lại/i }))
          .first();
        await expect(returnLink).toBeVisible();
        await returnLink.click();
        await waitForAppReady(page);
        await expect(page).toHaveURL(new RegExp(`/subject/it3190/knowledge/${lessonWithSource.id}`));
      }

      collector.assertClean('CF-02 Lesson KaTeX & source PDF jump-back');
    } finally {
      collector.dispose();
    }
  });

  test('CF-03: Practice single_choice, KaTeX, incremental hints 1→2→3, check right/wrong, draft reload preservation', async ({
    page,
    request,
  }) => {
    const questions = await loadSubjectQuestions(request, 'it3190');
    test.skip(questions.length < 2, 'IT3190 questions shard needs at least 2 questions');

    const verifiedSingle =
      questions.find(
        (q) =>
          q.verificationStatus === 'VERIFIED' &&
          q.questionType === 'single_choice' &&
          q.correctOptionIds.length === 1 &&
          q.options.length >= 2 &&
          q.hints.length >= 2 &&
          hasMathMarkup(q.stem),
      ) ??
      questions.find(
        (q) =>
          q.verificationStatus === 'VERIFIED' &&
          q.questionType === 'single_choice' &&
          q.correctOptionIds.length === 1 &&
          q.options.length >= 2 &&
          q.hints.length >= 1,
      ) ??
      questions.find(
        (q) =>
          q.verificationStatus === 'VERIFIED' &&
          q.questionType === 'single_choice' &&
          q.correctOptionIds.length === 1 &&
          q.options.length >= 2,
      );
    test.skip(!verifiedSingle, 'No VERIFIED single_choice question in IT3190');
    if (!verifiedSingle) return;

    const secondQuestion = questions.find((q) => q.id !== verifiedSingle.id) ?? null;
    const correctId = verifiedSingle.correctOptionIds[0];
    const correctIdx = verifiedSingle.options.findIndex((o) => o.id === correctId);
    const wrongIdx = verifiedSingle.options.findIndex((o) => o.id !== correctId);
    expect(correctIdx).toBeGreaterThanOrEqual(0);
    expect(wrongIdx).toBeGreaterThanOrEqual(0);

    const collector = attachRuntimeIssueCollector(page);
    try {
      await page.goto(
        `/subject/it3190/practice?q=${encodeURIComponent(verifiedSingle.id)}`,
        { waitUntil: 'domcontentloaded' },
      );
      await waitForAppReady(page);
      await expect(page.locator(`.es-qc[data-question-id="${verifiedSingle.id}"]`)).toBeVisible();

      if (hasMathMarkup(verifiedSingle.stem)) {
        await expect(page.locator('.es-qc-stem .katex').first()).toBeVisible();
        await assertZeroKatexErrors(page, `practice ${verifiedSingle.id}`);
      }

      // Reveal incremental hints 1 -> 2 -> 3 (confirming modal on level 3).
      const sortedHints = [...verifiedSingle.hints].sort((a, b) => a.level - b.level);
      for (const hint of sortedHints) {
        const nextHintBtn = page.getByRole('button', { name: /Gợi ý tiếp theo/i });
        await expect(nextHintBtn).toBeVisible();
        await nextHintBtn.click();
        if (hint.level === 3) {
          const modal = page.getByRole('dialog');
          await expect(modal).toBeVisible();
          await modal.getByRole('button', { name: /Mở gợi ý mức 3/i }).click();
          await expect(modal).toBeHidden();
          await assertBodyScrollUnlocked(page, 'Hint level 3 confirmation modal');
        }
        await expect(page.locator('.es-pr-hint-level', { hasText: `Mức ${hint.level}` })).toBeVisible();
      }

      // Select WRONG answer, wait for Dexie draft commit, switch away & reload to verify draft preservation.
      const wrongOptId = verifiedSingle.options[wrongIdx]?.id ?? '';
      await getOptionButtonByIndex(page, wrongIdx).click();
      await expect(getOptionButtonByIndex(page, wrongIdx)).toHaveAttribute('aria-checked', 'true');
      await expect
        .poll(async () => {
          const draft = await readIndexedDbRecord<{ selectedOptionIds?: string[] }>(
            page,
            'questionDrafts',
            `it3190:${verifiedSingle.id}`,
          );
          return draft?.selectedOptionIds ?? [];
        })
        .toEqual([wrongOptId]);

      if (secondQuestion) {
        await page.goto(
          `/subject/it3190/practice?q=${encodeURIComponent(secondQuestion.id)}`,
          { waitUntil: 'domcontentloaded' },
        );
        await waitForAppReady(page);
        await page.goto(
          `/subject/it3190/practice?q=${encodeURIComponent(verifiedSingle.id)}`,
          { waitUntil: 'domcontentloaded' },
        );
        await waitForAppReady(page);
        await expect(getOptionButtonByIndex(page, wrongIdx)).toHaveAttribute('aria-checked', 'true');
      }

      await page.reload({ waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(getOptionButtonByIndex(page, wrongIdx)).toHaveAttribute('aria-checked', 'true');

      // Check wrong answer -> verdict error + auto-log into Mistake Notebook.
      await page.getByRole('button', { name: 'Kiểm tra đáp án' }).click();
      await expect(page.locator('.es-qc-verdict--error')).toBeVisible();
      const mistakesAfterWrong = await getMistakeIdsInIndexedDb(page, 'it3190');
      expect(mistakesAfterWrong).toContain(verifiedSingle.id);

      // Select CORRECT answer -> verdict changes to success.
      await getOptionButtonByIndex(page, correctIdx).click();
      await expect(page.locator('.es-qc-verdict')).toHaveCount(0);
      await page.getByRole('button', { name: 'Kiểm tra đáp án' }).click();
      await expect(page.locator('.es-qc-verdict--success')).toBeVisible();

      collector.assertClean('CF-03 Practice single_choice + hints + drafts');
    } finally {
      collector.dispose();
    }
  });

  test('CF-04: Practice multiple_choice checkbox semantics & partial selection diagnostic', async ({
    page,
    request,
  }) => {
    let targetSubject: SubjectId | null = null;
    let multiQ: PackQuestionLite | null = null;

    for (const sid of ['it3180', 'it3120', 'it3190'] as const) {
      const qs = await loadSubjectQuestions(request, sid);
      const found = qs.find(
        (q) =>
          q.questionType === 'multiple_choice' &&
          q.verificationStatus === 'VERIFIED' &&
          q.correctOptionIds.length >= 2,
      );
      if (found) {
        targetSubject = sid;
        multiQ = found;
        break;
      }
    }
    test.skip(!targetSubject || !multiQ, 'No VERIFIED multiple_choice question available');
    if (!targetSubject || !multiQ) return;

    const firstCorrectIdx = multiQ.options.findIndex((o) => o.id === multiQ.correctOptionIds[0]);
    expect(firstCorrectIdx).toBeGreaterThanOrEqual(0);

    const collector = attachRuntimeIssueCollector(page);
    try {
      await page.goto(
        `/subject/${targetSubject}/practice?q=${encodeURIComponent(multiQ.id)}`,
        { waitUntil: 'domcontentloaded' },
      );
      await waitForAppReady(page);
      await expect(page.locator('.es-qc-type-pill--multi')).toContainText('Chọn nhiều đáp án');

      // Select only 1 of >=2 correct options -> partial selection must NOT be marked correct.
      const firstCheckbox = getOptionButtonByIndex(page, firstCorrectIdx);
      await expect(firstCheckbox).toHaveAttribute('role', 'checkbox');
      await firstCheckbox.click();
      await page.getByRole('button', { name: 'Kiểm tra đáp án' }).click();
      await expect(page.locator('.es-qc-verdict--error')).toBeVisible();
      await expect(page.locator('.es-qc-option.is-missed').first()).toBeVisible();

      // Now select all remaining correct options -> exact match succeeds.
      for (const cid of multiQ.correctOptionIds.slice(1)) {
        const idx = multiQ.options.findIndex((o) => o.id === cid);
        await getOptionButtonByIndex(page, idx).click();
      }
      await page.getByRole('button', { name: 'Kiểm tra đáp án' }).click();
      await expect(page.locator('.es-qc-verdict--success')).toBeVisible();

      collector.assertClean('CF-04 Practice multiple_choice');
    } finally {
      collector.dispose();
    }
  });

  test('CF-05: UML / diagram figure viewer opens lightbox, zooms, closes & restores body scroll', async ({
    page,
    request,
  }) => {
    let targetUrl: string | null = null;

    for (const sid of ['it3120', 'it3180', 'it3190'] as const) {
      const qs = await loadSubjectQuestions(request, sid);
      const umlQ =
        qs.find((q) => q.figureRefs.some((f) => f.kind === 'UML_DIAGRAM')) ??
        qs.find((q) => q.figureRefs.length > 0);
      if (umlQ) {
        targetUrl = `/subject/${sid}/practice?q=${encodeURIComponent(umlQ.id)}`;
        break;
      }
    }
    test.skip(!targetUrl, 'No question with figureRefs found across the 3 packs');
    if (!targetUrl) return;

    const collector = attachRuntimeIssueCollector(page);
    try {
      await page.goto(targetUrl, { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await waitForVisibleImages(page);

      const zoomTrigger = page.locator('button[aria-label^="Phóng to hình:"]').first();
      await expect(zoomTrigger).toBeVisible();
      await zoomTrigger.click();

      const lightbox = page.getByRole('dialog');
      await expect(lightbox).toBeVisible();

      const zoomInBtn = lightbox.getByRole('button', { name: 'Phóng to (+)' });
      await zoomInBtn.click();
      await lightbox.getByRole('button', { name: 'Đặt lại tỉ lệ 100% (0)' }).click();

      await page.keyboard.press('Escape');
      await expect(lightbox).toBeHidden();
      await assertBodyScrollUnlocked(page, 'FigureViewer lightbox Escape close');

      collector.assertClean('CF-05 Figure zoom lightbox');
    } finally {
      collector.dispose();
    }
  });

  test('CF-06: Honest grading — UNVERIFIED and CONFLICTING items are never penalized as official mistakes', async ({
    page,
    request,
  }) => {
    let conflicting: { sid: SubjectId; q: PackQuestionLite } | null = null;
    let unverified: { sid: SubjectId; q: PackQuestionLite } | null = null;

    for (const sid of ['it3180', 'it3120', 'it3190'] as const) {
      const qs = await loadSubjectQuestions(request, sid);
      if (!conflicting) {
        const c = qs.find((q) => q.verificationStatus === 'CONFLICTING');
        if (c) conflicting = { sid, q: c };
      }
      if (!unverified) {
        const u = qs.find((q) => q.verificationStatus === 'UNVERIFIED');
        if (u) unverified = { sid, q: u };
      }
    }

    test.skip(
      !conflicting && !unverified,
      'Neither CONFLICTING nor UNVERIFIED questions exist in current packs',
    );

    const collector = attachRuntimeIssueCollector(page);
    try {
      if (conflicting) {
        await page.goto(
          `/subject/${conflicting.sid}/practice?q=${encodeURIComponent(conflicting.q.id)}`,
          { waitUntil: 'domcontentloaded' },
        );
        await waitForAppReady(page);
        await getOptionButtonByIndex(page, 0).click();
        await page.getByRole('button', { name: 'Kiểm tra đáp án' }).click();

        await expect(page.locator('.es-qc-verdict--conflicting')).toBeVisible();
        const conflictCards = page.locator('.es-qc-conflict-card');
        expect(await conflictCards.count()).toBeGreaterThanOrEqual(2);
        // Must NEVER be added to mistakes notebook.
        const mistakes = await getMistakeIdsInIndexedDb(page, conflicting.sid);
        expect(mistakes).not.toContain(conflicting.q.id);
      }

      if (unverified) {
        await page.goto(
          `/subject/${unverified.sid}/practice?q=${encodeURIComponent(unverified.q.id)}`,
          { waitUntil: 'domcontentloaded' },
        );
        await waitForAppReady(page);
        await getOptionButtonByIndex(page, 0).click();
        await page.getByRole('button', { name: 'Kiểm tra đáp án' }).click();

        await expect(page.locator('.es-qc-verdict--unverified')).toBeVisible();
        const mistakes = await getMistakeIdsInIndexedDb(page, unverified.sid);
        expect(mistakes).not.toContain(unverified.q.id);
      }

      collector.assertClean('CF-06 Honest grading for CONFLICTING/UNVERIFIED');
    } finally {
      collector.dispose();
    }
  });

  test('CF-07: Mistake notebook note + resolve toggle stays strictly separate from Bookmarks', async ({
    page,
    request,
  }) => {
    const questions = await loadSubjectQuestions(request, 'it3190');
    const verified = questions.filter(
      (q) =>
        q.verificationStatus === 'VERIFIED' &&
        q.questionType === 'single_choice' &&
        q.correctOptionIds.length === 1 &&
        q.options.length >= 2,
    );
    const mistakeQ = verified[0];
    const bookmarkQ = verified[1] ?? questions.find((q) => q.id !== mistakeQ?.id);
    test.skip(!mistakeQ || !bookmarkQ, 'Need >= 2 IT3190 questions (with 1 VERIFIED single_choice)');
    if (!mistakeQ || !bookmarkQ) return;

    const wrongIdx = mistakeQ.options.findIndex((o) => o.id !== mistakeQ.correctOptionIds[0]);
    const collector = attachRuntimeIssueCollector(page);
    try {
      // 1. Trigger a verified mistake on mistakeQ (do NOT bookmark it).
      await page.goto(`/subject/it3190/practice?q=${encodeURIComponent(mistakeQ.id)}`, {
        waitUntil: 'domcontentloaded',
      });
      await waitForAppReady(page);
      await getOptionButtonByIndex(page, wrongIdx).click();
      await page.getByRole('button', { name: 'Kiểm tra đáp án' }).click();
      await expect(page.locator('.es-qc-verdict--error')).toBeVisible();

      // 2. Bookmark bookmarkQ (do NOT answer it wrong).
      await page.goto(`/subject/it3190/practice?q=${encodeURIComponent(bookmarkQ.id)}`, {
        waitUntil: 'domcontentloaded',
      });
      await waitForAppReady(page);
      await page.getByRole('button', { name: 'Đánh dấu' }).click();
      await expect(page.getByRole('button', { name: /Đã lưu|Bỏ đánh dấu/i })).toBeVisible();
      await expect(page.getByText('Đã lưu vào mục Đánh dấu ôn lại')).toBeVisible();

      // 3. Open Mistake Notebook: confirm mistakeQ present, save personal note, toggle resolved.
      await page.goto('/subject/it3190/mistakes', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      const noteText = 'Nhầm dấu công thức khi tính tay — cần kiểm tra lại chuẩn L2.';
      await page.getByRole('button', { name: 'Thêm ghi chú' }).first().click();
      const textarea = page.locator('textarea.ln-textarea').first();
      await expect(textarea).toBeVisible();
      await textarea.fill(noteText);
      await page.getByRole('button', { name: 'Lưu ghi chú' }).first().click();
      await expect
        .poll(async () => {
          const rec = await readIndexedDbRecord<{ personalNote?: string }>(
            page,
            'mistakes',
            `it3190:${mistakeQ.id}`,
          );
          return rec?.personalNote ?? '';
        })
        .toBe(noteText);

      await page.getByRole('button', { name: 'Đánh dấu đã khắc phục' }).first().click();
      await expect(page.getByRole('tab', { name: /Đã khắc phục\s*1/i })).toBeVisible();
      await expect
        .poll(async () => {
          const rec = await readIndexedDbRecord<{ reviewStatus?: string }>(
            page,
            'mistakes',
            `it3190:${mistakeQ.id}`,
          );
          return rec?.reviewStatus ?? '';
        })
        .toBe('resolved');
      await page.reload({ waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);

      // Switch to resolved tab and confirm personal note + resolved status persisted across reload.
      const resolvedTab = page.getByRole('tab', { name: /Đã khắc phục\s*1/i });
      await expect(resolvedTab).toBeVisible();
      await resolvedTab.click();
      await expect(page.getByText(noteText)).toBeVisible();
      await page.getByRole('button', { name: 'Sửa ghi chú' }).first().click();
      await expect(page.locator('textarea.ln-textarea').first()).toHaveValue(noteText);

      // 4. Verify Bookmarks contains ONLY bookmarkQ (not mistakeQ).
      await page.goto('/subject/it3190/bookmarks', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(page.locator(`a[href*="${bookmarkQ.id}"]`).first()).toBeVisible();
      await expect(page.locator(`a[href*="${mistakeQ.id}"]`)).toHaveCount(0);

      collector.assertClean('CF-07 Mistake notebook & Bookmark separation');
    } finally {
      collector.dispose();
    }
  });

  test('CF-08: Timed mock exam anti-spoiler, reload recovery, confirm submit, report & review tab', async ({
    page,
    request,
  }) => {
    const questions = await loadSubjectQuestions(request, 'it3190');
    test.skip(questions.length < 3, 'IT3190 needs >= 3 questions for timed mock exam');

    const collector = attachRuntimeIssueCollector(page);
    try {
      await page.goto('/subject/it3190/mock', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(page.getByRole('heading', { level: 1, name: /Phòng thi thử/i })).toBeVisible();

      // Switch to Custom tab to run a compact deterministic exam if available.
      const customTab = page.getByRole('tab', { name: /Tùy chỉnh/i });
      if ((await customTab.count()) > 0 && (await customTab.isVisible())) {
        await customTab.click();
        const countInput = page.getByLabel('Nhập số câu hỏi');
        if ((await countInput.count()) > 0 && (await countInput.isVisible())) {
          await countInput.fill(String(Math.min(5, questions.length)));
        }
        const startBtn = page.getByRole('button', { name: /Bắt đầu thi/i }).first();
        await expect(startBtn).toBeEnabled();
        await startBtn.click();
      } else {
        await page.getByRole('button', { name: /Bắt đầu thi thử/i }).first().click();
      }

      await waitForAppReady(page);
      await expect(page).toHaveURL(/\/subject\/it3190\/mock\/.+/);

      // Strict anti-spoiler check during active timed exam (`REG-009` / `REG-015`).
      await expect(page.locator('.es-qc[data-mode="exam"]')).toBeVisible();
      await expect(page.locator('.es-qc-verdict')).toHaveCount(0);
      await expect(page.locator('.es-qc-expl')).toHaveCount(0);
      await expect(page.getByRole('button', { name: /Gợi ý tiếp theo/i })).toHaveCount(0);
      await expect(page.getByRole('button', { name: /Xem lời giải/i })).toHaveCount(0);
      await expect(page.locator('[aria-label^="Thời gian còn lại"]')).toBeVisible();

      // Answer first question, reload, confirm both timer and selection recover from IndexedDB.
      const opt0 = getOptionButtonByIndex(page, 0);
      await opt0.click();
      await expect(opt0).toHaveAttribute('aria-checked', 'true');

      const attemptUrl = page.url();
      await page.reload({ waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(page).toHaveURL(attemptUrl);
      await expect(page.locator('[aria-label^="Thời gian còn lại"]')).toBeVisible();
      await expect(getOptionButtonByIndex(page, 0)).toHaveAttribute('aria-checked', 'true');

      // Submit via ConfirmModal.
      await page.getByRole('button', { name: /^Nộp bài$/i }).first().click();
      const submitDialog = page.getByRole('dialog');
      await expect(submitDialog).toBeVisible();
      await submitDialog.getByRole('button', { name: /Xác nhận nộp bài/i }).click();
      await expect(submitDialog).toBeHidden();
      await assertBodyScrollUnlocked(page, 'Mock exam submit ConfirmModal');

      // Score report summary + chapter breakdown.
      await expect(page.locator('section[aria-label="Bảng điểm tổng hợp"]')).toBeVisible();
      await expect(
        page.locator('section[aria-label="Phân tích kết quả theo chương"]'),
      ).toBeVisible();

      // Switch to Review tab and verify QuestionCard switches to `review` mode with explanations.
      const reviewTab = page
        .getByRole('tablist', { name: /Xem báo cáo hoặc từng câu/i })
        .getByRole('tab')
        .nth(1);
      await reviewTab.click();
      await expect(page.locator('section[aria-label="Xem lại chi tiết từng câu hỏi"]')).toBeVisible();
      await expect(page.locator('.es-qc[data-mode="review"]').first()).toBeVisible();

      collector.assertClean('CF-08 Timed mock exam lifecycle');
    } finally {
      collector.dispose();
    }
  });

  test('CF-09: JSON backup export & replace import with ConfirmModal overwrite warning + Theme persistence', async ({
    page,
    request,
  }, testInfo) => {
    const questions = await loadSubjectQuestions(request, 'it3190');
    test.skip(questions.length === 0, 'IT3190 questions shard empty');
    const firstQ = questions[0];
    if (!firstQ) return;

    const collector = attachRuntimeIssueCollector(page);
    try {
      // Seed a bookmark on IT3190 so backup payload has real user data.
      await page.goto(`/subject/it3190/practice?q=${encodeURIComponent(firstQ.id)}`, {
        waitUntil: 'domcontentloaded',
      });
      await waitForAppReady(page);
      await page.getByRole('button', { name: 'Đánh dấu' }).click();
      await expect(page.getByRole('button', { name: /Đã lưu|Bỏ đánh dấu/i })).toBeVisible();
      // Wait for IndexedDB commit confirmation toast before full-page navigation.
      await expect(page.getByText('Đã lưu vào mục Đánh dấu ôn lại')).toBeVisible();

      // Toggle dark theme in Settings and verify reload persistence.
      await setThemeViaSettings(page, 'dark');
      await page.reload({ waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');

      // Export versioned JSON backup.
      const downloadPromise = page.waitForEvent('download');
      await page.getByRole('button', { name: /Tải xuống (?:tệp )?sao lưu/i }).click();
      const download = await downloadPromise;
      expect(download.suggestedFilename()).toMatch(/^exam-studio-backup-.*\.json$/);
      const savedBackupPath = testInfo.outputPath('exported-backup.json');
      await download.saveAs(savedBackupPath);

      const exportedRaw = JSON.parse(fs.readFileSync(savedBackupPath, 'utf8')) as {
        format?: string;
        schemaVersion?: number;
      };
      expect(exportedRaw.format).toBe('exam-studio-backup');
      expect(exportedRaw.schemaVersion).toBe(1);

      // Clear storage completely, switch back to light, then import with `replace` + ConfirmModal.
      await clearClientStorage(page);
      await page.goto('/settings', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);

      await page.locator('#backup-file-input').setInputFiles(savedBackupPath);
      const replaceRadio = page.locator('input[name="backup-import-mode"][value="replace"]');
      await expect(replaceRadio).toBeVisible();
      await replaceRadio.check();

      await page.getByRole('button', { name: /Tiếp tục ghi đè toàn bộ/i }).click();
      const confirmDialog = page.getByRole('dialog');
      await expect(confirmDialog).toBeVisible();

      // Test cancelling first preserves empty state (`REG-014`).
      await confirmDialog.getByRole('button', { name: /^Hủy$/i }).click();
      await expect(confirmDialog).toBeHidden();
      await assertBodyScrollUnlocked(page, 'Backup replace cancel');

      // Confirm replace now -> restores bookmark automatically without manual reload.
      await page.getByRole('button', { name: /Tiếp tục ghi đè toàn bộ/i }).click();
      await expect(confirmDialog).toBeVisible();
      await confirmDialog.getByRole('button', { name: 'Ghi đè dữ liệu' }).click();
      await expect(confirmDialog).toBeHidden();
      await assertBodyScrollUnlocked(page, 'Backup replace confirm');

      await page.goto('/subject/it3190/bookmarks', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(
        page.locator(`a[href*="${firstQ.id}"]`).first(),
      ).toBeVisible();

      collector.assertClean('CF-09 Backup export/import & Theme toggle');
    } finally {
      collector.dispose();
    }
  });

  test('CF-10: Cross-subject switching isolation (zero filter/bookmark/mistake bleed)', async ({
    page,
    request,
  }) => {
    const mlQuestions = await loadSubjectQuestions(request, 'it3190');
    const seQuestions = await loadSubjectQuestions(request, 'it3180');
    test.skip(
      mlQuestions.length === 0 || seQuestions.length === 0,
      'Need both IT3190 and IT3180 question shards populated',
    );
    const mlQ = mlQuestions[0];
    if (!mlQ) return;

    const collector = attachRuntimeIssueCollector(page);
    try {
      // Create a bookmark and apply a search query inside IT3190.
      await page.goto(`/subject/it3190/practice?q=${encodeURIComponent(mlQ.id)}`, {
        waitUntil: 'domcontentloaded',
      });
      await waitForAppReady(page);
      await page.getByRole('button', { name: 'Đánh dấu' }).click();
      await expect(page.getByRole('button', { name: /Đã lưu|Bỏ đánh dấu/i })).toBeVisible();
      await expect(page.getByText('Đã lưu vào mục Đánh dấu ôn lại')).toBeVisible();
      await page.getByRole('button', { name: /^Bộ lọc/i }).click();
      await page.locator('.es-pr-search-input').fill('khong-bao-gio-trung-it3190');

      // Switch to IT3180 practice -> search input must reset empty & show IT3180 scope.
      await page.goto('/subject/it3180/practice', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(page.locator('.es-pr-page')).toHaveAttribute('data-subject-scope', 'it3180');
      await page.getByRole('button', { name: /^Bộ lọc/i }).click();
      await expect(page.locator('.es-pr-search-input')).toHaveValue('');
      await page.keyboard.press('Escape');
      const activeQId = await page.locator('.es-qc').getAttribute('data-question-id');
      expect(activeQId?.startsWith('it3180-')).toBe(true);

      // IT3180 bookmarks must NOT show IT3190's bookmarked question.
      await page.goto('/subject/it3180/bookmarks', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(page.locator(`a[href*="${mlQ.id}"]`)).toHaveCount(0);

      collector.assertClean('CF-10 Cross-subject isolation');
    } finally {
      collector.dispose();
    }
  });

  test('CF-11: Library PDF viewer (206 Range check when served) + local custom PDF IndexedDB + deep-link reload', async ({
    page,
    request,
  }) => {
    const materials = await loadSubjectMaterials(request, 'it3190');
    const firstPdf = materials.find((m) => m.extension.toLowerCase() === '.pdf');

    const collector = attachRuntimeIssueCollector(page);
    try {
      // 1. Upload an authentic in-memory 2-page PDF into browser IndexedDB and render via PDF.js.
      await page.goto('/subject/it3190/library', { waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);

      const customTab = page.getByRole('tab', { name: /PDF cá nhân/i });
      await expect(customTab).toBeVisible();
      await customTab.click();

      const fileInput = page.locator('input[type="file"]').first();
      await fileInput.setInputFiles({
        name: 'it3190-sample-local-note.pdf',
        mimeType: 'application/pdf',
        buffer: buildSamplePdfBuffer('IT3190 Local Study Sheet'),
      });

      await expect(page.getByText('it3190-sample-local-note.pdf').first()).toBeVisible();

      const openPdfLink = page
        .locator('a[href*="/subject/it3190/library/"][href*="custom=1"]')
        .first();
      await expect(openPdfLink).toBeVisible();
      await openPdfLink.click();
      await waitForAppReady(page);

      // Verify PDF.js viewer region mounts and deep-link survives a hard reload.
      await expect(page.locator('.es-pdf')).toBeVisible();
      await expect(page.locator('.es-pdf canvas').first()).toBeVisible({ timeout: 15_000 });
      await page.reload({ waitUntil: 'domcontentloaded' });
      await waitForAppReady(page);
      await expect(page.locator('.es-pdf canvas').first()).toBeVisible({ timeout: 15_000 });

      // 2. If running against dev `/local-materials/` proxy, verify HTTP 206 Partial Content Range support.
      if (firstPdf?.relativePath) {
        const encodedPath = firstPdf.relativePath
          .split('/')
          .map((seg) => encodeURIComponent(seg))
          .join('/');
        const rangeRes = await request.get(`/local-materials/${encodedPath}`, {
          headers: { Range: 'bytes=0-1023' },
        });
        if (rangeRes.status() === 206) {
          expect(rangeRes.headers()['content-range']).toMatch(/^bytes 0-1023\/\d+$/);
          expect(rangeRes.headers()['content-type']).toContain('application/pdf');
        }
      }

      // 3. Direct deep-link reload to catalog material viewer route must never 404 or throw.
      if (firstPdf) {
        const viewerUrl = `/subject/it3190/library/${encodeURIComponent(firstPdf.materialId)}?page=2&returnTo=${encodeURIComponent('/subject/it3190/practice')}&returnLabel=${encodeURIComponent('Luyện tập')}`;
        await page.goto(viewerUrl, { waitUntil: 'domcontentloaded' });
        await waitForAppReady(page);
        await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
        await page.reload({ waitUntil: 'domcontentloaded' });
        await waitForAppReady(page);
        await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
      }

      collector.assertClean('CF-11 Library PDF viewer, 206 Range & deep-link reload');
    } finally {
      collector.dispose();
    }
  });
});
