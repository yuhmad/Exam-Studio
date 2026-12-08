#!/usr/bin/env node
/**
 * Exam Studio v1.0.0 — Final Review Handover Bundle Packager (§21)
 *
 * Pure Node ESM using system `zip` / `unzip` + Node `crypto` SHA-256.
 * Creates a lightweight, rights-safe final review ZIP containing governance
 * docs, audits, architecture specs, content reports, deployment docs, evidence
 * screenshots, and subject pack `manifest.json` files.
 *
 * Strictly REFUSES:
 *   - node_modules/, .git/, dist/, .work/, .extracted/, .wrangler/
 *   - Raw source material directories (CNPM IT3180/, ML&DM IT3190/, PTTKHT IT3120/)
 *   - .env*, .dev.vars*, public/materials-local/
 *   - Any raw PDF / Office binary document (.pdf, .docx, .doc, .pptx, .ppt, .xlsx)
 *   - Any symlink escaping workspace or pointing to blocked areas
 *   - Any single file > 5 MiB (default 5,242,880 bytes)
 *
 * Usage:
 *   node scripts/pack_handover.mjs --dry-run
 *   node scripts/pack_handover.mjs --out Exam-Studio-v1.0.0-Final-Review.zip
 *   node scripts/pack_handover.mjs --allow-missing-screenshots --out /tmp/preview.zip
 */

import { spawnSync } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import process from 'node:process';

const DEFAULT_OUT = 'Exam-Studio-v1.0.0-Final-Review.zip';
const DEFAULT_MANIFEST_OUT = 'docs/evidence/HANDOVER-MANIFEST.json';
const DEFAULT_SHA_OUT = 'docs/evidence/HANDOVER-ZIP.sha256';
const DEFAULT_SCREENSHOTS_DIR = 'docs/evidence/screenshots';
const DEFAULT_MAX_FILE_BYTES = 5 * 1024 * 1024; // 5 MiB strict limit

const MANDATORY_SCREENSHOTS = [
  '01-hub-desktop-light.png',
  '02-hub-desktop-dark.png',
  '03-subject-it3190-overview.png',
  '04-subject-it3180-overview.png',
  '05-subject-it3120-overview.png',
  '06-roadmap-coverage.png',
  '07-theory-katex-lesson.png',
  '08-figure-diagram-zoom.png',
  '09-cheat-sheet-print.png',
  '10-flashcards-active.png',
  '11-practice-verified-hint.png',
  '12-practice-conflicting-honest.png',
  '13-mock-exam-active.png',
  '14-mock-exam-report.png',
  '15-original-exam-viewer.png',
  '16-pdf-document-viewer.png',
  '17-local-custom-pdf-indexeddb.png',
  '18-mistakes-backup-mobile.png',
];

const EXACT_REQUIRED_FILES = [
  'PROJECT_CONTRACT.md',
  'AGENTS.md',
  'README.md',
  'wrangler.jsonc',
  'docs/MASTER-PLAN.md',
  'docs/PROGRESS.md',
  'docs/DECISIONS.md',
  'docs/RISK-REGISTER.md',
  'docs/project-state.json',
];

const OPTIONAL_ROOT_FILES = ['RELEASE-REPORT.md'];

const RECURSIVE_INCLUDE_DIRS = [
  'docs/audit',
  'docs/content',
  'docs/deployment',
  'docs/evidence',
];

const BLOCKED_TOP_DIRS = new Set([
  'node_modules',
  'CNPM IT3180',
  'ML&DM IT3190',
  'PTTKHT IT3120',
  '.work',
  '.extracted',
  'dist',
  'dist-ssr',
  'build',
  '.git',
  '.wrangler',
  '.venv',
]);

const BLOCKED_EXTENSIONS = new Set([
  '.pdf',
  '.docx',
  '.doc',
  '.pptx',
  '.ppt',
  '.xlsx',
  '.zip',
  '.rar',
  '.7z',
  '.tar',
  '.gz',
  '.pem',
  '.key',
]);

const OS_JUNK_BASENAMES = new Set(['.DS_Store', 'Thumbs.db', 'desktop.ini']);

