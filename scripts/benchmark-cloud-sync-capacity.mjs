#!/usr/bin/env node
/**
 * Exam Studio v1.2.0 — Local Cloudflare D1 Free Tier Capacity Benchmark
 *
 * Uses Wrangler's real local workerd/D1 binding via `getPlatformProxy` backed by a
 * disposable SQLite persistence directory (`.wrangler/bench-d1`, cleaned up on exit).
 * Never sends traffic to production or remote Preview Cloudflare D1 resources.
 *
 * Captures exact D1 `meta.rows_read`, `meta.rows_written` (including SQLite secondary
 * index writes), `meta.size_after`, `meta.changes`, `meta.duration`, subrequest counts,
 * statement counts inside `db.batch()`, HTTP request/response UTF-8 byte sizes, wall
 * latency, approximate Worker JS compute latency, `EXPLAIN QUERY PLAN` output, and
 * isolated per-entity B-tree storage footprint.
 *
 * Usage:
 *   node scripts/benchmark-cloud-sync-capacity.mjs [--json] [--keep-db]
 */

import { rmSync, mkdirSync, readFileSync, existsSync } from 'node:fs';
import { performance } from 'node:perf_hooks';
import { DatabaseSync } from 'node:sqlite';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createLocalJWKSet, exportJWK, generateKeyPair, SignJWT } from 'jose';
import { createServer } from 'vite';
import { getPlatformProxy } from 'wrangler';

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(SCRIPT_DIR, '..');
const BENCH_PERSIST_DIR = path.join(REPO_ROOT, '.wrangler', 'bench-d1');
const MIGRATION_FILE = path.join(REPO_ROOT, 'migrations', '0001_init.sql');
const WRANGLER_PREVIEW_CONFIG = path.join(REPO_ROOT, 'wrangler.preview.jsonc');

const BENCH_ORIGIN = 'https://bench.exam-studio.example';
const BENCH_GOOGLE_CLIENT_ID = '9876543210-benchsynthetic.apps.googleusercontent.com';
const BENCH_GOOGLE_CLIENT_SECRET = 'bench-synthetic-oauth-secret-value-001';
const BASE_TIME_MS = Date.UTC(2026, 11, 9, 8, 0, 17); // non-multiple of 50 ms
const SUBJECTS = ['it3190', 'it3180', 'it3120'];
const encoder = new TextEncoder();

const args = new Set(process.argv.slice(2));
const outputJson = args.has('--json');
const keepDb = args.has('--keep-db');

// ---------------------------------------------------------------------------
// SQL Statement Classification & Transparent D1 Instrumentation Proxy
// ---------------------------------------------------------------------------

function classifySql(rawSql) {
  const sql = rawSql.replace(/\s+/g, ' ').trim();
  const upper = sql.toUpperCase();
  if (upper.startsWith('SELECT 1')) return 'health:select_1';
  if (upper.includes('FROM SESSIONS') && upper.includes('JOIN USERS')) return 'auth:session_lookup';
  if (upper.startsWith('INSERT INTO OAUTH_STATES')) return 'auth:oauth_state_insert';
  if (upper.startsWith('DELETE FROM OAUTH_STATES')) return 'auth:oauth_state_delete';
  if (upper.startsWith('INSERT INTO USERS')) return 'auth:user_upsert';
  if (upper.startsWith('INSERT INTO SESSIONS')) return 'auth:session_insert';
  if (upper.startsWith('UPDATE SESSIONS')) return 'auth:session_update';
  if (upper.startsWith('DELETE FROM SESSIONS')) return 'auth:session_delete';
  if (upper.startsWith('INSERT INTO RATE_LIMITS')) return 'rate_limit:upsert_fallback';
  if (upper.startsWith('UPDATE RATE_LIMITS')) return 'rate_limit:update_hot';
  if (upper.startsWith('DELETE FROM RATE_LIMITS')) return 'rate_limit:prune';
  if (upper.startsWith('INSERT OR IGNORE INTO USER_SYNC_STATE')) return 'sync_state:insert_ignore';
  if (upper.startsWith('SELECT') && upper.includes('FROM USER_SYNC_STATE')) return 'sync_state:select';
  if (upper.startsWith('UPDATE USER_SYNC_STATE') && upper.includes('LAST_COMPACTED_AT_MS')) {
    return 'maintenance:sync_state_touch';
  }
  if (upper.startsWith('UPDATE USER_SYNC_STATE')) return 'sync_state:reserve_or_comp';
  if (upper.startsWith('SELECT MAX(SERVER_REV)')) return 'maintenance:max_tombstone_rev';
  if (upper.startsWith('SELECT') && upper.includes('FROM SYNC_IDEMPOTENCY')) {
    return 'idempotency:lookup';
  }
  if (upper.startsWith('INSERT OR IGNORE INTO SYNC_IDEMPOTENCY')) return 'idempotency:insert';
  if (upper.startsWith('DELETE FROM SYNC_IDEMPOTENCY')) return 'maintenance:idempotency_prune';
  if (upper.startsWith('SELECT') && upper.includes('FROM SYNC_RECORDS')) {
    if (upper.includes('ORDER BY ENTITY_TYPE')) return 'sync_records:bootstrap_page';
    if (upper.includes('ORDER BY SERVER_REV')) return 'sync_records:pull_page';
    return 'sync_records:batch_lookup';
  }
  if (upper.startsWith('INSERT INTO SYNC_RECORDS')) return 'sync_records:upsert';
  if (upper.startsWith('DELETE FROM SYNC_RECORDS')) return 'maintenance:tombstone_delete';
  if (upper.startsWith('INSERT INTO USER_DEVICES')) return 'user_devices:upsert';
  return `other:${sql.slice(0, 40)}`;
}

function createEmptyBucket() {
  return {
    calls: 0,
    rowsRead: 0,
    rowsWritten: 0,
    changes: 0,
    durationMs: 0,
  };
}

function createMetricsCollector() {
  let activeRequestSubrequests = 0;
  let state = null;

  function reset(initialSizeAfter = 0) {
    activeRequestSubrequests = 0;
    state = {
      httpRequests: 0,
      d1Subrequests: 0,
      maxSubrequestsPerRequest: 0,
      batchCalls: 0,
      batchStatements: 0,
      maxBatchStatements: 0,
      rowsRead: 0,
      rowsWritten: 0,
      changes: 0,
      d1DurationMs: 0,
      sizeStart: initialSizeAfter,
      sizeEnd: initialSizeAfter,
      requestBytes: 0,
      responseBytes: 0,
      wallMs: 0,
      batchSizes: [],
      byOp: new Map(),
    };
  }

  function recordMeta(tag, meta) {
    if (!state || !meta) return;
    const rowsRead = Number(meta.rows_read ?? 0);
    const rowsWritten = Number(meta.rows_written ?? 0);
    const changes = Number(meta.changes ?? 0);
    const durationMs = Number(meta.duration ?? 0);
    const sizeAfter = Number(meta.size_after ?? 0);

    state.rowsRead += rowsRead;
    state.rowsWritten += rowsWritten;
    state.changes += changes;
    state.d1DurationMs += durationMs;
    if (sizeAfter > 0) {
      if (state.sizeStart === 0) state.sizeStart = sizeAfter;
      state.sizeEnd = sizeAfter;
    }

    let bucket = state.byOp.get(tag);
    if (!bucket) {
      bucket = createEmptyBucket();
      state.byOp.set(tag, bucket);
    }
    bucket.calls += 1;
    bucket.rowsRead += rowsRead;
    bucket.rowsWritten += rowsWritten;
    bucket.changes += changes;
    bucket.durationMs += durationMs;
  }

  function beginRequest(reqBytes, mutationBatchSize = null) {
    activeRequestSubrequests = 0;
    if (!state) return;
    state.httpRequests += 1;
    state.requestBytes += reqBytes;
    if (mutationBatchSize !== null) {
      state.batchSizes.push(mutationBatchSize);
    }
  }

  function endRequest(resBytes, wallMs) {
    if (!state) return;
    state.responseBytes += resBytes;
    state.wallMs += wallMs;
    if (activeRequestSubrequests > state.maxSubrequestsPerRequest) {
      state.maxSubrequestsPerRequest = activeRequestSubrequests;
    }
  }

  function countSubrequest(isBatch = false, stmtCount = 1) {
    activeRequestSubrequests += 1;
    if (!state) return;
    state.d1Subrequests += 1;
    if (isBatch) {
      state.batchCalls += 1;
      state.batchStatements += stmtCount;
      if (stmtCount > state.maxBatchStatements) {
        state.maxBatchStatements = stmtCount;
      }
    }
  }

  function snapshot() {
    const byOp = {};
    for (const [k, v] of [...state.byOp.entries()].sort((a, b) => a[0].localeCompare(b[0]))) {
      byOp[k] = {
        ...v,
        durationMs: round2(v.durationMs),
      };
    }
    const computeMs = Math.max(0, state.wallMs - state.d1DurationMs);
    return {
      httpRequests: state.httpRequests,
      d1Subrequests: state.d1Subrequests,
      maxSubrequestsPerRequest: state.maxSubrequestsPerRequest,
      batchCalls: state.batchCalls,
      batchStatements: state.batchStatements,
      maxBatchStatements: state.maxBatchStatements,
      rowsRead: state.rowsRead,
      rowsWritten: state.rowsWritten,
      changes: state.changes,
      d1DurationMs: round2(state.d1DurationMs),
      wallMs: round2(state.wallMs),
      computeMs: round2(computeMs),
      sizeStart: state.sizeStart,
      sizeEnd: state.sizeEnd,
      sizeDeltaBytes: state.sizeEnd - state.sizeStart,
      requestBytes: state.requestBytes,
      responseBytes: state.responseBytes,
      batchSizes: state.batchSizes,
      byOp,
    };
  }

  reset(0);
  return { reset, recordMeta, beginRequest, endRequest, countSubrequest, snapshot };
}

