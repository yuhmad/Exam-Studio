#!/usr/bin/env node
/**
 * Exam Studio v1.0.0 — Content Quality & Coverage Report Generator
 *
 * Pure Node ESM (zero external dependencies). Reads subject packs under
 * `public/packs/<subjectId>/*`, optional `docs/audit/SOURCE-COVERAGE-LEDGER.json`,
 * and optional `docs/content/PUBLICATION-MANIFEST.json` to emit:
 *   - `docs/content/QUALITY-REPORT-IT3190.md`
 *   - `docs/content/QUALITY-REPORT-IT3180.md`
 *   - `docs/content/QUALITY-REPORT-IT3120.md`
 *   - `docs/content/CONTENT-SUMMARY.json`
 *
 * Usage:
 *   node scripts/generate-content-reports.mjs
 *   node scripts/generate-content-reports.mjs --allow-partial
 *   node scripts/generate-content-reports.mjs --subject it3190 --dry-run
 *   node scripts/generate-content-reports.mjs --out-dir /tmp/reports
 */

import fs from 'node:fs';
import path from 'node:path';
import process from 'node:process';

const DEFAULT_SUBJECTS = ['it3190', 'it3180', 'it3120'];
const SUBJECT_META = {
  it3190: {
    code: 'IT3190',
    nameVi: 'Nhập môn Học máy & Khai phá dữ liệu',
    nameEn: 'Machine Learning & Data Mining',
    rawDir: 'ML&DM IT3190/',
  },
  it3180: {
    code: 'IT3180',
    nameVi: 'Nhập môn Công nghệ phần mềm',
    nameEn: 'Software Engineering',
    rawDir: 'CNPM IT3180/',
  },
  it3120: {
    code: 'IT3120',
    nameVi: 'Phân tích & Thiết kế Hệ thống',
    nameEn: 'Systems Analysis & Design',
    rawDir: 'PTTKHT IT3120/',
  },
};

const SHARD_NAMES = [
  'manifest',
  'chapters',
  'lessons',
  'questions',
  'exams',
  'cheatsheets',
  'flashcards',
  'materials',
  'contexts',
];

function printHelp() {
  console.log(`Exam Studio — Content Quality & Coverage Report Generator

Usage:
  node scripts/generate-content-reports.mjs [options]

Options:
  --subject <id[,id...]>   Generate reports for selected subject(s) (default: all 3).
  --packs-dir <path>       Subject pack directory (default: public/packs).
  --public-dir <path>      Public asset root for figure checks (default: public).
  --ledger <path>          Path to SOURCE-COVERAGE-LEDGER.json (default: docs/audit/SOURCE-COVERAGE-LEDGER.json).
  --pub-manifest <path>    Path to PUBLICATION-MANIFEST.json (default: docs/content/PUBLICATION-MANIFEST.json).
  --out-dir <path>         Output directory (default: docs/content).
  --allow-partial          Generate reports even if some subject pack dirs are missing.
  --dry-run                Print summary without writing files to disk.
  -h, --help               Show this help message.
`);
}

function parseArgs(argv) {
  const opts = {
    subjects: [],
    packsDir: 'public/packs',
    publicDir: 'public',
    ledger: 'docs/audit/SOURCE-COVERAGE-LEDGER.json',
    pubManifest: 'docs/content/PUBLICATION-MANIFEST.json',
    outDir: 'docs/content',
    allowPartial: false,
    dryRun: false,
    help: false,
  };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === '-h' || arg === '--help') opts.help = true;
    else if (arg === '--allow-partial') opts.allowPartial = true;
    else if (arg === '--dry-run') opts.dryRun = true;
    else if (arg === '--subject') {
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
    } else if (arg === '--packs-dir') opts.packsDir = argv[++i] ?? '';
    else if (arg.startsWith('--packs-dir=')) opts.packsDir = arg.slice('--packs-dir='.length);
    else if (arg === '--public-dir') opts.publicDir = argv[++i] ?? '';
    else if (arg.startsWith('--public-dir=')) opts.publicDir = arg.slice('--public-dir='.length);
    else if (arg === '--ledger') opts.ledger = argv[++i] ?? '';
    else if (arg.startsWith('--ledger=')) opts.ledger = arg.slice('--ledger='.length);
    else if (arg === '--pub-manifest') opts.pubManifest = argv[++i] ?? '';
    else if (arg.startsWith('--pub-manifest=')) opts.pubManifest = arg.slice('--pub-manifest='.length);
    else if (arg === '--out-dir') opts.outDir = argv[++i] ?? '';
    else if (arg.startsWith('--out-dir=')) opts.outDir = arg.slice('--out-dir='.length);
    else throw new Error(`Unknown argument: ${arg}`);
  }
  opts.subjects = opts.subjects.length > 0 ? [...new Set(opts.subjects)] : [...DEFAULT_SUBJECTS];
  return opts;
}

function readJsonOptional(filePath) {
  if (!filePath || !fs.existsSync(filePath)) return null;
  return JSON.parse(fs.readFileSync(filePath, 'utf8'));
}

function inc(map, key, by = 1) {
  const k = key ?? 'UNKNOWN';
  map[k] = (map[k] ?? 0) + by;
}

function pct(part, total) {
  if (!total || total <= 0) return '0.0%';
  return `${((part / total) * 100).toFixed(1)}%`;
}

function pctNum(part, total) {
  if (!total || total <= 0) return 0;
  return Number(((part / total) * 100).toFixed(2));
}

function escapeMd(text) {
  return String(text ?? '')
    .replace(/\r?\n+/g, ' ')
    .replace(/\|/g, '\\|')
    .trim();
}

function truncate(text, maxLen = 110) {
  const clean = escapeMd(text);
  return clean.length <= maxLen ? clean : `${clean.slice(0, maxLen - 1)}…`;
}

function hasKatex(text) {
  if (typeof text !== 'string') return false;
  return /\$\$[\s\S]+?\$\$|\$[^$\n]+\$/.test(text);
}

