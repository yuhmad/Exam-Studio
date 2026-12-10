#!/usr/bin/env node
/**
 * Exam Studio v1.3.0 — Baseline Content Non-Regression Checker
 *
 * Pure Node ESM (zero external dependencies). Deterministically compares live
 * repository packs, figures, and publication records for the 3 v1.2.0 baseline
 * subjects (`it3190`, `it3180`, `it3120`) against
 * `docs/v1.3/BASELINE-CONTENT-MANIFEST.json`.
 *
 * Guarantees verified (exit 0 on pass, exit 1 on any regression):
 * 1. Exact byte size and SHA-256 match for all 27 baseline pack shards (`packFileDigests`).
 * 2. Exact aggregate and per-subject counts: subjects (3), chapters (31), topics (66),
 *    lessons (44), questions (1607), uniqueQuestionIds (1607), VERIFIED (1507),
 *    PROVISIONAL (67), CONFLICTING (14), UNVERIFIED (19), exams (42), cheatsheets (7),
 *    cheatsheetEntries (131), flashcards (245), materials (141), approvedPublic (139),
 *    contexts (3), figuresOnDisk (500), packBytes, figuresBytes, figuresByExtension.
 * 3. Exact breakdown maps (`questionsByType`, `questionsByVerification`,
 *    `questionsBySourceType`, `materialsByPublicationStatus`, `materialsByPiiStatus`)
 *    and internal `manifest.json` count consistency.
 * 4. Baseline `docs/content/PUBLICATION-MANIFEST.json` 3-subject cross-check
 *    (allows additive `it3100` entries without false-failing; pass
 *    `--strict-publication-sha` to require byte-identical manifest SHA-256).
 * 5. Defense-in-depth Stable ID & Verified Answer diff against the baseline Git
 *    commit (`gitBaseline.commitSha`): verifies 0 removed/changed stable IDs across
 *    chapters, topics, lessons, questions, exams, flashcards, cheatsheets, materials,
 *    and contexts, and 0 modified `correctOptionIds`, `options[].id`,
 *    `verificationStatus`, or `answerContractVersion` on any `VERIFIED` question.
 *
 * Usage:
 *   node scripts/compare-baseline-manifest.mjs
 *   node scripts/compare-baseline-manifest.mjs --json
 *   node scripts/compare-baseline-manifest.mjs --strict-publication-sha
 *   node scripts/compare-baseline-manifest.mjs --manifest docs/v1.3/BASELINE-CONTENT-MANIFEST.json
 */

import { execFileSync } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import process from 'node:process';
import { fileURLToPath } from 'node:url';

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(SCRIPT_DIR, '..');
const DEFAULT_MANIFEST_PATH = 'docs/v1.3/BASELINE-CONTENT-MANIFEST.json';
const SHARD_NAMES = [
  'manifest.json',
  'chapters.json',
  'lessons.json',
  'questions.json',
  'exams.json',
  'cheatsheets.json',
  'flashcards.json',
  'materials.json',
  'contexts.json',
];

function parseArgs(argv) {
  const opts = {
    manifest: DEFAULT_MANIFEST_PATH,
    json: false,
    strictPublicationSha: false,
  };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === '--manifest' && argv[i + 1]) {
      opts.manifest = argv[++i];
    } else if (arg === '--json') {
      opts.json = true;
    } else if (arg === '--strict-publication-sha') {
      opts.strictPublicationSha = true;
    } else if (arg === '--help' || arg === '-h') {
      console.log(
        'Usage: node scripts/compare-baseline-manifest.mjs [--manifest <path>] [--json] [--strict-publication-sha]',
      );
      process.exit(0);
    } else {
      console.error(`Unknown argument: ${arg}`);
      process.exit(2);
    }
  }
  return opts;
}

function sha256Buffer(buf) {
  return crypto.createHash('sha256').update(buf).digest('hex');
}

function readRepoFileBuffer(relPath) {
  const absPath = path.resolve(REPO_ROOT, relPath);
  return fs.readFileSync(absPath);
}