function wrapD1(rawDb, collector) {
  const unwrapMap = new WeakMap();

  function wrapStmt(realStmt, tag) {
    const wrapped = {
      bind(...values) {
        const bound = realStmt.bind(...values);
        return wrapStmt(bound, tag);
      },
      async first(colName) {
        collector.countSubrequest(false, 1);
        const res = await realStmt.all();
        collector.recordMeta(tag, res.meta);
        const rows = res.results ?? [];
        if (rows.length === 0) return null;
        if (colName !== undefined) {
          return rows[0][colName] ?? null;
        }
        return rows[0];
      },
      async run() {
        collector.countSubrequest(false, 1);
        const res = await realStmt.run();
        collector.recordMeta(tag, res.meta);
        return res;
      },
      async all() {
        collector.countSubrequest(false, 1);
        const res = await realStmt.all();
        collector.recordMeta(tag, res.meta);
        return res;
      },
      async raw(options) {
        collector.countSubrequest(false, 1);
        return options ? realStmt.raw(options) : realStmt.raw();
      },
    };
    unwrapMap.set(wrapped, { realStmt, tag });
    return wrapped;
  }

  return {
    prepare(query) {
      const tag = classifySql(query);
      return wrapStmt(rawDb.prepare(query), tag);
    },
    async batch(statements) {
      const items = statements.map((stmt) => {
        const entry = unwrapMap.get(stmt);
        if (!entry) throw new Error('Unexpected unwrapped D1PreparedStatement in batch()');
        return entry;
      });
      collector.countSubrequest(true, items.length);
      const results = await rawDb.batch(items.map((item) => item.realStmt));
      for (let i = 0; i < results.length; i += 1) {
        collector.recordMeta(items[i].tag, results[i]?.meta);
      }
      return results;
    },
    async exec(query) {
      collector.countSubrequest(false, 1);
      return rawDb.exec(query);
    },
    dump() {
      return rawDb.dump();
    },
    withSession(constraint) {
      return rawDb.withSession ? wrapD1(rawDb.withSession(constraint), collector) : rawDb;
    },
  };
}

function round2(n) {
  return Math.round(n * 100) / 100;
}

function splitSqlStatements(sql) {
  const withoutComments = sql
    .split('\n')
    .filter((line) => !line.trim().startsWith('--'))
    .join('\n');
  return withoutComments
    .split(';')
    .map((s) => s.trim())
    .filter((s) => s.length > 0);
}

async function getDbSizeBytes(rawDb) {
  const res = await rawDb.prepare('SELECT 1 AS ok').all();
  return Number(res.meta?.size_after ?? 0);
}

function getSqliteUsedBytes(sqliteDb) {
  const pc = Number(sqliteDb.prepare('PRAGMA page_count').get()?.page_count ?? 0);
  const fc = Number(sqliteDb.prepare('PRAGMA freelist_count').get()?.freelist_count ?? 0);
  const ps = Number(sqliteDb.prepare('PRAGMA page_size').get()?.page_size ?? 4096);
  return (pc - fc) * ps;
}

// ---------------------------------------------------------------------------
// Synthetic OIDC Adapter & Realistic Entity Payload Builders
// ---------------------------------------------------------------------------

async function createBenchOidcAdapter(verifyGoogleIdTokenWithKeySet) {
  const { publicKey, privateKey } = await generateKeyPair('RS256');
  const publicJwk = await exportJWK(publicKey);
  publicJwk.kid = 'bench-kid-1';
  publicJwk.use = 'sig';
  publicJwk.alg = 'RS256';
  const jwks = createLocalJWKSet({ keys: [publicJwk] });

  let currentIdentity = {
    sub: 'sub-bench-001',
    email: 'bench.student@example.com',
    name: 'Bench Student',
    picture: 'https://lh3.googleusercontent.com/a/bench-synthetic-001',
  };

  return {
    setIdentity(id) {
      currentIdentity = id;
    },
    adapter: {
      buildAuthorizationUrl({ clientId, redirectUri, state, nonce, codeChallenge }) {
        const u = new URL('https://accounts.google.com/o/oauth2/v2/auth');
        u.searchParams.set('client_id', clientId);
        u.searchParams.set('redirect_uri', redirectUri);
        u.searchParams.set('response_type', 'code');
        u.searchParams.set('scope', 'openid email profile');
        u.searchParams.set('state', state);
        u.searchParams.set('nonce', nonce);
        u.searchParams.set('code_challenge', codeChallenge);
        u.searchParams.set('code_challenge_method', 'S256');
        return u.toString();
      },
      async exchangeAndVerifyCode(input) {
        const nowSec = Math.floor(Date.now() / 1000);
        const idToken = await new SignJWT({
          sub: currentIdentity.sub,
          email: currentIdentity.email,
          email_verified: true,
          name: currentIdentity.name,
          picture: currentIdentity.picture,
          nonce: input.expectedNonce,
        })
          .setProtectedHeader({ alg: 'RS256', kid: 'bench-kid-1' })
          .setIssuer('https://accounts.google.com')
          .setAudience(input.clientId)
          .setIssuedAt(nowSec)
          .setExpirationTime(nowSec + 600)
          .sign(privateKey);

        return verifyGoogleIdTokenWithKeySet(idToken, jwks, {
          clientId: input.clientId,
          expectedNonce: input.expectedNonce,
        });
      },
    },
  };
}

