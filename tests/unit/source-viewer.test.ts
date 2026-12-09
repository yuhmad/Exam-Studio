import fs from 'node:fs';
import path from 'node:path';
import { beforeEach, describe, expect, it } from 'vitest';
import { acquireBodyScrollLock } from '@/core/utils/scrollLock';
import {
  SOURCE_VIEWER_SPLIT_STORAGE_KEY,
  SPLIT_DEFAULT_LEFT_COMPACT,
  SPLIT_DEFAULT_LEFT_WIDE,
  canUseSplitLayout,
  clampSplitLeftPercent,
  findMatchingTargetIndex,
  getSplitPercentBounds,
  getViewportSplitBucket,
  isPdfMaterial,
  isValidNormalizedBBox,
  readStoredSplitLeftPercent,
  resetStoredSplitLeftPercent,
  resolveCanonicalMaterial,
  resolveGuardedMaterialAccess,
  resolveQuestionSources,
  writeStoredSplitLeftPercent,
} from '@/core/engine/sourceViewer';
import type { MaterialRecord, Question, SourceReference } from '@/core/types';

function makeMaterial(overrides: Partial<MaterialRecord> & { materialId: string }): MaterialRecord {
  const { materialId, ...rest } = overrides;
  return {
    materialId,
    subjectId: 'it3190',
    displayTitle: `IT3190 — Material ${materialId}`,
    originalFilename: `${materialId}.pdf`,
    relativePath: `ML&DM IT3190/${materialId}.pdf`,
    extension: 'pdf',
    mimeType: 'application/pdf',
    sizeBytes: 102400,
    sha256: 'a'.repeat(64),
    duplicateOf: null,
    duplicateAliases: [],
    r2ObjectKey: `materials/it3190/${materialId}.pdf`,
    publicationStatus: 'PENDING_OWNER_REVIEW',
    piiStatus: 'CLEAN',
    pageCount: 12,
    textLayerStatus: 'FULL_TEXT',
    contentClassification: 'ORIGINAL_FINAL_EXAM',
    hasAnswers: 'NONE',
    semester: '20241',
    ...rest,
  };
}

function makeQuestion(
  overrides: Partial<Pick<Question, 'id' | 'subjectId' | 'sourceType' | 'sourceRefs' | 'answerProvenance'>>,
): Pick<Question, 'id' | 'subjectId' | 'sourceType' | 'sourceRefs' | 'answerProvenance'> {
  return {
    id: 'it3190-q-test-001',
    subjectId: 'it3190',
    sourceType: 'ORIGINAL_FINAL_EXAM',
    sourceRefs: [
      {
        materialId: 'it3190-mat-exam',
        pdfPage: 3,
        originalQuestionNumber: '12',
        evidenceType: 'EXAM_PAPER',
      },
    ],
    answerProvenance: {
      basis: 'OFFICIAL_KEY',
      verificationNotes: 'Verified against official key.',
    },
    ...overrides,
  };
}

