#!/usr/bin/env node
/**
 * Exam Studio v1.0.0 — README Live Statistics Synchronizer
 *
 * Pure Node ESM (zero external dependencies). Reads
 * `docs/content/CONTENT-SUMMARY.json` and `docs/project-state.json` (if present)
 * and atomically updates the `<!-- STATS:START --> ... <!-- STATS:END -->` block
 * inside `README.md` with exact real numbers — never fabricates metrics.
 *
 * Usage:
 *   node scripts/sync_readme_stats.mjs
 *   node scripts/sync_readme_stats.mjs --dry-run
 *   node scripts/sync_readme_stats.mjs --check
 *   node scripts/sync_readme_stats.mjs --url https://exam.example.com
 */

import fs from 'node:fs';
import path from 'node:path';
import process from 'node:process';

const START_MARKER = '<!-- STATS:START -->';
const END_MARKER = '<!-- STATS:END -->';
const SUBJECT_ORDER = ['it3190', 'it3180', 'it3120'];
const SUBJECT_LABELS = {
  it3190: 'IT3190 — Học máy & Khai phá dữ liệu',
  it3180: 'IT3180 — Công nghệ phần mềm',
  it3120: 'IT3120 — Phân tích & Thiết kế Hệ thống',
};

function printHelp() {
  console.log(`Exam Studio — README Stats Synchronizer

Usage:
  node scripts/sync_readme_stats.mjs [options]

Options:
  --readme <path>    Target README path (default: README.md)
  --summary <path>   Path to CONTENT-SUMMARY.json (default: docs/content/CONTENT-SUMMARY.json)
  --state <path>     Path to project-state.json (default: docs/project-state.json)
  --url <url>        Optional production deployment URL override
  --dry-run          Print rendered block without modifying README.md
  --check            Exit non-zero (1) if README.md differs from generated stats block
  -h, --help         Show this help message
`);
}

function parseArgs(argv) {
  const opts = {
    readme: 'README.md',
    summary: 'docs/content/CONTENT-SUMMARY.json',
    state: 'docs/project-state.json',
    url: null,
    dryRun: false,
    check: false,
    help: false,
  };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === '-h' || arg === '--help') opts.help = true;
    else if (arg === '--dry-run') opts.dryRun = true;
    else if (arg === '--check') opts.check = true;
    else if (arg === '--readme') opts.readme = argv[++i] ?? '';
    else if (arg.startsWith('--readme=')) opts.readme = arg.slice('--readme='.length);
    else if (arg === '--summary') opts.summary = argv[++i] ?? '';
    else if (arg.startsWith('--summary=')) opts.summary = arg.slice('--summary='.length);
    else if (arg === '--state') opts.state = argv[++i] ?? '';
    else if (arg.startsWith('--state=')) opts.state = arg.slice('--state='.length);
    else if (arg === '--url') opts.url = argv[++i] ?? '';
    else if (arg.startsWith('--url=')) opts.url = arg.slice('--url='.length);
    else throw new Error(`Unknown argument: ${arg}`);
  }
  return opts;
}

function readJsonOptional(filePath) {
  if (!filePath || !fs.existsSync(filePath)) return null;
  return JSON.parse(fs.readFileSync(filePath, 'utf8'));
}

function fmtInt(n) {
  return typeof n === 'number' && Number.isFinite(n) ? n.toLocaleString('en-US') : '—';
}

function fmtPct(part, total) {
  if (typeof part !== 'number' || typeof total !== 'number' || total <= 0) return '—';
  return `${((part / total) * 100).toFixed(1)}%`;
}

function formatGatesLine(state) {
  if (!state || !state.releaseGates || typeof state.releaseGates !== 'object') return null;
  return Object.entries(state.releaseGates)
    .map(([g, status]) => `\`${g}: ${status}\``)
    .join(' · ');
}

