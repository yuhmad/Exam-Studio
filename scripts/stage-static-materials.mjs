#!/usr/bin/env node
/**
 * Exam Studio v1.3.0 — Safe Cloudflare Workers Static Assets (Option B+) Staging Script
 *
 * Pure Node ESM (zero external dependencies, zero hard-coded user paths).
 * SAFE BY DEFAULT: runs in DRY-RUN mode unless BOTH `--execute` AND `--confirm-rights`
 * are explicitly passed. NEVER modifies `docs/content/PUBLICATION-MANIFEST.json` or any
 * file inside strictly read-only source directories.
 *
 * Root discovery (worktree-aware & Unicode NFD/NFC safe):
 *   - Raw subject folders: CLI `--source-root` > env `EXAM_STUDIO_SOURCE_ROOT` >
 *     auto-discovered `[cwd, git --git-common-dir mainRepoRoot]`, checking BOTH
 *     `<root>/Subjects/<subjectFolder>` and `<root>/<subjectFolder>`.
 *   - Sanitized derivatives: CLI `--sanitized-root` > env `EXAM_STUDIO_SANITIZED_ROOT` >
 *     auto-discovered `[<worktree>/.sanitized-materials, <mainRepoRoot>/.sanitized-materials]`
 *     (worktree takes priority over main repo).
 *
 * Eligibility allowlist (ALL conditions mandatory, strictly fail-closed):
 *   1. `publicationStatus` in ['APPROVED_PUBLIC', 'APPROVED_OPEN_LICENSE']
 *   2. `piiStatus` in ['CLEAN', 'REDACTED_VERIFIED']
 *      (any APPROVED_PUBLIC entry with unsafe piiStatus fails hard rather than skipping)
 *   3. Always prefers approved sanitized/optimized/converted derivative over raw source.
 *      For `piiStatus === 'REDACTED_VERIFIED'` or any entry declaring `sanitizedAssetPath`:
 *      MUST resolve a verified derivative PDF strictly inside `.sanitized-materials/`
 *      matching manifest `sanitizedSha256`. NEVER falls back to raw `relativePath`.
 *   4. Final staged file is a valid PDF (`%PDF-` magic header), `> 0` bytes, and
 *      `<= 25 MiB` (26,214,400 bytes — Cloudflare Workers Static Assets per-file limit).
 *   5. Disk SHA-256 matches the expected lowercase 64-char hex digest byte-for-byte.
 *   6. ASCII-safe collision-free target path:
 *      `materials/<subjectId>/<materialId>-<sha8>.pdf` (never staged inside `public/`),
 *      and matches declared `r2ObjectKey` when present in `PUBLICATION-MANIFEST.json`.
 *
 * Manifest output (`docs/evidence/PUBLIC-ASSET-MANIFEST.json`):
 *   Written when `--execute` or `--write-manifest` is passed (never includes absolute
 *   paths, raw workspace folder prefixes, `.sanitized-materials/` paths, or raw filenames).
 *
 * Usage:
 *   node scripts/stage-static-materials.mjs [--dry-run] [--json]
 *   node scripts/stage-static-materials.mjs --out-dir dist --subject it3190,it3180,it3120 --dry-run
 *   node scripts/stage-static-materials.mjs --out-dir dist --clean --execute --confirm-rights
 */

import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import process from 'node:process';
import {
  buildMaterialRootConfig,
  discoverRemediationIndexPaths,
  formatRootLabel,
  isInsideAnySourceRoot,
  resolveRawSourceMaterial,
  resolveSanitizedMaterial,
} from './lib/material-roots.mjs';

const ALLOWED_PUBLICATION_STATUSES = new Set(['APPROVED_PUBLIC', 'APPROVED_OPEN_LICENSE']);
const ALLOWED_PII_STATUSES = new Set(['CLEAN', 'REDACTED_VERIFIED']);
const ALLOWED_SUBJECT_IDS = new Set(['it3190', 'it3180', 'it3120', 'it3100']);
const MAX_STATIC_ASSET_BYTES = 25 * 1024 * 1024; // 26,214,400 bytes (25 MiB)
const FREE_PLAN_MAX_FILES = 20_000;
const SHA256_RE = /^[a-f0-9]{64}$/;
const TARGET_KEY_RE =
  /^materials\/(it3190|it3180|it3120|it3100)\/it3(?:190|180|120|100)-mat-\d{3}-[a-f0-9]{8}\.pdf$/;

