import 'fake-indexeddb/auto';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  ExamAttemptConflictError,
  ExamStudioDatabase,
  IncompatibleBackupError,
  MAX_BACKUP_PAYLOAD_BYTES,
  checkStorageHealth,
  countTotalLearningRecords,
  deleteCustomPdf,
  exportBackup,
  exportBackupJson,
  getAppSettings,
  getCustomPdfUsage,
  importBackup,
  inspectBackupFile,
  makeScopedId,
  parseBackupJson,
  resetSubjectData,
  saveCustomPdf,
  saveExamAttemptAtomic,
  updateAppSettings,
} from '@/storage';
import type {
  BookmarkRecord,
  ExamAttemptRecord,
  MistakeRecord,
  QuestionDraftRecord,
  QuestionProgressRecord,
  SubjectId,
} from '@/core/types';

function makeProgress(
  subjectId: SubjectId,
  questionId: string,
  overrides: Partial<QuestionProgressRecord> = {},
): QuestionProgressRecord {
  return {
    id: makeScopedId(subjectId, questionId),
    subjectId,
    questionId,
    attemptCount: 1,
    correctCount: 1,
    wrongCount: 0,
    lastSelectedOptionIds: ['opt-a'],
    lastVerdict: 'correct',
    answerContractVersion: 1,
    contentVersion: '1.0.0',
    firstAttemptAt: 1000,
    lastAttemptAt: 1000,
    updatedAt: 1000,
    ...overrides,
  };
}

function makeBookmark(
  subjectId: SubjectId,
  questionId: string,
  chapterId: string,
  note: string,
  updatedAt = 1000,
): BookmarkRecord {
  return {
    id: makeScopedId(subjectId, questionId),
    subjectId,
    questionId,
    chapterId,
    note,
    createdAt: 1000,
    updatedAt,
  };
}

function makeAttempt(
  subjectId: SubjectId,
  attemptId: string,
  overrides: Partial<ExamAttemptRecord> = {},
): ExamAttemptRecord {
  return {
    attemptId,
    subjectId,
    revision: 1,
    mistakesSynced: false,
    mode: 'custom',
    examId: null,
    title: `Mock ${subjectId.toUpperCase()}`,
    accessMode: 'strict_exam',
    status: 'in_progress',
    includeProvisional: false,
    durationMinutes: 30,
    startedAt: 10_000,
    deadlineAt: 1_810_000,
    questionOrder: [`${subjectId}-q-01`],
    activeQuestionId: `${subjectId}-q-01`,
    flaggedQuestionIds: [],
    answers: {},
    updatedAt: 10_000,
    ...overrides,
  };
}

function makeMistake(
  subjectId: SubjectId,
  questionId: string,
  chapterId: string,
): MistakeRecord {
  return {
    id: makeScopedId(subjectId, questionId),
    subjectId,
    questionId,
    chapterId,
    topicId: `${subjectId}-tp-01`,
    wrongCount: 1,
    lastWrongAt: 2000,
    lastSelectedOptionIds: ['opt-b'],
    history: [
      {
        attemptKey: 'att-1',
        context: 'mock_exam',
        attemptId: 'att-1',
        selectedOptionIds: ['opt-b'],
        timestamp: 2000,
      },
    ],
    reviewStatus: 'unresolved',
    personalNote: '',
    updatedAt: 2000,
  };
}

let dbSeq = 0;