function printHelp() {
  console.log(`Exam Studio — Final Review Handover Packager

Usage:
  node scripts/pack_handover.mjs [options]

Options:
  --out <path>                  Output ZIP path (default: ${DEFAULT_OUT})
  --manifest-out <path>         Manifest JSON path (default: ${DEFAULT_MANIFEST_OUT})
  --sha-out <path>              ZIP SHA-256 checksum path (default: ${DEFAULT_SHA_OUT})
  --screenshots-dir <path>      Screenshots dir (default: ${DEFAULT_SCREENSHOTS_DIR})
  --max-file-bytes <n>          Max allowed single file size in bytes (default: ${DEFAULT_MAX_FILE_BYTES})
  --dry-run                     Inspect included files & screenshots without writing any files
  --allow-missing-screenshots   Allow creating ZIP even if some of the 18 screenshots are missing
  --json                        Output machine-readable JSON summary
  -h, --help                    Show this help message
`);
}

function parseArgs(argv) {
  const opts = {
    out: DEFAULT_OUT,
    manifestOut: DEFAULT_MANIFEST_OUT,
    shaOut: DEFAULT_SHA_OUT,
    screenshotsDir: DEFAULT_SCREENSHOTS_DIR,
    maxFileBytes: DEFAULT_MAX_FILE_BYTES,
    dryRun: false,
    allowMissingScreenshots: false,
    json: false,
    help: false,
  };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === '-h' || arg === '--help') opts.help = true;
    else if (arg === '--dry-run') opts.dryRun = true;
    else if (arg === '--allow-missing-screenshots') opts.allowMissingScreenshots = true;
    else if (arg === '--json') opts.json = true;
    else if (arg === '--out') {
      opts.out = argv[++i] ?? '';
      if (!opts.out) throw new Error('Missing value for --out');
    } else if (arg.startsWith('--out=')) opts.out = arg.slice('--out='.length);
    else if (arg === '--manifest-out') {
      opts.manifestOut = argv[++i] ?? '';
      if (!opts.manifestOut) throw new Error('Missing value for --manifest-out');
    } else if (arg.startsWith('--manifest-out=')) {
      opts.manifestOut = arg.slice('--manifest-out='.length);
    } else if (arg === '--sha-out') {
      opts.shaOut = argv[++i] ?? '';
      if (!opts.shaOut) throw new Error('Missing value for --sha-out');
    } else if (arg.startsWith('--sha-out=')) {
      opts.shaOut = arg.slice('--sha-out='.length);
    } else if (arg === '--screenshots-dir') {
      opts.screenshotsDir = argv[++i] ?? '';
      if (!opts.screenshotsDir) throw new Error('Missing value for --screenshots-dir');
    } else if (arg.startsWith('--screenshots-dir=')) {
      opts.screenshotsDir = arg.slice('--screenshots-dir='.length);
    } else if (arg === '--max-file-bytes') {
      const n = Number.parseInt(argv[++i] ?? '', 10);
      if (!Number.isInteger(n) || n <= 0) throw new Error('Invalid integer for --max-file-bytes');
      opts.maxFileBytes = n;
    } else if (arg.startsWith('--max-file-bytes=')) {
      const n = Number.parseInt(arg.slice('--max-file-bytes='.length), 10);
      if (!Number.isInteger(n) || n <= 0) throw new Error('Invalid integer for --max-file-bytes');
      opts.maxFileBytes = n;
    } else {
      throw new Error(`Unknown argument: ${arg}`);
    }
  }
  return opts;
}

function toPosix(relPath) {
  return relPath.split(path.sep).join('/');
}

function sha256File(filePath) {
  const hash = crypto.createHash('sha256');
  const fd = fs.openSync(filePath, 'r');
  const buf = Buffer.allocUnsafe(512 * 1024);
  try {
    let n;
    while ((n = fs.readSync(fd, buf, 0, buf.length, null)) > 0) {
      hash.update(n === buf.length ? buf : buf.subarray(0, n));
    }
  } finally {
    fs.closeSync(fd);
  }
  return hash.digest('hex');
}

