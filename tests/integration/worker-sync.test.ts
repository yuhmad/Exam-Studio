// @vitest-environment node
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  ACCOUNT_DELETE_CONFIRMATION,
  ACCOUNT_EXPORT_FORMAT_ID,
  AccountDeleteResponseSchema,
  AccountExportResponseSchema,
  API_ROUTES,
  ApiErrorResponseSchema,
  AuthSessionResponseSchema,
  formatHlc,
  HealthResponseSchema,
  MAX_CLOCK_DRIFT_FUTURE_MS,
  MAX_REQUEST_BODY_BYTES,
  SYNC_CUSTOM_HEADER,
  SYNC_CUSTOM_HEADER_VALUE,
  SYNC_PROTOCOL_VERSION,
  SyncBootstrapResponseSchema,
  SyncPullResponseSchema,
  SyncPushResponseSchema,
  type HlcTimestamp,
  type SubjectId,
  type SyncServerRecord,
} from '../../shared/sync-contract';
import { sha256Hex } from '../../worker/http';
import { createWorkerHandler } from '../../worker/index';
import type { Env } from '../../worker/types';
import {
  createD1TestHarness,
  createTestClock,
  createTestEnv,
  createTestRsaOidcAdapter,
  findSetCookie,
  performGoogleSignIn,
  SYNTHETIC_ALICE,
  SYNTHETIC_BOB,
  TEST_ORIGIN,
  type D1TestHarness,
  type IdTokenMintOptions,
  type TestClock,
  type TestRsaOidcAdapter,
} from './d1TestHarness';

interface AuthedClient {
  readonly userId: string;
  readonly deviceId: string;
  readonly cookieHeader: string;
  readonly sessionToken: string;
}

let mutationCounter = 0;

function nextIdemKey(prefix = 'idem-key'): string {
  mutationCounter += 1;
  return `${prefix}-${String(mutationCounter).padStart(6, '0')}`;
}

function makeHlc(ms: number, node = 'devalic1'): HlcTimestamp {
  mutationCounter += 1;
  return formatHlc({ ms, counter: mutationCounter % 10_000, node });
}

function makeBookmarkMutation(opts: {
  id: string;
  subjectId?: SubjectId;
  questionId?: string;
  note?: string;
  baseServerRev?: number;
  nowMs: number;
  idempotencyKey?: string;
  node?: string;
}) {
  const subjectId = opts.subjectId ?? 'it3190';
  const questionId = opts.questionId ?? 'it3190-q-syn-001';
  return {
    idempotencyKey: opts.idempotencyKey ?? nextIdemKey('bm-upsert'),
    entityType: 'bookmark' as const,
    entityKey: opts.id,
    subjectId,
    op: 'upsert' as const,
    baseServerRev: opts.baseServerRev ?? 0,
    hlc: makeHlc(opts.nowMs, opts.node),
    schemaVersion: 1,
    payload: {
      id: opts.id,
      subjectId,
      questionId,
      chapterId: `${subjectId}-ch-01`,
      note: opts.note ?? `Note for ${opts.id}`,
      createdAt: opts.nowMs,
      updatedAt: opts.nowMs,
    },
  };
}

function makeDeleteMutation(opts: {
  entityType: 'bookmark' | 'exam_attempt' | 'practice_attempt' | 'question_progress';
  entityKey: string;
  subjectId?: SubjectId;
  baseServerRev: number;
  nowMs: number;
  idempotencyKey?: string;
  node?: string;
}) {
  return {
    idempotencyKey: opts.idempotencyKey ?? nextIdemKey('rec-delete'),
    entityType: opts.entityType,
    entityKey: opts.entityKey,
    subjectId: opts.subjectId ?? 'it3190',
    op: 'delete' as const,
    baseServerRev: opts.baseServerRev,
    hlc: makeHlc(opts.nowMs, opts.node),
    schemaVersion: 1,
    payload: null,
  };
}

function makeClosedExamAttemptMutation(opts: {
  attemptId: string;
  subjectId?: SubjectId;
  title?: string;
  elapsedSeconds?: number;
  baseServerRev?: number;
  nowMs: number;
  idempotencyKey?: string;
}) {
  const subjectId = opts.subjectId ?? 'it3190';
  const questionId = `${subjectId}-q-syn-001`;
  const chapterId = `${subjectId}-ch-01`;
  return {
    idempotencyKey: opts.idempotencyKey ?? nextIdemKey('exam-closed'),
    entityType: 'exam_attempt' as const,
    entityKey: opts.attemptId,
    subjectId,
    op: 'upsert' as const,
    baseServerRev: opts.baseServerRev ?? 0,
    hlc: makeHlc(opts.nowMs),
    schemaVersion: 1,
    payload: {
      attemptId: opts.attemptId,
      subjectId,
      revision: 2,
      mistakesSynced: true,
      mode: 'blueprint' as const,
      examId: null,
      title: opts.title ?? 'Final Mock IT3190',
      accessMode: 'strict_exam' as const,
      status: 'submitted' as const,
      includeProvisional: false,
      durationMinutes: 60,
      startedAt: opts.nowMs - 120_000,
      deadlineAt: opts.nowMs + 3_480_000,
      submittedAt: opts.nowMs,
      questionOrder: [questionId],
      activeQuestionId: questionId,
      flaggedQuestionIds: [],
      answers: { [questionId]: ['opt-a'] },
      snapshot: {
        totalQuestions: 1,
        answeredCount: 1,
        blankCount: 0,
        verifiedTotal: 1,
        verifiedCorrect: 1,
        verifiedIncorrect: 0,
        verifiedBlank: 0,
        officialAccuracyPercent: 100,
        provisionalTotal: 0,
        provisionalMatch: 0,
        provisionalMismatch: 0,
        provisionalBlank: 0,
        provisionalAccuracyPercent: null,
        conflictingCount: 0,
        unverifiedCount: 0,
        elapsedSeconds: opts.elapsedSeconds ?? 120,
        byChapter: {
          [chapterId]: {
            total: 1,
            verifiedTotal: 1,
            verifiedCorrect: 1,
            provisionalTotal: 0,
            provisionalMatch: 0,
            ungradedTotal: 0,
            blank: 0,
          },
        },
        perQuestion: {
          [questionId]: {
            questionId,
            selectedOptionIds: ['opt-a'],
            verificationStatus: 'VERIFIED' as const,
            verdict: 'correct' as const,
            countedInOfficialScore: true,
            countedInProvisionalScore: false,
            answerContractVersion: 1,
          },
        },
      },
      updatedAt: opts.nowMs,
    },
  };
}