describe('Dexie storage isolation, optimistic locking & backup layer', () => {
  let testDb: ExamStudioDatabase;

  beforeEach(async () => {
    dbSeq += 1;
    testDb = new ExamStudioDatabase(`exam_studio_test_${Date.now()}_${dbSeq}`);
    await testDb.open();
  });

  afterEach(async () => {
    vi.restoreAllMocks();
    testDb.close();
    await testDb.delete();
  });

  it('strictly isolates it3190, it3180, and it3120 on resetSubjectData', async () => {
    await updateAppSettings(
      {
        theme: 'dark',
        examDates: { it3190: '2027-01-10', it3180: '2027-01-14', it3120: '2027-01-18' },
        dailyMinutes: { it3190: 90, it3180: 45, it3120: 75 },
        lastSubjectId: 'it3190',
      },
      testDb,
    );

    await testDb.questionProgress.bulkPut([
      makeProgress('it3190', 'it3190-q-01'),
      makeProgress('it3180', 'it3180-q-01'),
      makeProgress('it3120', 'it3120-q-01'),
    ]);
    await testDb.bookmarks.bulkPut([
      makeBookmark('it3190', 'it3190-q-01', 'it3190-ch-01', 'ml note'),
      makeBookmark('it3180', 'it3180-q-01', 'it3180-ch-01', 'se note'),
      makeBookmark('it3120', 'it3120-q-01', 'it3120-ch-01', 'sad note'),
    ]);
    await saveCustomPdf(
      {
        pdfId: 'pdf-ml',
        subjectId: 'it3190',
        fileName: 'ml-notes.pdf',
        sizeBytes: 12,
        blob: new Blob(['%PDF-1.4 ml!'], { type: 'application/pdf' }),
        importedAt: 1000,
        updatedAt: 1000,
      },
      testDb,
    );
    await saveCustomPdf(
      {
        pdfId: 'pdf-se',
        subjectId: 'it3180',
        fileName: 'se-notes.pdf',
        sizeBytes: 12,
        blob: new Blob(['%PDF-1.4 se!'], { type: 'application/pdf' }),
        importedAt: 1000,
        updatedAt: 1000,
      },
      testDb,
    );

    // Default reset clears IT3190 learning data while preserving custom PDFs & other subjects
    const res = await resetSubjectData('it3190', { database: testDb });
    expect(res.subjectId).toBe('it3190');
    expect(res.deletedRecords).toBe(2);
    expect(res.customPdfsDeleted).toBe(0);

    expect(await countTotalLearningRecords('it3190', testDb)).toBe(0);
    expect(await countTotalLearningRecords('it3180', testDb)).toBe(2);
    expect(await countTotalLearningRecords('it3120', testDb)).toBe(2);
    expect((await getCustomPdfUsage('it3190', testDb)).count).toBe(1);

    const settings = await getAppSettings(testDb);
    expect(settings.theme).toBe('dark');
    expect(settings.examDates).toEqual({
      it3190: null,
      it3180: '2027-01-14',
      it3120: '2027-01-18',
      it3100: null,
    });
    expect(settings.lastSubjectId).toBeNull();

    // Reset with includeCustomPdfs deletes ONLY it3190's custom PDF
    const res2 = await resetSubjectData('it3190', {
      includeCustomPdfs: true,
      database: testDb,
    });
    expect(res2.customPdfsDeleted).toBe(1);
    expect((await getCustomPdfUsage('it3190', testDb)).count).toBe(0);
    expect((await getCustomPdfUsage('it3180', testDb)).count).toBe(1);
  });

  it('enforces optimistic revision locking on saveExamAttemptAtomic and syncs mistakes atomically', async () => {
    const initial = makeAttempt('it3190', 'att-lock-1', { revision: 1 });
    const created = await saveExamAttemptAtomic(initial, null, [], testDb);
    expect(created.revision).toBe(1);

    // Stale write expecting revision 0 must throw ExamAttemptConflictError
    await expect(
      saveExamAttemptAtomic(
        { ...created, status: 'submitted' },
        0,
        [],
        testDb,
      ),
    ).rejects.toBeInstanceOf(ExamAttemptConflictError);

    // Valid submit passes incremented revision & mistakesSynced: false so DB syncs atomically
    const submitted = await saveExamAttemptAtomic(
      {
        ...created,
        revision: 2,
        status: 'submitted',
        submittedAt: 50_000,
        mistakesSynced: false,
      },
      1,
      [makeMistake('it3190', 'it3190-q-01', 'it3190-ch-01')],
      testDb,
    );
    expect(submitted.revision).toBe(2);
    expect(submitted.mistakesSynced).toBe(true);
    expect(await testDb.mistakes.where('subjectId').equals('it3190').count()).toBe(1);

    // Concurrent overwrite against an already-submitted attempt must fail
    await expect(
      saveExamAttemptAtomic(
        { ...submitted, revision: 3, status: 'submitted' },
        2,
        [],
        testDb,
      ),
    ).rejects.toBeInstanceOf(ExamAttemptConflictError);
  });

  it('isolates single-subject scoped replace backup restore from other subjects', async () => {
    await testDb.bookmarks.bulkPut([
      makeBookmark('it3190', 'it3190-q-old', 'it3190-ch-01', 'old ml', 1000),
      makeBookmark('it3180', 'it3180-q-keep', 'it3180-ch-01', 'keep se', 1000),
      makeBookmark('it3120', 'it3120-q-keep', 'it3120-ch-01', 'keep sad', 1000),
    ]);

    const srcDb = new ExamStudioDatabase(`exam_studio_scoped_${Date.now()}_${dbSeq}`);
    await srcDb.open();
    try {
      await srcDb.bookmarks.put(
        makeBookmark('it3190', 'it3190-q-new', 'it3190-ch-01', 'new ml', 5000),
      );
      const scopedPayload = await exportBackup({ subjectId: 'it3190', database: srcDb });
      expect(scopedPayload.scope).toBe('single_subject');
      expect(scopedPayload.subjectId).toBe('it3190');

      await importBackup(scopedPayload, 'replace', { database: testDb });
      expect(await testDb.bookmarks.get('it3190:it3190-q-old')).toBeUndefined();
      expect(await testDb.bookmarks.get('it3190:it3190-q-new')).toBeDefined();
      expect(await testDb.bookmarks.get('it3180:it3180-q-keep')).toBeDefined();
      expect(await testDb.bookmarks.get('it3120:it3120-q-keep')).toBeDefined();
    } finally {
      srcDb.close();
      await srcDb.delete();
    }
  });

  it('stores custom PDFs strictly locally, excludes binary blobs from JSON backup, and cleans up readingProgress', async () => {
    const saved = await saveCustomPdf(
      {
        pdfId: 'pdf-local-1',
        subjectId: 'it3120',
        fileName: 'uml-custom.pdf',
        sizeBytes: 16,
        blob: new Blob(['%PDF-1.7-BINARY!'], { type: 'application/pdf' }),
        importedAt: 1000,
        updatedAt: 1000,
      },
      testDb,
    );
    expect(saved.localOnly).toBe(true);

    await testDb.readingProgress.put({
      id: makeScopedId('it3120', 'pdf-local-1'),
      subjectId: 'it3120',
      materialId: 'pdf-local-1',
      isCustomPdf: true,
      lastPage: 5,
      totalPages: 20,
      pageBookmarks: [{ page: 5, label: 'Use Case', createdAt: 1000 }],
      updatedAt: 1000,
    });

    const json = await exportBackupJson({ database: testDb });
    expect(json).not.toContain('%PDF-1.7-BINARY!');
    expect(json).toContain('uml-custom.pdf');

    const inspection = await inspectBackupFile(json, testDb);
    expect(inspection.valid).toBe(true);
    expect(inspection.summary?.countsByTable.customPdfsMeta).toBe(1);
    expect(inspection.warnings.some((w) => w.includes('PDF cá nhân'))).toBe(true);

    await deleteCustomPdf('pdf-local-1', testDb);
    expect(await testDb.customPdfs.count()).toBe(0);
    expect(await testDb.readingProgress.count()).toBe(0);

    // Importing backup reports the deleted custom PDF as missing locally
    const imported = await importBackup(inspection.payload!, 'merge', {
      database: testDb,
    });
    expect(imported.missingCustomPdfs).toEqual(['uml-custom.pdf']);
  });

  it('supports replace vs merge backup restore and keeps newer contract version on merge', async () => {
    const oldDraft: QuestionDraftRecord = {
      id: makeScopedId('it3190', 'it3190-q-01'),
      subjectId: 'it3190',
      questionId: 'it3190-q-01',
      selectedOptionIds: ['opt-a'],
      scratchpad: 'old scratch',
      revealedHintLevel: 1,
      collapsedHintLevels: [],
      answerContractVersion: 1,
      contentVersion: '1.0.0',
      updatedAt: 9000,
    };
    const newerContractDraft: QuestionDraftRecord = {
      ...oldDraft,
      selectedOptionIds: ['opt-c'],
      scratchpad: 'v2 scratch',
      answerContractVersion: 2,
      contentVersion: '1.1.0',
      updatedAt: 5000, // older timestamp, HIGHER contract version (REG-013)
    };

    await testDb.bookmarks.put(
      makeBookmark('it3190', 'it3190-q-01', 'it3190-ch-01', 'note local', 2000),
    );
    await testDb.bookmarks.put(
      makeBookmark('it3180', 'it3180-q-01', 'it3180-ch-01', 'only local se', 2000),
    );
    await testDb.questionDrafts.put(newerContractDraft);

    // Build incoming backup from a separate DB
    const srcDb = new ExamStudioDatabase(`exam_studio_src_${Date.now()}_${dbSeq}`);
    await srcDb.open();
    try {
      await srcDb.bookmarks.put(
        makeBookmark('it3190', 'it3190-q-01', 'it3190-ch-01', 'note incoming', 3000),
      );
      await srcDb.bookmarks.put(
        makeBookmark('it3120', 'it3120-q-01', 'it3120-ch-01', 'incoming sad', 3000),
      );
      await srcDb.questionDrafts.put(oldDraft);

      const payload = await exportBackup({ database: srcDb });

      // MERGE keeps local-only SE bookmark, adds SAD, combines notes, keeps contract v2 draft
      await importBackup(payload, 'merge', { database: testDb });
      expect(await testDb.bookmarks.count()).toBe(3);
      const mergedBm = await testDb.bookmarks.get('it3190:it3190-q-01');
      expect(mergedBm?.note).toContain('note local');
      expect(mergedBm?.note).toContain('note incoming');
      const mergedDraft = await testDb.questionDrafts.get('it3190:it3190-q-01');
      expect(mergedDraft?.answerContractVersion).toBe(2);
      expect(mergedDraft?.selectedOptionIds).toEqual(['opt-c']);

      // REPLACE wipes local-only SE bookmark and installs exact payload snapshot
      await importBackup(payload, 'replace', { database: testDb });
      expect(await testDb.bookmarks.count()).toBe(2);
      expect(await testDb.bookmarks.get('it3180:it3180-q-01')).toBeUndefined();
      expect(await testDb.bookmarks.get('it3120:it3120-q-01')).toBeDefined();
    } finally {
      srcDb.close();
      await srcDb.delete();
    }
  });

  it('rejects malformed JSON, wrong format, future schemaVersion, and invalid subjectId fields', async () => {
    const badJson = await inspectBackupFile('{not-json', testDb);
    expect(badJson.valid).toBe(false);
    expect(badJson.errorCode).toBe('INVALID_JSON');

    const badFormat = await inspectBackupFile(JSON.stringify({ hello: 'world' }), testDb);
    expect(badFormat.valid).toBe(false);
    expect(badFormat.errorCode).toBe('INVALID_FORMAT');

    const futureVersion = await inspectBackupFile(
      JSON.stringify({
        format: 'exam-studio-backup',
        schemaVersion: 99,
        appVersion: '9.0.0',
        exportedAt: '2026-12-08T00:00:00Z',
        tables: {},
      }),
      testDb,
    );
    expect(futureVersion.valid).toBe(false);
    expect(futureVersion.errorCode).toBe('FUTURE_SCHEMA_VERSION');

    const invalidRecord = await inspectBackupFile(
      JSON.stringify({
        format: 'exam-studio-backup',
        schemaVersion: 1,
        appVersion: '1.0.0',
        exportedAt: '2026-12-08T00:00:00Z',
        tables: {
          questionProgress: [{ id: 'x', subjectId: 'csdl-invalid' }],
        },
      }),
      testDb,
    );
    expect(invalidRecord.valid).toBe(false);
    expect(invalidRecord.errorCode).toBe('VALIDATION_FAILED');
  });

  it('rejects backup JSON payloads exceeding 10 MiB before JSON.parse (GHSA-mrhx-c7xc-m3w5 guard)', async () => {
    const parseSpy = vi.spyOn(JSON, 'parse');

    // ASCII payload: 10 MiB + 1 byte
    const oversizedAscii = ' '.repeat(MAX_BACKUP_PAYLOAD_BYTES + 1);
    const inspectedAscii = await inspectBackupFile(oversizedAscii, testDb);
    expect(inspectedAscii.valid).toBe(false);
    expect(inspectedAscii.errorCode).toBe('PAYLOAD_TOO_LARGE');
    expect(inspectedAscii.errorMessage).toContain('10 MiB');
    expect(parseSpy).not.toHaveBeenCalled();

    // Multi-byte UTF-8 payload: fewer than 10M code units, >10 MiB encoded UTF-8
    const oversizedUtf8 = 'ă'.repeat(Math.floor(MAX_BACKUP_PAYLOAD_BYTES / 2) + 8);
    expect(oversizedUtf8.length).toBeLessThan(MAX_BACKUP_PAYLOAD_BYTES);
    expect(() => parseBackupJson(oversizedUtf8)).toThrow(IncompatibleBackupError);
    const inspectedUtf8 = await inspectBackupFile(oversizedUtf8, testDb);
    expect(inspectedUtf8.valid).toBe(false);
    expect(inspectedUtf8.errorCode).toBe('PAYLOAD_TOO_LARGE');
    expect(parseSpy).not.toHaveBeenCalled();
  });

  it('reports lowQuotaWarning when browser storage usage exceeds 85%', async () => {
    const originalStorage = navigator.storage;
    Object.defineProperty(navigator, 'storage', {
      configurable: true,
      value: {
        estimate: vi.fn().mockResolvedValue({ usage: 900, quota: 1000 }),
        persisted: vi.fn().mockResolvedValue(true),
      },
    });

    try {
      const health = await checkStorageHealth(testDb);
      expect(health.available).toBe(true);
      expect(health.usagePercent).toBe(90);
      expect(health.lowQuotaWarning).toBe(true);
      expect(health.warningMessage).toContain('85%');
    } finally {
      Object.defineProperty(navigator, 'storage', {
        configurable: true,
        value: originalStorage,
      });
    }
  });
});
