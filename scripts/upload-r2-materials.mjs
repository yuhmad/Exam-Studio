#!/usr/bin/env node
/**
 * Exam Studio v1.1.0 — Safe Cloudflare R2 Material Upload & Takedown Script
 *
 * Pure Node ESM (zero external dependencies).
 * SAFE BY DEFAULT: runs in DRY-RUN mode unless BOTH `--execute` AND
 * `--confirm-rights` (or `--confirm-takedown` for `--takedown`) are explicitly passed.
 *
 * Security & Rights Guarantees:
 *   - NEVER embeds, reads, or prints API tokens/secrets. Relies on Wrangler's
 *     environment variables (`CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`).
 *   - Strictly filters uploads to `publicationStatus` in:
 *       ['APPROVED_PUBLIC', 'APPROVED_OPEN_LICENSE']
 *     AND `piiStatus` in:
 *       ['CLEAN', 'REDACTED_VERIFIED'] (strict allowlist — also refuses `NEEDS_MANUAL_REVIEW`).
 *   - Refuses any file marked `PENDING_OWNER_REVIEW`, `HOLD_PRIVACY`,
 *     `REDACTION_REQUIRED`, `HOLD_COPYRIGHT`, or `LOCAL_ONLY` (or non-cleared PII).
 *   - Resolves `DUPLICATE_ALIAS` entries to their canonical material object key:
 *       `materials/<subjectId>/<sha256-12>-<slug>.<ext>`
 *   - Re-verifies local file SHA-256 against manifest right before upload.
 *   - Handles macOS APFS NFD/NFC Unicode path normalization safely.
 *
 * Usage:
 *   # Dry-run upload plan (safe default, prints zero secrets)
 *   node scripts/upload-r2-materials.mjs
 *   node scripts/upload-r2-materials.mjs --subject it3190 --json
 *
 *   # Execute real upload (ONLY for APPROVED_PUBLIC / APPROVED_OPEN_LICENSE)
 *   node scripts/upload-r2-materials.mjs --bucket exam-studio-materials --execute --confirm-rights
 *
 *   # Dry-run takedown plan for a single material
 *   node scripts/upload-r2-materials.mjs --takedown it3180-mat-066
 *
 *   # Execute real takedown from Cloudflare R2
 *   node scripts/upload-r2-materials.mjs --takedown it3180-mat-066 --bucket exam-studio-materials --execute --confirm-takedown
 */

import { spawnSync } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import process from 'node:process';

const ALLOWED_UPLOAD_STATUSES = new Set(['APPROVED_PUBLIC', 'APPROVED_OPEN_LICENSE']);
const ALLOWED_PII_STATUSES = new Set(['CLEAN', 'REDACTED_VERIFIED']);
const BLOCKED_UPLOAD_STATUSES = new Set([
  'PENDING_OWNER_REVIEW',
  'HOLD_PRIVACY',
  'REDACTION_REQUIRED',
  'HOLD_COPYRIGHT',
  'LOCAL_ONLY',
]);

const VALID_R2_KEY_REGEX =
  /^materials\/(it3190|it3180|it3120)\/[a-f0-9]{12}-[a-z0-9][a-z0-9-]*\.[a-z0-9]+$/;
const IMMUTABLE_CACHE_CONTROL = 'public, max-age=31536000, immutable';

const CONTENT_TYPE_BY_EXT = {
  pdf: 'application/pdf',
  docx: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
  doc: 'application/msword',
  pptx: 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
  ppt: 'application/vnd.ms-powerpoint',
  xlsx: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
  png: 'image/png',
  jpg: 'image/jpeg',
  jpeg: 'image/jpeg',
  webp: 'image/webp',
  svg: 'image/svg+xml',
  txt: 'text/plain; charset=utf-8',
  md: 'text/markdown; charset=utf-8',
  json: 'application/json; charset=utf-8',
};