function makePracticeAttemptMutation(opts: {
  attemptEventId: string;
  subjectId?: SubjectId;
  selectedOption?: string;
  baseServerRev?: number;
  nowMs: number;
  idempotencyKey?: string;
}) {
  const subjectId = opts.subjectId ?? 'it3180';
  const hlc = makeHlc(opts.nowMs);
  return {
    idempotencyKey: opts.idempotencyKey ?? nextIdemKey('prac-att'),
    entityType: 'practice_attempt' as const,
    entityKey: opts.attemptEventId,
    subjectId,
    op: 'upsert' as const,
    baseServerRev: opts.baseServerRev ?? 0,
    hlc,
    schemaVersion: 1,
    payload: {
      attemptEventId: opts.attemptEventId,
      subjectId,
      questionId: `${subjectId}-q-syn-001`,
      source: 'practice' as const,
      selectedOptionIds: [opts.selectedOption ?? 'opt-a'],
      verdict: 'correct' as const,
      verificationStatus: 'VERIFIED' as const,
      countsAsOfficialCorrect: true,
      countsAsOfficialWrong: false,
      answerContractVersion: 1,
      contentVersion: '1.0.0',
      attemptedAt: opts.nowMs,
      hlc,
    },
  };
}

function makeQuestionProgressMutation(opts: {
  id: string;
  subjectId?: SubjectId;
  attemptCount?: number;
  baseServerRev?: number;
  nowMs: number;
}) {
  const subjectId = opts.subjectId ?? 'it3120';
  const attemptCount = opts.attemptCount ?? 3;
  return {
    idempotencyKey: nextIdemKey('qprog'),
    entityType: 'question_progress' as const,
    entityKey: opts.id,
    subjectId,
    op: 'upsert' as const,
    baseServerRev: opts.baseServerRev ?? 0,
    hlc: makeHlc(opts.nowMs),
    schemaVersion: 1,
    payload: {
      id: opts.id,
      subjectId,
      questionId: `${subjectId}-q-syn-001`,
      attemptCount,
      correctCount: attemptCount,
      wrongCount: 0,
      lastSelectedOptionIds: ['opt-b'],
      lastVerdict: 'correct' as const,
      lastVerificationStatus: 'VERIFIED' as const,
      answerContractVersion: 1,
      contentVersion: '1.0.0',
      firstAttemptAt: opts.nowMs - 10_000,
      lastAttemptAt: opts.nowMs,
      updatedAt: opts.nowMs,
    },
  };
}

function makeLessonProgressMutation(opts: { id: string; subjectId?: SubjectId; nowMs: number }) {
  const subjectId = opts.subjectId ?? 'it3180';
  return {
    idempotencyKey: nextIdemKey('lesson'),
    entityType: 'lesson_progress' as const,
    entityKey: opts.id,
    subjectId,
    op: 'upsert' as const,
    baseServerRev: 0,
    hlc: makeHlc(opts.nowMs),
    schemaVersion: 1,
    payload: {
      id: opts.id,
      subjectId,
      lessonId: `${subjectId}-les-01-intro`,
      openedAt: opts.nowMs - 5_000,
      lastViewedAt: opts.nowMs,
      completedAt: opts.nowMs,
      updatedAt: opts.nowMs,
    },
  };
}

function makeAppSettingsMutation(opts: { nowMs: number; extra?: Record<string, unknown> }) {
  return {
    idempotencyKey: nextIdemKey('settings'),
    entityType: 'app_settings' as const,
    entityKey: 'singleton',
    subjectId: null,
    op: 'upsert' as const,
    baseServerRev: 0,
    hlc: makeHlc(opts.nowMs),
    schemaVersion: 1,
    payload: {
      id: 'singleton',
      examDates: { it3190: '2026-07-01', it3180: null, it3120: null },
      dailyMinutes: { it3190: 90, it3180: 60, it3120: 45 },
      fieldClocks: { examDates: {}, dailyMinutes: {} },
      updatedAt: opts.nowMs,
      ...opts.extra,
    },
  };
}

function makeReadingProgressMutation(opts: {
  id: string;
  isCustomPdf?: boolean;
  extra?: Record<string, unknown>;
  nowMs: number;
}) {
  return {
    idempotencyKey: nextIdemKey('reading'),
    entityType: 'reading_progress' as const,
    entityKey: opts.id,
    subjectId: 'it3190' as const,
    op: 'upsert' as const,
    baseServerRev: 0,
    hlc: makeHlc(opts.nowMs),
    schemaVersion: 1,
    payload: {
      id: opts.id,
      subjectId: 'it3190',
      materialId: 'it3190-mat-001',
      isCustomPdf: opts.isCustomPdf ?? false,
      lastPage: 12,
      pageBookmarks: [],
      updatedAt: opts.nowMs,
      ...opts.extra,
    },
  };
}

