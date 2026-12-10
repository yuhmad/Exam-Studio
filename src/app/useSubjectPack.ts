import { useCallback, useEffect, useRef, useState } from 'react';
import { SubjectManifestSchema } from '@/core/schemas/content.schema';
import type {
  Chapter,
  CheatSheet,
  Flashcard,
  Lesson,
  MaterialRecord,
  OriginalExam,
  Question,
  SharedContext,
  SubjectId,
  SubjectManifest,
  SubjectPack,
  SubjectPackShards,
} from '@/core/types';
import { createSubjectRecord } from '@shared/subjects';
import { SUBJECT_IDS } from './routes';

export type PackShardKey = keyof SubjectPackShards;

export type PackLoadErrorCode =
  | 'NOT_FOUND'
  | 'NETWORK'
  | 'INVALID_SCHEMA'
  | 'SUBJECT_MISMATCH'
  | 'ABORTED';

export class PackLoadError extends Error {
  readonly code: PackLoadErrorCode;
  readonly subjectId: SubjectId;
  readonly status?: number;

  constructor(
    code: PackLoadErrorCode,
    subjectId: SubjectId,
    message: string,
    status?: number,
  ) {
    super(message);
    this.name = 'PackLoadError';
    this.code = code;
    this.subjectId = subjectId;
    this.status = status;
  }
}

const shardCache = new Map<string, Promise<unknown>>();

function makeCacheKey(subjectId: SubjectId, shard: PackShardKey): string {
  return `${subjectId}:${shard}`;
}

