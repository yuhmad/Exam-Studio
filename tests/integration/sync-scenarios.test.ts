// @vitest-environment node
import 'fake-indexeddb/auto';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  ACCOUNT_DELETE_CONFIRMATION,
  SYNC_ENTITY_TYPES,
  type ExamScoreSnapshot,
} from '../../shared/sync-contract';
import type {
  BookmarkRecord,
  ExamAttemptRecord,
  FlashcardProgressRecord,
  LessonProgressRecord,
  MistakeRecord,
  QuestionDraftRecord,
  QuestionProgressRecord,
  ReadingProgressRecord,
  RoadmapPlanRecord,
  SubjectId,
} from '../../src/core/types';
import { rateFlashcard } from '../../src/core/engine/flashcards';
import {
  CloudSyncEngine,
  ExamStudioDatabase,
  canonicalStringify,
  db,
  deleteAccountDatabaseByUserId,
  deleteCloudAccount,
  fetchAccountExport,
  fetchAuthSession,
  getActiveNamespace,
  observeClosedExamAttempts,
  saveCustomPdf,
  switchToAccountDatabase,
  switchToGuestDatabase,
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
  setClockOffsetMs(offsetMs: number): void;
  reauthenticate(): Promise<void>;
}

let dbSeq = 0;

function makeFrozenSnapshot(
  selectedOptionIds: string[],
  officialAccuracyPercent: number,
): ExamScoreSnapshot {
  const verifiedCorrect = officialAccuracyPercent === 75 ? 3 : 2;
  const verifiedIncorrect = 4 - verifiedCorrect;
  return {
    totalQuestions: 4,
    answeredCount: 4,
    blankCount: 0,
    verifiedTotal: 4,
    verifiedCorrect,
    verifiedIncorrect,
    verifiedBlank: 0,
    officialAccuracyPercent,
    provisionalTotal: 0,
    provisionalMatch: 0,
    provisionalMismatch: 0,
    provisionalBlank: 0,
    provisionalAccuracyPercent: null,
    conflictingCount: 0,
    unverifiedCount: 0,
    elapsedSeconds: 420,
    byChapter: {
      'it3190-ch-01': {
        total: 4,
        verifiedTotal: 4,
        verifiedCorrect,
        provisionalTotal: 0,
        provisionalMatch: 0,
        ungradedTotal: 0,
        blank: 0,
      },
    },
    perQuestion: {
      'it3190-q-01': {
        questionId: 'it3190-q-01',
        selectedOptionIds,
        verificationStatus: 'VERIFIED',
        verdict: selectedOptionIds.includes('opt-a') ? 'correct' : 'incorrect',
        countedInOfficialScore: true,
        countedInProvisionalScore: false,
        answerContractVersion: 1,
      },
    },
  };
}

function makeBookmark(
  subjectId: SubjectId,
  questionId: string,
  note: string,
  updatedAt: number,
): BookmarkRecord {
  return {
    id: `${subjectId}:${questionId}`,
    subjectId,
    questionId,
    chapterId: `${subjectId}-ch-01`,
    note,
    createdAt: updatedAt,
    updatedAt,
  };
}

function makeQuestionProgress(
  subjectId: SubjectId,
  questionId: string,
  counts: { attempt: number; correct: number; wrong: number },
  lastSelected: string[],
  lastVerdict: 'correct' | 'incorrect',
  now: number,
): QuestionProgressRecord {
  return {
    id: `${subjectId}:${questionId}`,
    subjectId,
    questionId,
    attemptCount: counts.attempt,
    correctCount: counts.correct,
    wrongCount: counts.wrong,
    lastSelectedOptionIds: lastSelected,
    lastVerdict,
    lastVerificationStatus: 'VERIFIED',
    answerContractVersion: 1,
    contentVersion: '1.0.0',
    firstAttemptAt: Math.min(now, 1_780_000_000_000),
    lastAttemptAt: now,
    updatedAt: now,
  };
}

function makeDraft(
  subjectId: SubjectId,
  questionId: string,
  selectedOptionIds: string[],
  scratchpad: string,
  now: number,
): QuestionDraftRecord {
  return {
    id: `${subjectId}:${questionId}`,
    subjectId,
    questionId,
    selectedOptionIds,
    scratchpad,
    revealedHintLevel: 1,
    collapsedHintLevels: [],
    answerContractVersion: 1,
    contentVersion: '1.0.0',
    updatedAt: now,
  };
}

function makeMistake(
  subjectId: SubjectId,
  questionId: string,
  history: MistakeRecord['history'],
  wrongCount: number,
  personalNote: string,
  now: number,
): MistakeRecord {
  const latest = history[history.length - 1] ?? history[0]!;
  return {
    id: `${subjectId}:${questionId}`,
    subjectId,
    questionId,
    chapterId: `${subjectId}-ch-01`,
    topicId: `${subjectId}-tp-01`,
    wrongCount,
    lastWrongAt: Math.max(...history.map((h) => h.timestamp)),
    lastSelectedOptionIds: [...latest.selectedOptionIds],
    history,
    reviewStatus: 'unresolved',
    personalNote,
    updatedAt: now,
  };
}