describe('Worker Sync, Isolation, Contract & Account Integration', () => {
  let harness: D1TestHarness;
  let clock: TestClock;
  let oidc: TestRsaOidcAdapter;
  let handler: ReturnType<typeof createWorkerHandler>;
  let env: Env;
  let ipCounter = 1;

  const nextIp = (): string => {
    ipCounter += 1;
    return `198.51.100.${(ipCounter % 250) + 1}`;
  };

  const signIn = async (profile: IdTokenMintOptions, deviceId: string): Promise<AuthedClient> => {
    const res = await performGoogleSignIn({
      handler,
      env,
      oidc,
      profile,
      deviceId,
      clientIp: nextIp(),
    });
    expect(res.callbackResponse.status).toBe(302);
    expect(res.callbackLocation).toBe('/?auth=signed_in');
    const sessionRes = await handler.fetch(
      new Request(`${TEST_ORIGIN}${API_ROUTES.AUTH_SESSION}`, {
        headers: { Cookie: res.sessionCookieHeader! },
      }),
      env,
    );
    const parsed = AuthSessionResponseSchema.parse(await sessionRes.json());
    if (!parsed.authenticated) {
      throw new Error('Failed to authenticate synthetic user in test helper');
    }
    return {
      userId: parsed.user.userId,
      deviceId,
      cookieHeader: res.sessionCookieHeader!,
      sessionToken: res.sessionToken!,
    };
  };

  const pushRaw = (client: AuthedClient, body: unknown, extraHeaders?: HeadersInit) => {
    const headers = new Headers({
      'Content-Type': 'application/json',
      Cookie: client.cookieHeader,
      Origin: TEST_ORIGIN,
      [SYNC_CUSTOM_HEADER]: SYNC_CUSTOM_HEADER_VALUE,
    });
    if (extraHeaders) {
      new Headers(extraHeaders).forEach((value, key) => headers.set(key, value));
    }
    return handler.fetch(
      new Request(`${TEST_ORIGIN}${API_ROUTES.SYNC_PUSH}`, {
        method: 'POST',
        headers,
        body: JSON.stringify(body),
      }),
      env,
    );
  };

  const pushMutations = (client: AuthedClient, mutations: unknown[]) =>
    pushRaw(client, {
      protocolVersion: SYNC_PROTOCOL_VERSION,
      deviceId: client.deviceId,
      clientTimeMs: clock.now(),
      mutations,
    });

  const pull = (client: AuthedClient, cursor: number, limit?: number) => {
    const url = new URL(API_ROUTES.SYNC_PULL, TEST_ORIGIN);
    url.searchParams.set('cursor', String(cursor));
    if (limit !== undefined) {
      url.searchParams.set('limit', String(limit));
    }
    return handler.fetch(
      new Request(url, { method: 'GET', headers: { Cookie: client.cookieHeader } }),
      env,
    );
  };

  const bootstrap = (
    client: AuthedClient,
    params: { cursor?: string; snapshotRev?: number; limit?: number; includeTombstones?: boolean } = {},
  ) => {
    const url = new URL(API_ROUTES.SYNC_BOOTSTRAP, TEST_ORIGIN);
    if (params.cursor !== undefined) url.searchParams.set('cursor', params.cursor);
    if (params.snapshotRev !== undefined) url.searchParams.set('snapshotRev', String(params.snapshotRev));
    if (params.limit !== undefined) url.searchParams.set('limit', String(params.limit));
    if (params.includeTombstones) url.searchParams.set('includeTombstones', '1');
    return handler.fetch(
      new Request(url, { method: 'GET', headers: { Cookie: client.cookieHeader } }),
      env,
    );
  };

  beforeEach(async () => {
    harness = createD1TestHarness();
    clock = createTestClock('2026-06-01T00:00:00.000Z');
    oidc = await createTestRsaOidcAdapter({ now: clock.now });
    handler = createWorkerHandler({ oidc: oidc.adapter, now: clock.now });
    env = createTestEnv(harness.db);
  });

  afterEach(() => {
    vi.restoreAllMocks();
    harness.close();
  });

  it('enforces 401 authentication across bootstrap, push, pull, account export, and account delete', async () => {
    const endpoints: Array<{ method: string; path: string; body?: string }> = [
      { method: 'GET', path: API_ROUTES.SYNC_BOOTSTRAP },
      { method: 'POST', path: API_ROUTES.SYNC_PUSH, body: '{}' },
      { method: 'GET', path: `${API_ROUTES.SYNC_PULL}?cursor=0` },
      { method: 'GET', path: API_ROUTES.ACCOUNT_EXPORT },
      { method: 'DELETE', path: API_ROUTES.ACCOUNT, body: '{}' },
    ];

    for (const cookie of [null, '__Host-es_session=unknown-synthetic-token-1234567890']) {
      for (const ep of endpoints) {
        const headers = new Headers({
          Origin: TEST_ORIGIN,
          [SYNC_CUSTOM_HEADER]: SYNC_CUSTOM_HEADER_VALUE,
        });
        if (ep.body) headers.set('Content-Type', 'application/json');
        if (cookie) headers.set('Cookie', cookie);

        const res = await handler.fetch(
          new Request(`${TEST_ORIGIN}${ep.path}`, {
            method: ep.method,
            headers,
            ...(ep.body ? { body: ep.body } : {}),
          }),
          env,
        );
        expect(res.status, `Expected 401 for ${ep.method} ${ep.path}`).toBe(401);
        expect(ApiErrorResponseSchema.parse(await res.json()).error.code).toBe('UNAUTHORIZED');
        if (cookie) {
          expect(findSetCookie(res, '__Host-es_session')).toContain('Max-Age=0');
        }
      }
    }
  });

  it('enforces strict CSRF checks on POST /api/sync/push and DELETE /api/account', async () => {
    const alice = await signIn(SYNTHETIC_ALICE, 'device-alice-01');
    const targets: Array<{ method: string; path: string; body: string }> = [
      { method: 'POST', path: API_ROUTES.SYNC_PUSH, body: '{}' },
      {
        method: 'DELETE',
        path: API_ROUTES.ACCOUNT,
        body: JSON.stringify({ confirmation: ACCOUNT_DELETE_CONFIRMATION }),
      },
    ];

    const badHeaderSets: Array<Record<string, string>> = [
      { Origin: TEST_ORIGIN },
      { Origin: TEST_ORIGIN, [SYNC_CUSTOM_HEADER]: '0' },
      { Origin: 'https://evil.example', [SYNC_CUSTOM_HEADER]: SYNC_CUSTOM_HEADER_VALUE },
      {
        Origin: TEST_ORIGIN,
        'Sec-Fetch-Site': 'cross-site',
        [SYNC_CUSTOM_HEADER]: SYNC_CUSTOM_HEADER_VALUE,
      },
      { [SYNC_CUSTOM_HEADER]: SYNC_CUSTOM_HEADER_VALUE },
    ];

    for (const target of targets) {
      for (const badHeaders of badHeaderSets) {
        const res = await handler.fetch(
          new Request(`${TEST_ORIGIN}${target.path}`, {
            method: target.method,
            headers: {
              'Content-Type': 'application/json',
              Cookie: alice.cookieHeader,
              ...badHeaders,
            },
            body: target.body,
          }),
          env,
        );
        expect(res.status).toBe(403);
        expect(ApiErrorResponseSchema.parse(await res.json()).error.code).toBe('CSRF_INVALID');
      }
    }
  });

  it('strictly isolates Account A and Account B across pull, bootstrap, export, mutation, and userId spoofing', async () => {
    const alice = await signIn(SYNTHETIC_ALICE, 'device-alice-01');
    const bob = await signIn(SYNTHETIC_BOB, 'device-bob-01');
    expect(alice.userId).not.toBe(bob.userId);

    const alicePush = await pushMutations(alice, [
      makeBookmarkMutation({ id: 'bm-shared-id', note: 'Alice private note', nowMs: clock.now() }),
      makeClosedExamAttemptMutation({ attemptId: 'att-shared-id', nowMs: clock.now() }),
      makeQuestionProgressMutation({ id: 'qp-shared-id', attemptCount: 7, nowMs: clock.now() }),
    ]);
    expect(alicePush.status).toBe(200);
    expect(SyncPushResponseSchema.parse(await alicePush.json()).currentRev).toBe(3);

    // Bob sees 0 of Alice's records across pull, bootstrap, and export.
    const bobPull = SyncPullResponseSchema.parse(await (await pull(bob, 0)).json());
    expect(bobPull.records).toEqual([]);
    expect(bobPull.currentRev).toBe(0);

    const bobBoot = SyncBootstrapResponseSchema.parse(
      await (await bootstrap(bob, { includeTombstones: true })).json(),
    );
    expect(bobBoot.records).toEqual([]);
    expect(bobBoot.currentRev).toBe(0);

    const bobExport = AccountExportResponseSchema.parse(
      await (
        await handler.fetch(
          new Request(`${TEST_ORIGIN}${API_ROUTES.ACCOUNT_EXPORT}`, {
            headers: { Cookie: bob.cookieHeader },
          }),
          env,
        )
      ).json(),
    );
    expect(bobExport.records).toEqual([]);
    expect(bobExport.user.userId).toBe(bob.userId);

    // Bob attempts to overwrite and delete Alice's entity keys AND sneak Alice's userId into payload layers.
    const spoofedMutation = {
      ...makeBookmarkMutation({
        id: 'bm-shared-id',
        note: 'Bob attempted hijack',
        baseServerRev: 0,
        nowMs: clock.now(),
        node: 'devbob01',
      }),
      userId: alice.userId,
      payload: {
        ...makeBookmarkMutation({
          id: 'bm-shared-id',
          note: 'Bob attempted hijack',
          nowMs: clock.now(),
        }).payload,
        userId: alice.userId,
      },
    };
    const bobAttackRes = await pushRaw(bob, {
      protocolVersion: SYNC_PROTOCOL_VERSION,
      userId: alice.userId,
      deviceId: bob.deviceId,
      clientTimeMs: clock.now(),
      mutations: [
        spoofedMutation,
        makeDeleteMutation({
          entityType: 'question_progress',
          entityKey: 'qp-shared-id',
          subjectId: 'it3120',
          baseServerRev: 0,
          nowMs: clock.now(),
          node: 'devbob01',
        }),
      ],
    });
    expect([200, 400]).toContain(bobAttackRes.status);

    // Alice's rows remain 100% intact and untouched by Bob.
    const aliceAfter = SyncPullResponseSchema.parse(await (await pull(alice, 0)).json());
    expect(aliceAfter.currentRev).toBe(3);
    expect(aliceAfter.records).toHaveLength(3);
    const aliceBm = aliceAfter.records.find((r) => r.entityKey === 'bm-shared-id');
    expect(aliceBm?.deleted).toBe(false);
    expect(aliceBm?.payload?.note).toBe('Alice private note');
    expect(aliceBm?.updatedByDeviceId).toBe(alice.deviceId);
    const aliceQp = aliceAfter.records.find((r) => r.entityKey === 'qp-shared-id');
    expect(aliceQp?.deleted).toBe(false);
    expect(aliceQp?.payload?.attemptCount).toBe(7);

    // Every sync_record created by Bob's device belongs strictly to bob.userId.
    const owners = harness.rawDb
      .prepare('SELECT DISTINCT user_id FROM sync_records WHERE updated_by_device_id = ?')
      .all(bob.deviceId) as Array<{ user_id: string }>;
    for (const row of owners) {
      expect(row.user_id).toBe(bob.userId);
    }
  });

  it('supports incremental push -> paginated pull (limit=2) from Device A to Device B with monotonic serverRev', async () => {
    const devA = await signIn(SYNTHETIC_ALICE, 'device-alice-laptop');
    const devB = await signIn(SYNTHETIC_ALICE, 'device-alice-phone');

    const mutations = [1, 2, 3, 4, 5].map((n) =>
      makeBookmarkMutation({
        id: `bm-page-0${n}`,
        questionId: `it3190-q-syn-00${n}`,
        nowMs: clock.now(),
        node: 'devlapt1',
      }),
    );
    const pushRes = SyncPushResponseSchema.parse(await (await pushMutations(devA, mutations)).json());
    expect(pushRes.currentRev).toBe(5);
    expect(pushRes.results.map((r) => r.serverRev)).toEqual([1, 2, 3, 4, 5]);

    const page1 = SyncPullResponseSchema.parse(await (await pull(devB, 0, 2)).json());
    expect(page1.records.map((r) => r.serverRev)).toEqual([1, 2]);
    expect(page1.hasMore).toBe(true);
    expect(page1.nextCursor).toBe(2);

    const page2 = SyncPullResponseSchema.parse(await (await pull(devB, page1.nextCursor, 2)).json());
    expect(page2.records.map((r) => r.serverRev)).toEqual([3, 4]);
    expect(page2.hasMore).toBe(true);
    expect(page2.nextCursor).toBe(4);

    const page3 = SyncPullResponseSchema.parse(await (await pull(devB, page2.nextCursor, 2)).json());
    expect(page3.records.map((r) => r.serverRev)).toEqual([5]);
    expect(page3.hasMore).toBe(false);
    expect(page3.nextCursor).toBe(5);

    const page4 = SyncPullResponseSchema.parse(await (await pull(devB, page3.nextCursor, 2)).json());
    expect(page4.records).toEqual([]);
    expect(page4.hasMore).toBe(false);
    expect(page4.nextCursor).toBe(5);
  });

  it('deduplicates retries by idempotencyKey both intra-batch and across repeated requests without advancing currentRev', async () => {
    const alice = await signIn(SYNTHETIC_ALICE, 'device-alice-01');
    const sharedKey = 'idem-duplicate-test-0001';
    const mutation = makeBookmarkMutation({
      id: 'bm-idempotent-01',
      idempotencyKey: sharedKey,
      nowMs: clock.now(),
    });

    const first = SyncPushResponseSchema.parse(
      await (await pushMutations(alice, [mutation, mutation])).json(),
    );
    expect(first.currentRev).toBe(1);
    expect(first.results[0]).toMatchObject({ status: 'applied', serverRev: 1 });
    expect(first.results[1]).toMatchObject({ status: 'duplicate', serverRev: 1 });

    const retry = SyncPushResponseSchema.parse(await (await pushMutations(alice, [mutation])).json());
    expect(retry.currentRev).toBe(1);
    expect(retry.results[0]).toMatchObject({ status: 'duplicate', serverRev: 1 });
  });

  it('returns optimistic concurrency conflict with authoritative serverRecord on stale baseServerRev', async () => {
    const devA = await signIn(SYNTHETIC_ALICE, 'device-alice-01');
    const devB = await signIn(SYNTHETIC_ALICE, 'device-alice-02');

    await pushMutations(devA, [
      makeBookmarkMutation({ id: 'bm-occ-01', note: 'v1', baseServerRev: 0, nowMs: clock.now() }),
    ]);
    await pushMutations(devA, [
      makeBookmarkMutation({ id: 'bm-occ-01', note: 'v2-authoritative', baseServerRev: 1, nowMs: clock.now() }),
    ]);

    const stale = SyncPushResponseSchema.parse(
      await (
        await pushMutations(devB, [
          makeBookmarkMutation({
            id: 'bm-occ-01',
            note: 'v2-stale',
            baseServerRev: 1,
            nowMs: clock.now(),
            node: 'devalic2',
          }),
        ])
      ).json(),
    );
    expect(stale.currentRev).toBe(2);
    expect(stale.results[0]?.status).toBe('conflict');
    expect(stale.results[0]?.errorCode).toBe('CONFLICT');
    expect(stale.results[0]?.serverRev).toBe(2);
    expect(stale.results[0]?.serverRecord?.payload?.note).toBe('v2-authoritative');
  });

  it('protects closed exam_attempt snapshots and enforces append-only practice_attempt records', async () => {
    const alice = await signIn(SYNTHETIC_ALICE, 'device-alice-01');

    const initial = SyncPushResponseSchema.parse(
      await (
        await pushMutations(alice, [
          makeClosedExamAttemptMutation({
            attemptId: 'att-frozen-001',
            title: 'Original Submitted Mock',
            elapsedSeconds: 185,
            nowMs: clock.now(),
          }),
          makePracticeAttemptMutation({
            attemptEventId: 'pa-immutable-001',
            selectedOption: 'opt-a',
            nowMs: clock.now(),
          }),
        ])
      ).json(),
    );
    expect(initial.currentRev).toBe(2);
    expect(initial.results.map((r) => r.status)).toEqual(['applied', 'applied']);

    // Overwrite and delete closed exam_attempt -> both rejected as conflict with original frozen record intact.
    const tamperExam = SyncPushResponseSchema.parse(
      await (
        await pushMutations(alice, [
          makeClosedExamAttemptMutation({
            attemptId: 'att-frozen-001',
            title: 'Tampered Mock Title',
            elapsedSeconds: 10,
            baseServerRev: 1,
            nowMs: clock.now(),
          }),
          makeDeleteMutation({
            entityType: 'exam_attempt',
            entityKey: 'att-frozen-001',
            subjectId: 'it3190',
            baseServerRev: 1,
            nowMs: clock.now(),
          }),
        ])
      ).json(),
    );
    expect(tamperExam.currentRev).toBe(2);
    for (const result of tamperExam.results) {
      expect(result.status).toBe('conflict');
      expect(result.errorCode).toBe('CONFLICT');
      expect(result.serverRev).toBe(1);
      expect(result.serverRecord?.payload?.title).toBe('Original Submitted Mock');
      expect((result.serverRecord?.payload?.snapshot as { elapsedSeconds: number }).elapsedSeconds).toBe(185);
    }

    // practice_attempt re-upsert -> duplicate; delete -> conflict.
    const tamperPractice = SyncPushResponseSchema.parse(
      await (
        await pushMutations(alice, [
          makePracticeAttemptMutation({
            attemptEventId: 'pa-immutable-001',
            selectedOption: 'opt-c',
            baseServerRev: 2,
            nowMs: clock.now(),
          }),
          makeDeleteMutation({
            entityType: 'practice_attempt',
            entityKey: 'pa-immutable-001',
            subjectId: 'it3180',
            baseServerRev: 2,
            nowMs: clock.now(),
          }),
        ])
      ).json(),
    );
    expect(tamperPractice.currentRev).toBe(2);
    expect(tamperPractice.results[0]).toMatchObject({ status: 'duplicate', serverRev: 2 });
    expect(tamperPractice.results[1]?.status).toBe('conflict');
    expect(tamperPractice.results[1]?.serverRecord?.payload?.selectedOptionIds).toEqual(['opt-a']);
  });

  it('enforces strict server contracts, batch limit, 512 KiB body limits (incl. spoofed Content-Length), and HLC drift', async () => {
    const alice = await signIn(SYNTHETIC_ALICE, 'device-alice-01');
    const nowMs = clock.now();

    const closedWithoutSnapshot = makeClosedExamAttemptMutation({
      attemptId: 'att-no-snapshot',
      nowMs,
    });
    const { snapshot: _omittedSnapshot, ...payloadWithoutSnapshot } = closedWithoutSnapshot.payload;
    void _omittedSnapshot;

    const invalidCases: Array<{ label: string; mutations: unknown[] }> = [
      {
        label: 'app_settings with theme & fontSize',
        mutations: [makeAppSettingsMutation({ nowMs, extra: { theme: 'dark', fontSize: 'lg' } })],
      },
      {
        label: 'reading_progress with isCustomPdf: true',
        mutations: [makeReadingProgressMutation({ id: 'rp-custom-01', isCustomPdf: true, nowMs })],
      },
      {
        label: 'reading_progress with zoomPercent',
        mutations: [makeReadingProgressMutation({ id: 'rp-zoom-01', extra: { zoomPercent: 125 }, nowMs })],
      },
      {
        label: 'unknown entity type customPdfs',
        mutations: [
          {
            idempotencyKey: nextIdemKey('custom-pdf'),
            entityType: 'customPdfs',
            entityKey: 'pdf-001',
            subjectId: 'it3190',
            op: 'upsert',
            baseServerRev: 0,
            hlc: makeHlc(nowMs),
            schemaVersion: 1,
            payload: { id: 'pdf-001', subjectId: 'it3190' },
          },
        ],
      },
      {
        label: 'closed exam_attempt missing snapshot',
        mutations: [{ ...closedWithoutSnapshot, payload: payloadWithoutSnapshot }],
      },
      {
        label: 'batch exceeding 50 mutations',
        mutations: Array.from({ length: 51 }, (_, idx) =>
          makeBookmarkMutation({ id: `bm-over-${idx}`, nowMs }),
        ),
      },
    ];

    for (const tc of invalidCases) {
      const res = await pushMutations(alice, tc.mutations);
      expect(res.status, `Expected 400 for ${tc.label}`).toBe(400);
      expect(ApiErrorResponseSchema.parse(await res.json()).error.code).toBe('INVALID_REQUEST');
    }

    // Body > 512 KiB rejected with 413 PAYLOAD_TOO_LARGE.
    const oversizedBytes = new Uint8Array(MAX_REQUEST_BODY_BYTES + 128).fill(0x20);
    const oversizedRes = await handler.fetch(
      new Request(`${TEST_ORIGIN}${API_ROUTES.SYNC_PUSH}`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Content-Length': String(oversizedBytes.byteLength),
          Cookie: alice.cookieHeader,
          Origin: TEST_ORIGIN,
          [SYNC_CUSTOM_HEADER]: SYNC_CUSTOM_HEADER_VALUE,
        },
        body: oversizedBytes,
      }),
      env,
    );
    expect(oversizedRes.status).toBe(413);
    expect(ApiErrorResponseSchema.parse(await oversizedRes.json()).error.code).toBe(
      'PAYLOAD_TOO_LARGE',
    );

    // Spoofed small Content-Length with chunked ReadableStream > 512 KiB rejected with 413.
    const chunkSize = 64 * 1024;
    const totalChunks = 9; // 576 KiB > 512 KiB
    let emitted = 0;
    const stream = new ReadableStream<Uint8Array>({
      pull(controller) {
        if (emitted >= totalChunks) {
          controller.close();
          return;
        }
        const chunk = new Uint8Array(chunkSize).fill(0x61);
        emitted += 1;
        controller.enqueue(chunk);
      },
    });
    const spoofedInit: RequestInit & { duplex: 'half' } = {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Content-Length': '64',
        Cookie: alice.cookieHeader,
        Origin: TEST_ORIGIN,
        [SYNC_CUSTOM_HEADER]: SYNC_CUSTOM_HEADER_VALUE,
      },
      body: stream,
      duplex: 'half',
    };
    const spoofedRes = await handler.fetch(
      new Request(`${TEST_ORIGIN}${API_ROUTES.SYNC_PUSH}`, spoofedInit),
      env,
    );
    expect(spoofedRes.status).toBe(413);
    expect(ApiErrorResponseSchema.parse(await spoofedRes.json()).error.code).toBe(
      'PAYLOAD_TOO_LARGE',
    );

    // Future HLC drift > 5 minutes rejected without advancing currentRev.
    const futureMutation = {
      ...makeBookmarkMutation({ id: 'bm-future-hlc', nowMs }),
      hlc: makeHlc(nowMs + MAX_CLOCK_DRIFT_FUTURE_MS + 1_000),
    };
    const driftRes = SyncPushResponseSchema.parse(
      await (await pushMutations(alice, [futureMutation])).json(),
    );
    expect(driftRes.currentRev).toBe(0);
    expect(driftRes.results[0]).toMatchObject({
      status: 'rejected',
      errorCode: 'INVALID_REQUEST',
    });
  });

  it('propagates bookmark delete tombstones via incremental pull with no resurrection', async () => {
    const devA = await signIn(SYNTHETIC_ALICE, 'device-alice-01');
    const devB = await signIn(SYNTHETIC_ALICE, 'device-alice-02');

    await pushMutations(devA, [makeBookmarkMutation({ id: 'bm-tomb-01', nowMs: clock.now() })]);
    const firstPull = SyncPullResponseSchema.parse(await (await pull(devB, 0)).json());
    expect(firstPull.records).toHaveLength(1);
    expect(firstPull.records[0]?.deleted).toBe(false);

    const delRes = SyncPushResponseSchema.parse(
      await (
        await pushMutations(devA, [
          makeDeleteMutation({
            entityType: 'bookmark',
            entityKey: 'bm-tomb-01',
            baseServerRev: 1,
            nowMs: clock.now(),
          }),
        ])
      ).json(),
    );
    expect(delRes.results[0]).toMatchObject({ status: 'applied', serverRev: 2 });

    const secondPull = SyncPullResponseSchema.parse(
      await (await pull(devB, firstPull.nextCursor)).json(),
    );
    expect(secondPull.records).toHaveLength(1);
    expect(secondPull.records[0]).toMatchObject({
      entityType: 'bookmark',
      entityKey: 'bm-tomb-01',
      deleted: true,
      payload: null,
      serverRev: 2,
    });

    const activeBoot = SyncBootstrapResponseSchema.parse(await (await bootstrap(devB)).json());
    expect(activeBoot.records).toEqual([]);

    const withTombBoot = SyncBootstrapResponseSchema.parse(
      await (await bootstrap(devB, { includeTombstones: true })).json(),
    );
    expect(withTombBoot.records).toHaveLength(1);
    expect(withTombBoot.records[0]?.deleted).toBe(true);
    expect(withTombBoot.records[0]?.payload).toBeNull();
  });

  it('compacts tombstones older than 180 days, raises minValidRev, returns 410 CURSOR_EXPIRED, and recovers via bootstrap', async () => {
    const aliceInitial = await signIn(SYNTHETIC_ALICE, 'device-alice-01');
    const bobInitial = await signIn(SYNTHETIC_BOB, 'device-bob-01');

    await pushMutations(aliceInitial, [
      makeBookmarkMutation({ id: 'bm-expired-tomb', nowMs: clock.now() }),
    ]);
    await pushMutations(aliceInitial, [
      makeDeleteMutation({
        entityType: 'bookmark',
        entityKey: 'bm-expired-tomb',
        baseServerRev: 1,
        nowMs: clock.now(),
      }),
      makeBookmarkMutation({ id: 'bm-active-survivor', nowMs: clock.now() }),
    ]);

    await pushMutations(bobInitial, [
      makeBookmarkMutation({ id: 'bm-bob-old', nowMs: clock.now(), node: 'devbob01' }),
    ]);
    await pushMutations(bobInitial, [
      makeDeleteMutation({
        entityType: 'bookmark',
        entityKey: 'bm-bob-old',
        baseServerRev: 1,
        nowMs: clock.now(),
        node: 'devbob01',
      }),
    ]);

    // Advance 181 days past 180-day retention window and re-authenticate (14-day session TTL elapsed).
    clock.advanceDays(181);
    const aliceFresh = await signIn(SYNTHETIC_ALICE, 'device-alice-02');
    const bobFresh = await signIn(SYNTHETIC_BOB, 'device-bob-02');

    // Trigger compaction via bootstrap for Alice.
    const compactedBoot = SyncBootstrapResponseSchema.parse(
      await (await bootstrap(aliceFresh, { includeTombstones: true })).json(),
    );
    expect(compactedBoot.minValidRev).toBe(2);
    expect(compactedBoot.records.map((r) => r.entityKey)).toEqual(['bm-active-survivor']);

    // Stale pull with cursor=1 (< minValidRev=2) receives 410 CURSOR_EXPIRED.
    const expiredPull = await pull(aliceFresh, 1);
    expect(expiredPull.status).toBe(410);
    const errBody = ApiErrorResponseSchema.parse(await expiredPull.json());
    expect(errBody.error.code).toBe('CURSOR_EXPIRED');
    expect(errBody.error.minValidRev).toBe(2);

    // Trigger compaction via push for Bob as well.
    const bobPush = SyncPushResponseSchema.parse(
      await (
        await pushMutations(bobFresh, [
          makeBookmarkMutation({ id: 'bm-bob-new', nowMs: clock.now(), node: 'devbob02' }),
        ])
      ).json(),
    );
    expect(bobPush.minValidRev).toBe(2);
    const bobExpiredPull = await pull(bobFresh, 1);
    expect(bobExpiredPull.status).toBe(410);
    expect(ApiErrorResponseSchema.parse(await bobExpiredPull.json()).error.minValidRev).toBe(2);

    const remainingTombs = harness.rawDb
      .prepare('SELECT COUNT(*) AS cnt FROM sync_records WHERE deleted = 1')
      .get() as { cnt: number };
    expect(remainingTombs.cnt).toBe(0);
  });

  it('paginates bootstrap pinned at snapshotRev across entity types despite concurrent new writes', async () => {
    const devA = await signIn(SYNTHETIC_ALICE, 'device-alice-01');
    const devB = await signIn(SYNTHETIC_ALICE, 'device-alice-02');
    const nowMs = clock.now();

    const seed = await pushMutations(devA, [
      makeAppSettingsMutation({ nowMs }),
      makeBookmarkMutation({ id: 'bm-01', nowMs }),
      makeBookmarkMutation({ id: 'bm-02', nowMs }),
      makeBookmarkMutation({ id: 'bm-03', nowMs }),
      makeLessonProgressMutation({ id: 'les-01', nowMs }),
      makeLessonProgressMutation({ id: 'les-02', nowMs }),
      makeQuestionProgressMutation({ id: 'qp-01', nowMs }),
    ]);
    expect(seed.status).toBe(200);
    expect(SyncPushResponseSchema.parse(await seed.json()).currentRev).toBe(7);

    const p1 = SyncBootstrapResponseSchema.parse(await (await bootstrap(devA, { limit: 3 })).json());
    expect(p1.snapshotRev).toBe(7);
    expect(p1.currentRev).toBe(7);
    expect(p1.totalActiveRecords).toBe(7);
    expect(p1.hasMore).toBe(true);
    expect(p1.nextCursor).not.toBeNull();
    expect(p1.records).toHaveLength(3);

    // Concurrent new write lands at serverRev 8 (> snapshotRev 7).
    const concurrent = SyncPushResponseSchema.parse(
      await (
        await pushMutations(devB, [
          makeBookmarkMutation({ id: 'bm-99-concurrent', nowMs, node: 'devalic2' }),
        ])
      ).json(),
    );
    expect(concurrent.currentRev).toBe(8);

    const collected: SyncServerRecord[] = [...p1.records];
    const p2 = SyncBootstrapResponseSchema.parse(
      await (await bootstrap(devA, { limit: 3, snapshotRev: p1.snapshotRev, cursor: p1.nextCursor! })).json(),
    );
    expect(p2.snapshotRev).toBe(7);
    expect(p2.currentRev).toBe(8);
    expect(p2.hasMore).toBe(true);
    expect(p2.records).toHaveLength(3);
    collected.push(...p2.records);

    const p3 = SyncBootstrapResponseSchema.parse(
      await (await bootstrap(devA, { limit: 3, snapshotRev: p1.snapshotRev, cursor: p2.nextCursor! })).json(),
    );
    expect(p3.snapshotRev).toBe(7);
    expect(p3.currentRev).toBe(8);
    expect(p3.hasMore).toBe(false);
    expect(p3.nextCursor).toBeNull();
    expect(p3.records).toHaveLength(1);
    collected.push(...p3.records);

    expect(collected.map((r) => `${r.entityType}:${r.entityKey}`)).toEqual([
      'app_settings:singleton',
      'bookmark:bm-01',
      'bookmark:bm-02',
      'bookmark:bm-03',
      'lesson_progress:les-01',
      'lesson_progress:les-02',
      'question_progress:qp-01',
    ]);

    const delta = SyncPullResponseSchema.parse(await (await pull(devA, p1.snapshotRev)).json());
    expect(delta.records.map((r) => r.entityKey)).toEqual(['bm-99-concurrent']);
  });

  it('exports account data conforming to schema without leaking provider_sub or token_hash', async () => {
    const dev1 = await signIn(SYNTHETIC_ALICE, 'device-alice-01');
    const dev2 = await signIn(SYNTHETIC_ALICE, 'device-alice-02');
    const tokenHash1 = await sha256Hex(dev1.sessionToken);
    const tokenHash2 = await sha256Hex(dev2.sessionToken);

    await pushMutations(dev1, [
      makeBookmarkMutation({ id: 'bm-exp-01', nowMs: clock.now() }),
      makeBookmarkMutation({ id: 'bm-exp-del', nowMs: clock.now() }),
    ]);
    await pushMutations(dev2, [
      makeLessonProgressMutation({ id: 'les-exp-01', nowMs: clock.now() }),
      makeDeleteMutation({
        entityType: 'bookmark',
        entityKey: 'bm-exp-del',
        baseServerRev: 2,
        nowMs: clock.now(),
        node: 'devalic2',
      }),
    ]);

    const res = await handler.fetch(
      new Request(`${TEST_ORIGIN}${API_ROUTES.ACCOUNT_EXPORT}`, {
        method: 'GET',
        headers: { Cookie: dev1.cookieHeader },
      }),
      env,
    );
    expect(res.status).toBe(200);
    expect(res.headers.get('Content-Disposition')).toMatch(
      /^attachment; filename="exam-studio-cloud-export-\d{4}-\d{2}-\d{2}\.json"$/,
    );
    expect(res.headers.get('Cache-Control')).toContain('no-store');

    const rawText = await res.text();
    expect(rawText).not.toContain('provider_sub');
    expect(rawText).not.toContain('token_hash');
    expect(rawText).not.toContain(SYNTHETIC_ALICE.sub);
    expect(rawText).not.toContain(dev1.sessionToken);
    expect(rawText).not.toContain(dev2.sessionToken);
    expect(rawText).not.toContain(tokenHash1);
    expect(rawText).not.toContain(tokenHash2);

    const parsed = AccountExportResponseSchema.parse(JSON.parse(rawText));
    expect(parsed.format).toBe(ACCOUNT_EXPORT_FORMAT_ID);
    expect(parsed.currentRev).toBe(4);
    expect(parsed.tombstoneCount).toBe(1);
    expect(parsed.devices.map((d) => d.deviceId).sort()).toEqual([
      'device-alice-01',
      'device-alice-02',
    ]);
    expect(parsed.records.map((r) => r.entityKey)).toEqual(['bm-exp-01', 'les-exp-01']);
  });

  it('requires exact confirmation for DELETE /api/account, wipes only User A rows, clears cookie, and revokes Device 2', async () => {
    const alice1 = await signIn(SYNTHETIC_ALICE, 'device-alice-01');
    const alice2 = await signIn(SYNTHETIC_ALICE, 'device-alice-02');
    const bob = await signIn(SYNTHETIC_BOB, 'device-bob-01');

    await pushMutations(alice1, [
      makeBookmarkMutation({ id: 'bm-alice-active', nowMs: clock.now() }),
      makeBookmarkMutation({ id: 'bm-alice-del', nowMs: clock.now() }),
    ]);
    await pushMutations(alice2, [
      makeDeleteMutation({
        entityType: 'bookmark',
        entityKey: 'bm-alice-del',
        baseServerRev: 2,
        nowMs: clock.now(),
        node: 'devalic2',
      }),
    ]);
    await pushMutations(bob, [
      makeBookmarkMutation({ id: 'bm-bob-safe', nowMs: clock.now(), node: 'devbob01' }),
    ]);

    const wrongConfirm = await handler.fetch(
      new Request(`${TEST_ORIGIN}${API_ROUTES.ACCOUNT}`, {
        method: 'DELETE',
        headers: {
          'Content-Type': 'application/json',
          Cookie: alice1.cookieHeader,
          Origin: TEST_ORIGIN,
          [SYNC_CUSTOM_HEADER]: SYNC_CUSTOM_HEADER_VALUE,
        },
        body: JSON.stringify({ confirmation: 'WRONG_PHRASE' }),
      }),
      env,
    );
    expect(wrongConfirm.status).toBe(400);
    expect(ApiErrorResponseSchema.parse(await wrongConfirm.json()).error.code).toBe(
      'INVALID_REQUEST',
    );

    const deleteRes = await handler.fetch(
      new Request(`${TEST_ORIGIN}${API_ROUTES.ACCOUNT}`, {
        method: 'DELETE',
        headers: {
          'Content-Type': 'application/json',
          Cookie: alice1.cookieHeader,
          Origin: TEST_ORIGIN,
          [SYNC_CUSTOM_HEADER]: SYNC_CUSTOM_HEADER_VALUE,
        },
        body: JSON.stringify({ confirmation: ACCOUNT_DELETE_CONFIRMATION }),
      }),
      env,
    );
    expect(deleteRes.status).toBe(200);
    expect(findSetCookie(deleteRes, '__Host-es_session')).toContain('Max-Age=0');
    const body = AccountDeleteResponseSchema.parse(await deleteRes.json());
    expect(body.deleted).toBe(true);
    expect(body.deletedRecords).toBe(1);
    expect(body.revokedSessions).toBe(2);

    const countFor = (table: string, col: string, userId: string): number =>
      (
        harness.rawDb
          .prepare(`SELECT COUNT(*) AS cnt FROM ${table} WHERE ${col} = ?`)
          .get(userId) as { cnt: number }
      ).cnt;

    for (const [table, col] of [
      ['users', 'id'],
      ['sessions', 'user_id'],
      ['user_devices', 'user_id'],
      ['user_sync_state', 'user_id'],
      ['sync_records', 'user_id'],
      ['sync_idempotency', 'user_id'],
    ] as const) {
      expect(countFor(table, col, alice1.userId), `Alice leaked row in ${table}`).toBe(0);
      expect(countFor(table, col, bob.userId), `Bob lost row in ${table}`).toBeGreaterThanOrEqual(1);
    }

    const aliceDev2Pull = await pull(alice2, 0);
    expect(aliceDev2Pull.status).toBe(401);
    expect(ApiErrorResponseSchema.parse(await aliceDev2Pull.json()).error.code).toBe(
      'UNAUTHORIZED',
    );

    const bobPull = SyncPullResponseSchema.parse(await (await pull(bob, 0)).json());
    expect(bobPull.records.map((r) => r.entityKey)).toEqual(['bm-bob-safe']);
  });

  it('rate-limits ACCOUNT_EXPORT with 429 RATE_LIMITED and Retry-After on the 6th request within 1 hour', async () => {
    const alice = await signIn(SYNTHETIC_ALICE, 'device-alice-01');

    for (let i = 1; i <= 5; i += 1) {
      const okRes = await handler.fetch(
        new Request(`${TEST_ORIGIN}${API_ROUTES.ACCOUNT_EXPORT}`, {
          headers: { Cookie: alice.cookieHeader },
        }),
        env,
      );
      expect(okRes.status, `Export attempt ${i} should succeed`).toBe(200);
    }

    const limitedRes = await handler.fetch(
      new Request(`${TEST_ORIGIN}${API_ROUTES.ACCOUNT_EXPORT}`, {
        headers: { Cookie: alice.cookieHeader },
      }),
      env,
    );
    expect(limitedRes.status).toBe(429);
    const retryAfterHeader = Number(limitedRes.headers.get('Retry-After'));
    expect(Number.isInteger(retryAfterHeader) && retryAfterHeader > 0).toBe(true);
    const errBody = ApiErrorResponseSchema.parse(await limitedRes.json());
    expect(errBody.error.code).toBe('RATE_LIMITED');
    expect(errBody.error.retryAfterSeconds).toBe(retryAfterHeader);
  });

  it('maps simulated D1 quota exceeded errors to 503 QUOTA_EXCEEDED without leaking raw SQL', async () => {
    vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    const alice = await signIn(SYNTHETIC_ALICE, 'device-alice-01');

    harness.setErrorInterceptor((sql) => {
      if (sql.includes('FROM sync_records')) {
        return new Error(
          'D1_ERROR: storage quota exceeded executing SELECT payload_json FROM sync_records WHERE user_id = "secret-sql-marker"',
        );
      }
      return null;
    });

    const res = await pull(alice, 0);
    expect(res.status).toBe(503);
    expect(res.headers.get('Retry-After')).toBe('60');

    const rawBody = await res.text();
    expect(rawBody).not.toContain('D1_ERROR');
    expect(rawBody).not.toContain('SELECT');
    expect(rawBody).not.toContain('sync_records');
    expect(rawBody).not.toContain('payload_json');
    expect(rawBody).not.toContain('secret-sql-marker');

    const parsed = ApiErrorResponseSchema.parse(JSON.parse(rawBody));
    expect(parsed.error.code).toBe('QUOTA_EXCEEDED');
    harness.setErrorInterceptor(null);
  });

  it('serves GET and HEAD /api/health with database status and zero PII', async () => {
    await signIn(SYNTHETIC_ALICE, 'device-alice-01');

    const res = await handler.fetch(
      new Request(`${TEST_ORIGIN}${API_ROUTES.HEALTH}`, { method: 'GET' }),
      env,
    );
    expect(res.status).toBe(200);
    const rawText = await res.text();
    expect(rawText).not.toContain(SYNTHETIC_ALICE.email);
    expect(rawText).not.toContain(SYNTHETIC_ALICE.sub);

    const parsed = HealthResponseSchema.parse(JSON.parse(rawText));
    expect(parsed).toMatchObject({
      status: 'ok',
      dbConnected: true,
      appEnv: 'preview',
      protocolVersion: SYNC_PROTOCOL_VERSION,
      authConfigured: true,
    });

    const headRes = await handler.fetch(
      new Request(`${TEST_ORIGIN}${API_ROUTES.HEALTH}`, { method: 'HEAD' }),
      env,
    );
    expect(headRes.status).toBe(200);
    expect(await headRes.text()).toBe('');
  });
});