function createPayloadFactory(formatHlc) {
  let seq = 0;
  function nextIdem(prefix) {
    seq += 1;
    return `${prefix}-${String(seq).padStart(7, '0')}`;
  }
  function nextHlc(ms, node = 'devbenc1') {
    seq += 1;
    return formatHlc({ ms, counter: seq % 10000, node });
  }
  function subjectOf(i) {
    return SUBJECTS[i % SUBJECTS.length];
  }
  function qidOf(subjectId, i) {
    return `${subjectId}-q-bch-${String(i).padStart(4, '0')}`;
  }

  function questionProgress(i, nowMs, baseServerRev = 0, attemptCount = 1, isWrong = false, attemptEventId = null, node = 'devbenc1') {
    const subjectId = subjectOf(i);
    const questionId = qidOf(subjectId, i);
    const entityKey = `${subjectId}:${questionId}`;
    const paId = attemptEventId ?? `pa-${subjectId}-${String(i).padStart(4, '0')}-${String(attemptCount).padStart(2, '0')}`;
    return {
      idempotencyKey: nextIdem('qp'),
      entityType: 'question_progress',
      entityKey,
      subjectId,
      op: 'upsert',
      baseServerRev,
      hlc: nextHlc(nowMs, node),
      schemaVersion: 1,
      payload: {
        id: entityKey,
        subjectId,
        questionId,
        attemptCount,
        correctCount: isWrong ? Math.max(0, attemptCount - 1) : attemptCount,
        wrongCount: isWrong ? 1 : 0,
        lastSelectedOptionIds: [isWrong ? 'opt-b' : 'opt-a'],
        lastVerdict: isWrong ? 'incorrect' : 'correct',
        lastVerificationStatus: 'VERIFIED',
        answerContractVersion: 1,
        contentVersion: '1.1.0',
        firstAttemptAt: nowMs - 60_000,
        lastAttemptAt: nowMs,
        updatedAt: nowMs,
        recentAttemptIds: [paId],
      },
    };
  }

  function practiceAttempt(i, nowMs, isWrong = false, source = 'practice', attemptEventId = null, node = 'devbenc1') {
    const subjectId = subjectOf(i);
    const questionId = qidOf(subjectId, i);
    const hlc = nextHlc(nowMs, node);
    const id = attemptEventId ?? `pa-${subjectId}-${String(++seq).padStart(7, '0')}`;
    return {
      idempotencyKey: nextIdem('pa'),
      entityType: 'practice_attempt',
      entityKey: id,
      subjectId,
      op: 'upsert',
      baseServerRev: 0,
      hlc,
      schemaVersion: 1,
      payload: {
        attemptEventId: id,
        subjectId,
        questionId,
        source,
        selectedOptionIds: [isWrong ? 'opt-b' : 'opt-a'],
        verdict: isWrong ? 'incorrect' : 'correct',
        verificationStatus: 'VERIFIED',
        countsAsOfficialCorrect: !isWrong,
        countsAsOfficialWrong: isWrong,
        answerContractVersion: 1,
        contentVersion: '1.1.0',
        attemptedAt: nowMs,
        hlc,
      },
    };
  }

  function questionDraft(i, nowMs, isWrong = false, baseServerRev = 0, node = 'devbenc1') {
    const subjectId = subjectOf(i);
    const questionId = qidOf(subjectId, i);
    const entityKey = `${subjectId}:${questionId}`;
    return {
      idempotencyKey: nextIdem('qd'),
      entityType: 'question_draft',
      entityKey,
      subjectId,
      op: 'upsert',
      baseServerRev,
      hlc: nextHlc(nowMs, node),
      schemaVersion: 1,
      payload: {
        id: entityKey,
        subjectId,
        questionId,
        selectedOptionIds: [isWrong ? 'opt-b' : 'opt-a'],
        scratchpad: 'Loại phương án C do sai điều kiện hội tụ; kiểm tra lại slide chương 2.',
        revealedHintLevel: isWrong ? 1 : 0,
        collapsedHintLevels: [],
        lastVerdict: isWrong ? 'incorrect' : 'correct',
        answerContractVersion: 1,
        contentVersion: '1.1.0',
        updatedAt: nowMs,
      },
    };
  }

  function mistake(i, nowMs, baseServerRev = 0, context = 'practice', node = 'devbenc1') {
    const subjectId = subjectOf(i);
    const questionId = qidOf(subjectId, i);
    const chapterId = `${subjectId}-ch-0${(i % 5) + 1}`;
    const entityKey = `${subjectId}:${questionId}`;
    const hlc = nextHlc(nowMs, node);
    return {
      idempotencyKey: nextIdem('mk'),
      entityType: 'mistake',
      entityKey,
      subjectId,
      op: 'upsert',
      baseServerRev,
      hlc,
      schemaVersion: 1,
      payload: {
        id: entityKey,
        subjectId,
        questionId,
        chapterId,
        topicId: `${subjectId}-tp-core-0${(i % 4) + 1}`,
        wrongCount: 1,
        lastWrongAt: nowMs,
        lastSelectedOptionIds: ['opt-b'],
        history: [
          {
            attemptKey: `${context}:${subjectId}:${questionId}:${nowMs}`,
            context,
            selectedOptionIds: ['opt-b'],
            timestamp: nowMs,
          },
        ],
        reviewStatus: 'unresolved',
        personalNote: 'Nhầm công thức tính độ đo; cần ôn kỹ trước ngày thi.',
        updatedAt: nowMs,
        statusHlc: hlc,
      },
    };
  }

  function examAttemptInProgress(attemptId, subjectId, totalQuestions, answeredCount, revision, nowMs, baseServerRev = 0, node = 'devbenc1') {
    const questionOrder = [];
    const answers = {};
    for (let q = 1; q <= totalQuestions; q += 1) {
      const qid = `${subjectId}-q-mck-${String(q).padStart(4, '0')}`;
      questionOrder.push(qid);
      if (q <= answeredCount) {
        answers[qid] = [q % 4 === 0 ? 'opt-b' : 'opt-a'];
      }
    }
    return {
      idempotencyKey: nextIdem('ex-wip'),
      entityType: 'exam_attempt',
      entityKey: attemptId,
      subjectId,
      op: 'upsert',
      baseServerRev,
      hlc: nextHlc(nowMs, node),
      schemaVersion: 1,
      payload: {
        attemptId,
        subjectId,
        revision,
        mistakesSynced: false,
        mode: 'blueprint',
        examId: null,
        title: `Đề thi thử cuối kỳ ${subjectId.toUpperCase()} (${totalQuestions} câu)`,
        accessMode: 'strict_exam',
        status: 'in_progress',
        includeProvisional: false,
        durationMinutes: totalQuestions >= 50 ? 60 : 30,
        startedAt: nowMs - revision * 300_000,
        deadlineAt: nowMs + (60 - revision * 5) * 60_000,
        questionOrder,
        activeQuestionId: questionOrder[Math.max(0, answeredCount - 1)],
        flaggedQuestionIds: questionOrder.filter((_, idx) => idx % 10 === 0),
        answers,
        updatedAt: nowMs,
      },
    };
  }

  function examAttemptSubmitted(attemptId, subjectId, totalQuestions, revision, nowMs, baseServerRev = 0, node = 'devbenc1') {
    const questionOrder = [];
    const answers = {};
    const perQuestion = {};
    const byChapter = {};
    let correct = 0;
    let wrong = 0;

    for (let q = 1; q <= totalQuestions; q += 1) {
      const qid = `${subjectId}-q-mck-${String(q).padStart(4, '0')}`;
      const chId = `${subjectId}-ch-0${((q - 1) % 5) + 1}`;
      const isWrong = q % 4 === 0;
      if (isWrong) wrong += 1;
      else correct += 1;
      questionOrder.push(qid);
      answers[qid] = [isWrong ? 'opt-b' : 'opt-a'];
      perQuestion[qid] = {
        questionId: qid,
        selectedOptionIds: [isWrong ? 'opt-b' : 'opt-a'],
        verificationStatus: 'VERIFIED',
        verdict: isWrong ? 'incorrect' : 'correct',
        countedInOfficialScore: true,
        countedInProvisionalScore: false,
        answerContractVersion: 1,
      };
      if (!byChapter[chId]) {
        byChapter[chId] = {
          total: 0,
          verifiedTotal: 0,
          verifiedCorrect: 0,
          provisionalTotal: 0,
          provisionalMatch: 0,
          ungradedTotal: 0,
          blank: 0,
        };
      }
      byChapter[chId].total += 1;
      byChapter[chId].verifiedTotal += 1;
      if (!isWrong) byChapter[chId].verifiedCorrect += 1;
    }

    return {
      idempotencyKey: nextIdem('ex-sub'),
      entityType: 'exam_attempt',
      entityKey: attemptId,
      subjectId,
      op: 'upsert',
      baseServerRev,
      hlc: nextHlc(nowMs, node),
      schemaVersion: 1,
      payload: {
        attemptId,
        subjectId,
        revision,
        mistakesSynced: true,
        mode: 'blueprint',
        examId: null,
        title: `Đề thi thử cuối kỳ ${subjectId.toUpperCase()} (${totalQuestions} câu)`,
        accessMode: 'strict_exam',
        status: 'submitted',
        includeProvisional: false,
        durationMinutes: totalQuestions >= 50 ? 60 : 30,
        startedAt: nowMs - 2_400_000,
        deadlineAt: nowMs + 1_200_000,
        submittedAt: nowMs,
        questionOrder,
        activeQuestionId: questionOrder[totalQuestions - 1],
        flaggedQuestionIds: questionOrder.filter((_, idx) => idx % 10 === 0),
        answers,
        snapshot: {
          totalQuestions,
          answeredCount: totalQuestions,
          blankCount: 0,
          verifiedTotal: totalQuestions,
          verifiedCorrect: correct,
          verifiedIncorrect: wrong,
          verifiedBlank: 0,
          officialAccuracyPercent: Math.round((correct / totalQuestions) * 1000) / 10,
          provisionalTotal: 0,
          provisionalMatch: 0,
          provisionalMismatch: 0,
          provisionalBlank: 0,
          provisionalAccuracyPercent: null,
          conflictingCount: 0,
          unverifiedCount: 0,
          elapsedSeconds: 2400,
          byChapter,
          perQuestion,
        },
        updatedAt: nowMs,
      },
    };
  }

  function flashcardProgress(i, nowMs, baseServerRev = 0, node = 'devbenc1') {
    const subjectId = subjectOf(i);
    const fcId = `${subjectId}-fc-0${(i % 5) + 1}-${String(i).padStart(3, '0')}`;
    const entityKey = `${subjectId}:${fcId}`;
    const ratings = ['good', 'hard', 'good'];
    const reviewLog = ratings.map((rating, idx) => ({
      reviewId: `rv-${subjectId}-${String(i).padStart(3, '0')}-${idx + 1}`,
      rating,
      reviewedAt: nowMs - (2 - idx) * 86_400_000,
      hlc: nextHlc(nowMs - (2 - idx) * 86_400_000, node),
    }));
    return {
      idempotencyKey: nextIdem('fc'),
      entityType: 'flashcard_progress',
      entityKey,
      subjectId,
      op: 'upsert',
      baseServerRev,
      hlc: nextHlc(nowMs, node),
      schemaVersion: 1,
      payload: {
        id: entityKey,
        subjectId,
        flashcardId: fcId,
        chapterId: `${subjectId}-ch-0${(i % 5) + 1}`,
        reviewCount: 3,
        againCount: 0,
        streak: 3,
        easeFactor: 2.5,
        intervalDays: 6,
        lastRating: 'good',
        lastReviewedAt: nowMs,
        nextDueAt: nowMs + 6 * 86_400_000,
        updatedAt: nowMs,
        reviewLog,
      },
    };
  }

  function bookmarkUpsert(i, nowMs, baseServerRev = 0, node = 'devbenc1') {
    const subjectId = subjectOf(i);
    const questionId = qidOf(subjectId, i);
    const entityKey = `${subjectId}:${questionId}`;
    return {
      idempotencyKey: nextIdem('bm'),
      entityType: 'bookmark',
      entityKey,
      subjectId,
      op: 'upsert',
      baseServerRev,
      hlc: nextHlc(nowMs, node),
      schemaVersion: 1,
      payload: {
        id: entityKey,
        subjectId,
        questionId,
        chapterId: `${subjectId}-ch-0${(i % 5) + 1}`,
        note: `Xem lại ý nghĩa định lý câu ${i} trước buổi ôn tập cuối kỳ.`,
        createdAt: nowMs,
        updatedAt: nowMs,
      },
    };
  }

  function bookmarkDelete(i, nowMs, baseServerRev, node = 'devbenc1') {
    const subjectId = subjectOf(i);
    const questionId = qidOf(subjectId, i);
    return {
      idempotencyKey: nextIdem('bm-del'),
      entityType: 'bookmark',
      entityKey: `${subjectId}:${questionId}`,
      subjectId,
      op: 'delete',
      baseServerRev,
      hlc: nextHlc(nowMs, node),
      schemaVersion: 1,
      payload: null,
    };
  }

  function lessonProgress(i, nowMs, baseServerRev = 0, node = 'devbenc1') {
    const subjectId = subjectOf(i);
    const lessonId = `${subjectId}-les-${String(i).padStart(3, '0')}-core-topic`;
    const entityKey = `${subjectId}:${lessonId}`;
    const hlc = nextHlc(nowMs, node);
    return {
      idempotencyKey: nextIdem('les'),
      entityType: 'lesson_progress',
      entityKey,
      subjectId,
      op: 'upsert',
      baseServerRev,
      hlc,
      schemaVersion: 1,
      payload: {
        id: entityKey,
        subjectId,
        lessonId,
        openedAt: nowMs - 900_000,
        lastViewedAt: nowMs,
        completedAt: nowMs,
        scrollPosition: 1840,
        updatedAt: nowMs,
        completionStateHlc: hlc,
      },
    };
  }

  return {
    questionProgress,
    practiceAttempt,
    questionDraft,
    mistake,
    examAttemptInProgress,
    examAttemptSubmitted,
    flashcardProgress,
    bookmarkUpsert,
    bookmarkDelete,
    lessonProgress,
  };
}