function makeExamAttempt(
  attemptId: string,
  overrides: Partial<ExamAttemptRecord>,
): ExamAttemptRecord {
  return {
    attemptId,
    subjectId: 'it3190',
    revision: 1,
    mistakesSynced: false,
    mode: 'blueprint',
    examId: null,
    title: 'Đề thi thử IT3190 #1',
    accessMode: 'strict_exam',
    status: 'in_progress',
    includeProvisional: false,
    durationMinutes: 45,
    startedAt: 1_780_000_000_000,
    deadlineAt: 1_780_002_700_000,
    questionOrder: ['it3190-q-01', 'it3190-q-02', 'it3190-q-03', 'it3190-q-04'],
    activeQuestionId: 'it3190-q-01',
    flaggedQuestionIds: [],
    answers: { 'it3190-q-01': ['opt-a'] },
    updatedAt: 1_780_000_100_000,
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
    const rawUrl = typeof input === 'string' ? input : input instanceof URL ? input.toString() : input.url;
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
      if (init?.signal?.aborted) {
        throw new DOMException('The operation was aborted.', 'AbortError');
      }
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

describe('Cloud sync end-to-end integration scenarios (S1, S3–S14, S17–S20)', () => {
  let d1: D1TestHarness;
  let env: Env;
  let clock: TestClock;
  let oidc: TestRsaOidcAdapter;
  let handler: { fetch(request: Request, env: Env): Promise<Response> };
  let originalOnLineDesc: PropertyDescriptor | undefined;
  let activeDeviceClockOffsetMs = 0;
  let onlineState = true;
  const openedDbs: ExamStudioDatabase[] = [];
  const engines: CloudSyncEngine[] = [];
  let ipCounter = 10;

  async function withDeviceClock<T>(offsetMs: number, fn: () => Promise<T>): Promise<T> {
    const prev = activeDeviceClockOffsetMs;
    activeDeviceClockOffsetMs = offsetMs;
    try {
      return await fn();
    } finally {
      activeDeviceClockOffsetMs = prev;
    }
  }

  async function createDevice(
    profile: IdTokenMintOptions,
    deviceId: string,
    options?: { deviceShort?: string; onSessionExpired?: () => void },
  ): Promise<DeviceClient> {
    ipCounter += 1;
    const clientIp = `198.51.100.${ipCounter}`;
    const signIn = await performGoogleSignIn({
      handler,
      env,
      oidc,
      profile,
      deviceId,
      clientIp,
    });
    expect(signIn.sessionCookieHeader).toBeTruthy();

    const stats = { requests: 0, statuses: [] as number[], urls: [] as string[] };
    const cookieRef = { value: signIn.sessionCookieHeader };
    let interceptor: FetchInterceptor | null = null;
    let clockOffsetMs = 0;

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
    stats.requests = 0;
    stats.statuses.length = 0;
    stats.urls.length = 0;

    dbSeq += 1;
    const database = new ExamStudioDatabase(`sync_scen_${deviceId}_${dbSeq}`, {
      enableSyncOutbox: true,
      getDeviceShort: () => options?.deviceShort ?? deviceId.toLowerCase().replace(/[^0-9a-z]/g, '').slice(-8).padEnd(8, '0'),
    });
    await database.open();
    openedDbs.push(database);

    const engine = new CloudSyncEngine({
      userId: session.user.userId,
      database,
      deviceId,
      fetchImpl,
      debounceMs: 60_000,
      mockSubmitDebounceMs: 60_000,
      onSessionExpired: options?.onSessionExpired,
    });
    const statuses: SyncStatusCode[] = [];
    engine.subscribe((snap) => statuses.push(snap.status));
    engines.push(engine);

    return {
      deviceId,
      db: database,
      engine,
      fetchImpl,
      userId: session.user.userId,
      stats,
      statuses,
      setCookie(header: string | null) {
        cookieRef.value = header;
      },
      getCookie() {
        return cookieRef.value;
      },
      setInterceptor(fn: FetchInterceptor | null) {
        interceptor = fn;
      },
      setClockOffsetMs(offsetMs: number) {
        clockOffsetMs = offsetMs;
      },
      async reauthenticate() {
        const next = await withDeviceClock(clockOffsetMs, () =>
          performGoogleSignIn({ handler, env, oidc, profile, deviceId, clientIp }),
        );
        expect(next.sessionCookieHeader).toBeTruthy();
        cookieRef.value = next.sessionCookieHeader;
      },
    };
  }

  beforeEach(async () => {
    d1 = createD1TestHarness();
    env = createTestEnv(d1.db);
    clock = createTestClock('2026-06-01T12:00:00.000Z');
    activeDeviceClockOffsetMs = 0;
    onlineState = true;
    vi.spyOn(Date, 'now').mockImplementation(() => clock.now() + activeDeviceClockOffsetMs);
    originalOnLineDesc = Object.getOwnPropertyDescriptor(navigator, 'onLine');
    Object.defineProperty(navigator, 'onLine', {
      configurable: true,
      get: () => onlineState,
    });
    oidc = await createTestRsaOidcAdapter({ now: clock.now });
    handler = createWorkerHandler({ oidc: oidc.adapter, now: clock.now });
  });

  afterEach(async () => {
    for (const engine of engines.splice(0)) {
      engine.stop();
    }
    await switchToGuestDatabase();
    for (const inst of openedDbs.splice(0)) {
      inst.close();
      await inst.delete();
    }
    d1.close();
    if (originalOnLineDesc) {
      Object.defineProperty(navigator, 'onLine', originalOnLineDesc);
    } else {
      delete (navigator as unknown as Record<string, unknown>).onLine;
    }
    vi.restoreAllMocks();
  });

  it('S1: Guest mode writes to exam_studio_v1 with 0 outbox entries and 0 network calls', async () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch');
    const guestDb = await switchToGuestDatabase();
    expect(guestDb.name).toBe('exam_studio_v1');
    expect(guestDb.syncOutboxEnabled).toBe(false);

    try {
      await db.bookmarks.put(makeBookmark('it3190', 'it3190-q-guest-1', 'ôn kỹ SVM', clock.now()));
      await updateAppSettings({ theme: 'dark', dailyMinutes: { it3190: 90, it3180: 60, it3120: 60 } });
      expect((await db.bookmarks.get('it3190:it3190-q-guest-1'))?.note).toBe('ôn kỹ SVM');
      expect(await guestDb._syncOutbox.count()).toBe(0);
      expect(fetchSpy).not.toHaveBeenCalled();
      expect(d1.stats.totalQueries).toBe(0);
    } finally {
      await guestDb.bookmarks.clear();
      await guestDb.appSettings.clear();
    }
  });

  it('S3: Device A syncs all learning entities to Device B while excluding customPdf, theme, and zoomPercent', async () => {
    const devA = await createDevice(SYNTHETIC_ALICE, 'dev-alice-macbook1');
    const devB = await createDevice(SYNTHETIC_ALICE, 'dev-alice-iphone02');

    // Device B configures distinct device-local preferences before pulling
    await updateAppSettings({ theme: 'light', fontSize: 'sm', compactMode: true }, devB.db);

    const now = clock.now();
    await updateAppSettings(
      {
        theme: 'dark',
        fontSize: 'lg',
        examDates: { it3190: '2026-07-10', it3180: null, it3120: null },
        dailyMinutes: { it3190: 120, it3180: 60, it3120: 60 },
      },
      devA.db,
    );
    await devA.db.questionProgress.put(
      makeQuestionProgress('it3190', 'it3190-q-01', { attempt: 1, correct: 1, wrong: 0 }, ['opt-a'], 'correct', now),
    );
    await devA.db.bookmarks.put(makeBookmark('it3190', 'it3190-q-01', 'công thức margin', now));
    const lesson: LessonProgressRecord = {
      id: 'it3190:it3190-les-01',
      subjectId: 'it3190',
      lessonId: 'it3190-les-01',
      openedAt: now - 5000,
      lastViewedAt: now,
      completedAt: now,
      scrollPosition: 420,
      updatedAt: now,
    };
    await devA.db.lessonProgress.put(lesson);
    const rated = rateFlashcard({ id: 'it3190-fc-01', subjectId: 'it3190', chapterId: 'it3190-ch-01' }, 'good', null, now);
    await devA.db.flashcardProgress.put(rated.record);
    const roadmap: RoadmapPlanRecord = {
      id: 'it3190',
      subjectId: 'it3190',
      startDate: '2026-06-01',
      targetExamDate: '2026-07-10',
      dailyMinutes: 120,
      completedTaskIds: ['task-ch1', 'task-ch2'],
      updatedAt: now,
    };
    await devA.db.roadmapPlans.put(roadmap);
    const publicRead: ReadingProgressRecord = {
      id: 'it3190:it3190-mat-001',
      subjectId: 'it3190',
      materialId: 'it3190-mat-001',
      isCustomPdf: false,
      lastPage: 14,
      totalPages: 48,
      zoomPercent: 175,
      pageBookmarks: [{ page: 9, label: 'Kernel trick', createdAt: now }],
      updatedAt: now,
    };
    await devA.db.readingProgress.put(publicRead);
    await saveCustomPdf(
      {
        pdfId: 'pdf-private-notes',
        subjectId: 'it3190',
        fileName: 'private-cheat-sheet.pdf',
        sizeBytes: 11,
        blob: new Blob(['%PDF-1.4 hi'], { type: 'application/pdf' }),
        importedAt: now,
        updatedAt: now,
      },
      devA.db,
    );
    await devA.db.readingProgress.put({
      id: 'it3190:pdf-private-notes',
      subjectId: 'it3190',
      materialId: 'pdf-private-notes',
      isCustomPdf: true,
      lastPage: 3,
      pageBookmarks: [],
      updatedAt: now,
    });

    expect((await devA.engine.syncNow({ reason: 'manual' })).ok).toBe(true);
    expect(await devA.db._syncOutbox.count()).toBe(0);

    // Pre-seed Device B zoomPercent for same public PDF to ensure hydration preserves local zoom
    await devB.db.readingProgress.put({ ...publicRead, lastPage: 1, zoomPercent: 90, pageBookmarks: [] });
    await devB.db._syncOutbox.clear();

    expect((await devB.engine.syncNow({ reason: 'login' })).ok).toBe(true);

    expect((await devB.db.questionProgress.get('it3190:it3190-q-01'))?.correctCount).toBe(1);
    expect(await devB.db.practiceAttempts.count()).toBe(1);
    expect((await devB.db.bookmarks.get('it3190:it3190-q-01'))?.note).toBe('công thức margin');
    expect((await devB.db.lessonProgress.get('it3190:it3190-les-01'))?.completedAt).toBe(now);
    expect((await devB.db.flashcardProgress.get('it3190:it3190-fc-01'))?.reviewCount).toBe(1);
    expect((await devB.db.roadmapPlans.get('it3190'))?.completedTaskIds).toEqual(['task-ch1', 'task-ch2']);

    const bSettings = await devB.db.appSettings.get('singleton');
    expect(bSettings?.examDates.it3190).toBe('2026-07-10');
    expect(bSettings?.dailyMinutes.it3190).toBe(120);
    expect(bSettings?.theme).toBe('light');
    expect(bSettings?.fontSize).toBe('sm');

    const bPublicRead = await devB.db.readingProgress.get('it3190:it3190-mat-001');
    expect(bPublicRead?.lastPage).toBe(14);
    expect(bPublicRead?.zoomPercent).toBe(90);
    expect(bPublicRead?.pageBookmarks).toHaveLength(1);

    // Local-only private PDF and its reading progress must never leave Device A or arrive on Device B
    expect(await devB.db.customPdfs.count()).toBe(0);
    expect(await devB.db.readingProgress.get('it3190:pdf-private-notes')).toBeUndefined();
    const d1Rows = d1.rawDb.prepare('SELECT entity_type, entity_key, payload_json FROM sync_records').all() as Array<{
      entity_type: string;
      entity_key: string;
      payload_json: string | null;
    }>;
    expect(d1Rows.some((r) => r.entity_key.includes('pdf-private-notes'))).toBe(false);
    expect(d1Rows.some((r) => (r.payload_json ?? '').includes('zoomPercent'))).toBe(false);
    expect(d1Rows.some((r) => (r.payload_json ?? '').includes('"theme"'))).toBe(false);
  });

  it('S4: Concurrent multi-device practice, flashcard SM-2 reviews, and mistakes converge deterministically', async () => {
    const devA = await createDevice(SYNTHETIC_ALICE, 'dev-alice-aaaa1111', { deviceShort: 'aaaa1111' });
    const devB = await createDevice(SYNTHETIC_ALICE, 'dev-alice-bbbb2222', { deviceShort: 'bbbb2222' });

    const t0 = clock.now();
    // Baseline shared progress across both devices
    await devA.db.questionProgress.put(
      makeQuestionProgress('it3190', 'it3190-q-01', { attempt: 1, correct: 1, wrong: 0 }, ['opt-a'], 'correct', t0),
    );
    const fcBase = rateFlashcard({ id: 'it3190-fc-01', subjectId: 'it3190', chapterId: 'it3190-ch-01' }, 'good', null, t0).record;
    await devA.db.flashcardProgress.put(fcBase);
    await devA.engine.syncNow({ reason: 'manual' });
    await devB.engine.syncNow({ reason: 'login' });

    // Offline concurrent work on BOTH same & distinct questions
    clock.advanceMs(5_000);
    const t1 = clock.now();
    await devA.db.questionProgress.put(
      makeQuestionProgress('it3190', 'it3190-q-01', { attempt: 2, correct: 1, wrong: 1 }, ['opt-b'], 'incorrect', t1),
    );
    await devA.db.questionProgress.put(
      makeQuestionProgress('it3190', 'it3190-q-only-a', { attempt: 1, correct: 1, wrong: 0 }, ['opt-c'], 'correct', t1),
    );
    await devA.db.flashcardProgress.put(
      rateFlashcard({ id: 'it3190-fc-01', subjectId: 'it3190', chapterId: 'it3190-ch-01' }, 'again', fcBase, t1).record,
    );
    // Deliberately write oldest->newest order (matching PracticePage behavior)
    await devA.db.mistakes.put(
      makeMistake(
        'it3190',
        'it3190-q-01',
        [
          { attemptKey: 'att-a-1', context: 'practice', selectedOptionIds: ['opt-b'], timestamp: t1 - 1000 },
          { attemptKey: 'att-a-2', context: 'practice', selectedOptionIds: ['opt-c'], timestamp: t1 },
        ],
        2,
        'nhầm dấu đạo hàm',
        t1,
      ),
    );

    clock.advanceMs(5_000);
    const t2 = clock.now();
    await devB.db.questionProgress.put(
      makeQuestionProgress('it3190', 'it3190-q-01', { attempt: 2, correct: 2, wrong: 0 }, ['opt-a'], 'correct', t2),
    );
    await devB.db.questionProgress.put(
      makeQuestionProgress('it3190', 'it3190-q-only-b', { attempt: 1, correct: 0, wrong: 1 }, ['opt-d'], 'incorrect', t2),
    );
    await devB.db.flashcardProgress.put(
      rateFlashcard({ id: 'it3190-fc-01', subjectId: 'it3190', chapterId: 'it3190-ch-01' }, 'easy', fcBase, t2).record,
    );
    await devB.db.mistakes.put(
      makeMistake(
        'it3190',
        'it3190-q-01',
        [{ attemptKey: 'att-b-1', context: 'practice', selectedOptionIds: ['opt-d'], timestamp: t2 }],
        1,
        'quên chuẩn hóa feature',
        t2,
      ),
    );

    // Push A, then sync B (conflict merge + push), then pull on A
    await devA.engine.syncNow({ reason: 'manual' });
    await devB.engine.syncNow({ reason: 'manual' });
    await devA.engine.syncNow({ reason: 'manual' });

    const qpA = await devA.db.questionProgress.get('it3190:it3190-q-01');
    const qpB = await devB.db.questionProgress.get('it3190:it3190-q-01');
    expect(qpA?.attemptCount).toBe(3);
    expect(qpA?.correctCount).toBe(2);
    expect(qpA?.wrongCount).toBe(1);
    expect(qpB?.attemptCount).toBe(3);
    expect(qpB?.correctCount).toBe(2);
    expect(qpB?.wrongCount).toBe(1);
    expect(await devA.db.questionProgress.get('it3190:it3190-q-only-b')).toBeDefined();
    expect(await devB.db.questionProgress.get('it3190:it3190-q-only-a')).toBeDefined();

    // Independent practice_attempt rows preserved without drop/duplication (1 base + A + A-only + B + B-only = 5)
    expect(await devA.db.practiceAttempts.count()).toBe(5);
    expect(await devB.db.practiceAttempts.count()).toBe(5);

    // Deterministic SM-2 replay convergence across A and B
    const fcA = (await devA.db.flashcardProgress.get('it3190:it3190-fc-01')) as FlashcardProgressRecord;
    const fcB = (await devB.db.flashcardProgress.get('it3190:it3190-fc-01')) as FlashcardProgressRecord;
    expect(canonicalStringify(fcA)).toBe(canonicalStringify(fcB));
    expect(fcA.reviewCount).toBe(3);
    expect(fcA.againCount).toBe(1);

    // Mistakes merged by attemptKey, sorted DESC by timestamp, preserving both distinct notes
    const mkA = await devA.db.mistakes.get('it3190:it3190-q-01');
    const mkB = await devB.db.mistakes.get('it3190:it3190-q-01');
    expect(mkA?.history.map((h) => h.attemptKey)).toEqual(['att-b-1', 'att-a-2', 'att-a-1']);
    expect(mkB?.history.map((h) => h.attemptKey)).toEqual(['att-b-1', 'att-a-2', 'att-a-1']);
    expect(mkA?.wrongCount).toBe(3);
    expect(mkA?.personalNote).toContain('nhầm dấu đạo hàm');
    expect(mkA?.personalNote).toContain('quên chuẩn hóa feature');
  });

  it('S5: Bookmark deletion tombstone propagates without resurrection, and stale-updatedAt Undo resurrects via fresh HLC', async () => {
    const devA = await createDevice(SYNTHETIC_ALICE, 'dev-alice-bm-0001');
    const devB = await createDevice(SYNTHETIC_ALICE, 'dev-alice-bm-0002');
    const original = makeBookmark('it3180', 'it3180-q-10', 'mô hình xoắn ốc', clock.now());

    await devA.db.bookmarks.put(original);
    await devA.engine.syncNow({ reason: 'manual' });
    await devB.engine.syncNow({ reason: 'login' });
    expect(await devB.db.bookmarks.get(original.id)).toBeDefined();

    // Delete on B, sync back to A
    clock.advanceMs(2_000);
    await devB.db.bookmarks.delete(original.id);
    await devB.engine.syncNow({ reason: 'manual' });
    await devA.engine.syncNow({ reason: 'manual' });
    expect(await devA.db.bookmarks.get(original.id)).toBeUndefined();

    // Extra sync rounds never resurrect deleted bookmark
    await devA.engine.syncNow({ reason: 'manual' });
    await devB.engine.syncNow({ reason: 'manual' });
    expect(await devA.db.bookmarks.get(original.id)).toBeUndefined();
    expect(await devB.db.bookmarks.get(original.id)).toBeUndefined();

    // Simulate BookmarksPage Undo toast putting back the snapshot with the OLD updatedAt
    clock.advanceMs(2_000);
    await devB.db.bookmarks.put({ ...original });
    expect((await devB.engine.syncNow({ reason: 'manual' })).ok).toBe(true);
    await devA.engine.syncNow({ reason: 'manual' });
    expect((await devA.db.bookmarks.get(original.id))?.note).toBe('mô hình xoắn ốc');
  });

  it('S6: Offline edits accumulate durably in _syncOutbox and flush cleanly upon reconnecting (offline -> syncing -> synced)', async () => {
    const devA = await createDevice(SYNTHETIC_ALICE, 'dev-alice-off-001');
    await devA.engine.syncNow({ reason: 'login' });

    onlineState = false;
    await devA.db.bookmarks.put(makeBookmark('it3120', 'it3120-q-01', 'use case include', clock.now()));
    await devA.db.bookmarks.put(makeBookmark('it3120', 'it3120-q-02', 'sequence lifeline', clock.now()));

    const offRes = await devA.engine.syncNow({ reason: 'manual' });
    expect(offRes.status).toBe('offline');
    expect(await devA.db._syncOutbox.count()).toBe(2);

    devA.statuses.length = 0;
    onlineState = true;
    const onRes = await devA.engine.syncNow({ reason: 'online' });
    expect(onRes.ok).toBe(true);
    expect(onRes.status).toBe('synced');
    const transitions = devA.statuses.filter((s, i, arr) => i === 0 || arr[i - 1] !== s);
    expect(transitions).toEqual(['offline', 'syncing', 'synced']);
    expect(await devA.db._syncOutbox.count()).toBe(0);
  });

  it('S7: Dropping HTTP push response after server commit retries idempotently (duplicate) with zero revision drift', async () => {
    const devA = await createDevice(SYNTHETIC_ALICE, 'dev-alice-dup-001');
    await devA.engine.syncNow({ reason: 'login' });

    await devA.db.questionProgress.put(
      makeQuestionProgress('it3190', 'it3190-q-07', { attempt: 1, correct: 1, wrong: 0 }, ['opt-a'], 'correct', clock.now()),
    );

    let droppedOnce = false;
    let revAfterCommit = 0;
    const seenResultStatuses: string[] = [];
    devA.setInterceptor(async ({ url, method, forward }) => {
      const response = await forward();
      if (method === 'POST' && url.startsWith('/api/sync/push') && !droppedOnce) {
        droppedOnce = true;
        const body = (await response.clone().json()) as { currentRev: number };
        revAfterCommit = body.currentRev;
        throw new TypeError('Simulated dropped connection after commit');
      }
      if (method === 'POST' && url.startsWith('/api/sync/push')) {
        const body = (await response.clone().json()) as {
          results: Array<{ status: string }>;
          currentRev: number;
        };
        seenResultStatuses.push(...body.results.map((r) => r.status));
        expect(body.currentRev).toBe(revAfterCommit);
      }
      return response;
    });

    const first = await devA.engine.syncNow({ reason: 'manual' });
    expect(first.ok).toBe(false);
    expect(await devA.db._syncOutbox.count()).toBe(2); // practice_attempt + question_progress

    const retry = await devA.engine.syncNow({ reason: 'manual' });
    expect(retry.ok).toBe(true);
    expect(seenResultStatuses).toEqual(['duplicate', 'duplicate']);
    expect(await devA.db._syncOutbox.count()).toBe(0);
    expect((await devA.db.questionProgress.get('it3190:it3190-q-07'))?.attemptCount).toBe(1);
    expect(await devA.db.practiceAttempts.count()).toBe(1);
  });

  it('S8: Mid-flight stop() and concurrent re-edit preserve newest outbox idempotencyKey and push cleanly after reload', async () => {
    const devA = await createDevice(SYNTHETIC_ALICE, 'dev-alice-mid-001');
    const devB = await createDevice(SYNTHETIC_ALICE, 'dev-alice-mid-002');
    await devA.engine.syncNow({ reason: 'login' });

    const bmId = 'it3180:it3180-q-22';
    await devA.db.bookmarks.put(makeBookmark('it3180', 'it3180-q-22', 'version 1', clock.now()));
    const firstKey = (await devA.db._syncOutbox.get(`bookmark:${bmId}`))?.idempotencyKey;

    let editedMidFlight = false;
    devA.setInterceptor(async ({ url, method, forward }) => {
      if (method === 'POST' && url.startsWith('/api/sync/push') && !editedMidFlight) {
        editedMidFlight = true;
        const resp = await forward();
        // Before client processes HTTP response, user writes version 2 and closes/reloads tab
        clock.advanceMs(500);
        await devA.db.bookmarks.put(makeBookmark('it3180', 'it3180-q-22', 'version 2 after edit', clock.now()));
        devA.engine.stop();
        return resp;
      }
      return forward();
    });

    await devA.engine.syncNow({ reason: 'manual' });
    const pendingAfterReload = await devA.db._syncOutbox.get(`bookmark:${bmId}`);
    expect(pendingAfterReload).toBeDefined();
    expect(pendingAfterReload?.idempotencyKey).not.toBe(firstKey);
    expect((pendingAfterReload?.payload as { note?: string })?.note).toBe('version 2 after edit');

    // Fresh CloudSyncEngine simulates reloaded tab
    devA.setInterceptor(null);
    const reloadedEngine = new CloudSyncEngine({
      userId: devA.userId,
      database: devA.db,
      deviceId: devA.deviceId,
      fetchImpl: devA.fetchImpl,
      debounceMs: 60_000,
    });
    engines.push(reloadedEngine);

    const res = await reloadedEngine.syncNow({ reason: 'login' });
    expect(res.ok).toBe(true);
    expect(await devA.db._syncOutbox.count()).toBe(0);

    await devB.engine.syncNow({ reason: 'login' });
    // Because stop() fired before version 1's serverRev persisted locally, bookmark merge preserves version 2 without losing version 1
    expect((await devB.db.bookmarks.get(bmId))?.note).toContain('version 2 after edit');

    // Also verify live (non-stopped) concurrent re-edit while push HTTP call is in-flight:
    // mismatched idempotencyKey preserves the newer outbox mutation, advances baseServerRev, and syncs exact text.
    const bmLiveId = 'it3180:it3180-q-23';
    await devA.db.bookmarks.put(makeBookmark('it3180', 'it3180-q-23', 'live v1', clock.now()));
    let liveReedited = false;
    devA.setInterceptor(async ({ url, method, forward }) => {
      if (method === 'POST' && url.startsWith('/api/sync/push') && !liveReedited) {
        liveReedited = true;
        const resp = await forward();
        clock.advanceMs(500);
        await devA.db.bookmarks.put(makeBookmark('it3180', 'it3180-q-23', 'live v2 exact', clock.now()));
        return resp;
      }
      return forward();
    });
    expect((await reloadedEngine.syncNow({ reason: 'manual' })).ok).toBe(true);
    expect(await devA.db._syncOutbox.count()).toBe(0);
    await devB.engine.syncNow({ reason: 'manual' });
    expect((await devB.db.bookmarks.get(bmLiveId))?.note).toBe('live v2 exact');
  });

  it('S9: Expired session (401) transitions to reauth_required without dropping outbox, then resumes after re-auth', async () => {
    let expiredEvents = 0;
    const devA = await createDevice(SYNTHETIC_ALICE, 'dev-alice-exp-001', {
      onSessionExpired: () => {
        expiredEvents += 1;
      },
    });
    await devA.engine.syncNow({ reason: 'login' });

    // Revoke session rows in D1 to force authentic Worker 401 UNAUTHORIZED
    d1.rawDb.exec('DELETE FROM sessions');
    await devA.db.bookmarks.put(makeBookmark('it3190', 'it3190-q-33', 'giữ an toàn khi hết hạn', clock.now()));

    const resExpired = await devA.engine.syncNow({ reason: 'manual' });
    expect(resExpired.ok).toBe(false);
    expect(resExpired.status).toBe('reauth_required');
    expect(expiredEvents).toBe(1);
    expect(await devA.db._syncOutbox.count()).toBe(1);
    expect(devA.engine.getSnapshot().userMessage).toBeTruthy();
    expect(devA.engine.getSnapshot().userMessage).not.toMatch(/401|UNAUTHORIZED|Error|SQL/i);

    await devA.reauthenticate();
    const resRecovered = await devA.engine.syncNow({ reason: 'login' });
    expect(resRecovered.ok).toBe(true);
    expect(resRecovered.status).toBe('synced');
    expect(await devA.db._syncOutbox.count()).toBe(0);
  });

  it('S10, S11, S12: Account switching A -> Guest -> B -> A isolates IndexedDB, db Proxy, liveQuery, pending outbox, and D1', async () => {
    const aliceSign = await performGoogleSignIn({
      handler,
      env,
      oidc,
      profile: SYNTHETIC_ALICE,
      deviceId: 'dev-shared-browser',
      clientIp: '198.51.100.201',
    });
    const bobSign = await performGoogleSignIn({
      handler,
      env,
      oidc,
      profile: SYNTHETIC_BOB,
      deviceId: 'dev-shared-browser',
      clientIp: '198.51.100.202',
    });
    const aliceFetch = makeCookieJarFetch({
      handler,
      env,
      clientIp: '198.51.100.201',
      initialCookie: aliceSign.sessionCookieHeader,
      stats: { requests: 0, statuses: [], urls: [] },
      getInterceptor: () => null,
      cookieRef: { value: null },
    });
    const bobFetch = makeCookieJarFetch({
      handler,
      env,
      clientIp: '198.51.100.202',
      initialCookie: bobSign.sessionCookieHeader,
      stats: { requests: 0, statuses: [], urls: [] },
      getInterceptor: () => null,
      cookieRef: { value: null },
    });
    const aliceSession = await fetchAuthSession(undefined, aliceFetch);
    const bobSession = await fetchAuthSession(undefined, bobFetch);
    if (!aliceSession.authenticated || !bobSession.authenticated) {
      throw new Error('Expected both sessions authenticated');
    }

    const aliceId = aliceSession.user.userId;
    const bobId = bobSession.user.userId;

    try {
      // Switch to Alice & write both a synced attempt and an unsynced pending bookmark (S10 logout-keep_local)
      const aliceOpened = await switchToAccountDatabase(aliceId);
      expect(getActiveNamespace()).toBe(aliceOpened.namespace);
      expect(aliceOpened.database.name).toMatch(/^exam_studio_acct_[0-9a-f]{24}$/);

      await db.examAttempts.put(
        makeExamAttempt('att-alice-closed-1', {
          status: 'submitted',
          submittedAt: clock.now(),
          snapshot: makeFrozenSnapshot(['opt-a'], 75),
        }),
      );
      const aliceEngine1 = new CloudSyncEngine({
        userId: aliceId,
        database: aliceOpened.database,
        deviceId: 'dev-shared-browser',
        fetchImpl: aliceFetch,
        debounceMs: 60_000,
      });
      await aliceEngine1.syncNow({ reason: 'login' });

      // Leave 1 pending offline change for Alice before switching to Guest
      await db.bookmarks.put(makeBookmark('it3190', 'it3190-q-alice-secret', 'alice pending', clock.now()));
      expect(await aliceOpened.database._syncOutbox.count()).toBe(1);
      aliceEngine1.stop();

      // Switch to Guest: 0 of Alice's rows visible
      const guestDb = await switchToGuestDatabase();
      expect(getActiveNamespace()).toBe('guest');
      expect(guestDb.name).toBe('exam_studio_v1');
      expect(await db.bookmarks.count()).toBe(0);
      expect(await db.examAttempts.count()).toBe(0);

      // Switch to Bob: distinct isolated DB, 0 of Alice's rows locally or via liveQuery or in D1
      const bobOpened = await switchToAccountDatabase(bobId);
      expect(bobOpened.database.name).not.toBe(aliceOpened.database.name);
      expect(await db.bookmarks.count()).toBe(0);

      const observedBobAttempts = await new Promise<ExamAttemptRecord[]>((resolve) => {
        const unsub = observeClosedExamAttempts('it3190', (rows) => {
          unsub();
          resolve(rows);
        });
      });
      expect(observedBobAttempts).toHaveLength(0);

      await db.bookmarks.put(makeBookmark('it3180', 'it3180-q-bob-only', 'bob note', clock.now()));
      const bobEngine = new CloudSyncEngine({
        userId: bobId,
        database: bobOpened.database,
        deviceId: 'dev-shared-browser',
        fetchImpl: bobFetch,
        debounceMs: 60_000,
      });
      await bobEngine.syncNow({ reason: 'login' });
      bobEngine.stop();

      const bobExport = await fetchAccountExport(undefined, bobFetch);
      expect(bobExport.records.map((r) => r.entityKey)).toEqual(['it3180:it3180-q-bob-only']);

      // Verify Alice's pending bookmark was NEVER uploaded under Bob's user_id in D1
      const bobD1Rows = d1.rawDb
        .prepare('SELECT entity_key FROM sync_records WHERE user_id = ?')
        .all(bobId) as Array<{ entity_key: string }>;
      expect(bobD1Rows.some((r) => r.entity_key.includes('alice'))).toBe(false);

      // Switch back to Alice: preserved pending bookmark & outbox entry still intact, then syncs cleanly
      const aliceReopened = await switchToAccountDatabase(aliceId);
      expect(await db.bookmarks.get('it3190:it3190-q-alice-secret')).toBeDefined();
      expect(await db.bookmarks.get('it3180:it3180-q-bob-only')).toBeUndefined();
      expect(await aliceReopened.database._syncOutbox.count()).toBe(1);

      const aliceEngine2 = new CloudSyncEngine({
        userId: aliceId,
        database: aliceReopened.database,
        deviceId: 'dev-shared-browser',
        fetchImpl: aliceFetch,
        debounceMs: 60_000,
      });
      expect((await aliceEngine2.syncNow({ reason: 'login' })).ok).toBe(true);
      expect(await aliceReopened.database._syncOutbox.count()).toBe(0);
      aliceEngine2.stop();
    } finally {
      await deleteAccountDatabaseByUserId(aliceId);
      await deleteAccountDatabaseByUserId(bobId);
    }
  });

  it('S13: Skewed device clocks (-4m, +3m, and +20m future drift rebase) sync and merge cleanly', async () => {
    const devA = await createDevice(SYNTHETIC_ALICE, 'dev-alice-skew-01');
    const devB = await createDevice(SYNTHETIC_ALICE, 'dev-alice-skew-02');
    const devC = await createDevice(SYNTHETIC_ALICE, 'dev-alice-skew-03');

    await withDeviceClock(-4 * 60_000, async () => {
      await devA.db.bookmarks.put(makeBookmark('it3190', 'it3190-q-skew-a', 'from -4m clock', Date.now()));
      expect((await devA.engine.syncNow({ reason: 'manual' })).ok).toBe(true);
    });

    await withDeviceClock(3 * 60_000, async () => {
      await devB.db.bookmarks.put(makeBookmark('it3190', 'it3190-q-skew-b', 'from +3m clock', Date.now()));
      expect((await devB.engine.syncNow({ reason: 'manual' })).ok).toBe(true);
    });

    // Write on Device C BEFORE initial bootstrap so its outbox carries a raw +20m future HLC (> 5m cap)
    let sawDriftReject = false;
    devC.setInterceptor(async ({ url, method, forward }) => {
      const response = await forward();
      if (method === 'POST' && url.startsWith('/api/sync/push')) {
        const body = (await response.clone().json()) as { results: Array<{ status: string; errorCode?: string }> };
        if (body.results.some((r) => r.status === 'rejected' && r.errorCode === 'INVALID_REQUEST')) {
          sawDriftReject = true;
        }
      }
      return response;
    });
    await withDeviceClock(20 * 60_000, async () => {
      await devC.db.bookmarks.put(makeBookmark('it3190', 'it3190-q-skew-c', 'from +20m clock', Date.now()));
      const res = await devC.engine.syncNow({ reason: 'manual' });
      expect(res.ok).toBe(true);
      expect(sawDriftReject).toBe(true);
      expect(await devC.db._syncOutbox.count()).toBe(0);
    });

    await devA.engine.syncNow({ reason: 'manual' });
    expect((await devA.db.bookmarks.get('it3190:it3190-q-skew-a'))?.note).toBe('from -4m clock');
    expect((await devA.db.bookmarks.get('it3190:it3190-q-skew-b'))?.note).toBe('from +3m clock');
    expect((await devA.db.bookmarks.get('it3190:it3190-q-skew-c'))?.note).toBe('from +20m clock');
  });

  it('S14: Frozen closed mock snapshots stay immutable, divergent double-offline submissions clone cleanly, and unsynced draft conflicts preserve choices with all 3 resolutions', async () => {
    const devA = await createDevice(SYNTHETIC_ALICE, 'dev-alice-exam-aa11', { deviceShort: 'examaa11' });
    const devB = await createDevice(SYNTHETIC_ALICE, 'dev-alice-exam-bb22', { deviceShort: 'exambb22' });
    const t0 = clock.now();

    // 1. Seed shared in_progress attempt on both devices
    const attempt1 = makeExamAttempt('att-it3190-final-1', { revision: 1, updatedAt: t0 });
    const attempt2 = makeExamAttempt('att-it3190-final-2', { revision: 1, updatedAt: t0 });
    await devA.db.examAttempts.bulkPut([attempt1, attempt2]);
    await devA.engine.syncNow({ reason: 'manual' });
    await devB.engine.syncNow({ reason: 'login' });

    // Device A submits attempt1 (officialAccuracyPercent = 75); Device B leaves stale in_progress revision 2
    const frozen1 = makeFrozenSnapshot(['opt-a'], 75);
    const closed1: ExamAttemptRecord = {
      ...attempt1,
      revision: 2,
      status: 'submitted',
      submittedAt: t0 + 10_000,
      answers: { 'it3190-q-01': ['opt-a'] },
      snapshot: frozen1,
      updatedAt: t0 + 10_000,
    };
    await devA.db.examAttempts.put(closed1);
    await devA.engine.syncNow({ reason: 'manual' });

    await devB.db.examAttempts.put({
      ...attempt1,
      revision: 3,
      status: 'in_progress',
      answers: { 'it3190-q-01': ['opt-d'] },
      updatedAt: t0 + 20_000,
    });
    await devB.engine.syncNow({ reason: 'manual' });
    const bAfter1 = await devB.db.examAttempts.get('att-it3190-final-1');
    expect(bAfter1?.status).toBe('submitted');
    expect(bAfter1?.snapshot?.officialAccuracyPercent).toBe(75);
    expect(canonicalStringify(bAfter1?.snapshot)).toBe(canonicalStringify(frozen1));

    // 2. Double-offline divergent submission on attempt2
    const closed2A: ExamAttemptRecord = {
      ...attempt2,
      revision: 2,
      status: 'submitted',
      submittedAt: t0 + 30_000,
      answers: { 'it3190-q-01': ['opt-a'] },
      snapshot: makeFrozenSnapshot(['opt-a'], 75),
      updatedAt: t0 + 30_000,
    };
    const closed2B: ExamAttemptRecord = {
      ...attempt2,
      revision: 2,
      status: 'submitted',
      submittedAt: t0 + 35_000,
      answers: { 'it3190-q-01': ['opt-b'] },
      snapshot: makeFrozenSnapshot(['opt-b'], 50),
      updatedAt: t0 + 35_000,
    };
    await devA.db.examAttempts.put(closed2A);
    await devB.db.examAttempts.put(closed2B);

    await devA.engine.syncNow({ reason: 'manual' });
    await devB.engine.syncNow({ reason: 'manual' });
    await devA.engine.syncNow({ reason: 'manual' });

    const cloneId = 'att-it3190-final-2--conflict-exambb22';
    expect((await devB.db.examAttempts.get('att-it3190-final-2'))?.snapshot?.officialAccuracyPercent).toBe(75);
    expect((await devB.db.examAttempts.get(cloneId))?.snapshot?.officialAccuracyPercent).toBe(50);
    expect((await devA.db.examAttempts.get(cloneId))?.snapshot?.officialAccuracyPercent).toBe(50);

    const bExamConflicts = (await devB.engine.listOpenConflicts()).filter((c) => c.entityType === 'exam_attempt');
    expect(bExamConflicts.some((c) => c.conflictAttemptId === cloneId)).toBe(true);
    for (const c of bExamConflicts) {
      await devB.engine.dismissConflict(c.conflictId);
    }

    // 3. Divergent unsynced question_draft records resolved via keep_local, use_remote, combine_notes
    const draftKeys = ['it3190-q-d1', 'it3190-q-d2', 'it3190-q-d3'] as const;
    for (const qid of draftKeys) {
      await devA.db.questionDrafts.put(makeDraft('it3190', qid, ['opt-a'], `remote note ${qid}`, t0 + 40_000));
      await devB.db.questionDrafts.put(makeDraft('it3190', qid, ['opt-b'], `local note ${qid}`, t0 + 41_000));
    }
    await devA.engine.syncNow({ reason: 'manual' });
    await devB.engine.syncNow({ reason: 'manual' });

    // Local draft selections remain untouched until user decides
    for (const qid of draftKeys) {
      expect((await devB.db.questionDrafts.get(`it3190:${qid}`))?.selectedOptionIds).toEqual(['opt-b']);
    }
    const draftConflicts = await devB.engine.listOpenConflicts();
    expect(draftConflicts).toHaveLength(3);

    const byKey = new Map(draftConflicts.map((c) => [c.entityKey, c.conflictId]));
    await devB.engine.resolveDraftConflict(byKey.get('it3190:it3190-q-d1')!, 'keep_local');
    await devB.engine.resolveDraftConflict(byKey.get('it3190:it3190-q-d2')!, 'use_remote');
    await devB.engine.resolveDraftConflict(byKey.get('it3190:it3190-q-d3')!, 'combine_notes');

    expect(await devB.engine.listOpenConflicts()).toHaveLength(0);
    await devB.engine.syncNow({ reason: 'manual' });
    await devA.engine.syncNow({ reason: 'manual' });

    expect((await devA.db.questionDrafts.get('it3190:it3190-q-d1'))?.selectedOptionIds).toEqual(['opt-b']);
    expect((await devB.db.questionDrafts.get('it3190:it3190-q-d2'))?.selectedOptionIds).toEqual(['opt-a']);
    const d3 = await devA.db.questionDrafts.get('it3190:it3190-q-d3');
    expect(d3?.selectedOptionIds).toEqual(['opt-b']);
    expect(d3?.scratchpad).toContain('local note it3190-q-d3');
    expect(d3?.scratchpad).toContain('remote note it3190-q-d3');
  });

  it('S17 & S18: Account export is strictly scoped without secrets; account deletion wipes User A, revokes Device B, and preserves User B', async () => {
    const aliceA = await createDevice(SYNTHETIC_ALICE, 'dev-alice-del-01');
    const aliceB = await createDevice(SYNTHETIC_ALICE, 'dev-alice-del-02');
    const bob = await createDevice(SYNTHETIC_BOB, 'dev-bob-safe-001');

    await aliceA.db.bookmarks.put(makeBookmark('it3190', 'it3190-q-a', 'alice export item', clock.now()));
    await bob.db.bookmarks.put(makeBookmark('it3180', 'it3180-q-b', 'bob safe item', clock.now()));
    await aliceA.engine.syncNow({ reason: 'manual' });
    await aliceB.engine.syncNow({ reason: 'login' });
    await bob.engine.syncNow({ reason: 'manual' });

    const exported = await fetchAccountExport(undefined, aliceA.fetchImpl);
    expect(exported.user.email).toBe(SYNTHETIC_ALICE.email);
    expect(exported.records.map((r) => r.entityKey)).toEqual(['it3190:it3190-q-a']);
    const exportText = JSON.stringify(exported);
    expect(exportText).not.toContain('provider_sub');
    expect(exportText).not.toContain('token_hash');
    expect(exportText).not.toContain(SYNTHETIC_ALICE.sub);
    expect(exportText).not.toContain('bob safe item');

    const deleted = await deleteCloudAccount(ACCOUNT_DELETE_CONFIRMATION, undefined, aliceA.fetchImpl);
    expect(deleted.deleted).toBe(true);
    expect(deleted.deletedRecords).toBeGreaterThanOrEqual(1);

    // Alice's second device is immediately revoked
    const bSync = await aliceB.engine.syncNow({ reason: 'manual' });
    expect(bSync.status).toBe('reauth_required');

    // Bob's account remains completely untouched
    const bobExport = await fetchAccountExport(undefined, bob.fetchImpl);
    expect(bobExport.records.map((r) => r.entityKey)).toEqual(['it3180:it3180-q-b']);
  });

  it('S19: 429 rate limit, 503 D1 quota outage, and network errors keep local edits safe with calm Vietnamese message and backoff, then recover', async () => {
    const devA = await createDevice(SYNTHETIC_ALICE, 'dev-alice-err-01');
    await devA.engine.syncNow({ reason: 'login' });
    await devA.db.bookmarks.put(makeBookmark('it3120', 'it3120-q-resilient', 'an toàn cục bộ', clock.now()));

    // 429 RATE_LIMITED
    devA.setInterceptor(async ({ url, method, forward }) => {
      if (method === 'POST' && url.startsWith('/api/sync/push')) {
        return new Response(
          JSON.stringify({ error: { code: 'RATE_LIMITED', message: 'Too many requests', retryAfterSeconds: 30 } }),
          { status: 429, headers: { 'Content-Type': 'application/json', 'Retry-After': '30' } },
        );
      }
      return forward();
    });
    const r429 = await devA.engine.syncNow({ reason: 'manual' });
    expect(r429.status).toBe('quota_limited');
    expect((devA.engine.getSnapshot().nextRetryAt ?? 0) >= clock.now() + 30_000).toBe(true);
    expect(devA.engine.getSnapshot().userMessage).not.toMatch(/429|RATE_LIMITED|Too many/i);

    // 503 QUOTA_EXCEEDED via real D1 error injection
    devA.setInterceptor(null);
    d1.setErrorInterceptor((sql) => {
      if (/INSERT INTO sync_records|UPDATE user_sync_state/i.test(sql)) {
        return new Error('D1_ERROR: exceeded free tier daily write quota at internal SQLite offset 42');
      }
      return null;
    });
    const r503 = await devA.engine.syncNow({ reason: 'manual' });
    expect(r503.status).toBe('quota_limited');
    expect(devA.engine.getSnapshot().userMessage).not.toMatch(/503|D1_ERROR|SQLite|quota/i);
    expect(await devA.db._syncOutbox.count()).toBe(1);

    // Network outage
    d1.setErrorInterceptor(null);
    devA.setInterceptor(async () => {
      throw new TypeError('Failed to fetch');
    });
    const rNet = await devA.engine.syncNow({ reason: 'manual' });
    expect(rNet.status).toBe('error');
    expect((devA.engine.getSnapshot().nextRetryAt ?? 0) > clock.now()).toBe(true);
    expect(devA.engine.getSnapshot().userMessage).not.toMatch(/Failed to fetch|TypeError/i);

    // Backend recovers -> queued bookmark syncs
    devA.setInterceptor(null);
    const rOk = await devA.engine.syncNow({ reason: 'manual' });
    expect(rOk.ok).toBe(true);
    expect(rOk.status).toBe('synced');
    expect(await devA.db._syncOutbox.count()).toBe(0);
    expect(SYNC_ENTITY_TYPES).toContain('bookmark');
  });

  it('S20: Unchecked roadmap tasks, removed PDF page bookmarks, and >180d 410 CURSOR_EXPIRED compaction never resurrect deleted data while preserving unsynced edits', async () => {
    const devA = await createDevice(SYNTHETIC_ALICE, 'dev-alice-tomb-01');
    const devB = await createDevice(SYNTHETIC_ALICE, 'dev-alice-tomb-02');
    const t0 = clock.now();

    await devA.db.roadmapPlans.put({
      id: 'it3190',
      subjectId: 'it3190',
      startDate: '2026-06-01',
      targetExamDate: '2026-07-15',
      dailyMinutes: 60,
      completedTaskIds: ['task-1', 'task-2'],
      updatedAt: t0,
    });
    await devA.db.readingProgress.put({
      id: 'it3190:it3190-mat-001',
      subjectId: 'it3190',
      materialId: 'it3190-mat-001',
      isCustomPdf: false,
      lastPage: 10,
      totalPages: 30,
      pageBookmarks: [
        { page: 4, label: 'Old bookmark', createdAt: t0 },
        { page: 10, label: 'Keep bookmark', createdAt: t0 },
      ],
      updatedAt: t0,
    });
    await devA.db.bookmarks.put(makeBookmark('it3190', 'it3190-q-old-del', 'will expire in 181d', t0));
    await devA.engine.syncNow({ reason: 'manual' });
    await devB.engine.syncNow({ reason: 'login' });

    // Device A unchecks task-1, removes page 4 bookmark, and deletes it3190-q-old-del
    clock.advanceMs(5_000);
    const t1 = clock.now();
    await devA.db.roadmapPlans.put({
      id: 'it3190',
      subjectId: 'it3190',
      startDate: '2026-06-01',
      targetExamDate: '2026-07-15',
      dailyMinutes: 60,
      completedTaskIds: ['task-2'],
      updatedAt: t1,
    });
    await devA.db.readingProgress.put({
      id: 'it3190:it3190-mat-001',
      subjectId: 'it3190',
      materialId: 'it3190-mat-001',
      isCustomPdf: false,
      lastPage: 10,
      totalPages: 30,
      pageBookmarks: [{ page: 10, label: 'Keep bookmark', createdAt: t0 }],
      updatedAt: t1,
    });
    await devA.db.bookmarks.delete('it3190:it3190-q-old-del');
    await devA.engine.syncNow({ reason: 'manual' });

    // Advance clock past 180-day tombstone retention while Device B was offline
    clock.advanceDays(181);
    await devA.reauthenticate();
    await devB.reauthenticate();

    // Trigger lazy tombstone compaction on server via Device A push + fresh active write
    await devA.db.bookmarks.put(makeBookmark('it3190', 'it3190-q-fresh', 'created after 181d', clock.now()));
    await devA.engine.syncNow({ reason: 'manual' });

    // Device B also created an unsynced offline bookmark right before reconnecting
    await devB.db.bookmarks.put(makeBookmark('it3180', 'it3180-q-b-offline', 'must survive 410', clock.now()));

    devB.stats.statuses.length = 0;
    devB.stats.urls.length = 0;
    const bRes = await devB.engine.syncNow({ reason: 'manual' });
    expect(bRes.ok).toBe(true);
    expect(devB.stats.statuses).toContain(410);
    expect(devB.stats.urls.some((u) => u.includes('/api/sync/bootstrap') && u.includes('includeTombstones=1'))).toBe(true);

    // Deleted bookmark, unchecked roadmap task, and removed PDF bookmark must NOT resurrect
    expect(await devB.db.bookmarks.get('it3190:it3190-q-old-del')).toBeUndefined();
    expect((await devB.db.roadmapPlans.get('it3190'))?.completedTaskIds).toEqual(['task-2']);
    expect((await devB.db.readingProgress.get('it3190:it3190-mat-001'))?.pageBookmarks.map((p) => p.page)).toEqual([10]);

    // Both Device A's fresh record and Device B's unsynced offline record exist and converge
    expect((await devB.db.bookmarks.get('it3190:it3190-q-fresh'))?.note).toBe('created after 181d');
    expect((await devB.db.bookmarks.get('it3180:it3180-q-b-offline'))?.note).toBe('must survive 410');
    await devA.engine.syncNow({ reason: 'manual' });
    expect((await devA.db.bookmarks.get('it3180:it3180-q-b-offline'))?.note).toBe('must survive 410');
  });
});