function parseArgs(argv) {
  const opts = {
    manifest: 'docs/content/PUBLICATION-MANIFEST.json',
    remediationIndex: null,
    manifestOut: 'docs/evidence/PUBLIC-ASSET-MANIFEST.json',
    outDir: 'dist',
    sourceRoots: [],
    sanitizedRoots: [],
    subjects: [],
    material: null,
    dryRun: false,
    execute: false,
    confirmRights: false,
    writeManifest: false,
    clean: false,
    json: false,
    help: false,
  };

  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === '--help' || arg === '-h') opts.help = true;
    else if (arg === '--dry-run') opts.dryRun = true;
    else if (arg === '--execute') opts.execute = true;
    else if (arg === '--confirm-rights') opts.confirmRights = true;
    else if (arg === '--write-manifest') opts.writeManifest = true;
    else if (arg === '--clean') opts.clean = true;
    else if (arg === '--json') opts.json = true;
    else if (arg === '--manifest' && argv[i + 1]) opts.manifest = argv[++i];
    else if (arg === '--remediation-index' && argv[i + 1]) opts.remediationIndex = argv[++i];
    else if (arg === '--manifest-out' && argv[i + 1]) opts.manifestOut = argv[++i];
    else if (arg === '--out-dir' && argv[i + 1]) opts.outDir = argv[++i];
    else if (arg === '--source-root' && argv[i + 1]) opts.sourceRoots.push(argv[++i]);
    else if (arg === '--sanitized-root' && argv[i + 1]) opts.sanitizedRoots.push(argv[++i]);
    else if (arg === '--subject' && argv[i + 1]) {
      const parts = argv[++i]
        .split(',')
        .map((s) => s.trim().toLowerCase())
        .filter(Boolean);
      opts.subjects.push(...parts);
    } else if (arg === '--material' && argv[i + 1]) opts.material = argv[++i];
    else {
      console.error(`Unknown or incomplete argument: ${arg}`);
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

function hasPdfMagicHeader(filePath) {
  const fd = fs.openSync(filePath, 'r');
  try {
    const header = Buffer.alloc(5);
    const bytesRead = fs.readSync(fd, header, 0, 5, 0);
    return bytesRead === 5 && header.toString('ascii') === '%PDF-';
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

function normalizeSha(value) {
  if (typeof value !== 'string') return null;
  const clean = value.trim().toLowerCase();
  return SHA256_RE.test(clean) ? clean : null;
}

function loadRemediationIndices(rootConfig, explicitIndexArg) {
  const map = new Map();
  const discovery = discoverRemediationIndexPaths(rootConfig, explicitIndexArg);
  if (discovery.missingExplicit) {
    console.error(`Error: remediation index not found at ${explicitIndexArg}`);
    process.exit(2);
  }

  const loadedLabels = [];
  for (const resolved of discovery.paths) {
    const parsed = JSON.parse(fs.readFileSync(resolved, 'utf8'));
    const list = Array.isArray(parsed)
      ? parsed
      : Array.isArray(parsed.entries)
        ? parsed.entries
        : Array.isArray(parsed.derivatives)
          ? parsed.derivatives
          : Array.isArray(parsed.materials)
            ? parsed.materials
            : Array.isArray(parsed.items)
              ? parsed.items
              : [];
    for (const rec of list) {
      if (rec && typeof rec === 'object' && typeof rec.materialId === 'string') {
        map.set(rec.materialId, rec);
      }
    }
    loadedLabels.push(formatRootLabel(resolved, rootConfig));
  }
  return { map, loadedLabels };
}

function classifySourceKind(entry, remEntry, usesDerivative) {
  if (!usesDerivative) return 'raw_clean';
  const origExt = String(entry.extension ?? '').toLowerCase().replace(/^\./, '');
  if (origExt === 'docx' || origExt === 'doc') return 'docx_pdf_derivative';
  if (origExt === 'jpg' || origExt === 'jpeg' || origExt === 'png') return 'image_pdf_derivative';
  const declared = entry.sourceKind ?? remEntry?.sourceKind;
  if (
    declared === 'raw_clean' ||
    declared === 'sanitized_derivative' ||
    declared === 'redacted_derivative' ||
    declared === 'docx_pdf_derivative' ||
    declared === 'optimized_derivative' ||
    declared === 'image_pdf_derivative'
  ) {
    return declared;
  }
  if (entry.piiStatus === 'REDACTED_VERIFIED') return 'redacted_derivative';
  return 'sanitized_derivative';
}

function isReplacedEntry(entry) {
  return (
    Boolean(entry.replacedBy) ||
    entry.publicationStatus === 'REPLACED' ||
    entry.disposition === 'REPLACED'
  );
}

function main() {
  const opts = parseArgs(process.argv.slice(2));
  if (opts.help) {
    console.log(
      'Usage: node scripts/stage-static-materials.mjs [--dry-run] [--out-dir dist] [--source-root <dir>] [--sanitized-root <dir>] [--remediation-index <path>] [--manifest-out docs/evidence/PUBLIC-ASSET-MANIFEST.json] [--write-manifest] [--subject it3190,it3180,it3120,it3100] [--material <id>] [--clean] [--json] [--execute --confirm-rights]',
    );
    process.exit(0);
  }

  if (opts.execute && opts.dryRun) {
    console.error('Refused: cannot combine `--execute` with `--dry-run`.');
    process.exit(2);
  }
  if (opts.execute && !opts.confirmRights) {
    console.error(
      'Refused: `--execute` requires `--confirm-rights` confirming written owner distribution approval.',
    );
    process.exit(2);
  }

  const cwd = process.cwd();
  const rootConfig = buildMaterialRootConfig({
    cwd,
    sourceRoots: opts.sourceRoots,
    sanitizedRoots: opts.sanitizedRoots,
  });

  const outDirAbs = path.resolve(cwd, opts.outDir);
  const publicDirAbs = path.resolve(cwd, 'public');
  if (outDirAbs === publicDirAbs || outDirAbs.startsWith(`${publicDirAbs}${path.sep}`)) {
    console.error(
      'Refused: never stage raw or derivative materials inside `public/` (must stay outside Git).',
    );
    process.exit(2);
  }
  if (isInsideAnySourceRoot(outDirAbs, rootConfig)) {
    console.error('Refused: output directory overlaps a strictly read-only source root.');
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
  const { map: remediationMap, loadedLabels: remediationIndexLabels } = loadRemediationIndices(
    rootConfig,
    opts.remediationIndex,
  );

  const subjectFilter = opts.subjects.length > 0 ? new Set(opts.subjects) : null;
  let selected = materials;
  if (subjectFilter) {
    selected = selected.filter((m) => subjectFilter.has(m.subjectId));
  }
  if (opts.material) {
    const found = byId.get(opts.material);
    if (!found) {
      console.error(`Error: materialId "${opts.material}" not found.`);
      process.exit(2);
    }
    selected = [found];
  }

  const statusTotals = {
    totalManifestEntries: selected.length,
    duplicateAliases: 0,
    replaced: 0,
    officialExternalLinks: 0,
    localOnly: 0,
    pendingOwnerReview: 0,
    holdPrivacy: 0,
    redactionRequired: 0,
    otherNotEligible: 0,
  };

  const queue = [];
  const byCanonicalId = new Map();
  const seenObjectKeys = new Map();
  const aliasMappings = [];
  const refused = [];
  const errors = [];

  for (const rawEntry of selected) {
    const rawStatus = String(rawEntry.publicationStatus ?? '');
    const isAliasRow = rawStatus === 'DUPLICATE_ALIAS' || Boolean(rawEntry.duplicateOf);

    if (isAliasRow) {
      statusTotals.duplicateAliases += 1;
      const canonical = rawEntry.duplicateOf ? byId.get(rawEntry.duplicateOf) : null;
      if (!canonical) {
        errors.push({
          materialId: rawEntry.materialId,
          reason: `DUPLICATE_ALIAS points to missing canonical "${String(rawEntry.duplicateOf)}".`,
        });
        continue;
      }
      if (
        !ALLOWED_PUBLICATION_STATUSES.has(canonical.publicationStatus) ||
        !ALLOWED_PII_STATUSES.has(canonical.piiStatus) ||
        isReplacedEntry(canonical)
      ) {
        refused.push({
          materialId: rawEntry.materialId,
          publicationStatus: rawStatus,
          piiStatus: rawEntry.piiStatus,
          reason: `Alias of ${canonical.materialId} (${canonical.publicationStatus}/${canonical.piiStatus}).`,
        });
        continue;
      }
      aliasMappings.push({
        aliasMaterialId: rawEntry.materialId,
        canonicalMaterialId: canonical.materialId,
      });
      continue;
    }

    if (isReplacedEntry(rawEntry)) statusTotals.replaced += 1;
    if (rawStatus === 'OFFICIAL_EXTERNAL_LINK') statusTotals.officialExternalLinks += 1;
    else if (rawStatus === 'LOCAL_ONLY') statusTotals.localOnly += 1;
    else if (rawStatus === 'PENDING_OWNER_REVIEW') statusTotals.pendingOwnerReview += 1;
    else if (rawStatus === 'HOLD_PRIVACY') statusTotals.holdPrivacy += 1;
    else if (rawStatus === 'REDACTION_REQUIRED') statusTotals.redactionRequired += 1;
    else if (!ALLOWED_PUBLICATION_STATUSES.has(rawStatus)) statusTotals.otherNotEligible += 1;

    if (!ALLOWED_PUBLICATION_STATUSES.has(rawStatus) || isReplacedEntry(rawEntry)) {
      refused.push({
        materialId: rawEntry.materialId,
        publicationStatus: rawStatus,
        piiStatus: rawEntry.piiStatus,
        reason: `Default-deny: publicationStatus=${rawStatus}${isReplacedEntry(rawEntry) ? ' (replaced)' : ''}.`,
      });
      continue;
    }

    const piiStatus = String(rawEntry.piiStatus ?? '');
    if (!ALLOWED_PII_STATUSES.has(piiStatus)) {
      errors.push({
        materialId: rawEntry.materialId,
        reason: `APPROVED entry blocked by PII allowlist: piiStatus=${piiStatus} (require CLEAN or REDACTED_VERIFIED); refusing silent skip.`,
      });
      continue;
    }

    if (!ALLOWED_SUBJECT_IDS.has(rawEntry.subjectId)) {
      errors.push({
        materialId: rawEntry.materialId,
        reason: `Invalid subjectId "${String(rawEntry.subjectId)}".`,
      });
      continue;
    }

    const remEntry = remediationMap.get(rawEntry.materialId) ?? null;
    const manifestDerivPath =
      typeof rawEntry.sanitizedAssetPath === 'string' && rawEntry.sanitizedAssetPath.trim()
        ? rawEntry.sanitizedAssetPath.trim()
        : null;
    const remDerivPath =
      remEntry && typeof remEntry.derivativePath === 'string' && remEntry.derivativePath.trim()
        ? remEntry.derivativePath.trim()
        : null;
    const manifestDerivSha = normalizeSha(rawEntry.sanitizedSha256);
    const remDerivSha = normalizeSha(remEntry?.derivativeSha256);
    const rawManifestSha = normalizeSha(rawEntry.sha256);

    const requiresDerivative = piiStatus === 'REDACTED_VERIFIED';
    const usesDerivative = requiresDerivative || Boolean(manifestDerivPath || remDerivPath);

    let sourcePath = null;
    let expectedSha = null;
    let pageCount =
      typeof rawEntry.pageCount === 'number' && Number.isInteger(rawEntry.pageCount)
        ? rawEntry.pageCount
        : null;

    if (usesDerivative) {
      if (
        manifestDerivPath &&
        remDerivPath &&
        manifestDerivPath.normalize('NFC') !== remDerivPath.normalize('NFC')
      ) {
        errors.push({
          materialId: rawEntry.materialId,
          reason: 'Derivative path mismatch between publication manifest and remediation index.',
        });
        continue;
      }
      const chosenDerivRel = manifestDerivPath ?? remDerivPath;
      if (!chosenDerivRel) {
        errors.push({
          materialId: rawEntry.materialId,
          reason:
            'REDACTED_VERIFIED record lacks sanitizedAssetPath; refusing fallback to raw original PDF.',
        });
        continue;
      }
      if (remEntry) {
        if (remEntry.verificationPassed !== true) {
          errors.push({
            materialId: rawEntry.materialId,
            reason: 'Remediation index entry has verificationPassed !== true; refusing to stage.',
          });
          continue;
        }
        if (typeof remEntry.piiHitsAfter === 'number' && remEntry.piiHitsAfter > 0) {
          errors.push({
            materialId: rawEntry.materialId,
            reason: `Remediation index reports piiHitsAfter=${remEntry.piiHitsAfter}; refusing to stage.`,
          });
          continue;
        }
        const remSrcSha = normalizeSha(remEntry.sourceSha256);
        if (remSrcSha && rawManifestSha && remSrcSha !== rawManifestSha) {
          errors.push({
            materialId: rawEntry.materialId,
            reason: 'Remediation index sourceSha256 does not match manifest raw sha256.',
          });
          continue;
        }
        if (typeof remEntry.pageCountDerivative === 'number') {
          pageCount = remEntry.pageCountDerivative;
        }
      }
      if (requiresDerivative && !manifestDerivSha) {
        errors.push({
          materialId: rawEntry.materialId,
          reason:
            'REDACTED_VERIFIED record MUST declare a valid 64-hex sanitizedSha256 in manifest; refusing fallback.',
        });
        continue;
      }
      if (manifestDerivSha && remDerivSha && manifestDerivSha !== remDerivSha) {
        errors.push({
          materialId: rawEntry.materialId,
          reason: 'sanitizedSha256 mismatch between publication manifest and remediation index.',
        });
        continue;
      }
      expectedSha = manifestDerivSha ?? remDerivSha;
      if (!expectedSha) {
        errors.push({
          materialId: rawEntry.materialId,
          reason: 'Derivative PDF missing valid 64-hex sanitizedSha256/derivativeSha256.',
        });
        continue;
      }
      if (requiresDerivative && rawManifestSha && expectedSha === rawManifestSha) {
        errors.push({
          materialId: rawEntry.materialId,
          reason: 'REDACTED_VERIFIED sanitizedSha256 matches raw unredacted sha256; refusing to stage.',
        });
        continue;
      }
      const derivRes = resolveSanitizedMaterial(rootConfig, chosenDerivRel);
      sourcePath = derivRes.resolvedPath;
      if (!sourcePath) {
        errors.push({
          materialId: rawEntry.materialId,
          reason: 'Derivative file missing, symlinked, or outside `.sanitized-materials/`.',
          searchedLocations: derivRes.searchedLocations,
        });
        continue;
      }
    } else {
      const ext = String(rawEntry.extension ?? '').toLowerCase().replace(/^\./, '');
      if (ext !== 'pdf') {
        errors.push({
          materialId: rawEntry.materialId,
          reason: `APPROVED entry has non-PDF format (.${ext}) without sanitized PDF derivative; convert offline first.`,
        });
        continue;
      }
      if (!rawManifestSha) {
        errors.push({
          materialId: rawEntry.materialId,
          reason: 'Manifest entry missing valid 64-hex sha256.',
        });
        continue;
      }
      expectedSha = rawManifestSha;
      const rawRes = resolveRawSourceMaterial(rootConfig, rawEntry.relativePath);
      sourcePath = rawRes.resolvedPath;
      if (!sourcePath) {
        errors.push({
          materialId: rawEntry.materialId,
          reason: 'Raw source file missing, symlinked, or outside allowed read-only roots.',
          searchedLocations: rawRes.searchedLocations,
        });
        continue;
      }
    }

    const stat = fs.statSync(sourcePath);
    if (stat.size <= 0) {
      errors.push({ materialId: rawEntry.materialId, reason: 'PDF file is empty (0 bytes).' });
      continue;
    }
    if (stat.size > MAX_STATIC_ASSET_BYTES) {
      errors.push({
        materialId: rawEntry.materialId,
        reason: `File size ${stat.size} B exceeds 25 MiB Cloudflare Workers Static Assets limit.`,
      });
      continue;
    }
    if (!hasPdfMagicHeader(sourcePath)) {
      errors.push({
        materialId: rawEntry.materialId,
        reason: 'File failed `%PDF-` magic header check.',
      });
      continue;
    }

    const actualSha = sha256File(sourcePath);
    if (actualSha !== expectedSha) {
      errors.push({
        materialId: rawEntry.materialId,
        reason: `SHA-256 mismatch (expected=${expectedSha.slice(0, 12)} actual=${actualSha.slice(0, 12)}).`,
      });
      continue;
    }
    if (usesDerivative && rawManifestSha && actualSha === rawManifestSha) {
      errors.push({
        materialId: rawEntry.materialId,
        reason: 'Derivative file byte-identical to raw unredacted source PDF; refusing.',
      });
      continue;
    }

    const sha8 = actualSha.slice(0, 8);
    const objectKey = `materials/${rawEntry.subjectId}/${rawEntry.materialId}-${sha8}.pdf`;
    if (!TARGET_KEY_RE.test(objectKey)) {
      errors.push({
        materialId: rawEntry.materialId,
        reason: `Derived target key failed ASCII safety pattern: ${objectKey}`,
      });
      continue;
    }
    const declaredKey =
      typeof rawEntry.r2ObjectKey === 'string' && rawEntry.r2ObjectKey.trim()
        ? rawEntry.r2ObjectKey.trim()
        : null;
    if (declaredKey && declaredKey !== objectKey) {
      errors.push({
        materialId: rawEntry.materialId,
        reason: `Derived objectKey (${objectKey}) diverges from manifest r2ObjectKey (${declaredKey}).`,
      });
      continue;
    }
    if (seenObjectKeys.has(objectKey)) {
      errors.push({
        materialId: rawEntry.materialId,
        reason: `Target path collision on ${objectKey} (already assigned to ${seenObjectKeys.get(objectKey)}).`,
      });
      continue;
    }
    seenObjectKeys.set(objectKey, rawEntry.materialId);

    const sourceKind = classifySourceKind(rawEntry, remEntry, usesDerivative);
    const item = {
      materialId: rawEntry.materialId,
      subjectId: rawEntry.subjectId,
      sourceKind,
      publicationStatus: rawStatus,
      piiStatus,
      objectKey,
      publicPath: `/${objectKey}`,
      bytes: stat.size,
      sha256: actualSha,
      pageCount,
      sourcePath,
      destPath: path.join(outDirAbs, ...objectKey.split('/')),
    };
    byCanonicalId.set(item.materialId, item);
    queue.push(item);
  }

  const resolvedAliasMappings = [];
  for (const am of aliasMappings) {
    const target = byCanonicalId.get(am.canonicalMaterialId);
    if (target) {
      resolvedAliasMappings.push({
        aliasMaterialId: am.aliasMaterialId,
        canonicalMaterialId: am.canonicalMaterialId,
        objectKey: target.objectKey,
        publicPath: target.publicPath,
      });
    }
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
        const rel = path.relative(outDirAbs, existing).split(path.sep).join('/');
        if (opts.execute && errors.length === 0) fs.unlinkSync(existing);
        removedStale.push(rel);
      }
    }
  }

  if (opts.execute && errors.length === 0) {
    if (!fs.existsSync(outDirAbs)) {
      console.error(
        `Error: output directory "${opts.outDir}" does not exist. Run \`npm run build\` first.`,
      );
      process.exit(2);
    }
    for (const item of queue) {
      fs.mkdirSync(path.dirname(item.destPath), { recursive: true });
      fs.copyFileSync(item.sourcePath, item.destPath);
      const copiedSha = sha256File(item.destPath);
      if (copiedSha !== item.sha256) {
        fs.unlinkSync(item.destPath);
        errors.push({
          materialId: item.materialId,
          reason: 'Post-copy SHA-256 verification failed.',
        });
        continue;
      }
      staged.push({ materialId: item.materialId, publicPath: item.publicPath, bytes: item.bytes });
    }
  }

  let totalStagedBytes = 0;
  let largest = { bytes: 0, materialId: null };
  const kindCounts = {
    raw_clean: 0,
    sanitized_derivative: 0,
    redacted_derivative: 0,
    docx_pdf_derivative: 0,
    optimized_derivative: 0,
    image_pdf_derivative: 0,
  };
  for (const q of queue) {
    totalStagedBytes += q.bytes;
    kindCounts[q.sourceKind] = (kindCounts[q.sourceKind] ?? 0) + 1;
    if (q.bytes > largest.bytes) {
      largest = { bytes: q.bytes, materialId: q.materialId };
    }
  }

  const mode = opts.execute ? 'EXECUTE' : 'DRY_RUN';
  // Sanitized public asset manifest: ZERO local absolute paths, workspace raw folders, or original filenames.
  const publicAssetManifest = {
    schemaVersion: '1.1.0',
    generatedAt: new Date().toISOString(),
    mode,
    hostingStrategy: 'cloudflare-workers-static-assets-option-b-plus',
    limits: {
      maxSingleFileBytes: MAX_STATIC_ASSET_BYTES,
      freePlanMaxFiles: FREE_PLAN_MAX_FILES,
    },
    counts: {
      totalManifestEntries: statusTotals.totalManifestEntries,
      uniqueManifestEntries: statusTotals.totalManifestEntries - statusTotals.duplicateAliases,
      duplicateAliases: statusTotals.duplicateAliases,
      approvedPublicPdfs: queue.length,
      rawClean: kindCounts.raw_clean,
      sanitizedDerivatives: kindCounts.sanitized_derivative,
      redactedDerivatives: kindCounts.redacted_derivative,
      docxPdfDerivatives: kindCounts.docx_pdf_derivative,
      optimizedDerivatives: kindCounts.optimized_derivative,
      imagePdfDerivatives: kindCounts.image_pdf_derivative,
      redactedOrSanitizedTotal:
        kindCounts.sanitized_derivative + kindCounts.redacted_derivative,
      replaced: statusTotals.replaced,
      officialExternalLinks: statusTotals.officialExternalLinks,
      localOnly: statusTotals.localOnly,
      pendingOwnerReview: statusTotals.pendingOwnerReview,
      holdPrivacy: statusTotals.holdPrivacy,
      redactionRequired: statusTotals.redactionRequired,
      otherNotEligible: statusTotals.otherNotEligible,
      refusedByPolicy: refused.length,
      totalStagedBytes,
      totalStagedMiB: Number((totalStagedBytes / (1024 * 1024)).toFixed(2)),
      largestAssetBytes: largest.bytes,
      largestAssetMiB: Number((largest.bytes / (1024 * 1024)).toFixed(2)),
      largestAssetMaterialId: largest.materialId,
    },
    aliasMappings: resolvedAliasMappings,
    assets: queue.map((q) => ({
      materialId: q.materialId,
      subjectId: q.subjectId,
      sourceKind: q.sourceKind,
      publicationStatus: q.publicationStatus,
      piiStatus: q.piiStatus,
      objectKey: q.objectKey,
      publicPath: q.publicPath,
      bytes: q.bytes,
      sha256: q.sha256,
      pageCount: q.pageCount,
    })),
  };

  let wroteManifestPath = null;
  if ((opts.execute || opts.writeManifest) && errors.length === 0) {
    const manifestOutAbs = path.resolve(cwd, opts.manifestOut);
    fs.mkdirSync(path.dirname(manifestOutAbs), { recursive: true });
    fs.writeFileSync(manifestOutAbs, `${JSON.stringify(publicAssetManifest, null, 2)}\n`, 'utf8');
    wroteManifestPath = path.relative(cwd, manifestOutAbs).split(path.sep).join('/');
  }

  const report = {
    ok: errors.length === 0,
    mode,
    outDir: path.relative(cwd, outDirAbs).split(path.sep).join('/') || '.',
    wroteManifestPath,
    discovery: {
      isWorktree: rootConfig.isWorktree,
      explicitSourceOverride: rootConfig.explicitSourceOverride,
      explicitSanitizedOverride: rootConfig.explicitSanitizedOverride,
      sourceRoots: rootConfig.sourceBaseDirs.map((d) => formatRootLabel(d, rootConfig)),
      sanitizedRoots: rootConfig.sanitizedDirs.map((d) => formatRootLabel(d, rootConfig)),
      remediationIndices: remediationIndexLabels,
    },
    allowedPublicationStatuses: [...ALLOWED_PUBLICATION_STATUSES],
    allowedPiiStatuses: [...ALLOWED_PII_STATUSES],
    counts: {
      ...publicAssetManifest.counts,
      inspected: statusTotals.totalManifestEntries,
      eligibleUniquePdfs: queue.length,
      refusedByStatus,
      staged: staged.length,
      removedStale: removedStale.length,
      errors: errors.length,
    },
    removedStale,
    errors,
    publicAssetManifest: opts.json ? publicAssetManifest : undefined,
  };

  if (opts.json) {
    console.log(JSON.stringify(report, null, 2));
  } else {
    console.log(
      `[stage-static-materials] mode=${mode} outDir=${opts.outDir} inspected=${report.counts.inspected} eligible=${queue.length} (${publicAssetManifest.counts.totalStagedMiB} MiB, max=${publicAssetManifest.counts.largestAssetMiB} MiB) refused=${refused.length} errors=${errors.length}`,
    );
    console.log(
      `  roots: worktree=${rootConfig.isWorktree} sourceRoots=[${report.discovery.sourceRoots.join(', ')}] sanitizedRoots=[${report.discovery.sanitizedRoots.join(', ')}]`,
    );
    console.log('  refusedByStatus:', JSON.stringify(refusedByStatus));
    if (queue.length === 0 && errors.length === 0) {
      console.log('  No materials are approved + PII-clean PDFs. Nothing to stage (default-deny).');
    } else if (queue.length > 0) {
      console.log(
        `  bySourceKind: raw_clean=${kindCounts.raw_clean} sanitized=${kindCounts.sanitized_derivative} redacted=${kindCounts.redacted_derivative} docx_pdf=${kindCounts.docx_pdf_derivative} optimized=${kindCounts.optimized_derivative} image_pdf=${kindCounts.image_pdf_derivative}`,
      );
      for (const q of publicAssetManifest.assets) {
        console.log(
          `  ${opts.execute ? 'COPIED' : 'PLAN  '} ${q.materialId} [${q.sourceKind}] -> ${q.publicPath} (${q.bytes} B)`,
        );
      }
    }
    if (wroteManifestPath) {
      console.log(`  WROTE manifest: ${wroteManifestPath}`);
    }
    if (removedStale.length > 0) {
      console.log(
        `  ${opts.execute ? 'REMOVED' : 'WOULD_REMOVE'} stale files: ${removedStale.length}`,
      );
    }
    if (errors.length > 0) {
      for (const e of errors) {
        const searched =
          Array.isArray(e.searchedLocations) && e.searchedLocations.length > 0
            ? ` (searched: ${e.searchedLocations.join(' | ')})`
            : '';
        console.error(`  ERROR ${e.materialId}: ${e.reason}${searched}`);
      }
    }
  }

  process.exit(errors.length === 0 ? 0 : 1);
}

main();