function formatSize(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KiB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MiB`;
}

function checkBlockedPath(relPosix) {
  const nfc = relPosix.normalize('NFC');
  const segments = nfc.split('/').filter(Boolean);
  if (segments.length === 0) return 'Empty path';
  if (segments.includes('..')) return 'Path traversal segment ".."';
  if (BLOCKED_TOP_DIRS.has(segments[0])) return `Forbidden directory "${segments[0]}/"`;
  for (const seg of segments) {
    if (BLOCKED_TOP_DIRS.has(seg)) return `Forbidden nested directory "${seg}/"`;
    if (seg === '.env' || seg.startsWith('.env.')) return `Forbidden environment file "${seg}"`;
    if (seg === '.dev.vars' || seg.startsWith('.dev.vars.')) return `Forbidden wrangler secret file "${seg}"`;
  }
  if (nfc.startsWith('public/materials-local/')) return 'Forbidden local-only materials mount';
  const base = segments[segments.length - 1];
  const ext = path.extname(base).toLowerCase();
  if (BLOCKED_EXTENSIONS.has(ext)) return `Forbidden binary/archive/key extension "${ext}"`;
  return null;
}

function collectRecursive(rootAbs, relDir, outList, skippedJunk, policyViolations, excludeRelSet) {
  const dirAbs = path.join(rootAbs, relDir);
  if (!fs.existsSync(dirAbs)) return;
  const stat = fs.lstatSync(dirAbs);
  if (stat.isSymbolicLink()) {
    policyViolations.push({ path: relDir, reason: 'Refused symlink directory.' });
    return;
  }
  if (!stat.isDirectory()) return;

  const entries = fs.readdirSync(dirAbs).sort();
  for (const entry of entries) {
    if (OS_JUNK_BASENAMES.has(entry) || entry.startsWith('._')) {
      skippedJunk.push(toPosix(path.join(relDir, entry)));
      continue;
    }
    const childRel = toPosix(path.join(relDir, entry));
    if (excludeRelSet.has(childRel)) continue;

    const childAbs = path.join(dirAbs, entry);
    const lstat = fs.lstatSync(childAbs);
    if (lstat.isSymbolicLink()) {
      policyViolations.push({ path: childRel, reason: 'Refused symlink file/dir.' });
      continue;
    }
    if (lstat.isDirectory()) {
      const blocked = checkBlockedPath(`${childRel}/`);
      if (blocked) {
        policyViolations.push({ path: childRel, reason: blocked });
        continue;
      }
      collectRecursive(rootAbs, childRel, outList, skippedJunk, policyViolations, excludeRelSet);
    } else if (lstat.isFile()) {
      outList.push(childRel);
    }
  }
}

function getGitMetadata(cwd) {
  const headRes = spawnSync('git', ['rev-parse', '--verify', 'HEAD'], { cwd, encoding: 'utf8' });
  const branchRes = spawnSync('git', ['symbolic-ref', '--short', 'HEAD'], { cwd, encoding: 'utf8' });
  const head = headRes.status === 0 ? headRes.stdout.trim() : null;
  const branch = branchRes.status === 0 ? branchRes.stdout.trim() : null;
  let dirty = null;
  if (head) {
    const stRes = spawnSync('git', ['status', '--porcelain'], { cwd, encoding: 'utf8' });
    dirty = stRes.status === 0 ? stRes.stdout.trim().length > 0 : null;
  }
  return { head, branch, dirty };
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
  const outZipAbs = path.resolve(cwd, opts.out);
  const manifestAbs = path.resolve(cwd, opts.manifestOut);
  const shaAbs = path.resolve(cwd, opts.shaOut);
  const screenshotsAbs = path.resolve(cwd, opts.screenshotsDir);

  const manifestRel = toPosix(path.relative(cwd, manifestAbs));
  const shaRel = toPosix(path.relative(cwd, shaAbs));
  const manifestInsideRepo = !manifestRel.startsWith('..') && !path.isAbsolute(manifestRel);

  // Exclude self-generated checksum / manifest during discovery (manifest added freshly on build)
  const excludeRelSet = new Set([manifestRel, shaRel]);

  const candidateSet = new Set();
  const missingRequired = [];
  const skippedJunk = [];
  const policyViolations = [];

  // 1. Exact required governance/root files
  for (const rel of EXACT_REQUIRED_FILES) {
    const abs = path.join(cwd, rel);
    if (!fs.existsSync(abs)) {
      missingRequired.push(rel);
      continue;
    }
    const ls = fs.lstatSync(abs);
    if (ls.isSymbolicLink() || !ls.isFile()) {
      policyViolations.push({ path: rel, reason: 'Expected regular file, not symlink/directory.' });
      continue;
    }
    candidateSet.add(rel);
  }

  // 2. Optional root release report
  for (const rel of OPTIONAL_ROOT_FILES) {
    const abs = path.join(cwd, rel);
    if (fs.existsSync(abs) && fs.lstatSync(abs).isFile()) {
      candidateSet.add(rel);
    }
  }

  // 3. docs/architecture/*.md
  const archDir = path.join(cwd, 'docs/architecture');
  if (fs.existsSync(archDir) && fs.statSync(archDir).isDirectory()) {
    for (const entry of fs.readdirSync(archDir).sort()) {
      if (OS_JUNK_BASENAMES.has(entry) || entry.startsWith('._')) continue;
      if (!entry.endsWith('.md')) continue;
      const rel = `docs/architecture/${entry}`;
      const ls = fs.lstatSync(path.join(archDir, entry));
      if (ls.isSymbolicLink()) {
        policyViolations.push({ path: rel, reason: 'Refused symlink file.' });
        continue;
      }
      if (ls.isFile()) candidateSet.add(rel);
    }
  }

  // 4. Recursive include dirs: docs/audit, docs/content, docs/deployment, docs/evidence
  for (const dir of RECURSIVE_INCLUDE_DIRS) {
    const found = [];
    collectRecursive(cwd, dir, found, skippedJunk, policyViolations, excludeRelSet);
    for (const rel of found) candidateSet.add(rel);
  }

  // 5. public/packs/*/manifest.json
  const packsDir = path.join(cwd, 'public/packs');
  if (fs.existsSync(packsDir) && fs.statSync(packsDir).isDirectory()) {
    for (const sub of fs.readdirSync(packsDir).sort()) {
      const mRel = `public/packs/${sub}/manifest.json`;
      const mAbs = path.join(cwd, mRel);
      if (fs.existsSync(mAbs)) {
        const ls = fs.lstatSync(mAbs);
        if (ls.isSymbolicLink()) {
          policyViolations.push({ path: mRel, reason: 'Refused symlink file.' });
        } else if (ls.isFile()) {
          candidateSet.add(mRel);
        }
      }
    }
  }

  // 6. Enforce security, path safety, and strict <= 5 MiB per-file gate
  const sortedRels = [...candidateSet].sort((a, b) => a.localeCompare(b));
  const files = [];
  for (const rel of sortedRels) {
    const blockedReason = checkBlockedPath(rel);
    if (blockedReason) {
      policyViolations.push({ path: rel, reason: blockedReason });
      continue;
    }
    const abs = path.resolve(cwd, rel);
    if (!abs.startsWith(cwd + path.sep)) {
      policyViolations.push({ path: rel, reason: 'Resolved path escapes workspace root.' });
      continue;
    }
    const st = fs.statSync(abs);
    if (st.size > opts.maxFileBytes) {
      policyViolations.push({
        path: rel,
        reason: `File size ${st.size} B (${formatSize(st.size)}) exceeds max allowed ${opts.maxFileBytes} B (${formatSize(opts.maxFileBytes)}).`,
      });
      continue;
    }
    files.push({
      path: rel,
      sizeBytes: st.size,
      sha256: sha256File(abs),
    });
  }

  // 7. Check 18 mandatory screenshots under docs/evidence/screenshots/
  const screenshotsPresent = [];
  const screenshotsMissing = [];
  const screenshotsEmpty = [];
  for (const filename of MANDATORY_SCREENSHOTS) {
    const sAbs = path.join(screenshotsAbs, filename);
    if (!fs.existsSync(sAbs) || !fs.statSync(sAbs).isFile()) {
      screenshotsMissing.push(filename);
    } else if (fs.statSync(sAbs).size === 0) {
      screenshotsEmpty.push(filename);
      screenshotsMissing.push(filename);
    } else {
      screenshotsPresent.push(filename);
    }
  }

  const totalUncompressedBytes = files.reduce((a, f) => a + f.sizeBytes, 0);
  const git = getGitMetadata(cwd);
  const generatedAt = new Date().toISOString();

  const manifestDoc = {
    schemaVersion: '1.0.0',
    product: 'Exam Studio v1.0.0 — Final Exam Edition',
    generatedAt,
    archiveFilename: path.basename(outZipAbs),
    maxFileBytesPolicy: opts.maxFileBytes,
    git,
    screenshots: {
      directory: toPosix(path.relative(cwd, screenshotsAbs)),
      requiredCount: MANDATORY_SCREENSHOTS.length,
      presentCount: screenshotsPresent.length,
      missingCount: screenshotsMissing.length,
      emptyCount: screenshotsEmpty.length,
      present: screenshotsPresent,
      missing: screenshotsMissing,
    },
    counts: {
      totalFiles: files.length,
      totalUncompressedBytes,
      missingRequiredDocs: missingRequired.length,
      policyViolations: policyViolations.length,
    },
    missingRequiredDocs: missingRequired,
    files,
  };

  if (opts.dryRun) {
    const dryOk = policyViolations.length === 0;
    const report = {
      ok: dryOk,
      mode: 'DRY_RUN',
      wouldFailRealBuild:
        !dryOk ||
        missingRequired.length > 0 ||
        (screenshotsMissing.length > 0 && !opts.allowMissingScreenshots),
      targetZipPath: outZipAbs,
      manifestPath: manifestAbs,
      shaPath: shaAbs,
      skippedOsJunk: skippedJunk.length,
      policyViolations,
      manifest: manifestDoc,
    };
    if (opts.json) {
      console.log(JSON.stringify(report, null, 2));
    } else {
      console.log('=== Exam Studio Handover Packager [DRY RUN] ===');
      console.log(`Target ZIP         : ${outZipAbs}`);
      console.log(`Manifest (on build): ${manifestRel}`);
      console.log(`SHA-256  (on build): ${shaRel}`);
      console.log(`Git HEAD           : ${git.head ?? '(unborn / uncommitted)'} (branch: ${git.branch ?? 'n/a'})`);
      console.log(`Max file size gate : ${formatSize(opts.maxFileBytes)} (${opts.maxFileBytes} B)`);
      console.log('');
      console.log(`Files staged       : ${files.length} (${formatSize(totalUncompressedBytes)} uncompressed)`);
      console.log(`OS junk skipped    : ${skippedJunk.length}`);
      console.log(`Missing req docs   : ${missingRequired.length}`);
      if (missingRequired.length > 0) {
        missingRequired.forEach((f) => console.log(`  - [MISSING DOC] ${f}`));
      }
      console.log(`Policy violations  : ${policyViolations.length}`);
      if (policyViolations.length > 0) {
        policyViolations.forEach((v) => console.log(`  - [REFUSED] ${v.path}: ${v.reason}`));
      }
      console.log('');
      console.log(`Mandatory screenshots (${screenshotsPresent.length}/${MANDATORY_SCREENSHOTS.length} present in ${manifestDoc.screenshots.directory}/):`);
      if (screenshotsMissing.length > 0) {
        console.log(`  Missing (${screenshotsMissing.length}):`);
        screenshotsMissing.forEach((s) => console.log(`    - ${s}`));
      } else {
        console.log('  All 18 mandatory screenshots are present and non-empty.');
      }
      console.log('');
      console.log('Included file list:');
      for (const f of files) {
        console.log(`  ${f.sha256.slice(0, 12)}  ${String(f.sizeBytes).padStart(9, ' ')} B  ${f.path}`);
      }
      console.log('');
      console.log(
        dryOk
          ? 'Dry-run complete (zero files written). Note: real build requires all 18 screenshots unless --allow-missing-screenshots is passed.'
          : 'Dry-run FAILED due to safety/size policy violations.',
      );
    }
    process.exit(dryOk ? 0 : 1);
  }

  // Real build gating
  if (policyViolations.length > 0) {
    console.error(`REFUSED: ${policyViolations.length} safety/size policy violation(s):`);
    for (const v of policyViolations) {
      console.error(`  - ${v.path}: ${v.reason}`);
    }
    process.exit(1);
  }
  if (missingRequired.length > 0) {
    console.error(`REFUSED: ${missingRequired.length} required governance file(s) missing:`);
    for (const m of missingRequired) console.error(`  - ${m}`);
    process.exit(1);
  }
  if (screenshotsMissing.length > 0 && !opts.allowMissingScreenshots) {
    console.error(
      `REFUSED: ${screenshotsMissing.length}/${MANDATORY_SCREENSHOTS.length} mandatory screenshot(s) missing under ${manifestDoc.screenshots.directory}/:`,
    );
    for (const s of screenshotsMissing) console.error(`  - ${s}`);
    console.error('Capture all 18 screenshots first, or pass --allow-missing-screenshots for a draft bundle.');
    process.exit(1);
  }

  // Verify `zip` CLI availability
  const zipCheck = spawnSync('zip', ['-v'], { encoding: 'utf8' });
  if (zipCheck.error || zipCheck.status !== 0) {
    console.error('Error: system `zip` utility not available on PATH.');
    process.exit(1);
  }

  // Write HANDOVER-MANIFEST.json
  fs.mkdirSync(path.dirname(manifestAbs), { recursive: true });
  fs.writeFileSync(manifestAbs, JSON.stringify(manifestDoc, null, 2) + '\n', 'utf8');

  // Prepare zip input path list (relative to cwd)
  const zipPaths = files.map((f) => f.path);
  if (manifestInsideRepo) {
    zipPaths.push(manifestRel);
  }

  // Ensure output dir exists and remove stale archive
  fs.mkdirSync(path.dirname(outZipAbs), { recursive: true });
  if (fs.existsSync(outZipAbs)) {
    fs.unlinkSync(outZipAbs);
  }

  const zipRes = spawnSync('zip', ['-X', '-9', '-q', '-@', outZipAbs], {
    cwd,
    input: zipPaths.join('\n') + '\n',
    encoding: 'utf8',
  });
  if (zipRes.status !== 0) {
    console.error(`Error: zip command failed (exit ${zipRes.status}): ${zipRes.stderr || zipRes.stdout}`);
    process.exit(1);
  }

  // Verify ZIP integrity via `unzip -t`
  const unzipRes = spawnSync('unzip', ['-t', '-q', outZipAbs], { encoding: 'utf8' });
  if (unzipRes.status !== 0) {
    console.error(`Error: archive integrity check (\`unzip -t\`) failed: ${unzipRes.stderr || unzipRes.stdout}`);
    process.exit(1);
  }

  const zipStat = fs.statSync(outZipAbs);
  const zipSha256 = sha256File(outZipAbs);

  // Write shasum-compatible file
  fs.mkdirSync(path.dirname(shaAbs), { recursive: true });
  fs.writeFileSync(shaAbs, `${zipSha256}  ${path.basename(outZipAbs)}\n`, 'utf8');

  const result = {
    ok: true,
    mode: 'BUILD',
    zipAbsolutePath: outZipAbs,
    zipSizeBytes: zipStat.size,
    zipSizeFormatted: formatSize(zipStat.size),
    zipSha256,
    filesArchived: zipPaths.length,
    manifestPath: manifestAbs,
    shaFilePath: shaAbs,
    screenshotsPresent: screenshotsPresent.length,
    screenshotsRequired: MANDATORY_SCREENSHOTS.length,
    allowedMissingScreenshots: opts.allowMissingScreenshots && screenshotsMissing.length > 0,
  };

  if (opts.json) {
    console.log(JSON.stringify(result, null, 2));
  } else {
    console.log('=== Exam Studio Handover Bundle Created ===');
    console.log(`ZIP Path    : ${result.zipAbsolutePath}`);
    console.log(`ZIP Size    : ${result.zipSizeBytes} B (${result.zipSizeFormatted})`);
    console.log(`ZIP SHA-256 : ${result.zipSha256}`);
    console.log(`Files       : ${result.filesArchived} archived (verified via \`unzip -t\`)`);
    console.log(`Screenshots : ${result.screenshotsPresent}/${result.screenshotsRequired}`);
    console.log(`Manifest    : ${result.manifestPath}`);
    console.log(`Checksum    : ${result.shaFilePath}`);
  }
}

main();
