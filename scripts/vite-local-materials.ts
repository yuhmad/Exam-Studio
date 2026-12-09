import fs from 'node:fs';
import path from 'node:path';
import type { IncomingMessage, ServerResponse } from 'node:http';
import type { Plugin } from 'vite';

export const ALLOWED_SOURCE_ROOTS = [
  'CNPM IT3180',
  'ML&DM IT3190',
  'PTTKHT IT3120',
] as const;

const MATERIAL_ID_PATTERN = /^[a-z0-9][a-z0-9-]{1,80}$/;

const MIME_BY_EXTENSION: Record<string, string> = {
  '.pdf': 'application/pdf',
  '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
  '.doc': 'application/msword',
  '.pptx': 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
  '.ppt': 'application/vnd.ms-powerpoint',
  '.xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
  '.xls': 'application/vnd.ms-excel',
  '.rtf': 'application/rtf',
  '.txt': 'text/plain; charset=utf-8',
  '.md': 'text/markdown; charset=utf-8',
  '.csv': 'text/csv; charset=utf-8',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.webp': 'image/webp',
  '.gif': 'image/gif',
  '.svg': 'image/svg+xml',
};

interface InventoryEntry {
  materialId: string;
  relativePath: string;
  originalFilename?: string;
  detectedMimeType?: string;
  extension?: string;
}

interface InventoryCache {
  mtimeMs: number;
  byId: Map<string, InventoryEntry>;
}

export interface ParsedByteRange {
  start: number;
  end: number;
}

export type RangeParseResult =
  | { kind: 'none' }
  | { kind: 'single'; range: ParsedByteRange }
  | { kind: 'ignore-multi' }
  | { kind: 'unsatisfiable' };

/**
 * Parse an HTTP `Range` header for single byte-range requests (RFC 9110 §14.1.2).
 * Supports `bytes=start-end`, `bytes=start-`, and `bytes=-suffix`.
 */
export function parseByteRange(
  rangeHeader: string | undefined,
  totalSize: number,
): RangeParseResult {
  if (!rangeHeader) return { kind: 'none' };
  const trimmed = rangeHeader.trim();
  if (!trimmed.toLowerCase().startsWith('bytes=')) {
    return { kind: 'none' };
  }
  const spec = trimmed.slice(6).trim();
  if (!spec) return { kind: 'unsatisfiable' };
  if (spec.includes(',')) {
    // Per RFC 9110, servers may ignore multi-range headers and return 200 OK.
    return { kind: 'ignore-multi' };
  }
  if (totalSize <= 0) {
    return { kind: 'unsatisfiable' };
  }

  const dashIdx = spec.indexOf('-');
  if (dashIdx === -1) return { kind: 'unsatisfiable' };

  const startStr = spec.slice(0, dashIdx).trim();
  const endStr = spec.slice(dashIdx + 1).trim();

  if (startStr === '' && endStr === '') {
    return { kind: 'unsatisfiable' };
  }

  // Suffix-byte-range: `bytes=-500` (last 500 bytes)
  if (startStr === '') {
    if (!/^\d+$/.test(endStr)) return { kind: 'unsatisfiable' };
    const suffixLength = Number(endStr);
    if (!Number.isSafeInteger(suffixLength) || suffixLength <= 0) {
      return { kind: 'unsatisfiable' };
    }
    const start = Math.max(0, totalSize - suffixLength);
    return { kind: 'single', range: { start, end: totalSize - 1 } };
  }

  if (!/^\d+$/.test(startStr)) return { kind: 'unsatisfiable' };
  const start = Number(startStr);
  if (!Number.isSafeInteger(start) || start < 0 || start >= totalSize) {
    return { kind: 'unsatisfiable' };
  }

  if (endStr === '') {
    return { kind: 'single', range: { start, end: totalSize - 1 } };
  }

  if (!/^\d+$/.test(endStr)) return { kind: 'unsatisfiable' };
  const requestedEnd = Number(endStr);
  if (!Number.isSafeInteger(requestedEnd) || requestedEnd < start) {
    return { kind: 'unsatisfiable' };
  }

  const end = Math.min(requestedEnd, totalSize - 1);
  return { kind: 'single', range: { start, end } };
}

