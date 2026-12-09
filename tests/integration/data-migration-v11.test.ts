// @vitest-environment node
import 'fake-indexeddb/auto';
import Dexie from 'dexie';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { type ExamScoreSnapshot } from '../../shared/sync-contract';
import { BackupPayloadV1Schema } from '../../src/core/schemas/backup.schema';
import {
  CloudSyncEngine,
  ExamStudioDatabase,
  canonicalStringify,
  checkGuestMigrationNeeded,
  clearGuestMigrationDecision,
  exportGuestBackupForDownload,
  fetchAuthSession,
  getLatestPreMigrationBackup,
  hashUserIdPrefix,
  inspectGuestData,
  resumeInterruptedMigrationIfAny,
  runGuestToAccountMigration,
  runWithoutSyncOutbox,
  type MigrationJournalEntry,
} from '../../src/storage';
import { createWorkerHandler } from '../../worker/index';
import {
  SYNTHETIC_ALICE,
  TEST_ORIGIN,
  createD1TestHarness,
  createTestClock,
  createTestEnv,
  createTestRsaOidcAdapter,
  performGoogleSignIn,
  type D1TestHarness,
} from './d1TestHarness';

/**
 * Exact Exam Studio v1.1.0 Dexie version(1) schema (copied verbatim for genuine upgrade testing).
 */
const V1_1_0_STORES = {
  appSettings: 'id',
  questionProgress: 'id, subjectId, [subjectId+questionId], questionId, lastAttemptAt, updatedAt',
  questionDrafts: 'id, subjectId, [subjectId+questionId], questionId, updatedAt',
  practiceSessions: 'sessionId, subjectId, updatedAt, startedAt',
  examAttempts: 'attemptId, subjectId, [subjectId+status], examId, status, startedAt, updatedAt',
  mistakes:
    'id, subjectId, [subjectId+reviewStatus], [subjectId+chapterId], questionId, reviewStatus, lastWrongAt, updatedAt',
  bookmarks: 'id, subjectId, [subjectId+chapterId], questionId, createdAt, updatedAt',
  lessonProgress: 'id, subjectId, [subjectId+lessonId], lessonId, completedAt, updatedAt',
  flashcardProgress:
    'id, subjectId, [subjectId+nextDueAt], [subjectId+chapterId], flashcardId, nextDueAt, updatedAt',
  roadmapPlans: 'id, subjectId, updatedAt',
  readingProgress: 'id, subjectId, [subjectId+materialId], materialId, isCustomPdf, updatedAt',
  issueReports: 'reportId, subjectId, [subjectId+status], questionId, status, createdAt, updatedAt',
  customPdfs: 'pdfId, subjectId, sha256, fileName, importedAt, updatedAt',
} as const;

const FROZEN_SNAPSHOT_75: ExamScoreSnapshot = {
  totalQuestions: 4,
  answeredCount: 4,
  blankCount: 0,
  verifiedTotal: 4,
  verifiedCorrect: 3,
  verifiedIncorrect: 1,
  verifiedBlank: 0,
  officialAccuracyPercent: 75,
  provisionalTotal: 0,
  provisionalMatch: 0,
  provisionalMismatch: 0,
  provisionalBlank: 0,
  provisionalAccuracyPercent: null,
  conflictingCount: 0,
  unverifiedCount: 0,
  elapsedSeconds: 615,
  byChapter: {
    'it3190-ch-02': {
      total: 4,
      verifiedTotal: 4,
      verifiedCorrect: 3,
      provisionalTotal: 0,
      provisionalMatch: 0,
      ungradedTotal: 0,
      blank: 0,
    },
  },
  perQuestion: {
    'it3190-q-01': {
      questionId: 'it3190-q-01',
      selectedOptionIds: ['opt-a'],
      verificationStatus: 'VERIFIED',
      verdict: 'correct',
      countedInOfficialScore: true,
      countedInProvisionalScore: false,
      answerContractVersion: 1,
    },
  },
};

const BASE_TIME = Date.parse('2026-06-01T10:00:00.000Z');
let fixtureSeq = 0;

