import { z } from 'zod';
import {
  ChapterSchema,
  CheatSheetSchema,
  FlashcardSchema,
  LessonSchema,
  MaterialRecordSchema,
  OriginalExamSchema,
  QuestionSchema,
  SharedContextSchema,
  SUBJECT_IDS,
  SubjectIdSchema,
  SubjectManifestSchema,
} from '../schemas';
import type {
  Chapter,
  CheatSheet,
  Flashcard,
  Lesson,
  MaterialRecord,
  OriginalExam,
  PublicationStatus,
  Question,
  SharedContext,
  SubjectId,
  SubjectManifest,
  SubjectPack,
} from '../types';

export const PACK_SHARD_NAMES = [
  'manifest',
  'chapters',
  'lessons',
  'questions',
  'exams',
  'cheatsheets',
  'flashcards',
  'materials',
  'contexts',
] as const;

export type PackShardName = (typeof PACK_SHARD_NAMES)[number];

export interface PackShardTypeMap {
  manifest: SubjectManifest;
  chapters: Chapter[];
  lessons: Lesson[];
  questions: Question[];
  exams: OriginalExam[];
  cheatsheets: CheatSheet[];
  flashcards: Flashcard[];
  materials: MaterialRecord[];
  contexts: SharedContext[];
}

export type PackLoadErrorCode =
  | 'INVALID_SUBJECT'
  | 'ABORTED'
  | 'NETWORK_ERROR'
  | 'HTTP_ERROR'
  | 'INVALID_JSON'
  | 'SCHEMA_ERROR';

export class PackLoadError extends Error {
  readonly code: PackLoadErrorCode;
  readonly subjectId: string;
  readonly shard: PackShardName;
  readonly url: string;
  readonly status?: number;

  constructor(params: {
    code: PackLoadErrorCode;
    subjectId: string;
    shard: PackShardName;
    url: string;
    message: string;
    status?: number;
    cause?: unknown;
  }) {
    super(params.message, params.cause !== undefined ? { cause: params.cause } : undefined);
    this.name = 'PackLoadError';
    this.code = params.code;
    this.subjectId = params.subjectId;
    this.shard = params.shard;
    this.url = params.url;
    this.status = params.status;
  }
}

export interface PackLoadOptions {
  signal?: AbortSignal;
  /** Override base URL path (defaults to `/packs`). */
  basePath?: string;
  /** Custom fetch implementation for tests or SSR wrappers. */
  fetchImpl?: typeof fetch;
  /** Validate JSON payloads against Zod schemas (default: `true`). */
  validate?: boolean;
  /** Bypass in-memory shard cache and refetch from network. */
  bypassCache?: boolean;
}

export interface StaleAsyncGuard {
  /** Advances and returns a new monotonic request token. */
  next: () => number;
  /** Returns true only if `token` matches the latest issued request. */
  isCurrent: (token: number) => boolean;
  /** Invalidates any previously issued tokens (call on unmount). */
  invalidate: () => void;
}

/**
 * Lightweight monotonic request-token guard preventing stale async responses
 * from overwriting newer state when users rapidly switch subjects/questions (`REG-003`).
 */
export function createStaleAsyncGuard(): StaleAsyncGuard {
  let latest = 0;
  return {
    next() {
      latest += 1;
      return latest;
    },
    isCurrent(token: number) {
      return token === latest;
    },
    invalidate() {
      latest += 1;
    },
  };
}

export type MaterialAccessResult =
  | {
      viewable: true;
      mode: 'LOCAL_DEV' | 'PUBLIC_R2';
      materialId: string;
      url: string;
      downloadUrl: string;
      reason: null;
      noteVi: string;
    }
  | {
      viewable: true;
      mode: 'LOCAL_CUSTOM_PDF';
      materialId: string;
      url: null;
      downloadUrl: null;
      reason: null;
      noteVi: string;
    }
  | {
      viewable: false;
      mode: 'RESTRICTED';
      materialId: string;
      url: null;
      downloadUrl: null;
      reason: PublicationStatus | 'MATERIALS_HOST_NOT_CONFIGURED';
      canonicalMaterialId?: string;
      noteVi: string;
    };

