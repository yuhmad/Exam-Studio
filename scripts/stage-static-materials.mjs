#!/usr/bin/env node
/**
 * Exam Studio v1.1.0 — Safe Cloudflare Workers Static Assets (Option B+) Staging Script
 *
 * Pure Node ESM (zero external dependencies).
 * SAFE BY DEFAULT: runs in DRY-RUN mode unless BOTH `--execute` AND `--confirm-rights`
 * are explicitly passed. NEVER modifies `docs/content/PUBLICATION-MANIFEST.json` or any
 * file inside the 3 strictly read-only source directories.
 *
 * Eligibility allowlist (ALL conditions mandatory):
 *   1. `publicationStatus` in ['APPROVED_PUBLIC', 'APPROVED_OPEN_LICENSE']
 *   2. `piiStatus` in ['CLEAN', 'REDACTED_VERIFIED'] (blocks NEEDS_MANUAL_REVIEW & REDACTION_REQUIRED)
 *   3. `extension` === 'pdf' (DOCX files like `it3120-mat-013` must be converted & re-manifested post-approval)
 *   4. Actual disk size <= 25 MiB (26,214,400 bytes — Cloudflare Workers Static Assets hard per-file limit)
 *   5. Safe content-addressed key: `materials/<subjectId>/<sha256-12>-<slug>.pdf`
 *   6. Local source resolves inside the 3 read-only roots without symlinks (NFC/NFD safe)
 *   7. Disk SHA-256 matches `entry.sha256` byte-for-byte right before copy
 *
 * Usage:
 *   # Dry-run plan (default, copies nothing)
 *   node scripts/stage-static-materials.mjs
 *   node scripts/stage-static-materials.mjs --subject it3190 --json
 *
 *   # Stage approved PDFs post-build into dist/materials/ (never into public/ or Git)
 *   node scripts/stage-static-materials.mjs --out-dir dist --execute --confirm-rights
 *   node scripts/stage-static-materials.mjs --out-dir dist --clean --execute --confirm-rights
 */

import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import process from 'node:process';

const ALLOWED_SOURCE_ROOTS = ['CNPM IT3180', 'ML&DM IT3190', 'PTTKHT IT3120'];
const ALLOWED_PUBLICATION_STATUSES = new Set(['APPROVED_PUBLIC', 'APPROVED_OPEN_LICENSE']);
const ALLOWED_PII_STATUSES = new Set(['CLEAN', 'REDACTED_VERIFIED']);
const MAX_STATIC_ASSET_BYTES = 25 * 1024 * 1024; // 26,214,400 bytes (25 MiB)
const VALID_PDF_KEY_RE =
  /^materials\/(it3190|it3180|it3120)\/[a-f0-9]{12}-[a-z0-9][a-z0-9-]*\.pdf$/;

function parseArgs(argv) {
  const opts = {
    manifest: 'docs/content/PUBLICATION-MANIFEST.json',
    outDir: 'dist',
    subject: null,
    material: null,
    execute: false,
    confirmRights: false,
    clean: false,
    json: false,
    help: false,
  };

  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === '--help' || arg === '-h') opts.help = true;
    else if (arg === '--execute') opts.execute = true;
    else if (arg === '--confirm-rights') opts.confirmRights = true;
    else if (arg === '--clean') opts.clean = true;
    else if (arg === '--json') opts.json = true;
    else if (arg === '--manifest' && argv[i + 1]) opts.manifest = argv[++i];
    else if (arg === '--out-dir' && argv[i + 1]) opts.outDir = argv[++i];
    else if (arg === '--subject' && argv[i + 1]) opts.subject = argv[++i];
    else if (arg === '--material' && argv[i + 1]) opts.material = argv[++i];
    else {
      console.error(`Unknown or incomplete argument: ${arg}`);
      process.exit(2);
    }
  }
  return opts;
}

function safeLstat(target) {
  try {
    return fs.lstatSync(target);
  } catch {
    return null;
  }
}