function readRepoJson(relPath) {
  const buf = readRepoFileBuffer(relPath);
  return {
    bytes: buf.byteLength,
    sha256: sha256Buffer(buf),
    data: JSON.parse(buf.toString('utf8')),
  };
}

function walkFilesDeterministic(absDir) {
  if (!fs.existsSync(absDir)) return [];
  const out = [];
  const stack = [absDir];
  while (stack.length > 0) {
    const dir = stack.pop();
    const entries = fs.readdirSync(dir, { withFileTypes: true });
    entries.sort((a, b) => (a.name < b.name ? -1 : a.name > b.name ? 1 : 0));
    for (const entry of entries) {
      if (entry.name === '.DS_Store' || entry.name === 'Thumbs.db') continue;
      const fullPath = path.join(dir, entry.name);
      if (entry.isDirectory()) {
        stack.push(fullPath);
      } else if (entry.isFile()) {
        const stat = fs.statSync(fullPath);
        out.push({
          relPath: path.relative(REPO_ROOT, fullPath).split(path.sep).join('/'),
          ext: path.extname(entry.name).toLowerCase(),
          bytes: stat.size,
        });
      }
    }
  }
  out.sort((a, b) => (a.relPath < b.relPath ? -1 : a.relPath > b.relPath ? 1 : 0));
  return out;
}

function incrementCount(map, key) {
  const k = String(key ?? 'UNKNOWN');
  map[k] = (map[k] ?? 0) + 1;
}

function sortedObject(obj) {
  const keys = Object.keys(obj).sort((a, b) => (a < b ? -1 : a > b ? 1 : 0));
  const out = {};
  for (const k of keys) {
    out[k] = obj[k];
  }
  return out;
}

function compareExactRecord(failures, label, expected, actual) {
  const exp = sortedObject(expected ?? {});
  const act = sortedObject(actual ?? {});
  const allKeys = Array.from(new Set([...Object.keys(exp), ...Object.keys(act)])).sort();
  for (const key of allKeys) {
    if (exp[key] !== act[key]) {
      failures.push(`${label}.${key}: expected ${JSON.stringify(exp[key])}, got ${JSON.stringify(act[key])}`);
    }
  }
}

function readGitCommitJson(commitSha, relPath) {
  const raw = execFileSync('git', ['show', `${commitSha}:${relPath}`], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    maxBuffer: 64 * 1024 * 1024,
    stdio: ['ignore', 'pipe', 'pipe'],
  });
  return JSON.parse(raw);
}

function hasGitCommit(commitSha) {
  if (!commitSha || !/^[a-f0-9]{7,40}$/i.test(commitSha)) return false;
  try {
    execFileSync('git', ['cat-file', '-e', `${commitSha}^{commit}`], {
      cwd: REPO_ROOT,
      stdio: ['ignore', 'ignore', 'ignore'],
    });
    return true;
  } catch {
    return false;
  }
}

function sortedStrings(arr) {
  return [...(Array.isArray(arr) ? arr : [])].map(String).sort((a, b) => (a < b ? -1 : a > b ? 1 : 0));
}

function arraysEqual(a, b) {
  if (a.length !== b.length) return false;
  for (let i = 0; i < a.length; i += 1) {
    if (a[i] !== b[i]) return false;
  }
  return true;
}

function compareIdSet(failures, label, baselineIds, liveIds) {
  const liveSet = new Set(liveIds);
  const baseSet = new Set(baselineIds);

  const removed = baselineIds.filter((id) => !liveSet.has(id));
  const added = liveIds.filter((id) => !baseSet.has(id));

  if (removed.length > 0) {
    failures.push(`${label}: ${removed.length} baseline stable ID(s) removed (first 5: ${removed.slice(0, 5).join(', ')})`);
  }
  if (added.length > 0) {
    failures.push(`${label}: ${added.length} unexpected new ID(s) added to baseline subject (first 5: ${added.slice(0, 5).join(', ')})`);
  }
  if (liveSet.size !== liveIds.length) {
    failures.push(`${label}: duplicate stable IDs detected (${liveIds.length} items, ${liveSet.size} unique)`);
  }
}