function chunk(arr, size) {
  const out = [];
  for (let i = 0; i < arr.length; i += size) {
    out.push(arr.slice(i, i + size));
  }
  return out;
}

// ---------------------------------------------------------------------------
// Benchmark Runner Helpers
// ---------------------------------------------------------------------------

function extractCookieValue(setCookies, name) {
  for (const header of setCookies) {
    const first = header.split(';')[0] ?? '';
    const eq = first.indexOf('=');
    if (eq > 0 && first.slice(0, eq).trim() === name) {
      return first.slice(eq + 1).trim();
    }
  }
  return null;
}

async function callHandler(handler, env, collector, request, reqBytes = 0, mutationBatchSize = null) {
  collector.beginRequest(reqBytes, mutationBatchSize);
  const t0 = performance.now();
  const res = await handler.fetch(request, env);
  const text = await res.text();
  const wallMs = performance.now() - t0;
  const resBytes = encoder.encode(text).byteLength;
  collector.endRequest(resBytes, wallMs);
  return { res, text };
}

async function signInUser({ handler, env, collector, oidcCtrl, sub, email, deviceId, ip = '203.0.113.10', API_ROUTES }) {
  oidcCtrl.setIdentity({
    sub,
    email,
    name: `Student ${sub}`,
    picture: `https://lh3.googleusercontent.com/a/${sub}`,
  });

  const startUrl = `${BENCH_ORIGIN}${API_ROUTES.AUTH_GOOGLE_START}?returnTo=/&deviceId=${encodeURIComponent(deviceId)}`;
  const startReq = new Request(startUrl, {
    method: 'GET',
    headers: { 'CF-Connecting-IP': ip },
  });
  const startRes = await callHandler(handler, env, collector, startReq, 0);
  if (startRes.res.status !== 302) {
    throw new Error(`OAuth start failed (${startRes.res.status}): ${startRes.text}`);
  }
  const location = new URL(startRes.res.headers.get('location'));
  const state = location.searchParams.get('state');
  const startCookies = startRes.res.headers.getSetCookie();
  const bindToken = extractCookieValue(startCookies, '__Host-es_oauth_bind');
  if (!state || !bindToken) {
    throw new Error('Missing OAuth state or bind cookie');
  }

  const cbUrl = `${BENCH_ORIGIN}${API_ROUTES.AUTH_GOOGLE_CALLBACK}?code=bench-auth-code&state=${encodeURIComponent(state)}&iss=${encodeURIComponent('https://accounts.google.com')}`;
  const cbReq = new Request(cbUrl, {
    method: 'GET',
    headers: {
      'CF-Connecting-IP': ip,
      Cookie: `__Host-es_oauth_bind=${bindToken}`,
    },
  });
  const cbRes = await callHandler(handler, env, collector, cbReq, 0);
  if (cbRes.res.status !== 302) {
    throw new Error(`OAuth callback failed (${cbRes.res.status}): ${cbRes.text}`);
  }
  const sessionToken = extractCookieValue(cbRes.res.headers.getSetCookie(), '__Host-es_session');
  if (!sessionToken) {
    throw new Error(`Missing session cookie on redirect: ${cbRes.res.headers.get('location')}`);
  }
  return { cookie: `__Host-es_session=${sessionToken}`, deviceId };
}

async function apiGet(handler, env, collector, client, pathAndQuery) {
  const req = new Request(`${BENCH_ORIGIN}${pathAndQuery}`, {
    method: 'GET',
    headers: { Cookie: client.cookie },
  });
  const { res, text } = await callHandler(handler, env, collector, req, 0);
  if (res.status !== 200) {
    throw new Error(`GET ${pathAndQuery} failed (${res.status}): ${text}`);
  }
  return JSON.parse(text);
}

async function apiPush(handler, env, collector, client, mutations, nowMs, { API_ROUTES, SYNC_CUSTOM_HEADER, SYNC_CUSTOM_HEADER_VALUE }) {
  const body = JSON.stringify({
    protocolVersion: 1,
    deviceId: client.deviceId,
    clientTimeMs: nowMs,
    mutations,
  });
  const reqBytes = encoder.encode(body).byteLength;
  const req = new Request(`${BENCH_ORIGIN}${API_ROUTES.SYNC_PUSH}`, {
    method: 'POST',
    headers: {
      Origin: BENCH_ORIGIN,
      'Sec-Fetch-Site': 'same-origin',
      'Content-Type': 'application/json',
      [SYNC_CUSTOM_HEADER]: SYNC_CUSTOM_HEADER_VALUE,
      Cookie: client.cookie,
    },
    body,
  });
  const { res, text } = await callHandler(handler, env, collector, req, reqBytes, mutations.length);
  if (res.status !== 200) {
    throw new Error(`POST /api/sync/push failed (${res.status}): ${text}`);
  }
  const parsed = JSON.parse(text);
  const bad = parsed.results.filter((r) => r.status !== 'applied');
  if (bad.length > 0) {
    throw new Error(`Unexpected non-applied mutation result: ${JSON.stringify(bad[0])}`);
  }
  return parsed;
}

async function runExplainQueryPlans(rawDb) {
  const queries = [
    {
      name: 'sessions JOIN users (auth lookup)',
      sql: `SELECT s.token_hash, s.user_id, u.email FROM sessions s INNER JOIN users u ON u.id = s.user_id WHERE s.token_hash = ?`,
      binds: ['dummy-hash'],
    },
    {
      name: 'sync_records pull (cursor + limit)',
      sql: `SELECT entity_type, entity_key, server_rev FROM sync_records WHERE user_id = ? AND server_rev > ? ORDER BY server_rev ASC LIMIT ?`,
      binds: ['dummy-user', 0, 101],
    },
    {
      name: 'sync_records bootstrap (page 1 active)',
      sql: `SELECT entity_type, entity_key, server_rev FROM sync_records WHERE user_id = ? AND +server_rev <= ? AND deleted = 0 ORDER BY entity_type ASC, entity_key ASC LIMIT ?`,
      binds: ['dummy-user', 100, 101],
    },
    {
      name: 'sync_records bootstrap (keyset page 2+ active)',
      sql: `SELECT entity_type, entity_key, server_rev FROM sync_records WHERE user_id = ? AND +server_rev <= ? AND deleted = 0 AND (entity_type, entity_key) > (?, ?) ORDER BY entity_type ASC, entity_key ASC LIMIT ?`,
      binds: ['dummy-user', 100, 'bookmark', 'it3190:q1', 101],
    },
    {
      name: 'sync_idempotency lookup (IN 5 keys)',
      sql: `SELECT idempotency_key, server_rev FROM sync_idempotency WHERE user_id = ? AND idempotency_key IN (?, ?, ?, ?, ?)`,
      binds: ['dummy-user', 'k1', 'k2', 'k3', 'k4', 'k5'],
    },
    {
      name: 'sync_records point lookup (PK inside db.batch)',
      sql: `SELECT entity_type, entity_key, server_rev FROM sync_records WHERE user_id = ? AND entity_type = ? AND entity_key = ?`,
      binds: ['dummy-user', 'bookmark', 'k1'],
    },
    {
      name: 'sync_records tombstone compaction max rev',
      sql: `SELECT MAX(server_rev) AS max_rev FROM sync_records WHERE user_id = ? AND deleted = 1 AND deleted_at_ms IS NOT NULL AND deleted_at_ms < ?`,
      binds: ['dummy-user', 1000],
    },
    {
      name: 'rate_limits hot-path UPDATE RETURNING',
      sql: `UPDATE rate_limits SET count = count + 1 WHERE bucket_key = ? AND window_start_ms + ? > ? AND count <= ? RETURNING window_start_ms, count`,
      binds: ['u:dummy:push', 60_000, 1000, 60],
    },
    {
      name: 'rate_limits fallback atomic upsert',
      sql: `INSERT INTO rate_limits (bucket_key, window_start_ms, count) VALUES (?, ?, 1) ON CONFLICT(bucket_key) DO UPDATE SET count = rate_limits.count + 1 RETURNING window_start_ms, count`,
      binds: ['u:dummy:push', 1000],
    },
  ];

  const out = [];
  for (const q of queries) {
    const res = await rawDb.prepare(`EXPLAIN QUERY PLAN ${q.sql}`).bind(...q.binds).all();
    const details = (res.results ?? []).map((r) => r.detail);
    const hasTableScan = details.some((d) => /\bSCAN\b/.test(d) && !/\bUSING (?:COVERING )?INDEX\b/.test(d) && !/\bUSING INTEGER PRIMARY KEY\b/.test(d));
    out.push({ name: q.name, details, hasTableScan });
  }
  return out;
}