function printHelp() {
  console.log(`Exam Studio — Safe Cloudflare R2 Material Upload & Takedown CLI

SAFE BY DEFAULT: Runs in DRY-RUN mode unless --execute AND --confirm-rights are set.

Usage:
  node scripts/upload-r2-materials.mjs [options]

Options:
  --manifest <path>        Path to PUBLICATION-MANIFEST.json
                           (default: docs/content/PUBLICATION-MANIFEST.json)
  --bucket <name>          Target R2 bucket name
                           (default: $R2_BUCKET_NAME or "exam-studio-materials")
  --subject <id[,id...]>   Restrict to specific subject(s): it3190, it3180, it3120
  --material <materialId>  Restrict upload to a specific materialId (fails if blocked)
  --takedown <materialId>  Takedown helper: delete the material's R2 object key
  --execute                Actually invoke \`npx wrangler r2 object put|delete\`
  --confirm-rights         Required with --execute to confirm written distribution rights
                           & privacy clearance for every approved file
  --confirm-takedown       Accepted with --execute in --takedown mode (or --confirm-rights)
  --local                  Pass --local instead of --remote to wrangler (local emulation)
  --json                   Output structured JSON plan / result
  -h, --help               Show this help message
`);
}

function parseArgs(argv) {
  const opts = {
    manifest: 'docs/content/PUBLICATION-MANIFEST.json',
    bucket: process.env.R2_BUCKET_NAME || 'exam-studio-materials',
    subjects: [],
    materialId: null,
    takedownId: null,
    execute: false,
    confirmRights: false,
    confirmTakedown: false,
    local: false,
    json: false,
    help: false,
  };

  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === '-h' || arg === '--help') opts.help = true;
    else if (arg === '--execute') opts.execute = true;
    else if (arg === '--confirm-rights') opts.confirmRights = true;
    else if (arg === '--confirm-takedown') opts.confirmTakedown = true;
    else if (arg === '--local') opts.local = true;
    else if (arg === '--remote') opts.local = false;
    else if (arg === '--json') opts.json = true;
    else if (arg === '--manifest') {
      const val = argv[++i];
      if (!val) throw new Error('Missing value for --manifest');
      opts.manifest = val;
    } else if (arg.startsWith('--manifest=')) {
      opts.manifest = arg.slice('--manifest='.length);
    } else if (arg === '--bucket') {
      const val = argv[++i];
      if (!val) throw new Error('Missing value for --bucket');
      opts.bucket = val;
    } else if (arg.startsWith('--bucket=')) {
      opts.bucket = arg.slice('--bucket='.length);
    } else if (arg === '--subject') {
      const val = argv[++i];
      if (!val) throw new Error('Missing value for --subject');
      val.split(',').forEach((s) => {
        const t = s.trim().toLowerCase();
        if (t) opts.subjects.push(t);
      });
    } else if (arg.startsWith('--subject=')) {
      arg
        .slice('--subject='.length)
        .split(',')
        .forEach((s) => {
          const t = s.trim().toLowerCase();
          if (t) opts.subjects.push(t);
        });
    } else if (arg === '--material') {
      const val = argv[++i];
      if (!val) throw new Error('Missing value for --material');
      opts.materialId = val.trim();
    } else if (arg.startsWith('--material=')) {
      opts.materialId = arg.slice('--material='.length).trim();
    } else if (arg === '--takedown') {
      const val = argv[++i];
      if (!val) throw new Error('Missing value for --takedown');
      opts.takedownId = val.trim();
    } else if (arg.startsWith('--takedown=')) {
      opts.takedownId = arg.slice('--takedown='.length).trim();
    } else {
      throw new Error(`Unknown argument: ${arg}`);
    }
  }

  if (opts.materialId && opts.takedownId) {
    throw new Error('Cannot combine --material and --takedown in the same invocation.');
  }
  if (!/^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$/.test(opts.bucket)) {
    throw new Error(
      `Invalid R2 bucket name "${opts.bucket}": must be 3-63 lowercase ASCII letters, digits, or hyphens.`,
    );
  }
  opts.subjects = [...new Set(opts.subjects)];
  return opts;
}

