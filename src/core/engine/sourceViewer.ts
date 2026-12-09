import {
  resolveMaterialAccess,
  type MaterialAccessEnv,
  type MaterialAccessResult,
} from './packLoader';
import type {
  EvidenceType,
  MaterialClassification,
  MaterialRecord,
  NormalizedBBox,
  Question,
  QuestionSourceType,
  SourceReference,
  SubjectId,
} from '../types';
import { sanitizeStudentText, stripSubjectPrefix } from '../utils/studentText';

export type MaterialLookup = Readonly<Record<string, MaterialRecord>> | ReadonlyMap<string, MaterialRecord>;

export type SourceTriggerLabel =
  | 'Xem đề gốc'
  | 'Xem tài liệu gốc'
  | 'Xem tài liệu tham khảo';

export type SourceKindBadge = 'Đề gốc' | 'Quiz gốc' | 'Đáp án' | 'Slide' | 'Tài liệu';

export interface ResolvedSourceTarget {
  readonly key: string;
  readonly requestedMaterialId: string;
  readonly effectiveMaterialId: string;
  readonly material: MaterialRecord;
  readonly ref: SourceReference;
  readonly pdfPage: number;
  readonly hasExplicitPage: boolean;
  readonly printedPage?: string;
  readonly originalQuestionNumber?: string;
  readonly section?: string;
  readonly bbox: NormalizedBBox | null;
  readonly isPdf: boolean;
  readonly isExamSource: boolean;
  readonly isAnswerKey: boolean;
  readonly mayContainAnswers: boolean;
  readonly kindBadge: SourceKindBadge;
  readonly displayTitle: string;
  readonly optionLabel: string;
  readonly sourceRole: 'question' | 'answer_provenance' | 'exam_default';
}

export interface ResolvedQuestionSources {
  readonly questionId: string;
  readonly questionLabel?: string;
  readonly triggerLabel: SourceTriggerLabel | null;
  readonly targets: readonly ResolvedSourceTarget[];
  readonly hasNonPdfOnly: boolean;
}

export interface ResolveQuestionSourcesOptions {
  /** Include `answerProvenance.primarySource` (enable post-check/review; defaults to `false` to prevent REG-015 spoilers). */
  readonly includeAnswerProvenance?: boolean;
  /** Optional fallback source reference (e.g. an `OriginalExam`'s parent `sourceMaterialId`). */
  readonly fallbackRef?: SourceReference | null;
  /** Compact learner-facing question marker shown in the open viewer subtitle (e.g. "Câu 12"). */
  readonly questionLabel?: string;
  /** Optional access environment override (mainly for tests / SSR checks). */
  readonly envOverride?: MaterialAccessEnv;
}

export type GuardedMaterialAccess =
  | { readonly allowed: true; readonly reason: null; readonly access: MaterialAccessResult }
  | {
      readonly allowed: false;
      readonly reason: 'EXAM_LOCKED' | 'NON_PDF';
      readonly access: null;
    };

export type SplitViewportBucket = 'wide' | 'compact';

export const SOURCE_VIEWER_SPLIT_STORAGE_KEY = 'exam-studio.sourceViewerSplit.v1' as const;
export const SPLIT_MIN_CONTAINER_WIDTH = 840;
export const SPLIT_MIN_VIEWPORT_WIDTH = 960;
export const SPLIT_MIN_LEFT_PX = 380;
export const SPLIT_MIN_RIGHT_PX = 380;
export const SPLIT_HANDLE_PX = 10;
export const SPLIT_WIDE_VIEWPORT_PX = 1360;
export const SPLIT_DEFAULT_LEFT_WIDE = 52;
export const SPLIT_DEFAULT_LEFT_COMPACT = 48;

const EXAM_CLASSIFICATIONS: ReadonlySet<MaterialClassification> = new Set([
  'ORIGINAL_FINAL_EXAM',
  'MIDTERM_EXAM',
  'SAMPLE_EXAM',
  'LMS_QUIZ',
  'QUIZ_ANSWER_KEY',
  'ANSWER_KEY',
]);

const DOC_CLASSIFICATIONS: ReadonlySet<MaterialClassification> = new Set([
  'SLIDE',
  'TEXTBOOK_OR_CHAPTER',
  'SUMMARY_NOTES',
  'EXERCISE_OR_LAB',
  'SYLLABUS_OR_ADMIN',
]);