function checkFigureExists(publicRoot, src) {
  if (typeof src !== 'string' || !src.startsWith('/')) return true;
  const clean = src.split(/[?#]/)[0].replace(/^\/+/, '');
  const resolved = path.resolve(publicRoot, clean);
  if (resolved !== publicRoot && !resolved.startsWith(publicRoot + path.sep)) return false;
  return fs.existsSync(resolved) && fs.statSync(resolved).isFile();
}

function loadSubjectPack(packsRoot, subjectId, allowPartial = false) {
  const dir = path.join(packsRoot, subjectId);
  if (!fs.existsSync(dir) || !fs.statSync(dir).isDirectory()) {
    return null;
  }
  const hasManifest = fs.existsSync(path.join(dir, 'manifest.json'));
  const pack = {};
  const missingShards = [];
  for (const name of SHARD_NAMES) {
    const filePath = path.join(dir, `${name}.json`);
    if (!fs.existsSync(filePath)) {
      missingShards.push(`${name}.json`);
      continue;
    }
    pack[name] = JSON.parse(fs.readFileSync(filePath, 'utf8'));
  }
  if (missingShards.length > 0) {
    if (allowPartial && !hasManifest) {
      return null;
    }
    throw new Error(`Subject "${subjectId}" is missing shard(s): ${missingShards.join(', ')}`);
  }
  return pack;
}

function computeSubjectMetrics(subjectId, pack, ledgerRows, pubMaterials, publicRoot) {
  const meta = SUBJECT_META[subjectId] ?? {
    code: subjectId.toUpperCase(),
    nameVi: subjectId,
    nameEn: subjectId,
    rawDir: '',
  };

  // Ledger coverage summary (works even when pack is null!)
  const ledgerSummary = {
    present: ledgerRows.length > 0,
    totalFiles: ledgerRows.length,
    uniqueFiles: ledgerRows.filter((r) => r.extractionStatus !== 'DUPLICATE_ALIAS').length,
    duplicateAliases: ledgerRows.filter((r) => r.extractionStatus === 'DUPLICATE_ALIAS').length,
    totalPages: ledgerRows.reduce((a, r) => a + (Number(r.pageCount) || 0), 0),
    uniquePages: ledgerRows
      .filter((r) => r.extractionStatus !== 'DUPLICATE_ALIAS')
      .reduce((a, r) => a + (Number(r.pageCount) || 0), 0),
    totalEstimatedOcrPages: ledgerRows
      .filter((r) => r.extractionStatus !== 'DUPLICATE_ALIAS')
      .reduce((a, r) => a + (Number(r.ocrPagesEstimated) || 0), 0),
    byPriority: {},
    byClassification: {},
    byTextLayerStatus: {},
    byExtractionStatus: {},
    byPiiStatus: {},
  };

  for (const row of ledgerRows) {
    inc(ledgerSummary.byExtractionStatus, row.extractionStatus);
    if (row.extractionStatus === 'DUPLICATE_ALIAS') continue;
    inc(ledgerSummary.byPriority, row.priority);
    inc(ledgerSummary.byClassification, row.contentClassification);
    inc(ledgerSummary.byTextLayerStatus, row.textLayerStatus);
    inc(ledgerSummary.byPiiStatus, row.piiStatus);
  }

  // Publication status posture (prefer PUBLICATION-MANIFEST.json, fall back to pack.materials)
  const pubSource = pubMaterials.length > 0 ? pubMaterials : pack?.materials ?? [];
  const publicationSummary = {
    source: pubMaterials.length > 0 ? 'PUBLICATION-MANIFEST.json' : pack ? 'materials.json' : 'NONE',
    totalEntries: pubSource.length,
    byStatus: {},
    byPiiStatus: {},
    approvedCount: 0,
    heldCount: 0,
    pendingCount: 0,
  };
  for (const m of pubSource) {
    inc(publicationSummary.byStatus, m.publicationStatus);
    inc(publicationSummary.byPiiStatus, m.piiStatus);
    if (m.publicationStatus === 'APPROVED_PUBLIC' || m.publicationStatus === 'APPROVED_OPEN_LICENSE') {
      publicationSummary.approvedCount += 1;
    } else if (
      m.publicationStatus === 'HOLD_PRIVACY' ||
      m.publicationStatus === 'REDACTION_REQUIRED' ||
      m.publicationStatus === 'HOLD_COPYRIGHT'
    ) {
      publicationSummary.heldCount += 1;
    } else if (m.publicationStatus === 'PENDING_OWNER_REVIEW') {
      publicationSummary.pendingCount += 1;
    }
  }

  if (!pack) {
    return {
      subjectId,
      courseCode: meta.code,
      nameVi: meta.nameVi,
      nameEn: meta.nameEn,
      packPresent: false,
      packVersion: null,
      updatedAt: null,
      ledger: ledgerSummary,
      publication: publicationSummary,
      questions: null,
      exams: null,
      syllabus: null,
      lessons: null,
      cheatsheets: null,
      flashcards: null,
      contextsCount: 0,
      materialsCount: 0,
      integrity: null,
      conflictingItems: [],
      unverifiedItems: [],
      multiExamTopItems: [],
      materialUsage: [],
    };
  }

  const {
    manifest,
    chapters,
    lessons,
    questions,
    exams,
    cheatsheets,
    flashcards,
    materials,
    contexts,
  } = pack;

  const materialMap = new Map(materials.map((m) => [m.materialId, m]));
  const questionMap = new Map(questions.map((q) => [q.id, q]));
  const materialQCount = new Map();
  const materialLessonCount = new Map();
  const materialExamCount = new Map();

  let brokenSourceRefs = 0;
  let totalSourceRefs = 0;
  const checkSourceRef = (sr) => {
    totalSourceRefs += 1;
    if (!sr || !materialMap.has(sr.materialId)) {
      brokenSourceRefs += 1;
      return;
    }
    const mat = materialMap.get(sr.materialId);
    if (sr.pdfPage !== undefined && sr.pdfPage !== null) {
      if (
        !Number.isInteger(sr.pdfPage) ||
        sr.pdfPage < 1 ||
        (typeof mat.pageCount === 'number' && mat.pageCount > 0 && sr.pdfPage > mat.pageCount)
      ) {
        brokenSourceRefs += 1;
      }
    }
  };

  const uniqueFigureSrcs = new Set();
  const missingFigureSrcs = new Set();
  let originalCropCount = 0;
  let derivativeFigureCount = 0;
  const checkFigure = (fg) => {
    if (!fg || typeof fg.src !== 'string') return;
    uniqueFigureSrcs.add(fg.src);
    if (fg.isDerivative) derivativeFigureCount += 1;
    else originalCropCount += 1;
    if (!checkFigureExists(publicRoot, fg.src)) {
      missingFigureSrcs.add(fg.src);
    }
    if (fg.sourceRef) checkSourceRef(fg.sourceRef);
  };

  // Questions metrics
  const byVerification = { VERIFIED: 0, PROVISIONAL: 0, CONFLICTING: 0, UNVERIFIED: 0 };
  const bySourceType = {
    ORIGINAL_FINAL_EXAM: 0,
    ORIGINAL_QUIZ: 0,
    ORIGINAL_OTHER_SOURCE: 0,
    ADAPTED_SOURCE: 0,
    GENERATED_PRACTICE: 0,
  };
  const byQuestionType = { single_choice: 0, multiple_choice: 0, true_false: 0 };
  const byDifficulty = { FOUNDATION: 0, STANDARD: 0, ADVANCED: 0, UNCLASSIFIED: 0 };
  const byAnswerBasis = {};
  const byHintCount = { 0: 0, 1: 0, 2: 0, 3: 0 };

  let scriptVerifiedCount = 0;
  let withFullOptionExplanations = 0;
  let withCalculationSteps = 0;
  let withCommonPitfalls = 0;
  let withKeyTakeaway = 0;
  let withRelatedLessons = 0;
  let withFigures = 0;
  let withTableData = 0;
  let withCodeBlock = 0;
  let withKatex = 0;
  let withSharedContext = 0;
  let withoutSourceRefNonGenerated = 0;

  const qExamAppearances = new Map();
  const conflictingItems = [];
  const unverifiedItems = [];

  for (const q of questions) {
    inc(byVerification, q.verificationStatus);
    inc(bySourceType, q.sourceType);
    inc(byQuestionType, q.questionType);
    inc(byDifficulty, q.difficulty);
    inc(byAnswerBasis, q.answerProvenance?.basis);

    if (q.answerProvenance?.scriptVerified === true) scriptVerifiedCount += 1;
    if (q.answerProvenance?.primarySource) checkSourceRef(q.answerProvenance.primarySource);

    const optIds = Array.isArray(q.options) ? q.options.map((o) => o.id) : [];
    const expMap = q.optionExplanations ?? {};
    if (optIds.length > 0 && optIds.every((id) => typeof expMap[id] === 'string' && expMap[id].trim().length > 0)) {
      withFullOptionExplanations += 1;
    }
    if (Array.isArray(q.explanation?.calculationSteps) && q.explanation.calculationSteps.length > 0) {
      withCalculationSteps += 1;
    }
    if (Array.isArray(q.explanation?.commonPitfalls) && q.explanation.commonPitfalls.length > 0) {
      withCommonPitfalls += 1;
    }
    if (typeof q.explanation?.keyTakeaway === 'string' && q.explanation.keyTakeaway.trim().length > 0) {
      withKeyTakeaway += 1;
    }
    const hc = Math.min(3, Array.isArray(q.hints) ? q.hints.length : 0);
    byHintCount[hc] += 1;

    if (Array.isArray(q.relatedLessonIds) && q.relatedLessonIds.length > 0) withRelatedLessons += 1;
    if (Array.isArray(q.figureRefs) && q.figureRefs.length > 0) {
      withFigures += 1;
      q.figureRefs.forEach(checkFigure);
    }
    if (q.tableData) withTableData += 1;
    if (q.codeBlock) withCodeBlock += 1;
    if (q.sharedContextId) withSharedContext += 1;

    const katexPresent =
      hasKatex(q.stem) ||
      (Array.isArray(q.options) && q.options.some((o) => hasKatex(o.text))) ||
      hasKatex(q.explanation?.correctReasoning);
    if (katexPresent) withKatex += 1;

    const sRefs = Array.isArray(q.sourceRefs) ? q.sourceRefs : [];
    if (q.sourceType !== 'GENERATED_PRACTICE' && sRefs.length === 0) {
      withoutSourceRefNonGenerated += 1;
    }
    const seenMatForQ = new Set();
    for (const sr of sRefs) {
      checkSourceRef(sr);
      if (sr?.materialId && !seenMatForQ.has(sr.materialId)) {
        seenMatForQ.add(sr.materialId);
        materialQCount.set(sr.materialId, (materialQCount.get(sr.materialId) ?? 0) + 1);
      }
    }

    const examSet = new Set();
    if (Array.isArray(q.originalExamRefs)) {
      for (const er of q.originalExamRefs) {
        if (er?.examId) examSet.add(er.examId);
      }
    }
    qExamAppearances.set(q.id, examSet);

    if (q.verificationStatus === 'CONFLICTING') {
      const sources = (q.answerProvenance?.competingAnswers ?? []).map(
        (c) => `${c.sourceLabel} → [${(c.optionIds ?? []).join(',')}]`,
      );
      conflictingItems.push({
        id: q.id,
        chapterId: q.chapterId,
        stemPreview: truncate(q.stem, 95),
        competingCount: sources.length,
        competingSummary: sources.join(' vs '),
      });
    } else if (q.verificationStatus === 'UNVERIFIED') {
      unverifiedItems.push({
        id: q.id,
        chapterId: q.chapterId,
        stemPreview: truncate(q.stem, 95),
        basis: q.answerProvenance?.basis ?? 'UNKNOWN',
        note: truncate(q.answerProvenance?.verificationNotes ?? '', 90),
      });
    }
  }

  // Exams metrics
  let rawExamAppearances = 0;
  let examContaminations = 0;
  const examsByCompleteness = { COMPLETE: 0, PARTIAL: 0, EXCERPT: 0 };
  const examsBySourceType = { ORIGINAL_FINAL_EXAM: 0, SAMPLE_EXAM: 0, ORIGINAL_QUIZ: 0 };
  const examsByKeyStatus = {};
  const examRows = [];

  for (const ex of exams) {
    inc(examsByCompleteness, ex.completeness);
    inc(examsBySourceType, ex.sourceType);
    inc(examsByKeyStatus, ex.answerKeyStatus);
    if (ex.sourceMaterialId) {
      materialExamCount.set(ex.sourceMaterialId, (materialExamCount.get(ex.sourceMaterialId) ?? 0) + 1);
      if (!materialMap.has(ex.sourceMaterialId)) brokenSourceRefs += 1;
    }

    const order = Array.isArray(ex.questionOrder) ? ex.questionOrder : [];
    rawExamAppearances += order.length;
    const vBreak = { VERIFIED: 0, PROVISIONAL: 0, CONFLICTING: 0, UNVERIFIED: 0 };
    let generatedInExam = 0;
    for (const qid of order) {
      const q = questionMap.get(qid);
      if (!q) continue;
      inc(vBreak, q.verificationStatus);
      if (q.sourceType === 'GENERATED_PRACTICE') {
        generatedInExam += 1;
        examContaminations += 1;
      }
      const set = qExamAppearances.get(qid);
      if (set) set.add(ex.id);
    }

    examRows.push({
      id: ex.id,
      title: ex.title,
      semester: ex.semester,
      sourceType: ex.sourceType,
      completeness: ex.completeness,
      expectedQuestionCount: ex.expectedQuestionCount ?? null,
      actualQuestionCount: order.length,
      answerKeyStatus: ex.answerKeyStatus,
      sourceMaterialId: ex.sourceMaterialId,
      verification: vBreak,
      generatedInExam,
    });
  }

  // Multi-exam dedup reuse
  const multiExamItems = [];
  let multiExamDuplicateAppearances = 0;
  for (const [qid, examSet] of qExamAppearances.entries()) {
    if (examSet.size >= 2) {
      multiExamDuplicateAppearances += examSet.size - 1;
      const q = questionMap.get(qid);
      multiExamItems.push({
        id: qid,
        chapterId: q?.chapterId ?? '',
        examCount: examSet.size,
        examIds: [...examSet].sort(),
        stemPreview: truncate(q?.stem ?? '', 85),
      });
    }
  }
  multiExamItems.sort((a, b) => b.examCount - a.examCount || a.id.localeCompare(b.id));

  // Lessons metrics
  const lessonTotals = {
    count: lessons.length,
    totalEstimatedMinutes: 0,
    objectives: 0,
    definitions: 0,
    keyPoints: 0,
    formulas: 0,
    examples: 0,
    workedCalculations: 0,
    comparisonTables: 0,
    diagrams: 0,
    commonMistakes: 0,
    mcqTraps: 0,
    selfCheckLinks: 0,
  };
  for (const les of lessons) {
    lessonTotals.totalEstimatedMinutes += Number(les.estimatedMinutes) || 0;
    lessonTotals.objectives += (les.objectives ?? []).length;
    lessonTotals.definitions += (les.definitions ?? []).length;
    lessonTotals.keyPoints += (les.keyPoints ?? []).length;
    lessonTotals.formulas += (les.formulas ?? []).length;
    lessonTotals.examples += (les.examples ?? []).length;
    lessonTotals.workedCalculations += (les.workedCalculations ?? []).length;
    lessonTotals.comparisonTables += (les.comparisonTables ?? []).length;
    lessonTotals.diagrams += (les.diagrams ?? []).length;
    lessonTotals.commonMistakes += (les.commonMistakes ?? []).length;
    lessonTotals.mcqTraps += (les.mcqTraps ?? []).length;
    lessonTotals.selfCheckLinks += (les.selfCheckQuestionIds ?? []).length;

    const seenMat = new Set();
    for (const sr of les.sourceRefs ?? []) {
      checkSourceRef(sr);
      if (sr?.materialId && !seenMat.has(sr.materialId)) {
        seenMat.add(sr.materialId);
        materialLessonCount.set(sr.materialId, (materialLessonCount.get(sr.materialId) ?? 0) + 1);
      }
    }
    (les.diagrams ?? []).forEach(checkFigure);
  }

  // Contexts figures & refs
  for (const ctxRec of contexts) {
    (ctxRec.figureRefs ?? []).forEach(checkFigure);
    (ctxRec.sourceRefs ?? []).forEach(checkSourceRef);
  }

  // Cheat sheets metrics (resolve sheet.chapterId first, else group.topicId -> chapterId)
  const topicToChapterId = new Map();
  for (const ch of chapters) {
    for (const tp of ch.topics ?? []) {
      topicToChapterId.set(tp.id, ch.id);
    }
  }
  const csByKind = {};
  let csGroups = 0;
  let csEntries = 0;
  let csHighYield = 0;
  let csPrintPages = 0;
  const csEntriesByChapter = new Map();
  for (const cs of cheatsheets) {
    csPrintPages += Number(cs.estimatedPrintPages) || 0;
    for (const g of cs.groups ?? []) {
      csGroups += 1;
      const groupEntries = g.entries ?? [];
      const resolvedChapterId =
        cs.chapterId ?? (g.topicId ? topicToChapterId.get(g.topicId) : undefined);
      if (resolvedChapterId && groupEntries.length > 0) {
        csEntriesByChapter.set(
          resolvedChapterId,
          (csEntriesByChapter.get(resolvedChapterId) ?? 0) + groupEntries.length,
        );
      }
      for (const e of groupEntries) {
        csEntries += 1;
        inc(csByKind, e.kind);
        if (e.highYield) csHighYield += 1;
        if (e.figureRef) checkFigure(e.figureRef);
        if (e.sourceRef) checkSourceRef(e.sourceRef);
      }
    }
  }

  // Flashcards metrics
  const fcByKind = {};
  for (const fc of flashcards) {
    inc(fcByKind, fc.kind);
    if (fc.figureRef) checkFigure(fc.figureRef);
    if (fc.sourceRef) checkSourceRef(fc.sourceRef);
  }

  // Syllabus / Chapter coverage matrix
  const topicsByPriority = { CORE: 0, IMPORTANT: 0, SUPPORTING: 0 };
  const chapterRows = [];
  const gapChaptersNoQuestions = [];
  const gapChaptersNoLessons = [];
  const gapTopicsNoQuestions = [];

  for (const ch of chapters) {
    const chTopics = ch.topics ?? [];
    for (const tp of chTopics) {
      inc(topicsByPriority, tp.examPriority);
      const tq = questions.filter((q) => q.topicId === tp.id).length;
      if (tq === 0) gapTopicsNoQuestions.push(tp.id);
    }
    const chQs = questions.filter((q) => q.chapterId === ch.id);
    const chLes = lessons.filter((l) => l.chapterId === ch.id);
    const chFc = flashcards.filter((f) => f.chapterId === ch.id);
    const ver = chQs.filter((q) => q.verificationStatus === 'VERIFIED').length;
    const prov = chQs.filter((q) => q.verificationStatus === 'PROVISIONAL').length;
    const conf = chQs.filter((q) => q.verificationStatus === 'CONFLICTING').length;
    const unver = chQs.filter((q) => q.verificationStatus === 'UNVERIFIED').length;
    const gen = chQs.filter((q) => q.sourceType === 'GENERATED_PRACTICE').length;

    if (chQs.length === 0) gapChaptersNoQuestions.push(ch.id);
    if (chLes.length === 0) gapChaptersNoLessons.push(ch.id);

    chapterRows.push({
      id: ch.id,
      order: ch.order,
      title: ch.title,
      examWeightPercent: ch.examWeightPercent ?? null,
      topics: chTopics.length,
      lessons: chLes.length,
      questions: chQs.length,
      sourceQuestions: chQs.length - gen,
      generatedQuestions: gen,
      VERIFIED: ver,
      PROVISIONAL: prov,
      CONFLICTING: conf,
      UNVERIFIED: unver,
      flashcards: chFc.length,
      cheatSheetEntries: csEntriesByChapter.get(ch.id) ?? 0,
    });
  }

  const totalTopics = chapters.reduce((a, c) => a + (c.topics ?? []).length, 0);
  const generatedCount = bySourceType.GENERATED_PRACTICE;
  const sourceBackedCount = questions.length - generatedCount;

  // Material usage synthesis combining ledger & pack
  const ledgerByMat = new Map(ledgerRows.map((r) => [r.materialId, r]));
  const materialUsage = materials.map((m) => {
    const lr = ledgerByMat.get(m.materialId);
    return {
      materialId: m.materialId,
      displayTitle: m.displayTitle,
      classification: m.contentClassification,
      priority: lr?.priority ?? null,
      pageCount: m.pageCount,
      textLayerStatus: m.textLayerStatus,
      extractionStatus: lr?.extractionStatus ?? null,
      publicationStatus: m.publicationStatus,
      piiStatus: m.piiStatus,
      referencedByQuestions: materialQCount.get(m.materialId) ?? 0,
      referencedByLessons: materialLessonCount.get(m.materialId) ?? 0,
      referencedByExams: materialExamCount.get(m.materialId) ?? 0,
    };
  });

  const materialsReferencedCount = materialUsage.filter(
    (m) => m.referencedByQuestions + m.referencedByLessons + m.referencedByExams > 0,
  ).length;

  return {
    subjectId,
    courseCode: manifest.courseCode ?? meta.code,
    nameVi: manifest.nameVi ?? meta.nameVi,
    nameEn: manifest.nameEn ?? meta.nameEn,
    packPresent: true,
    packVersion: manifest.packVersion ?? null,
    updatedAt: manifest.updatedAt ?? null,
    ledger: ledgerSummary,
    publication: publicationSummary,
    questions: {
      uniqueTotal: questions.length,
      sourceBacked: sourceBackedCount,
      generatedPractice: generatedCount,
      sourceBackedRatioPct: pctNum(sourceBackedCount, questions.length),
      verifiedRatioPct: pctNum(byVerification.VERIFIED, questions.length),
      autoGradableVerified: byVerification.VERIFIED,
      provisionalSeparate: byVerification.PROVISIONAL,
      nonAutoGradable: byVerification.CONFLICTING + byVerification.UNVERIFIED,
      byVerification,
      bySourceType,
      byQuestionType,
      byDifficulty,
      byAnswerBasis,
      scriptVerifiedCount,
      pedagogy: {
        withFullOptionExplanations,
        withCalculationSteps,
        withCommonPitfalls,
        withKeyTakeaway,
        byHintCount,
        withRelatedLessons,
        withFigures,
        withTableData,
        withCodeBlock,
        withKatex,
        withSharedContext,
      },
      deduplication: {
        rawExamAppearances,
        multiExamUniqueQuestions: multiExamItems.length,
        mergedDuplicateAppearances: multiExamDuplicateAppearances,
      },
    },
    exams: {
      total: exams.length,
      byCompleteness: examsByCompleteness,
      bySourceType: examsBySourceType,
      byKeyStatus: examsByKeyStatus,
      items: examRows,
    },
    syllabus: {
      chaptersCount: chapters.length,
      topicsCount: totalTopics,
      topicsByPriority,
      chapters: chapterRows,
      gaps: {
        chaptersWithoutQuestions: gapChaptersNoQuestions,
        chaptersWithoutLessons: gapChaptersNoLessons,
        topicsWithoutQuestions: gapTopicsNoQuestions,
      },
    },
    lessons: lessonTotals,
    cheatsheets: {
      count: cheatsheets.length,
      groups: csGroups,
      entries: csEntries,
      highYieldEntries: csHighYield,
      estimatedPrintPages: csPrintPages,
      byKind: csByKind,
    },
    flashcards: {
      count: flashcards.length,
      byKind: fcByKind,
    },
    contextsCount: contexts.length,
    materialsCount: materials.length,
    materialsReferencedCount,
    integrity: {
      totalSourceRefs,
      brokenSourceRefs,
      withoutSourceRefNonGenerated,
      examContaminations,
      uniqueFiguresReferenced: uniqueFigureSrcs.size,
      originalCropRefs: originalCropCount,
      derivativeFigureRefs: derivativeFigureCount,
      missingFiguresCount: missingFigureSrcs.size,
      missingFigures: [...missingFigureSrcs].sort(),
    },
    conflictingItems,
    unverifiedItems,
    multiExamTopItems: multiExamItems.slice(0, 25),
    materialUsage,
  };
}

function renderKeyValueTable(obj, labelHeader = 'Category', countHeader = 'Count', total = null) {
  const entries = Object.entries(obj).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  if (entries.length === 0) return '_No entries._\n';
  const lines = [
    total !== null
      ? `| ${labelHeader} | ${countHeader} | Share |`
      : `| ${labelHeader} | ${countHeader} |`,
    total !== null ? '| --- | ---: | ---: |' : '| --- | ---: |',
  ];
  for (const [k, v] of entries) {
    lines.push(total !== null ? `| \`${k}\` | ${v} | ${pct(v, total)} |` : `| \`${k}\` | ${v} |`);
  }
  return lines.join('\n') + '\n';
}

function renderSubjectMarkdown(m, generatedAt) {
  const lines = [];
  lines.push(`# Content Quality & Coverage Report — ${m.courseCode} (${m.subjectId})`);
  lines.push('');
  lines.push(`- **Subject:** ${m.nameVi} / *${m.nameEn}*`);
  lines.push(`- **Generated At (UTC):** \`${generatedAt}\``);
  lines.push(
    `- **Pack Status:** ${m.packPresent ? `\`PRESENT\` (version \`${m.packVersion ?? 'n/a'}\`, updated \`${m.updatedAt ?? 'n/a'}\`)` : '`NOT_YET_AUTHORED` (pack directory absent)'}`,
  );
  lines.push(`- **Raw PII Policy:** Zero raw student IDs, emails, phone numbers, or tokens emitted in this report.`);
  lines.push('');
  lines.push('---');
  lines.push('');

  // Section 1: Source Ledger & Publication Posture
  lines.push('## 1. Source Inventory & Publication Posture');
  lines.push('');
  if (m.ledger.present) {
    lines.push('| Metric | Value |');
    lines.push('| --- | ---: |');
    lines.push(`| Total source files in ledger | ${m.ledger.totalFiles} |`);
    lines.push(`| Unique canonical files | ${m.ledger.uniqueFiles} |`);
    lines.push(`| Exact duplicate aliases (SHA-256) | ${m.ledger.duplicateAliases} |`);
    lines.push(`| Total PDF pages (all / unique) | ${m.ledger.totalPages} / ${m.ledger.uniquePages} |`);
    lines.push(`| Estimated OCR pages (unique) | ${m.ledger.totalEstimatedOcrPages} |`);
    lines.push('');
    lines.push('### Unique Files by Priority (`SOURCE-COVERAGE-LEDGER.json`)');
    lines.push('');
    lines.push(renderKeyValueTable(m.ledger.byPriority, 'Priority', 'Files', m.ledger.uniqueFiles));
    lines.push('### Extraction Status (All Rows)');
    lines.push('');
    lines.push(renderKeyValueTable(m.ledger.byExtractionStatus, 'Extraction Status', 'Files', m.ledger.totalFiles));
    lines.push('### Text Layer Status (Unique Files)');
    lines.push('');
    lines.push(renderKeyValueTable(m.ledger.byTextLayerStatus, 'Text Layer', 'Files', m.ledger.uniqueFiles));
  } else {
    lines.push('_`SOURCE-COVERAGE-LEDGER.json` not found or contains no rows for this subject._');
    lines.push('');
  }

  lines.push(`### Publication Rights Status *(source: \`${m.publication.source}\`)*`);
  lines.push('');
  lines.push(renderKeyValueTable(m.publication.byStatus, 'Publication Status', 'Files', m.publication.totalEntries));

  if (!m.packPresent) {
    lines.push('---');
    lines.push('');
    lines.push('> Subject pack shards have not been generated yet under `public/packs/' + m.subjectId + '/`. Re-run `node scripts/generate-content-reports.mjs` after authoring.');
    lines.push('');
    return lines.join('\n');
  }

  // Section 2: Executive KPI Summary
  const q = m.questions;
  const integ = m.integrity;
  lines.push('---');
  lines.push('');
  lines.push('## 2. Executive Quality Snapshot');
  lines.push('');
  lines.push('| Metric | Count | Share / Note |');
  lines.push('| --- | ---: | --- |');
  lines.push(`| **Unique Questions** | **${q.uniqueTotal}** | 100% canonical IDs |`);
  lines.push(`| Source-backed Questions | ${q.sourceBacked} | ${pct(q.sourceBacked, q.uniqueTotal)} |`);
  lines.push(`| Generated Practice Questions | ${q.generatedPractice} | ${pct(q.generatedPractice, q.uniqueTotal)} *(never inside Original Exams)* |`);
  lines.push(`| \`VERIFIED\` (official auto-grade) | ${q.byVerification.VERIFIED} | ${pct(q.byVerification.VERIFIED, q.uniqueTotal)} |`);
  lines.push(`| \`PROVISIONAL\` (separate tier) | ${q.byVerification.PROVISIONAL} | ${pct(q.byVerification.PROVISIONAL, q.uniqueTotal)} |`);
  lines.push(`| \`CONFLICTING\` (no auto-grade) | ${q.byVerification.CONFLICTING} | ${pct(q.byVerification.CONFLICTING, q.uniqueTotal)} |`);
  lines.push(`| \`UNVERIFIED\` (no auto-grade) | ${q.byVerification.UNVERIFIED} | ${pct(q.byVerification.UNVERIFIED, q.uniqueTotal)} |`);
  lines.push(`| Script-verified Math/Logic Qs | ${q.scriptVerifiedCount} | ${pct(q.scriptVerifiedCount, q.uniqueTotal)} |`);
  lines.push(`| Raw Exam Appearances | ${q.deduplication.rawExamAppearances} | ${q.deduplication.multiExamUniqueQuestions} Qs appear in ≥2 exams (+${q.deduplication.mergedDuplicateAppearances} merged dups) |`);
  lines.push(`| Original Exams / Quiz Sets | ${m.exams.total} | COMPLETE: ${m.exams.byCompleteness.COMPLETE}, PARTIAL: ${m.exams.byCompleteness.PARTIAL}, EXCERPT: ${m.exams.byCompleteness.EXCERPT} |`);
  lines.push(`| Chapters / Topics | ${m.syllabus.chaptersCount} / ${m.syllabus.topicsCount} | CORE: ${m.syllabus.topicsByPriority.CORE}, IMPORTANT: ${m.syllabus.topicsByPriority.IMPORTANT}, SUPPORTING: ${m.syllabus.topicsByPriority.SUPPORTING} |`);
  lines.push(`| Lessons | ${m.lessons.count} | ~${m.lessons.totalEstimatedMinutes} study min total |`);
  lines.push(`| Cheat Sheets / Entries | ${m.cheatsheets.count} / ${m.cheatsheets.entries} | ${m.cheatsheets.highYieldEntries} high-yield, ~${m.cheatsheets.estimatedPrintPages} print pages |`);
  lines.push(`| Flashcards | ${m.flashcards.count} | Active recall deck |`);
  lines.push(`| Shared Contexts | ${m.contextsCount} | Case studies / passages / shared figures |`);
  lines.push(`| Materials Indexed / Cited | ${m.materialsCount} / ${m.materialsReferencedCount} | ${pct(m.materialsReferencedCount, m.materialsCount)} cited by Qs/lessons/exams |`);
  lines.push(`| Broken Source Links | **${integ.brokenSourceRefs}** | Out of ${integ.totalSourceRefs} total sourceRefs |`);
  lines.push(`| Missing Disk Figures | **${integ.missingFiguresCount}** | Out of ${integ.uniqueFiguresReferenced} unique figures |`);
  lines.push(`| Original Exam Contaminations | **${integ.examContaminations}** | Must be \`0\` |`);
  lines.push('');

  // Section 3: Question Bank Breakdown
  lines.push('---');
  lines.push('');
  lines.push('## 3. Question Bank Breakdown & Pedagogical Depth');
  lines.push('');
  lines.push('### By Verification Status');
  lines.push('');
  lines.push(renderKeyValueTable(q.byVerification, 'Status', 'Questions', q.uniqueTotal));
  lines.push('### By Source Type');
  lines.push('');
  lines.push(renderKeyValueTable(q.bySourceType, 'Source Type', 'Questions', q.uniqueTotal));
  lines.push('### By Answer Provenance Basis');
  lines.push('');
  lines.push(renderKeyValueTable(q.byAnswerBasis, 'Basis', 'Questions', q.uniqueTotal));
  lines.push('### By Question Type');
  lines.push('');
  lines.push(renderKeyValueTable(q.byQuestionType, 'Type', 'Questions', q.uniqueTotal));
  lines.push('### By Difficulty');
  lines.push('');
  lines.push(renderKeyValueTable(q.byDifficulty, 'Difficulty', 'Questions', q.uniqueTotal));

  const ped = q.pedagogy;
  lines.push('### Pedagogical Richness');
  lines.push('');
  lines.push('| Quality Attribute | Questions | Coverage |');
  lines.push('| --- | ---: | ---: |');
  lines.push(`| Full per-option explanations (all options) | ${ped.withFullOptionExplanations} | ${pct(ped.withFullOptionExplanations, q.uniqueTotal)} |`);
  lines.push(`| Step-by-step calculation steps | ${ped.withCalculationSteps} | ${pct(ped.withCalculationSteps, q.uniqueTotal)} |`);
  lines.push(`| Common pitfalls noted | ${ped.withCommonPitfalls} | ${pct(ped.withCommonPitfalls, q.uniqueTotal)} |`);
  lines.push(`| Key takeaway included | ${ped.withKeyTakeaway} | ${pct(ped.withKeyTakeaway, q.uniqueTotal)} |`);
  lines.push(`| Incremental hints (0 / 1 / 2 / 3 levels) | ${ped.byHintCount[0]} / ${ped.byHintCount[1]} / ${ped.byHintCount[2]} / ${ped.byHintCount[3]} | ≥1 hint: ${pct(q.uniqueTotal - ped.byHintCount[0], q.uniqueTotal)} |`);
  lines.push(`| Linked to ≥1 theory lesson | ${ped.withRelatedLessons} | ${pct(ped.withRelatedLessons, q.uniqueTotal)} |`);
  lines.push(`| Contains KaTeX math | ${ped.withKatex} | ${pct(ped.withKatex, q.uniqueTotal)} |`);
  lines.push(`| Contains figure(s) | ${ped.withFigures} | ${pct(ped.withFigures, q.uniqueTotal)} |`);
  lines.push(`| Contains structured table | ${ped.withTableData} | ${pct(ped.withTableData, q.uniqueTotal)} |`);
  lines.push(`| Contains code / pseudocode block | ${ped.withCodeBlock} | ${pct(ped.withCodeBlock, q.uniqueTotal)} |`);
  lines.push(`| Uses shared context passage | ${ped.withSharedContext} | ${pct(ped.withSharedContext, q.uniqueTotal)} |`);
  lines.push('');

  // Section 4: Syllabus & Chapter Coverage Matrix
  lines.push('---');
  lines.push('');
  lines.push('## 4. Chapter & Syllabus Coverage Matrix');
  lines.push('');
  lines.push('| # | Chapter ID | Title | Weight | Topics | Lessons | Qs (Src/Gen) | VER | PROV | CONF | UNVER | Cards | CS Entries |');
  lines.push('| ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |');
  for (const ch of m.syllabus.chapters) {
    lines.push(
      `| ${ch.order} | \`${ch.id}\` | ${truncate(ch.title, 48)} | ${ch.examWeightPercent !== null ? `${ch.examWeightPercent}%` : '—'} | ${ch.topics} | ${ch.lessons} | ${ch.questions} (${ch.sourceQuestions}/${ch.generatedQuestions}) | ${ch.VERIFIED} | ${ch.PROVISIONAL} | ${ch.CONFLICTING} | ${ch.UNVERIFIED} | ${ch.flashcards} | ${ch.cheatSheetEntries} |`,
    );
  }
  lines.push('');
  const gaps = m.syllabus.gaps;
  lines.push(
    `- **Chapters without questions:** ${gaps.chaptersWithoutQuestions.length === 0 ? 'None (`0`)' : gaps.chaptersWithoutQuestions.map((id) => `\`${id}\``).join(', ')}`,
  );
  lines.push(
    `- **Chapters without lessons:** ${gaps.chaptersWithoutLessons.length === 0 ? 'None (`0`)' : gaps.chaptersWithoutLessons.map((id) => `\`${id}\``).join(', ')}`,
  );
  lines.push(
    `- **Topics without questions:** ${gaps.topicsWithoutQuestions.length === 0 ? 'None (`0`)' : `${gaps.topicsWithoutQuestions.length} (${gaps.topicsWithoutQuestions.slice(0, 15).map((id) => `\`${id}\``).join(', ')}${gaps.topicsWithoutQuestions.length > 15 ? ', …' : ''})`}`,
  );
  lines.push('');

  // Section 5: Original Exams & Quiz Sets
  lines.push('---');
  lines.push('');
  lines.push('## 5. Original Exams & Quiz Sets');
  lines.push('');
  if (m.exams.items.length > 0) {
    lines.push('| Exam ID | Semester | Type | Completeness | Qs (Act/Exp) | Key Status | VER | PROV | CONF | UNVER | GenQ | Source Material |');
    lines.push('| --- | --- | --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | --- |');
    for (const ex of m.exams.items) {
      lines.push(
        `| \`${ex.id}\` | ${escapeMd(ex.semester)} | \`${ex.sourceType}\` | \`${ex.completeness}\` | ${ex.actualQuestionCount}/${ex.expectedQuestionCount ?? '?'} | \`${ex.answerKeyStatus}\` | ${ex.verification.VERIFIED} | ${ex.verification.PROVISIONAL} | ${ex.verification.CONFLICTING} | ${ex.verification.UNVERIFIED} | ${ex.generatedInExam} | \`${ex.sourceMaterialId}\` |`,
      );
    }
    lines.push('');
  } else {
    lines.push('_No original exam entries in `exams.json`._');
    lines.push('');
  }

  // Section 6: Lessons, Cheat Sheets & Flashcards Depth
  lines.push('---');
  lines.push('');
  lines.push('## 6. Study Library Depth (Lessons, Cheat Sheets, Flashcards)');
  lines.push('');
  lines.push('| Artifact Metric | Count |');
  lines.push('| --- | ---: |');
  lines.push(`| Lessons | ${m.lessons.count} |`);
  lines.push(`| Total Objectives | ${m.lessons.objectives} |`);
  lines.push(`| Definitions | ${m.lessons.definitions} |`);
  lines.push(`| Key Points | ${m.lessons.keyPoints} |`);
  lines.push(`| KaTeX Formulas | ${m.lessons.formulas} |`);
  lines.push(`| Worked Examples | ${m.lessons.examples} |`);
  lines.push(`| Worked Calculations | ${m.lessons.workedCalculations} |`);
  lines.push(`| Comparison Tables | ${m.lessons.comparisonTables} |`);
  lines.push(`| Diagrams / Figures in Lessons | ${m.lessons.diagrams} |`);
  lines.push(`| Common Mistakes / MCQ Traps | ${m.lessons.commonMistakes} / ${m.lessons.mcqTraps} |`);
  lines.push(`| Self-Check Question Links | ${m.lessons.selfCheckLinks} |`);
  lines.push(`| Cheat Sheet Groups / Entries | ${m.cheatsheets.groups} / ${m.cheatsheets.entries} |`);
  lines.push(`| Flashcards | ${m.flashcards.count} |`);
  lines.push('');

  // Section 7: Multi-Exam Deduplication
  if (m.multiExamTopItems.length > 0) {
    lines.push('---');
    lines.push('');
    lines.push(`## 7. Multi-Exam Deduplicated Questions (Top ${m.multiExamTopItems.length})`);
    lines.push('');
    lines.push('| Question ID | Chapter | Appearances | Exam IDs | Stem Preview |');
    lines.push('| --- | --- | ---: | --- | --- |');
    for (const item of m.multiExamTopItems) {
      lines.push(
        `| \`${item.id}\` | \`${item.chapterId}\` | ${item.examCount} | ${item.examIds.map((e) => `\`${e}\``).join(', ')} | ${item.stemPreview} |`,
      );
    }
    lines.push('');
  }

  // Section 8: Honest Verification Triage (CONFLICTING & UNVERIFIED)
  lines.push('---');
  lines.push('');
  lines.push('## 8. Honest Verification Triage (`CONFLICTING` & `UNVERIFIED`)');
  lines.push('');
  lines.push(`### \`CONFLICTING\` Questions (${m.conflictingItems.length})`);
  lines.push('');
  if (m.conflictingItems.length === 0) {
    lines.push('_None recorded._');
  } else {
    lines.push('| Question ID | Chapter | Competing Sources | Stem Preview |');
    lines.push('| --- | --- | --- | --- |');
    for (const ci of m.conflictingItems) {
      lines.push(`| \`${ci.id}\` | \`${ci.chapterId}\` | ${escapeMd(ci.competingSummary)} | ${ci.stemPreview} |`);
    }
  }
  lines.push('');

  lines.push(`### \`UNVERIFIED\` Questions (${m.unverifiedItems.length})`);
  lines.push('');
  if (m.unverifiedItems.length === 0) {
    lines.push('_None recorded._');
  } else {
    const shown = m.unverifiedItems.slice(0, 50);
    lines.push('| Question ID | Chapter | Basis | Verification Note | Stem Preview |');
    lines.push('| --- | --- | --- | --- | --- |');
    for (const ui of shown) {
      lines.push(`| \`${ui.id}\` | \`${ui.chapterId}\` | \`${ui.basis}\` | ${ui.note} | ${ui.stemPreview} |`);
    }
    if (m.unverifiedItems.length > shown.length) {
      lines.push('');
      lines.push(`_Showing first ${shown.length} of ${m.unverifiedItems.length} UNVERIFIED items; full data available in \`CONTENT-SUMMARY.json\`._`);
    }
  }
  lines.push('');

  // Section 9: Integrity & Figure Assets
  lines.push('---');
  lines.push('');
  lines.push('## 9. Referential Integrity & Figure Assets');
  lines.push('');
  lines.push(`- **Total \`sourceRefs\` checked:** ${integ.totalSourceRefs}`);
  lines.push(`- **Broken \`sourceRefs\`:** \`${integ.brokenSourceRefs}\``);
  lines.push(`- **Non-generated questions missing \`sourceRefs\`:** \`${integ.withoutSourceRefNonGenerated}\``);
  lines.push(`- **Original exams contaminated with \`GENERATED_PRACTICE\`:** \`${integ.examContaminations}\``);
  lines.push(`- **Unique figures referenced:** ${integ.uniqueFiguresReferenced} (original crop refs: ${integ.originalCropRefs}, derivative refs: ${integ.derivativeFigureRefs})`);
  lines.push(`- **Missing figure files under \`public/\`:** \`${integ.missingFiguresCount}\``);
  if (integ.missingFigures.length > 0) {
    lines.push('');
    for (const src of integ.missingFigures) {
      lines.push(`  - Missing: \`${src}\``);
    }
  }
  lines.push('');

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
  const packsRoot = path.resolve(cwd, opts.packsDir);
  const publicRoot = path.resolve(cwd, opts.publicDir);
  const ledgerPath = path.resolve(cwd, opts.ledger);
  const pubManifestPath = path.resolve(cwd, opts.pubManifest);
  const outDir = path.resolve(cwd, opts.outDir);

  const ledger = readJsonOptional(ledgerPath);
  const ledgerAllRows = Array.isArray(ledger?.rows) ? ledger.rows : [];
  const pubManifest = readJsonOptional(pubManifestPath);
  const pubAllMaterials = Array.isArray(pubManifest?.materials) ? pubManifest.materials : [];

  const generatedAt = new Date().toISOString();
  const subjectsOut = {};
  const missingPacks = [];

  for (const subjectId of opts.subjects) {
    if (!SUBJECT_META[subjectId]) {
      console.error(`Error: Unknown subject "${subjectId}". Expected one of: ${DEFAULT_SUBJECTS.join(', ')}.`);
      process.exit(2);
    }
    const pack = loadSubjectPack(packsRoot, subjectId, opts.allowPartial);
    if (!pack && !opts.allowPartial) {
      missingPacks.push(subjectId);
      continue;
    }
    const sLedgerRows = ledgerAllRows.filter((r) => r.subjectId === subjectId);
    const sPubMaterials = pubAllMaterials.filter((m) => m.subjectId === subjectId);
    subjectsOut[subjectId] = computeSubjectMetrics(
      subjectId,
      pack,
      sLedgerRows,
      sPubMaterials,
      publicRoot,
    );
  }

  if (missingPacks.length > 0) {
    console.error(
      `Error: Missing subject pack director(ies): ${missingPacks.join(', ')} under ${path.relative(cwd, packsRoot)}. Pass --allow-partial to emit partial/ledger-only reports.`,
    );
    process.exit(1);
  }

  const presentMetrics = Object.values(subjectsOut).filter((s) => s.packPresent);
  const overall = {
    subjectsIncluded: opts.subjects,
    subjectsWithPacks: presentMetrics.map((s) => s.subjectId),
    sourceLedgerFilesTotal: Object.values(subjectsOut).reduce((a, s) => a + s.ledger.totalFiles, 0),
    sourceLedgerFilesUnique: Object.values(subjectsOut).reduce((a, s) => a + s.ledger.uniqueFiles, 0),
    sourceLedgerPagesUnique: Object.values(subjectsOut).reduce((a, s) => a + s.ledger.uniquePages, 0),
    uniqueQuestions: presentMetrics.reduce((a, s) => a + s.questions.uniqueTotal, 0),
    sourceBackedQuestions: presentMetrics.reduce((a, s) => a + s.questions.sourceBacked, 0),
    generatedPracticeQuestions: presentMetrics.reduce((a, s) => a + s.questions.generatedPractice, 0),
    byVerification: {
      VERIFIED: presentMetrics.reduce((a, s) => a + s.questions.byVerification.VERIFIED, 0),
      PROVISIONAL: presentMetrics.reduce((a, s) => a + s.questions.byVerification.PROVISIONAL, 0),
      CONFLICTING: presentMetrics.reduce((a, s) => a + s.questions.byVerification.CONFLICTING, 0),
      UNVERIFIED: presentMetrics.reduce((a, s) => a + s.questions.byVerification.UNVERIFIED, 0),
    },
    rawExamAppearances: presentMetrics.reduce((a, s) => a + s.questions.deduplication.rawExamAppearances, 0),
    multiExamUniqueQuestions: presentMetrics.reduce(
      (a, s) => a + s.questions.deduplication.multiExamUniqueQuestions,
      0,
    ),
    mergedDuplicateAppearances: presentMetrics.reduce(
      (a, s) => a + s.questions.deduplication.mergedDuplicateAppearances,
      0,
    ),
    examsTotal: presentMetrics.reduce((a, s) => a + s.exams.total, 0),
    chaptersTotal: presentMetrics.reduce((a, s) => a + s.syllabus.chaptersCount, 0),
    topicsTotal: presentMetrics.reduce((a, s) => a + s.syllabus.topicsCount, 0),
    lessonsTotal: presentMetrics.reduce((a, s) => a + s.lessons.count, 0),
    cheatsheetsTotal: presentMetrics.reduce((a, s) => a + s.cheatsheets.count, 0),
    cheatSheetEntriesTotal: presentMetrics.reduce((a, s) => a + s.cheatsheets.entries, 0),
    flashcardsTotal: presentMetrics.reduce((a, s) => a + s.flashcards.count, 0),
    contextsTotal: presentMetrics.reduce((a, s) => a + s.contextsCount, 0),
    materialsTotal: presentMetrics.reduce((a, s) => a + s.materialsCount, 0),
    brokenSourceRefsTotal: presentMetrics.reduce((a, s) => a + s.integrity.brokenSourceRefs, 0),
    missingFiguresTotal: presentMetrics.reduce((a, s) => a + s.integrity.missingFiguresCount, 0),
    examContaminationsTotal: presentMetrics.reduce((a, s) => a + s.integrity.examContaminations, 0),
    publicationApprovedTotal: Object.values(subjectsOut).reduce(
      (a, s) => a + s.publication.approvedCount,
      0,
    ),
    publicationPendingTotal: Object.values(subjectsOut).reduce(
      (a, s) => a + s.publication.pendingCount,
      0,
    ),
    publicationHeldTotal: Object.values(subjectsOut).reduce(
      (a, s) => a + s.publication.heldCount,
      0,
    ),
  };

  const summaryDoc = {
    schemaVersion: '1.0.0',
    generatedAt,
    inputs: {
      packsDir: path.relative(cwd, packsRoot) || '.',
      ledgerPath: ledger ? path.relative(cwd, ledgerPath) : null,
      publicationManifestPath: pubManifest ? path.relative(cwd, pubManifestPath) : null,
    },
    overall,
    subjects: subjectsOut,
  };

  if (opts.dryRun) {
    console.log(`[DRY RUN] Would write reports to ${path.relative(cwd, outDir) || '.'}:`);
    for (const subjectId of opts.subjects) {
      const m = subjectsOut[subjectId];
      console.log(
        `  - QUALITY-REPORT-${subjectId.toUpperCase()}.md (packPresent=${m.packPresent}, uniqueQ=${m.questions?.uniqueTotal ?? 0}, ledgerFiles=${m.ledger.totalFiles})`,
      );
    }
    console.log(
      `  - CONTENT-SUMMARY.json (totalUniqueQ=${overall.uniqueQuestions}, brokenSrc=${overall.brokenSourceRefsTotal}, examContam=${overall.examContaminationsTotal})`,
    );
    process.exit(0);
  }

  fs.mkdirSync(outDir, { recursive: true });
  const written = [];
  for (const subjectId of opts.subjects) {
    const filename = `QUALITY-REPORT-${subjectId.toUpperCase()}.md`;
    const target = path.join(outDir, filename);
    fs.writeFileSync(target, renderSubjectMarkdown(subjectsOut[subjectId], generatedAt), 'utf8');
    written.push(path.relative(cwd, target));
  }
  const summaryTarget = path.join(outDir, 'CONTENT-SUMMARY.json');
  fs.writeFileSync(summaryTarget, JSON.stringify(summaryDoc, null, 2) + '\n', 'utf8');
  written.push(path.relative(cwd, summaryTarget));

  console.log('Generated content quality reports:');
  for (const w of written) {
    console.log(`  - ${w}`);
  }
  console.log(
    `Totals: ${overall.uniqueQuestions} unique Qs (${overall.byVerification.VERIFIED} VERIFIED, ${overall.byVerification.PROVISIONAL} PROVISIONAL, ${overall.byVerification.CONFLICTING} CONFLICTING, ${overall.byVerification.UNVERIFIED} UNVERIFIED), ${overall.examsTotal} exams, ${overall.lessonsTotal} lessons, ${overall.brokenSourceRefsTotal} broken source refs.`,
  );
}

main();