export type MaterialAccessInput = Pick<
  MaterialRecord,
  'materialId' | 'publicationStatus' | 'r2ObjectKey' | 'duplicateOf' | 'publicationNote'
> & {
  id?: string;
  subjectId?: SubjectId;
  piiStatus?: MaterialRecord['piiStatus'] | null;
};

export interface MaterialAccessEnv {
  isDev?: boolean;
  enableLocalMaterials?: string | boolean;
  materialsBaseUrl?: string;
  /** Optional subject-scoped catalog lookup enabling `DUPLICATE_ALIAS` canonical resolution in production. */
  materialsById?:
    | Readonly<Record<string, MaterialAccessInput>>
    | ReadonlyMap<string, MaterialAccessInput>;
}

const SHARD_SCHEMAS: {
  [K in PackShardName]: z.ZodType<PackShardTypeMap[K]>;
} = {
  manifest: SubjectManifestSchema,
  chapters: z.array(ChapterSchema),
  lessons: z.array(LessonSchema),
  questions: z.array(QuestionSchema),
  exams: z.array(OriginalExamSchema),
  cheatsheets: z.array(CheatSheetSchema),
  flashcards: z.array(FlashcardSchema),
  materials: z.array(MaterialRecordSchema),
  contexts: z.array(SharedContextSchema),
};

// Per-subject in-memory cache keyed by `${subjectId}::${shard}::${url}`.
const shardCache = new Map<SubjectId, Map<string, Promise<unknown>>>();

function getSubjectCache(subjectId: SubjectId): Map<string, Promise<unknown>> {
  let cache = shardCache.get(subjectId);
  if (!cache) {
    cache = new Map<string, Promise<unknown>>();
    shardCache.set(subjectId, cache);
  }
  return cache;
}

export function clearPackCache(subjectId?: SubjectId): void {
  if (subjectId) {
    shardCache.delete(subjectId);
  } else {
    shardCache.clear();
  }
}

function isAbortError(err: unknown): boolean {
  return (
    err instanceof DOMException && err.name === 'AbortError'
  ) || (
    err instanceof Error && err.name === 'AbortError'
  );
}

