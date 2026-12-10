// @vitest-environment node
import 'fake-indexeddb/auto';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { z } from 'zod';
import {
  API_ROUTES,
  CURRENT_SYNC_CAPABILITY_LEVEL,
  SYNC_CAPABILITIES_HEADER,
  SYNC_CUSTOM_HEADER,
  SYNC_CUSTOM_HEADER_VALUE,
  SYNC_PROTOCOL_VERSION,
  formatHlc,
  validateSyncPayloadForEntity,
  type ExamScoreSnapshot,
} from '../../shared/sync-contract';
import type {
  BookmarkRecord,
  ExamAttemptRecord,
  FlashcardProgressRecord,
  MistakeRecord,
  QuestionDraftRecord,
  SubjectId,
} from '../../src/core/types';
import { rateFlashcard } from '../../src/core/engine/flashcards';
import {
  CloudSyncEngine,
  ExamStudioDatabase,
  SYNC_META_KEYS,
  exportBackupJson,
  fetchAccountExport,
  fetchAuthSession,
  getAppSettings,
  importBackup,
  inspectBackupFile,
  inspectGuestData,
  migrateBackup,
  postLogout,
  resetSubjectData,
  runGuestToAccountMigration,
  saveCustomPdf,
  savePostExamSelfCheck,
  updateAppSettings,
  type SyncStatusCode,
} from '../../src/storage';
import { createWorkerHandler } from '../../worker/index';
import type { Env } from '../../worker/types';
import {
  SYNTHETIC_ALICE,
  SYNTHETIC_BOB,
  TEST_ORIGIN,
  createD1TestHarness,
  createTestClock,
  createTestEnv,
  createTestRsaOidcAdapter,
  extractCookieValue,
  getSetCookies,
  performGoogleSignIn,
  type D1TestHarness,
  type IdTokenMintOptions,
  type TestClock,
  type TestRsaOidcAdapter,
} from './d1TestHarness';

/**
 * Exact v1.2.0 3-subject wire response schemas (mirrors shipped v1.2.0 SPA).
 * Any `it3100` record or extra `fieldClocks.examDates.it3100` key returned to a
 * legacy v1.2 client MUST fail these schemas immediately.
 */
const LegacyV12SubjectSchema = z.enum(['it3190', 'it3180', 'it3120']);
const LegacyV12ServerRecordSchema = z.object({
  entityType: z.string(),
  entityKey: z.string(),
  subjectId: LegacyV12SubjectSchema.nullable(),
  deleted: z.boolean(),
  payload: z.record(z.string(), z.unknown()).nullable(),
  serverRev: z.number().int().nonnegative(),
  hlc: z.string(),
  schemaVersion: z.number().int().min(1),
  updatedByDeviceId: z.string(),
  updatedAtMs: z.number().int().nonnegative(),
});
const LegacyV12AppSettingsPayloadSchema = z
  .object({
    id: z.literal('singleton'),
    examDates: z
      .object({
        it3190: z.string().nullable(),
        it3180: z.string().nullable(),
        it3120: z.string().nullable(),
      })
      .strict(),
    dailyMinutes: z
      .object({
        it3190: z.number().int(),
        it3180: z.number().int(),
        it3120: z.number().int(),
      })
      .strict(),
    fieldClocks: z
      .object({
        examDates: z
          .object({
            it3190: z.string().optional(),
            it3180: z.string().optional(),
            it3120: z.string().optional(),
          })
          .strict(),
        dailyMinutes: z
          .object({
            it3190: z.string().optional(),
            it3180: z.string().optional(),
            it3120: z.string().optional(),
          })
          .strict(),
      })
      .strict(),
    updatedAt: z.number().int().nonnegative(),
  })
  .strict();
const LegacyV12PullResponseSchema = z.object({
  protocolVersion: z.literal(1),
  serverTimeMs: z.number().int().nonnegative(),
  currentRev: z.number().int().nonnegative(),
  minValidRev: z.number().int().nonnegative(),
  nextCursor: z.number().int().nonnegative(),
  hasMore: z.boolean(),
  records: z.array(LegacyV12ServerRecordSchema),
});
const LegacyV12BootstrapResponseSchema = z.object({
  protocolVersion: z.literal(1),
  serverTimeMs: z.number().int().nonnegative(),
  snapshotRev: z.number().int().nonnegative(),
  currentRev: z.number().int().nonnegative(),
  minValidRev: z.number().int().nonnegative(),
  nextCursor: z.string().nullable(),
  hasMore: z.boolean(),
  totalActiveRecords: z.number().int().nonnegative().optional(),
  records: z.array(LegacyV12ServerRecordSchema),
});
const LegacyV12AccountExportSchema = z.object({
  format: z.literal('exam-studio-cloud-export'),
  protocolVersion: z.literal(1),
  appVersion: z.string(),
  exportedAt: z.string(),
  currentRev: z.number().int().nonnegative(),
  user: z.record(z.string(), z.unknown()),
  devices: z.array(z.record(z.string(), z.unknown())),
  records: z.array(LegacyV12ServerRecordSchema),
  tombstoneCount: z.number().int().nonnegative(),
});

interface FetchInterceptorContext {
  readonly url: string;
  readonly method: string;
  readonly request: Request;
  readonly forward: () => Promise<Response>;
}
type FetchInterceptor = (ctx: FetchInterceptorContext) => Promise<Response>;

interface DeviceClient {
  readonly deviceId: string;
  readonly db: ExamStudioDatabase;
  readonly engine: CloudSyncEngine;
  readonly fetchImpl: typeof fetch;
  readonly userId: string;
  readonly stats: { requests: number; statuses: number[]; urls: string[] };
  readonly statuses: SyncStatusCode[];
  setCookie(header: string | null): void;
  getCookie(): string | null;
  setInterceptor(fn: FetchInterceptor | null): void;
}

let dbSeq = 0;

