/**
 * Exam Studio — Worktree-Aware & Unicode-Safe Material Root Discovery
 *
 * Pure Node ESM (zero external dependencies, zero hard-coded user paths).
 * Resolves read-only raw subject folders (supporting both `<root>/Subjects/<dir>`
 * and legacy `<root>/<dir>` layouts) and `.sanitized-materials/` derivatives across:
 *   1. Explicit CLI overrides (`--source-root`, `--sanitized-root`)
 *   2. Environment variables (`EXAM_STUDIO_SOURCE_ROOT`, `EXAM_STUDIO_SANITIZED_ROOT`)
 *   3. Automatic Git worktree discovery (`git rev-parse --git-common-dir` -> main repo root)
 *
 * macOS APFS NFD/NFC safe and strictly confined (no symlink traversal, no `..` escape).
 */

import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import process from 'node:process';

export const ALLOWED_SOURCE_ROOTS = [
  'CNPM IT3180',
  'ML&DM IT3190',
  'PTTKHT IT3120',
  'OOP IT3100',
];
export const SUBJECTS_SUBDIR = 'Subjects';
export const SANITIZED_ROOT_NAME = '.sanitized-materials';

export function safeLstat(target) {
  try {
    return fs.lstatSync(target);
  } catch {
    return null;
  }
}

export function safeRealpath(target) {
  try {
    return fs.realpathSync(target);
  } catch {
    return null;
  }
}