function resolveShardUrl(
  subjectId: SubjectId,
  shard: PackShardKey,
  manifest?: SubjectManifest | null,
): string {
  const declared = manifest?.shards[shard]?.trim();
  if (declared && declared.length > 0) {
    if (declared.startsWith('/')) {
      return declared;
    }
    const cleanRel = declared.replace(/^\.?\//, '');
    return `/packs/${subjectId}/${cleanRel}`;
  }
  return `/packs/${subjectId}/${shard}.json`;
}

function createAbortError(subjectId: SubjectId): PackLoadError {
  return new PackLoadError('ABORTED', subjectId, 'Yêu cầu tải dữ liệu đã bị hủy.');
}

function raceWithAbort<T>(
  promise: Promise<T>,
  subjectId: SubjectId,
  signal?: AbortSignal,
): Promise<T> {
  if (!signal) {
    return promise;
  }
  if (signal.aborted) {
    return Promise.reject(createAbortError(subjectId));
  }
  return new Promise<T>((resolve, reject) => {
    const onAbort = () => {
      reject(createAbortError(subjectId));
    };
    signal.addEventListener('abort', onAbort, { once: true });
    promise.then(
      (value) => {
        signal.removeEventListener('abort', onAbort);
        resolve(value);
      },
      (err: unknown) => {
        signal.removeEventListener('abort', onAbort);
        reject(err);
      },
    );
  });
}

async function fetchJsonRaw(
  url: string,
  subjectId: SubjectId,
): Promise<unknown> {
  let response: Response;
  try {
    response = await fetch(url, {
      headers: { Accept: 'application/json' },
    });
  } catch (err) {
    const detail = err instanceof Error ? err.message : String(err);
    throw new PackLoadError(
      'NETWORK',
      subjectId,
      `Không thể tải gói dữ liệu môn ${subjectId.toUpperCase()} (${detail}).`,
    );
  }

  if (response.status === 404) {
    throw new PackLoadError(
      'NOT_FOUND',
      subjectId,
      `Gói dữ liệu môn ${subjectId.toUpperCase()} chưa sẵn sàng trên máy chủ.`,
      404,
    );
  }

  if (!response.ok) {
    throw new PackLoadError(
      'NETWORK',
      subjectId,
      `Lỗi máy chủ HTTP ${response.status} khi tải ${url}.`,
      response.status,
    );
  }

  try {
    return (await response.json()) as unknown;
  } catch {
    throw new PackLoadError(
      'INVALID_SCHEMA',
      subjectId,
      `Tệp JSON tại ${url} không hợp lệ hoặc bị hỏng.`,
    );
  }
}

function getOrLoadShard<T>(
  subjectId: SubjectId,
  shard: PackShardKey,
  loader: () => Promise<T>,
  signal?: AbortSignal,
): Promise<T> {
  const key = makeCacheKey(subjectId, shard);
  const existing = shardCache.get(key) as Promise<T> | undefined;
  if (existing) {
    return raceWithAbort(existing, subjectId, signal);
  }

  const pending = loader().catch((err: unknown) => {
    // Evict failed requests immediately so manual retry can succeed.
    shardCache.delete(key);
    throw err;
  });
  shardCache.set(key, pending);
  return raceWithAbort(pending, subjectId, signal);
}

/**
 * Clears cached subject pack shard promises (all subjects or one specific subject).
 */
export function clearSubjectPackCache(subjectId?: SubjectId): void {
  if (!subjectId) {
    shardCache.clear();
    return;
  }
  const prefix = `${subjectId}:`;
  for (const key of shardCache.keys()) {
    if (key.startsWith(prefix)) {
      shardCache.delete(key);
    }
  }
}

/**
 * Fetches and validates only `/packs/<subjectId>/manifest.json`.
 * Lightweight call used by the Multi-Subject Hub so `/` never downloads full banks or PDFs.
 */
export async function fetchSubjectManifest(
  subjectId: SubjectId,
  signal?: AbortSignal,
): Promise<SubjectManifest> {
  return getOrLoadShard(
    subjectId,
    'manifest',
    async () => {
      const url = resolveShardUrl(subjectId, 'manifest');
      const raw = await fetchJsonRaw(url, subjectId);
      const parsed = SubjectManifestSchema.safeParse(raw);
      if (!parsed.success) {
        const firstIssue = parsed.error.issues[0];
        const detail = firstIssue
          ? `${firstIssue.path.join('.') || 'manifest'}: ${firstIssue.message}`
          : 'sai cấu trúc manifest';
        throw new PackLoadError(
          'INVALID_SCHEMA',
          subjectId,
          `Manifest môn ${subjectId.toUpperCase()} không đúng schema (${detail}).`,
        );
      }
      if (parsed.data.subjectId !== subjectId) {
        throw new PackLoadError(
          'SUBJECT_MISMATCH',
          subjectId,
          `Manifest trả về sai mã môn (${parsed.data.subjectId} ≠ ${subjectId}).`,
        );
      }
      return parsed.data;
    },
    signal,
  );
}

async function fetchArrayShard<T>(
  subjectId: SubjectId,
  shard: Exclude<PackShardKey, 'manifest'>,
  manifest: SubjectManifest,
  signal?: AbortSignal,
): Promise<T[]> {
  return getOrLoadShard(
    subjectId,
    shard,
    async () => {
      const url = resolveShardUrl(subjectId, shard, manifest);
      const raw = await fetchJsonRaw(url, subjectId);
      if (!Array.isArray(raw)) {
        throw new PackLoadError(
          'INVALID_SCHEMA',
          subjectId,
          `Shard "${shard}" của môn ${subjectId.toUpperCase()} phải là mảng JSON.`,
        );
      }
      return raw as T[];
    },
    signal,
  );
}

/**
 * Lazily loads all JSON shards for a single subject pack in parallel after reading `manifest.json`.
 */
export async function fetchFullSubjectPack(
  subjectId: SubjectId,
  signal?: AbortSignal,
): Promise<SubjectPack> {
  const manifest = await fetchSubjectManifest(subjectId, signal);
  const [
    chapters,
    lessons,
    questions,
    exams,
    cheatsheets,
    flashcards,
    materials,
    contexts,
  ] = await Promise.all([
    fetchArrayShard<Chapter>(subjectId, 'chapters', manifest, signal),
    fetchArrayShard<Lesson>(subjectId, 'lessons', manifest, signal),
    fetchArrayShard<Question>(subjectId, 'questions', manifest, signal),
    fetchArrayShard<OriginalExam>(subjectId, 'exams', manifest, signal),
    fetchArrayShard<CheatSheet>(subjectId, 'cheatsheets', manifest, signal),
    fetchArrayShard<Flashcard>(subjectId, 'flashcards', manifest, signal),
    fetchArrayShard<MaterialRecord>(subjectId, 'materials', manifest, signal),
    fetchArrayShard<SharedContext>(subjectId, 'contexts', manifest, signal),
  ]);

  return {
    manifest,
    chapters,
    lessons,
    questions,
    exams,
    cheatsheets,
    flashcards,
    materials,
    contexts,
  };
}

const activeSubjectTokens = new Map<symbol, SubjectId>();

function syncDocumentSubjectAttr(): void {
  if (typeof document === 'undefined' || !document.documentElement) {
    return;
  }
  let latest: SubjectId | null = null;
  for (const id of activeSubjectTokens.values()) {
    latest = id;
  }
  if (latest) {
    document.documentElement.dataset.subject = latest;
  } else {
    delete document.documentElement.dataset.subject;
  }
}

/**
 * Synchronizes `document.documentElement.dataset.subject` with the active subject route
 * using ref-counted tokens so child page transitions never strip `data-subject` while
 * still inside the same subject workspace. Removes `data-subject` on global routes
 * (`/`, `/settings`, `/guide`) so the global Oxford Slate accent applies on the Hub.
 */
export function useSubjectDocumentAttribute(subjectId: SubjectId | null): void {
  useEffect(() => {
    const token = Symbol('subject-attr');
    if (subjectId) {
      activeSubjectTokens.set(token, subjectId);
    } else {
      activeSubjectTokens.delete(token);
    }
    syncDocumentSubjectAttr();
    return () => {
      activeSubjectTokens.delete(token);
      syncDocumentSubjectAttr();
    };
  }, [subjectId]);
}

interface SubjectPackState {
  readonly subjectId: SubjectId | null;
  readonly pack: SubjectPack | null;
  readonly loading: boolean;
  readonly error: string | null;
  readonly errorCode: PackLoadErrorCode | null;
}

export interface UseSubjectPackOptions {
  /** Skip network fetch when false (defaults to true). */
  enabled?: boolean;
  /** Apply `data-subject` on `document.documentElement` (defaults to true). */
  syncDocumentSubject?: boolean;
}

export interface UseSubjectPackResult {
  readonly subjectId: SubjectId | null;
  readonly pack: SubjectPack | null;
  readonly manifest: SubjectManifest | null;
  readonly loading: boolean;
  readonly error: string | null;
  readonly errorCode: PackLoadErrorCode | null;
  readonly retry: () => void;
}

/**
 * Loads a single subject's full pack lazily with `AbortController` + monotonic request
 * token (`REG-003`). Immediately clears/isolates returned state whenever `subjectId`
 * changes so data from another subject can never flash across routes.
 */
export function useSubjectPack(
  subjectId: SubjectId | null,
  options: UseSubjectPackOptions = {},
): UseSubjectPackResult {
  const { enabled = true, syncDocumentSubject = true } = options;
  const requestIdRef = useRef(0);
  const [reloadNonce, setReloadNonce] = useState(0);
  const [state, setState] = useState<SubjectPackState>(() => ({
    subjectId,
    pack: null,
    loading: Boolean(subjectId && enabled),
    error: null,
    errorCode: null,
  }));

  useSubjectDocumentAttribute(syncDocumentSubject ? subjectId : null);

  useEffect(() => {
    requestIdRef.current += 1;
    const reqId = requestIdRef.current;

    if (!subjectId || !enabled) {
      setState({
        subjectId,
        pack: null,
        loading: false,
        error: null,
        errorCode: null,
      });
      return undefined;
    }

    const controller = new AbortController();
    setState({
      subjectId,
      pack: null,
      loading: true,
      error: null,
      errorCode: null,
    });

    void fetchFullSubjectPack(subjectId, controller.signal).then(
      (loadedPack) => {
        if (controller.signal.aborted || requestIdRef.current !== reqId) {
          return;
        }
        if (loadedPack.manifest.subjectId !== subjectId) {
          setState({
            subjectId,
            pack: null,
            loading: false,
            error: `Dữ liệu trả về không khớp học phần ${subjectId.toUpperCase()}.`,
            errorCode: 'SUBJECT_MISMATCH',
          });
          return;
        }
        setState({
          subjectId,
          pack: loadedPack,
          loading: false,
          error: null,
          errorCode: null,
        });
      },
      (err: unknown) => {
        if (controller.signal.aborted || requestIdRef.current !== reqId) {
          return;
        }
        if (err instanceof PackLoadError) {
          if (err.code === 'ABORTED') return;
          setState({
            subjectId,
            pack: null,
            loading: false,
            error: err.message,
            errorCode: err.code,
          });
          return;
        }
        setState({
          subjectId,
          pack: null,
          loading: false,
          error:
            err instanceof Error
              ? err.message
              : `Không thể tải học phần ${subjectId.toUpperCase()}.`,
          errorCode: 'NETWORK',
        });
      },
    );

    return () => {
      controller.abort();
    };
  }, [subjectId, enabled, reloadNonce]);

  const retry = useCallback(() => {
    if (subjectId) {
      clearSubjectPackCache(subjectId);
    }
    setReloadNonce((prev) => prev + 1);
  }, [subjectId]);

  // Synchronous render-time isolation guard: never emit previous subject's pack on route switch.
  const isCurrentSubject = state.subjectId === subjectId;
  const isolatedPack = isCurrentSubject ? state.pack : null;

  return {
    subjectId,
    pack: isolatedPack,
    manifest: isolatedPack?.manifest ?? null,
    loading: isCurrentSubject ? state.loading : Boolean(subjectId && enabled),
    error: isCurrentSubject ? state.error : null,
    errorCode: isCurrentSubject ? state.errorCode : null,
    retry,
  };
}

export interface UseSubjectManifestsResult {
  readonly manifests: Readonly<Record<SubjectId, SubjectManifest | null>>;
  readonly errors: Readonly<Record<SubjectId, string | null>>;
  readonly loading: boolean;
  readonly retry: () => void;
}

function createEmptyManifestMap(): Record<SubjectId, SubjectManifest | null> {
  return createSubjectRecord<SubjectManifest | null>(() => null);
}

function createEmptyErrorMap(): Record<SubjectId, string | null> {
  return createSubjectRecord<string | null>(() => null);
}

/**
 * Lightweight manifest loader for the Multi-Subject Hub (`/`).
 * Fetches ONLY the three tiny `manifest.json` shards in parallel without touching
 * full question banks, lessons, or PDF binaries.
 */
export function useSubjectManifests(): UseSubjectManifestsResult {
  const requestIdRef = useRef(0);
  const [reloadNonce, setReloadNonce] = useState(0);
  const [manifests, setManifests] = useState<Record<SubjectId, SubjectManifest | null>>(
    createEmptyManifestMap,
  );
  const [errors, setErrors] = useState<Record<SubjectId, string | null>>(
    createEmptyErrorMap,
  );
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    requestIdRef.current += 1;
    const reqId = requestIdRef.current;
    const controller = new AbortController();
    setLoading(true);

    void Promise.allSettled(
      SUBJECT_IDS.map((id) => fetchSubjectManifest(id, controller.signal)),
    ).then((results) => {
      if (controller.signal.aborted || requestIdRef.current !== reqId) {
        return;
      }
      const nextManifests = createEmptyManifestMap();
      const nextErrors = createEmptyErrorMap();

      SUBJECT_IDS.forEach((id, idx) => {
        const outcome = results[idx];
        if (!outcome) return;
        if (outcome.status === 'fulfilled') {
          nextManifests[id] = outcome.value;
        } else {
          const reason: unknown = outcome.reason;
          nextErrors[id] =
            reason instanceof Error
              ? reason.message
              : `Chưa tải được manifest ${id.toUpperCase()}.`;
        }
      });

      setManifests(nextManifests);
      setErrors(nextErrors);
      setLoading(false);
    });

    return () => {
      controller.abort();
    };
  }, [reloadNonce]);

  const retry = useCallback(() => {
    for (const id of SUBJECT_IDS) {
      shardCache.delete(makeCacheKey(id, 'manifest'));
    }
    setReloadNonce((prev) => prev + 1);
  }, []);

  return { manifests, errors, loading, retry };
}
