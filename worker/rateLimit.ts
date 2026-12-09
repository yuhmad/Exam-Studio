import { logWorkerEvent } from './http';

export type RateLimitResult =
  | { ok: true; remaining: number }
  | { ok: false; retryAfterSeconds: number };

export const RATE_LIMITS = {
  AUTH_START: { limit: 20, windowMs: 600_000 },
  AUTH_CALLBACK: { limit: 30, windowMs: 600_000 },
  SYNC_PUSH: { limit: 60, windowMs: 60_000 },
  SYNC_PULL: { limit: 120, windowMs: 60_000 },
  SYNC_BOOTSTRAP: { limit: 30, windowMs: 60_000 },
  ACCOUNT_EXPORT: { limit: 5, windowMs: 3_600_000 },
  ACCOUNT_DELETE: { limit: 5, windowMs: 3_600_000 },
} as const;

const RATE_LIMIT_RETENTION_MS = 86_400_000;

interface RateLimitRow {
  window_start_ms: number;
  count: number;
}

/**
 * Atomic fixed-window rate limiter backed by Cloudflare D1 `rate_limits`.
 *
 * Updates `count` ahead of `window_start_ms` so the window expiration predicate
 * reads the prior row's `window_start_ms` unambiguously under SQLite semantics.
 */
export async function checkRateLimit(
  db: D1Database,
  bucketKey: string,
  limit: number,
  windowMs: number,
  nowMs: number,
): Promise<RateLimitResult> {
  const safeLimit = Math.max(1, Math.trunc(limit));
  const safeWindowMs = Math.max(1_000, Math.trunc(windowMs));
  const safeNowMs = Math.max(0, Math.trunc(nowMs));

  // Hot path: omit `window_start_ms` from SET so SQLite avoids rewriting `idx_rate_limits_window`
  // when incrementing within the active window (cuts D1 rows_written from 2 to 1 per hit).
  let row = await db
    .prepare(
      `UPDATE rate_limits
       SET count = count + 1
       WHERE bucket_key = ?
         AND window_start_ms + ? > ?
         AND count <= ?
       RETURNING window_start_ms, count`,
    )
    .bind(bucketKey, safeWindowMs, safeNowMs, safeLimit)
    .first<RateLimitRow>();

  if (!row) {
    row = await db
      .prepare(
        `INSERT INTO rate_limits (bucket_key, window_start_ms, count)
         VALUES (?, ?, 1)
         ON CONFLICT(bucket_key) DO UPDATE SET
           count = CASE
             WHEN rate_limits.window_start_ms + ? <= excluded.window_start_ms
               THEN 1
             WHEN rate_limits.count <= ?
               THEN rate_limits.count + 1
             ELSE rate_limits.count
           END,
           window_start_ms = CASE
             WHEN rate_limits.window_start_ms + ? <= excluded.window_start_ms
               THEN excluded.window_start_ms
             ELSE rate_limits.window_start_ms
           END
         RETURNING window_start_ms, count`,
      )
      .bind(bucketKey, safeNowMs, safeWindowMs, safeLimit, safeWindowMs)
      .first<RateLimitRow>();
  }

  if (!row) {
    throw new Error('Rate limit upsert returned no row');
  }

  // Probabilistic lazy cleanup of rows older than 24h to conserve D1 writes.
  if (safeNowMs % 50 === 0 || Math.random() < 0.02) {
    const cutoffMs = safeNowMs - RATE_LIMIT_RETENTION_MS;
    if (cutoffMs > 0) {
      try {
        await db
          .prepare('DELETE FROM rate_limits WHERE window_start_ms < ?')
          .bind(cutoffMs)
          .run();
      } catch {
        logWorkerEvent('warn', 'rate_limit_prune_failed');
      }
    }
  }

  if (row.count > safeLimit) {
    const resetAtMs = row.window_start_ms + safeWindowMs;
    const retryAfterSeconds = Math.max(1, Math.ceil((resetAtMs - safeNowMs) / 1000));
    return { ok: false, retryAfterSeconds };
  }

  return {
    ok: true,
    remaining: Math.max(0, safeLimit - row.count),
  };
}
