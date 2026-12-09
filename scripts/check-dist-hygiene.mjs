#!/usr/bin/env node
/**
 * Exam Studio v1.1.0 — Production `dist/` Hygiene & Cloudflare Static Assets Gate Checker
 *
 * Pure Node ESM (zero external dependencies). Read-only inspection of `./dist`
 * ensuring zero unapproved raw materials, secrets, OCR caches, local paths,
 * or policy-violating assets can ship to Cloudflare Workers Static Assets.
 * Never echoes raw PII or secret values (redacts match previews).
 *
 * Usage:
 *   node scripts/check-dist-hygiene.mjs
 *   node scripts/check-dist-hygiene.mjs --dir dist --json
 *   node scripts/check-dist-hygiene.mjs --allow-approved-materials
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
const FORBIDDEN_DIRS = ['local-materials', 'materials-local', '.work', '.extracted', '.wrangler'];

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

const RAW_DIR_RE = /CNPM IT3180|ML&DM IT3190|PTTKHT IT3120/;
const EMAIL_RE = /[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})/g;
const ID8_RE = /(?<!\d)(20[0-2]\d{5})(?!\d)/g;

function parseArgs(argv) {
  const opts = {
    dir: 'dist',
    manifest: 'docs/content/PUBLICATION-MANIFEST.json',
    allowApprovedMaterials: false,
    json: false,
  };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === '--dir' && argv[i + 1]) opts.dir = argv[++i];
    else if (arg === '--manifest' && argv[i + 1]) opts.manifest = argv[++i];
    else if (arg === '--allow-approved-materials') opts.allowApprovedMaterials = true;
    else if (arg === '--json') opts.json = true;
    else {
      console.error(`Unknown argument: ${arg}`);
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

function sha256File(filePath) {
  return crypto.createHash('sha256').update(fs.readFileSync(filePath)).digest('hex');
}

function loadApprovedPdfMap(manifestAbs) {
  const map = new Map();
  if (!fs.existsSync(manifestAbs)) return map;
  const parsed = JSON.parse(fs.readFileSync(manifestAbs, 'utf8'));
  const materials = Array.isArray(parsed.materials) ? parsed.materials : [];
  for (const m of materials) {
    if (
      ALLOWED_PUBLICATION_STATUSES.has(m.publicationStatus) &&
      ALLOWED_PII_STATUSES.has(m.piiStatus) &&
      String(m.extension ?? '').toLowerCase().replace(/^\./, '') === 'pdf'
    ) {
      const key = String(m.plannedR2ObjectKey ?? m.r2ObjectKey ?? '').trim();
      if (key) {
        map.set(key, {
          materialId: m.materialId,
          sha256: String(m.sha256 ?? '').toLowerCase(),
        });
      }
    }
  }
  return map;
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

  const approvedPdfMap = opts.allowApprovedMaterials
    ? loadApprovedPdfMap(path.resolve(cwd, opts.manifest))
    : new Map();

  let fileCount = 0;
  let totalBytes = 0;
  let maxFile = { rel: null, bytes: 0 };
  let approvedPdfCount = 0;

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
        } else {
          const spec = approvedPdfMap.get(rel);
          if (!spec) {
            failures.push(`PDF in dist is not approved + PII-clean in manifest: ${rel}`);
          } else if (sha256File(full) !== spec.sha256) {
            failures.push(`Approved PDF SHA-256 mismatch in dist: ${rel} (${spec.materialId})`);
          } else {
            approvedPdfCount += 1;
          }
        }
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
            if (!isLikelyDateOrAcademicYear(m[1])) idHits += 1;
          }
          if (idHits > 0) {
            failures.push(`Possible 8-digit student ID candidate(s) in ${rel}: count=${idHits}`);
          }
        }
      }
    }
  }

  walk(distAbs);

  if (fileCount > FREE_MAX_FILES) {
    const capMsg = `Asset count ${fileCount} exceeds Workers Free cap (${FREE_MAX_FILES}; Paid=${PAID_MAX_FILES}).`;
    failures.push(capMsg);
  }
  if (!fs.existsSync(path.join(distAbs, 'index.html'))) {
    failures.push('Missing dist/index.html entrypoint.');
  }

  const report = {
    ok: failures.length === 0,
    dir: path.relative(cwd, distAbs) || '.',
    allowApprovedMaterials: opts.allowApprovedMaterials,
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
    },
    warnings,
    failures,
  };

  if (opts.json) {
    console.log(JSON.stringify(report, null, 2));
  } else {
    const status = report.ok ? 'PASS' : 'FAIL';
    console.log(
      `[check-dist-hygiene] ${status}: ${fileCount}/${FREE_MAX_FILES} files, ${report.stats.totalMiB} MiB total, max=${report.stats.maxFileMiB} MiB (${maxFile.rel}), approvedPdfs=${approvedPdfCount}`,
    );
    for (const w of warnings) console.warn(`  WARN: ${w}`);
    for (const f of failures) console.error(`  FAIL: ${f}`);
  }

  process.exit(report.ok ? 0 : 1);
}

main();