function slugifyAscii(input) {
  return String(input ?? '')
    .normalize('NFC')
    .replace(/đ/g, 'd')
    .replace(/Đ/g, 'd')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 80) || 'material';
}

function deriveR2ObjectKey(entry) {
  const candidate = entry.plannedR2ObjectKey || entry.r2ObjectKey;
  if (typeof candidate === 'string' && VALID_R2_KEY_REGEX.test(candidate)) {
    return candidate;
  }
  const sha12 = String(entry.sha256 ?? '').slice(0, 12).toLowerCase();
  const ext = String(entry.extension ?? path.extname(entry.relativePath || '').replace(/^\./, ''))
    .toLowerCase()
    .replace(/[^a-z0-9]/g, '') || 'bin';
  const baseName = path.basename(entry.relativePath || entry.materialId, `.${ext}`);
  const slug = slugifyAscii(baseName);
  return `materials/${entry.subjectId}/${sha12}-${slug}.${ext}`;
}

function resolveContentType(ext) {
  const clean = String(ext ?? '').toLowerCase().replace(/^\./, '');
  return CONTENT_TYPE_BY_EXT[clean] ?? 'application/octet-stream';
}

/**
 * Resolve relativePath safely inside workspace root, accommodating macOS APFS
 * NFD vs NFC Unicode path variants without leaving the repo root.
 */
function resolveLocalSourceFile(workspaceRoot, relativePath) {
  if (typeof relativePath !== 'string' || relativePath.trim().length === 0) return null;
  const variants = [relativePath, relativePath.normalize('NFD'), relativePath.normalize('NFC')];
  for (const v of variants) {
    const candidate = path.resolve(workspaceRoot, v);
    if (candidate !== workspaceRoot && !candidate.startsWith(workspaceRoot + path.sep)) {
      return null;
    }
    if (fs.existsSync(candidate) && fs.statSync(candidate).isFile()) {
      return candidate;
    }
  }
  // Segment-by-segment Unicode-normalized fallback
  const parts = relativePath.split('/').filter(Boolean);
  let cur = workspaceRoot;
  for (const part of parts) {
    const targetNfc = part.normalize('NFC');
    let entries;
    try {
      entries = fs.readdirSync(cur);
    } catch {
      return null;
    }
    const found = entries.find((e) => e.normalize('NFC') === targetNfc);
    if (!found) return null;
    const next = path.resolve(cur, found);
    if (!next.startsWith(workspaceRoot + path.sep)) return null;
    cur = next;
  }
  return fs.existsSync(cur) && fs.statSync(cur).isFile() ? cur : null;
}

function computeFileSha256(filePath) {
  const hash = crypto.createHash('sha256');
  const fd = fs.openSync(filePath, 'r');
  const buf = Buffer.allocUnsafe(1024 * 1024);
  try {
    let bytesRead;
    while ((bytesRead = fs.readSync(fd, buf, 0, buf.length, null)) > 0) {
      hash.update(bytesRead === buf.length ? buf : buf.subarray(0, bytesRead));
    }
  } finally {
    fs.closeSync(fd);
  }
  return hash.digest('hex');
}

function envAuthPresence() {
  return {
    CLOUDFLARE_API_TOKEN: process.env.CLOUDFLARE_API_TOKEN ? 'SET' : 'NOT_SET',
    CLOUDFLARE_ACCOUNT_ID: process.env.CLOUDFLARE_ACCOUNT_ID ? 'SET' : 'NOT_SET',
  };
}