function measurePerEntityStorage(migrationSql, factory, nowMs, d1ObservedFinalSizeBytes) {
  const N = 200;
  const sqliteDb = new DatabaseSync(':memory:');
  sqliteDb.exec('PRAGMA page_size = 4096;');
  sqliteDb.exec(migrationSql);
  const userId = 'storage-probe-user-0000-0000-000000000001';
  sqliteDb
    .prepare(
      `INSERT INTO users (id, provider, provider_sub, email, email_verified, display_name, avatar_url, created_at_ms, updated_at_ms)
       VALUES (?, 'google', 'sub-storage-probe', 'storage.probe@example.com', 1, 'Storage Probe', NULL, ?, ?)`,
    )
    .run(userId, nowMs, nowMs);

  let rev = 0;
  function sampleEntity(label, count, buildMutation) {
    // Isolate each entity type in a clean SQLite clone initialized with the exact migration
    // so VACUUM reports true steady-state table + PK + secondary index allocation with zero cross-noise.
    const iso = new DatabaseSync(':memory:');
    iso.exec('PRAGMA page_size = 4096;');
    iso.exec(migrationSql);
    iso
      .prepare(
        `INSERT INTO users (id, provider, provider_sub, email, email_verified, display_name, avatar_url, created_at_ms, updated_at_ms)
         VALUES (?, 'google', 'sub-storage-probe', 'storage.probe@example.com', 1, 'Storage Probe', NULL, ?, ?)`,
      )
      .run(userId, nowMs, nowMs);
    const isoBase = getSqliteUsedBytes(iso);
    const insertIso = iso.prepare(
      `INSERT INTO sync_records (user_id, entity_type, entity_key, subject_id, deleted, is_immutable, payload_json, payload_bytes, server_rev, hlc, schema_version, updated_by_device_id, updated_at_ms, deleted_at_ms)
       VALUES (?, ?, ?, ?, 0, ?, ?, ?, ?, ?, 1, 'device-storage-01', ?, NULL)`,
    );
    const insertAll = sqliteDb.prepare(
      `INSERT INTO sync_records (user_id, entity_type, entity_key, subject_id, deleted, is_immutable, payload_json, payload_bytes, server_rev, hlc, schema_version, updated_by_device_id, updated_at_ms, deleted_at_ms)
       VALUES (?, ?, ?, ?, 0, ?, ?, ?, ?, ?, 1, 'device-storage-01', ?, NULL)`,
    );
    const payloads = [];
    for (let i = 1; i <= count; i += 1) {
      rev += 1;
      const m = buildMutation(i);
      const json = JSON.stringify(m.payload);
      const bytes = encoder.encode(json).byteLength;
      payloads.push(bytes);
      const imm = m.entityType === 'practice_attempt' || m.payload.status === 'submitted' ? 1 : 0;
      insertIso.run(userId, m.entityType, m.entityKey, m.subjectId, imm, json, bytes, i, m.hlc, nowMs);
      insertAll.run(userId, m.entityType, m.entityKey, m.subjectId, imm, json, bytes, rev, m.hlc, nowMs);
    }
    const steadyDelta = getSqliteUsedBytes(iso) - isoBase;
    iso.exec('VACUUM;');
    const compactedDelta = getSqliteUsedBytes(iso) - isoBase;
    iso.close();
    const avgPayloadBytes = Math.round(payloads.reduce((a, b) => a + b, 0) / payloads.length);
    return {
      label,
      count,
      avgPayloadBytes,
      avgSteadyBytesPerRow: Math.round(steadyDelta / count),
      avgCompactedBytesPerRow: Math.round(compactedDelta / count),
    };
  }

  function sampleRawTable(count, runInserts) {
    const iso = new DatabaseSync(':memory:');
    iso.exec('PRAGMA page_size = 4096;');
    iso.exec(migrationSql);
    iso
      .prepare(
        `INSERT INTO users (id, provider, provider_sub, email, email_verified, display_name, avatar_url, created_at_ms, updated_at_ms)
         VALUES (?, 'google', 'sub-storage-probe', 'storage.probe@example.com', 1, 'Storage Probe', NULL, ?, ?)`,
      )
      .run(userId, nowMs, nowMs);
    const base = getSqliteUsedBytes(iso);
    runInserts(iso);
    const steadyDelta = getSqliteUsedBytes(iso) - base;
    iso.exec('VACUUM;');
    const compactedDelta = getSqliteUsedBytes(iso) - base;
    iso.close();
    return {
      count,
      avgSteadyBytesPerRow: Math.round(steadyDelta / count),
      avgCompactedBytesPerRow: Math.round(compactedDelta / count),
    };
  }

  const baseUsed = getSqliteUsedBytes(sqliteDb);

  const samples = [
    sampleEntity('question_progress', N, (i) => factory.questionProgress(1000 + i, nowMs)),
    sampleEntity('practice_attempt', N, (i) => factory.practiceAttempt(1000 + i, nowMs)),
    sampleEntity('question_draft', N, (i) => factory.questionDraft(1000 + i, nowMs)),
    sampleEntity('mistake', N, (i) => factory.mistake(1000 + i, nowMs)),
    sampleEntity('flashcard_progress', N, (i) => factory.flashcardProgress(1000 + i, nowMs)),
    sampleEntity('bookmark', N, (i) => factory.bookmarkUpsert(1000 + i, nowMs)),
    sampleEntity('lesson_progress', N, (i) => factory.lessonProgress(1000 + i, nowMs)),
    sampleEntity('exam_attempt_50q_submitted', 30, (i) =>
      factory.examAttemptSubmitted(`att-it3190-store-${String(i).padStart(3, '0')}`, 'it3190', 50, 6, nowMs),
    ),
    sampleEntity('exam_attempt_25q_submitted', 30, (i) =>
      factory.examAttemptSubmitted(`att-it3180-store25-${String(i).padStart(3, '0')}`, 'it3180', 25, 4, nowMs),
    ),
  ];

  const sessionRow = sampleRawTable(500, (iso) => {
    const st = iso.prepare(
      `INSERT INTO sessions (token_hash, user_id, device_id, user_agent_short, created_at_ms, last_seen_at_ms, idle_expires_at_ms, expires_at_ms)
       VALUES (?, ?, 'device-storage-01', 'Chrome/140 macOS', ?, ?, ?, ?)`,
    );
    for (let i = 0; i < 500; i += 1) {
      st.run(`h${String(i).padStart(63, '0')}`, userId, nowMs, nowMs, nowMs + 7 * 86_400_000, nowMs + 14 * 86_400_000);
    }
  });

  const idempotencyRow = sampleRawTable(500, (iso) => {
    const st = iso.prepare(
      `INSERT INTO sync_idempotency (user_id, idempotency_key, entity_type, entity_key, status, server_rev, created_at_ms)
       VALUES (?, ?, 'question_progress', ?, 'applied', ?, ?)`,
    );
    for (let i = 0; i < 500; i += 1) {
      st.run(userId, `idem-store-${String(i).padStart(25, '0')}`, `it3190:it3190-q-bch-${String(i).padStart(4, '0')}`, i + 1, nowMs);
    }
  });

  const tombstoneRow = sampleRawTable(500, (iso) => {
    const st = iso.prepare(
      `INSERT INTO sync_records (user_id, entity_type, entity_key, subject_id, deleted, is_immutable, payload_json, payload_bytes, server_rev, hlc, schema_version, updated_by_device_id, updated_at_ms, deleted_at_ms)
       VALUES (?, 'bookmark', ?, 'it3190', 1, 0, NULL, 0, ?, '1796803217017:0001:devbenc1', 1, 'device-storage-01', ?, ?)`,
    );
    for (let i = 0; i < 500; i += 1) {
      st.run(userId, `it3190:it3190-q-tmb-${String(i).padStart(4, '0')}`, i + 1, nowMs, nowMs);
    }
  });

  const max197 = factory.examAttemptSubmitted('att-it3190-max197', 'it3190', 197, 20, nowMs);
  const max197Bytes = encoder.encode(JSON.stringify(max197.payload)).byteLength;

  const combinedSteadyDelta = getSqliteUsedBytes(sqliteDb) - baseUsed;
  sqliteDb.exec('VACUUM;');
  const combinedCompactedDelta = getSqliteUsedBytes(sqliteDb) - baseUsed;
  const rawPayloadSumRow = sqliteDb
    .prepare('SELECT SUM(payload_bytes) AS total FROM sync_records WHERE user_id = ?')
    .get(userId);
  sqliteDb.close();

  return {
    baseEmptyBytes: baseUsed,
    d1ObservedFinalSizeBytes,
    samples,
    sessionRow,
    idempotencyRow,
    tombstoneRow,
    max197ExamSnapshotBytes: max197Bytes,
    steadyTotalDeltaBytes: combinedSteadyDelta,
    compactedTotalDeltaBytes: combinedCompactedDelta,
    rawPayloadSumBytes: Number(rawPayloadSumRow?.total ?? 0),
    steadyOverheadMultiplier: round2(combinedSteadyDelta / Math.max(1, Number(rawPayloadSumRow?.total ?? 0))),
    compactedOverheadMultiplier: round2(combinedCompactedDelta / Math.max(1, Number(rawPayloadSumRow?.total ?? 0))),
  };
}