export function findChildNoSymlink(parentDir, segment) {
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

export function findChildDirNoSymlink(parentDir, segment) {
  const found = findChildNoSymlink(parentDir, segment);
  if (!found) return null;
  const st = safeLstat(found);
  return st && st.isDirectory() && !st.isSymbolicLink() ? found : null;
}

export function discoverGitMainRepoRoot(cwd) {
  try {
    const raw = execFileSync('git', ['rev-parse', '--git-common-dir'], {
      cwd,
      encoding: 'utf8',
      stdio: ['ignore', 'pipe', 'ignore'],
    }).trim();
    if (!raw) return null;
    const commonAbs = path.resolve(cwd, raw);
    const commonReal = safeRealpath(commonAbs) ?? commonAbs;
    if (path.basename(commonReal) === '.git') {
      return safeRealpath(path.dirname(commonReal)) ?? path.dirname(commonReal);
    }
    const topRaw = execFileSync('git', ['rev-parse', '--show-toplevel'], {
      cwd,
      encoding: 'utf8',
      stdio: ['ignore', 'pipe', 'ignore'],
    }).trim();
    return topRaw ? (safeRealpath(topRaw) ?? path.resolve(cwd, topRaw)) : null;
  } catch {
    return null;
  }
}

function parseRootEntries(value, cwd) {
  const rawItems = Array.isArray(value)
    ? value
    : typeof value === 'string' && value.trim()
      ? value.split(path.delimiter)
      : [];
  const out = [];
  const seen = new Set();
  for (const item of rawItems) {
    const trimmed = String(item ?? '').trim();
    if (!trimmed) continue;
    const resolved = path.resolve(cwd, trimmed);
    const dedupKey = safeRealpath(resolved) ?? resolved;
    if (!seen.has(dedupKey)) {
      seen.add(dedupKey);
      out.push(dedupKey);
    }
  }
  return out;
}

function addUniqueDir(list, seen, candidate) {
  if (!candidate) return;
  const st = safeLstat(candidate);
  if (!st || !st.isDirectory() || st.isSymbolicLink()) return;
  const real = safeRealpath(candidate);
  if (!real || seen.has(real)) return;
  seen.add(real);
  list.push(real);
}

/**
 * Build deterministic search roots for raw sources and sanitized derivatives.
 *
 * When explicit CLI/env overrides are provided, auto-discovery fallback is disabled
 * for that category so callers (and negative fail-closed tests) get strict isolation.
 */
export function buildMaterialRootConfig({
  cwd = process.cwd(),
  sourceRoots = [],
  sanitizedRoots = [],
  env = process.env,
} = {}) {
  const cwdReal = safeRealpath(cwd) ?? path.resolve(cwd);
  const mainRepoRoot = discoverGitMainRepoRoot(cwdReal);
  const isWorktree = Boolean(mainRepoRoot && mainRepoRoot !== cwdReal);

  const cliSourceRoots = parseRootEntries(sourceRoots, cwdReal);
  const envSourceRoots =
    cliSourceRoots.length === 0 ? parseRootEntries(env.EXAM_STUDIO_SOURCE_ROOT, cwdReal) : [];
  const explicitSourceRoots = cliSourceRoots.length > 0 ? cliSourceRoots : envSourceRoots;
  const explicitSourceOverride = explicitSourceRoots.length > 0;

  const cliSanitizedRoots = parseRootEntries(sanitizedRoots, cwdReal);
  const envSanitizedRoots =
    cliSanitizedRoots.length === 0 ? parseRootEntries(env.EXAM_STUDIO_SANITIZED_ROOT, cwdReal) : [];
  const explicitSanitizedRoots =
    cliSanitizedRoots.length > 0 ? cliSanitizedRoots : envSanitizedRoots;
  const explicitSanitizedOverride = explicitSanitizedRoots.length > 0;

  const sourceBaseDirs = [];
  const seenSource = new Set();
  if (explicitSourceOverride) {
    for (const root of explicitSourceRoots) {
      addUniqueDir(sourceBaseDirs, seenSource, root);
    }
  } else {
    addUniqueDir(sourceBaseDirs, seenSource, cwdReal);
    if (mainRepoRoot) addUniqueDir(sourceBaseDirs, seenSource, mainRepoRoot);
  }

  const sanitizedDirs = [];
  const seenSanitized = new Set();
  if (explicitSanitizedOverride) {
    for (const root of explicitSanitizedRoots) {
      const nested = findChildDirNoSymlink(root, SANITIZED_ROOT_NAME);
      if (nested) addUniqueDir(sanitizedDirs, seenSanitized, nested);
      addUniqueDir(sanitizedDirs, seenSanitized, root);
    }
  } else {
    // Worktree `.sanitized-materials/` takes priority over main repo `.sanitized-materials/`.
    const wtSan = findChildDirNoSymlink(cwdReal, SANITIZED_ROOT_NAME);
    if (wtSan) addUniqueDir(sanitizedDirs, seenSanitized, wtSan);
    if (mainRepoRoot) {
      const mainSan = findChildDirNoSymlink(mainRepoRoot, SANITIZED_ROOT_NAME);
      if (mainSan) addUniqueDir(sanitizedDirs, seenSanitized, mainSan);
    }
  }

  return {
    cwd: cwdReal,
    mainRepoRoot,
    isWorktree,
    explicitSourceOverride,
    explicitSanitizedOverride,
    configuredSourceRoots: explicitSourceOverride
      ? explicitSourceRoots
      : [cwdReal, ...(mainRepoRoot && mainRepoRoot !== cwdReal ? [mainRepoRoot] : [])],
    configuredSanitizedRoots: explicitSanitizedOverride
      ? explicitSanitizedRoots
      : [
          path.join(cwdReal, SANITIZED_ROOT_NAME),
          ...(mainRepoRoot && mainRepoRoot !== cwdReal
            ? [path.join(mainRepoRoot, SANITIZED_ROOT_NAME)]
            : []),
        ],
    sourceBaseDirs,
    sanitizedDirs,
  };
}

export function formatRootLabel(absDir, rootConfig) {
  const norm = safeRealpath(absDir) ?? path.resolve(absDir);
  if (norm === rootConfig.cwd) return rootConfig.isWorktree ? '<worktree>' : '<repo>';
  if (rootConfig.mainRepoRoot && norm === rootConfig.mainRepoRoot) return '<main-repo>';
  if (norm === path.join(rootConfig.cwd, SANITIZED_ROOT_NAME)) {
    return `${rootConfig.isWorktree ? '<worktree>' : '<repo>'}/${SANITIZED_ROOT_NAME}`;
  }
  if (
    rootConfig.mainRepoRoot &&
    norm === path.join(rootConfig.mainRepoRoot, SANITIZED_ROOT_NAME)
  ) {
    return `<main-repo>/${SANITIZED_ROOT_NAME}`;
  }
  if (norm.startsWith(`${rootConfig.cwd}${path.sep}`)) {
    const rel = path.relative(rootConfig.cwd, norm).split(path.sep).join('/');
    return `${rootConfig.isWorktree ? '<worktree>' : '<repo>'}/${rel}`;
  }
  if (rootConfig.mainRepoRoot && norm.startsWith(`${rootConfig.mainRepoRoot}${path.sep}`)) {
    const rel = path.relative(rootConfig.mainRepoRoot, norm).split(path.sep).join('/');
    return `<main-repo>/${rel}`;
  }
  return `<configured-root:${path.basename(norm) || 'root'}>`;
}

function splitSafeRelativePath(relativePath) {
  if (
    typeof relativePath !== 'string' ||
    !relativePath ||
    relativePath.startsWith('/') ||
    relativePath.includes('\\') ||
    relativePath.includes('\0')
  ) {
    return null;
  }
  const normalized = relativePath.replace(/^\.\//, '');
  const segments = normalized.split('/');
  if (segments.length < 2 || segments.some((s) => !s || s === '.' || s === '..')) {
    return null;
  }
  return segments;
}

function resolveConfinedSegments(confinedRootDir, segments) {
  const rootReal = safeRealpath(confinedRootDir);
  if (!rootReal) return null;
  const rootSt = safeLstat(confinedRootDir);
  if (!rootSt || !rootSt.isDirectory() || rootSt.isSymbolicLink()) return null;

  const allowedPrefix = `${rootReal}${path.sep}`;
  let current = rootReal;
  for (let i = 0; i < segments.length; i += 1) {
    const next = findChildNoSymlink(current, segments[i]);
    if (!next) return null;
    const st = safeLstat(next);
    if (!st || st.isSymbolicLink()) return null;
    const isLast = i === segments.length - 1;
    if (isLast ? !st.isFile() : !st.isDirectory()) return null;
    current = next;
  }
  const finalReal = safeRealpath(current);
  return finalReal && finalReal.startsWith(allowedPrefix) ? finalReal : null;
}

/**
 * Resolve a raw read-only source material under `<sourceRoot>/Subjects/<subjectDir>/...`
 * or `<sourceRoot>/<subjectDir>/...`. Accepts manifest paths with or without leading `Subjects/`.
 */
export function resolveRawSourceMaterial(rootConfig, relativePath) {
  const segments = splitSafeRelativePath(relativePath);
  if (!segments) {
    return { resolvedPath: null, matchedLayout: null, searchedLocations: ['<invalid-relative-path>'] };
  }

  const subjectSegments =
    segments[0].normalize('NFC') === SUBJECTS_SUBDIR && segments.length >= 3
      ? segments.slice(1)
      : segments;

  const subjectDirName = subjectSegments[0];
  const restSegments = subjectSegments.slice(1);
  const subjectDirNfc = subjectDirName.normalize('NFC');
  if (!ALLOWED_SOURCE_ROOTS.some((r) => r.normalize('NFC') === subjectDirNfc)) {
    return {
      resolvedPath: null,
      matchedLayout: null,
      searchedLocations: [`<disallowed-source-root:${subjectDirName}>`],
    };
  }

  const searchedLocations = [];
  const relDisplay = subjectSegments.join('/');

  for (const baseDir of rootConfig.sourceBaseDirs) {
    const label = formatRootLabel(baseDir, rootConfig);

    // 1. Prefer `<baseDir>/Subjects/<subjectDir>/...` (PO reorganized layout)
    searchedLocations.push(`${label}/${SUBJECTS_SUBDIR}/${relDisplay}`);
    const subjectsParent = findChildDirNoSymlink(baseDir, SUBJECTS_SUBDIR);
    if (subjectsParent) {
      const subjectDir = findChildDirNoSymlink(subjectsParent, subjectDirName);
      if (subjectDir) {
        const hit = resolveConfinedSegments(subjectDir, restSegments);
        if (hit) {
          return { resolvedPath: hit, matchedLayout: 'subjects_subdir', searchedLocations };
        }
      }
    }

    // 2. Fallback `<baseDir>/<subjectDir>/...` (flat legacy root layout)
    searchedLocations.push(`${label}/${relDisplay}`);
    const directSubjectDir = findChildDirNoSymlink(baseDir, subjectDirName);
    if (directSubjectDir) {
      const hit = resolveConfinedSegments(directSubjectDir, restSegments);
      if (hit) {
        return { resolvedPath: hit, matchedLayout: 'root_direct', searchedLocations };
      }
    }
  }

  if (searchedLocations.length === 0) {
    for (const cfgRoot of rootConfig.configuredSourceRoots) {
      const label = formatRootLabel(cfgRoot, rootConfig);
      searchedLocations.push(`${label}/${SUBJECTS_SUBDIR}/${relDisplay} (root missing)`);
      searchedLocations.push(`${label}/${relDisplay} (root missing)`);
    }
  }

  return { resolvedPath: null, matchedLayout: null, searchedLocations };
}

/**
 * Resolve a sanitized/redacted/optimized derivative strictly inside a `.sanitized-materials/`
 * root (worktree `.sanitized-materials/` first, then main repo `.sanitized-materials/`).
 */
export function resolveSanitizedMaterial(rootConfig, relativePath) {
  const segments = splitSafeRelativePath(relativePath);
  if (!segments || segments[0].normalize('NFC') !== SANITIZED_ROOT_NAME) {
    return {
      resolvedPath: null,
      matchedRootLabel: null,
      searchedLocations: ['<invalid-sanitized-relative-path>'],
    };
  }

  const innerSegments = segments.slice(1);
  const innerDisplay = innerSegments.join('/');
  const searchedLocations = [];

  for (const sanDir of rootConfig.sanitizedDirs) {
    const label = formatRootLabel(sanDir, rootConfig);
    searchedLocations.push(`${label}/${innerDisplay}`);
    const hit = resolveConfinedSegments(sanDir, innerSegments);
    if (hit) {
      return { resolvedPath: hit, matchedRootLabel: label, searchedLocations };
    }
  }

  if (searchedLocations.length === 0) {
    for (const cfgRoot of rootConfig.configuredSanitizedRoots) {
      const label = formatRootLabel(cfgRoot, rootConfig);
      searchedLocations.push(`${label}/${innerDisplay} (root missing)`);
    }
  }

  return { resolvedPath: null, matchedRootLabel: null, searchedLocations };
}

/**
 * Discover `remediation-index.json` files across sanitized roots.
 * Returns paths ordered lowest-to-highest precedence so later entries override earlier ones
 * (main repo first, worktree second).
 */
export function discoverRemediationIndexPaths(rootConfig, explicitIndexArg = null) {
  if (explicitIndexArg) {
    const norm = explicitIndexArg.replace(/^\.\//, '');
    if (norm.startsWith(`${SANITIZED_ROOT_NAME}/`)) {
      const res = resolveSanitizedMaterial(rootConfig, norm);
      if (res.resolvedPath) return { paths: [res.resolvedPath], missingExplicit: false };
    }
    const direct = path.resolve(rootConfig.cwd, explicitIndexArg);
    if (fs.existsSync(direct) && fs.statSync(direct).isFile()) {
      return { paths: [safeRealpath(direct) ?? direct], missingExplicit: false };
    }
    return { paths: [], missingExplicit: true };
  }

  const discovered = [];
  // Iterate reverse so main-repo index loads first and worktree index overrides it.
  for (let i = rootConfig.sanitizedDirs.length - 1; i >= 0; i -= 1) {
    const sanDir = rootConfig.sanitizedDirs[i];
    const hit = resolveConfinedSegments(sanDir, ['remediation-index.json']);
    if (hit) discovered.push(hit);
  }
  return { paths: discovered, missingExplicit: false };
}

export function isInsideAnySourceRoot(targetAbs, rootConfig) {
  const targetReal = safeRealpath(targetAbs) ?? path.resolve(targetAbs);
  for (const baseDir of rootConfig.sourceBaseDirs) {
    const subjectsDir = findChildDirNoSymlink(baseDir, SUBJECTS_SUBDIR);
    for (const rawRoot of ALLOWED_SOURCE_ROOTS) {
      for (const parent of [baseDir, subjectsDir].filter(Boolean)) {
        const candidate = path.resolve(parent, rawRoot);
        const candReal = safeRealpath(candidate) ?? candidate;
        if (targetReal === candReal || targetReal.startsWith(`${candReal}${path.sep}`)) {
          return true;
        }
      }
    }
  }
  return false;
}