const EXAM_EVIDENCE_TYPES: ReadonlySet<EvidenceType> = new Set([
  'EXAM_PAPER',
  'QUIZ',
  'ANSWER_KEY',
]);

const DOC_EVIDENCE_TYPES: ReadonlySet<EvidenceType> = new Set([
  'SLIDE',
  'SUMMARY',
  'DIAGRAM',
]);

function lookupMaterial(
  materialsById: MaterialLookup | undefined,
  materialId: string | undefined,
): MaterialRecord | undefined {
  if (!materialsById || !materialId) return undefined;
  if (materialsById instanceof Map) {
    return materialsById.get(materialId);
  }
  return (materialsById as Readonly<Record<string, MaterialRecord>>)[materialId];
}

/**
 * Resolves `DUPLICATE_ALIAS` entries to their canonical `MaterialRecord` with cycle protection.
 */
export function resolveCanonicalMaterial(
  materialsById: MaterialLookup | undefined,
  materialId: string | undefined,
): MaterialRecord | undefined {
  let current = lookupMaterial(materialsById, materialId);
  if (!current) return undefined;

  const visited = new Set<string>([current.materialId]);
  while (
    current.publicationStatus === 'DUPLICATE_ALIAS' &&
    current.duplicateOf &&
    !visited.has(current.duplicateOf)
  ) {
    visited.add(current.duplicateOf);
    const next = lookupMaterial(materialsById, current.duplicateOf);
    if (!next) break;
    current = next;
  }
  return current;
}