function raceWithAbort<T>(
  promise: Promise<T>,
  signal: AbortSignal | undefined,
  meta: { subjectId: string; shard: PackShardName; url: string },
): Promise<T> {
  if (!signal) return promise;
  if (signal.aborted) {
    return Promise.reject(
      new PackLoadError({
        code: 'ABORTED',
        subjectId: meta.subjectId,
        shard: meta.shard,
        url: meta.url,
        message: `Cancelled loading ${meta.subjectId}/${meta.shard}`,
        cause: signal.reason,
      }),
    );
  }

  return new Promise<T>((resolve, reject) => {
    const onAbort = () => {
      reject(
        new PackLoadError({
          code: 'ABORTED',
          subjectId: meta.subjectId,
          shard: meta.shard,
          url: meta.url,
          message: `Cancelled loading ${meta.subjectId}/${meta.shard}`,
          cause: signal.reason,
        }),
      );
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

function resolveShardUrl(
  subjectId: SubjectId,
  shard: PackShardName,
  basePath: string,
  explicitShardPath?: string,
): string {
  const cleanBase = basePath.replace(/\/+$/, '');
  if (explicitShardPath) {
    const trimmed = explicitShardPath.trim();
    if (trimmed.startsWith('/') && !trimmed.startsWith('//') && !trimmed.includes('..')) {
      return trimmed;
    }
    const cleanRel = trimmed.replace(/^\.?\//, '');
    if (!cleanRel.includes('..') && !cleanRel.includes('://')) {
      return `${cleanBase}/${subjectId}/${cleanRel}`;
    }
  }
  return `${cleanBase}/${subjectId}/${shard}.json`;
}

function assertValidSubjectId(subjectId: string, shard: PackShardName): SubjectId {
  const parsed = SubjectIdSchema.safeParse(subjectId);
  if (!parsed.success) {
    throw new PackLoadError({
      code: 'INVALID_SUBJECT',
      subjectId,
      shard,
      url: '',
      message: `Unknown subjectId "${subjectId}". Expected one of: ${SUBJECT_IDS.join(', ')}.`,
    });
  }
  return parsed.data;
}

/**
 * Lazily loads a single JSON shard for a subject (`/packs/${subjectId}/${shard}.json`),
 * caching in memory per subject while never poisoning the cache on caller-specific aborts.
 */
export async function loadSubjectShard<K extends PackShardName>(
  subjectIdInput: SubjectId,
  shard: K,
  options: PackLoadOptions = {},
  explicitShardPath?: string,
): Promise<PackShardTypeMap[K]> {
  const subjectId = assertValidSubjectId(subjectIdInput, shard);
  const basePath = options.basePath ?? '/packs';
  const url = resolveShardUrl(subjectId, shard, basePath, explicitShardPath);
  const validate = options.validate !== false;
  const fetchFn = options.fetchImpl ?? globalThis.fetch;

  if (options.signal?.aborted) {
    throw new PackLoadError({
      code: 'ABORTED',
      subjectId,
      shard,
      url,
      message: `Cancelled loading ${subjectId}/${shard}`,
      cause: options.signal.reason,
    });
  }

  const cacheKey = `${shard}::${url}::${validate ? 'v' : 'raw'}`;
  const subjectCache = getSubjectCache(subjectId);

  if (!options.bypassCache && !options.fetchImpl) {
    const cached = subjectCache.get(cacheKey);
    if (cached) {
      return raceWithAbort(cached as Promise<PackShardTypeMap[K]>, options.signal, {
        subjectId,
        shard,
        url,
      });
    }
  }

  const useSharedCache = !options.bypassCache && !options.fetchImpl;
  const loadPromise = (async (): Promise<PackShardTypeMap[K]> => {
    let response: Response;
    try {
      // Only forward caller signal directly to fetch when not populating the shared cache
      // (so one component unmounting doesn't abort a concurrent load for another caller).
      response = await fetchFn(url, {
        method: 'GET',
        headers: { Accept: 'application/json' },
        signal: useSharedCache ? undefined : options.signal,
      });
    } catch (err) {
      if (isAbortError(err)) {
        throw new PackLoadError({
          code: 'ABORTED',
          subjectId,
          shard,
          url,
          message: `Cancelled loading ${subjectId}/${shard}`,
          cause: err,
        });
      }
      throw new PackLoadError({
        code: 'NETWORK_ERROR',
        subjectId,
        shard,
        url,
        message: `Không thể tải ${url}: lỗi kết nối mạng.`,
        cause: err,
      });
    }

    if (!response.ok) {
      throw new PackLoadError({
        code: 'HTTP_ERROR',
        subjectId,
        shard,
        url,
        status: response.status,
        message: `Không thể tải ${url} (HTTP ${response.status}).`,
      });
    }

    let rawData: unknown;
    try {
      rawData = await response.json();
    } catch (err) {
      throw new PackLoadError({
        code: 'INVALID_JSON',
        subjectId,
        shard,
        url,
        message: `Dữ liệu JSON không hợp lệ tại ${url}.`,
        cause: err,
      });
    }

    if (!validate) {
      return rawData as PackShardTypeMap[K];
    }

    const schema = SHARD_SCHEMAS[shard];
    const parsed = schema.safeParse(rawData);
    if (!parsed.success) {
      const firstIssue = parsed.error.issues[0];
      const pathStr = firstIssue ? firstIssue.path.join('.') : '';
      throw new PackLoadError({
        code: 'SCHEMA_ERROR',
        subjectId,
        shard,
        url,
        message: `Sai cấu trúc schema tại ${url}${pathStr ? ` (${pathStr})` : ''}: ${firstIssue?.message ?? 'invalid payload'}`,
        cause: parsed.error,
      });
    }

    return parsed.data;
  })();

  if (useSharedCache) {
    subjectCache.set(cacheKey, loadPromise);
    loadPromise.catch(() => {
      if (subjectCache.get(cacheKey) === loadPromise) {
        subjectCache.delete(cacheKey);
      }
    });
  }

  return raceWithAbort(loadPromise, options.signal, { subjectId, shard, url });
}

/**
 * Lightweight manifest loader for the Multi-Subject Hub (`/`).
 * Fetches ONLY `/packs/${subjectId}/manifest.json` — never fetches PDFs or full question banks.
 */
export function loadSubjectManifest(
  subjectId: SubjectId,
  signalOrOptions?: AbortSignal | PackLoadOptions,
): Promise<SubjectManifest> {
  const opts: PackLoadOptions =
    signalOrOptions instanceof AbortSignal
      ? { signal: signalOrOptions }
      : (signalOrOptions ?? {});
  return loadSubjectShard(subjectId, 'manifest', opts);
}

/**
 * Loads all 3 subject manifests concurrently without failing the whole Hub
 * if one subject pack is temporarily unavailable.
 */
export async function loadAllSubjectManifests(
  options: PackLoadOptions = {},
): Promise<{
  manifests: Partial<Record<SubjectId, SubjectManifest>>;
  errors: Partial<Record<SubjectId, PackLoadError>>;
}> {
  const settled = await Promise.allSettled(
    SUBJECT_IDS.map((sid) => loadSubjectManifest(sid, options)),
  );
  const manifests: Partial<Record<SubjectId, SubjectManifest>> = {};
  const errors: Partial<Record<SubjectId, PackLoadError>> = {};

  SUBJECT_IDS.forEach((sid, idx) => {
    const item = settled[idx];
    if (!item) return;
    if (item.status === 'fulfilled') {
      manifests[sid] = item.value;
    } else if (item.reason instanceof PackLoadError) {
      errors[sid] = item.reason;
    } else {
      errors[sid] = new PackLoadError({
        code: 'NETWORK_ERROR',
        subjectId: sid,
        shard: 'manifest',
        url: `${(options.basePath ?? '/packs').replace(/\/+$/, '')}/${sid}/manifest.json`,
        message: String(item.reason),
        cause: item.reason,
      });
    }
  });

  return { manifests, errors };
}

/**
 * Loads a subject's manifest followed by all 8 content shards in parallel.
 */
export async function loadFullSubjectPack(
  subjectId: SubjectId,
  signalOrOptions?: AbortSignal | PackLoadOptions,
): Promise<SubjectPack> {
  const opts: PackLoadOptions =
    signalOrOptions instanceof AbortSignal
      ? { signal: signalOrOptions }
      : (signalOrOptions ?? {});

  const manifest = await loadSubjectManifest(subjectId, opts);
  const shards = manifest.shards;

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
    loadSubjectShard(subjectId, 'chapters', opts, shards.chapters),
    loadSubjectShard(subjectId, 'lessons', opts, shards.lessons),
    loadSubjectShard(subjectId, 'questions', opts, shards.questions),
    loadSubjectShard(subjectId, 'exams', opts, shards.exams),
    loadSubjectShard(subjectId, 'cheatsheets', opts, shards.cheatsheets),
    loadSubjectShard(subjectId, 'flashcards', opts, shards.flashcards),
    loadSubjectShard(subjectId, 'materials', opts, shards.materials),
    loadSubjectShard(subjectId, 'contexts', opts, shards.contexts),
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

function readDefaultEnv(): Required<
  Pick<MaterialAccessEnv, 'isDev' | 'enableLocalMaterials' | 'materialsBaseUrl'>
> {
  const metaEnv = (import.meta as unknown as { env?: Record<string, unknown> }).env ?? {};
  return {
    isDev: Boolean(metaEnv.DEV),
    enableLocalMaterials:
      typeof metaEnv.VITE_ENABLE_LOCAL_MATERIALS === 'string'
        ? metaEnv.VITE_ENABLE_LOCAL_MATERIALS
        : '',
    materialsBaseUrl:
      typeof metaEnv.VITE_MATERIALS_BASE_URL === 'string'
        ? metaEnv.VITE_MATERIALS_BASE_URL
        : '',
  };
}

function isSafeRelativeObjectKey(key: string): boolean {
  const trimmed = key.trim();
  if (!trimmed || trimmed.startsWith('/') || trimmed.includes('..') || trimmed.includes('\\')) {
    return false;
  }
  if (trimmed.includes('://') || trimmed.includes('\0')) {
    return false;
  }
  return true;
}

function isSafeBaseUrl(base: string): boolean {
  const trimmed = base.trim();
  if (!trimmed) return false;
  if (trimmed.startsWith('/') && !trimmed.startsWith('//')) return true;
  try {
    const u = new URL(trimmed);
    return u.protocol === 'https:' || u.protocol === 'http:';
  } catch {
    return false;
  }
}

const RESTRICTED_NOTES: Record<PublicationStatus, string> = {
  APPROVED_PUBLIC: 'Tài liệu đã duyệt công bố nhưng máy chủ lưu trữ PDF chưa được cấu hình.',
  APPROVED_OPEN_LICENSE:
    'Tài liệu có giấy phép mở nhưng máy chủ lưu trữ PDF chưa được cấu hình.',
  PENDING_OWNER_REVIEW:
    'Tài liệu đang chờ chủ sở hữu xác nhận quyền công bố công khai. Bạn vẫn có thể mở bản PDF cá nhân qua tính năng "Tải PDF cá nhân (lưu trên máy)".',
  HOLD_PRIVACY:
    'Tài liệu đang tạm giữ do phát hiện thông tin nhạy cảm (PII) cần kiểm tra/che mờ trước khi công bố.',
  REDACTION_REQUIRED:
    'Tài liệu cần biên tập/che mờ dữ liệu nhạy cảm trước khi phát hành công khai.',
  DUPLICATE_ALIAS:
    'Tệp này trùng khớp byte (SHA-256) với một tài liệu chính khác. Hãy mở tài liệu chính tương ứng.',
  LOCAL_ONLY: 'Tệp cá nhân chỉ lưu cục bộ trong IndexedDB trên trình duyệt của bạn.',
};

/**
 * Central publication-rights & URL resolver for original source materials.
 * - `LOCAL_ONLY`: read directly from browser IndexedDB (`customPdfs`).
 * - Dev / local preview (`import.meta.env.DEV` or `VITE_ENABLE_LOCAL_MATERIALS=true`,
 *   unless explicitly disabled with `'false'`): serves `/local-materials/:materialId`.
 * - Production: ONLY returns a public/R2 URL when `publicationStatus` is
 *   `APPROVED_PUBLIC` or `APPROVED_OPEN_LICENSE` AND `VITE_MATERIALS_BASE_URL`
 *   is configured. Never links unapproved PDFs to 404 endpoints.
 */
const ALLOWED_PUBLIC_PII_STATUSES = new Set<string>(['CLEAN', 'REDACTED_VERIFIED']);

export function resolveMaterialAccess(
  material: MaterialAccessInput,
  envOverride?: MaterialAccessEnv,
): MaterialAccessResult {
  const materialId = material.materialId || material.id || '';

  if (material.publicationStatus === 'LOCAL_ONLY') {
    if (
      material.piiStatus !== undefined &&
      material.piiStatus !== null &&
      !ALLOWED_PUBLIC_PII_STATUSES.has(material.piiStatus)
    ) {
      return {
        viewable: false,
        mode: 'RESTRICTED',
        materialId,
        url: null,
        downloadUrl: null,
        reason: 'LOCAL_ONLY',
        noteVi:
          'Tài liệu này chỉ lưu cục bộ và không phát hành trực tuyến để bảo vệ thông tin cá nhân.',
      };
    }
    return {
      viewable: true,
      mode: 'LOCAL_CUSTOM_PDF',
      materialId,
      url: null,
      downloadUrl: null,
      reason: null,
      noteVi: RESTRICTED_NOTES.LOCAL_ONLY,
    };
  }

  const defaults = readDefaultEnv();
  const isDev = envOverride?.isDev ?? defaults.isDev;
  const rawEnableLocal =
    envOverride?.enableLocalMaterials ?? defaults.enableLocalMaterials;
  const explicitlyDisabledLocal =
    rawEnableLocal === false || String(rawEnableLocal).toLowerCase() === 'false';
  const explicitlyEnabledLocal =
    rawEnableLocal === true || String(rawEnableLocal).toLowerCase() === 'true';

  const canUseLocalDev =
    !explicitlyDisabledLocal && (isDev || explicitlyEnabledLocal);

  const effectiveId =
    material.publicationStatus === 'DUPLICATE_ALIAS' && material.duplicateOf
      ? material.duplicateOf
      : materialId;

  if (canUseLocalDev) {
    const encodedId = encodeURIComponent(effectiveId);
    return {
      viewable: true,
      mode: 'LOCAL_DEV',
      materialId: effectiveId,
      url: `/local-materials/${encodedId}`,
      downloadUrl: `/local-materials/${encodedId}?download=1`,
      reason: null,
      noteVi:
        'Đang đọc trực tiếp từ thư mục tài liệu nguồn cục bộ (chỉ khả dụng trong môi trường local dev/preview).',
    };
  }

  if (material.publicationStatus === 'DUPLICATE_ALIAS') {
    const lookup = envOverride?.materialsById;
    if (lookup && material.duplicateOf) {
      const readEntry = (id: string): MaterialAccessInput | undefined =>
        lookup instanceof Map
          ? lookup.get(id)
          : (lookup as Readonly<Record<string, MaterialAccessInput>>)[id];
      const visited = new Set<string>([materialId]);
      let current: MaterialAccessInput = material;
      while (
        current.publicationStatus === 'DUPLICATE_ALIAS' &&
        current.duplicateOf &&
        !visited.has(current.duplicateOf)
      ) {
        visited.add(current.duplicateOf);
        const next = readEntry(current.duplicateOf);
        if (!next) break;
        if (material.subjectId && next.subjectId && next.subjectId !== material.subjectId) {
          break;
        }
        current = next;
      }
      if (current.publicationStatus !== 'DUPLICATE_ALIAS') {
        return resolveMaterialAccess(current, envOverride);
      }
    }
    return {
      viewable: false,
      mode: 'RESTRICTED',
      materialId,
      url: null,
      downloadUrl: null,
      reason: 'DUPLICATE_ALIAS',
      canonicalMaterialId: material.duplicateOf ?? undefined,
      noteVi: material.publicationNote ?? RESTRICTED_NOTES.DUPLICATE_ALIAS,
    };
  }

  const isApproved =
    material.publicationStatus === 'APPROVED_PUBLIC' ||
    material.publicationStatus === 'APPROVED_OPEN_LICENSE';

  if (!isApproved) {
    return {
      viewable: false,
      mode: 'RESTRICTED',
      materialId,
      url: null,
      downloadUrl: null,
      reason: material.publicationStatus,
      noteVi: material.publicationNote ?? RESTRICTED_NOTES[material.publicationStatus],
    };
  }

  if (!material.piiStatus || !ALLOWED_PUBLIC_PII_STATUSES.has(material.piiStatus)) {
    const piiReason: PublicationStatus =
      material.piiStatus === 'REDACTION_REQUIRED' ? 'REDACTION_REQUIRED' : 'HOLD_PRIVACY';
    return {
      viewable: false,
      mode: 'RESTRICTED',
      materialId,
      url: null,
      downloadUrl: null,
      reason: piiReason,
      noteVi: RESTRICTED_NOTES[piiReason],
    };
  }

  const baseUrl = (envOverride?.materialsBaseUrl ?? defaults.materialsBaseUrl).trim();
  const objectKey = material.r2ObjectKey?.trim() ?? '';

  if (!isSafeBaseUrl(baseUrl) || !isSafeRelativeObjectKey(objectKey)) {
    return {
      viewable: false,
      mode: 'RESTRICTED',
      materialId,
      url: null,
      downloadUrl: null,
      reason: 'MATERIALS_HOST_NOT_CONFIGURED',
      noteVi:
        'Tài liệu đã được phê duyệt nhưng chưa cấu hình địa chỉ lưu trữ PDF công khai (VITE_MATERIALS_BASE_URL) hoặc khóa đối tượng R2.',
    };
  }

  const cleanBase = baseUrl.replace(/\/+$/, '');
  const cleanKey = objectKey
    .split('/')
    .map((seg) => encodeURIComponent(seg))
    .join('/');
  const publicUrl = `${cleanBase}/${cleanKey}`;

  return {
    viewable: true,
    mode: 'PUBLIC_R2',
    materialId,
    url: publicUrl,
    downloadUrl: publicUrl,
    reason: null,
    noteVi: 'Tài liệu đã được duyệt phân phối công khai.',
  };
}