function isAllowedRootSegment(segment: string): boolean {
  const nfc = segment.normalize('NFC');
  return (ALLOWED_SOURCE_ROOTS as readonly string[]).some(
    (root) => root.normalize('NFC') === nfc,
  );
}

/**
 * Safely resolve a workspace-relative path strictly inside one of the 3 read-only
 * raw subject directories. Rejects path traversal, null bytes, backslashes, and symlinks,
 * while tolerating macOS APFS NFD vs NFC Unicode differences on disk.
 */
export function resolveSafeMaterialPath(
  rootDir: string,
  relativePath: string,
): string | null {
  if (!relativePath || relativePath.includes('\0') || relativePath.includes('\\')) {
    return null;
  }

  const normalizedSlashes = relativePath.replace(/^\/+/, '');
  if (relativePath.startsWith('/') || path.isAbsolute(relativePath)) {
    return null;
  }

  const segments = normalizedSlashes.split('/');
  if (segments.length < 2) return null;

  for (const seg of segments) {
    if (!seg || seg === '.' || seg === '..') {
      return null;
    }
  }

  const firstSeg = segments[0];
  if (!firstSeg || !isAllowedRootSegment(firstSeg)) {
    return null;
  }

  const rootReal = safeRealpath(rootDir);
  if (!rootReal) return null;

  const allowedRootPath = path.join(rootReal, firstSeg);
  const allowedRootStat = safeLstat(allowedRootPath);
  if (!allowedRootStat || !allowedRootStat.isDirectory() || allowedRootStat.isSymbolicLink()) {
    return null;
  }
  const allowedRootReal = safeRealpath(allowedRootPath);
  if (!allowedRootReal) return null;

  // Walk segment-by-segment checking lstat (no symlinks) and matching exact/NFD/NFC names.
  let current = allowedRootReal;
  for (let i = 1; i < segments.length; i += 1) {
    const rawSeg = segments[i];
    if (!rawSeg) return null;

    const matchedPath = findChildNoSymlink(current, rawSeg);
    if (!matchedPath) return null;

    const st = safeLstat(matchedPath);
    if (!st || st.isSymbolicLink()) return null;

    const isLast = i === segments.length - 1;
    if (isLast && !st.isFile()) return null;
    if (!isLast && !st.isDirectory()) return null;

    current = matchedPath;
  }

  const finalReal = safeRealpath(current);
  if (!finalReal) return null;

  const expectedPrefix = allowedRootReal.endsWith(path.sep)
    ? allowedRootReal
    : `${allowedRootReal}${path.sep}`;
  if (!finalReal.startsWith(expectedPrefix)) {
    return null;
  }

  return finalReal;
}

function findChildNoSymlink(parentDir: string, targetSegment: string): string | null {
  const candidates = Array.from(
    new Set([targetSegment, targetSegment.normalize('NFD'), targetSegment.normalize('NFC')]),
  );

  for (const candidate of candidates) {
    const full = path.join(parentDir, candidate);
    const st = safeLstat(full);
    if (st && !st.isSymbolicLink()) {
      return full;
    }
  }

  // Fallback: scan directory entries and compare canonical NFC forms.
  let entries: string[];
  try {
    entries = fs.readdirSync(parentDir);
  } catch {
    return null;
  }
  const targetNfc = targetSegment.normalize('NFC');
  for (const entry of entries) {
    if (entry.normalize('NFC') === targetNfc) {
      const full = path.join(parentDir, entry);
      const st = safeLstat(full);
      if (st && !st.isSymbolicLink()) {
        return full;
      }
      return null;
    }
  }
  return null;
}