function isPdfAccessUrl(url: string | null | undefined): boolean {
  if (!url) return false;
  const pathOnly = url.split(/[?#]/, 1)[0] ?? '';
  return pathOnly.toLowerCase().endsWith('.pdf');
}

function isRawPdfMaterial(
  material: Pick<MaterialRecord, 'extension' | 'textLayerStatus' | 'mimeType'>,
): boolean {
  if (material.textLayerStatus === 'NON_PDF') return false;
  const ext = (material.extension ?? '').trim().replace(/^\./, '').toLowerCase();
  if (ext) return ext === 'pdf';
  return (material.mimeType ?? '').toLowerCase() === 'application/pdf';
}

/**
 * Returns true when a material is a renderable PDF — either natively PDF, or an approved
 * production `PUBLIC_R2` PDF derivative (e.g. offline DOCX→PDF). Raw `.docx` served in
 * `LOCAL_DEV` stays `false` so non-PDF bytes are never passed to PDF.js.
 */
export function isPdfMaterial(
  material: Pick<MaterialRecord, 'extension' | 'textLayerStatus' | 'mimeType'>,
  resolvedAccess?: MaterialAccessResult | null,
): boolean {
  if (
    resolvedAccess?.viewable &&
    resolvedAccess.mode === 'PUBLIC_R2' &&
    isPdfAccessUrl(resolvedAccess.url)
  ) {
    return true;
  }
  return isRawPdfMaterial(material);
}

/**
 * Validates a normalized `[0..1]` page bounding box. Never synthesizes boxes for page-level refs.
 */
export function isValidNormalizedBBox(
  bbox: NormalizedBBox | null | undefined,
): bbox is NormalizedBBox {
  if (!bbox) return false;
  const { x, y, w, h } = bbox;
  if (
    !Number.isFinite(x) ||
    !Number.isFinite(y) ||
    !Number.isFinite(w) ||
    !Number.isFinite(h)
  ) {
    return false;
  }
  if (x < 0 || x > 1 || y < 0 || y > 1 || w <= 0 || w > 1 || h <= 0 || h > 1) {
    return false;
  }
  return x + w <= 1.001 && y + h <= 1.001;
}

function isAnswerKeySource(ref: SourceReference, material: MaterialRecord): boolean {
  return (
    ref.evidenceType === 'ANSWER_KEY' ||
    material.contentClassification === 'ANSWER_KEY'
  );
}

function classifyKindBadge(ref: SourceReference, material: MaterialRecord): SourceKindBadge {
  if (ref.evidenceType === 'ANSWER_KEY' || material.contentClassification === 'ANSWER_KEY') {
    return 'Đáp án';
  }
  if (
    material.contentClassification === 'LMS_QUIZ' ||
    material.contentClassification === 'QUIZ_ANSWER_KEY' ||
    ref.evidenceType === 'QUIZ'
  ) {
    return 'Quiz gốc';
  }
  if (
    material.contentClassification === 'ORIGINAL_FINAL_EXAM' ||
    material.contentClassification === 'MIDTERM_EXAM' ||
    material.contentClassification === 'SAMPLE_EXAM' ||
    ref.evidenceType === 'EXAM_PAPER'
  ) {
    return 'Đề gốc';
  }
  if (material.contentClassification === 'SLIDE' || ref.evidenceType === 'SLIDE') {
    return 'Slide';
  }
  return 'Tài liệu';
}

function formatQuestionTag(raw: string | undefined): string {
  if (!raw) return '';
  const clean = raw.trim();
  if (!clean) return '';
  return /^(câu|q|bài)\b/i.test(clean) ? clean : `Câu ${clean}`;
}

function formatDisplayTitle(material: MaterialRecord, subjectId: SubjectId): string {
  const base = stripSubjectPrefix(material.displayTitle.normalize('NFC'), subjectId);
  const cleaned = sanitizeStudentText(base).trim();
  return cleaned.length > 0 ? cleaned : 'Tài liệu gốc';
}

function buildOptionLabel(params: {
  displayTitle: string;
  hasExplicitPage: boolean;
  pdfPage: number;
  printedPage?: string;
  originalQuestionNumber?: string;
  kindBadge: SourceKindBadge;
}): string {
  const parts = [params.displayTitle];
  if (params.hasExplicitPage) {
    parts.push(`tr. ${params.pdfPage}`);
  } else if (params.printedPage) {
    parts.push(`tr. ${params.printedPage}`);
  }
  const qTag = formatQuestionTag(params.originalQuestionNumber);
  if (qTag) parts.push(qTag);
  return `${parts.join(' · ')} (${params.kindBadge})`;
}

function normalizePageNumber(
  rawPage: number | undefined,
  pageCount: number | null,
): { pdfPage: number; hasExplicitPage: boolean } {
  if (typeof rawPage !== 'number' || !Number.isFinite(rawPage) || rawPage < 1) {
    return { pdfPage: 1, hasExplicitPage: false };
  }
  const truncated = Math.trunc(rawPage);
  if (typeof pageCount === 'number' && pageCount >= 1) {
    return { pdfPage: Math.min(truncated, pageCount), hasExplicitPage: true };
  }
  return { pdfPage: truncated, hasExplicitPage: true };
}

/**
 * Exact learner-facing trigger button label contract:
 * - No usable PDF target -> `null` (hide trigger; no fake provenance/button)
 * - Derived / authored (`ADAPTED_SOURCE`, `GENERATED_PRACTICE`) -> `Xem tài liệu tham khảo`
 * - Real exam/quiz question -> `Xem đề gốc`
 * - Original slide/textbook/document question -> `Xem tài liệu gốc`
 */
export function resolveSourceTriggerLabel(
  sourceType: QuestionSourceType,
  primaryTarget: Pick<ResolvedSourceTarget, 'material' | 'ref' | 'isExamSource'> | null | undefined,
): SourceTriggerLabel | null {
  if (!primaryTarget) return null;
  if (sourceType === 'ADAPTED_SOURCE' || sourceType === 'GENERATED_PRACTICE') {
    return 'Xem tài liệu tham khảo';
  }
  if (primaryTarget.isExamSource) {
    return 'Xem đề gốc';
  }
  if (
    DOC_CLASSIFICATIONS.has(primaryTarget.material.contentClassification) ||
    DOC_EVIDENCE_TYPES.has(primaryTarget.ref.evidenceType)
  ) {
    return 'Xem tài liệu gốc';
  }
  return 'Xem tài liệu tham khảo';
}

function toResolvedTarget(
  ref: SourceReference,
  subjectId: SubjectId,
  materialsById: MaterialLookup | undefined,
  sourceRole: ResolvedSourceTarget['sourceRole'],
  envOverride?: MaterialAccessEnv,
): ResolvedSourceTarget | null {
  const material = resolveCanonicalMaterial(materialsById, ref.materialId);
  if (!material) return null;
  if (material.subjectId !== subjectId) return null;

  const isPdf = isRawPdfMaterial(material)
    ? true
    : isPdfMaterial(material, resolveMaterialAccess(material, envOverride));
  const { pdfPage, hasExplicitPage } = normalizePageNumber(ref.pdfPage, material.pageCount);
  const isAnswerKey = isAnswerKeySource(ref, material);
  const isExamSource =
    EXAM_CLASSIFICATIONS.has(material.contentClassification) ||
    EXAM_EVIDENCE_TYPES.has(ref.evidenceType);
  const mayContainAnswers =
    isAnswerKey ||
    material.contentClassification === 'QUIZ_ANSWER_KEY' ||
    material.hasAnswers === 'OFFICIAL' ||
    material.hasAnswers === 'EMBEDDED_IN_QUIZ' ||
    material.hasAnswers === 'COMMUNITY_OR_STUDENT';
  const kindBadge = classifyKindBadge(ref, material);
  const displayTitle = formatDisplayTitle(material, subjectId);
  const bbox = isValidNormalizedBBox(ref.bbox) ? ref.bbox : null;
  const pageKey = hasExplicitPage ? pdfPage : 0;

  return {
    key: `${material.materialId}::${pageKey}`,
    requestedMaterialId: ref.materialId,
    effectiveMaterialId: material.materialId,
    material,
    ref,
    pdfPage,
    hasExplicitPage,
    printedPage: ref.printedPage,
    originalQuestionNumber: ref.originalQuestionNumber,
    section: ref.section,
    bbox,
    isPdf,
    isExamSource,
    isAnswerKey,
    mayContainAnswers,
    kindBadge,
    displayTitle,
    optionLabel: buildOptionLabel({
      displayTitle,
      hasExplicitPage,
      pdfPage,
      printedPage: ref.printedPage,
      originalQuestionNumber: ref.originalQuestionNumber,
      kindBadge,
    }),
    sourceRole,
  };
}

function mergeDuplicateTarget(
  existing: ResolvedSourceTarget,
  incoming: ResolvedSourceTarget,
): ResolvedSourceTarget {
  const printedPage = existing.printedPage ?? incoming.printedPage;
  const originalQuestionNumber =
    existing.originalQuestionNumber ?? incoming.originalQuestionNumber;
  const section = existing.section ?? incoming.section;
  const bbox = existing.bbox ?? incoming.bbox;
  const mayContainAnswers = existing.mayContainAnswers || incoming.mayContainAnswers;

  if (
    printedPage === existing.printedPage &&
    originalQuestionNumber === existing.originalQuestionNumber &&
    section === existing.section &&
    bbox === existing.bbox &&
    mayContainAnswers === existing.mayContainAnswers
  ) {
    return existing;
  }

  return {
    ...existing,
    printedPage,
    originalQuestionNumber,
    section,
    bbox,
    mayContainAnswers,
    optionLabel: buildOptionLabel({
      displayTitle: existing.displayTitle,
      hasExplicitPage: existing.hasExplicitPage,
      pdfPage: existing.pdfPage,
      printedPage,
      originalQuestionNumber,
      kindBadge: existing.kindBadge,
    }),
  };
}

/**
 * Resolves, canonicalizes (`DUPLICATE_ALIAS`), deduplicates by `(effectiveMaterialId, pdfPage)`,
 * enforces strict subject isolation + PDF-only rendering, suppresses extra answer-key provenance
 * before check (`REG-015`), and computes the exact truthful Vietnamese trigger label.
 */
export function resolveQuestionSources(
  question: Pick<Question, 'id' | 'subjectId' | 'sourceType' | 'sourceRefs' | 'answerProvenance'> | null | undefined,
  materialsById: MaterialLookup | undefined,
  options: ResolveQuestionSourcesOptions = {},
): ResolvedQuestionSources {
  if (!question) {
    return {
      questionId: '',
      questionLabel: options.questionLabel,
      triggerLabel: null,
      targets: [],
      hasNonPdfOnly: false,
    };
  }

  const includeAnswerProvenance = Boolean(options.includeAnswerProvenance);
  const rawCandidates: Array<{ ref: SourceReference; role: ResolvedSourceTarget['sourceRole'] }> =
    question.sourceRefs.map((ref) => ({ ref, role: 'question' }));

  const primaryProv = question.answerProvenance?.primarySource;
  if (primaryProv && includeAnswerProvenance) {
    rawCandidates.push({ ref: primaryProv, role: 'answer_provenance' });
  }

  if (options.fallbackRef && rawCandidates.length === 0) {
    rawCandidates.push({ ref: options.fallbackRef, role: 'exam_default' });
  }

  const dedupedPdf = new Map<string, ResolvedSourceTarget>();
  let sawNonPdf = false;

  for (const candidate of rawCandidates) {
    const resolved = toResolvedTarget(
      candidate.ref,
      question.subjectId,
      materialsById,
      candidate.role,
      options.envOverride,
    );
    if (!resolved) continue;
    if (!resolved.isPdf) {
      sawNonPdf = true;
      continue;
    }
    const existing = dedupedPdf.get(resolved.key);
    if (existing) {
      dedupedPdf.set(resolved.key, mergeDuplicateTarget(existing, resolved));
    } else {
      dedupedPdf.set(resolved.key, resolved);
    }
  }

  let ordered = Array.from(dedupedPdf.values());

  // Pre-check: never lead with an ANSWER_KEY target if a non-answer-key source exists (REG-015).
  if (!includeAnswerProvenance && ordered.length > 1) {
    const nonKeys = ordered.filter((t) => !t.isAnswerKey);
    const keys = ordered.filter((t) => t.isAnswerKey);
    if (nonKeys.length > 0 && keys.length > 0) {
      ordered = [...nonKeys, ...keys];
    }
  }

  // If still empty pre-check and a fallback exam paper PDF was provided, consider it.
  if (ordered.length === 0 && options.fallbackRef && rawCandidates.every((c) => c.role !== 'exam_default')) {
    const fb = toResolvedTarget(options.fallbackRef, question.subjectId, materialsById, 'exam_default');
    if (fb?.isPdf) {
      ordered = [fb];
    } else if (fb) {
      sawNonPdf = true;
    }
  }

  const triggerLabel = resolveSourceTriggerLabel(question.sourceType, ordered[0]);

  return {
    questionId: question.id,
    questionLabel: options.questionLabel,
    triggerLabel,
    targets: ordered,
    hasNonPdfOnly: ordered.length === 0 && sawNonPdf,
  };
}

/**
 * Resolves a single clicked `SourceReference` within an already-resolved list,
 * matching canonical `effectiveMaterialId` + normalized page (or falling back to `effectiveMaterialId`).
 */
export function findMatchingTargetIndex(
  targets: readonly ResolvedSourceTarget[],
  ref: Pick<SourceReference, 'materialId' | 'pdfPage'>,
  materialsById?: MaterialLookup,
): number {
  if (targets.length === 0) return 0;
  const canonical = resolveCanonicalMaterial(materialsById, ref.materialId);
  const targetId = canonical?.materialId ?? ref.materialId;
  const targetPage =
    typeof ref.pdfPage === 'number' && Number.isFinite(ref.pdfPage) && ref.pdfPage >= 1
      ? Math.trunc(ref.pdfPage)
      : null;

  if (targetPage !== null) {
    const exact = targets.findIndex(
      (t) =>
        (t.effectiveMaterialId === targetId || t.requestedMaterialId === ref.materialId) &&
        t.pdfPage === targetPage,
    );
    if (exact !== -1) return exact;
  }

  const sameDoc = targets.findIndex(
    (t) => t.effectiveMaterialId === targetId || t.requestedMaterialId === ref.materialId,
  );
  return sameDoc !== -1 ? sameDoc : 0;
}

/**
 * Enforces closed-book exam lock (`REG-009`) and PDF-only gate strictly BEFORE calling
 * `resolveMaterialAccess()`. Never leaks or constructs URLs when locked.
 */
export function resolveGuardedMaterialAccess(params: {
  material: MaterialRecord;
  locked: boolean;
  materialsById?: MaterialLookup;
  envOverride?: MaterialAccessEnv;
}): GuardedMaterialAccess {
  if (params.locked) {
    return { allowed: false, reason: 'EXAM_LOCKED', access: null };
  }
  const candidate = params.materialsById
    ? (resolveCanonicalMaterial(params.materialsById, params.material.materialId) ?? params.material)
    : params.material;
  const effective =
    candidate.subjectId === params.material.subjectId ? candidate : params.material;
  const access = resolveMaterialAccess(effective, params.envOverride);
  if (!isPdfMaterial(effective, access)) {
    return { allowed: false, reason: 'NON_PDF', access: null };
  }
  return {
    allowed: true,
    reason: null,
    access,
  };
}

export function canUseSplitLayout(containerWidth: number, viewportWidth: number): boolean {
  if (!Number.isFinite(containerWidth) || !Number.isFinite(viewportWidth)) return false;
  return containerWidth >= SPLIT_MIN_CONTAINER_WIDTH && viewportWidth >= SPLIT_MIN_VIEWPORT_WIDTH;
}

export function getViewportSplitBucket(viewportWidth: number): SplitViewportBucket {
  return Number.isFinite(viewportWidth) && viewportWidth >= SPLIT_WIDE_VIEWPORT_PX
    ? 'wide'
    : 'compact';
}

export function getDefaultSplitLeftPercent(bucket: SplitViewportBucket): number {
  return bucket === 'wide' ? SPLIT_DEFAULT_LEFT_WIDE : SPLIT_DEFAULT_LEFT_COMPACT;
}

export function getSplitPercentBounds(
  containerWidth: number,
  minLeftPx = SPLIT_MIN_LEFT_PX,
  minRightPx = SPLIT_MIN_RIGHT_PX,
  handlePx = SPLIT_HANDLE_PX,
): { min: number; max: number } {
  const usable = Number.isFinite(containerWidth) ? Math.max(1, containerWidth - handlePx) : 1000;
  const rawMin = (minLeftPx / usable) * 100;
  const rawMax = 100 - (minRightPx / usable) * 100;
  if (rawMin >= rawMax) {
    return { min: 50, max: 50 };
  }
  const min = Math.round(Math.max(28, rawMin) * 10) / 10;
  const max = Math.round(Math.min(72, rawMax) * 10) / 10;
  return min <= max ? { min, max } : { min: 50, max: 50 };
}

export function clampSplitLeftPercent(
  percent: number,
  containerWidth: number,
  minLeftPx = SPLIT_MIN_LEFT_PX,
  minRightPx = SPLIT_MIN_RIGHT_PX,
  handlePx = SPLIT_HANDLE_PX,
): number {
  const { min, max } = getSplitPercentBounds(containerWidth, minLeftPx, minRightPx, handlePx);
  if (!Number.isFinite(percent)) {
    return Math.min(max, Math.max(min, 50));
  }
  const rounded = Math.round(percent * 10) / 10;
  return Math.min(max, Math.max(min, rounded));
}

function readSplitStore(): Partial<Record<SplitViewportBucket, number>> {
  if (typeof window === 'undefined') return {};
  try {
    const raw = window.localStorage?.getItem(SOURCE_VIEWER_SPLIT_STORAGE_KEY);
    if (!raw) return {};
    const parsed: unknown = JSON.parse(raw);
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) return {};
    const record = parsed as Record<string, unknown>;
    const out: Partial<Record<SplitViewportBucket, number>> = {};
    if (typeof record.wide === 'number' && Number.isFinite(record.wide)) {
      out.wide = record.wide;
    }
    if (typeof record.compact === 'number' && Number.isFinite(record.compact)) {
      out.compact = record.compact;
    }
    return out;
  } catch {
    return {};
  }
}

export function readStoredSplitLeftPercent(
  bucket: SplitViewportBucket,
  containerWidth: number,
): number {
  const stored = readSplitStore()[bucket];
  const fallback = getDefaultSplitLeftPercent(bucket);
  return clampSplitLeftPercent(stored ?? fallback, containerWidth);
}

export function writeStoredSplitLeftPercent(
  bucket: SplitViewportBucket,
  percent: number,
): void {
  if (typeof window === 'undefined' || !Number.isFinite(percent)) return;
  try {
    const next = { ...readSplitStore(), [bucket]: Math.round(percent * 10) / 10 };
    window.localStorage?.setItem(SOURCE_VIEWER_SPLIT_STORAGE_KEY, JSON.stringify(next));
  } catch {
    // Ignore storage quota or private-mode restrictions cleanly.
  }
}

export function resetStoredSplitLeftPercent(bucket: SplitViewportBucket): void {
  if (typeof window === 'undefined') return;
  try {
    const current = readSplitStore();
    if (!(bucket in current)) return;
    delete current[bucket];
    window.localStorage?.setItem(SOURCE_VIEWER_SPLIT_STORAGE_KEY, JSON.stringify(current));
  } catch {
    // Ignore storage errors cleanly.
  }
}
