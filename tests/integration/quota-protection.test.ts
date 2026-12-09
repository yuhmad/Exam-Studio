// @vitest-environment node
import 'fake-indexeddb/auto';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { compareHlc } from '../../shared/sync-contract';
import {
  CloudSyncEngine,
  ExamStudioDatabase,
  SYNC_BROADCAST_CHANNEL,
  fetchAuthSession,
  updateAppSettings,
} from '../../src/storage';
import { createWorkerHandler } from '../../worker/index';
import type { Env } from '../../worker/types';
import {
  SYNTHETIC_ALICE,
  TEST_ORIGIN,
  createD1TestHarness,
  createTestClock,
  createTestEnv,
  createTestRsaOidcAdapter,
  extractCookieValue,
  getSetCookies,
  performGoogleSignIn,
  type D1TestHarness,
  type TestClock,
  type TestRsaOidcAdapter,
} from './d1TestHarness';

const BASE_ISO = '2026-06-05T08:00:00.000Z';
let dbSeq = 0;

function makeBookmark(questionId: string, note: string, updatedAt: number) {
  return {
    id: `it3190:${questionId}`,
    subjectId: 'it3190' as const,
    questionId,
    chapterId: 'it3190-ch-01',
    note,
    createdAt: Date.parse(BASE_ISO),
    updatedAt,
  };
}

function makeProgress(questionId: string, attemptCount: number, now: number) {
  return {
    id: `it3190:${questionId}`,
    subjectId: 'it3190' as const,
    questionId,
    attemptCount,
    correctCount: attemptCount,
    wrongCount: 0,
    lastSelectedOptionIds: ['opt-a'],
    lastVerdict: 'correct' as const,
    lastVerificationStatus: 'VERIFIED' as const,
    answerContractVersion: 1,
    contentVersion: '1.0.0',
    firstAttemptAt: Date.parse(BASE_ISO),
    lastAttemptAt: now,
    updatedAt: now,
  };
}

function makeDraft(questionId: string, selectedOptionIds: string[], scratchpad: string, now: number) {
  return {
    id: `it3190:${questionId}`,
    subjectId: 'it3190' as const,
    questionId,
    selectedOptionIds,
    scratchpad,
    revealedHintLevel: 1 as const,
    collapsedHintLevels: [] as Array<1 | 2 | 3>,
    answerContractVersion: 1,
    contentVersion: '1.0.0',
    updatedAt: now,
  };
}

async function flushAsyncWork(ticks = 6): Promise<void> {
  for (let i = 0; i < ticks; i += 1) {
    await new Promise<void>((resolve) => setImmediate(resolve));
  }
}

async function waitForStatus(
  engine: CloudSyncEngine,
  target: 'synced' | 'quota_limited' | 'error' | 'offline',
): Promise<void> {
  if (engine.getSnapshot().status === target) return;
  await new Promise<void>((resolve) => {
    const unsub = engine.subscribe((snap) => {
      if (snap.status === target) {
        unsub();
        resolve();
      }
    });
  });
}

class FakeBroadcastChannel {
  static channels = new Map<string, Set<FakeBroadcastChannel>>();
  static posted: Array<{ name: string; data: unknown }> = [];

  readonly name: string;
  private readonly listeners = new Set<(event: MessageEvent<unknown>) => void>();
  private closed = false;

  constructor(name: string) {
    this.name = name;
    let bucket = FakeBroadcastChannel.channels.get(name);
    if (!bucket) {
      bucket = new Set();
      FakeBroadcastChannel.channels.set(name, bucket);
    }
    bucket.add(this);
  }

  addEventListener(type: string, listener: (event: MessageEvent<unknown>) => void): void {
    if (type === 'message') {
      this.listeners.add(listener);
    }
  }

  removeEventListener(type: string, listener: (event: MessageEvent<unknown>) => void): void {
    if (type === 'message') {
      this.listeners.delete(listener);
    }
  }

