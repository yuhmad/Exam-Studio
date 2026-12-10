#!/usr/bin/env node
/**
 * Exam Studio v1.1.0 — Production `dist/` Hygiene & Cloudflare Static Assets Gate Checker
 *
 * Pure Node ESM (zero external dependencies). Read-only inspection of `./dist`
 * ensuring zero unapproved raw materials, unredacted HOLD_PRIVACY PDFs, secrets,
 * OCR caches, local paths, or policy-violating assets can ship to Cloudflare Workers
 * Static Assets. Never echoes raw PII or secret values (redacts match previews).
 *
 * When `--allow-approved-materials` is enabled (Option B+):
 *   - Every `.pdf` in `dist/` MUST sit at `materials/<subject>/<materialId>-<sha8>.pdf`,
 *     start with `%PDF-`, be `<= 25 MiB`, and match `docs/evidence/PUBLIC-ASSET-MANIFEST.json`
 *     by `objectKey`, `bytes`, and full 64-char SHA-256 (matching `<sha8>` filename suffix).
 *   - Cross-checks each entry against `docs/content/PUBLICATION-MANIFEST.json` (dual allowlist:
 *     `APPROVED_PUBLIC` | `APPROVED_OPEN_LICENSE` AND `CLEAN` | `REDACTED_VERIFIED`).
 *   - Rejects ANY PDF in `dist/` whose SHA-256 matches ANY raw unredacted `HOLD_PRIVACY`,
 *     `REDACTION_REQUIRED`, or `LOCAL_ONLY` source digest — even if renamed!
 *   - For `REDACTED_VERIFIED` / derivative entries, enforces `diskSha !== rawSourceSha`
 *     and (when declared) `diskSha === manifest.sanitizedSha256`.
 *   - Ensures every PDF listed in `PUBLIC-ASSET-MANIFEST.json` exists in `dist/`.
 *
 * Usage:
 *   node scripts/check-dist-hygiene.mjs
 *   node scripts/check-dist-hygiene.mjs --dir dist --json
 *   node scripts/check-dist-hygiene.mjs --allow-approved-materials [--public-manifest docs/evidence/PUBLIC-ASSET-MANIFEST.json]
 */

import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import process from 'node:process';

const MAX_FILE_BYTES = 25 * 1024 * 1024; // 25 MiB (Cloudflare Workers Static Assets limit)
const FREE_MAX_FILES = 20_000;
const PAID_MAX_FILES = 100_000;

const ALLOWED_PUBLICATION_STATUSES = new Set(['APPROVED_PUBLIC', 'APPROVED_OPEN_LICENSE']);
const ALLOWED_PII_STATUSES = new Set(['CLEAN', 'REDACTED_VERIFIED']);
const ALLOWED_SUBJECT_IDS = new Set(['it3190', 'it3180', 'it3120', 'it3100']);
const SHA256_RE = /^[a-f0-9]{64}$/;
const STAGED_PDF_KEY_RE =
  /^materials\/(it3190|it3180|it3120|it3100)\/(it3(?:190|180|120|100)-mat-\d{3})-([a-f0-9]{8})\.pdf$/;

const FORBIDDEN_EXTENSIONS = new Set([
  '.docx',
  '.doc',
  '.pptx',
  '.ppt',
  '.xlsx',
  '.xls',
  '.zip',
  '.rar',
  '.7z',
  '.tar',
  '.gz',
  '.env',
  '.pem',
  '.key',
  '.p12',
  '.pfx',
  '.sqlite',
  '.db',
  '.log',
  '.map',
]);

const FORBIDDEN_BASENAMES = new Set(['.ds_store', 'thumbs.db']);
const FORBIDDEN_DIRS = [
  'local-materials',
  'materials-local',
  '.sanitized-materials',
  '.work',
  '.extracted',
  '.wrangler',
];