function makeOopFrozenSnapshot(
  selectedOptionIds: string[],
  writtenText: string,
  officialAccuracyPercent: number,
): ExamScoreSnapshot {
  return {
    totalQuestions: 3,
    answeredCount: 3,
    blankCount: 0,
    verifiedTotal: 2,
    verifiedCorrect: officialAccuracyPercent === 100 ? 2 : 1,
    verifiedIncorrect: officialAccuracyPercent === 100 ? 0 : 1,
    verifiedBlank: 0,
    officialAccuracyPercent,
    provisionalTotal: 0,
    provisionalMatch: 0,
    provisionalMismatch: 0,
    provisionalBlank: 0,
    provisionalAccuracyPercent: null,
    conflictingCount: 0,
    unverifiedCount: 0,
    selfCheckCount: 1,
    writtenAnsweredCount: writtenText.trim().length > 0 ? 1 : 0,
    elapsedSeconds: 1800,
    byChapter: {
      'it3100-ch-08': {
        total: 3,
        verifiedTotal: 2,
        verifiedCorrect: officialAccuracyPercent === 100 ? 2 : 1,
        provisionalTotal: 0,
        provisionalMatch: 0,
        ungradedTotal: 1,
        blank: 0,
      },
    },
    perQuestion: {
      'it3100-q-mc-001': {
        questionId: 'it3100-q-mc-001',
        questionType: 'multiple_choice',
        selectedOptionIds,
        verificationStatus: 'VERIFIED',
        verdict: officialAccuracyPercent === 100 ? 'correct' : 'incorrect',
        countedInOfficialScore: true,
        countedInProvisionalScore: false,
        answerContractVersion: 1,
      },
      'it3100-q-sa-001': {
        questionId: 'it3100-q-sa-001',
        questionType: 'short_answer',
        selectedOptionIds: [],
        textAnswer: 'Child\nDone',
        verificationStatus: 'VERIFIED',
        verdict: 'correct',
        countedInOfficialScore: true,
        countedInProvisionalScore: false,
        answerContractVersion: 1,
      },
      'it3100-q-wr-001': {
        questionId: 'it3100-q-wr-001',
        questionType: 'written_code',
        selectedOptionIds: [],
        textAnswer: writtenText,
        verificationStatus: 'VERIFIED',
        verdict: 'self_check_pending',
        countedInOfficialScore: false,
        countedInProvisionalScore: false,
        answerContractVersion: 1,
      },
    },
  };
}

function makeOopDraft(
  questionId: string,
  overrides: Partial<QuestionDraftRecord> = {},
): QuestionDraftRecord {
  return {
    id: `it3100:${questionId}`,
    subjectId: 'it3100',
    questionId,
    selectedOptionIds: [],
    scratchpad: '',
    revealedHintLevel: 0,
    collapsedHintLevels: [],
    answerContractVersion: 1,
    contentVersion: '1.0.0',
    updatedAt: 1_780_400_000_000,
    ...overrides,
  };
}

function makeOopExamAttempt(
  attemptId: string,
  overrides: Partial<ExamAttemptRecord> = {},
): ExamAttemptRecord {
  return {
    attemptId,
    subjectId: 'it3100',
    revision: 1,
    mistakesSynced: false,
    mode: 'blueprint',
    examId: null,
    title: 'Đề thi thử mô phỏng IT3100 (45 TN + 2 Tự luận · 70 phút)',
    accessMode: 'strict_exam',
    status: 'in_progress',
    includeProvisional: false,
    durationMinutes: 70,
    startedAt: 1_780_400_000_000,
    deadlineAt: 1_780_404_200_000,
    questionOrder: ['it3100-q-mc-001', 'it3100-q-sa-001', 'it3100-q-wr-001'],
    activeQuestionId: 'it3100-q-mc-001',
    flaggedQuestionIds: [],
    answers: { 'it3100-q-mc-001': ['opt-a', 'opt-c'] },
    textAnswers: {
      'it3100-q-sa-001': 'Child\nDone',
      'it3100-q-wr-001': 'public class Circle extends Shape {}',
    },
    updatedAt: 1_780_400_100_000,
    ...overrides,
  };
}

function makeCookieJarFetch(params: {
  handler: { fetch(req: Request, env: Env): Promise<Response> };
  env: Env;
  clientIp: string;
  initialCookie: string | null;
  stats: { requests: number; statuses: number[]; urls: string[] };
  getInterceptor: () => FetchInterceptor | null;
  cookieRef: { value: string | null };
}): typeof fetch {
  params.cookieRef.value = params.initialCookie;
  return async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const rawUrl =
      typeof input === 'string' ? input : input instanceof URL ? input.toString() : input.url;
    const fullUrl = new URL(rawUrl, TEST_ORIGIN);
    const method = (init?.method ?? 'GET').toUpperCase();

    if (init?.signal?.aborted) {
      throw new DOMException('The operation was aborted.', 'AbortError');
    }

    const headers = new Headers(init?.headers);
    headers.set('CF-Connecting-IP', params.clientIp);
    if (params.cookieRef.value) {
      headers.set('Cookie', params.cookieRef.value);
    }
    if (method === 'POST' || method === 'DELETE') {
      headers.set('Origin', TEST_ORIGIN);
      headers.set('Sec-Fetch-Site', 'same-origin');
    }

    const request = new Request(fullUrl, {
      method,
      headers,
      ...(init?.body !== undefined ? { body: init.body } : {}),
    });

    const forward = async (): Promise<Response> => {
      params.stats.requests += 1;
      params.stats.urls.push(`${method} ${fullUrl.pathname}${fullUrl.search}`);
      const response = await params.handler.fetch(request, params.env);
      params.stats.statuses.push(response.status);
      for (const setCookie of getSetCookies(response)) {
        if (setCookie.startsWith('__Host-es_session=')) {
          const val = extractCookieValue(setCookie);
          params.cookieRef.value = val.length > 0 ? `__Host-es_session=${val}` : null;
        }
      }
      return response;
    };

    const interceptor = params.getInterceptor();
    if (interceptor) {
      return interceptor({
        url: `${fullUrl.pathname}${fullUrl.search}`,
        method,
        request,
        forward,
      });
    }
    return forward();
  };
}