async function createPopulatedV1GuestDatabase(): Promise<string> {
  fixtureSeq += 1;
  const dbName = `legacy_v1_guest_${fixtureSeq}`;
  const rawV1 = new Dexie(dbName);
  rawV1.version(1).stores({ ...V1_1_0_STORES });
  await rawV1.open();

  await rawV1.transaction('rw', rawV1.tables, async () => {
    await rawV1.table('appSettings').put({
      id: 'singleton',
      theme: 'dark',
      fontSize: 'lg',
      compactMode: true,
      examDates: { it3190: '2026-07-08', it3180: null, it3120: null },
      dailyMinutes: { it3190: 60, it3180: 95, it3120: 60 },
      lastVisitedRoute: '/subject/it3190/practice',
      lastSubjectId: 'it3190',
      schemaNoticeDismissed: true,
      updatedAt: BASE_TIME,
    });
    await rawV1.table('questionProgress').bulkPut([
      {
        id: 'it3190:it3190-q-01',
        subjectId: 'it3190',
        questionId: 'it3190-q-01',
        attemptCount: 4,
        correctCount: 3,
        wrongCount: 1,
        lastSelectedOptionIds: ['opt-a'],
        lastVerdict: 'correct',
        lastVerificationStatus: 'VERIFIED',
        answerContractVersion: 1,
        contentVersion: '1.0.0',
        firstAttemptAt: BASE_TIME - 100_000,
        lastAttemptAt: BASE_TIME,
        updatedAt: BASE_TIME,
      },
      {
        id: 'it3180:it3180-q-02',
        subjectId: 'it3180',
        questionId: 'it3180-q-02',
        attemptCount: 2,
        correctCount: 1,
        wrongCount: 1,
        lastSelectedOptionIds: ['opt-b'],
        lastVerdict: 'incorrect',
        lastVerificationStatus: 'VERIFIED',
        answerContractVersion: 1,
        contentVersion: '1.0.0',
        firstAttemptAt: BASE_TIME - 50_000,
        lastAttemptAt: BASE_TIME,
        updatedAt: BASE_TIME,
      },
    ]);
    await rawV1.table('questionDrafts').put({
      id: 'it3190:it3190-q-03',
      subjectId: 'it3190',
      questionId: 'it3190-q-03',
      selectedOptionIds: ['opt-c'],
      scratchpad: 'nháp bài cũ v1.1.0',
      revealedHintLevel: 2,
      collapsedHintLevels: [1],
      answerContractVersion: 1,
      contentVersion: '1.0.0',
      updatedAt: BASE_TIME,
    });
    await rawV1.table('practiceSessions').put({
      sessionId: 'practice-active-it3190',
      subjectId: 'it3190',
      activeQuestionId: 'it3190-q-03',
      questionIds: ['it3190-q-01', 'it3190-q-03'],
      filters: { chapterId: 'it3190-ch-01' },
      scopeLabel: 'Chương 1',
      startedAt: BASE_TIME - 20_000,
      updatedAt: BASE_TIME,
    });
    await rawV1.table('examAttempts').put({
      attemptId: 'att-it3190-legacy-01',
      subjectId: 'it3190',
      revision: 3,
      mistakesSynced: true,
      mode: 'original_exam',
      examId: 'it3190-exam-20241-final',
      title: 'Cuối kỳ IT3190 2024.1',
      accessMode: 'strict_exam',
      status: 'submitted',
      includeProvisional: false,
      durationMinutes: 60,
      startedAt: BASE_TIME - 700_000,
      deadlineAt: BASE_TIME + 2_900_000,
      submittedAt: BASE_TIME - 85_000,
      questionOrder: ['it3190-q-01', 'it3190-q-02', 'it3190-q-03', 'it3190-q-04'],
      activeQuestionId: 'it3190-q-04',
      flaggedQuestionIds: ['it3190-q-02'],
      answers: { 'it3190-q-01': ['opt-a'] },
      snapshot: FROZEN_SNAPSHOT_75,
      updatedAt: BASE_TIME - 85_000,
    });
    await rawV1.table('mistakes').put({
      id: 'it3190:it3190-q-01',
      subjectId: 'it3190',
      questionId: 'it3190-q-01',
      chapterId: 'it3190-ch-01',
      topicId: 'it3190-tp-01',
      wrongCount: 2,
      lastWrongAt: BASE_TIME - 10_000,
      lastSelectedOptionIds: ['opt-d'],
      // Stored oldest -> newest to confirm descending normalization during migration
      history: [
        { attemptKey: 'legacy-k1', context: 'practice', selectedOptionIds: ['opt-b'], timestamp: BASE_TIME - 40_000 },
        { attemptKey: 'legacy-k2', context: 'practice', selectedOptionIds: ['opt-d'], timestamp: BASE_TIME - 10_000 },
      ],
      reviewStatus: 'reviewing',
      personalNote: 'xem lại định lý Bayes',
      updatedAt: BASE_TIME - 10_000,
    });
    await rawV1.table('bookmarks').put({
      id: 'it3120:it3120-q-05',
      subjectId: 'it3120',
      questionId: 'it3120-q-05',
      chapterId: 'it3120-ch-02',
      note: 'phân biệt aggregation vs composition',
      createdAt: BASE_TIME - 60_000,
      updatedAt: BASE_TIME,
    });
    await rawV1.table('lessonProgress').bulkPut([
      {
        id: 'it3190:it3190-les-01',
        subjectId: 'it3190',
        lessonId: 'it3190-les-01',
        openedAt: BASE_TIME - 90_000,
        lastViewedAt: BASE_TIME - 30_000,
        completedAt: BASE_TIME - 30_000,
        scrollPosition: 800,
        updatedAt: BASE_TIME - 30_000,
      },
      {
        id: 'it3180:it3180-les-02',
        subjectId: 'it3180',
        lessonId: 'it3180-les-02',
        openedAt: BASE_TIME - 25_000,
        lastViewedAt: BASE_TIME,
        scrollPosition: 120,
        updatedAt: BASE_TIME,
      },
    ]);
    await rawV1.table('flashcardProgress').put({
      id: 'it3190:it3190-fc-04',
      subjectId: 'it3190',
      flashcardId: 'it3190-fc-04',
      chapterId: 'it3190-ch-01',
      reviewCount: 3,
      againCount: 1,
      streak: 2,
      easeFactor: 2.3,
      intervalDays: 3,
      lastRating: 'good',
      lastReviewedAt: BASE_TIME - 5_000,
      nextDueAt: BASE_TIME + 259_200_000,
      updatedAt: BASE_TIME - 5_000,
    });
    await rawV1.table('roadmapPlans').put({
      id: 'it3190',
      subjectId: 'it3190',
      startDate: '2026-05-25',
      targetExamDate: '2026-07-08',
      dailyMinutes: 60,
      completedTaskIds: ['day-1-read', 'day-1-quiz'],
      updatedAt: BASE_TIME,
    });
    await rawV1.table('readingProgress').bulkPut([
      {
        id: 'it3190:it3190-mat-001',
        subjectId: 'it3190',
        materialId: 'it3190-mat-001',
        isCustomPdf: false,
        lastPage: 22,
        totalPages: 55,
        zoomPercent: 135,
        pageBookmarks: [{ page: 12, label: 'Gradient descent', createdAt: BASE_TIME }],
        updatedAt: BASE_TIME,
      },
      {
        id: 'it3190:pdf-local-01',
        subjectId: 'it3190',
        materialId: 'pdf-local-01',
        isCustomPdf: true,
        lastPage: 6,
        totalPages: 12,
        zoomPercent: 110,
        pageBookmarks: [],
        updatedAt: BASE_TIME,
      },
    ]);
    await rawV1.table('issueReports').put({
      reportId: 'rep-legacy-01',
      subjectId: 'it3180',
      questionId: 'it3180-q-02',
      category: 'KATEX_OR_TYPO',
      description: 'Thiếu dấu ngoặc ở câu dẫn',
      status: 'open',
      createdAt: BASE_TIME - 15_000,
      updatedAt: BASE_TIME - 15_000,
    });
    await rawV1.table('customPdfs').put({
      pdfId: 'pdf-local-01',
      subjectId: 'it3190',
      fileName: 'de-cuong-ca-nhan.pdf',
      sizeBytes: 17,
      sha256: 'a'.repeat(64),
      pageCount: 12,
      localOnly: true,
      blob: new Blob(['%PDF-1.4 personal'], { type: 'application/pdf' }),
      importedAt: BASE_TIME - 200_000,
      updatedAt: BASE_TIME - 200_000,
    });
  });

  rawV1.close();
  return dbName;
}