function resolveCanonical(entry, byId) {
  const visited = new Set();
  let cur = entry;
  while (cur && cur.duplicateOf) {
    if (visited.has(cur.materialId)) {
      throw new Error(`Circular duplicateOf reference detected at "${cur.materialId}".`);
    }
    visited.add(cur.materialId);
    const parent = byId.get(cur.duplicateOf);
    if (!parent) {
      throw new Error(`Material "${cur.materialId}" references missing duplicateOf "${cur.duplicateOf}".`);
    }
    cur = parent;
  }
  return cur;
}

function handleTakedown(opts, materials, byId) {
  const entry = byId.get(opts.takedownId);
  if (!entry) {
    console.error(`Error: materialId "${opts.takedownId}" not found in manifest.`);
    process.exit(2);
  }

  const canonical = resolveCanonical(entry, byId);
  const r2Key = deriveR2ObjectKey(canonical);
  const sharedAliases = materials
    .filter((m) => m.materialId !== canonical.materialId && (m.duplicateOf === canonical.materialId || m.sha256 === canonical.sha256))
    .map((m) => m.materialId);

  const scopeFlag = opts.local ? '--local' : '--remote';
  const wranglerArgs = ['wrangler', 'r2', 'object', 'delete', `${opts.bucket}/${r2Key}`, scopeFlag];

  if (opts.execute && !(opts.confirmTakedown || opts.confirmRights)) {
    console.error(
      'REFUSED: --execute with --takedown requires explicit --confirm-takedown (or --confirm-rights).',
    );
    process.exit(2);
  }

  const plan = {
    mode: opts.execute ? 'EXECUTE_TAKEDOWN' : 'DRY_RUN_TAKEDOWN',
    bucket: opts.bucket,
    target: opts.local ? 'local' : 'remote',
    requestedMaterialId: entry.materialId,
    canonicalMaterialId: canonical.materialId,
    resolvedFromAlias: entry.materialId !== canonical.materialId,
    sharedAliasMaterialIds: sharedAliases,
    currentPublicationStatus: canonical.publicationStatus,
    sha256: canonical.sha256,
    r2ObjectKey: r2Key,
    command: `npx ${wranglerArgs.join(' ')}`,
    authEnv: envAuthPresence(),
    followUpChecklist: [
      `Update publicationStatus for ${[canonical.materialId, ...sharedAliases].join(', ')} to HOLD_PRIVACY / REDACTION_REQUIRED / LOCAL_ONLY in docs/content/PUBLICATION-MANIFEST.json and public/packs/${canonical.subjectId}/materials.json.`,
      `Purge Cloudflare edge cache for the old R2 custom domain URL ending in /${r2Key} if previously accessed.`,
      'Rebuild and redeploy Workers Static Assets SPA (`npm run build && npx wrangler deploy`) so UI shows rights-held notice instead of broken 404.',
      `Verify HTTP 404 via: curl -I "https://<materials-domain>/${r2Key}"`,
    ],
  };

  if (!opts.execute) {
    if (opts.json) {
      console.log(JSON.stringify(plan, null, 2));
    } else {
      console.log('=== Exam Studio R2 Takedown [DRY RUN] ===');
      console.log(`Requested ID : ${plan.requestedMaterialId}`);
      console.log(`Canonical ID : ${plan.canonicalMaterialId}${plan.resolvedFromAlias ? ' (resolved from duplicate alias)' : ''}`);
      console.log(`Shared Alias : ${sharedAliases.length > 0 ? sharedAliases.join(', ') : 'none'}`);
      console.log(`R2 Object    : ${opts.bucket}/${r2Key}`);
      console.log(`Status       : ${canonical.publicationStatus}`);
      console.log(`Command      : ${plan.command}`);
      console.log(`Auth Env     : CLOUDFLARE_API_TOKEN=${plan.authEnv.CLOUDFLARE_API_TOKEN}, CLOUDFLARE_ACCOUNT_ID=${plan.authEnv.CLOUDFLARE_ACCOUNT_ID}`);
      console.log('\nNo changes made. Re-run with `--execute --confirm-takedown` to delete from R2.');
      console.log('\nMandatory follow-up after deletion:');
      plan.followUpChecklist.forEach((step, idx) => console.log(`  ${idx + 1}. ${step}`));
    }
    process.exit(0);
  }

  const res = spawnSync('npx', wranglerArgs, {
    stdio: opts.json ? 'pipe' : 'inherit',
    encoding: 'utf8',
  });
  plan.exitCode = res.status ?? 1;
  if (opts.json) {
    console.log(JSON.stringify(plan, null, 2));
  } else if (plan.exitCode === 0) {
    console.log(`\nTakedown succeeded for ${opts.bucket}/${r2Key}. Complete follow-up steps:`);
    plan.followUpChecklist.forEach((step, idx) => console.log(`  ${idx + 1}. ${step}`));
  } else {
    console.error(`\nTakedown FAILED (exit ${plan.exitCode}) for ${opts.bucket}/${r2Key}.`);
  }
  process.exit(plan.exitCode);
}