describe('sourceViewer engine (Wave F1)', () => {
  const examMat = makeMaterial({
    materialId: 'it3190-mat-exam',
    displayTitle: 'IT3190 — Đề thi cuối kỳ 2024.1',
    contentClassification: 'ORIGINAL_FINAL_EXAM',
    hasAnswers: 'NONE',
    pageCount: 8,
  });
  const slideMat = makeMaterial({
    materialId: 'it3190-mat-slide',
    displayTitle: 'IT3190 — Slide Chương 4 SVM',
    contentClassification: 'SLIDE',
    hasAnswers: 'NONE',
    pageCount: 40,
  });
  const keyMat = makeMaterial({
    materialId: 'it3190-mat-key',
    displayTitle: 'IT3190 — Đáp án cuối kỳ 2024.1',
    contentClassification: 'ANSWER_KEY',
    hasAnswers: 'OFFICIAL',
    pageCount: 4,
  });
  const aliasMat = makeMaterial({
    materialId: 'it3190-mat-alias',
    displayTitle: 'IT3190 — Bản sao đề cuối kỳ 2024.1',
    publicationStatus: 'DUPLICATE_ALIAS',
    duplicateOf: 'it3190-mat-exam',
    contentClassification: 'ORIGINAL_FINAL_EXAM',
  });
  const docxMat = makeMaterial({
    materialId: 'it3120-mat-013',
    subjectId: 'it3120',
    displayTitle: 'IT3120 — Tài liệu Word',
    originalFilename: 'notes.docx',
    relativePath: 'PTTKHT IT3120/notes.docx',
    extension: 'docx',
    mimeType: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    textLayerStatus: 'NON_PDF',
    contentClassification: 'SUMMARY_NOTES',
  });
  const otherSubjectMat = makeMaterial({
    materialId: 'it3180-mat-001',
    subjectId: 'it3180',
    displayTitle: 'IT3180 — Đề CNPM',
    contentClassification: 'ORIGINAL_FINAL_EXAM',
  });

  const materials = new Map<string, MaterialRecord>([
    [examMat.materialId, examMat],
    [slideMat.materialId, slideMat],
    [keyMat.materialId, keyMat],
    [aliasMat.materialId, aliasMat],
    [docxMat.materialId, docxMat],
    [otherSubjectMat.materialId, otherSubjectMat],
  ]);

  beforeEach(() => {
    window.localStorage.clear();
  });

  it('classifies exact Vietnamese trigger labels and hides trigger when no usable source exists', () => {
    // Real exam question -> Xem đề gốc
    const examRes = resolveQuestionSources(makeQuestion({}), materials);
    expect(examRes.triggerLabel).toBe('Xem đề gốc');
    expect(examRes.targets).toHaveLength(1);
    expect(examRes.targets[0]?.displayTitle).toBe('Đề thi cuối kỳ 2024.1');
    expect(examRes.targets[0]?.optionLabel).not.toContain('ML&DM IT3190');

    // Original slide/textbook question -> Xem tài liệu gốc
    const slideRes = resolveQuestionSources(
      makeQuestion({
        sourceType: 'ORIGINAL_OTHER_SOURCE',
        sourceRefs: [{ materialId: slideMat.materialId, pdfPage: 11, evidenceType: 'SLIDE' }],
      }),
      materials,
    );
    expect(slideRes.triggerLabel).toBe('Xem tài liệu gốc');

    // Adapted exam question -> MUST say Xem tài liệu tham khảo (never Xem đề gốc)
    const adaptedRes = resolveQuestionSources(
      makeQuestion({
        sourceType: 'ADAPTED_SOURCE',
        sourceRefs: [{ materialId: examMat.materialId, pdfPage: 2, evidenceType: 'EXAM_PAPER' }],
      }),
      materials,
    );
    expect(adaptedRes.triggerLabel).toBe('Xem tài liệu tham khảo');

    // Generated practice question with valid slide ref -> Xem tài liệu tham khảo
    const generatedRes = resolveQuestionSources(
      makeQuestion({
        sourceType: 'GENERATED_PRACTICE',
        sourceRefs: [{ materialId: slideMat.materialId, pdfPage: 5, evidenceType: 'SLIDE' }],
      }),
      materials,
    );
    expect(generatedRes.triggerLabel).toBe('Xem tài liệu tham khảo');

    // Missing/dangling sourceRefs or empty list -> hidden (null)
    const emptyRes = resolveQuestionSources(makeQuestion({ sourceRefs: [] }), materials);
    expect(emptyRes.triggerLabel).toBeNull();
    expect(emptyRes.targets).toHaveLength(0);

    const danglingRes = resolveQuestionSources(
      makeQuestion({
        sourceRefs: [{ materialId: 'it3190-mat-missing', pdfPage: 1, evidenceType: 'EXAM_PAPER' }],
      }),
      materials,
    );
    expect(danglingRes.triggerLabel).toBeNull();
    expect(danglingRes.targets).toHaveLength(0);

    // Cross-subject ref is ignored strictly (subject isolation)
    const crossSubjectRes = resolveQuestionSources(
      makeQuestion({
        subjectId: 'it3190',
        sourceRefs: [{ materialId: otherSubjectMat.materialId, pdfPage: 1, evidenceType: 'EXAM_PAPER' }],
      }),
      materials,
    );
    expect(crossSubjectRes.triggerLabel).toBeNull();
  });

  it('guards against non-PDF materials such as .docx (it3120-mat-013)', () => {
    expect(isPdfMaterial(docxMat)).toBe(false);
    expect(isPdfMaterial(examMat)).toBe(true);

    const res = resolveQuestionSources(
      makeQuestion({
        subjectId: 'it3120',
        sourceType: 'ORIGINAL_OTHER_SOURCE',
        sourceRefs: [{ materialId: docxMat.materialId, pdfPage: 1, evidenceType: 'SUMMARY' }],
      }),
      materials,
    );
    expect(res.triggerLabel).toBeNull();
    expect(res.targets).toHaveLength(0);
    expect(res.hasNonPdfOnly).toBe(true);

    const guarded = resolveGuardedMaterialAccess({ material: docxMat, locked: false });
    expect(guarded.allowed).toBe(false);
    expect(guarded.reason).toBe('NON_PDF');
    expect(guarded.access).toBeNull();
  });

  it('redirects DUPLICATE_ALIAS to canonical material and deduplicates (materialId, pdfPage)', () => {
    expect(resolveCanonicalMaterial(materials, aliasMat.materialId)?.materialId).toBe(
      examMat.materialId,
    );

    const refs: SourceReference[] = [
      { materialId: aliasMat.materialId, pdfPage: 3, evidenceType: 'EXAM_PAPER' },
      {
        materialId: examMat.materialId,
        pdfPage: 3,
        originalQuestionNumber: '12',
        section: 'Phần I',
        evidenceType: 'EXAM_PAPER',
      },
      { materialId: slideMat.materialId, pdfPage: 15, evidenceType: 'SLIDE' },
    ];
    const res = resolveQuestionSources(makeQuestion({ sourceRefs: refs }), materials);
    expect(res.targets).toHaveLength(2);
    expect(res.targets[0]?.effectiveMaterialId).toBe(examMat.materialId);
    expect(res.targets[0]?.originalQuestionNumber).toBe('12');
    expect(res.targets[0]?.section).toBe('Phần I');
    expect(res.targets[1]?.effectiveMaterialId).toBe(slideMat.materialId);

    // Matching an alias ref selects the deduplicated canonical target index
    expect(
      findMatchingTargetIndex(res.targets, { materialId: aliasMat.materialId, pdfPage: 3 }, materials),
    ).toBe(0);
    expect(
      findMatchingTargetIndex(res.targets, { materialId: slideMat.materialId, pdfPage: 15 }, materials),
    ).toBe(1);
  });

  it('suppresses extra answerProvenance.primarySource pre-check and orders exam paper ahead of ANSWER_KEY (REG-015)', () => {
    const q = makeQuestion({
      sourceRefs: [
        { materialId: keyMat.materialId, pdfPage: 1, evidenceType: 'ANSWER_KEY' },
        { materialId: examMat.materialId, pdfPage: 4, evidenceType: 'EXAM_PAPER' },
      ],
      answerProvenance: {
        basis: 'OFFICIAL_KEY',
        primarySource: { materialId: keyMat.materialId, pdfPage: 2, evidenceType: 'ANSWER_KEY' },
        verificationNotes: 'Official key page 2.',
      },
    });

    const preCheck = resolveQuestionSources(q, materials, { includeAnswerProvenance: false });
    expect(preCheck.targets.map((t) => `${t.effectiveMaterialId}:${t.pdfPage}`)).toEqual([
      'it3190-mat-exam:4',
      'it3190-mat-key:1',
    ]);
    expect(preCheck.targets[0]?.mayContainAnswers).toBe(false);
    expect(preCheck.targets[1]?.mayContainAnswers).toBe(true);

    const postCheck = resolveQuestionSources(q, materials, { includeAnswerProvenance: true });
    expect(postCheck.targets.map((t) => `${t.effectiveMaterialId}:${t.pdfPage}`)).toContain(
      'it3190-mat-key:2',
    );
  });

  it('enforces closed-book mock exam lock before resolving any material URL', () => {
    const approvedMat = makeMaterial({
      materialId: 'it3190-mat-pub',
      publicationStatus: 'APPROVED_PUBLIC',
      piiStatus: 'CLEAN',
    });

    const lockedResult = resolveGuardedMaterialAccess({
      material: approvedMat,
      locked: true,
      envOverride: { isDev: true },
    });
    expect(lockedResult).toEqual({ allowed: false, reason: 'EXAM_LOCKED', access: null });

    const devUnlocked = resolveGuardedMaterialAccess({
      material: examMat,
      locked: false,
      envOverride: { isDev: true },
    });
    expect(devUnlocked.allowed).toBe(true);
    if (devUnlocked.allowed) {
      expect(devUnlocked.access.viewable).toBe(true);
      expect(devUnlocked.access.url).toBe('/local-materials/it3190-mat-exam');
    }

    const prodRestricted = resolveGuardedMaterialAccess({
      material: examMat,
      locked: false,
      envOverride: { isDev: false, enableLocalMaterials: false, materialsBaseUrl: '' },
    });
    expect(prodRestricted.allowed).toBe(true);
    if (prodRestricted.allowed) {
      expect(prodRestricted.access.viewable).toBe(false);
      expect(prodRestricted.access.url).toBeNull();
    }
  });

  it('validates normalized bounding boxes strictly without synthesizing boxes for page-level refs', () => {
    const res = resolveQuestionSources(makeQuestion({}), materials);
    expect(res.targets[0]?.bbox).toBeNull();

    expect(isValidNormalizedBBox({ x: 0.1, y: 0.2, w: 0.7, h: 0.25 })).toBe(true);
    expect(isValidNormalizedBBox({ x: 0.6, y: 0.2, w: 0.5, h: 0.2 })).toBe(false);
    expect(isValidNormalizedBBox({ x: -0.1, y: 0, w: 0.5, h: 0.5 })).toBe(false);
    expect(isValidNormalizedBBox({ x: 0, y: 0, w: 0, h: 0.5 })).toBe(false);
    expect(isValidNormalizedBBox(undefined)).toBe(false);
  });

  it('computes responsive split threshold, clamps widths safely, and persists ratio without auto-open state', () => {
    // 1440x900 (main ~1216) and 1280x720 (main ~1072) support desktop split
    expect(canUseSplitLayout(1216, 1440)).toBe(true);
    expect(canUseSplitLayout(1072, 1280)).toBe(true);
    // Narrow container or mobile viewport falls back to fullscreen overlay
    expect(canUseSplitLayout(780, 1024)).toBe(false);
    expect(canUseSplitLayout(900, 844)).toBe(false);
    expect(canUseSplitLayout(390, 390)).toBe(false);

    expect(getViewportSplitBucket(1440)).toBe('wide');
    expect(getViewportSplitBucket(1280)).toBe('compact');

    const compactBounds = getSplitPercentBounds(1000);
    expect(compactBounds.min).toBeGreaterThanOrEqual(38);
    expect(compactBounds.max).toBeLessThanOrEqual(62);
    expect(clampSplitLeftPercent(10, 1000)).toBe(compactBounds.min);
    expect(clampSplitLeftPercent(95, 1000)).toBe(compactBounds.max);
    expect(clampSplitLeftPercent(Number.NaN, 1000)).toBe(50);

    expect(readStoredSplitLeftPercent('wide', 1216)).toBe(SPLIT_DEFAULT_LEFT_WIDE);
    expect(readStoredSplitLeftPercent('compact', 1072)).toBe(SPLIT_DEFAULT_LEFT_COMPACT);

    writeStoredSplitLeftPercent('wide', 60.4);
    expect(readStoredSplitLeftPercent('wide', 1216)).toBe(60.4);
    expect(readStoredSplitLeftPercent('compact', 1072)).toBe(SPLIT_DEFAULT_LEFT_COMPACT);
    // Persisted payload stores only numeric width ratios — never an open/expanded flag
    const raw = JSON.parse(window.localStorage.getItem(SOURCE_VIEWER_SPLIT_STORAGE_KEY) ?? '{}');
    expect(raw).toEqual({ wide: 60.4 });
    expect('isOpen' in raw || 'open' in raw).toBe(false);

    resetStoredSplitLeftPercent('wide');
    expect(readStoredSplitLeftPercent('wide', 1216)).toBe(SPLIT_DEFAULT_LEFT_WIDE);
  });

  it('reference-counts nested body scroll locks without leaking overflow: hidden (REG-006)', () => {
    document.body.style.overflow = 'auto';
    delete document.body.dataset.esScrollLocks;
    delete document.body.dataset.esPrevOverflow;

    const releaseOuter = acquireBodyScrollLock();
    expect(document.body.style.overflow).toBe('hidden');
    expect(document.body.dataset.esScrollLocks).toBe('1');

    const releaseInner = acquireBodyScrollLock();
    expect(document.body.dataset.esScrollLocks).toBe('2');

    // Releasing twice is idempotent
    releaseInner();
    releaseInner();
    expect(document.body.style.overflow).toBe('hidden');
    expect(document.body.dataset.esScrollLocks).toBe('1');

    releaseOuter();
    expect(document.body.style.overflow).toBe('auto');
    expect(document.body.dataset.esScrollLocks).toBeUndefined();
    expect(document.body.dataset.esPrevOverflow).toBeUndefined();
  });

  it('resolves all merged pack questions cleanly with honest labels and zero raw path leaks', () => {
    const packsRoot = path.resolve(process.cwd(), 'public/packs');
    let totalChecked = 0;

    for (const subjectId of ['it3190', 'it3180', 'it3120'] as const) {
      const questions = JSON.parse(
        fs.readFileSync(path.join(packsRoot, subjectId, 'questions.json'), 'utf8'),
      ) as Question[];
      const mats = JSON.parse(
        fs.readFileSync(path.join(packsRoot, subjectId, 'materials.json'), 'utf8'),
      ) as MaterialRecord[];
      const matMap = new Map(mats.map((m) => [m.materialId, m]));

      for (const q of questions) {
        totalChecked += 1;
        const resolved = resolveQuestionSources(q, matMap, { includeAnswerProvenance: false });
        if (q.sourceType === 'ADAPTED_SOURCE' || q.sourceType === 'GENERATED_PRACTICE') {
          expect(resolved.triggerLabel).not.toBe('Xem đề gốc');
        }
        const seenKeys = new Set<string>();
        for (const t of resolved.targets) {
          expect(t.isPdf).toBe(true);
          expect(seenKeys.has(t.key)).toBe(false);
          seenKeys.add(t.key);
          expect(t.displayTitle).not.toMatch(/CNPM IT3180|ML&DM IT3190|PTTKHT IT3120|\/Users\//);
          expect(t.optionLabel).not.toMatch(/CNPM IT3180|ML&DM IT3190|PTTKHT IT3120|\/Users\//);
          expect(t.bbox).toBeNull();
        }
      }
    }

    expect(totalChecked).toBe(1607);
  });
});