const TEXT_EXTENSIONS = new Set(['.html', '.js', '.mjs', '.css', '.json', '.svg', '']);
const ALLOWED_EMAIL_DOMAINS = new Set([
  'example.com',
  'example.org',
  'example.net',
  'test.com',
  'localhost',
]);

const LOCAL_PATH_PATTERNS = [
  /\/Users\/[^\s"'<>]+/,
  /\/Volumes\/[^\s"'<>]+/,
  /C:\\Users\\[^\s"'<>]+/i,
  /content_completion_swarm/,
  /\.sanitized-materials\//,
  /Web ôn thi/,
  /Web o\u0302n thi/,
];

const SECRET_PATTERNS = [
  { name: 'github_classic_pat', re: /\bghp_[A-Za-z0-9]{20,}\b/ },
  { name: 'github_fine_pat', re: /\bgithub_pat_[A-Za-z0-9_]{20,}\b/ },
  { name: 'aws_access_key', re: /\bAKIA[0-9A-Z]{16}\b/ },
  { name: 'google_api_key', re: /\bAIza[0-9A-Za-z_-]{30,}\b/ },
  { name: 'private_key_pem', re: /-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----/ },
  { name: 'cf_token_assign', re: /\bCLOUDFLARE_API_TOKEN\s*=\s*["']?[A-Za-z0-9_-]{20,}/ },
  { name: 'studocu_fingerprint', re: /\blOMoARcPSD\b/i },
];

const RAW_DIR_RE = /CNPM IT3180|ML&DM IT3190|PTTKHT IT3120|OOP IT3100/;
const EMAIL_RE = /[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})/g;
const ID8_RE = /(?<!\d)(20[0-2]\d{5})(?!\d)/g;
const MATERIALS_BASE_URL_INJECTED_RE =
  /\bVITE_MATERIALS_BASE_URL\s*:\s*["'](\/(?!\/)[^"'\\]*|https?:\/\/[^"'\\]+)["']/;
const LOCAL_MATERIALS_ENABLED_RE = /\bVITE_ENABLE_LOCAL_MATERIALS\s*:\s*["']true["']/i;

function parseArgs(argv) {
  const opts = {
    dir: 'dist',
    manifest: 'docs/content/PUBLICATION-MANIFEST.json',
    publicManifest: 'docs/evidence/PUBLIC-ASSET-MANIFEST.json',
    subjects: [],
    allowApprovedMaterials: false,
    json: false,
  };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === '--dir' && argv[i + 1]) opts.dir = argv[++i];
    else if (arg === '--manifest' && argv[i + 1]) opts.manifest = argv[++i];
    else if (arg === '--public-manifest' && argv[i + 1]) opts.publicManifest = argv[++i];
    else if (arg === '--subject' && argv[i + 1]) {
      const parts = argv[++i]
        .split(',')
        .map((s) => s.trim().toLowerCase())
        .filter(Boolean);
      opts.subjects.push(...parts);
    } else if (arg === '--allow-approved-materials') opts.allowApprovedMaterials = true;
    else if (arg === '--json') opts.json = true;
    else {
      console.error(`Unknown argument: ${arg}`);
      process.exit(2);
    }
  }
  for (const s of opts.subjects) {
    if (!ALLOWED_SUBJECT_IDS.has(s)) {
      console.error(`Unknown subject "${s}". Allowed: ${[...ALLOWED_SUBJECT_IDS].join(', ')}`);
      process.exit(2);
    }
  }
  return opts;
}

function isLikelyDateOrAcademicYear(val) {
  const y = Number(val.slice(0, 4));
  const m = Number(val.slice(4, 6));
  const d = Number(val.slice(6, 8));
  const y2 = Number(val.slice(4, 8));
  if (y2 === y + 1) return true;
  return y >= 1990 && m >= 1 && m <= 12 && d >= 1 && d <= 31;
}

function hasPdfMagicHeader(filePath) {
  const fd = fs.openSync(filePath, 'r');
  try {
    const buf = Buffer.alloc(5);
    return fs.readSync(fd, buf, 0, 5, 0) === 5 && buf.toString('ascii') === '%PDF-';
  } finally {
    fs.closeSync(fd);
  }
}

function sha256File(filePath) {
  const hash = crypto.createHash('sha256');
  const fd = fs.openSync(filePath, 'r');
  try {
    const buf = Buffer.alloc(1024 * 1024);
    let read;
    while ((read = fs.readSync(fd, buf, 0, buf.length, null)) > 0) {
      hash.update(read === buf.length ? buf : buf.subarray(0, read));
    }
  } finally {
    fs.closeSync(fd);
  }
  return hash.digest('hex');
}

function loadPublicationManifest(manifestAbs) {
  const byId = new Map();
  const forbiddenRawShas = new Map(); // sha256 -> reason
  if (!fs.existsSync(manifestAbs)) return { byId, forbiddenRawShas, exists: false };
  const parsed = JSON.parse(fs.readFileSync(manifestAbs, 'utf8'));
  const materials = Array.isArray(parsed.materials) ? parsed.materials : [];
  for (const m of materials) {
    byId.set(m.materialId, m);
    const rawSha = typeof m.sha256 === 'string' ? m.sha256.trim().toLowerCase() : '';
    if (!SHA256_RE.test(rawSha)) continue;
    const isUnsafeRaw =
      m.publicationStatus === 'HOLD_PRIVACY' ||
      m.publicationStatus === 'REDACTION_REQUIRED' ||
      m.publicationStatus === 'LOCAL_ONLY' ||
      m.piiStatus === 'REDACTION_REQUIRED' ||
      m.piiStatus === 'REDACTED_VERIFIED' ||
      Boolean(m.sanitizedAssetPath || m.sanitizedSha256);
    if (isUnsafeRaw) {
      forbiddenRawShas.set(rawSha, `${m.materialId} (${m.publicationStatus}/${m.piiStatus})`);
    }
  }
  return { byId, forbiddenRawShas, exists: true };
}

function loadPublicAssetManifest(publicManifestAbs, failures) {
  const byObjectKey = new Map();
  if (!fs.existsSync(publicManifestAbs)) {
    return { byObjectKey, exists: false };
  }
  const rawText = fs.readFileSync(publicManifestAbs, 'utf8');
  for (const re of LOCAL_PATH_PATTERNS) {
    if (re.test(rawText)) {
      failures.push('PUBLIC-ASSET-MANIFEST.json leaks a local filesystem path marker.');
      break;
    }
  }
  if (RAW_DIR_RE.test(rawText)) {
    failures.push('PUBLIC-ASSET-MANIFEST.json leaks a raw workspace subject folder prefix.');
  }
  const parsed = JSON.parse(rawText);
  const assets = Array.isArray(parsed.assets) ? parsed.assets : [];
  for (const a of assets) {
    const key = String(a.objectKey ?? '').trim();
    if (!key) {
      failures.push(`PUBLIC-ASSET-MANIFEST.json entry missing objectKey (${String(a.materialId)}).`);
      continue;
    }
    if (byObjectKey.has(key)) {
      failures.push(`PUBLIC-ASSET-MANIFEST.json duplicate objectKey: ${key}`);
      continue;
    }
    byObjectKey.set(key, a);
  }
  return { byObjectKey, exists: true };
}

function main() {
  const opts = parseArgs(process.argv.slice(2));
  const cwd = process.cwd();
  const distAbs = path.resolve(cwd, opts.dir);
  const failures = [];
  const warnings = [];

  if (!fs.existsSync(distAbs) || !fs.statSync(distAbs).isDirectory()) {
    console.error(`[check-dist-hygiene] FAIL: directory "${opts.dir}" not found.`);
    process.exit(1);
  }

  for (const forbiddenDir of FORBIDDEN_DIRS) {
    if (fs.existsSync(path.join(distAbs, forbiddenDir))) {
      failures.push(`Forbidden directory present in dist: ${forbiddenDir}/`);
    }
  }

  const headersPath = path.join(distAbs, '_headers');
  if (!fs.existsSync(headersPath)) {
    failures.push('Missing required dist/_headers security & caching file.');
  } else {
    const hdr = fs.readFileSync(headersPath, 'utf8');
    if (!hdr.includes('X-Content-Type-Options: nosniff')) {
      failures.push('dist/_headers missing `X-Content-Type-Options: nosniff`.');
    }
    if (!hdr.includes('/packs/*')) {
      failures.push('dist/_headers missing `/packs/*` cache header block.');
    }
    if (!hdr.includes('/materials/*')) {
      warnings.push('dist/_headers missing `/materials/*` block (rebuild after updating public/_headers).');
    }
  }

  const assetsIgnorePath = path.join(distAbs, '.assetsignore');
  if (!fs.existsSync(assetsIgnorePath)) {
    warnings.push('dist/.assetsignore not yet present (rebuild after adding public/.assetsignore).');
  }

  const pubManifestState = opts.allowApprovedMaterials
    ? loadPublicAssetManifest(path.resolve(cwd, opts.publicManifest), failures)
    : { byObjectKey: new Map(), exists: false };
  const srcManifestState = opts.allowApprovedMaterials
    ? loadPublicationManifest(path.resolve(cwd, opts.manifest))
    : { byId: new Map(), forbiddenRawShas: new Map(), exists: false };

  if (opts.allowApprovedMaterials && !srcManifestState.exists) {
    failures.push(`Missing publication manifest required for verification: ${opts.manifest}`);
  }
  if (opts.allowApprovedMaterials && !pubManifestState.exists) {
    failures.push(`Missing PUBLIC-ASSET-MANIFEST.json required for --allow-approved-materials: ${opts.publicManifest}`);
  }

  let fileCount = 0;
  let totalBytes = 0;
  let maxFile = { rel: null, bytes: 0 };
  let approvedPdfCount = 0;
  let packLoaderChunkRel = null;
  let materialsBaseUrlInjected = false;
  const seenApprovedKeys = new Set();
  const seenApprovedMaterialIds = new Set();

  function walk(dir) {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, entry.name);
      const rel = path.relative(distAbs, full).split(path.sep).join('/');
      if (entry.isSymbolicLink()) {
        failures.push(`Symlink forbidden in dist: ${rel}`);
        continue;
      }
      if (entry.isDirectory()) {
        if (FORBIDDEN_DIRS.includes(entry.name)) {
          failures.push(`Forbidden nested directory in dist: ${rel}/`);
          continue;
        }
        walk(full);
        continue;
      }
      if (!entry.isFile()) continue;

      fileCount += 1;
      const bytes = fs.statSync(full).size;
      totalBytes += bytes;
      if (bytes > maxFile.bytes) {
        maxFile = { rel, bytes };
      }

      const lowerName = entry.name.toLowerCase();
      const ext = path.extname(lowerName);

      if (FORBIDDEN_BASENAMES.has(lowerName) || lowerName.startsWith('.env')) {
        failures.push(`Forbidden file in dist: ${rel}`);
        continue;
      }
      if (FORBIDDEN_EXTENSIONS.has(ext)) {
        failures.push(`Forbidden file extension (${ext}) in dist: ${rel}`);
        continue;
      }
      if (bytes > MAX_FILE_BYTES) {
        failures.push(`Asset exceeds 25 MiB Cloudflare limit: ${rel} (${bytes} B)`);
      }

      if (ext === '.pdf') {
        if (!opts.allowApprovedMaterials) {
          failures.push(`Unapproved PDF in dist (pass --allow-approved-materials only for Option B+): ${rel}`);
          continue;
        }
        if (!pubManifestState.exists) {
          failures.push(`PDF found in dist (${rel}) but PUBLIC-ASSET-MANIFEST.json is missing (${opts.publicManifest}).`);
          continue;
        }
        const keyMatch = STAGED_PDF_KEY_RE.exec(rel);
        if (!keyMatch) {
          failures.push(`PDF path does not match ASCII content-addressed pattern: ${rel}`);
          continue;
        }
        const [, keySubject, keyMaterialId, keySha8] = keyMatch;
        const pubEntry = pubManifestState.byObjectKey.get(rel);
        if (!pubEntry) {
          failures.push(`PDF in dist is not listed in PUBLIC-ASSET-MANIFEST.json: ${rel}`);
          continue;
        }
        if (pubEntry.materialId !== keyMaterialId || pubEntry.subjectId !== keySubject) {
          failures.push(`PDF path metadata mismatch for ${rel}.`);
          continue;
        }
        if (!hasPdfMagicHeader(full)) {
          failures.push(`Staged PDF failed %PDF- magic header check: ${rel}`);
          continue;
        }
        const diskSha = sha256File(full);
        const forbiddenOrigin = srcManifestState.forbiddenRawShas.get(diskSha);
        if (forbiddenOrigin) {
          failures.push(
            `CRITICAL: PDF in dist (${rel}) matches RAW unredacted/restricted source SHA-256 of ${forbiddenOrigin}!`,
          );
          continue;
        }
        const expectedPubSha = String(pubEntry.sha256 ?? '').toLowerCase();
        if (!SHA256_RE.test(expectedPubSha) || diskSha !== expectedPubSha) {
          failures.push(`PDF SHA-256 mismatch vs PUBLIC-ASSET-MANIFEST.json: ${rel}`);
          continue;
        }
        if (diskSha.slice(0, 8) !== keySha8) {
          failures.push(`PDF filename <sha8> suffix does not match content SHA-256: ${rel}`);
          continue;
        }
        if (typeof pubEntry.bytes === 'number' && bytes !== pubEntry.bytes) {
          failures.push(`PDF byte size mismatch for ${rel} (disk=${bytes} manifest=${pubEntry.bytes}).`);
          continue;
        }
        const srcEntry = srcManifestState.byId.get(pubEntry.materialId);
        if (!srcEntry) {
          failures.push(`PDF materialId not found in PUBLICATION-MANIFEST.json: ${pubEntry.materialId}`);
          continue;
        }
        if (!ALLOWED_PUBLICATION_STATUSES.has(srcEntry.publicationStatus)) {
          failures.push(
            `PDF ${rel} blocked by PUBLICATION-MANIFEST publicationStatus=${String(srcEntry.publicationStatus)}.`,
          );
          continue;
        }
        if (!ALLOWED_PII_STATUSES.has(srcEntry.piiStatus)) {
          failures.push(
            `PDF ${rel} blocked by PUBLICATION-MANIFEST piiStatus=${String(srcEntry.piiStatus)}.`,
          );
          continue;
        }
        const rawSha = typeof srcEntry.sha256 === 'string' ? srcEntry.sha256.trim().toLowerCase() : '';
        const sanitizedSha =
          typeof srcEntry.sanitizedSha256 === 'string'
            ? srcEntry.sanitizedSha256.trim().toLowerCase()
            : '';
        if (srcEntry.piiStatus === 'REDACTED_VERIFIED' || pubEntry.sourceKind !== 'raw_clean') {
          if (rawSha && diskSha === rawSha) {
            failures.push(`CRITICAL: derivative/redacted PDF ${rel} matches raw unredacted SHA-256!`);
            continue;
          }
          if (srcEntry.piiStatus === 'REDACTED_VERIFIED' && (!SHA256_RE.test(sanitizedSha) || diskSha !== sanitizedSha)) {
            failures.push(`REDACTED_VERIFIED PDF ${rel} does not match manifest sanitizedSha256.`);
            continue;
          }
          if (sanitizedSha && diskSha !== sanitizedSha) {
            failures.push(`Derivative PDF ${rel} does not match manifest sanitizedSha256.`);
            continue;
          }
        } else if (rawSha && diskSha !== rawSha) {
          failures.push(`raw_clean PDF ${rel} SHA-256 does not match manifest raw sha256.`);
          continue;
        }
        seenApprovedKeys.add(rel);
        seenApprovedMaterialIds.add(pubEntry.materialId);
        approvedPdfCount += 1;
        continue;
      }

      if (TEXT_EXTENSIONS.has(ext) && entry.name !== '.assetsignore') {
        const text = fs.readFileSync(full, 'utf8');
        for (const re of LOCAL_PATH_PATTERNS) {
          if (re.test(text)) {
            failures.push(`Local filesystem path marker detected in ${rel}`);
            break;
          }
        }
        for (const sig of SECRET_PATTERNS) {
          if (sig.re.test(text)) {
            failures.push(`Sensitive signature (${sig.name}) detected in ${rel}`);
          }
        }
        if ((ext === '.html' || ext === '.js') && RAW_DIR_RE.test(text)) {
          failures.push(`Raw source directory literal found in executable bundle: ${rel}`);
        }
        if (
          opts.allowApprovedMaterials &&
          ext === '.js' &&
          rel.startsWith('assets/') &&
          text.includes('MATERIALS_HOST_NOT_CONFIGURED')
        ) {
          packLoaderChunkRel = rel;
          if (MATERIALS_BASE_URL_INJECTED_RE.test(text)) {
            materialsBaseUrlInjected = true;
          }
          if (LOCAL_MATERIALS_ENABLED_RE.test(text)) {
            failures.push(
              `Built bundle (${rel}) has VITE_ENABLE_LOCAL_MATERIALS="true" during --allow-approved-materials check.`,
            );
          }
        }
        if (ext === '.json' || ext === '.html') {
          EMAIL_RE.lastIndex = 0;
          let m;
          const badDomains = new Set();
          while ((m = EMAIL_RE.exec(text)) !== null) {
            const dom = m[1].toLowerCase();
            if (!ALLOWED_EMAIL_DOMAINS.has(dom)) badDomains.add(dom);
          }
          if (badDomains.size > 0) {
            failures.push(`Possible raw email domain(s) in ${rel}: ${[...badDomains].join(', ')}`);
          }

          ID8_RE.lastIndex = 0;
          let idHits = 0;
          while ((m = ID8_RE.exec(text)) !== null) {
            if (isLikelyDateOrAcademicYear(m[1])) continue;
            // Exclude numeric JSON file-size metadata fields (e.g. `"sizeBytes": 20100736`)
            if (ext === '.json') {
              const prefix = text.slice(Math.max(0, m.index - 24), m.index);
              if (/"(?:sizeBytes|bytes|fileSize)"\s*:\s*$/.test(prefix)) continue;
            }
            idHits += 1;
          }
          if (idHits > 0) {
            failures.push(`Possible 8-digit student ID candidate(s) in ${rel}: count=${idHits}`);
          }
        }
      }
    }
  }

  walk(distAbs);

  let expectedApprovedPublicCount = 0;
  if (opts.allowApprovedMaterials && pubManifestState.exists) {
    for (const expectedKey of pubManifestState.byObjectKey.keys()) {
      if (!seenApprovedKeys.has(expectedKey)) {
        failures.push(`Missing staged PDF declared in PUBLIC-ASSET-MANIFEST.json: ${expectedKey}`);
      }
    }
  }

  if (opts.allowApprovedMaterials && srcManifestState.exists) {
    const subjectFilter = opts.subjects.length > 0 ? new Set(opts.subjects) : null;
    for (const srcEntry of srcManifestState.byId.values()) {
      if (subjectFilter && !subjectFilter.has(srcEntry.subjectId)) continue;
      const isAlias =
        srcEntry.publicationStatus === 'DUPLICATE_ALIAS' || Boolean(srcEntry.duplicateOf);
      const isReplaced =
        Boolean(srcEntry.replacedBy) ||
        srcEntry.publicationStatus === 'REPLACED' ||
        srcEntry.disposition === 'REPLACED';
      if (isAlias || isReplaced) continue;
      if (!ALLOWED_PUBLICATION_STATUSES.has(srcEntry.publicationStatus)) continue;
      expectedApprovedPublicCount += 1;
      if (!ALLOWED_PII_STATUSES.has(srcEntry.piiStatus)) {
        failures.push(
          `APPROVED material ${srcEntry.materialId} has non-allowlisted piiStatus=${String(srcEntry.piiStatus)}.`,
        );
        continue;
      }
      if (!seenApprovedMaterialIds.has(srcEntry.materialId)) {
        failures.push(
          `Missing APPROVED_PUBLIC PDF in dist/materials/ for ${srcEntry.materialId} (expected key: ${String(srcEntry.r2ObjectKey ?? 'unset')}).`,
        );
      }
    }
  }

  if (opts.allowApprovedMaterials && expectedApprovedPublicCount > 0) {
    if (!packLoaderChunkRel) {
      failures.push(
        'Could not locate built JS chunk containing MATERIALS_HOST_NOT_CONFIGURED to verify VITE_MATERIALS_BASE_URL injection.',
      );
    } else if (!materialsBaseUrlInjected) {
      failures.push(
        `Built bundle (${packLoaderChunkRel}) is missing a non-empty VITE_MATERIALS_BASE_URL (rebuild with VITE_ENABLE_LOCAL_MATERIALS=false VITE_MATERIALS_BASE_URL="/" npm run build).`,
      );
    }
  }

  if (fileCount > FREE_MAX_FILES) {
    failures.push(
      `Asset count ${fileCount} exceeds Workers Free cap (${FREE_MAX_FILES}; Paid=${PAID_MAX_FILES}).`,
    );
  }
  if (!fs.existsSync(path.join(distAbs, 'index.html'))) {
    failures.push('Missing dist/index.html entrypoint.');
  }

  const report = {
    ok: failures.length === 0,
    dir: path.relative(cwd, distAbs).split(path.sep).join('/') || '.',
    allowApprovedMaterials: opts.allowApprovedMaterials,
    publicManifestChecked: opts.allowApprovedMaterials && pubManifestState.exists,
    stats: {
      fileCount,
      freeFileLimit: FREE_MAX_FILES,
      totalBytes,
      totalMiB: Number((totalBytes / (1024 * 1024)).toFixed(2)),
      maxFileRel: maxFile.rel,
      maxFileBytes: maxFile.bytes,
      maxFileMiB: Number((maxFile.bytes / (1024 * 1024)).toFixed(2)),
      singleFileLimitMiB: 25,
      approvedPdfCount,
      expectedApprovedPublicCount,
    },
    warnings,
    failures,
  };

  if (opts.json) {
    console.log(JSON.stringify(report, null, 2));
  } else {
    const status = report.ok ? 'PASS' : 'FAIL';
    const pdfSummary = opts.allowApprovedMaterials
      ? `approvedPdfs=${approvedPdfCount}/${expectedApprovedPublicCount}`
      : `approvedPdfs=${approvedPdfCount}`;
    console.log(
      `[check-dist-hygiene] ${status}: ${fileCount}/${FREE_MAX_FILES} files, ${report.stats.totalMiB} MiB total, max=${report.stats.maxFileMiB} MiB (${maxFile.rel}), ${pdfSummary}`,
    );
    for (const w of warnings) console.warn(`  WARN: ${w}`);
    for (const f of failures) console.error(`  FAIL: ${f}`);
  }

  process.exit(report.ok ? 0 : 1);
}

main();