function safeLstat(target: string): fs.Stats | null {
  try {
    return fs.lstatSync(target);
  } catch {
    return null;
  }
}

function safeRealpath(target: string): string | null {
  try {
    return fs.realpathSync(target);
  } catch {
    return null;
  }
}

function buildContentDisposition(filename: string, asAttachment: boolean): string {
  const mode = asAttachment ? 'attachment' : 'inline';
  const base = path.basename(filename).normalize('NFC').replace(/[\r\n"]/g, '_');
  const asciiFallback = base
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/đ/g, 'd')
    .replace(/Đ/g, 'D')
    .replace(/[^\x20-\x7E]/g, '_')
    .replace(/[\\/;]/g, '_');
  const encoded = encodeURIComponent(base).replace(
    /['()*]/g,
    (ch) => `%${ch.charCodeAt(0).toString(16).toUpperCase()}`,
  );
  return `${mode}; filename="${asciiFallback || 'document'}"; filename*=UTF-8''${encoded}`;
}

function resolveMimeType(filePath: string, detectedMimeType?: string): string {
  if (
    detectedMimeType &&
    detectedMimeType.includes('/') &&
    detectedMimeType !== 'application/octet-stream' &&
    !detectedMimeType.includes('\r') &&
    !detectedMimeType.includes('\n')
  ) {
    return detectedMimeType;
  }
  const ext = path.extname(filePath).toLowerCase();
  return MIME_BY_EXTENSION[ext] ?? 'application/octet-stream';
}

function sendJson(res: ServerResponse, status: number, payload: Record<string, unknown>): void {
  res.statusCode = status;
  res.setHeader('Content-Type', 'application/json; charset=utf-8');
  res.setHeader('X-Content-Type-Options', 'nosniff');
  res.setHeader('Cache-Control', 'no-store');
  res.end(JSON.stringify(payload));
}

function loadInventoryLazy(
  inventoryPath: string,
  cacheRef: { current: InventoryCache | null },
): Map<string, InventoryEntry> | null {
  const st = safeLstat(inventoryPath);
  if (!st || !st.isFile()) {
    cacheRef.current = null;
    return null;
  }
  if (cacheRef.current && cacheRef.current.mtimeMs === st.mtimeMs) {
    return cacheRef.current.byId;
  }
  try {
    const raw = fs.readFileSync(inventoryPath, 'utf8');
    const parsed = JSON.parse(raw) as { files?: unknown; materials?: unknown };
    const list = Array.isArray(parsed.files)
      ? parsed.files
      : Array.isArray(parsed.materials)
        ? parsed.materials
        : [];
    const byId = new Map<string, InventoryEntry>();
    for (const item of list) {
      if (!item || typeof item !== 'object') continue;
      const rec = item as Record<string, unknown>;
      if (typeof rec.materialId === 'string' && typeof rec.relativePath === 'string') {
        byId.set(rec.materialId, {
          materialId: rec.materialId,
          relativePath: rec.relativePath,
          originalFilename:
            typeof rec.originalFilename === 'string' ? rec.originalFilename : undefined,
          detectedMimeType:
            typeof rec.detectedMimeType === 'string' ? rec.detectedMimeType : undefined,
          extension: typeof rec.extension === 'string' ? rec.extension : undefined,
        });
      }
    }
    cacheRef.current = { mtimeMs: st.mtimeMs, byId };
    return byId;
  } catch {
    return null;
  }
}

export interface LocalMaterialsMiddlewareOptions {
  inventoryRelativePath?: string;
  /**
   * Direct `/local-materials/by-path/...` lookup bypasses the `materialId` inventory
   * whitelist and is disabled by default unless explicitly opted in.
   */
  allowByPath?: boolean;
}

export function createLocalMaterialsMiddleware(
  rootDir: string,
  inventoryOrOptions: string | LocalMaterialsMiddlewareOptions = 'docs/audit/SOURCE-INVENTORY.json',
): (req: IncomingMessage, res: ServerResponse, next: () => void) => void {
  const opts: LocalMaterialsMiddlewareOptions =
    typeof inventoryOrOptions === 'string'
      ? { inventoryRelativePath: inventoryOrOptions }
      : inventoryOrOptions;
  const inventoryPath = path.resolve(
    rootDir,
    opts.inventoryRelativePath ?? 'docs/audit/SOURCE-INVENTORY.json',
  );
  const allowByPath =
    opts.allowByPath === true ||
    String(process.env.VITE_ALLOW_LOCAL_MATERIALS_BY_PATH ?? '').toLowerCase() === 'true';
  const cacheRef: { current: InventoryCache | null } = { current: null };
  const prefix = '/local-materials/';

  return (req, res, next) => {
    const rawUrl = req.url;
    if (!rawUrl || !rawUrl.startsWith(prefix)) {
      next();
      return;
    }

    const method = (req.method ?? 'GET').toUpperCase();
    if (method !== 'GET' && method !== 'HEAD') {
      res.setHeader('Allow', 'GET, HEAD');
      sendJson(res, 405, { error: 'Method Not Allowed' });
      return;
    }

    let parsedUrl: URL;
    try {
      parsedUrl = new URL(rawUrl, 'http://localhost');
    } catch {
      sendJson(res, 400, { error: 'Malformed URL' });
      return;
    }

    const tail = parsedUrl.pathname.slice(prefix.length);
    if (!tail) {
      sendJson(res, 404, { error: 'Material identifier required' });
      return;
    }

    const asAttachment = parsedUrl.searchParams.get('download') === '1';
    let targetRelPath: string | null = null;
    let displayFilename = '';
    let detectedMime: string | undefined;

    if (tail.startsWith('by-path/')) {
      if (!allowByPath) {
        sendJson(res, 403, {
          error: 'Direct path lookup is disabled; request materials by materialId.',
        });
        return;
      }
      const encodedRel = tail.slice('by-path/'.length);
      try {
        // Reject raw encoded traversal markers (`%2e%2e`, `%2f` weirdness, `%5c`).
        const decoded = encodedRel
          .split('/')
          .map((seg) => decodeURIComponent(seg))
          .join('/');
        targetRelPath = decoded;
        displayFilename = path.basename(decoded);
      } catch {
        sendJson(res, 400, { error: 'Invalid percent-encoding in material path' });
        return;
      }
    } else {
      const materialId = tail.replace(/\/+$/, '');
      if (materialId.includes('/') || !MATERIAL_ID_PATTERN.test(materialId)) {
        sendJson(res, 400, { error: 'Invalid materialId format' });
        return;
      }
      const inventory = loadInventoryLazy(inventoryPath, cacheRef);
      if (!inventory) {
        sendJson(res, 404, {
          error: 'Source inventory unavailable',
          detail: 'docs/audit/SOURCE-INVENTORY.json has not been generated yet.',
        });
        return;
      }
      const entry = inventory.get(materialId);
      if (!entry) {
        sendJson(res, 404, { error: 'Material not found', materialId });
        return;
      }
      targetRelPath = entry.relativePath;
      displayFilename = entry.originalFilename ?? path.basename(entry.relativePath);
      detectedMime = entry.detectedMimeType;
    }

    const resolved = resolveSafeMaterialPath(rootDir, targetRelPath);
    if (!resolved) {
      sendJson(res, 404, { error: 'Material file not found or outside allowed directories' });
      return;
    }

    let stat: fs.Stats;
    try {
      stat = fs.statSync(resolved);
    } catch {
      sendJson(res, 404, { error: 'Material file unreadable' });
      return;
    }
    if (!stat.isFile()) {
      sendJson(res, 404, { error: 'Material path is not a regular file' });
      return;
    }

    const totalSize = stat.size;
    const contentType = resolveMimeType(resolved, detectedMime);
    const etag = `W/"${totalSize}-${Math.trunc(stat.mtimeMs)}"`;

    res.setHeader('Content-Type', contentType);
    res.setHeader('Accept-Ranges', 'bytes');
    res.setHeader('Content-Disposition', buildContentDisposition(displayFilename || resolved, asAttachment));
    res.setHeader('X-Content-Type-Options', 'nosniff');
    res.setHeader('Cache-Control', 'private, no-cache');
    res.setHeader('ETag', etag);
    res.setHeader('Last-Modified', stat.mtime.toUTCString());

    const rangeHeader = typeof req.headers.range === 'string' ? req.headers.range : undefined;
    const rangeResult = parseByteRange(rangeHeader, totalSize);

    if (rangeResult.kind === 'unsatisfiable') {
      res.statusCode = 416;
      res.setHeader('Content-Range', `bytes */${totalSize}`);
      res.setHeader('Content-Length', '0');
      res.end();
      return;
    }

    if (rangeResult.kind === 'single') {
      const { start, end } = rangeResult.range;
      const chunkSize = end - start + 1;
      res.statusCode = 206;
      res.setHeader('Content-Range', `bytes ${start}-${end}/${totalSize}`);
      res.setHeader('Content-Length', String(chunkSize));
      if (method === 'HEAD') {
        res.end();
        return;
      }
      streamFile(resolved, { start, end }, res);
      return;
    }

    res.statusCode = 200;
    res.setHeader('Content-Length', String(totalSize));
    if (method === 'HEAD' || totalSize === 0) {
      res.end();
      return;
    }
    streamFile(resolved, undefined, res);
  };
}

function streamFile(
  filePath: string,
  range: { start: number; end: number } | undefined,
  res: ServerResponse,
): void {
  const stream = range
    ? fs.createReadStream(filePath, { start: range.start, end: range.end })
    : fs.createReadStream(filePath);

  const cleanup = () => {
    if (!stream.destroyed) {
      stream.destroy();
    }
  };

  res.once('close', cleanup);
  stream.once('error', () => {
    cleanup();
    if (!res.headersSent) {
      res.statusCode = 500;
      res.end();
    } else if (!res.writableEnded) {
      res.end();
    }
  });
  stream.pipe(res);
}

/**
 * Vite dev & local preview plugin serving `/local-materials/:materialId` (and
 * `/local-materials/by-path/...`) directly from the 3 strictly read-only source
 * directories with HTTP 206 Range support. Never copies raw PDFs into `dist/`.
 */
export function localMaterialsPlugin(options?: {
  rootDir?: string;
  allowByPath?: boolean;
}): Plugin {
  let rootDir = options?.rootDir ?? process.cwd();
  let envDisabled =
    String(process.env.VITE_ENABLE_LOCAL_MATERIALS ?? '').toLowerCase() === 'false';

  const makeMiddleware = () =>
    createLocalMaterialsMiddleware(rootDir, { allowByPath: options?.allowByPath });

  return {
    name: 'exam-studio-local-materials',
    configResolved(config) {
      rootDir = options?.rootDir ?? config.root;
      const resolvedFlag =
        process.env.VITE_ENABLE_LOCAL_MATERIALS ?? config.env?.VITE_ENABLE_LOCAL_MATERIALS;
      envDisabled = String(resolvedFlag ?? '').toLowerCase() === 'false';
    },
    configureServer(server) {
      if (envDisabled) return;
      server.middlewares.use(makeMiddleware());
    },
    configurePreviewServer(server) {
      if (
        envDisabled ||
        String(process.env.VITE_ENABLE_LOCAL_MATERIALS ?? '').toLowerCase() === 'false'
      ) {
        return;
      }
      server.middlewares.use(makeMiddleware());
    },
  };
}