function findChildNoSymlink(parentDir, segment) {
  const candidates = Array.from(
    new Set([segment, segment.normalize('NFD'), segment.normalize('NFC')]),
  );
  for (const candidate of candidates) {
    const full = path.join(parentDir, candidate);
    const st = safeLstat(full);
    if (st && !st.isSymbolicLink()) return full;
  }
  let entries;
  try {
    entries = fs.readdirSync(parentDir);
  } catch {
    return null;
  }
  const targetNfc = segment.normalize('NFC');
  for (const entry of entries) {
    if (entry.normalize('NFC') === targetNfc) {
      const full = path.join(parentDir, entry);
      const st = safeLstat(full);
      return st && !st.isSymbolicLink() ? full : null;
    }
  }
  return null;
}

function resolveReadOnlySource(rootDir, relativePath) {
  if (
    typeof relativePath !== 'string' ||
    !relativePath ||
    relativePath.startsWith('/') ||
    relativePath.includes('\\') ||
    relativePath.includes('\0')
  ) {
    return null;
  }
  const segments = relativePath.split('/');
  if (segments.length < 2 || segments.some((s) => !s || s === '.' || s === '..')) {
    return null;
  }
  const rootNfc = segments[0].normalize('NFC');
  if (!ALLOWED_SOURCE_ROOTS.some((r) => r.normalize('NFC') === rootNfc)) {
    return null;
  }
  const rootReal = fs.realpathSync(rootDir);
  let current = findChildNoSymlink(rootReal, segments[0]);
  if (!current) return null;
  const baseSt = safeLstat(current);
  if (!baseSt || !baseSt.isDirectory() || baseSt.isSymbolicLink()) return null;
  const allowedPrefix = `${fs.realpathSync(current)}${path.sep}`;

  for (let i = 1; i < segments.length; i += 1) {
    const next = findChildNoSymlink(current, segments[i]);
    if (!next) return null;
    const st = safeLstat(next);
    if (!st || st.isSymbolicLink()) return null;
    const isLast = i === segments.length - 1;
    if (isLast ? !st.isFile() : !st.isDirectory()) return null;
    current = next;
  }
  const finalReal = fs.realpathSync(current);
  return finalReal.startsWith(allowedPrefix) ? finalReal : null;
}

function sha256File(filePath) {
  const hash = crypto.createHash('sha256');
  const buf = fs.readFileSync(filePath);
  hash.update(buf);
  return hash.digest('hex');
}

function walkFiles(dir) {
  const out = [];
  if (!fs.existsSync(dir)) return out;
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) out.push(...walkFiles(full));
    else if (entry.isFile() || entry.isSymbolicLink()) out.push(full);
  }
  return out;
}