function renderStatsBlock(summary, state, urlOverride) {
  const lines = [];
  const liveUrl =
    urlOverride ||
    state?.deployment?.productionUrl ||
    state?.productionUrl ||
    null;

  const urlDisplay = liveUrl
    ? `[${liveUrl}](${liveUrl})`
    : '*Chưa triển khai production — đang chờ xác nhận quyền công bố và Cloudflare credentials*';

  lines.push(`- **Website URL:** ${urlDisplay}`);

  if (state) {
    const phase = state.currentPhase ? ` — ${state.currentPhase}` : '';
    lines.push(`- **Trạng thái dự án:** \`${state.currentWave ?? 'n/a'}\`${phase}`);
    const gatesLine = formatGatesLine(state);
    if (gatesLine) {
      lines.push(`- **Release Gates:** ${gatesLine}`);
    }
    if (state.finalStatus) {
      lines.push(`- **Final Status:** \`${state.finalStatus}\``);
    }
  }

  const hasAuthoredPacks =
    summary &&
    summary.overall &&
    Array.isArray(summary.overall.subjectsWithPacks) &&
    summary.overall.subjectsWithPacks.length > 0;

  if (!summary || !hasAuthoredPacks) {
    lines.push(
      '- **Số liệu học liệu số hóa:** *Đang biên soạn — cập nhật tự động sau khi sinh `docs/content/CONTENT-SUMMARY.json` qua `node scripts/generate-content-reports.mjs && node scripts/sync_readme_stats.mjs`.*',
    );
    if (state?.updatedAt) {
      lines.push(`- **Đồng bộ state gần nhất (UTC):** \`${state.updatedAt}\``);
    }
    return lines.join('\n');
  }

  const ov = summary.overall;
  lines.push(`- **Nguồn số liệu:** \`docs/content/CONTENT-SUMMARY.json\` (cập nhật UTC: \`${summary.generatedAt ?? 'n/a'}\`)`);
  lines.push('');
  lines.push(
    '| Môn học | Câu unique | Từ nguồn | Tự biên soạn | `VERIFIED` | `PROVISIONAL` | `CONFLICTING` | `UNVERIFIED` | Đề gốc | Bài học | Flashcards | Cheat sheet entries | Tài liệu (unique) | Link nguồn lỗi |',
  );
  lines.push('| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |');

  for (const sid of SUBJECT_ORDER) {
    const s = summary.subjects?.[sid];
    if (!s || !s.packPresent) {
      const ledgerUnique = s?.ledger?.uniqueFiles;
      lines.push(
        `| **${SUBJECT_LABELS[sid]}** | *Đang biên soạn* | — | — | — | — | — | — | — | — | — | — | ${ledgerUnique !== undefined ? fmtInt(ledgerUnique) : '—'} | — |`,
      );
      continue;
    }
    const q = s.questions;
    const matUnique = s.ledger?.present ? s.ledger.uniqueFiles : s.materialsCount;
    lines.push(
      `| **${SUBJECT_LABELS[sid]}** | ${fmtInt(q.uniqueTotal)} | ${fmtInt(q.sourceBacked)} | ${fmtInt(q.generatedPractice)} | ${fmtInt(q.byVerification.VERIFIED)} (${fmtPct(q.byVerification.VERIFIED, q.uniqueTotal)}) | ${fmtInt(q.byVerification.PROVISIONAL)} | ${fmtInt(q.byVerification.CONFLICTING)} | ${fmtInt(q.byVerification.UNVERIFIED)} | ${fmtInt(s.exams.total)} | ${fmtInt(s.lessons.count)} | ${fmtInt(s.flashcards.count)} | ${fmtInt(s.cheatsheets.entries)} | ${fmtInt(matUnique)} | ${fmtInt(s.integrity.brokenSourceRefs)} |`,
    );
  }

  const totalUniqueMats =
    typeof ov.sourceLedgerFilesUnique === 'number' && ov.sourceLedgerFilesUnique > 0
      ? ov.sourceLedgerFilesUnique
      : ov.materialsTotal;

  lines.push(
    `| **Tổng cộng** | **${fmtInt(ov.uniqueQuestions)}** | **${fmtInt(ov.sourceBackedQuestions)}** | **${fmtInt(ov.generatedPracticeQuestions)}** | **${fmtInt(ov.byVerification.VERIFIED)} (${fmtPct(ov.byVerification.VERIFIED, ov.uniqueQuestions)})** | **${fmtInt(ov.byVerification.PROVISIONAL)}** | **${fmtInt(ov.byVerification.CONFLICTING)}** | **${fmtInt(ov.byVerification.UNVERIFIED)}** | **${fmtInt(ov.examsTotal)}** | **${fmtInt(ov.lessonsTotal)}** | **${fmtInt(ov.flashcardsTotal)}** | **${fmtInt(ov.cheatSheetEntriesTotal)}** | **${fmtInt(totalUniqueMats)}** | **${fmtInt(ov.brokenSourceRefsTotal)}** |`,
  );
  lines.push('');
  lines.push(
    `- **Khử trùng lặp đa kỳ:** ${fmtInt(ov.rawExamAppearances)} lượt câu trong đề gốc · ${fmtInt(ov.multiExamUniqueQuestions)} câu xuất hiện ở ≥ 2 đề (${fmtInt(ov.mergedDuplicateAppearances)} lượt trùng đã gộp về 1 ID bất biến).`,
  );
  lines.push(
    `- **Chống nhiễm đề gốc:** \`${ov.examContaminationsTotal ?? 0}\` câu \`GENERATED_PRACTICE\` trong \`OriginalExam\` · **Hình thiếu trên disk:** \`${ov.missingFiguresTotal ?? 0}\`.`,
  );
  lines.push(
    `- **Quyền công bố tài liệu gốc:** \`APPROVED\`: ${fmtInt(ov.publicationApprovedTotal)} · \`PENDING_OWNER_REVIEW\`: ${fmtInt(ov.publicationPendingTotal)} · \`HOLD_PRIVACY/REDACTION\`: ${fmtInt(ov.publicationHeldTotal)}.`,
  );

  return lines.join('\n');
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
  const readmePath = path.resolve(cwd, opts.readme);
  const summaryPath = path.resolve(cwd, opts.summary);
  const statePath = path.resolve(cwd, opts.state);

  if (!fs.existsSync(readmePath)) {
    console.error(`Error: README not found at "${path.relative(cwd, readmePath)}".`);
    process.exit(1);
  }

  const readmeText = fs.readFileSync(readmePath, 'utf8');
  const startIdx = readmeText.indexOf(START_MARKER);
  const endIdx = readmeText.indexOf(END_MARKER);
  if (startIdx === -1 || endIdx === -1 || endIdx < startIdx) {
    console.error(
      `Error: Missing or invalid "${START_MARKER}" ... "${END_MARKER}" markers in "${path.relative(cwd, readmePath)}".`,
    );
    process.exit(2);
  }

  const summary = readJsonOptional(summaryPath);
  const state = readJsonOptional(statePath);
  const rendered = renderStatsBlock(summary, state, opts.url);

  const before = readmeText.slice(0, startIdx + START_MARKER.length);
  const after = readmeText.slice(endIdx);
  const nextText = `${before}\n${rendered}\n${after}`;
  const changed = nextText !== readmeText;

  if (opts.dryRun) {
    console.log('=== Rendered README STATS block [DRY RUN] ===\n');
    console.log(rendered);
    console.log(`\nChanged vs ${path.relative(cwd, readmePath)}: ${changed}`);
    process.exit(0);
  }

  if (opts.check) {
    if (changed) {
      console.error(
        `OUT OF SYNC: ${path.relative(cwd, readmePath)} stats block differs from current data. Run \`node scripts/sync_readme_stats.mjs\`.`,
      );
      process.exit(1);
    }
    console.log(`OK: ${path.relative(cwd, readmePath)} stats block is up to date.`);
    process.exit(0);
  }

  if (changed) {
    fs.writeFileSync(readmePath, nextText, 'utf8');
    console.log(`Updated ${path.relative(cwd, readmePath)} stats block.`);
  } else {
    console.log(`No changes needed in ${path.relative(cwd, readmePath)}.`);
  }
}

main();