  postMessage(data: unknown): void {
    if (this.closed) return;
    FakeBroadcastChannel.posted.push({ name: this.name, data });
    const peers = FakeBroadcastChannel.channels.get(this.name);
    if (!peers) return;
    for (const peer of peers) {
      if (peer === this || peer.closed) continue;
      const evt = { data } as MessageEvent<unknown>;
      for (const listener of peer.listeners) {
        listener(evt);
      }
    }
  }

  close(): void {
    this.closed = true;
    FakeBroadcastChannel.channels.get(this.name)?.delete(this);
  }

  static reset(): void {
    FakeBroadcastChannel.channels.clear();
    FakeBroadcastChannel.posted = [];
  }
}

describe('Wave R3 client quota protection & fault-injection suite', () => {
  let d1: D1TestHarness;
  let env: Env;
  let clock: TestClock;
  let oidc: TestRsaOidcAdapter;
  let handler: { fetch(request: Request, env: Env): Promise<Response> };
  const openedDbs: ExamStudioDatabase[] = [];
  const engines: CloudSyncEngine[] = [];
  const originalBroadcastChannel = globalThis.BroadcastChannel;

  async function createAuthenticatedClient(deviceId: string) {
    const signIn = await performGoogleSignIn({
      handler,
      env,
      oidc,
      profile: SYNTHETIC_ALICE,
      deviceId,
      clientIp: '198.51.100.77',
    });
    expect(signIn.sessionCookieHeader).toBeTruthy();

    let cookie = signIn.sessionCookieHeader;
    let pushCalls = 0;
    let totalCalls = 0;
    let overrideFetch: ((url: string, method: string, forward: () => Promise<Response>) => Promise<Response>) | null =
      null;

    const fetchImpl: typeof fetch = async (input, init) => {
      const rawUrl = typeof input === 'string' ? input : input instanceof URL ? input.toString() : input.url;
      const fullUrl = new URL(rawUrl, TEST_ORIGIN);
      const method = (init?.method ?? 'GET').toUpperCase();
      const headers = new Headers(init?.headers);
      headers.set('CF-Connecting-IP', '198.51.100.77');
      if (cookie) headers.set('Cookie', cookie);
      if (method === 'POST' || method === 'DELETE') {
        headers.set('Origin', TEST_ORIGIN);
        headers.set('Sec-Fetch-Site', 'same-origin');
      }
      const req = new Request(fullUrl, {
        method,
        headers,
        ...(init?.body !== undefined ? { body: init.body } : {}),
      });
      const forward = async () => {
        totalCalls += 1;
        if (method === 'POST' && fullUrl.pathname === '/api/sync/push') {
          pushCalls += 1;
        }
        const resp = await handler.fetch(req, env);
        for (const sc of getSetCookies(resp)) {
          if (sc.startsWith('__Host-es_session=')) {
            const val = extractCookieValue(sc);
            cookie = val.length > 0 ? `__Host-es_session=${val}` : null;
          }
        }
        return resp;
      };
      if (overrideFetch) {
        return overrideFetch(`${fullUrl.pathname}${fullUrl.search}`, method, forward);
      }
      return forward();
    };

    const session = await fetchAuthSession(undefined, fetchImpl);
    if (!session.authenticated) {
      throw new Error('Expected authenticated session');
    }
    totalCalls = 0;
    pushCalls = 0;

    dbSeq += 1;
    const database = new ExamStudioDatabase(`quota_prot_${deviceId}_${dbSeq}`, {
      enableSyncOutbox: true,
      getDeviceShort: () => 'quota111',
    });
    await database.open();
    openedDbs.push(database);

    return {
      userId: session.user.userId,
      deviceId,
      database,
      fetchImpl,
      getPushCalls: () => pushCalls,
      getTotalCalls: () => totalCalls,
      resetCounts: () => {
        pushCalls = 0;
        totalCalls = 0;
      },
      setOverride: (
        fn: ((url: string, method: string, forward: () => Promise<Response>) => Promise<Response>) | null,
      ) => {
        overrideFetch = fn;
      },
    };
  }

  beforeEach(async () => {
    FakeBroadcastChannel.reset();
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date'] });
    vi.setSystemTime(Date.parse(BASE_ISO));
    clock = createTestClock(BASE_ISO);
    d1 = createD1TestHarness();
    env = createTestEnv(d1.db);
    oidc = await createTestRsaOidcAdapter({ now: () => Date.now() });
    handler = createWorkerHandler({ oidc: oidc.adapter, now: () => Date.now() });
  });

  afterEach(async () => {
    for (const engine of engines.splice(0)) {
      engine.stop();
    }
    for (const inst of openedDbs.splice(0)) {
      inst.close();
      await inst.delete();
    }
    d1.close();
    vi.useRealTimers();
    vi.restoreAllMocks();
    if (originalBroadcastChannel) {
      globalThis.BroadcastChannel = originalBroadcastChannel;
    } else {
      delete (globalThis as unknown as Record<string, unknown>).BroadcastChannel;
    }
  });

  it('suppresses semantic no-op re-puts (incl. scrollPosition-only lessonProgress, zoomPercent, and theme) while keeping real edits and Bookmark Undo', async () => {
    dbSeq += 1;
    const database = new ExamStudioDatabase(`quota_noop_${dbSeq}`, {
      enableSyncOutbox: true,
      getDeviceShort: () => 'noop0001',
    });
    await database.open();
    openedDbs.push(database);

    const t0 = Date.now();
    // Seed initial rows
    const bm = makeBookmark('it3190-q-01', 'note 1', t0);
    await database.bookmarks.put(bm);
    await database.questionDrafts.put(makeDraft('it3190-q-01', ['opt-a'], 'scratch', t0));
    await database.roadmapPlans.put({
      id: 'it3190',
      subjectId: 'it3190',
      startDate: '2026-06-01',
      targetExamDate: '2026-07-01',
      dailyMinutes: 60,
      completedTaskIds: ['t-b', 't-a'],
      updatedAt: t0,
    });
    await database.readingProgress.put({
      id: 'it3190:it3190-mat-001',
      subjectId: 'it3190',
      materialId: 'it3190-mat-001',
      isCustomPdf: false,
      lastPage: 5,
      totalPages: 40,
      zoomPercent: 100,
      pageBookmarks: [{ page: 5, label: 'p5', createdAt: t0 }],
      updatedAt: t0,
    });
    await database.lessonProgress.put({
      id: 'it3190:it3190-les-01',
      subjectId: 'it3190',
      lessonId: 'it3190-les-01',
      openedAt: t0,
      lastViewedAt: t0,
      scrollPosition: 100,
      updatedAt: t0,
    });
    await database.questionProgress.put(makeProgress('it3190-q-01', 1, t0));
    await database.mistakes.put({
      id: 'it3190:it3190-q-01',
      subjectId: 'it3190',
      questionId: 'it3190-q-01',
      chapterId: 'it3190-ch-01',
      topicId: 'it3190-tp-01',
      wrongCount: 2,
      lastWrongAt: t0,
      lastSelectedOptionIds: ['opt-b'],
      history: [
        { attemptKey: 'k-1', context: 'practice', selectedOptionIds: ['opt-a'], timestamp: t0 - 1000 },
        { attemptKey: 'k-2', context: 'practice', selectedOptionIds: ['opt-b'], timestamp: t0 },
      ],
      reviewStatus: 'unresolved',
      personalNote: 'check formula',
      updatedAt: t0,
    });
    await database.flashcardProgress.put({
      id: 'it3190:it3190-fc-01',
      subjectId: 'it3190',
      flashcardId: 'it3190-fc-01',
      chapterId: 'it3190-ch-01',
      reviewCount: 1,
      againCount: 0,
      streak: 1,
      easeFactor: 2.5,
      intervalDays: 1,
      lastRating: 'good',
      lastReviewedAt: t0,
      nextDueAt: t0 + 86_400_000,
      updatedAt: t0,
    });
    await updateAppSettings(
      { examDates: { it3190: '2026-07-01', it3180: null, it3120: null }, theme: 'light' },
      database,
    );

    // Clear outbox to assert subsequent no-op writes emit strictly 0 entries
    await database._syncOutbox.clear();

    const t1 = t0 + 15_000;
    await database.bookmarks.put({ ...bm, updatedAt: t1 });
    await database.questionDrafts.put(makeDraft('it3190-q-01', ['opt-a'], 'scratch', t1));
    await database.roadmapPlans.put({
      id: 'it3190',
      subjectId: 'it3190',
      startDate: '2026-06-01',
      targetExamDate: '2026-07-01',
      dailyMinutes: 60,
      completedTaskIds: ['t-a', 't-b'], // same set, reversed order
      updatedAt: t1,
    });
    await database.readingProgress.put({
      id: 'it3190:it3190-mat-001',
      subjectId: 'it3190',
      materialId: 'it3190-mat-001',
      isCustomPdf: false,
      lastPage: 5,
      totalPages: 40,
      zoomPercent: 165, // local-only field
      pageBookmarks: [{ page: 5, label: 'p5', createdAt: t0 }],
      updatedAt: t1,
    });
    // ScrollPosition-only update and rapid same-session (<5m) view timestamp tick
    await database.lessonProgress.put({
      id: 'it3190:it3190-les-01',
      subjectId: 'it3190',
      lessonId: 'it3190-les-01',
      openedAt: t0,
      lastViewedAt: t0,
      scrollPosition: 840,
      updatedAt: t1,
    });
    await database.lessonProgress.put({
      id: 'it3190:it3190-les-01',
      subjectId: 'it3190',
      lessonId: 'it3190-les-01',
      openedAt: t0,
      lastViewedAt: t0 + 60_000,
      scrollPosition: 1200,
      updatedAt: t0 + 60_000,
    });
    await database.questionProgress.put(makeProgress('it3190-q-01', 1, t0));
    await database.mistakes.put({
      id: 'it3190:it3190-q-01',
      subjectId: 'it3190',
      questionId: 'it3190-q-01',
      chapterId: 'it3190-ch-01',
      topicId: 'it3190-tp-01',
      wrongCount: 2,
      lastWrongAt: t0,
      lastSelectedOptionIds: ['opt-b'],
      // Opposite order of the same two entries
      history: [
        { attemptKey: 'k-2', context: 'practice', selectedOptionIds: ['opt-b'], timestamp: t0 },
        { attemptKey: 'k-1', context: 'practice', selectedOptionIds: ['opt-a'], timestamp: t0 - 1000 },
      ],
      reviewStatus: 'unresolved',
      personalNote: 'check formula',
      updatedAt: t1,
    });
    await database.flashcardProgress.put({
      id: 'it3190:it3190-fc-01',
      subjectId: 'it3190',
      flashcardId: 'it3190-fc-01',
      chapterId: 'it3190-ch-01',
      reviewCount: 1,
      againCount: 0,
      streak: 1,
      easeFactor: 2.5,
      intervalDays: 1,
      lastRating: 'good',
      lastReviewedAt: t0,
      nextDueAt: t0 + 86_400_000,
      updatedAt: t1,
    });
    await updateAppSettings({ theme: 'dark', fontSize: 'lg', compactMode: true }, database);

    expect(await database._syncOutbox.count()).toBe(0);

    // Genuine edits and Bookmark Undo (after delete, with STALE updatedAt) MUST still enqueue
    await database.bookmarks.delete(bm.id);
    const deleteEntry = (await database._syncOutbox.get(`bookmark:${bm.id}`))!;
    expect(deleteEntry.op).toBe('delete');

    await database.bookmarks.put({ ...bm }); // stale updatedAt === t0
    const undoEntry = (await database._syncOutbox.get(`bookmark:${bm.id}`))!;
    expect(undoEntry.op).toBe('upsert');
    expect(compareHlc(undoEntry.hlc, deleteEntry.hlc)).toBe(1);

    await database.lessonProgress.put({
      id: 'it3190:it3190-les-01',
      subjectId: 'it3190',
      lessonId: 'it3190-les-01',
      openedAt: t0,
      lastViewedAt: t0 + 20_000,
      completedAt: t0 + 20_000,
      updatedAt: t0 + 20_000,
    });
    expect(await database._syncOutbox.get('lesson_progress:it3190:it3190-les-01')).toBeDefined();
  });

  it('coalesces a rapid burst of 20 consecutive MCQ writes into a single batched POST /api/sync/push after debounce', async () => {
    const client = await createAuthenticatedClient('dev-quota-burst-01');
    const engine = new CloudSyncEngine({
      userId: client.userId,
      database: client.database,
      deviceId: client.deviceId,
      fetchImpl: client.fetchImpl,
      debounceMs: 5_000,
    });
    engines.push(engine);
    engine.start();
    await engine.syncNow({ reason: 'login' });
    await flushAsyncWork();
    client.resetCounts();

    // 20 rapid distinct MCQ progress writes + 5 repeated draft edits on q-01
    for (let i = 1; i <= 20; i += 1) {
      const qid = `it3190-q-${String(i).padStart(2, '0')}`;
      await client.database.questionProgress.put(makeProgress(qid, 1, Date.now()));
      vi.advanceTimersByTime(150);
    }
    for (let k = 1; k <= 5; k += 1) {
      await client.database.questionDrafts.put(
        makeDraft('it3190-q-01', ['opt-a'], `draft revision ${k}`, Date.now()),
      );
    }
    await flushAsyncWork();

    // Wait just shy of debounce window: 0 pushes sent yet
    vi.advanceTimersByTime(4_500);
    await flushAsyncWork();
    expect(client.getPushCalls()).toBe(0);
    // 20 question_progress + 20 practice_attempt + 1 coalesced question_draft = 41 (<= 50 batch cap)
    expect(await client.database._syncOutbox.count()).toBe(41);

    // Cross debounce threshold: exactly 1 batched POST /api/sync/push flushes all 41 mutations
    await vi.advanceTimersByTimeAsync(1_000);
    await waitForStatus(engine, 'synced');
    expect(client.getPushCalls()).toBe(1);
    expect(await client.database._syncOutbox.count()).toBe(0);
    expect(engine.getSnapshot().status).toBe('synced');
  });

  it('halts premature automatic pushes during D1 daily write quota 503 QUOTA_EXCEEDED backoff, escalates delay with floor >=60s, and honors Retry-After', async () => {
    vi.spyOn(Math, 'random').mockReturnValue(1); // deterministic upper bound of equal jitter
    const client = await createAuthenticatedClient('dev-quota-d1-001');
    const engine = new CloudSyncEngine({
      userId: client.userId,
      database: client.database,
      deviceId: client.deviceId,
      fetchImpl: client.fetchImpl,
      debounceMs: 5_000,
    });
    engines.push(engine);
    engine.start();
    await engine.syncNow({ reason: 'login' });
    await flushAsyncWork();

    // Inject Cloudflare's exact official D1 free-tier daily row write limit message
    d1.setErrorInterceptor((sql) => {
      if (/INSERT INTO sync_records|UPDATE user_sync_state/i.test(sql)) {
        return new Error("Your account has exceeded D1's free tier daily row write limit.");
      }
      return null;
    });

    await client.database.questionProgress.put(makeProgress('it3190-q-01', 1, Date.now()));
    const first = await engine.syncNow({ reason: 'manual' });
    const snap1 = engine.getSnapshot();
    const delay1 = (snap1.nextRetryAt ?? 0) - Date.now();
    expect(first.ok).toBe(false);
    expect(first.status).toBe('quota_limited');
    expect(delay1).toBeGreaterThanOrEqual(60_000);
    expect(snap1.userMessage).toBeTruthy();
    expect(snap1.userMessage).not.toMatch(/503|D1|SQL|QUOTA_EXCEEDED|limit\./i);

    client.resetCounts();

    // Answer 15 more MCQs spaced 2s apart (30s total < 60s backoff floor) + automatic sync triggers
    for (let i = 2; i <= 16; i += 1) {
      const qid = `it3190-q-${String(i).padStart(2, '0')}`;
      await client.database.questionProgress.put(makeProgress(qid, 1, Date.now()));
      vi.advanceTimersByTime(2_000);
      await flushAsyncWork();
    }
    const bgDebounced = await engine.syncNow({ reason: 'debounced_mutation' });
    const bgVisibility = await engine.syncNow({ reason: 'visibility' });
    const bgOnline = await engine.syncNow({ reason: 'online' });
    expect(bgDebounced.status).toBe('quota_limited');
    expect(bgVisibility.status).toBe('quota_limited');
    expect(bgOnline.status).toBe('quota_limited');

    // ZERO premature requests hit the exhausted Worker inside the backoff window
    expect(client.getTotalCalls()).toBe(0);
    expect(engine.getSnapshot().status).toBe('quota_limited');
    // All 16 questions are durably saved locally and queued in outbox (16 progress + 16 attempts)
    expect(await client.database.questionProgress.count()).toBe(16);
    expect(await client.database._syncOutbox.count()).toBe(32);

    // Second failure escalates exponentially (60s -> 120s)
    const second = await engine.syncNow({ reason: 'manual' });
    expect(second.status).toBe('quota_limited');
    const delay2 = (engine.getSnapshot().nextRetryAt ?? 0) - Date.now();
    expect(delay2).toBeGreaterThanOrEqual(120_000);
    expect(delay2).toBeGreaterThan(delay1);

    // Explicit larger Retry-After header (480s) is strictly honored
    client.setOverride(async (url, method, forward) => {
      if (method === 'POST' && url.startsWith('/api/sync/push')) {
        return new Response(
          JSON.stringify({
            error: { code: 'QUOTA_EXCEEDED', message: 'Daily cap reached', retryAfterSeconds: 480 },
          }),
          { status: 503, headers: { 'Content-Type': 'application/json', 'Retry-After': '480' } },
        );
      }
      return forward();
    });
    await engine.syncNow({ reason: 'manual' });
    const delay3 = (engine.getSnapshot().nextRetryAt ?? 0) - Date.now();
    expect(delay3).toBe(480_000);
  });

  it('classifies non-JSON Cloudflare Workers 429 HTML error 1027 as quota_limited and auto-recovers with 0 duplicates', async () => {
    vi.spyOn(Math, 'random').mockReturnValue(0.5);
    const client = await createAuthenticatedClient('dev-quota-1027-1');
    const engine = new CloudSyncEngine({
      userId: client.userId,
      database: client.database,
      deviceId: client.deviceId,
      fetchImpl: client.fetchImpl,
      debounceMs: 5_000,
    });
    engines.push(engine);
    engine.start();
    await engine.syncNow({ reason: 'login' });
    await flushAsyncWork();

    const cf1027Html =
      '<!doctype html><html><head><title>Error 1027</title></head><body>You have exceeded the daily request limit for Workers Free.</body></html>';
    client.setOverride(async (url, method, forward) => {
      if (method === 'POST' && url.startsWith('/api/sync/push')) {
        return new Response(cf1027Html, {
          status: 429,
          headers: { 'Content-Type': 'text/html; charset=utf-8' },
        });
      }
      return forward();
    });

    await client.database.bookmarks.put(makeBookmark('it3190-q-1027', 'survives 1027', Date.now()));
    const failed = await engine.syncNow({ reason: 'manual' });
    expect(failed.ok).toBe(false);
    expect(failed.status).toBe('quota_limited');
    const snap = engine.getSnapshot();
    expect((snap.nextRetryAt ?? 0) - Date.now()).toBeGreaterThanOrEqual(60_000);
    expect(snap.userMessage).not.toMatch(/1027|<html|429|Workers Free/i);
    expect(await client.database._syncOutbox.count()).toBe(1);

    // Clear outage and advance clock to scheduled automatic retry
    client.setOverride(null);
    const waitMs = (snap.nextRetryAt ?? Date.now()) - Date.now() + 50;
    await vi.advanceTimersByTimeAsync(waitMs);
    await waitForStatus(engine, 'synced');

    expect(engine.getSnapshot().status).toBe('synced');
    expect(await client.database._syncOutbox.count()).toBe(0);
    const rows = d1.rawDb
      .prepare('SELECT entity_key FROM sync_records WHERE user_id = ? AND deleted = 0')
      .all(client.userId) as Array<{ entity_key: string }>;
    expect(rows.map((r) => r.entity_key)).toEqual(['it3190:it3190-q-1027']);
  });

  it('preserves 100% of pending _syncOutbox rows across reload during quota exhaustion and flushes cleanly once healthy', async () => {
    const client = await createAuthenticatedClient('dev-quota-reload');
    const engine1 = new CloudSyncEngine({
      userId: client.userId,
      database: client.database,
      deviceId: client.deviceId,
      fetchImpl: client.fetchImpl,
    });
    engines.push(engine1);
    await engine1.syncNow({ reason: 'login' });

    client.setOverride(async (url, method, forward) => {
      if (method === 'POST' && url.startsWith('/api/sync/push')) {
        return new Response('Service Unavailable', { status: 503, headers: { 'Content-Type': 'text/plain' } });
      }
      return forward();
    });

    await client.database.bookmarks.put(makeBookmark('it3190-q-r1', 'reload item 1', Date.now()));
    await client.database.bookmarks.put(makeBookmark('it3190-q-r2', 'reload item 2', Date.now()));
    expect((await engine1.syncNow({ reason: 'manual' })).status).toBe('quota_limited');
    expect(await client.database._syncOutbox.count()).toBe(2);

    // Simulate tab reload
    engine1.stop();
    client.setOverride(null);
    const engine2 = new CloudSyncEngine({
      userId: client.userId,
      database: client.database,
      deviceId: client.deviceId,
      fetchImpl: client.fetchImpl,
    });
    engines.push(engine2);
    const recovered = await engine2.syncNow({ reason: 'login' });
    expect(recovered.ok).toBe(true);
    expect(recovered.status).toBe('synced');
    expect(await client.database._syncOutbox.count()).toBe(0);

    const rows = d1.rawDb
      .prepare('SELECT entity_key FROM sync_records WHERE user_id = ? AND deleted = 0 ORDER BY entity_key')
      .all(client.userId) as Array<{ entity_key: string }>;
    expect(rows.map((r) => r.entity_key)).toEqual(['it3190:it3190-q-r1', 'it3190:it3190-q-r2']);
  });

  it('does not bounce cross-tab sync_completed broadcasts into an infinite sync loop', async () => {
    globalThis.BroadcastChannel = FakeBroadcastChannel as unknown as typeof BroadcastChannel;
    const client = await createAuthenticatedClient('dev-quota-tabs-1');
    let remoteNotified = 0;

    const engine = new CloudSyncEngine({
      userId: client.userId,
      database: client.database,
      deviceId: client.deviceId,
      fetchImpl: client.fetchImpl,
      onRemoteDataApplied: () => {
        remoteNotified += 1;
      },
    });
    engines.push(engine);
    engine.start();
    await flushAsyncWork();
    await engine.syncNow({ reason: 'login' });
    await flushAsyncWork();

    const firstBroadcast = FakeBroadcastChannel.posted.find(
      (m) => m.name === SYNC_BROADCAST_CHANNEL && (m.data as { type?: string }).type === 'sync_completed',
    );
    expect(firstBroadcast).toBeDefined();
    const namespace = (firstBroadcast!.data as { namespace: string }).namespace;

    client.resetCounts();
    const countBefore = FakeBroadcastChannel.posted.length;
    const sibling = new FakeBroadcastChannel(SYNC_BROADCAST_CHANNEL);
    sibling.postMessage({
      type: 'sync_completed',
      namespace,
      lastPullRev: 99,
      senderId: 'sibling-tab-xyz',
      at: Date.now(),
    });
    await vi.advanceTimersByTimeAsync(15_000);
    await flushAsyncWork();
    sibling.close();

    // Only the sibling's single message was posted — 0 bounce broadcasts, 0 extra HTTP calls
    expect(FakeBroadcastChannel.posted.length).toBe(countBefore + 1);
    expect(client.getTotalCalls()).toBe(0);
    expect(remoteNotified).toBe(1);
    expect(clock.now()).toBeGreaterThan(0);
  });
});