describe('Existing v1.1.0 Dexie upgrade & migration scenarios (S2, S15, S16)', () => {
  const dbNamesToDelete: string[] = [];
  const openInstances: ExamStudioDatabase[] = [];
  const userIdsUsed: string[] = [];
  let d1: D1TestHarness | null = null;

  beforeEach(() => {
    vi.spyOn(Date, 'now').mockReturnValue(BASE_TIME + 60_000);
  });

  afterEach(async () => {
    for (const inst of openInstances.splice(0)) {
      inst.close();
    }
    for (const name of dbNamesToDelete.splice(0)) {
      await Dexie.delete(name);
    }
    for (const uid of userIdsUsed.splice(0)) {
      clearGuestMigrationDecision(await hashUserIdPrefix(uid));
    }
    if (d1) {
      d1.close();
      d1 = null;
    }
    vi.restoreAllMocks();
  });

  async function openGuestFromV1(): Promise<ExamStudioDatabase> {
    const name = await createPopulatedV1GuestDatabase();
    dbNamesToDelete.push(name);
    const guestDb = new ExamStudioDatabase(name, { enableSyncOutbox: false });
    await guestDb.open();
    openInstances.push(guestDb);
    return guestDb;
  }

  async function openFreshAccountDb(label: string): Promise<ExamStudioDatabase> {
    fixtureSeq += 1;
    const name = `mig_acct_${label}_${fixtureSeq}`;
    dbNamesToDelete.push(name);
    const acctDb = new ExamStudioDatabase(name, { enableSyncOutbox: true });
    await acctDb.open();
    openInstances.push(acctDb);
    return acctDb;
  }

  it('S2: Non-destructive v1.1.0 -> v2 upgrade preserves all 13 stores and migrates Guest -> Account A into real Worker D1 without syncing custom PDFs or local-only fields', async () => {
    const guestDb = await openGuestFromV1();

    // Verify 100% lossless v1 -> v2 upgrade across all 13 original stores
    expect(guestDb.verno).toBe(2);
    expect(await guestDb._syncOutbox.count()).toBe(0);
    expect((await guestDb.appSettings.get('singleton'))?.theme).toBe('dark');
    expect(await guestDb.questionProgress.count()).toBe(2);
    expect((await guestDb.questionDrafts.get('it3190:it3190-q-03'))?.answerContractVersion).toBe(1);
    expect(await guestDb.practiceSessions.count()).toBe(1);
    expect(canonicalStringify((await guestDb.examAttempts.get('att-it3190-legacy-01'))?.snapshot)).toBe(
      canonicalStringify(FROZEN_SNAPSHOT_75),
    );
    expect(await guestDb.mistakes.count()).toBe(1);
    expect(await guestDb.bookmarks.count()).toBe(1);
    expect(await guestDb.lessonProgress.count()).toBe(2);
    expect(await guestDb.flashcardProgress.count()).toBe(1);
    expect(await guestDb.roadmapPlans.count()).toBe(1);
    expect(await guestDb.readingProgress.count()).toBe(2);
    expect(await guestDb.issueReports.count()).toBe(1);
    const localPdf = await guestDb.customPdfs.get('pdf-local-01');
    expect(localPdf?.fileName).toBe('de-cuong-ca-nhan.pdf');
    expect(localPdf?.sizeBytes).toBe(17);

    // Inspect summary counts (14 syncable records; customPdf excluded from syncable total)
    const summary = await inspectGuestData(guestDb);
    expect(summary.hasData).toBe(true);
    expect(summary.counts).toEqual({
      questionProgress: 2,
      questionDrafts: 1,
      practiceSessions: 1,
      examAttempts: 1,
      mistakes: 1,
      bookmarks: 1,
      lessonProgress: 2,
      flashcardProgress: 1,
      roadmapPlans: 1,
      readingProgressPublic: 1,
      issueReports: 1,
      appSettingsCustomized: 1,
      customPdfsLocalOnly: 1,
      customPdfsBytes: 17,
    });
    expect(summary.totalSyncableRecords).toBe(14);
    expect(summary.subjectsPresent).toEqual(['it3190', 'it3180', 'it3120']);

    // Downloadable guest backup parses strictly under BackupPayloadV1Schema
    const downloadable = await exportGuestBackupForDownload(guestDb);
    expect(BackupPayloadV1Schema.safeParse(JSON.parse(downloadable)).success).toBe(true);

    // Wire real Worker + D1 session for Alice
    const clock = createTestClock(new Date(BASE_TIME + 60_000).toISOString());
    d1 = createD1TestHarness();
    const env = createTestEnv(d1.db);
    const oidc = await createTestRsaOidcAdapter({ now: clock.now });
    const handler = createWorkerHandler({ oidc: oidc.adapter, now: clock.now });
    const signIn = await performGoogleSignIn({
      handler,
      env,
      oidc,
      profile: SYNTHETIC_ALICE,
      deviceId: 'dev-alice-mig-001',
    });
    const fetchImpl: typeof fetch = async (input, init) => {
      const url = new URL(typeof input === 'string' ? input : input.toString(), TEST_ORIGIN);
      const method = (init?.method ?? 'GET').toUpperCase();
      const headers = new Headers(init?.headers);
      if (signIn.sessionCookieHeader) headers.set('Cookie', signIn.sessionCookieHeader);
      if (method === 'POST' || method === 'DELETE') {
        headers.set('Origin', TEST_ORIGIN);
        headers.set('Sec-Fetch-Site', 'same-origin');
      }
      return handler.fetch(new Request(url, { method, headers, body: init?.body }), env);
    };
    const session = await fetchAuthSession(undefined, fetchImpl);
    if (!session.authenticated) throw new Error('Expected authenticated session');
    const userId = session.user.userId;
    userIdsUsed.push(userId);

    const accountDb = await openFreshAccountDb('s2');
    const check = await checkGuestMigrationNeeded(userId, accountDb, guestDb);
    expect(check.needed).toBe(true);
    expect(check.interrupted).toBe(false);
    expect(check.existingCloudRecords).toBe(0);

    const result = await runGuestToAccountMigration({
      userId,
      accountDb,
      guestDb,
      decision: { mode: 'merge', clearGuestAfterMerge: true },
    });
    expect(result.mode).toBe('merge');
    expect(result.alreadyCompleted).toBe(false);
    expect(result.mergedRecords).toBe(14);
    expect(result.preservedCloudRecords).toBe(0);
    expect(result.enqueuedMutations).toBe(14);
    expect(result.localOnlyPdfsSkipped).toBe(1);
    expect(result.guestCleared).toBe(true);
    expect(result.backupSaved).toBe(true);

    // Pre-migration BackupPayloadV1 snapshot saved in _migrationJournal
    const backup = await getLatestPreMigrationBackup(accountDb);
    expect(backup).not.toBeNull();
    const parsedBackup = BackupPayloadV1Schema.parse(JSON.parse(backup!.backupJson));
    expect(parsedBackup.tables.bookmarks).toHaveLength(1);
    expect(parsedBackup.tables.customPdfsMeta).toHaveLength(1);

    // Deterministic mig: outbox keys, normalized mistake order, zero local-only leaks
    const outbox = await accountDb._syncOutbox.toArray();
    expect(outbox).toHaveLength(14);
    expect(outbox.every((entry) => entry.idempotencyKey.startsWith('mig:'))).toBe(true);
    expect(outbox.some((entry) => entry.entityKey.includes('pdf-local-01'))).toBe(false);
    const settingsMut = outbox.find((e) => e.entityType === 'app_settings');
    expect(settingsMut?.payload && 'theme' in settingsMut.payload).toBe(false);
    const readMut = outbox.find((e) => e.entityType === 'reading_progress');
    expect(readMut?.payload && 'zoomPercent' in readMut.payload).toBe(false);
    const mistakeMut = outbox.find((e) => e.entityType === 'mistake');
    expect((mistakeMut?.payload as { history: Array<{ attemptKey: string }> }).history.map((h) => h.attemptKey)).toEqual([
      'legacy-k2',
      'legacy-k1',
    ]);

    // Guest DB syncable rows cleared while customPdf, custom readingProgress, and theme remain intact
    expect((await inspectGuestData(guestDb)).totalSyncableRecords).toBe(0);
    expect((await guestDb.customPdfs.get('pdf-local-01'))?.fileName).toBe('de-cuong-ca-nhan.pdf');
    expect((await guestDb.readingProgress.get('it3190:pdf-local-01'))?.lastPage).toBe(6);
    expect((await guestDb.appSettings.get('singleton'))?.theme).toBe('dark');

    // Visual theme carried locally onto accountDb as initial preference
    expect((await accountDb.appSettings.get('singleton'))?.theme).toBe('dark');

    // Push all 14 migrated records cleanly into real Worker D1
    const engine = new CloudSyncEngine({
      userId,
      database: accountDb,
      deviceId: 'dev-alice-mig-001',
      fetchImpl,
      debounceMs: 60_000,
    });
    const syncRes = await engine.syncNow({ reason: 'post_migration' });
    engine.stop();
    expect(syncRes.ok).toBe(true);
    expect(await accountDb._syncOutbox.count()).toBe(0);
    const d1Count = d1.rawDb.prepare('SELECT COUNT(*) AS cnt FROM sync_records WHERE user_id = ? AND deleted = 0').get(userId) as {
      cnt: number;
    };
    expect(d1Count.cnt).toBe(14);
  });

  it('S15: Existing cloud account supports both keep_separate (untouched) and merge (preserves cloud records & frozen snapshot without double-counting)', async () => {
    // Part A: keep_separate leaves both guest and account untouched
    const guestSep = await openGuestFromV1();
    const acctSep = await openFreshAccountDb('s15_sep');
    const userSep = 'user-s15-separate';
    userIdsUsed.push(userSep);

    await acctSep.bookmarks.put({
      id: 'it3190:it3190-q-cloud-only',
      subjectId: 'it3190',
      questionId: 'it3190-q-cloud-only',
      chapterId: 'it3190-ch-01',
      note: 'dữ liệu đám mây sẵn có',
      createdAt: BASE_TIME,
      updatedAt: BASE_TIME,
    });
    await acctSep._syncOutbox.clear();

    const sepRes = await runGuestToAccountMigration({
      userId: userSep,
      accountDb: acctSep,
      guestDb: guestSep,
      decision: { mode: 'keep_separate' },
    });
    expect(sepRes.mode).toBe('keep_separate');
    expect(sepRes.mergedRecords).toBe(0);
    expect(sepRes.preservedCloudRecords).toBe(1);
    expect(sepRes.enqueuedMutations).toBe(0);
    expect(sepRes.guestCleared).toBe(false);
    expect(await acctSep.bookmarks.count()).toBe(1);
    expect((await inspectGuestData(guestSep)).totalSyncableRecords).toBe(14);
    expect((await checkGuestMigrationNeeded(userSep, acctSep, guestSep)).needed).toBe(false);

    // Part B: merge combines distinct + overlapping records without overwriting frozen snapshots or double-counting
    const guestMerge = await openGuestFromV1();
    const acctMerge = await openFreshAccountDb('s15_merge');
    const userMerge = 'user-s15-merge';
    userIdsUsed.push(userMerge);

    await runWithoutSyncOutbox(acctMerge, async () => {
      await acctMerge.bookmarks.bulkPut([
        {
          id: 'it3190:it3190-q-cloud-only',
          subjectId: 'it3190',
          questionId: 'it3190-q-cloud-only',
          chapterId: 'it3190-ch-01',
          note: 'cloud distinct bookmark',
          createdAt: BASE_TIME,
          updatedAt: BASE_TIME,
        },
        {
          id: 'it3120:it3120-q-05',
          subjectId: 'it3120',
          questionId: 'it3120-q-05',
          chapterId: 'it3120-ch-02',
          note: 'cloud note on same bookmark',
          createdAt: BASE_TIME - 10_000,
          updatedAt: BASE_TIME + 10_000,
        },
      ]);
      // Identical overlapping questionProgress bootstrapped from cloud (attemptCount=4) must NOT double-count to 8
      await acctMerge.questionProgress.put({
        id: 'it3190:it3190-q-01',
        subjectId: 'it3190',
        questionId: 'it3190-q-01',
        attemptCount: 4,
        correctCount: 3,
        wrongCount: 1,
        lastSelectedOptionIds: ['opt-a'],
        lastVerdict: 'correct',
        lastVerificationStatus: 'VERIFIED',
        answerContractVersion: 1,
        contentVersion: '1.0.0',
        firstAttemptAt: BASE_TIME - 100_000,
        lastAttemptAt: BASE_TIME,
        updatedAt: BASE_TIME,
      });
      // Identical overlapping closed exam attempt stays single row with untouched frozen snapshot
      await acctMerge.examAttempts.put({
        attemptId: 'att-it3190-legacy-01',
        subjectId: 'it3190',
        revision: 3,
        mistakesSynced: true,
        mode: 'original_exam',
        examId: 'it3190-exam-20241-final',
        title: 'Cuối kỳ IT3190 2024.1',
        accessMode: 'strict_exam',
        status: 'submitted',
        includeProvisional: false,
        durationMinutes: 60,
        startedAt: BASE_TIME - 700_000,
        deadlineAt: BASE_TIME + 2_900_000,
        submittedAt: BASE_TIME - 85_000,
        questionOrder: ['it3190-q-01', 'it3190-q-02', 'it3190-q-03', 'it3190-q-04'],
        activeQuestionId: 'it3190-q-04',
        flaggedQuestionIds: ['it3190-q-02'],
        answers: { 'it3190-q-01': ['opt-a'] },
        snapshot: FROZEN_SNAPSHOT_75,
        updatedAt: BASE_TIME - 85_000,
      });
      // Overlapping mistake with 1 shared key + 1 new cloud key -> wrongCount = 3 (not 4)
      await acctMerge.mistakes.put({
        id: 'it3190:it3190-q-01',
        subjectId: 'it3190',
        questionId: 'it3190-q-01',
        chapterId: 'it3190-ch-01',
        topicId: 'it3190-tp-01',
        wrongCount: 2,
        lastWrongAt: BASE_TIME + 5_000,
        lastSelectedOptionIds: ['opt-c'],
        history: [
          { attemptKey: 'cloud-k3', context: 'practice', selectedOptionIds: ['opt-c'], timestamp: BASE_TIME + 5_000 },
          { attemptKey: 'legacy-k2', context: 'practice', selectedOptionIds: ['opt-d'], timestamp: BASE_TIME - 10_000 },
        ],
        reviewStatus: 'unresolved',
        personalNote: 'cloud mistake note',
        updatedAt: BASE_TIME + 5_000,
      });
    });

    const pre = await checkGuestMigrationNeeded(userMerge, acctMerge, guestMerge);
    expect(pre.needed).toBe(true);
    expect(pre.existingCloudRecords).toBe(5);

    const mergeRes = await runGuestToAccountMigration({
      userId: userMerge,
      accountDb: acctMerge,
      guestDb: guestMerge,
      decision: { mode: 'merge', clearGuestAfterMerge: false },
    });
    expect(mergeRes.preservedCloudRecords).toBe(4); // 4 overlapping keys collided and were preserved/merged
    expect(mergeRes.mergedRecords).toBeGreaterThanOrEqual(12); // 10 new guest keys + merged bookmark & mistake
    expect(await acctMerge.bookmarks.get('it3190:it3190-q-cloud-only')).toBeDefined();
    const mergedBm = await acctMerge.bookmarks.get('it3120:it3120-q-05');
    expect(mergedBm?.note).toContain('cloud note on same bookmark');
    expect(mergedBm?.note).toContain('phân biệt aggregation vs composition');
    expect((await acctMerge.questionProgress.get('it3190:it3190-q-01'))?.attemptCount).toBe(4);
    expect(await acctMerge.examAttempts.count()).toBe(1);
    expect(canonicalStringify((await acctMerge.examAttempts.get('att-it3190-legacy-01'))?.snapshot)).toBe(
      canonicalStringify(FROZEN_SNAPSHOT_75),
    );
    const mergedMistake = await acctMerge.mistakes.get('it3190:it3190-q-01');
    expect(mergedMistake?.wrongCount).toBe(3);
    expect(mergedMistake?.history.map((h) => h.attemptKey)).toEqual(['cloud-k3', 'legacy-k2', 'legacy-k1']);
  });

  it.each(['backup_saved', 'merging', 'enqueued'] as const)(
    'S16: Resumes interrupted migration cleanly from intermediate state "%s" with zero double-counting and strict idempotency',
    async (crashedState) => {
      const guestDb = await openGuestFromV1();
      const accountDb = await openFreshAccountDb(`s16_${crashedState}`);
      const userId = `user-s16-${crashedState}`;
      userIdsUsed.push(userId);
      const userIdHash = await hashUserIdPrefix(userId);
      const summary = await inspectGuestData(guestDb);
      const migrationId = `mig:${userIdHash}:${summary.digest.slice(0, 16)}`;

      if (crashedState === 'enqueued') {
        // Simulate crash immediately after atomic rw commit wrote merged records + outbox + state='enqueued'
        await runGuestToAccountMigration({
          userId,
          accountDb,
          guestDb,
          decision: { mode: 'merge', clearGuestAfterMerge: false },
        });
        clearGuestMigrationDecision(userIdHash);
        const committed = (await accountDb._migrationJournal.get(migrationId))!;
        await accountDb._migrationJournal.put({
          ...committed,
          state: 'enqueued',
          clearGuestAfterMerge: true,
          completedAt: undefined,
        });
      } else {
        const journal: MigrationJournalEntry = {
          id: migrationId,
          userIdHash,
          guestDigest: summary.digest,
          decision: 'merge',
          state: crashedState,
          clearGuestAfterMerge: false,
          backupJson: await exportGuestBackupForDownload(guestDb),
          countsByTable: summary.counts,
          mergedRecords: 0,
          preservedCloudRecords: 0,
          enqueuedMutations: 0,
          localOnlyPdfsSkipped: summary.counts.customPdfsLocalOnly,
          startedAt: BASE_TIME,
          updatedAt: BASE_TIME + 1_000,
        };
        await accountDb._migrationJournal.put(journal);
      }

      const check = await checkGuestMigrationNeeded(userId, accountDb, guestDb);
      expect(check.interrupted).toBe(true);
      expect(check.needed).toBe(false);

      const resumed = await resumeInterruptedMigrationIfAny(userId, accountDb, guestDb);
      expect(resumed).not.toBeNull();
      expect(resumed?.alreadyCompleted).toBe(false);
      expect(resumed?.mergedRecords).toBe(14);
      expect((await inspectGuestData(accountDb)).totalSyncableRecords).toBe(14);
      expect((await accountDb.questionProgress.get('it3190:it3190-q-01'))?.attemptCount).toBe(4);
      expect((await accountDb.mistakes.get('it3190:it3190-q-01'))?.wrongCount).toBe(2);
      expect((await accountDb.flashcardProgress.get('it3190:it3190-fc-04'))?.reviewCount).toBe(3);

      // No unfinished migration remains
      expect(await resumeInterruptedMigrationIfAny(userId, accountDb, guestDb)).toBeNull();

      if (crashedState === 'enqueued') {
        expect(resumed?.guestCleared).toBe(true);
        expect((await inspectGuestData(guestDb)).totalSyncableRecords).toBe(0);
        expect(await guestDb.customPdfs.get('pdf-local-01')).toBeDefined();
      } else {
        expect(resumed?.guestCleared).toBe(false);
        // Re-running migration for the exact same guest digest is strictly idempotent
        const repeat = await runGuestToAccountMigration({
          userId,
          accountDb,
          guestDb,
          decision: { mode: 'merge', clearGuestAfterMerge: false },
        });
        expect(repeat.alreadyCompleted).toBe(true);
        expect((await accountDb.questionProgress.get('it3190:it3190-q-01'))?.attemptCount).toBe(4);
        expect((await accountDb.mistakes.get('it3190:it3190-q-01'))?.wrongCount).toBe(2);
        expect((await accountDb.flashcardProgress.get('it3190:it3190-fc-04'))?.reviewCount).toBe(3);
      }
    },
  );
});