function main() {
  let opts;
  try {
    opts = parseArgs(process.argv.slice(2));
  } catch (err) {
    console.error(`Error: ${err.message}`);
    process.exit(2);
  }

  if (opts.help) {
    printHelp();
    process.exit(0);
  }

  const cwd = process.cwd();
  const manifestPath = path.resolve(cwd, opts.manifest);
  if (!fs.existsSync(manifestPath)) {
    console.error(`Error: Publication manifest not found at "${path.relative(cwd, manifestPath)}".`);
    process.exit(1);
  }

  let manifest;
  try {
    manifest = JSON.parse(fs.readFileSync(manifestPath, 'utf8'));
  } catch (err) {
    console.error(`Error: Failed to parse publication manifest JSON: ${err.message}`);
    process.exit(1);
  }

  const materials = Array.isArray(manifest.materials) ? manifest.materials : [];
  const byId = new Map(materials.map((m) => [m.materialId, m]));

  if (opts.takedownId) {
    handleTakedown(opts, materials, byId);
    return;
  }

  // Enforce double-flag confirmation before ANY remote upload
  if (opts.execute && !opts.confirmRights) {
    console.error(
      'REFUSED: --execute requires --confirm-rights to confirm explicit owner rights clearance and privacy review. Aborting with zero uploads.',
    );
    process.exit(2);
  }

  // Filter candidate entries
  let selected = materials;
  if (opts.subjects.length > 0) {
    const sSet = new Set(opts.subjects);
    selected = selected.filter((m) => sSet.has(m.subjectId));
  }
  if (opts.materialId) {
    const target = byId.get(opts.materialId);
    if (!target) {
      console.error(`Error: materialId "${opts.materialId}" not found in manifest.`);
      process.exit(2);
    }
    selected = [target];
  }

  const uploadQueue = [];
  const dedupedKeys = new Map(); // r2Key -> queue item
  const aliasMappings = [];
  const refused = [];
  const missingLocal = [];

  for (const entry of selected) {
    // Handle DUPLICATE_ALIAS by resolving to its canonical entry
    if (entry.publicationStatus === 'DUPLICATE_ALIAS' || entry.duplicateOf) {
      const canonical = resolveCanonical(entry, byId);
      if (
        !ALLOWED_UPLOAD_STATUSES.has(canonical.publicationStatus) ||
        !ALLOWED_PII_STATUSES.has(canonical.piiStatus)
      ) {
        refused.push({
          materialId: entry.materialId,
          subjectId: entry.subjectId,
          publicationStatus: entry.publicationStatus,
          piiStatus: entry.piiStatus,
          canonicalMaterialId: canonical.materialId,
          reason: `Alias of "${canonical.materialId}" whose status is ${canonical.publicationStatus} (pii=${canonical.piiStatus}).`,
        });
        continue;
      }
      const key = deriveR2ObjectKey(canonical);
      aliasMappings.push({
        aliasMaterialId: entry.materialId,
        canonicalMaterialId: canonical.materialId,
        r2ObjectKey: key,
      });
      if (!dedupedKeys.has(key)) {
        const localPath = resolveLocalSourceFile(cwd, canonical.relativePath);
        if (!localPath) {
          missingLocal.push({ materialId: canonical.materialId, relativePath: canonical.relativePath });
          continue;
        }
        const item = {
          materialId: canonical.materialId,
          aliasMaterialIds: [entry.materialId],
          subjectId: canonical.subjectId,
          publicationStatus: canonical.publicationStatus,
          piiStatus: canonical.piiStatus,
          sha256: canonical.sha256,
          sizeBytes: canonical.sizeBytes,
          extension: canonical.extension,
          contentType: resolveContentType(canonical.extension),
          cacheControl: IMMUTABLE_CACHE_CONTROL,
          r2ObjectKey: key,
          relativePath: canonical.relativePath,
          localPath,
        };
        dedupedKeys.set(key, item);
        uploadQueue.push(item);
      } else {
        const existing = dedupedKeys.get(key);
        if (!existing.aliasMaterialIds.includes(entry.materialId)) {
          existing.aliasMaterialIds.push(entry.materialId);
        }
      }
      continue;
    }

    // Strict allowlist & PII defense-in-depth gate
    if (!ALLOWED_UPLOAD_STATUSES.has(entry.publicationStatus)) {
      const blockCategory = BLOCKED_UPLOAD_STATUSES.has(entry.publicationStatus)
        ? entry.publicationStatus
        : `UNRECOGNIZED_STATUS(${String(entry.publicationStatus)})`;
      refused.push({
        materialId: entry.materialId,
        subjectId: entry.subjectId,
        publicationStatus: entry.publicationStatus,
        piiStatus: entry.piiStatus,
        reason: `Blocked by default-deny policy (${blockCategory}); only APPROVED_PUBLIC or APPROVED_OPEN_LICENSE may upload.`,
      });
      continue;
    }

    if (!ALLOWED_PII_STATUSES.has(entry.piiStatus)) {
      refused.push({
        materialId: entry.materialId,
        subjectId: entry.subjectId,
        publicationStatus: entry.publicationStatus,
        piiStatus: entry.piiStatus,
        reason: `Refused due to piiStatus="${String(entry.piiStatus)}" (must be CLEAN or REDACTED_VERIFIED) even though publicationStatus="${entry.publicationStatus}".`,
      });
      continue;
    }

    const r2Key = deriveR2ObjectKey(entry);
    if (dedupedKeys.has(r2Key)) {
      const existing = dedupedKeys.get(r2Key);
      if (existing.materialId !== entry.materialId && !existing.aliasMaterialIds.includes(entry.materialId)) {
        existing.aliasMaterialIds.push(entry.materialId);
      }
      continue;
    }

    const localPath = resolveLocalSourceFile(cwd, entry.relativePath);
    if (!localPath) {
      missingLocal.push({ materialId: entry.materialId, relativePath: entry.relativePath });
      continue;
    }

    const item = {
      materialId: entry.materialId,
      aliasMaterialIds: Array.isArray(entry.duplicateAliases) ? [...entry.duplicateAliases] : [],
      subjectId: entry.subjectId,
      publicationStatus: entry.publicationStatus,
      piiStatus: entry.piiStatus,
      sha256: entry.sha256,
      sizeBytes: entry.sizeBytes,
      extension: entry.extension,
      contentType: resolveContentType(entry.extension),
      cacheControl: IMMUTABLE_CACHE_CONTROL,
      r2ObjectKey: r2Key,
      relativePath: entry.relativePath,
      localPath,
    };
    dedupedKeys.set(r2Key, item);
    uploadQueue.push(item);
  }

  // If operator explicitly requested a single material that was refused, fail hard (exit 2)
  if (opts.materialId && refused.length > 0 && uploadQueue.length === 0) {
    const r = refused[0];
    if (opts.json) {
      console.log(JSON.stringify({ ok: false, refused: [r] }, null, 2));
    } else {
      console.error(`REFUSED upload for "${r.materialId}": ${r.reason}`);
    }
    process.exit(2);
  }

  const refusedCounts = {};
  for (const r of refused) {
    refusedCounts[r.publicationStatus] = (refusedCounts[r.publicationStatus] ?? 0) + 1;
  }

  const totalUploadBytes = uploadQueue.reduce((a, i) => a + (Number(i.sizeBytes) || 0), 0);
  const scopeFlag = opts.local ? '--local' : '--remote';
  const auth = envAuthPresence();

  const summary = {
    ok: missingLocal.length === 0,
    mode: opts.execute ? 'EXECUTE' : 'DRY_RUN',
    bucket: opts.bucket,
    target: opts.local ? 'local' : 'remote',
    manifestPath: path.relative(cwd, manifestPath),
    allowedStatuses: [...ALLOWED_UPLOAD_STATUSES],
    allowedPiiStatuses: [...ALLOWED_PII_STATUSES],
    authEnv: auth,
    counts: {
      inspected: selected.length,
      eligibleUniqueUploads: uploadQueue.length,
      aliasDeduplicated: aliasMappings.length,
      refusedByPolicy: refused.length,
      refusedByStatus: refusedCounts,
      missingLocalFiles: missingLocal.length,
      totalUploadBytes,
      totalUploadMiB: Number((totalUploadBytes / (1024 * 1024)).toFixed(2)),
    },
    uploads: uploadQueue.map((u) => ({
      materialId: u.materialId,
      aliasMaterialIds: u.aliasMaterialIds,
      subjectId: u.subjectId,
      publicationStatus: u.publicationStatus,
      sha256: u.sha256,
      sizeBytes: u.sizeBytes,
      contentType: u.contentType,
      cacheControl: u.cacheControl,
      r2ObjectKey: u.r2ObjectKey,
    })),
    aliasMappings,
    missingLocal,
    results: [],
  };

  if (!opts.execute) {
    if (opts.json) {
      console.log(JSON.stringify(summary, null, 2));
    } else {
      console.log('=== Exam Studio R2 Material Upload [DRY RUN — SAFE DEFAULT] ===');
      console.log(`Manifest : ${summary.manifestPath}`);
      console.log(`Bucket   : ${opts.bucket} (${summary.target})`);
      console.log(`Allowed  : ${summary.allowedStatuses.join(', ')}`);
      console.log(`Auth Env : CLOUDFLARE_API_TOKEN=${auth.CLOUDFLARE_API_TOKEN}, CLOUDFLARE_ACCOUNT_ID=${auth.CLOUDFLARE_ACCOUNT_ID}`);
      console.log('');
      console.log(`Inspected entries        : ${summary.counts.inspected}`);
      console.log(`Eligible unique uploads  : ${summary.counts.eligibleUniqueUploads} (${summary.counts.totalUploadMiB} MiB)`);
      console.log(`Deduplicated aliases     : ${summary.counts.aliasDeduplicated}`);
      console.log(`Refused (rights/privacy) : ${summary.counts.refusedByPolicy}`);
      for (const [st, cnt] of Object.entries(refusedCounts).sort()) {
        console.log(`  - ${st}: ${cnt}`);
      }
      if (missingLocal.length > 0) {
        console.log(`Missing local files      : ${missingLocal.length}`);
        for (const m of missingLocal) {
          console.log(`  - ${m.materialId}: ${m.relativePath}`);
        }
      }
      if (uploadQueue.length > 0) {
        console.log('\nPlanned R2 objects:');
        for (const u of uploadQueue) {
          const aliasNote = u.aliasMaterialIds.length > 0 ? ` (aliases: ${u.aliasMaterialIds.join(', ')})` : '';
          console.log(`  PUT ${opts.bucket}/${u.r2ObjectKey} [${u.contentType}] (${u.sizeBytes} B)${aliasNote}`);
        }
        console.log('\nTo execute these uploads, re-run with BOTH `--execute --confirm-rights`.');
      } else {
        console.log('\nZero approved materials eligible for upload. Raw unreviewed files remain strictly local.');
      }
    }
    process.exit(missingLocal.length > 0 ? 1 : 0);
  }

  // EXECUTE mode
  if (missingLocal.length > 0) {
    console.error(`Error: ${missingLocal.length} approved file(s) missing on disk; aborting before upload.`);
    process.exit(1);
  }

  if (uploadQueue.length === 0) {
    if (opts.json) {
      console.log(JSON.stringify(summary, null, 2));
    } else {
      console.log('Zero approved materials eligible for upload. Nothing sent to Cloudflare R2.');
    }
    process.exit(0);
  }

  if (!opts.local && (auth.CLOUDFLARE_API_TOKEN === 'NOT_SET' || auth.CLOUDFLARE_ACCOUNT_ID === 'NOT_SET')) {
    console.warn(
      'Warning: CLOUDFLARE_API_TOKEN or CLOUDFLARE_ACCOUNT_ID is NOT_SET. Wrangler will attempt local session auth or fail.',
    );
  }

  let failedCount = 0;
  for (const item of uploadQueue) {
    // Re-verify SHA-256 right before upload
    const actualSha = computeFileSha256(item.localPath);
    if (actualSha !== item.sha256) {
      failedCount += 1;
      const errMsg = `SHA-256 mismatch for ${item.materialId}: manifest=${item.sha256.slice(0, 12)}... disk=${actualSha.slice(0, 12)}...`;
      summary.results.push({ materialId: item.materialId, r2ObjectKey: item.r2ObjectKey, status: 'SHA_MISMATCH', error: errMsg });
      if (!opts.json) console.error(`[FAIL] ${errMsg}`);
      continue;
    }

    const safeFilename = path.basename(item.r2ObjectKey);
    const wranglerArgs = [
      'wrangler',
      'r2',
      'object',
      'put',
      `${opts.bucket}/${item.r2ObjectKey}`,
      '--file',
      item.localPath,
      '--content-type',
      item.contentType,
      '--cache-control',
      item.cacheControl,
      '--content-disposition',
      `inline; filename="${safeFilename}"`,
      scopeFlag,
    ];

    if (!opts.json) {
      console.log(`[PUT] ${item.materialId} -> ${opts.bucket}/${item.r2ObjectKey} (${item.contentType}, ${item.sizeBytes} B)`);
    }
    const res = spawnSync('npx', wranglerArgs, {
      stdio: opts.json ? 'pipe' : 'inherit',
      encoding: 'utf8',
    });
    const code = res.status ?? 1;
    if (code !== 0) {
      failedCount += 1;
      summary.results.push({ materialId: item.materialId, r2ObjectKey: item.r2ObjectKey, status: 'FAILED', exitCode: code });
      if (!opts.json) console.error(`[FAIL] Wrangler exited ${code} for ${item.materialId}.`);
    } else {
      summary.results.push({ materialId: item.materialId, r2ObjectKey: item.r2ObjectKey, status: 'UPLOADED', exitCode: 0 });
    }
  }

  summary.ok = failedCount === 0;
  summary.counts.uploaded = summary.results.filter((r) => r.status === 'UPLOADED').length;
  summary.counts.failed = failedCount;

  if (opts.json) {
    console.log(JSON.stringify(summary, null, 2));
  } else {
    console.log(`\nCompleted: ${summary.counts.uploaded} uploaded, ${failedCount} failed, ${refused.length} refused by policy.`);
  }
  process.exit(failedCount === 0 ? 0 : 1);
}

main();