// ---------------------------------------------------------------------------
// Main Benchmark Execution
// ---------------------------------------------------------------------------

async function main() {
  if (existsSync(BENCH_PERSIST_DIR)) {
    rmSync(BENCH_PERSIST_DIR, { recursive: true, force: true });
  }
  mkdirSync(BENCH_PERSIST_DIR, { recursive: true });

  const vite = await createServer({
    root: REPO_ROOT,
    server: { middlewareMode: true },
    appType: 'custom',
    logLevel: 'error',
    optimizeDeps: { noDiscovery: true },
  });

  let proxy = null;
  try {
    const workerMod = await vite.ssrLoadModule('/worker/index.ts');
    const authMod = await vite.ssrLoadModule('/worker/auth.ts');
    const contractMod = await vite.ssrLoadModule('/shared/sync-contract.ts');
    const httpMod = await vite.ssrLoadModule('/worker/http.ts');

    const { createWorkerHandler } = workerMod;
    const { verifyGoogleIdTokenWithKeySet } = authMod;
    const { API_ROUTES, SYNC_CUSTOM_HEADER, SYNC_CUSTOM_HEADER_VALUE, formatHlc } = contractMod;
    const { isD1QuotaOrTransientError } = httpMod;

    const apiCtx = { API_ROUTES, SYNC_CUSTOM_HEADER, SYNC_CUSTOM_HEADER_VALUE };

    proxy = await getPlatformProxy({
      configPath: WRANGLER_PREVIEW_CONFIG,
      persist: { path: BENCH_PERSIST_DIR },
    });
    const rawDb = proxy.env.DB;
    if (!rawDb) {
      throw new Error('Wrangler getPlatformProxy did not expose DB binding');
    }

    // Apply real migrations/0001_init.sql
    const migrationSql = readFileSync(MIGRATION_FILE, 'utf8');
    const ddlStatements = splitSqlStatements(migrationSql);
    for (const stmt of ddlStatements) {
      await rawDb.prepare(stmt).run();
    }

    const explainPlans = await runExplainQueryPlans(rawDb);

    // Verify official Cloudflare D1 quota error classification
    const quotaErrorChecks = [
      "Your account has exceeded D1's free tier daily row read limit.",
      "Your account has exceeded D1's free tier daily row write limit.",
      'D1_ERROR: database or disk is full',
      'D1_ERROR: The maximum size for a database has been reached',
      'D1_ERROR: UNIQUE constraint failed: users.provider',
    ].map((msg) => ({ message: msg, classifiedAsQuotaOrTransient: isD1QuotaOrTransientError(new Error(msg)) }));

    const collector = createMetricsCollector();
    const wrappedDb = wrapD1(rawDb, collector);
    const oidcCtrl = await createBenchOidcAdapter(verifyGoogleIdTokenWithKeySet);
    let nowMs = BASE_TIME_MS;
    const handler = createWorkerHandler({
      oidc: oidcCtrl.adapter,
      now: () => nowMs,
    });
    const env = {
      ASSETS: { async fetch() { return new Response('Not Found', { status: 404 }); } },
      DB: wrappedDb,
      APP_ENV: 'production',
      GOOGLE_CLIENT_ID: BENCH_GOOGLE_CLIENT_ID,
      GOOGLE_CLIENT_SECRET: BENCH_GOOGLE_CLIENT_SECRET,
      SESSION_TTL_DAYS: '14',
      SESSION_IDLE_DAYS: '7',
      TOMBSTONE_RETENTION_DAYS: '180',
    };

    const factory = createPayloadFactory(formatHlc);
    const scenarios = {};

    async function setupFreshAccount(id, deviceId = `device-${id}-a`) {
      nowMs += 10_013;
      const client = await signInUser({
        handler,
        env,
        collector,
        oidcCtrl,
        sub: `sub-${id}`,
        email: `${id}@example.com`,
        deviceId,
        API_ROUTES,
      });
      // Complete initial empty bootstrap to stamp last_compacted_at_ms like a real signed-in app session.
      await apiGet(handler, env, collector, client, `${API_ROUTES.SYNC_BOOTSTRAP}?limit=100`);
      nowMs += 5_007;
      return client;
    }

    // 1. New account onboarding (OAuth start + callback + /api/auth/session + empty bootstrap)
    {
      const sz = await getDbSizeBytes(rawDb);
      collector.reset(sz);
      const client = await signInUser({
        handler,
        env,
        collector,
        oidcCtrl,
        sub: 'bench-s1-onboard',
        email: 'bench.student@example.com',
        deviceId: 'device-s1-macbook',
        API_ROUTES,
      });
      await apiGet(handler, env, collector, client, API_ROUTES.AUTH_SESSION);
      await apiGet(handler, env, collector, client, `${API_ROUTES.SYNC_BOOTSTRAP}?limit=100`);
      scenarios.s1_onboarding = {
        label: '1. New account onboarding (start + callback + session + empty bootstrap)',
        ...collector.snapshot(),
      };
    }

    // Helper for Scenario 2 variants (100 practice MCQs)
    function buildMcqMutations(count, startIndex, includeDraft, tsStart) {
      const perQuestion = [];
      for (let i = 0; i < count; i += 1) {
        const idx = startIndex + i;
        const t = tsStart + i * 2_011;
        const isWrong = (i + 1) % 4 === 0;
        const pa = factory.practiceAttempt(idx, t, isWrong, 'practice');
        const qp = factory.questionProgress(idx, t, 0, 1, isWrong, pa.entityKey);
        const items = [qp, pa];
        if (includeDraft) items.push(factory.questionDraft(idx, t, isWrong, 0));
        if (isWrong) items.push(factory.mistake(idx, t, 0, 'practice'));
        perQuestion.push(items);
      }
      return perQuestion;
    }

    async function runMcqVariant(key, label, questionsPerBatch, includeDraft) {
      const client = await setupFreshAccount(key);
      const perQ = buildMcqMutations(100, 1, includeDraft, nowMs);
      const batches = chunk(perQ, questionsPerBatch).map((group) => group.flat());
      const sz = await getDbSizeBytes(rawDb);
      collector.reset(sz);
      let totalMutations = 0;
      for (const batch of batches) {
        nowMs += 6_011;
        totalMutations += batch.length;
        await apiPush(handler, env, collector, client, batch, nowMs, apiCtx);
      }
      scenarios[key] = { label, questionsPerBatch, includeDraft, totalMutations, ...collector.snapshot() };
      return client;
    }

    // 2a/2b/2c (with draft = 3.25 mut/MCQ matching PracticePage) + 2d (no draft = 2.25 mut/MCQ)
    const accClient = await runMcqVariant(
      's2a_100mcq_batch10_draft',
      '2a. 100 practice MCQs — batched 10 Q/push (with draft, 325 mutations)',
      10,
      true,
    );
    await runMcqVariant(
      's2b_100mcq_batch5_draft',
      '2b. 100 practice MCQs — batched 5 Q/push (with draft, 325 mutations)',
      5,
      true,
    );
    await runMcqVariant(
      's2c_100mcq_unbatched_draft',
      '2c. 100 practice MCQs — unbatched 1 Q/push worst-case (with draft, 325 mutations)',
      1,
      true,
    );
    await runMcqVariant(
      's2d_100mcq_batch10_nodraft',
      '2d. 100 practice MCQs — batched 10 Q/push (no draft, 225 mutations)',
      10,
      false,
    );

    // 3. Completing 1 full 50-question mock exam (5 autosaves + final submit)
    async function runMockVariant(key, label, client, attemptId, includePracticeAttempts) {
      const sz = await getDbSizeBytes(rawDb);
      collector.reset(sz);
      let examRev = 0;
      let totalMutations = 0;
      for (let step = 1; step <= 5; step += 1) {
        nowMs += 300_017;
        const wip = factory.examAttemptInProgress(attemptId, 'it3190', 50, step * 10, step, nowMs, examRev);
        const res = await apiPush(handler, env, collector, client, [wip], nowMs, apiCtx);
        examRev = res.results[0].serverRev;
        totalMutations += 1;
      }
      nowMs += 120_013;
      const submitMuts = [factory.examAttemptSubmitted(attemptId, 'it3190', 50, 6, nowMs, examRev)];
      for (let q = 1; q <= 50; q += 1) {
        const isWrong = q % 4 === 0;
        const pa = factory.practiceAttempt(500 + q, nowMs, isWrong, 'mock_exam');
        submitMuts.push(factory.questionProgress(500 + q, nowMs, 0, 1, isWrong, pa.entityKey));
        if (includePracticeAttempts) submitMuts.push(pa);
        if (isWrong) submitMuts.push(factory.mistake(500 + q, nowMs, 0, 'mock_exam'));
      }
      for (const part of chunk(submitMuts, 50)) {
        nowMs += 1_009;
        totalMutations += part.length;
        await apiPush(handler, env, collector, client, part, nowMs, apiCtx);
      }
      scenarios[key] = { label, totalMutations, ...collector.snapshot() };
    }

    await runMockVariant(
      's3a_mock50_full',
      '3a. Full 50Q mock exam (5 autosaves + submit + 50 QP + 50 PA + 12 mistakes = 118 muts)',
      accClient,
      'att-it3190-bench-001',
      true,
    );
    const mockNoPaClient = await setupFreshAccount('s3b-mock50-nopa');
    await runMockVariant(
      's3b_mock50_no_pa',
      '3b. Full 50Q mock exam without synthetic PA (5 autosaves + 63 submit muts = 68 muts)',
      mockNoPaClient,
      'att-it3190-bench-002',
      false,
    );

    // 4. Reviewing 50 flashcards (5 batches of 10 cards + unbatched comparison)
    {
      const fcMuts = Array.from({ length: 50 }, (_, i) => factory.flashcardProgress(i + 1, nowMs + i * 3_011));
      const sz = await getDbSizeBytes(rawDb);
      collector.reset(sz);
      for (const part of chunk(fcMuts, 10)) {
        nowMs += 8_009;
        await apiPush(handler, env, collector, accClient, part, nowMs, apiCtx);
      }
      scenarios.s4a_50fc_batch10 = {
        label: '4a. 50 flashcard reviews — batched 10 cards/push (50 mutations)',
        totalMutations: 50,
        ...collector.snapshot(),
      };
    }
    {
      const fcUnbatchClient = await setupFreshAccount('s4b-fc-unbatch');
      const sz = await getDbSizeBytes(rawDb);
      collector.reset(sz);
      for (let i = 1; i <= 50; i += 1) {
        nowMs += 7_013;
        await apiPush(handler, env, collector, fcUnbatchClient, [factory.flashcardProgress(i, nowMs)], nowMs, apiCtx);
      }
      scenarios.s4b_50fc_unbatched = {
        label: '4b. 50 flashcard reviews — unbatched 1 card/push (50 mutations)',
        totalMutations: 50,
        ...collector.snapshot(),
      };
    }

    // 5. Adding 20 bookmarks (4 batches of 5) + deleting 20 bookmarks (4 batches of 5)
    const bmRevs = new Map();
    {
      const sz = await getDbSizeBytes(rawDb);
      collector.reset(sz);
      for (let b = 0; b < 4; b += 1) {
        nowMs += 6_007;
        const muts = [];
        for (let k = 1; k <= 5; k += 1) {
          muts.push(factory.bookmarkUpsert(b * 5 + k, nowMs));
        }
        const res = await apiPush(handler, env, collector, accClient, muts, nowMs, apiCtx);
        for (const r of res.results) bmRevs.set(r.entityKey, r.serverRev);
      }
      scenarios.s5a_20bm_add = {
        label: '5a. Add 20 bookmarks (4 batches of 5)',
        totalMutations: 20,
        ...collector.snapshot(),
      };
    }
    {
      const sz = await getDbSizeBytes(rawDb);
      collector.reset(sz);
      for (let b = 0; b < 4; b += 1) {
        nowMs += 6_011;
        const muts = [];
        for (let k = 1; k <= 5; k += 1) {
          const idx = b * 5 + k;
          const subjectId = SUBJECTS[idx % SUBJECTS.length];
          const key = `${subjectId}:${subjectId}-q-bch-${String(idx).padStart(4, '0')}`;
          muts.push(factory.bookmarkDelete(idx, nowMs, bmRevs.get(key)));
        }
        await apiPush(handler, env, collector, accClient, muts, nowMs, apiCtx);
      }
      scenarios.s5b_20bm_delete = {
        label: '5b. Delete 20 bookmarks -> tombstones (4 batches of 5)',
        totalMutations: 20,
        ...collector.snapshot(),
      };
    }

    // 6. Second-device initial sync (paginated bootstrap limit=100 over accumulated account)
    const accDeviceB = await signInUser({
      handler,
      env,
      collector,
      oidcCtrl,
      sub: 'sub-s2a_100mcq_batch10_draft',
      email: 's2a_100mcq_batch10_draft@example.com',
      deviceId: 'device-s2a-iphone',
      API_ROUTES,
    });
    let devBCursor = 0;
    {
      const sz = await getDbSizeBytes(rawDb);
      collector.reset(sz);
      let cursor = null;
      let snapshotRev = null;
      let pages = 0;
      let totalRecords = 0;
      do {
        const qs = new URLSearchParams({ limit: '100' });
        if (cursor) qs.set('cursor', cursor);
        if (snapshotRev !== null) qs.set('snapshotRev', String(snapshotRev));
        const page = await apiGet(handler, env, collector, accDeviceB, `${API_ROUTES.SYNC_BOOTSTRAP}?${qs.toString()}`);
        pages += 1;
        totalRecords += page.records.length;
        snapshotRev = page.snapshotRev;
        cursor = page.hasMore ? page.nextCursor : null;
      } while (cursor);
      devBCursor = snapshotRev ?? 0;
      scenarios.s6_second_device_bootstrap = {
        label: `6. Second-device initial bootstrap (${totalRecords} active records, ${pages} pages @ limit=100)`,
        pages,
        totalRecords,
        ...collector.snapshot(),
      };
    }

    // 7. Post-offline catch-up sync (1 queued mixed batch push of 35 changes + incremental pull on Device 2)
    {
      nowMs += 180_019;
      const offlineMuts = [];
      for (let i = 1; i <= 8; i += 1) {
        const isWrong = i % 4 === 0;
        const pa = factory.practiceAttempt(700 + i, nowMs + i * 1000, isWrong);
        offlineMuts.push(factory.questionProgress(700 + i, nowMs + i * 1000, 0, 1, isWrong, pa.entityKey));
        offlineMuts.push(pa);
        offlineMuts.push(factory.questionDraft(700 + i, nowMs + i * 1000, isWrong, 0));
        if (isWrong) offlineMuts.push(factory.mistake(700 + i, nowMs + i * 1000, 0));
      } // 8*3 + 2 = 26 mutations
      for (let i = 1; i <= 6; i += 1) {
        offlineMuts.push(factory.flashcardProgress(700 + i, nowMs + i * 1000));
      } // 32
      offlineMuts.push(factory.bookmarkUpsert(701, nowMs));
      offlineMuts.push(factory.bookmarkUpsert(702, nowMs));
      offlineMuts.push(factory.lessonProgress(1, nowMs)); // 35 total

      const sz = await getDbSizeBytes(rawDb);
      collector.reset(sz);
      await apiPush(handler, env, collector, accClient, offlineMuts, nowMs, apiCtx);
      const pullRes = await apiGet(
        handler,
        env,
        collector,
        accDeviceB,
        `${API_ROUTES.SYNC_PULL}?cursor=${devBCursor}&limit=100`,
      );
      scenarios.s7_offline_catchup = {
        label: `7. Post-offline catch-up (1 push of ${offlineMuts.length} mixed mutations + Device 2 pull of ${pullRes.records.length} rows)`,
        totalMutations: offlineMuts.length,
        pulledRecords: pullRes.records.length,
        ...collector.snapshot(),
      };
    }

    // 8. Mixed realistic student study day (2 app opens across 2 devices, 40 MCQs in 4 batched bursts,
    //    1 25Q mock with 3 autosaves + submit, 20 flashcards in 2 batches, 4 bookmark upserts + 2 deletes,
    //    2 lesson completions, 2 pull catch-ups)
    async function runStudyDay(key, label, includeMockPa, includeDraft) {
      const devA = await setupFreshAccount(key, `device-${key}-mac`);
      const devB = await signInUser({
        handler,
        env,
        collector,
        oidcCtrl,
        sub: `sub-${key}`,
        email: `${key}@example.com`,
        deviceId: `device-${key}-phone`,
        API_ROUTES,
      });
      // Advance 25 hours? No, keep within normal day (session sliding touch 1x/day modeled separately in note).
      const sz = await getDbSizeBytes(rawDb);
      collector.reset(sz);
      let cursorB = 0;
      let totalMutations = 0;

      // App open #1 (Device A)
      await apiGet(handler, env, collector, devA, API_ROUTES.AUTH_SESSION);

      // 40 MCQs in 4 batched bursts (10 MCQs each)
      const mcqGroups = chunk(buildMcqMutations(40, 1, includeDraft, nowMs), 10).map((g) => g.flat());
      for (const batch of mcqGroups) {
        nowMs += 120_011;
        totalMutations += batch.length;
        await apiPush(handler, env, collector, devA, batch, nowMs, apiCtx);
      }

      // 20 flashcards in 2 batches of 10
      for (let b = 0; b < 2; b += 1) {
        nowMs += 90_007;
        const muts = Array.from({ length: 10 }, (_, k) => factory.flashcardProgress(b * 10 + k + 1, nowMs));
        totalMutations += muts.length;
        await apiPush(handler, env, collector, devA, muts, nowMs, apiCtx);
      }

      // 2 lesson completions (1 batch of 2)
      nowMs += 300_013;
      totalMutations += 2;
      await apiPush(
        handler,
        env,
        collector,
        devA,
        [factory.lessonProgress(1, nowMs), factory.lessonProgress(2, nowMs)],
        nowMs,
        apiCtx,
      );

      // 4 bookmark upserts (1 batch of 4)
      nowMs += 45_017;
      const bmAddMuts = [1, 2, 3, 4].map((i) => factory.bookmarkUpsert(i, nowMs));
      totalMutations += bmAddMuts.length;
      const bmAddRes = await apiPush(handler, env, collector, devA, bmAddMuts, nowMs, apiCtx);

      // 2 bookmark deletes (1 batch of 2)
      nowMs += 30_011;
      const bmDelMuts = [1, 2].map((i) => {
        const subjectId = SUBJECTS[i % SUBJECTS.length];
        const entityKey = `${subjectId}:${subjectId}-q-bch-${String(i).padStart(4, '0')}`;
        const rev = bmAddRes.results.find((r) => r.entityKey === entityKey).serverRev;
        return factory.bookmarkDelete(i, nowMs, rev);
      });
      totalMutations += bmDelMuts.length;
      await apiPush(handler, env, collector, devA, bmDelMuts, nowMs, apiCtx);

      // App open #2 (Device B) + Pull catch-up #1 (paginated until !hasMore)
      nowMs += 600_019;
      await apiGet(handler, env, collector, devB, API_ROUTES.AUTH_SESSION);
      let hasMore = true;
      while (hasMore) {
        const p = await apiGet(handler, env, collector, devB, `${API_ROUTES.SYNC_PULL}?cursor=${cursorB}&limit=100`);
        cursorB = p.nextCursor;
        hasMore = p.hasMore;
      }

      // 1 25Q mock exam on Device A (3 autosaves + submit)
      let examRev = 0;
      const attemptId = `att-it3180-day-${key}`;
      for (let step = 1; step <= 3; step += 1) {
        nowMs += 300_013;
        const wip = factory.examAttemptInProgress(attemptId, 'it3180', 25, Math.min(25, step * 8), step, nowMs, examRev);
        const r = await apiPush(handler, env, collector, devA, [wip], nowMs, apiCtx);
        examRev = r.results[0].serverRev;
        totalMutations += 1;
      }
      nowMs += 180_007;
      const submitMuts = [factory.examAttemptSubmitted(attemptId, 'it3180', 25, 4, nowMs, examRev)];
      for (let q = 1; q <= 25; q += 1) {
        const isWrong = q % 4 === 0;
        const pa = factory.practiceAttempt(200 + q, nowMs, isWrong, 'mock_exam');
        submitMuts.push(factory.questionProgress(200 + q, nowMs, 0, 1, isWrong, pa.entityKey));
        if (includeMockPa) submitMuts.push(pa);
        if (isWrong) submitMuts.push(factory.mistake(200 + q, nowMs, 0, 'mock_exam'));
      }
      for (const part of chunk(submitMuts, 50)) {
        nowMs += 1_013;
        totalMutations += part.length;
        await apiPush(handler, env, collector, devA, part, nowMs, apiCtx);
      }

      // Pull catch-up #2 (Device B)
      nowMs += 120_017;
      hasMore = true;
      while (hasMore) {
        const p = await apiGet(handler, env, collector, devB, `${API_ROUTES.SYNC_PULL}?cursor=${cursorB}&limit=100`);
        cursorB = p.nextCursor;
        hasMore = p.hasMore;
      }

      scenarios[key] = { label, totalMutations, ...collector.snapshot() };
    }

    await runStudyDay(
      's8a_study_day_realistic',
      '8a. Mixed student study day (current middleware: with drafts + mock synthetic PA)',
      true,
      true,
    );
    await runStudyDay(
      's8b_study_day_light_practice',
      '8b. Mixed student study day (lighter: no mock synthetic PA, no draft churn)',
      false,
      false,
    );

    // Max-batch subrequest guard probe (50 unique new mutations in 1 push)
    {
      const maxClient = await setupFreshAccount('max50-probe');
      const muts = Array.from({ length: 50 }, (_, i) => factory.flashcardProgress(800 + i, nowMs));
      const sz = await getDbSizeBytes(rawDb);
      collector.reset(sz);
      nowMs += 5_009;
      await apiPush(handler, env, collector, maxClient, muts, nowMs, apiCtx);
      scenarios.max50_push_probe = {
        label: 'Max batch probe: 1 push with 50 unique mutations',
        totalMutations: 50,
        ...collector.snapshot(),
      };
    }

    // Isolated micro-probes: unauthenticated session check (must be 0 D1 reads) & rate limit upsert
    {
      const sz = await getDbSizeBytes(rawDb);
      collector.reset(sz);
      const req = new Request(`${BENCH_ORIGIN}${API_ROUTES.AUTH_SESSION}`, { method: 'GET' });
      await callHandler(handler, env, collector, req, 0);
      scenarios.guest_session_probe = {
        label: 'Guest GET /api/auth/session (no cookie)',
        ...collector.snapshot(),
      };
    }

    // Per-entity storage probe on isolated 4096-byte-page SQLite DBs initialized from migrations/0001_init.sql
    const d1ObservedFinalSizeBytes = await getDbSizeBytes(rawDb);
    const storage = measurePerEntityStorage(migrationSql, factory, nowMs, d1ObservedFinalSizeBytes);

    const report = {
      generatedAt: new Date().toISOString(),
      runtime: {
        node: process.version,
        d1Binding: 'wrangler getPlatformProxy (wrangler.preview.jsonc, local disposable persist)',
      },
      quotaErrorChecks,
      explainPlans,
      scenarios,
      storage,
    };

    if (outputJson) {
      process.stdout.write(`${JSON.stringify(report, null, 2)}\n`);
    } else {
      process.stdout.write('=== EXPLAIN QUERY PLAN ===\n');
      for (const p of explainPlans) {
        process.stdout.write(`- ${p.name}: tableScan=${p.hasTableScan} | ${p.details.join(' ; ')}\n`);
      }
      process.stdout.write('\n=== QUOTA ERROR REGEX CHECKS ===\n');
      for (const c of quotaErrorChecks) {
        process.stdout.write(`- [${c.classifiedAsQuotaOrTransient ? 'MATCH' : 'NO   '}] ${c.message}\n`);
      }
      process.stdout.write('\n=== SCENARIOS (EXACT LOCAL WRANGLER D1 META) ===\n');
      for (const s of Object.values(scenarios)) {
        process.stdout.write(
          `- ${s.label}\n  http=${s.httpRequests} subreq=${s.d1Subrequests} (max/req=${s.maxSubrequestsPerRequest}) batches=${s.batchCalls} (stmts=${s.batchStatements}, max=${s.maxBatchStatements}) rows_read=${s.rowsRead} rows_written=${s.rowsWritten} changes=${s.changes} reqB=${s.requestBytes} resB=${s.responseBytes} wallMs=${s.wallMs} d1Ms=${s.d1DurationMs} computeMs=${s.computeMs}\n`,
        );
      }
      process.stdout.write('\n=== STORAGE (BYTES/ROW) ===\n');
      for (const st of storage.samples) {
        process.stdout.write(
          `- ${st.label}: avgPayload=${st.avgPayloadBytes} B, steady=${st.avgSteadyBytesPerRow} B/row, compacted=${st.avgCompactedBytesPerRow} B/row (n=${st.count})\n`,
        );
      }
      process.stdout.write(
        `- session: ${storage.sessionRow.avgSteadyBytesPerRow} B/row (${storage.sessionRow.avgCompactedBytesPerRow} B compacted) | idempotency: ${storage.idempotencyRow.avgSteadyBytesPerRow} B/row (${storage.idempotencyRow.avgCompactedBytesPerRow} B compacted) | tombstone: ${storage.tombstoneRow.avgSteadyBytesPerRow} B/row (${storage.tombstoneRow.avgCompactedBytesPerRow} B compacted) | max197ExamJson: ${storage.max197ExamSnapshotBytes} B\n`,
      );
      process.stdout.write(
        `- combinedSteady=${storage.steadyTotalDeltaBytes} B (${storage.steadyOverheadMultiplier}x raw) | combinedCompacted=${storage.compactedTotalDeltaBytes} B (${storage.compactedOverheadMultiplier}x raw) vs rawPayloadSum=${storage.rawPayloadSumBytes} B | d1FinalSize=${storage.d1ObservedFinalSizeBytes} B\n`,
      );
    }
  } finally {
    if (proxy) {
      await proxy.dispose();
    }
    await vite.close();
    if (!keepDb && existsSync(BENCH_PERSIST_DIR)) {
      rmSync(BENCH_PERSIST_DIR, { recursive: true, force: true });
    }
  }
}

await main();