describe('Exam Studio v1.3.0 Cloud Sync, IT3100 Payloads & v1.2↔v1.3 Compatibility (Phase O6.3 — S1..S18)', () => {
  let harness: D1TestHarness;
  let oidc: TestRsaOidcAdapter;
  let clock: TestClock;
  let env: Env;
  let handler: { fetch(req: Request, env: Env): Promise<Response> };
  const createdDbs: ExamStudioDatabase[] = [];
  const createdEngines: CloudSyncEngine[] = [];

  beforeEach(async () => {
    harness = createD1TestHarness();
    clock = createTestClock('2026-07-01T09:00:00.000Z');
    oidc = await createTestRsaOidcAdapter({ now: clock.now });
    env = createTestEnv(harness.db);
    handler = createWorkerHandler({ now: clock.now, oidc: oidc.adapter });
    vi.spyOn(Date, 'now').mockImplementation(() => clock.now());
  });

  afterEach(async () => {
    vi.restoreAllMocks();
    for (const eng of createdEngines.splice(0)) {
      eng.stop();
    }
    for (const d of createdDbs.splice(0)) {
      d.close();
      await d.delete();
    }
    harness.close();
  });

  function createLocalDb(prefix: string, enableSyncOutbox = false): ExamStudioDatabase {
    dbSeq += 1;
    const localDb = new ExamStudioDatabase(`${prefix}_${dbSeq}`, { enableSyncOutbox });
    createdDbs.push(localDb);
    return localDb;
  }

  async function createSignedInDevice(opts: {
    user: IdTokenMintOptions;
    deviceId: string;
    clientIp?: string;
    existingDb?: ExamStudioDatabase;
  }): Promise<DeviceClient> {
    const clientIp = opts.clientIp ?? '198.51.100.20';
    const signIn = await performGoogleSignIn({
      handler,
      env,
      oidc,
      profile: opts.user,
      deviceId: opts.deviceId,
      clientIp,
    });
    expect(signIn.sessionCookieHeader).toBeTruthy();

    const stats = { requests: 0, statuses: [] as number[], urls: [] as string[] };
    let interceptor: FetchInterceptor | null = null;
    const cookieRef = { value: signIn.sessionCookieHeader as string | null };
    const fetchImpl = makeCookieJarFetch({
      handler,
      env,
      clientIp,
      initialCookie: signIn.sessionCookieHeader,
      stats,
      getInterceptor: () => interceptor,
      cookieRef,
    });

    const session = await fetchAuthSession(undefined, fetchImpl);
    expect(session.authenticated).toBe(true);
    if (!session.authenticated) {
      throw new Error('Expected authenticated session');
    }
    const userId = session.user.userId;

    const deviceShort = opts.deviceId.toLowerCase().replace(/[^0-9a-z]/g, '').slice(-8);
    let deviceDb = opts.existingDb;
    if (!deviceDb) {
      dbSeq += 1;
      deviceDb = new ExamStudioDatabase(`v13_sync_${opts.deviceId}_${dbSeq}`, {
        enableSyncOutbox: true,
        getDeviceShort: () => deviceShort,
      });
      createdDbs.push(deviceDb);
    }

    const engine = new CloudSyncEngine({
      userId,
      database: deviceDb,
      deviceId: opts.deviceId,
      fetchImpl,
      debounceMs: 60_000,
      mockSubmitDebounceMs: 60_000,
    });
    createdEngines.push(engine);
    const statuses: SyncStatusCode[] = [];
    engine.subscribe((snap) => statuses.push(snap.status));
    engine.start();

    return {
      deviceId: opts.deviceId,
      db: deviceDb,
      engine,
      fetchImpl,
      userId,
      stats,
      statuses,
      setCookie: (h) => {
        cookieRef.value = h;
      },
      getCookie: () => cookieRef.value,
      setInterceptor: (fn) => {
        interceptor = fn;
      },
    };
  }

  it('S1 & S2: Guest OOP progress stays local-only, lazily hydrates legacy 3-subject appSettings, and migrates cleanly into an authenticated account', async () => {
    const guestDb = createLocalDb('v13_guest', false);

    // Seed legacy 3-subject v1.2 appSettings row (missing it3100 keys)
    await guestDb.appSettings.put({
      id: 'singleton',
      theme: 'dark',
      fontSize: 'md',
      compactMode: false,
      examDates: { it3190: null, it3180: null, it3120: null } as unknown as Record<SubjectId, string | null>,
      dailyMinutes: { it3190: 60, it3180: 60, it3120: 60 } as unknown as Record<SubjectId, number>,
      lastVisitedRoute: null,
      lastSubjectId: null,
      schemaNoticeDismissed: false,
      updatedAt: clock.now(),
    });

    // Lazy hydration fills it3100 defaults and MUST NOT falsely mark appSettings customized
    const hydrated = await getAppSettings(guestDb);
    expect(hydrated.examDates.it3100).toBeNull();
    expect(hydrated.dailyMinutes.it3100).toBe(60);
    const summaryBefore = await inspectGuestData(guestDb);
    expect(summaryBefore.counts.appSettingsCustomized).toBe(0);

    // Add guest IT3100 learning progress, short/written draft, bookmark, and LOCAL_ONLY custom PDF
    await guestDb.questionProgress.put({
      id: 'it3100:it3100-q-mc-001',
      subjectId: 'it3100',
      questionId: 'it3100-q-mc-001',
      attemptCount: 1,
      correctCount: 1,
      wrongCount: 0,
      lastSelectedOptionIds: ['opt-a', 'opt-c'],
      lastVerdict: 'correct',
      lastVerificationStatus: 'VERIFIED',
      answerContractVersion: 1,
      contentVersion: '1.0.0',
      firstAttemptAt: clock.now(),
      lastAttemptAt: clock.now(),
      updatedAt: clock.now(),
    });
    await guestDb.questionDrafts.put(
      makeOopDraft('it3100-q-wr-001', {
        textAnswer: 'public class Student extends Person {\n    private String mssv;\n}',
        scratchpad: 'Nhớ gọi super(name)',
        updatedAt: clock.now(),
      }),
    );
    await saveCustomPdf(
      {
        pdfId: 'pdf-it3100-local-1',
        subjectId: 'it3100',
        fileName: 'my-oop-notes.pdf',
        sizeBytes: 128,
        blob: new Blob(['%PDF-1.4'], { type: 'application/pdf' }),
        importedAt: clock.now(),
        updatedAt: clock.now(),
      },
      guestDb,
    );
    expect(await guestDb._syncOutbox.count()).toBe(0);

    const guestSummary = await inspectGuestData(guestDb);
    expect(guestSummary.subjectsPresent).toEqual(['it3100']);
    expect(guestSummary.totalSyncableRecords).toBe(2);
    expect(guestSummary.counts.customPdfsLocalOnly).toBe(1);

    // S2: Sign in & migrate Guest -> Account DB -> push to D1
    const devA = await createSignedInDevice({ user: SYNTHETIC_ALICE, deviceId: 'dev-v13-a001' });
    await devA.engine.syncNow({ reason: 'login' });

    const migRes = await runGuestToAccountMigration({
      userId: devA.userId,
      accountDb: devA.db,
      guestDb,
      decision: { mode: 'merge', clearGuestAfterMerge: false },
    });
    expect(migRes.mergedRecords).toBe(2);
    expect(migRes.localOnlyPdfsSkipped).toBe(1);

    const pushRes = await devA.engine.syncNow({ reason: 'post_migration' });
    expect(pushRes.ok).toBe(true);

    // Verify Device B receives migrated IT3100 records and 0 customPdfs
    const devB = await createSignedInDevice({ user: SYNTHETIC_ALICE, deviceId: 'dev-v13-b001' });
    const pullRes = await devB.engine.syncNow({ reason: 'login' });
    expect(pullRes.ok).toBe(true);
    expect((await devB.db.questionProgress.get('it3100:it3100-q-mc-001'))?.lastSelectedOptionIds).toEqual([
      'opt-a',
      'opt-c',
    ]);
    expect((await devB.db.questionDrafts.get('it3100:it3100-q-wr-001'))?.textAnswer).toContain(
      'public class Student extends Person',
    );
    expect(await devB.db.customPdfs.count()).toBe(0);
  });

  it('S3, S4, S7, S8, S9, S10: Syncs multi-choice arrays, multi-line Java code drafts, flashcards, bookmarks+tombstones, mistakes with textAnswer, and isolates resetSubjectData(it3100)', async () => {
    const devA = await createSignedInDevice({ user: SYNTHETIC_ALICE, deviceId: 'dev-v13-a002' });
    const devB = await createSignedInDevice({ user: SYNTHETIC_ALICE, deviceId: 'dev-v13-b002' });
    await devA.engine.syncNow({ reason: 'login' });
    await devB.engine.syncNow({ reason: 'login' });

    const now = clock.now();
    // S3: Multiple-choice array
    await devA.db.questionProgress.put({
      id: 'it3100:it3100-q-mc-002',
      subjectId: 'it3100',
      questionId: 'it3100-q-mc-002',
      attemptCount: 1,
      correctCount: 1,
      wrongCount: 0,
      lastSelectedOptionIds: ['opt-d', 'opt-a'],
      lastVerdict: 'correct',
      lastVerificationStatus: 'VERIFIED',
      answerContractVersion: 1,
      contentVersion: '1.0.0',
      firstAttemptAt: now,
      lastAttemptAt: now,
      updatedAt: now,
    });

    // S4: Multi-line Java code draft with generics & Unicode scratchpad (and verify >16 KiB rejected)
    const javaSnippet = [
      'import java.util.*;',
      'public class Box<T extends Comparable<T>> {',
      '    private final List<T> items = new ArrayList<>();',
      '    public void add(T x) { if (x != null) items.add(x); }',
      '}',
    ].join('\n');
    await devA.db.questionDrafts.put(
      makeOopDraft('it3100-q-wr-002', {
        textAnswer: javaSnippet,
        scratchpad: 'Kiểm tra bounded wildcard & type erasure',
        updatedAt: now,
      }),
    );
    const oversizedValidation = validateSyncPayloadForEntity('question_draft', {
      ...makeOopDraft('it3100-q-wr-big', { textAnswer: 'a'.repeat(16_001) }),
    });
    expect(oversizedValidation.success).toBe(false);

    // S7: IT3100 Flashcard SM-2
    const rated = rateFlashcard(
      {
        id: 'it3100-fc-08-001',
        subjectId: 'it3100',
        chapterId: 'it3100-ch-08',
      },
      'good',
      null,
      now,
    );
    const fc: FlashcardProgressRecord = rated.record;
    await devA.db.flashcardProgress.put(fc);

    // S8: Bookmarks across IT3100 & IT3190 (for subject isolation test)
    const bmOop: BookmarkRecord = {
      id: 'it3100:it3100-q-mc-002',
      subjectId: 'it3100',
      questionId: 'it3100-q-mc-002',
      chapterId: 'it3100-ch-08',
      note: 'Bẫy đa hình static vs override',
      createdAt: now,
      updatedAt: now,
    };
    const bmMl: BookmarkRecord = {
      id: 'it3190:it3190-q-001',
      subjectId: 'it3190',
      questionId: 'it3190-q-001',
      chapterId: 'it3190-ch-01',
      note: 'Giữ nguyên khi reset IT3100',
      createdAt: now,
      updatedAt: now,
    };
    await devA.db.bookmarks.bulkPut([bmOop, bmMl]);

    // S9: Wrong-answer record with short-answer textAnswer
    const mistake: MistakeRecord = {
      id: 'it3100:it3100-q-sa-003',
      subjectId: 'it3100',
      questionId: 'it3100-q-sa-003',
      chapterId: 'it3100-ch-10',
      topicId: 'it3100-tp-exceptions',
      wrongCount: 1,
      lastWrongAt: now,
      lastSelectedOptionIds: [],
      lastTextAnswer: 'nullpointerexception',
      history: [
        {
          attemptKey: 'practice:it3100-q-sa-003:1',
          context: 'practice',
          selectedOptionIds: [],
          textAnswer: 'nullpointerexception',
          timestamp: now,
        },
      ],
      reviewStatus: 'unresolved',
      personalNote: 'Nhớ viết đúng PascalCase NullPointerException',
      updatedAt: now,
    };
    await devA.db.mistakes.put(mistake);

    expect((await devA.engine.syncNow({ reason: 'manual' })).ok).toBe(true);
    expect((await devB.engine.syncNow({ reason: 'manual' })).ok).toBe(true);

    // Verify full convergence on Device B
    expect((await devB.db.questionProgress.get('it3100:it3100-q-mc-002'))?.lastSelectedOptionIds).toEqual([
      'opt-d',
      'opt-a',
    ]);
    expect((await devB.db.questionDrafts.get('it3100:it3100-q-wr-002'))?.textAnswer).toBe(javaSnippet);
    expect((await devB.db.flashcardProgress.get('it3100:it3100-fc-08-001'))?.reviewCount).toBe(1);
    expect((await devB.db.bookmarks.get('it3100:it3100-q-mc-002'))?.note).toBe(
      'Bẫy đa hình static vs override',
    );
    const syncedMistake = await devB.db.mistakes.get('it3100:it3100-q-sa-003');
    expect(syncedMistake?.lastTextAnswer).toBe('nullpointerexception');
    expect(syncedMistake?.history[0]?.textAnswer).toBe('nullpointerexception');

    // S8 delete tombstone propagation
    clock.advanceMs(2_000);
    await devA.db.bookmarks.delete('it3100:it3100-q-mc-002');
    expect((await devA.engine.syncNow({ reason: 'manual' })).ok).toBe(true);
    expect((await devB.engine.syncNow({ reason: 'manual' })).ok).toBe(true);
    expect(await devB.db.bookmarks.get('it3100:it3100-q-mc-002')).toBeUndefined();

    // S10: resetSubjectData('it3100') must preserve IT3190 completely on both devices
    clock.advanceMs(2_000);
    await resetSubjectData('it3100', { database: devA.db });
    expect((await devA.engine.syncNow({ reason: 'manual' })).ok).toBe(true);
    expect((await devB.engine.syncNow({ reason: 'manual' })).ok).toBe(true);

    expect(await devB.db.questionDrafts.where('subjectId').equals('it3100').count()).toBe(0);
    expect(await devB.db.mistakes.where('subjectId').equals('it3100').count()).toBe(0);
    expect(await devB.db.flashcardProgress.where('subjectId').equals('it3100').count()).toBe(0);
    expect((await devB.db.bookmarks.get('it3190:it3190-q-001'))?.note).toBe(
      'Giữ nguyên khi reset IT3100',
    );
  });

  it('S5 & S6: Syncs frozen IT3100 exam snapshot immutably AND persists post-submit SELF_CHECK without mutating closed exam_attempt', async () => {
    const devA = await createSignedInDevice({ user: SYNTHETIC_ALICE, deviceId: 'dev-v13-a003' });
    const devB = await createSignedInDevice({ user: SYNTHETIC_ALICE, deviceId: 'dev-v13-b003' });
    await devA.engine.syncNow({ reason: 'login' });
    await devB.engine.syncNow({ reason: 'login' });

    const now = clock.now();
    const writtenCode = 'public class Circle extends Shape { public double area() { return Math.PI * r * r; } }';
    const closedExam = makeOopExamAttempt('att-it3100-closed-01', {
      status: 'submitted',
      submittedAt: now,
      updatedAt: now,
      textAnswers: {
        'it3100-q-sa-001': 'Child\nDone',
        'it3100-q-wr-001': writtenCode,
      },
      snapshot: makeOopFrozenSnapshot(['opt-a', 'opt-c'], writtenCode, 100),
    });
    await devA.db.examAttempts.put(closedExam);
    expect((await devA.engine.syncNow({ reason: 'manual' })).ok).toBe(true);

    // Verify D1 stored closed exam_attempt as is_immutable = 1
    const d1ExamRow = await harness.db
      .prepare('SELECT is_immutable, subject_id FROM sync_records WHERE entity_type = ? AND entity_key = ?')
      .bind('exam_attempt', 'att-it3100-closed-01')
      .first<{ is_immutable: number; subject_id: string }>();
    expect(d1ExamRow?.is_immutable).toBe(1);
    expect(d1ExamRow?.subject_id).toBe('it3100');

    // S6: Post-submit SELF_CHECK review on Device A -> must NOT mutate closed exam_attempt, zero 409 CONFLICT
    clock.advanceMs(5_000);
    await savePostExamSelfCheck(
      {
        subjectId: 'it3100',
        questionId: 'it3100-q-wr-001',
        examAttemptId: 'att-it3100-closed-01',
        textAnswer: writtenCode,
        selfCheckOutcome: 'partial',
        selfCheckRubricIds: ['rub-extends', 'rub-override'],
        verificationStatus: 'VERIFIED',
        answerContractVersion: 1,
        contentVersion: '1.0.0',
        nowMs: clock.now(),
      },
      devA.db,
    );

    const syncAfterSelfCheck = await devA.engine.syncNow({ reason: 'manual' });
    expect(syncAfterSelfCheck.ok).toBe(true);
    expect(devA.stats.statuses).not.toContain(409);

    // Ensure 1 self-check does not emit duplicate practice_attempt rows (no double D1 write amplification)
    const devAPracticeAttempts = await devA.db.practiceAttempts
      .where('[subjectId+questionId]')
      .equals(['it3100', 'it3100-q-wr-001'])
      .toArray();
    expect(devAPracticeAttempts).toHaveLength(1);
    expect(devAPracticeAttempts[0]?.source).toBe('mock_exam');
    expect(devAPracticeAttempts[0]?.examAttemptId).toBe('att-it3100-closed-01');

    // Check Device B receives both frozen exam snapshot AND post-submit self-check progress/draft
    expect((await devB.engine.syncNow({ reason: 'manual' })).ok).toBe(true);
    const devBExam = await devB.db.examAttempts.get('att-it3100-closed-01');
    expect(devBExam?.status).toBe('submitted');
    expect(devBExam?.snapshot?.selfCheckCount).toBe(1);
    expect(devBExam?.snapshot?.writtenAnsweredCount).toBe(1);
    expect(devBExam?.textAnswers?.['it3100-q-wr-001']).toBe(writtenCode);

    const devBProg = await devB.db.questionProgress.get('it3100:it3100-q-wr-001');
    expect(devBProg?.lastSelfCheckOutcome).toBe('partial');
    expect(devBProg?.lastVerdict).toBe('self_checked_partial');
    expect(devBProg?.correctCount).toBe(0);
    expect(devBProg?.wrongCount).toBe(0);

    const devBDraft = await devB.db.questionDrafts.get('it3100:it3100-q-wr-001');
    expect(devBDraft?.selfCheckOutcome).toBe('partial');
    expect(devBDraft?.selfCheckRubricIds).toEqual(['rub-extends', 'rub-override']);
  });

  it('S11 & S12: Offline reconnect catch-up and conflict resolution for divergent Java textAnswer drafts & concurrent closed exams', async () => {
    const devA = await createSignedInDevice({ user: SYNTHETIC_ALICE, deviceId: 'dev-v13-a004' });
    const devB = await createSignedInDevice({ user: SYNTHETIC_ALICE, deviceId: 'dev-v13-b004' });
    await devA.engine.syncNow({ reason: 'login' });
    await devB.engine.syncNow({ reason: 'login' });

    const baseNow = clock.now();
    // Seed shared initial draft + in_progress exam
    await devA.db.questionDrafts.put(
      makeOopDraft('it3100-q-wr-conflict', { textAnswer: 'class Base {}', updatedAt: baseNow }),
    );
    await devA.db.examAttempts.put(
      makeOopExamAttempt('att-it3100-diverge', { status: 'in_progress', updatedAt: baseNow }),
    );
    await devA.engine.syncNow({ reason: 'manual' });
    await devB.engine.syncNow({ reason: 'manual' });

    // Both edit offline with divergent Java textAnswer & submit closed exam with divergent written answers
    clock.advanceMs(5_000);
    await devA.db.questionDrafts.put(
      makeOopDraft('it3100-q-wr-conflict', {
        textAnswer: 'class Base { int fromA = 1; }',
        scratchpad: 'Note A',
        updatedAt: clock.now(),
      }),
    );
    await devA.db.examAttempts.put(
      makeOopExamAttempt('att-it3100-diverge', {
        revision: 2,
        status: 'submitted',
        submittedAt: clock.now(),
        textAnswers: { 'it3100-q-sa-001': 'Child\nDone', 'it3100-q-wr-001': '// Solution from Device A' },
        snapshot: makeOopFrozenSnapshot(['opt-a', 'opt-c'], '// Solution from Device A', 100),
        updatedAt: clock.now(),
      }),
    );

    clock.advanceMs(1_000);
    await devB.db.questionDrafts.put(
      makeOopDraft('it3100-q-wr-conflict', {
        textAnswer: 'class Base { int fromB = 2; }',
        scratchpad: 'Note B',
        updatedAt: clock.now(),
      }),
    );
    await devB.db.examAttempts.put(
      makeOopExamAttempt('att-it3100-diverge', {
        revision: 2,
        status: 'submitted',
        submittedAt: clock.now(),
        textAnswers: { 'it3100-q-sa-001': 'Child\nDone', 'it3100-q-wr-001': '// Solution from Device B' },
        snapshot: makeOopFrozenSnapshot(['opt-a', 'opt-c'], '// Solution from Device B', 100),
        updatedAt: clock.now(),
      }),
    );

    // Device A syncs first; Device B reconnects & detects BOTH conflicts without silent overwrite
    expect((await devA.engine.syncNow({ reason: 'manual' })).ok).toBe(true);
    expect((await devB.engine.syncNow({ reason: 'online' })).ok).toBe(true);

    const openConflicts = await devB.engine.listOpenConflicts();
    const draftConflict = openConflicts.find((c) => c.entityType === 'question_draft');
    const examConflict = openConflicts.find((c) => c.entityType === 'exam_attempt');
    expect(draftConflict).toBeDefined();
    expect(examConflict).toBeDefined();
    expect(examConflict?.conflictAttemptId).toMatch(/^att-it3100-diverge--conflict-/);

    // Local Java draft on Device B is preserved until user resolves
    expect((await devB.db.questionDrafts.get('it3100:it3100-q-wr-conflict'))?.textAnswer).toBe(
      'class Base { int fromB = 2; }',
    );
    // Resolve draft conflict keeping local + combining notes
    await devB.engine.resolveDraftConflict(draftConflict!.conflictId, 'combine_notes');
    expect((await devB.engine.syncNow({ reason: 'manual' })).ok).toBe(true);
    expect((await devA.engine.syncNow({ reason: 'manual' })).ok).toBe(true);
    const resolvedA = await devA.db.questionDrafts.get('it3100:it3100-q-wr-conflict');
    expect(resolvedA?.textAnswer).toBe('class Base { int fromB = 2; }');
    expect(resolvedA?.scratchpad).toContain('Note A');
    expect(resolvedA?.scratchpad).toContain('Note B');

    // Both submitted exam versions survive in D1 and on Device A (original + clone)
    const allAttemptsA = await devA.db.examAttempts.where('subjectId').equals('it3100').toArray();
    expect(allAttemptsA).toHaveLength(2);
    const writtenVersions = allAttemptsA.map((a) => a.textAnswers?.['it3100-q-wr-001']).sort();
    expect(writtenVersions).toEqual(['// Solution from Device A', '// Solution from Device B']);
  });

  it('S13 & S14: Safe logout flush, re-login recovery, and strict Alice ↔ Bob account isolation for IT3100', async () => {
    const alice = await createSignedInDevice({ user: SYNTHETIC_ALICE, deviceId: 'dev-v13-al01' });
    const bob = await createSignedInDevice({ user: SYNTHETIC_BOB, deviceId: 'dev-v13-bo01' });
    await alice.engine.syncNow({ reason: 'login' });
    await bob.engine.syncNow({ reason: 'login' });

    await alice.db.questionDrafts.put(
      makeOopDraft('it3100-q-alice-secret', {
        textAnswer: 'class AliceOnly {}',
        updatedAt: clock.now(),
      }),
    );
    expect(await alice.db._syncOutbox.count()).toBe(1);

    // Safe sync_then_logout
    expect((await alice.engine.syncNow({ reason: 'pre_logout' })).ok).toBe(true);
    expect(await alice.db._syncOutbox.count()).toBe(0);
    const logoutRes = await postLogout({ fetchImpl: alice.fetchImpl });
    expect(logoutRes.loggedOut).toBe(true);

    // Bob cannot read, pull, or export any of Alice's IT3100 records
    expect((await bob.engine.syncNow({ reason: 'manual' })).ok).toBe(true);
    expect(await bob.db.questionDrafts.get('it3100:it3100-q-alice-secret')).toBeUndefined();
    const bobExport = await fetchAccountExport(undefined, bob.fetchImpl);
    expect(bobExport.records.find((r) => r.entityKey === 'it3100:it3100-q-alice-secret')).toBeUndefined();

    // Alice re-logs in on a fresh device and recovers her IT3100 code draft
    const aliceFresh = await createSignedInDevice({ user: SYNTHETIC_ALICE, deviceId: 'dev-v13-al02' });
    expect((await aliceFresh.engine.syncNow({ reason: 'login' })).ok).toBe(true);
    expect((await aliceFresh.db.questionDrafts.get('it3100:it3100-q-alice-secret'))?.textAnswer).toBe(
      'class AliceOnly {}',
    );
  });

  it('S15: Local JSON backup v1→v2 upgrade, v2 export/import with IT3100 textAnswer/selfCheck, and future-version fail-closed rejection', async () => {
    const srcDb = createLocalDb('v13_backup_src', false);
    const now = clock.now();
    await updateAppSettings(
      {
        examDates: { it3190: '2026-07-01', it3180: null, it3120: null, it3100: '2026-07-18' },
        dailyMinutes: { it3190: 60, it3180: 60, it3120: 60, it3100: 105 },
      },
      srcDb,
    );
    await srcDb.questionDrafts.put(
      makeOopDraft('it3100-q-wr-bak', {
        textAnswer: 'public interface Printable { void print(); }',
        selfCheckOutcome: 'correct',
        selfCheckRubricIds: ['rub-1'],
        updatedAt: now,
      }),
    );

    const exportedJson = await exportBackupJson({ database: srcDb });
    const inspected = await inspectBackupFile(exportedJson, srcDb);
    expect(inspected.valid).toBe(true);
    expect(inspected.summary?.schemaVersion).toBe(2);
    expect(inspected.summary?.subjectsPresent).toEqual(['it3100']);

    // Import into clean DB
    const dstDb = createLocalDb('v13_backup_dst', false);
    await importBackup(inspected.payload!, 'replace', { database: dstDb });
    expect((await getAppSettings(dstDb)).examDates.it3100).toBe('2026-07-18');
    expect((await dstDb.questionDrafts.get('it3100:it3100-q-wr-bak'))?.textAnswer).toBe(
      'public interface Printable { void print(); }',
    );

    // Import legacy v1.2 (schemaVersion: 1, 3 subjects) in merge mode -> preserves IT3100
    const legacyV1Json = JSON.stringify({
      format: 'exam-studio-backup',
      schemaVersion: 1,
      appVersion: '1.2.0',
      exportedAt: '2026-12-09T00:00:00Z',
      scope: 'all',
      subjectId: null,
      tables: {
        appSettings: [
          {
            id: 'singleton',
            theme: 'light',
            fontSize: 'md',
            compactMode: false,
            examDates: { it3190: '2026-06-20', it3180: null, it3120: null },
            dailyMinutes: { it3190: 80, it3180: 60, it3120: 60 },
            lastVisitedRoute: null,
            lastSubjectId: 'it3190',
            schemaNoticeDismissed: false,
            updatedAt: now - 5_000,
          },
        ],
        bookmarks: [
          {
            id: 'it3190:it3190-q-leg-1',
            subjectId: 'it3190',
            questionId: 'it3190-q-leg-1',
            chapterId: 'it3190-ch-01',
            note: 'Legacy bookmark',
            createdAt: now - 5_000,
            updatedAt: now - 5_000,
          },
        ],
      },
    });
    const inspectedLegacy = await inspectBackupFile(legacyV1Json, dstDb);
    expect(inspectedLegacy.valid).toBe(true);
    expect(inspectedLegacy.summary?.migratedFromVersion).toBe(1);
    await importBackup(inspectedLegacy.payload!, 'merge', { database: dstDb });
    expect((await dstDb.bookmarks.get('it3190:it3190-q-leg-1'))?.note).toBe('Legacy bookmark');
    expect((await dstDb.questionDrafts.get('it3100:it3100-q-wr-bak'))?.textAnswer).toBe(
      'public interface Printable { void print(); }',
    );

    // Reject future schemaVersion fail-closed
    expect(() =>
      migrateBackup({
        format: 'exam-studio-backup',
        schemaVersion: 99,
        appVersion: '9.0.0',
        exportedAt: '2028-01-01T00:00:00Z',
        scope: 'all',
        subjectId: null,
        tables: {},
      }),
    ).toThrow(/schemaVersion=99/);
  });

  it('S16: Preserves 100% of pending IT3100 outbox rows during 503 QUOTA_EXCEEDED backoff and flushes cleanly once healthy', async () => {
    const devA = await createSignedInDevice({ user: SYNTHETIC_ALICE, deviceId: 'dev-v13-q001' });
    await devA.engine.syncNow({ reason: 'login' });

    await devA.db.questionDrafts.put(
      makeOopDraft('it3100-q-quota-1', { textAnswer: 'class SafeOffline {}', updatedAt: clock.now() }),
    );

    let blockQuota = true;
    devA.setInterceptor(async (ctx) => {
      if (blockQuota && ctx.url.startsWith(API_ROUTES.SYNC_PUSH)) {
        return new Response(
          JSON.stringify({
            error: {
              code: 'QUOTA_EXCEEDED',
              message: 'Daily D1 write quota exceeded',
              retryAfterSeconds: 60,
            },
          }),
          { status: 503, headers: { 'Content-Type': 'application/json', 'Retry-After': '60' } },
        );
      }
      return ctx.forward();
    });

    const quotaRes = await devA.engine.syncNow({ reason: 'manual' });
    expect(quotaRes.ok).toBe(false);
    expect(quotaRes.status).toBe('quota_limited');
    expect(await devA.db._syncOutbox.count()).toBe(1);

    blockQuota = false;
    clock.advanceMs(65_000);
    const recovered = await devA.engine.syncNow({ reason: 'manual' });
    expect(recovered.ok).toBe(true);
    expect(await devA.db._syncOutbox.count()).toBe(0);
  });

  it('S17 & S18: Mixed v1.2 ↔ v1.3 interop filters IT3100 for v1.2 without INVALID_RESPONSE, preserves IT3100 app_settings on v1.2 push, and catches up on v1.2→v1.3 upgrade', async () => {
    // Browser B (v1.3) signs in and syncs IT3100 + IT3190 + 4-subject app_settings
    const devB = await createSignedInDevice({ user: SYNTHETIC_ALICE, deviceId: 'dev-v13-b999' });
    await devB.engine.syncNow({ reason: 'login' });

    await updateAppSettings(
      {
        examDates: { it3190: '2026-07-01', it3180: null, it3120: null, it3100: '2026-07-15' },
        dailyMinutes: { it3190: 60, it3180: 60, it3120: 60, it3100: 95 },
      },
      devB.db,
    );
    await devB.db.questionDrafts.put(
      makeOopDraft('it3100-q-interop-1', {
        textAnswer: 'class InteropOop {}',
        updatedAt: clock.now(),
      }),
    );
    await devB.db.bookmarks.put({
      id: 'it3190:it3190-q-interop-1',
      subjectId: 'it3190',
      questionId: 'it3190-q-interop-1',
      chapterId: 'it3190-ch-01',
      note: 'Visible to v1.2 client',
      createdAt: clock.now(),
      updatedAt: clock.now(),
    });
    expect((await devB.engine.syncNow({ reason: 'manual' })).ok).toBe(true);

    // Browser A (legacy v1.2 client: NO X-Exam-Studio-Sync-Caps header)
    const legacySignIn = await performGoogleSignIn({
      handler,
      env,
      oidc,
      profile: SYNTHETIC_ALICE,
      deviceId: 'dev-v12-a999',
      clientIp: '198.51.100.77',
    });
    expect(legacySignIn.sessionCookieHeader).toBeTruthy();
    const legacyHeaders = (extra: Record<string, string> = {}) => ({
      Cookie: legacySignIn.sessionCookieHeader!,
      'CF-Connecting-IP': '198.51.100.77',
      Accept: 'application/json',
      ...extra,
    });

    // 1. Legacy v1.2 GET /api/sync/bootstrap -> MUST pass strict v1.2 3-subject schema
    const bootRes = await handler.fetch(
      new Request(`${TEST_ORIGIN}${API_ROUTES.SYNC_BOOTSTRAP}?limit=50`, {
        method: 'GET',
        headers: legacyHeaders(),
      }),
      env,
    );
    expect(bootRes.status).toBe(200);
    const bootJson = await bootRes.json();
    const parsedBoot = LegacyV12BootstrapResponseSchema.parse(bootJson);
    expect(parsedBoot.records.some((r) => (r.subjectId as string) === 'it3100')).toBe(false);
    expect(parsedBoot.records.some((r) => r.entityKey === 'it3190:it3190-q-interop-1')).toBe(true);
    const bootSettings = parsedBoot.records.find((r) => r.entityType === 'app_settings');
    expect(bootSettings).toBeDefined();
    LegacyV12AppSettingsPayloadSchema.parse(bootSettings!.payload);

    // 2. Legacy v1.2 GET /api/sync/pull?cursor=0 -> passes strict v1.2 schema & advances nextCursor past it3100 revs
    const pullRes = await handler.fetch(
      new Request(`${TEST_ORIGIN}${API_ROUTES.SYNC_PULL}?cursor=0&limit=50`, {
        method: 'GET',
        headers: legacyHeaders(),
      }),
      env,
    );
    expect(pullRes.status).toBe(200);
    const pullJson = await pullRes.json();
    const parsedPull = LegacyV12PullResponseSchema.parse(pullJson);
    expect(parsedPull.records.some((r) => (r.subjectId as string) === 'it3100')).toBe(false);
    expect(parsedPull.nextCursor).toBe(parsedPull.currentRev);
    const pullSettings = parsedPull.records.find((r) => r.entityType === 'app_settings');
    LegacyV12AppSettingsPayloadSchema.parse(pullSettings!.payload);

    // 3. Legacy v1.2 GET /api/account/export -> passes strict v1.2 export schema
    const exportRes = await handler.fetch(
      new Request(`${TEST_ORIGIN}${API_ROUTES.ACCOUNT_EXPORT}`, {
        method: 'GET',
        headers: legacyHeaders(),
      }),
      env,
    );
    expect(exportRes.status).toBe(200);
    const parsedExport = LegacyV12AccountExportSchema.parse(await exportRes.json());
    expect(parsedExport.records.some((r) => (r.subjectId as string) === 'it3100')).toBe(false);

    // 4. Legacy v1.2 POST /api/sync/push with 3-subject app_settings -> MUST NOT wipe it3100 in D1!
    clock.advanceMs(5_000);
    const legacyHlc = formatHlc({ ms: clock.now(), counter: 1, node: 'v12a9990' });
    const legacyPushRes = await handler.fetch(
      new Request(`${TEST_ORIGIN}${API_ROUTES.SYNC_PUSH}`, {
        method: 'POST',
        headers: legacyHeaders({
          Origin: TEST_ORIGIN,
          'Sec-Fetch-Site': 'same-origin',
          'Content-Type': 'application/json',
          [SYNC_CUSTOM_HEADER]: SYNC_CUSTOM_HEADER_VALUE,
        }),
        body: JSON.stringify({
          protocolVersion: SYNC_PROTOCOL_VERSION,
          deviceId: 'dev-v12-a999',
          clientTimeMs: clock.now(),
          mutations: [
            {
              idempotencyKey: 'legacy-v12-settings-001',
              entityType: 'app_settings',
              entityKey: 'singleton',
              subjectId: null,
              op: 'upsert',
              baseServerRev: bootSettings!.serverRev,
              hlc: legacyHlc,
              schemaVersion: 1,
              payload: {
                id: 'singleton',
                examDates: { it3190: '2026-07-20', it3180: null, it3120: null },
                dailyMinutes: { it3190: 75, it3180: 60, it3120: 60 },
                fieldClocks: {
                  examDates: { it3190: legacyHlc },
                  dailyMinutes: { it3190: legacyHlc },
                },
                updatedAt: clock.now(),
              },
            },
          ],
        }),
      }),
      env,
    );
    expect(legacyPushRes.status).toBe(200);
    const legacyPushBody = (await legacyPushRes.json()) as {
      results: Array<{ status: string; serverRev?: number }>;
      currentRev: number;
    };
    expect(legacyPushBody.results[0]?.status).toBe('applied');
    const settingsServerRev = legacyPushBody.results[0]!.serverRev!;

    // Confirm Browser B (v1.3) pulls Browser A's IT3190 edit AND STILL HAS IT3100 preserved!
    expect((await devB.engine.syncNow({ reason: 'manual' })).ok).toBe(true);
    const settingsOnB = await getAppSettings(devB.db);
    expect(settingsOnB.examDates.it3190).toBe('2026-07-20');
    expect(settingsOnB.dailyMinutes.it3190).toBe(75);
    expect(settingsOnB.examDates.it3100).toBe('2026-07-15');
    expect(settingsOnB.dailyMinutes.it3100).toBe(95);

    // 5. S18: Browser A reloads and upgrades from v1.2 -> v1.3!
    // Simulate Browser A's local DB state right before reload: bootstrapCompleted=true,
    // LAST_PULL_REV already at currentRev, NO syncedCapabilityLevel, and app_settings
    // cached at settingsServerRev with only 3 subjects (from v1.2).
    const upgradedDbA = createLocalDb('v12_upgraded_to_v13', true);
    await upgradedDbA._syncMeta.bulkPut([
      { key: SYNC_META_KEYS.BOOTSTRAP_COMPLETED, value: true, updatedAt: clock.now() },
      { key: SYNC_META_KEYS.LAST_PULL_REV, value: legacyPushBody.currentRev, updatedAt: clock.now() },
    ]);
    await upgradedDbA.appSettings.put({
      id: 'singleton',
      theme: 'light',
      fontSize: 'md',
      compactMode: false,
      examDates: { it3190: '2026-07-20', it3180: null, it3120: null } as unknown as Record<SubjectId, string | null>,
      dailyMinutes: { it3190: 75, it3180: 60, it3120: 60 } as unknown as Record<SubjectId, number>,
      lastVisitedRoute: null,
      lastSubjectId: null,
      schemaNoticeDismissed: false,
      updatedAt: clock.now(),
    });
    await upgradedDbA._syncEntityMeta.put({
      id: 'app_settings:singleton',
      entityType: 'app_settings',
      entityKey: 'singleton',
      serverRev: settingsServerRev,
      hlc: legacyHlc,
      updatedAt: clock.now(),
    });
    // Clear outbox created by our synthetic test setup above
    await upgradedDbA._syncOutbox.clear();

    const devAUpgraded = await createSignedInDevice({
      user: SYNTHETIC_ALICE,
      deviceId: 'dev-v12-a999',
      existingDb: upgradedDbA,
    });
    expect((await devAUpgraded.engine.syncNow({ reason: 'login' })).ok).toBe(true);

    // Verify capability level updated & skipped IT3100 draft was fetched!
    const capRow = await upgradedDbA._syncMeta.get(SYNC_META_KEYS.SYNCED_CAPABILITY_LEVEL);
    expect(capRow?.value).toBe(CURRENT_SYNC_CAPABILITY_LEVEL);
    expect((await upgradedDbA.questionDrafts.get('it3100:it3100-q-interop-1'))?.textAnswer).toBe(
      'class InteropOop {}',
    );
    // Verify app_settings.it3100 was ALSO hydrated on upgrade even though serverRev === localMeta.serverRev!
    const settingsOnUpgradedA = await getAppSettings(upgradedDbA);
    expect(settingsOnUpgradedA.examDates.it3100).toBe('2026-07-15');
    expect(settingsOnUpgradedA.dailyMinutes.it3100).toBe(95);
    // Verify v1.3 client sent capability header on requests
    const fullExport = await fetchAccountExport(undefined, devAUpgraded.fetchImpl);
    expect(fullExport.records.some((r) => r.subjectId === 'it3100')).toBe(true);
    expect(SYNC_CAPABILITIES_HEADER).toBe('X-Exam-Studio-Sync-Caps');
  });
});