function main() {
  const opts = parseArgs(process.argv.slice(2));
  const baselinePath = path.resolve(REPO_ROOT, opts.manifest);
  if (!fs.existsSync(baselinePath)) {
    console.error(`Baseline manifest not found: ${opts.manifest}`);
    process.exit(1);
  }

  const baseline = JSON.parse(fs.readFileSync(baselinePath, 'utf8'));
  const baselineSubjects = Object.keys(baseline.subjects ?? {});
  const baselineSubjectSet = new Set(baselineSubjects);

  const failures = [];
  const warnings = [];
  const liveTotals = {
    subjects: 0,
    chapters: 0,
    topics: 0,
    lessons: 0,
    questions: 0,
    uniqueQuestionIds: 0,
    verifiedQuestions: 0,
    provisionalQuestions: 0,
    conflictingQuestions: 0,
    unverifiedQuestions: 0,
    exams: 0,
    cheatsheets: 0,
    cheatsheetEntries: 0,
    flashcards: 0,
    materials: 0,
    approvedPublicMaterials: 0,
    approvedPublicNativePdfs: 0,
    approvedPublicDocxToPdfDerivatives: 0,
    approvedPublicStagedPdfs: 0,
    contexts: 0,
    figuresOnDisk: 0,
    packTotalBytes: 0,
    figuresTotalBytes: 0,
  };

  const liveQuestionsByType = {};
  const liveQuestionsByVerification = {
    VERIFIED: 0,
    PROVISIONAL: 0,
    CONFLICTING: 0,
    UNVERIFIED: 0,
  };
  const liveQuestionsBySourceType = {
    ORIGINAL_FINAL_EXAM: 0,
    ORIGINAL_QUIZ: 0,
    ORIGINAL_OTHER_SOURCE: 0,
    ADAPTED_SOURCE: 0,
    GENERATED_PRACTICE: 0,
  };
  const liveMaterialsByPubStatus = {};
  const liveMaterialsByPiiStatus = {};
  const globalQuestionIdSet = new Set();
  const liveShardsBySubject = {};
  let checkedPackFiles = 0;

  for (const subjectId of baselineSubjects) {
    const expectedSubj = baseline.subjects[subjectId];
    liveTotals.subjects += 1;

    const shardData = {};
    let subjectPackBytes = 0;

    for (const shardName of SHARD_NAMES) {
      const relPath = `public/packs/${subjectId}/${shardName}`;
      const absPath = path.resolve(REPO_ROOT, relPath);
      if (!fs.existsSync(absPath)) {
        failures.push(`Missing baseline pack shard: ${relPath}`);
        continue;
      }

      const loaded = readRepoJson(relPath);
      shardData[shardName] = loaded.data;
      subjectPackBytes += loaded.bytes;
      checkedPackFiles += 1;

      const expectedShard = expectedSubj.shards?.[shardName];
      const expectedDigestEntry = baseline.packFileDigests?.[relPath];

      if (!expectedShard) {
        failures.push(`Baseline manifest missing shard metadata for ${relPath}`);
      } else {
        if (loaded.bytes !== expectedShard.bytes) {
          failures.push(`Shard byte size mismatch for ${relPath}: expected ${expectedShard.bytes}, got ${loaded.bytes}`);
        }
        if (loaded.sha256 !== expectedShard.sha256) {
          failures.push(`Shard SHA-256 mismatch for ${relPath}: expected ${expectedShard.sha256}, got ${loaded.sha256}`);
        }
      }

      if (expectedDigestEntry) {
        if (loaded.bytes !== expectedDigestEntry.bytes || loaded.sha256 !== expectedDigestEntry.sha256) {
          failures.push(`packFileDigests mismatch for ${relPath}: expected ${expectedDigestEntry.sha256} (${expectedDigestEntry.bytes} B), got ${loaded.sha256} (${loaded.bytes} B)`);
        }
      }
    }

    liveShardsBySubject[subjectId] = shardData;
    liveTotals.packTotalBytes += subjectPackBytes;

    if (subjectPackBytes !== expectedSubj.packBytes) {
      failures.push(`${subjectId}.packBytes: expected ${expectedSubj.packBytes}, got ${subjectPackBytes}`);
    }

    const manifest = shardData['manifest.json'] ?? {};
    const chapters = Array.isArray(shardData['chapters.json']) ? shardData['chapters.json'] : [];
    const lessons = Array.isArray(shardData['lessons.json']) ? shardData['lessons.json'] : [];
    const questions = Array.isArray(shardData['questions.json']) ? shardData['questions.json'] : [];
    const exams = Array.isArray(shardData['exams.json']) ? shardData['exams.json'] : [];
    const cheatsheets = Array.isArray(shardData['cheatsheets.json']) ? shardData['cheatsheets.json'] : [];
    const flashcards = Array.isArray(shardData['flashcards.json']) ? shardData['flashcards.json'] : [];
    const materials = Array.isArray(shardData['materials.json']) ? shardData['materials.json'] : [];
    const contexts = Array.isArray(shardData['contexts.json']) ? shardData['contexts.json'] : [];

    const topicsCount = chapters.reduce(
      (sum, ch) => sum + (Array.isArray(ch.topics) ? ch.topics.length : 0),
      0,
    );
    const cheatsheetEntriesCount = cheatsheets.reduce(
      (sum, cs) =>
        sum +
        (Array.isArray(cs.groups)
          ? cs.groups.reduce((gSum, g) => gSum + (Array.isArray(g.entries) ? g.entries.length : 0), 0)
          : 0),
      0,
    );

    const subjQuestionsByType = {};
    const subjQuestionsByVerification = {
      VERIFIED: 0,
      PROVISIONAL: 0,
      CONFLICTING: 0,
      UNVERIFIED: 0,
    };
    const subjQuestionsBySourceType = {
      ORIGINAL_FINAL_EXAM: 0,
      ORIGINAL_QUIZ: 0,
      ORIGINAL_OTHER_SOURCE: 0,
      ADAPTED_SOURCE: 0,
      GENERATED_PRACTICE: 0,
    };
    for (const q of questions) {
      globalQuestionIdSet.add(q.id);
      incrementCount(subjQuestionsByType, q.questionType);
      incrementCount(liveQuestionsByType, q.questionType);
      incrementCount(subjQuestionsByVerification, q.verificationStatus);
      incrementCount(liveQuestionsByVerification, q.verificationStatus);
      incrementCount(subjQuestionsBySourceType, q.sourceType);
      incrementCount(liveQuestionsBySourceType, q.sourceType);
    }

    const subjMaterialsByPubStatus = {};
    const subjMaterialsByPiiStatus = {};
    let approvedPublicMaterials = 0;
    let approvedPublicNativePdfs = 0;
    let approvedPublicDocxToPdfDerivatives = 0;
    for (const mat of materials) {
      incrementCount(subjMaterialsByPubStatus, mat.publicationStatus);
      incrementCount(liveMaterialsByPubStatus, mat.publicationStatus);
      incrementCount(subjMaterialsByPiiStatus, mat.piiStatus);
      incrementCount(liveMaterialsByPiiStatus, mat.piiStatus);
      if (mat.publicationStatus === 'APPROVED_PUBLIC') {
        approvedPublicMaterials += 1;
        const ext = String(mat.extension ?? '').toLowerCase();
        if (ext === 'pdf') {
          approvedPublicNativePdfs += 1;
        } else if (ext === 'docx') {
          approvedPublicDocxToPdfDerivatives += 1;
        }
      }
    }
    const approvedPublicStagedPdfs = approvedPublicNativePdfs + approvedPublicDocxToPdfDerivatives;

    const figuresDir = path.resolve(REPO_ROOT, 'public', 'figures', subjectId);
    const figureFiles = walkFilesDeterministic(figuresDir);
    const figuresBytes = figureFiles.reduce((sum, f) => sum + f.bytes, 0);
    const figuresByExtension = {};
    for (const fig of figureFiles) {
      incrementCount(figuresByExtension, fig.ext);
    }

    const subjCounts = {
      chapters: chapters.length,
      topics: topicsCount,
      lessons: lessons.length,
      questions: questions.length,
      exams: exams.length,
      cheatsheets: cheatsheets.length,
      cheatsheetEntries: cheatsheetEntriesCount,
      flashcards: flashcards.length,
      materials: materials.length,
      approvedPublicMaterials,
      approvedPublicNativePdfs,
      approvedPublicDocxToPdfDerivatives,
      approvedPublicStagedPdfs,
      contexts: contexts.length,
      figuresOnDisk: figureFiles.length,
    };

    compareExactRecord(failures, `${subjectId}.counts`, expectedSubj.counts, subjCounts);
    compareExactRecord(failures, `${subjectId}.questionsByType`, expectedSubj.questionsByType, subjQuestionsByType);
    compareExactRecord(
      failures,
      `${subjectId}.questionsByVerification`,
      expectedSubj.questionsByVerification,
      subjQuestionsByVerification,
    );
    compareExactRecord(
      failures,
      `${subjectId}.questionsBySourceType`,
      expectedSubj.questionsBySourceType,
      subjQuestionsBySourceType,
    );
    compareExactRecord(
      failures,
      `${subjectId}.materialsByPublicationStatus`,
      expectedSubj.materialsByPublicationStatus,
      subjMaterialsByPubStatus,
    );
    compareExactRecord(
      failures,
      `${subjectId}.materialsByPiiStatus`,
      expectedSubj.materialsByPiiStatus,
      subjMaterialsByPiiStatus,
    );
    compareExactRecord(
      failures,
      `${subjectId}.figuresByExtension`,
      expectedSubj.figuresByExtension,
      figuresByExtension,
    );

    if (figuresBytes !== expectedSubj.figuresBytes) {
      failures.push(`${subjectId}.figuresBytes: expected ${expectedSubj.figuresBytes}, got ${figuresBytes}`);
    }

    // Internal manifest.json count consistency
    if (manifest.counts) {
      const manifestChecks = [
        ['chapters', chapters.length],
        ['lessons', lessons.length],
        ['questions', questions.length],
        ['exams', exams.length],
        ['flashcards', flashcards.length],
        ['materials', materials.length],
      ];
      for (const [field, actualVal] of manifestChecks) {
        if (manifest.counts[field] !== undefined && manifest.counts[field] !== actualVal) {
          failures.push(
            `${subjectId} manifest.json counts.${field} (${manifest.counts[field]}) !== actual (${actualVal})`,
          );
        }
      }
    }

    // Accumulate aggregate totals
    liveTotals.chapters += chapters.length;
    liveTotals.topics += topicsCount;
    liveTotals.lessons += lessons.length;
    liveTotals.questions += questions.length;
    liveTotals.verifiedQuestions += subjQuestionsByVerification.VERIFIED ?? 0;
    liveTotals.provisionalQuestions += subjQuestionsByVerification.PROVISIONAL ?? 0;
    liveTotals.conflictingQuestions += subjQuestionsByVerification.CONFLICTING ?? 0;
    liveTotals.unverifiedQuestions += subjQuestionsByVerification.UNVERIFIED ?? 0;
    liveTotals.exams += exams.length;
    liveTotals.cheatsheets += cheatsheets.length;
    liveTotals.cheatsheetEntries += cheatsheetEntriesCount;
    liveTotals.flashcards += flashcards.length;
    liveTotals.materials += materials.length;
    liveTotals.approvedPublicMaterials += approvedPublicMaterials;
    liveTotals.approvedPublicNativePdfs += approvedPublicNativePdfs;
    liveTotals.approvedPublicDocxToPdfDerivatives += approvedPublicDocxToPdfDerivatives;
    liveTotals.approvedPublicStagedPdfs += approvedPublicStagedPdfs;
    liveTotals.contexts += contexts.length;
    liveTotals.figuresOnDisk += figureFiles.length;
    liveTotals.figuresTotalBytes += figuresBytes;
  }

  liveTotals.uniqueQuestionIds = globalQuestionIdSet.size;

  // Compare aggregate totals and breakdowns
  compareExactRecord(failures, 'totals', baseline.totals, liveTotals);
  compareExactRecord(failures, 'questionsByType', baseline.questionsByType, liveQuestionsByType);
  compareExactRecord(
    failures,
    'questionsByVerification',
    baseline.questionsByVerification,
    liveQuestionsByVerification,
  );
  compareExactRecord(
    failures,
    'questionsBySourceType',
    baseline.questionsBySourceType,
    liveQuestionsBySourceType,
  );
  compareExactRecord(
    failures,
    'materialsByPublicationStatus',
    baseline.materialsByPublicationStatus,
    liveMaterialsByPubStatus,
  );
  compareExactRecord(
    failures,
    'materialsByPiiStatus',
    baseline.materialsByPiiStatus,
    liveMaterialsByPiiStatus,
  );

  // Cross-check docs/content/PUBLICATION-MANIFEST.json for the 3 baseline subjects
  const pubCross = baseline.publicationManifestCrossCheck;
  let pubManifestShaMatch = null;
  if (pubCross?.manifestPath) {
    const pubAbsPath = path.resolve(REPO_ROOT, pubCross.manifestPath);
    if (!fs.existsSync(pubAbsPath)) {
      failures.push(`Missing publication manifest: ${pubCross.manifestPath}`);
    } else {
      const pubLoaded = readRepoJson(pubCross.manifestPath);
      pubManifestShaMatch = pubLoaded.sha256 === pubCross.manifestSha256;
      if (!pubManifestShaMatch) {
        if (opts.strictPublicationSha) {
          failures.push(
            `${pubCross.manifestPath} SHA-256 mismatch: expected ${pubCross.manifestSha256}, got ${pubLoaded.sha256}`,
          );
        } else {
          warnings.push(
            `${pubCross.manifestPath} SHA-256 changed (allowed if new subjects such as it3100 were appended; baseline 3-subject entries still verified strictly).`,
          );
        }
      }

      const baselinePubMaterials = (pubLoaded.data.materials ?? []).filter((m) =>
        baselineSubjectSet.has(m.subjectId),
      );
      let pubApprovedTotal = 0;
      let pubRawClean = 0;
      let pubRedactedVerified = 0;
      let pubDocxPdfDeriv = 0;
      let pubLocalOnly = 0;
      let pubDupAliases = 0;
      let pubStagedBytes = 0;
      let pubMaxStagedBytes = 0;
      let pubMaxStagedMaterialId = null;

      for (const item of baselinePubMaterials) {
        if (item.publicationStatus === 'APPROVED_PUBLIC') {
          pubApprovedTotal += 1;
          if (item.piiStatus === 'CLEAN') pubRawClean += 1;
          if (item.piiStatus === 'REDACTED_VERIFIED') pubRedactedVerified += 1;
          if (String(item.extension ?? '').toLowerCase() === 'docx') pubDocxPdfDeriv += 1;
          const staged = Number(item.sanitizedBytes ?? item.sizeBytes ?? 0);
          pubStagedBytes += staged;
          if (staged > pubMaxStagedBytes) {
            pubMaxStagedBytes = staged;
            pubMaxStagedMaterialId = item.materialId;
          }
        } else if (item.publicationStatus === 'LOCAL_ONLY') {
          pubLocalOnly += 1;
        } else if (item.publicationStatus === 'DUPLICATE_ALIAS') {
          pubDupAliases += 1;
        }
      }

      const expectedPubChecks = {
        approvedPublicTotal: pubCross.approvedPublicTotal,
        approvedPublicRawClean: pubCross.approvedPublicRawClean,
        approvedPublicRedactedVerified: pubCross.approvedPublicRedactedVerified,
        approvedPublicDocxPdfDerivative: pubCross.approvedPublicDocxPdfDerivative,
        localOnly: pubCross.localOnly,
        duplicateAliases: pubCross.duplicateAliases,
        approvedStagedBytes: pubCross.approvedStagedBytes,
        approvedMaxStagedBytes: pubCross.approvedMaxStagedBytes,
      };
      const actualPubChecks = {
        approvedPublicTotal: pubApprovedTotal,
        approvedPublicRawClean: pubRawClean,
        approvedPublicRedactedVerified: pubRedactedVerified,
        approvedPublicDocxPdfDerivative: pubDocxPdfDeriv,
        localOnly: pubLocalOnly,
        duplicateAliases: pubDupAliases,
        approvedStagedBytes: pubStagedBytes,
        approvedMaxStagedBytes: pubMaxStagedBytes,
      };
      compareExactRecord(failures, 'publicationManifest(3-subject)', expectedPubChecks, actualPubChecks);
      if (pubMaxStagedMaterialId !== pubCross.approvedMaxStagedMaterialId) {
        failures.push(
          `publicationManifest(3-subject).approvedMaxStagedMaterialId: expected ${pubCross.approvedMaxStagedMaterialId}, got ${pubMaxStagedMaterialId}`,
        );
      }
    }
  }

  // Defense-in-depth Stable ID & Verified Answer verification against baseline git commit
  const baselineCommitSha = baseline.gitBaseline?.commitSha;
  let gitIdDiffRan = false;
  let verifiedQuestionsChecked = 0;
  let stableIdsChecked = 0;

  if (hasGitCommit(baselineCommitSha)) {
    gitIdDiffRan = true;
    for (const subjectId of baselineSubjects) {
      const liveShards = liveShardsBySubject[subjectId] ?? {};

      // Chapters & Topics
      const baseChapters = readGitCommitJson(baselineCommitSha, `public/packs/${subjectId}/chapters.json`);
      const liveChapters = liveShards['chapters.json'] ?? [];
      compareIdSet(
        failures,
        `${subjectId}.chapters`,
        baseChapters.map((c) => c.id),
        liveChapters.map((c) => c.id),
      );
      const baseTopicIds = baseChapters.flatMap((c) => (c.topics ?? []).map((t) => t.id));
      const liveTopicIds = liveChapters.flatMap((c) => (c.topics ?? []).map((t) => t.id));
      compareIdSet(failures, `${subjectId}.topics`, baseTopicIds, liveTopicIds);
      stableIdsChecked += baseChapters.length + baseTopicIds.length;

      // Lessons, Exams, Flashcards, Cheatsheets, Materials, Contexts
      const entityChecks = [
        ['lessons.json', 'id', 'lessons'],
        ['exams.json', 'id', 'exams'],
        ['flashcards.json', 'id', 'flashcards'],
        ['cheatsheets.json', 'id', 'cheatsheets'],
        ['materials.json', 'materialId', 'materials'],
        ['contexts.json', 'id', 'contexts'],
      ];
      for (const [shardFile, idField, label] of entityChecks) {
        const baseArr = readGitCommitJson(baselineCommitSha, `public/packs/${subjectId}/${shardFile}`);
        const liveArr = liveShards[shardFile] ?? [];
        compareIdSet(
          failures,
          `${subjectId}.${label}`,
          baseArr.map((x) => x[idField]),
          liveArr.map((x) => x[idField]),
        );
        stableIdsChecked += baseArr.length;
      }

      // Questions & VERIFIED answers
      const baseQuestions = readGitCommitJson(baselineCommitSha, `public/packs/${subjectId}/questions.json`);
      const liveQuestions = liveShards['questions.json'] ?? [];
      compareIdSet(
        failures,
        `${subjectId}.questions`,
        baseQuestions.map((q) => q.id),
        liveQuestions.map((q) => q.id),
      );
      stableIdsChecked += baseQuestions.length;

      const liveById = new Map(liveQuestions.map((q) => [q.id, q]));
      for (const bq of baseQuestions) {
        const lq = liveById.get(bq.id);
        if (!lq) continue;
        if (bq.verificationStatus === 'VERIFIED') {
          verifiedQuestionsChecked += 1;
          if (lq.verificationStatus !== 'VERIFIED') {
            failures.push(
              `VERIFIED status regression on ${bq.id}: expected VERIFIED, got ${lq.verificationStatus}`,
            );
          }
          const baseCorrect = sortedStrings(bq.correctOptionIds);
          const liveCorrect = sortedStrings(lq.correctOptionIds);
          if (!arraysEqual(baseCorrect, liveCorrect)) {
            failures.push(
              `VERIFIED answer changed on ${bq.id}: expected [${baseCorrect.join(',')}], got [${liveCorrect.join(',')}]`,
            );
          }
          const baseOptIds = sortedStrings((bq.options ?? []).map((o) => o.id));
          const liveOptIds = sortedStrings((lq.options ?? []).map((o) => o.id));
          if (!arraysEqual(baseOptIds, liveOptIds)) {
            failures.push(
              `VERIFIED option IDs changed on ${bq.id}: expected [${baseOptIds.join(',')}], got [${liveOptIds.join(',')}]`,
            );
          }
          if (bq.answerContractVersion !== lq.answerContractVersion) {
            failures.push(
              `VERIFIED answerContractVersion changed on ${bq.id}: expected ${bq.answerContractVersion}, got ${lq.answerContractVersion}`,
            );
          }
        }
      }
    }
  } else {
    warnings.push(
      `Git commit ${baselineCommitSha ?? 'N/A'} unavailable locally; stable ID/answer integrity verified via pack SHA-256 digests only.`,
    );
  }

  const passed = failures.length === 0;
  const report = {
    status: passed ? 'PASS' : 'FAIL',
    manifestPath: opts.manifest,
    baselineCommitSha: baselineCommitSha ?? null,
    subjectsChecked: baselineSubjects,
    checkedPackFiles,
    gitIdDiffRan,
    stableIdsChecked,
    verifiedQuestionsChecked,
    publicationManifestShaMatch: pubManifestShaMatch,
    totals: liveTotals,
    warnings,
    failureCount: failures.length,
    failures,
  };

  if (opts.json) {
    console.log(JSON.stringify(report, null, 2));
  } else {
    console.log(
      `[compare-baseline-manifest] ${report.status} — subjects=${baselineSubjects.join(',')} packFiles=${checkedPackFiles}/27 questions=${liveTotals.questions} verified=${liveTotals.verifiedQuestions} exams=${liveTotals.exams} lessons=${liveTotals.lessons} flashcards=${liveTotals.flashcards} cheatsheetEntries=${liveTotals.cheatsheetEntries} figures=${liveTotals.figuresOnDisk} approvedPdfs=${liveTotals.approvedPublicStagedPdfs}`,
    );
    if (gitIdDiffRan) {
      console.log(
        `[compare-baseline-manifest] Git baseline diff (${baselineCommitSha.slice(0, 7)}): stableIdsChecked=${stableIdsChecked}, verifiedAnswersChecked=${verifiedQuestionsChecked}, failures=${failures.length}`,
      );
    }
    for (const w of warnings) {
      console.warn(`WARN: ${w}`);
    }
    if (!passed) {
      console.error(`\nFound ${failures.length} baseline regression(s):`);
      for (const f of failures.slice(0, 50)) {
        console.error(`  - ${f}`);
      }
      if (failures.length > 50) {
        console.error(`  ... and ${failures.length - 50} more`);
      }
    }
  }

  process.exit(passed ? 0 : 1);
}

main();