function main() {
  const opts = parseArgs(process.argv.slice(2));
  if (opts.help) {
    console.log(
      'Usage: node scripts/stage-static-materials.mjs [--out-dir dist] [--subject it3190|it3180|it3120] [--material <id>] [--clean] [--json] [--execute --confirm-rights]',
    );
    process.exit(0);
  }

  if (opts.execute && !opts.confirmRights) {
    console.error(
      'Refused: `--execute` requires `--confirm-rights` confirming written owner distribution approval.',
    );
    process.exit(2);
  }

  const cwd = process.cwd();
  const outDirAbs = path.resolve(cwd, opts.outDir);
  const publicDirAbs = path.resolve(cwd, 'public');
  if (outDirAbs === publicDirAbs || outDirAbs.startsWith(`${publicDirAbs}${path.sep}`)) {
    console.error('Refused: never stage raw materials inside `public/` (must stay outside Git).');
    process.exit(2);
  }

  const manifestAbs = path.resolve(cwd, opts.manifest);
  if (!fs.existsSync(manifestAbs)) {
    console.error(`Error: manifest not found at ${opts.manifest}`);
    process.exit(2);
  }
  const manifest = JSON.parse(fs.readFileSync(manifestAbs, 'utf8'));
  const materials = Array.isArray(manifest.materials) ? manifest.materials : [];
  const byId = new Map(materials.map((m) => [m.materialId, m]));

  let selected = materials;
  if (opts.subject) {
    selected = selected.filter((m) => m.subjectId === opts.subject);
  }
  if (opts.material) {
    const found = byId.get(opts.material);
    if (!found) {
      console.error(`Error: materialId "${opts.material}" not found.`);
      process.exit(2);
    }
    selected = [found];
  }

  const queue = [];
  const byKey = new Map();
  const refused = [];
  const errors = [];

  for (const rawEntry of selected) {
    const entry =
      (rawEntry.publicationStatus === 'DUPLICATE_ALIAS' || rawEntry.duplicateOf) &&
      byId.has(rawEntry.duplicateOf)
        ? byId.get(rawEntry.duplicateOf)
        : rawEntry;

    const isAlias = entry.materialId !== rawEntry.materialId;

    if (!ALLOWED_PUBLICATION_STATUSES.has(entry.publicationStatus)) {
      refused.push({
        materialId: rawEntry.materialId,
        publicationStatus: rawEntry.publicationStatus,
        piiStatus: rawEntry.piiStatus,
        reason: isAlias
          ? `Alias of ${entry.materialId} (${entry.publicationStatus}).`
          : `Default-deny: publicationStatus=${String(entry.publicationStatus)}.`,
      });
      continue;
    }

    if (!ALLOWED_PII_STATUSES.has(entry.piiStatus)) {
      refused.push({
        materialId: rawEntry.materialId,
        publicationStatus: entry.publicationStatus,
        piiStatus: entry.piiStatus,
        reason: `Blocked by PII allowlist: piiStatus=${String(entry.piiStatus)} (require CLEAN or REDACTED_VERIFIED).`,
      });
      continue;
    }

    const ext = String(entry.extension ?? '').toLowerCase().replace(/^\./, '');
    if (ext !== 'pdf') {
      refused.push({
        materialId: rawEntry.materialId,
        publicationStatus: entry.publicationStatus,
        piiStatus: entry.piiStatus,
        reason: `Non-PDF format (.${ext}); convert to PDF and update manifest only after approval.`,
      });
      continue;
    }

    const key = String(entry.plannedR2ObjectKey ?? entry.r2ObjectKey ?? '').trim();
    if (!VALID_PDF_KEY_RE.test(key)) {
      errors.push({ materialId: entry.materialId, reason: `Invalid content-addressed key: ${key}` });
      continue;
    }

    if (typeof entry.sizeBytes === 'number' && entry.sizeBytes > MAX_STATIC_ASSET_BYTES) {
      refused.push({
        materialId: rawEntry.materialId,
        publicationStatus: entry.publicationStatus,
        piiStatus: entry.piiStatus,
        reason: `Exceeds Cloudflare Workers Static Assets 25 MiB per-file limit (${entry.sizeBytes} B).`,
      });
      continue;
    }

    if (byKey.has(key)) {
      if (isAlias) byKey.get(key).aliasMaterialIds.push(rawEntry.materialId);
      continue;
    }

    const sourcePath = resolveReadOnlySource(cwd, entry.relativePath);
    if (!sourcePath) {
      errors.push({ materialId: entry.materialId, reason: 'Source file missing or outside allowed roots.' });
      continue;
    }

    const stat = fs.statSync(sourcePath);
    if (stat.size > MAX_STATIC_ASSET_BYTES) {
      errors.push({
        materialId: entry.materialId,
        reason: `Disk size ${stat.size} B exceeds 25 MiB limit.`,
      });
      continue;
    }

    const destPath = path.join(outDirAbs, ...key.split('/'));
    const item = {
      materialId: entry.materialId,
      aliasMaterialIds: isAlias ? [rawEntry.materialId] : [],
      subjectId: entry.subjectId,
      publicationStatus: entry.publicationStatus,
      piiStatus: entry.piiStatus,
      sha256: String(entry.sha256 ?? '').toLowerCase(),
      sizeBytes: stat.size,
      objectKey: key,
      sourcePath,
      destPath,
    };
    byKey.set(key, item);
    queue.push(item);
  }

  const refusedByStatus = {};
  for (const r of refused) {
    const k = `${r.publicationStatus}/${r.piiStatus}`;
    refusedByStatus[k] = (refusedByStatus[k] ?? 0) + 1;
  }

  const staged = [];
  const removedStale = [];

  if (opts.clean) {
    const materialsOutDir = path.join(outDirAbs, 'materials');
    const expectedDest = new Set(queue.map((q) => path.resolve(q.destPath)));
    for (const existing of walkFiles(materialsOutDir)) {
      if (!expectedDest.has(path.resolve(existing))) {
        const rel = path.relative(outDirAbs, existing);
        if (opts.execute) fs.unlinkSync(existing);
        removedStale.push(rel);
      }
    }
  }

  if (opts.execute && errors.length === 0) {
    if (!fs.existsSync(outDirAbs)) {
      console.error(`Error: output directory "${opts.outDir}" does not exist. Run \`npm run build\` first.`);
      process.exit(2);
    }
    for (const item of queue) {
      const actualSha = sha256File(item.sourcePath);
      if (actualSha !== item.sha256) {
        errors.push({
          materialId: item.materialId,
          reason: `SHA-256 mismatch (manifest=${item.sha256.slice(0, 12)} disk=${actualSha.slice(0, 12)}).`,
        });
        continue;
      }
      fs.mkdirSync(path.dirname(item.destPath), { recursive: true });
      fs.copyFileSync(item.sourcePath, item.destPath);
      staged.push({ materialId: item.materialId, objectKey: item.objectKey, sizeBytes: item.sizeBytes });
    }
  }

  const totalBytes = queue.reduce((acc, q) => acc + q.sizeBytes, 0);
  const report = {
    ok: errors.length === 0,
    mode: opts.execute ? 'EXECUTE' : 'DRY_RUN',
    outDir: path.relative(cwd, outDirAbs) || '.',
    maxSingleFileBytes: MAX_STATIC_ASSET_BYTES,
    allowedPublicationStatuses: [...ALLOWED_PUBLICATION_STATUSES],
    allowedPiiStatuses: [...ALLOWED_PII_STATUSES],
    counts: {
      inspected: selected.length,
      eligibleUniquePdfs: queue.length,
      refusedByPolicy: refused.length,
      refusedByStatus,
      errors: errors.length,
      staged: staged.length,
      removedStale: removedStale.length,
      totalBytes,
      totalMiB: Number((totalBytes / (1024 * 1024)).toFixed(2)),
    },
    eligible: queue.map((q) => ({
      materialId: q.materialId,
      aliasMaterialIds: q.aliasMaterialIds,
      subjectId: q.subjectId,
      publicationStatus: q.publicationStatus,
      piiStatus: q.piiStatus,
      sizeBytes: q.sizeBytes,
      objectKey: q.objectKey,
    })),
    removedStale,
    errors,
  };

  if (opts.json) {
    console.log(JSON.stringify(report, null, 2));
  } else {
    console.log(
      `[stage-static-materials] mode=${report.mode} outDir=${report.outDir} inspected=${report.counts.inspected} eligible=${report.counts.eligibleUniquePdfs} (${report.counts.totalMiB} MiB) refused=${report.counts.refusedByPolicy} errors=${report.counts.errors}`,
    );
    console.log('  refusedByStatus:', JSON.stringify(refusedByStatus));
    if (queue.length === 0) {
      console.log('  No materials are approved + PII-clean PDFs. Nothing to stage (default-deny).');
    } else {
      for (const q of report.eligible) {
        console.log(`  ${opts.execute ? 'COPIED' : 'PLAN  '} ${q.materialId} -> ${report.outDir}/${q.objectKey} (${q.sizeBytes} B)`);
      }
    }
    if (removedStale.length > 0) {
      console.log(`  ${opts.execute ? 'REMOVED' : 'WOULD_REMOVE'} stale files: ${removedStale.length}`);
    }
    if (errors.length > 0) {
      for (const e of errors) console.error(`  ERROR ${e.materialId}: ${e.reason}`);
    }
  }

  process.exit(errors.length === 0 ? 0 : 1);
}

main();
