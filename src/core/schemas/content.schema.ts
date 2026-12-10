import { z } from 'zod';
import { COURSE_CODES, QUESTION_TYPES, SUBJECT_IDS } from '@shared/subjects';

/**
 * Exam Studio v1.3.0 — Canonical Content Pack Schemas (Zod v4)
 *
 * Enforces:
 * - Deterministic lowercase ASCII hyphenated stable IDs (never renumbered once issued)
 * - Configuration-driven subject scope from `@shared/subjects` (it3190, it3180, it3120, it3100)
 * - Backward-compatible schema versions (`1.0.0` existing packs untouched; `1.1.0` additive OOP types)
 * - 4-tier answer verification contract (VERIFIED / PROVISIONAL / CONFLICTING / UNVERIFIED)
 * - Full source provenance (materialId + 1-based pdfPage) & multi-semester deduplication
 * - Safe answer contract versioning (prevents stale answer grading across pack updates)
 */

export const CONTENT_SCHEMA_VERSION = '1.0.0' as const;
export const CONTENT_SCHEMA_VERSION_V11 = '1.1.0' as const;
export const CONTENT_SCHEMA_VERSIONS = [CONTENT_SCHEMA_VERSION, CONTENT_SCHEMA_VERSION_V11] as const;

export const STABLE_ID_REGEX = /^[a-z0-9][a-z0-9-]*$/;
export const ISO_DATE_REGEX = /^\d{4}-\d{2}-\d{2}$/;
export const SHA256_HEX_REGEX = /^[a-f0-9]{64}$/;
export const OPTION_LABEL_REGEX = /^[A-Z]$/;

export const StableIdSchema = z
  .string()
  .min(2, 'ID must be at least 2 characters')
  .max(120, 'ID must be at most 120 characters')
  .regex(STABLE_ID_REGEX, 'ID must contain only lowercase ASCII letters, digits, and hyphens');

export const IsoDateSchema = z
  .string()
  .regex(ISO_DATE_REGEX, 'Expected ISO date formatted as YYYY-MM-DD');

export const IsoDateTimeSchema = z.iso.datetime({ offset: true }).or(
  z.string().regex(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$/, 'Expected ISO-8601 datetime'),
);

/**
 * Configuration-driven subject registry sourced from `@shared/subjects`.
 */
export { COURSE_CODES, QUESTION_TYPES, SUBJECT_IDS };
export const SubjectIdSchema = z.enum(SUBJECT_IDS);

export const CourseCodeSchema = z.enum(COURSE_CODES);

export const QuestionTypeSchema = z.enum(QUESTION_TYPES);

export const QuestionCapabilitySchema = z.enum([
  'CODE_ANALYSIS',
  'java_code_analysis',
  'JAVA_OUTPUT_TRACE',
  'COMPILE_ERROR_CHECK',
  'UML_READING',
  'OOP_DESIGN',
]);

export const ShortAnswerNormalizationPolicySchema = z.enum([
  'EXACT',
  'TRIM_ONLY',
  'JAVA_OUTPUT',
  'JAVA_IDENTIFIER',
  'WHITESPACE_COLLAPSE',
  'CASE_INSENSITIVE',
  'NUMERIC',
  'NUMERIC_TOLERANCE',
]);

export const ShortAnswerConfigSchema = z.object({
  acceptedAnswers: z.array(z.string().min(1)).max(50),
  normalizationPolicy: ShortAnswerNormalizationPolicySchema.default('JAVA_OUTPUT'),
  /** Defaults to true for Java semantics (`String` !== `string`). */
  caseSensitive: z.boolean().default(true),
  preserveInternalWhitespace: z.boolean().default(true),
  trimLineEnds: z.boolean().default(true),
  normalizeLineEndings: z.boolean().default(true),
  numericTolerance: z.number().nonnegative().optional(),
  multiline: z.boolean().default(false),
  inputMode: z.enum(['java_output', 'java_code', 'text']).default('java_output'),
  placeholder: z.string().trim().min(1).max(200).optional(),
  gradingHintVi: z.string().trim().min(1).max(400).optional(),
});

export const QuestionSourceTypeSchema = z.enum([
  'ORIGINAL_FINAL_EXAM',
  'ORIGINAL_QUIZ',
  'ORIGINAL_OTHER_SOURCE',
  'ADAPTED_SOURCE',
  'GENERATED_PRACTICE',
]);

export const VerificationStatusSchema = z.enum([
  'VERIFIED',
  'PROVISIONAL',
  'CONFLICTING',
  'UNVERIFIED',
]);

export const AnswerBasisSchema = z.enum([
  'OFFICIAL_KEY',
  'LECTURER_SLIDE_PROOF',
  'TEXTBOOK_OR_MATH_PROOF',
  'EMBEDDED_LMS_KEY',
  'COMMUNITY_OR_STUDENT_KEY',
  'INDEPENDENT_SOLVE',
  'CONFLICTING_SOURCES',
  'NO_KEY_AVAILABLE',
]);

export const PublicationStatusSchema = z.enum([
  'APPROVED_PUBLIC',
  'APPROVED_OPEN_LICENSE',
  'PENDING_OWNER_REVIEW',
  'HOLD_PRIVACY',
  'REDACTION_REQUIRED',
  'DUPLICATE_ALIAS',
  'LOCAL_ONLY',
]);

export const EvidenceTypeSchema = z.enum([
  'EXAM_PAPER',
  'ANSWER_KEY',
  'SLIDE',
  'QUIZ',
  'SUMMARY',
  'DIAGRAM',
  'COMPUTATION',
]);

export const DifficultySchema = z.enum([
  'FOUNDATION',
  'STANDARD',
  'ADVANCED',
  'UNCLASSIFIED',
]);

export const MaterialClassificationSchema = z.enum([
  'ORIGINAL_FINAL_EXAM',
  'SAMPLE_EXAM',
  'LMS_QUIZ',
  'QUIZ_ANSWER_KEY',
  'ANSWER_KEY',
  'SLIDE',
  'TEXTBOOK_OR_CHAPTER',
  'SUMMARY_NOTES',
  'EXERCISE_OR_LAB',
  'MIDTERM_EXAM',
  'SYLLABUS_OR_ADMIN',
  'LOCAL_USER_PDF',
]);

export const TextLayerStatusSchema = z.enum([
  'FULL_TEXT',
  'PARTIAL_TEXT',
  'SCANNED_IMAGE_ONLY',
  'NON_PDF',
]);

export const MaterialHasAnswersSchema = z.enum([
  'NONE',
  'OFFICIAL',
  'EMBEDDED_IN_QUIZ',
  'COMMUNITY_OR_STUDENT',
  'UNKNOWN',
]);

export const PiiStatusSchema = z.enum([
  'CLEAN',
  'REDACTED_VERIFIED',
  'NEEDS_MANUAL_REVIEW',
  'REDACTION_REQUIRED',
]);

export const NormalizedBBoxSchema = z
  .object({
    x: z.number().min(0).max(1),
    y: z.number().min(0).max(1),
    w: z.number().gt(0).max(1),
    h: z.number().gt(0).max(1),
  })
  .superRefine((box, ctx) => {
    if (box.x + box.w > 1.001) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        path: ['w'],
        message: 'bbox.x + bbox.w must not exceed 1',
      });
    }
    if (box.y + box.h > 1.001) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        path: ['h'],
        message: 'bbox.y + bbox.h must not exceed 1',
      });
    }
  });

export const SourceReferenceSchema = z.object({
  materialId: StableIdSchema,
  pdfPage: z.number().int().min(1).optional(),
  printedPage: z.string().trim().min(1).max(40).optional(),
  originalQuestionNumber: z.string().trim().min(1).max(40).optional(),
  section: z.string().trim().min(1).max(160).optional(),
  bbox: NormalizedBBoxSchema.optional(),
  evidenceType: EvidenceTypeSchema,
  quote: z.string().trim().min(1).max(500).optional(),
});

export const CompetingAnswerSchema = z.object({
  optionIds: z.array(StableIdSchema).min(1),
  sourceLabel: z.string().trim().min(1).max(200),
  materialId: StableIdSchema.optional(),
  pdfPage: z.number().int().min(1).optional(),
  rationale: z.string().trim().min(1).max(1500),
});

export const AnswerProvenanceSchema = z.object({
  basis: AnswerBasisSchema,
  primarySource: SourceReferenceSchema.optional(),
  verifiedBy: z.string().trim().min(1).max(120).optional(),
  verifiedAt: IsoDateTimeSchema.or(IsoDateSchema).optional(),
  verificationNotes: z.string().trim().min(1).max(2000),
  scriptVerified: z.boolean().optional(),
  competingAnswers: z.array(CompetingAnswerSchema).optional(),
});

export const FigureKindSchema = z.enum([
  'ORIGINAL_CROP',
  'UML_DIAGRAM',
  'CHART',
  'TABLE_IMAGE',
  'ILLUSTRATION',
]);

export const FigureRefSchema = z.object({
  id: StableIdSchema,
  src: z.string().trim().min(1),
  alt: z.string().trim().min(1).max(500),
  caption: z.string().trim().min(1).max(600).optional(),
  kind: FigureKindSchema,
  isDerivative: z.boolean(),
  sourceRef: SourceReferenceSchema.optional(),
  hasOriginalAnswerMarkings: z.boolean().optional(),
  originalSrc: z.string().trim().min(1).optional(),
  width: z.number().int().positive().optional(),
  height: z.number().int().positive().optional(),
});

export const TableCellSchema = z.union([z.string(), z.number(), z.null()]);

export const TableDataSchema = z.object({
  title: z.string().trim().min(1).max(240).optional(),
  caption: z.string().trim().min(1).max(500).optional(),
  headers: z.array(z.string().min(1)).min(1),
  rows: z.array(z.array(TableCellSchema)),
});

export const CodeBlockSchema = z.object({
  language: z.string().trim().min(1).max(40).default('text'),
  code: z.string().min(1),
  caption: z.string().trim().min(1).max(300).optional(),
  filename: z.string().trim().min(1).max(120).optional(),
  highlightLines: z.array(z.number().int().min(1)).optional(),
  showLineNumbers: z.boolean().optional(),
});

export const WrittenRubricItemSchema = z.object({
  id: StableIdSchema,
  criterion: z.string().trim().min(1).max(400),
  detail: z.string().trim().min(1).max(800).optional(),
  pointsWeight: z.number().positive().max(100).optional(),
  required: z.boolean().default(true),
});

export const WrittenAnswerConfigSchema = z.object({
  responseFormat: z.enum(['java_code', 'explanation', 'uml_text', 'mixed']).default('java_code'),
  starterCode: z.string().optional(),
  modelSolution: z.string().trim().min(1),
  modelCodeBlock: CodeBlockSchema.optional(),
  rubric: z.array(WrittenRubricItemSchema).min(1).max(20),
  commonErrors: z.array(z.string().trim().min(1)).optional(),
  suggestedMinutes: z.number().int().min(1).max(60).optional(),
  placeholder: z.string().trim().min(1).max(200).optional(),
});

export const QuestionOptionSchema = z.object({
  id: StableIdSchema,
  label: z.string().regex(OPTION_LABEL_REGEX, 'Option label must be a single uppercase letter A-Z'),
  text: z.string().trim().min(1),
  figureId: StableIdSchema.optional(),
});

export const QuestionExplanationSchema = z.object({
  summary: z.string().trim().min(1),
  correctReasoning: z.string().trim().min(1),
  calculationSteps: z.array(z.string().trim().min(1)).optional(),
  commonPitfalls: z.array(z.string().trim().min(1)).optional(),
  keyTakeaway: z.string().trim().min(1).optional(),
});

export const QuestionHintSchema = z.object({
  level: z.union([z.literal(1), z.literal(2), z.literal(3)]),
  title: z.string().trim().min(1).max(160),
  content: z.string().trim().min(1),
});

export const OriginalExamRefSchema = z.object({
  examId: StableIdSchema,
  questionNumber: z.string().trim().min(1).max(40),
  section: z.string().trim().min(1).max(120).optional(),
});

export const QuestionSchema = z
  .object({
    id: StableIdSchema,
    subjectId: SubjectIdSchema,
    chapterId: StableIdSchema,
    topicId: StableIdSchema,
    questionType: QuestionTypeSchema,
    stem: z.string().trim().min(1),
    sharedContextId: StableIdSchema.optional(),
    options: z.array(QuestionOptionSchema),
    correctOptionIds: z.array(StableIdSchema),
    shortAnswerConfig: ShortAnswerConfigSchema.optional(),
    writtenConfig: WrittenAnswerConfigSchema.optional(),
    capabilities: z.array(QuestionCapabilitySchema).optional(),
    disableOptionShuffle: z.boolean().optional(),
    verificationStatus: VerificationStatusSchema,
    answerProvenance: AnswerProvenanceSchema,
    explanation: QuestionExplanationSchema,
    optionExplanations: z.record(z.string(), z.string()),
    hints: z.array(QuestionHintSchema).max(3),
    difficulty: DifficultySchema,
    sourceType: QuestionSourceTypeSchema,
    sourceRefs: z.array(SourceReferenceSchema),
    relatedLessonIds: z.array(StableIdSchema),
    figureRefs: z.array(FigureRefSchema),
    tableData: TableDataSchema.optional(),
    codeBlock: CodeBlockSchema.optional(),
    codeBlocks: z.array(CodeBlockSchema).optional(),
    originalExamRefs: z.array(OriginalExamRefSchema),
    tags: z.array(z.string().trim().min(1).max(60)),
    contentVersion: z.string().trim().min(1).max(40),
    answerContractVersion: z.number().int().min(1),
  })
  .superRefine((q, ctx) => {
    const isChoiceQuestion =
      q.questionType === 'single_choice' ||
      q.questionType === 'multiple_choice' ||
      q.questionType === 'true_false';

    const optionIds = new Set<string>();
    const optionLabels = new Set<string>();

    q.options.forEach((opt, idx) => {
      if (optionIds.has(opt.id)) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          path: ['options', idx, 'id'],
          message: `Duplicate option id "${opt.id}"`,
        });
      }
      optionIds.add(opt.id);

      if (optionLabels.has(opt.label)) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          path: ['options', idx, 'label'],
          message: `Duplicate option label "${opt.label}"`,
        });
      }
      optionLabels.add(opt.label);
    });

    if (isChoiceQuestion && q.options.length < 2) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        path: ['options'],
        message: 'Choice question must have at least 2 options',
      });
    }

    if (q.questionType === 'true_false' && q.options.length !== 2) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        path: ['options'],
        message: 'true_false questions must have exactly 2 options',
      });
    }

    if (!isChoiceQuestion && q.correctOptionIds.length > 0) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        path: ['correctOptionIds'],
        message: `${q.questionType} questions must leave correctOptionIds empty`,
      });
    }

    if (q.questionType === 'short_answer' && !q.shortAnswerConfig) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        path: ['shortAnswerConfig'],
        message: 'short_answer questions must provide shortAnswerConfig',
      });
    }

    if (q.questionType === 'written_code' && !q.writtenConfig) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        path: ['writtenConfig'],
        message: 'written_code questions must provide writtenConfig with rubric and modelSolution',
      });
    }

    const seenCorrect = new Set<string>();
    q.correctOptionIds.forEach((cid, idx) => {
      if (!optionIds.has(cid)) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          path: ['correctOptionIds', idx],
          message: `correctOptionId "${cid}" does not exist in options`,
        });
      }
      if (seenCorrect.has(cid)) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          path: ['correctOptionIds', idx],
          message: `Duplicate correctOptionId "${cid}"`,
        });
      }
      seenCorrect.add(cid);
    });

    if (q.verificationStatus === 'VERIFIED') {
      if (isChoiceQuestion) {
        if (q.correctOptionIds.length < 1) {
          ctx.addIssue({
            code: z.ZodIssueCode.custom,
            path: ['correctOptionIds'],
            message: 'VERIFIED questions must specify at least 1 correctOptionId',
          });
        }
        if (
          (q.questionType === 'single_choice' || q.questionType === 'true_false') &&
          q.correctOptionIds.length !== 1
        ) {
          ctx.addIssue({
            code: z.ZodIssueCode.custom,
            path: ['correctOptionIds'],
            message: `VERIFIED ${q.questionType} questions must have exactly 1 correctOptionId`,
          });
        }
      } else if (q.questionType === 'short_answer') {
        if (!q.shortAnswerConfig || q.shortAnswerConfig.acceptedAnswers.length < 1) {
          ctx.addIssue({
            code: z.ZodIssueCode.custom,
            path: ['shortAnswerConfig', 'acceptedAnswers'],
            message: 'VERIFIED short_answer questions must specify at least 1 acceptedAnswer',
          });
        }
      }
      if (
        q.answerProvenance.basis === 'NO_KEY_AVAILABLE' ||
        q.answerProvenance.basis === 'CONFLICTING_SOURCES'
      ) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          path: ['answerProvenance', 'basis'],
          message: `VERIFIED question cannot use basis "${q.answerProvenance.basis}"`,
        });
      }
    }

    if (q.verificationStatus === 'PROVISIONAL') {
      if (isChoiceQuestion) {
        if (q.correctOptionIds.length < 1) {
          ctx.addIssue({
            code: z.ZodIssueCode.custom,
            path: ['correctOptionIds'],
            message: 'PROVISIONAL questions must specify at least 1 indicative correctOptionId',
          });
        }
        if (
          (q.questionType === 'single_choice' || q.questionType === 'true_false') &&
          q.correctOptionIds.length !== 1
        ) {
          ctx.addIssue({
            code: z.ZodIssueCode.custom,
            path: ['correctOptionIds'],
            message: `PROVISIONAL ${q.questionType} questions must have exactly 1 correctOptionId`,
          });
        }
      } else if (q.questionType === 'short_answer') {
        if (!q.shortAnswerConfig || q.shortAnswerConfig.acceptedAnswers.length < 1) {
          ctx.addIssue({
            code: z.ZodIssueCode.custom,
            path: ['shortAnswerConfig', 'acceptedAnswers'],
            message: 'PROVISIONAL short_answer questions must specify at least 1 indicative acceptedAnswer',
          });
        }
      }
    }

    if (q.verificationStatus === 'CONFLICTING') {
      const competing = q.answerProvenance.competingAnswers ?? [];
      if (competing.length < 2) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          path: ['answerProvenance', 'competingAnswers'],
          message: 'CONFLICTING questions must include at least 2 competingAnswers',
        });
      }
      if (isChoiceQuestion) {
        competing.forEach((ca, cIdx) => {
          ca.optionIds.forEach((oid, oIdx) => {
            if (!optionIds.has(oid)) {
              ctx.addIssue({
                code: z.ZodIssueCode.custom,
                path: ['answerProvenance', 'competingAnswers', cIdx, 'optionIds', oIdx],
                message: `competingAnswers optionId "${oid}" does not exist in options`,
              });
            }
          });
        });
      }
    }

    if (q.sourceType !== 'GENERATED_PRACTICE' && q.sourceRefs.length < 1) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        path: ['sourceRefs'],
        message: `Non-generated question (${q.sourceType}) must provide at least 1 sourceRef`,
      });
    }

    for (const key of Object.keys(q.optionExplanations)) {
      if (!optionIds.has(key)) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          path: ['optionExplanations', key],
          message: `optionExplanations key "${key}" does not exist in options`,
        });
      }
    }

    let prevLevel = 0;
    q.hints.forEach((hint, idx) => {
      if (hint.level <= prevLevel) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          path: ['hints', idx, 'level'],
          message: 'hints must be strictly ordered ascending by level (1 -> 2 -> 3) without duplicates',
        });
      }
      prevLevel = hint.level;
    });

    if (!q.sharedContextId) {
      const figIds = new Set(q.figureRefs.map((f) => f.id));
      q.options.forEach((opt, idx) => {
        if (opt.figureId && !figIds.has(opt.figureId)) {
          ctx.addIssue({
            code: z.ZodIssueCode.custom,
            path: ['options', idx, 'figureId'],
            message: `Option figureId "${opt.figureId}" not found in question.figureRefs`,
          });
        }
      });
    }
  });

export const SharedContextSchema = z.object({
  id: StableIdSchema,
  subjectId: SubjectIdSchema,
  title: z.string().trim().min(1).max(240),
  body: z.string().trim().min(1),
  tableData: TableDataSchema.optional(),
  codeBlock: CodeBlockSchema.optional(),
  codeBlocks: z.array(CodeBlockSchema).optional(),
  figureRefs: z.array(FigureRefSchema),
  sourceRefs: z.array(SourceReferenceSchema).min(1),
});

export const ExamPrioritySchema = z.enum(['CORE', 'IMPORTANT', 'SUPPORTING']);

export const TopicSchema = z.object({
  id: StableIdSchema,
  subjectId: SubjectIdSchema,
  chapterId: StableIdSchema,
  order: z.number().int().min(1),
  title: z.string().trim().min(1).max(200),
  summary: z.string().trim().min(1).max(600),
  examPriority: ExamPrioritySchema,
  keywords: z.array(z.string().trim().min(1).max(80)),
  lessonIds: z.array(StableIdSchema),
  sourceRefs: z.array(SourceReferenceSchema),
});

export const ChapterSchema = z.object({
  id: StableIdSchema,
  subjectId: SubjectIdSchema,
  order: z.number().int().min(1),
  code: z.string().trim().min(1).max(20).optional(),
  title: z.string().trim().min(1).max(200),
  summary: z.string().trim().min(1).max(800),
  examWeightPercent: z.number().min(0).max(100).optional(),
  estimatedMinutes: z.number().int().positive().optional(),
  topics: z.array(TopicSchema).min(1),
  sourceRefs: z.array(SourceReferenceSchema),
});

export const LessonDefinitionSchema = z.object({
  term: z.string().trim().min(1).max(160),
  definition: z.string().trim().min(1),
  symbol: z.string().trim().min(1).max(80).optional(),
  note: z.string().trim().min(1).max(400).optional(),
});

export const LessonFormulaVariableSchema = z.object({
  symbol: z.string().trim().min(1).max(80),
  meaning: z.string().trim().min(1).max(300),
  unit: z.string().trim().min(1).max(60).optional(),
});

export const LessonFormulaSchema = z.object({
  name: z.string().trim().min(1).max(200),
  latex: z.string().trim().min(1),
  variables: z.array(LessonFormulaVariableSchema),
  conditions: z.string().trim().min(1).max(500).optional(),
  note: z.string().trim().min(1).max(500).optional(),
});

export const LessonExampleSchema = z.object({
  title: z.string().trim().min(1).max(200),
  context: z.string().trim().min(1),
  analysis: z.string().trim().min(1),
  takeaway: z.string().trim().min(1).max(400).optional(),
  codeBlock: CodeBlockSchema.optional(),
  codeBlocks: z.array(CodeBlockSchema).optional(),
});

export const LessonWorkedCalculationSchema = z.object({
  title: z.string().trim().min(1).max(200),
  problem: z.string().trim().min(1),
  steps: z.array(z.string().trim().min(1)).min(1),
  result: z.string().trim().min(1),
  note: z.string().trim().min(1).max(500).optional(),
});

export const LessonComparisonTableSchema = z.object({
  title: z.string().trim().min(1).max(200),
  headers: z.array(z.string().min(1)).min(2),
  rows: z.array(z.array(z.string())).min(1),
  note: z.string().trim().min(1).max(500).optional(),
});

export const LessonPracticeFilterSchema = z.object({
  chapterId: StableIdSchema.optional(),
  topicId: StableIdSchema.optional(),
  tags: z.array(z.string().trim().min(1)).optional(),
});

export const LessonSchema = z.object({
  id: StableIdSchema,
  subjectId: SubjectIdSchema,
  chapterId: StableIdSchema,
  topicId: StableIdSchema,
  order: z.number().int().min(1),
  title: z.string().trim().min(1).max(240),
  summary: z.string().trim().min(1).max(800),
  examPriority: ExamPrioritySchema.optional(),
  objectives: z.array(z.string().trim().min(1)).min(1),
  foundations: z.array(z.string().trim().min(1)),
  definitions: z.array(LessonDefinitionSchema),
  keyPoints: z.array(z.string().trim().min(1)).min(1),
  formulas: z.array(LessonFormulaSchema),
  examples: z.array(LessonExampleSchema),
  workedCalculations: z.array(LessonWorkedCalculationSchema),
  comparisonTables: z.array(LessonComparisonTableSchema),
  diagrams: z.array(FigureRefSchema),
  commonMistakes: z.array(z.string().trim().min(1)),
  mcqTraps: z.array(z.string().trim().min(1)),
  selfCheckQuestionIds: z.array(StableIdSchema),
  sourceRefs: z.array(SourceReferenceSchema).min(1),
  practiceTopicFilter: LessonPracticeFilterSchema,
  estimatedMinutes: z.number().int().min(1).max(240),
  contentVersion: z.string().trim().min(1).max(40).default('1.0.0'),
});

export const ExamCompletenessSchema = z.enum(['COMPLETE', 'PARTIAL', 'EXCERPT']);

export const ExamAnswerKeyStatusSchema = z.enum([
  'COMPLETE_OFFICIAL',
  'PARTIAL_KEY',
  'COMMUNITY_KEY',
  'NO_KEY',
  'MIXED',
]);

export const OriginalExamSourceTypeSchema = z.enum([
  'ORIGINAL_FINAL_EXAM',
  'SAMPLE_EXAM',
  'ORIGINAL_QUIZ',
]);

export const OriginalExamSchema = z
  .object({
    id: StableIdSchema,
    subjectId: SubjectIdSchema,
    title: z.string().trim().min(1).max(240),
    semester: z.string().trim().min(1).max(40),
    academicYear: z.string().trim().min(1).max(40).optional(),
    examCode: z.string().trim().min(1).max(60).optional(),
    completeness: ExamCompletenessSchema,
    expectedQuestionCount: z.number().int().min(1).optional(),
    actualQuestionCount: z.number().int().min(0),
    answerKeyStatus: ExamAnswerKeyStatusSchema,
    durationMinutes: z.number().int().min(5).max(240).optional(),
    durationIsEstimated: z.boolean().optional(),
    gradingNote: z.string().trim().min(1).max(1000),
    sourceMaterialId: StableIdSchema,
    pdfPageStart: z.number().int().min(1).optional(),
    pdfPageEnd: z.number().int().min(1).optional(),
    questionOrder: z.array(StableIdSchema),
    missingQuestionNotes: z.array(z.string().trim().min(1)).optional(),
    sourceType: OriginalExamSourceTypeSchema,
  })
  .superRefine((exam, ctx) => {
    if (exam.actualQuestionCount !== exam.questionOrder.length) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        path: ['actualQuestionCount'],
        message: `actualQuestionCount (${exam.actualQuestionCount}) must equal questionOrder.length (${exam.questionOrder.length})`,
      });
    }
    const seen = new Set<string>();
    exam.questionOrder.forEach((qid, idx) => {
      if (seen.has(qid)) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          path: ['questionOrder', idx],
          message: `Duplicate question id "${qid}" in questionOrder`,
        });
      }
      seen.add(qid);
    });
    if (
      exam.pdfPageStart !== undefined &&
      exam.pdfPageEnd !== undefined &&
      exam.pdfPageEnd < exam.pdfPageStart
    ) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        path: ['pdfPageEnd'],
        message: 'pdfPageEnd must be greater than or equal to pdfPageStart',
      });
    }
  });

export const CheatSheetEntryKindSchema = z.enum([
  'FORMULA',
  'TERM',
  'DEFINITION',
  'COMPARISON',
  'ALGORITHM',
  'TIP',
  'PITFALL',
  'DIAGRAM',
]);

export const CheatSheetEntrySchema = z.object({
  id: StableIdSchema,
  kind: CheatSheetEntryKindSchema,
  title: z.string().trim().min(1).max(200),
  body: z.string().trim().min(1),
  latex: z.string().trim().min(1).optional(),
  tableData: TableDataSchema.optional(),
  codeBlock: CodeBlockSchema.optional(),
  figureRef: FigureRefSchema.optional(),
  sourceRef: SourceReferenceSchema.optional(),
  tags: z.array(z.string().trim().min(1).max(60)).optional(),
  highYield: z.boolean().optional(),
});

export const CheatSheetGroupSchema = z.object({
  id: StableIdSchema,
  topicId: StableIdSchema.optional(),
  title: z.string().trim().min(1).max(200),
  order: z.number().int().min(1),
  entries: z.array(CheatSheetEntrySchema).min(1),
});

export const CheatSheetSchema = z.object({
  id: StableIdSchema,
  subjectId: SubjectIdSchema,
  chapterId: StableIdSchema.optional(),
  title: z.string().trim().min(1).max(240),
  subtitle: z.string().trim().min(1).max(400).optional(),
  printColumnsDefault: z.union([z.literal(1), z.literal(2)]).default(2),
  estimatedPrintPages: z.number().int().min(1).max(20).optional(),
  groups: z.array(CheatSheetGroupSchema).min(1),
  updatedAt: IsoDateTimeSchema.or(IsoDateSchema).optional(),
});

export const FlashcardKindSchema = z.enum([
  'FORMULA',
  'CONCEPT',
  'TERM',
  'CONFUSABLE',
  'DIAGRAM',
]);

export const FlashcardSchema = z.object({
  id: StableIdSchema,
  subjectId: SubjectIdSchema,
  chapterId: StableIdSchema,
  topicId: StableIdSchema,
  kind: FlashcardKindSchema,
  front: z.string().trim().min(1),
  back: z.string().trim().min(1),
  hint: z.string().trim().min(1).max(400).optional(),
  figureRef: FigureRefSchema.optional(),
  sourceRef: SourceReferenceSchema.optional(),
  tags: z.array(z.string().trim().min(1).max(60)).optional(),
  difficulty: DifficultySchema.optional(),
});

export const MaterialRecordSchema = z.object({
  materialId: StableIdSchema,
  subjectId: SubjectIdSchema,
  displayTitle: z.string().trim().min(1).max(260),
  originalFilename: z.string().trim().min(1).max(260),
  relativePath: z.string().trim().min(1).max(500).optional(),
  extension: z.string().trim().min(1).max(20),
  mimeType: z.string().trim().min(1).max(120),
  sizeBytes: z.number().int().nonnegative(),
  sha256: z.string().regex(SHA256_HEX_REGEX, 'Expected 64-char lowercase hex SHA-256'),
  duplicateOf: StableIdSchema.nullable().optional(),
  duplicateAliases: z.array(z.string().trim().min(1)).default([]),
  nearDuplicateNote: z.string().trim().min(1).nullable().optional(),
  r2ObjectKey: z.string().trim().min(1).nullable().optional(),
  publicationStatus: PublicationStatusSchema,
  publicationNote: z.string().trim().min(1).max(800).optional(),
  piiStatus: PiiStatusSchema,
  piiNote: z.string().trim().min(1).max(500).optional(),
  pageCount: z.number().int().nonnegative().nullable(),
  textLayerStatus: TextLayerStatusSchema,
  contentClassification: MaterialClassificationSchema,
  hasAnswers: MaterialHasAnswersSchema,
  semester: z.string().trim().min(1).max(40).nullable().optional(),
  relatedCourseCode: z.string().trim().min(1).max(40).optional(),
  sourceOrigin: z.string().trim().min(1).max(260).optional(),
  contentNotes: z.string().trim().min(1).max(1000).optional(),
  licenseEvidenceNote: z.string().trim().min(1).max(600).optional(),
  chapterIds: z.array(StableIdSchema).optional(),
  linkedExamIds: z.array(StableIdSchema).optional(),
  linkedLessonIds: z.array(StableIdSchema).optional(),
});

export const SubjectPackShardsSchema = z.object({
  manifest: z.string().trim().min(1),
  chapters: z.string().trim().min(1),
  lessons: z.string().trim().min(1),
  questions: z.string().trim().min(1),
  exams: z.string().trim().min(1),
  cheatsheets: z.string().trim().min(1),
  flashcards: z.string().trim().min(1),
  materials: z.string().trim().min(1),
  contexts: z.string().trim().min(1),
});

export const SubjectVerificationCountsSchema = z.object({
  VERIFIED: z.number().int().nonnegative(),
  PROVISIONAL: z.number().int().nonnegative(),
  CONFLICTING: z.number().int().nonnegative(),
  UNVERIFIED: z.number().int().nonnegative(),
});

export const SubjectSourceTypeCountsSchema = z.object({
  ORIGINAL_FINAL_EXAM: z.number().int().nonnegative(),
  ORIGINAL_QUIZ: z.number().int().nonnegative(),
  ORIGINAL_OTHER_SOURCE: z.number().int().nonnegative(),
  ADAPTED_SOURCE: z.number().int().nonnegative(),
  GENERATED_PRACTICE: z.number().int().nonnegative(),
});

export const SubjectCountsSchema = z.object({
  chapters: z.number().int().nonnegative(),
  topics: z.number().int().nonnegative(),
  lessons: z.number().int().nonnegative(),
  questions: z.number().int().nonnegative(),
  questionsByVerification: SubjectVerificationCountsSchema,
  questionsBySourceType: SubjectSourceTypeCountsSchema,
  exams: z.number().int().nonnegative(),
  cheatsheets: z.number().int().nonnegative(),
  flashcards: z.number().int().nonnegative(),
  materials: z.number().int().nonnegative(),
  contexts: z.number().int().nonnegative(),
});

export const MockExamBlueprintSchema = z.object({
  questionCount: z.number().int().min(1).max(200),
  durationMinutes: z.number().int().min(5).max(240),
  chapterQuotas: z.record(StableIdSchema, z.number().int().nonnegative()),
});

export const MockExamProfileSchema = z.object({
  isSimulatedConfig: z.literal(true),
  labelVi: z.string().trim().min(1).max(200),
  disclaimerVi: z.string().trim().min(1).max(600),
  defaultMcqCount: z.number().int().min(1).max(200),
  mcqRange: z.object({
    min: z.number().int().min(1).max(200),
    max: z.number().int().min(1).max(200),
  }),
  defaultWrittenCount: z.number().int().min(0).max(20),
  writtenRange: z.object({
    min: z.number().int().min(0).max(20),
    max: z.number().int().min(0).max(20),
  }),
  defaultDurationMinutes: z.number().int().min(5).max(240),
  durationRange: z.object({
    min: z.number().int().min(5).max(240),
    max: z.number().int().min(5).max(240),
  }),
});

export const SubjectManifestSchema = z
  .object({
    schemaVersion: z.enum(CONTENT_SCHEMA_VERSIONS),
    subjectId: SubjectIdSchema,
    courseCode: CourseCodeSchema,
    nameVi: z.string().trim().min(1).max(200),
    nameEn: z.string().trim().min(1).max(200),
    shortName: z.string().trim().min(1).max(40),
    description: z.string().trim().min(1).max(800),
    packVersion: z.string().trim().min(1).max(40),
    updatedAt: IsoDateTimeSchema.or(IsoDateSchema),
    examDate: IsoDateSchema.nullable().default(null),
    defaultMockBlueprint: MockExamBlueprintSchema,
    mockExamProfile: MockExamProfileSchema.optional(),
    counts: SubjectCountsSchema,
    shards: SubjectPackShardsSchema,
  })
  .superRefine((m, ctx) => {
    const vSum =
      m.counts.questionsByVerification.VERIFIED +
      m.counts.questionsByVerification.PROVISIONAL +
      m.counts.questionsByVerification.CONFLICTING +
      m.counts.questionsByVerification.UNVERIFIED;
    if (vSum !== m.counts.questions) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        path: ['counts', 'questionsByVerification'],
        message: `Sum of questionsByVerification (${vSum}) must equal counts.questions (${m.counts.questions})`,
      });
    }
    const sSum =
      m.counts.questionsBySourceType.ORIGINAL_FINAL_EXAM +
      m.counts.questionsBySourceType.ORIGINAL_QUIZ +
      m.counts.questionsBySourceType.ORIGINAL_OTHER_SOURCE +
      m.counts.questionsBySourceType.ADAPTED_SOURCE +
      m.counts.questionsBySourceType.GENERATED_PRACTICE;
    if (sSum !== m.counts.questions) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        path: ['counts', 'questionsBySourceType'],
        message: `Sum of questionsBySourceType (${sSum}) must equal counts.questions (${m.counts.questions})`,
      });
    }
  });

export const SubjectPackSchema = z.object({
  manifest: SubjectManifestSchema,
  chapters: z.array(ChapterSchema),
  lessons: z.array(LessonSchema),
  questions: z.array(QuestionSchema),
  exams: z.array(OriginalExamSchema),
  cheatsheets: z.array(CheatSheetSchema),
  flashcards: z.array(FlashcardSchema),
  materials: z.array(MaterialRecordSchema),
  contexts: z.array(SharedContextSchema),
});

export interface PackIntegrityIssue {
  code: string;
  path: string;
  message: string;
}

/**
 * Validates cross-file referential integrity, subject isolation, manifest counts,
 * and strict separation of GENERATED_PRACTICE from OriginalExam.questionOrder.
 */
export function validateSubjectPackIntegrity(
  pack: z.infer<typeof SubjectPackSchema>,
): PackIntegrityIssue[] {
  const issues: PackIntegrityIssue[] = [];
  const subjectId = pack.manifest.subjectId;

  const chapterIds = new Set<string>();
  const topicIds = new Set<string>();
  const topicToChapter = new Map<string, string>();
  const lessonIds = new Set<string>();
  const questionById = new Map<string, z.infer<typeof QuestionSchema>>();
  const examIds = new Set<string>();
  const materialIds = new Set<string>();
  const contextById = new Map<string, z.infer<typeof SharedContextSchema>>();

  for (const mat of pack.materials) {
    if (mat.subjectId !== subjectId) {
      issues.push({
        code: 'SUBJECT_MISMATCH',
        path: `materials.${mat.materialId}`,
        message: `Material belongs to "${mat.subjectId}", expected "${subjectId}"`,
      });
    }
    if (materialIds.has(mat.materialId)) {
      issues.push({
        code: 'DUPLICATE_ID',
        path: `materials.${mat.materialId}`,
        message: `Duplicate materialId "${mat.materialId}"`,
      });
    }
    materialIds.add(mat.materialId);
  }

  for (const ch of pack.chapters) {
    if (ch.subjectId !== subjectId) {
      issues.push({
        code: 'SUBJECT_MISMATCH',
        path: `chapters.${ch.id}`,
        message: `Chapter belongs to "${ch.subjectId}", expected "${subjectId}"`,
      });
    }
    if (chapterIds.has(ch.id)) {
      issues.push({
        code: 'DUPLICATE_ID',
        path: `chapters.${ch.id}`,
        message: `Duplicate chapter id "${ch.id}"`,
      });
    }
    chapterIds.add(ch.id);

    for (const tp of ch.topics) {
      if (tp.subjectId !== subjectId || tp.chapterId !== ch.id) {
        issues.push({
          code: 'PARENT_MISMATCH',
          path: `chapters.${ch.id}.topics.${tp.id}`,
          message: `Topic "${tp.id}" must reference subject "${subjectId}" and chapter "${ch.id}"`,
        });
      }
      if (topicIds.has(tp.id)) {
        issues.push({
          code: 'DUPLICATE_ID',
          path: `chapters.${ch.id}.topics.${tp.id}`,
          message: `Duplicate topic id "${tp.id}"`,
        });
      }
      topicIds.add(tp.id);
      topicToChapter.set(tp.id, ch.id);
    }
  }

  for (const ctxItem of pack.contexts) {
    if (ctxItem.subjectId !== subjectId) {
      issues.push({
        code: 'SUBJECT_MISMATCH',
        path: `contexts.${ctxItem.id}`,
        message: `SharedContext belongs to "${ctxItem.subjectId}", expected "${subjectId}"`,
      });
    }
    if (contextById.has(ctxItem.id)) {
      issues.push({
        code: 'DUPLICATE_ID',
        path: `contexts.${ctxItem.id}`,
        message: `Duplicate SharedContext id "${ctxItem.id}"`,
      });
    }
    contextById.set(ctxItem.id, ctxItem);
  }

  for (const les of pack.lessons) {
    if (les.subjectId !== subjectId) {
      issues.push({
        code: 'SUBJECT_MISMATCH',
        path: `lessons.${les.id}`,
        message: `Lesson belongs to "${les.subjectId}", expected "${subjectId}"`,
      });
    }
    if (lessonIds.has(les.id)) {
      issues.push({
        code: 'DUPLICATE_ID',
        path: `lessons.${les.id}`,
        message: `Duplicate lesson id "${les.id}"`,
      });
    }
    lessonIds.add(les.id);
    if (!chapterIds.has(les.chapterId)) {
      issues.push({
        code: 'DANGLING_REF',
        path: `lessons.${les.id}.chapterId`,
        message: `Unknown chapterId "${les.chapterId}"`,
      });
    }
    if (!topicIds.has(les.topicId) || topicToChapter.get(les.topicId) !== les.chapterId) {
      issues.push({
        code: 'DANGLING_REF',
        path: `lessons.${les.id}.topicId`,
        message: `Topic "${les.topicId}" does not belong to chapter "${les.chapterId}"`,
      });
    }
    for (const ref of les.sourceRefs) {
      if (!materialIds.has(ref.materialId)) {
        issues.push({
          code: 'DANGLING_MATERIAL',
          path: `lessons.${les.id}.sourceRefs`,
          message: `Unknown materialId "${ref.materialId}"`,
        });
      }
    }
  }

  for (const ex of pack.exams) {
    if (ex.subjectId !== subjectId) {
      issues.push({
        code: 'SUBJECT_MISMATCH',
        path: `exams.${ex.id}`,
        message: `Exam belongs to "${ex.subjectId}", expected "${subjectId}"`,
      });
    }
    if (examIds.has(ex.id)) {
      issues.push({
        code: 'DUPLICATE_ID',
        path: `exams.${ex.id}`,
        message: `Duplicate exam id "${ex.id}"`,
      });
    }
    examIds.add(ex.id);
    if (!materialIds.has(ex.sourceMaterialId)) {
      issues.push({
        code: 'DANGLING_MATERIAL',
        path: `exams.${ex.id}.sourceMaterialId`,
        message: `Unknown sourceMaterialId "${ex.sourceMaterialId}"`,
      });
    }
  }

  const verCounts = { VERIFIED: 0, PROVISIONAL: 0, CONFLICTING: 0, UNVERIFIED: 0 };
  const srcCounts = {
    ORIGINAL_FINAL_EXAM: 0,
    ORIGINAL_QUIZ: 0,
    ORIGINAL_OTHER_SOURCE: 0,
    ADAPTED_SOURCE: 0,
    GENERATED_PRACTICE: 0,
  };

  for (const q of pack.questions) {
    verCounts[q.verificationStatus] += 1;
    srcCounts[q.sourceType] += 1;

    if (q.subjectId !== subjectId) {
      issues.push({
        code: 'SUBJECT_MISMATCH',
        path: `questions.${q.id}`,
        message: `Question belongs to "${q.subjectId}", expected "${subjectId}"`,
      });
    }
    if (questionById.has(q.id)) {
      issues.push({
        code: 'DUPLICATE_ID',
        path: `questions.${q.id}`,
        message: `Duplicate question id "${q.id}"`,
      });
    }
    questionById.set(q.id, q);

    if (!chapterIds.has(q.chapterId)) {
      issues.push({
        code: 'DANGLING_REF',
        path: `questions.${q.id}.chapterId`,
        message: `Unknown chapterId "${q.chapterId}"`,
      });
    }
    if (!topicIds.has(q.topicId) || topicToChapter.get(q.topicId) !== q.chapterId) {
      issues.push({
        code: 'DANGLING_REF',
        path: `questions.${q.id}.topicId`,
        message: `Topic "${q.topicId}" does not belong to chapter "${q.chapterId}"`,
      });
    }
    if (q.sharedContextId) {
      const shared = contextById.get(q.sharedContextId);
      if (!shared) {
        issues.push({
          code: 'DANGLING_REF',
          path: `questions.${q.id}.sharedContextId`,
          message: `Unknown sharedContextId "${q.sharedContextId}"`,
        });
      } else {
        const allFigIds = new Set([
          ...q.figureRefs.map((f) => f.id),
          ...shared.figureRefs.map((f) => f.id),
        ]);
        for (const opt of q.options) {
          if (opt.figureId && !allFigIds.has(opt.figureId)) {
            issues.push({
              code: 'DANGLING_REF',
              path: `questions.${q.id}.options.${opt.id}.figureId`,
              message: `Unknown option figureId "${opt.figureId}"`,
            });
          }
        }
      }
    }
    for (const lid of q.relatedLessonIds) {
      if (!lessonIds.has(lid)) {
        issues.push({
          code: 'DANGLING_REF',
          path: `questions.${q.id}.relatedLessonIds`,
          message: `Unknown lessonId "${lid}"`,
        });
      }
    }
    for (const ref of q.sourceRefs) {
      if (!materialIds.has(ref.materialId)) {
        issues.push({
          code: 'DANGLING_MATERIAL',
          path: `questions.${q.id}.sourceRefs`,
          message: `Unknown materialId "${ref.materialId}"`,
        });
      }
    }
    for (const exRef of q.originalExamRefs) {
      if (!examIds.has(exRef.examId)) {
        issues.push({
          code: 'DANGLING_REF',
          path: `questions.${q.id}.originalExamRefs`,
          message: `Unknown examId "${exRef.examId}"`,
        });
      }
    }
  }

  for (const ex of pack.exams) {
    for (const qid of ex.questionOrder) {
      const q = questionById.get(qid);
      if (!q) {
        issues.push({
          code: 'DANGLING_REF',
          path: `exams.${ex.id}.questionOrder`,
          message: `Unknown questionId "${qid}" in exam "${ex.id}"`,
        });
      } else if (q.sourceType === 'GENERATED_PRACTICE') {
        issues.push({
          code: 'GENERATED_IN_ORIGINAL_EXAM',
          path: `exams.${ex.id}.questionOrder`,
          message: `FORBIDDEN: GENERATED_PRACTICE question "${qid}" cannot appear inside OriginalExam "${ex.id}"`,
        });
      }
    }
  }

  for (const fc of pack.flashcards) {
    if (fc.subjectId !== subjectId) {
      issues.push({
        code: 'SUBJECT_MISMATCH',
        path: `flashcards.${fc.id}`,
        message: `Flashcard belongs to "${fc.subjectId}", expected "${subjectId}"`,
      });
    }
    if (!chapterIds.has(fc.chapterId) || !topicIds.has(fc.topicId)) {
      issues.push({
        code: 'DANGLING_REF',
        path: `flashcards.${fc.id}`,
        message: `Flashcard references invalid chapter "${fc.chapterId}" or topic "${fc.topicId}"`,
      });
    }
  }

  const c = pack.manifest.counts;
  const checkCount = (field: string, declared: number, actual: number) => {
    if (declared !== actual) {
      issues.push({
        code: 'COUNT_MISMATCH',
        path: `manifest.counts.${field}`,
        message: `Declared ${declared}, actual ${actual}`,
      });
    }
  };
  checkCount('chapters', c.chapters, pack.chapters.length);
  checkCount('topics', c.topics, topicIds.size);
  checkCount('lessons', c.lessons, pack.lessons.length);
  checkCount('questions', c.questions, pack.questions.length);
  checkCount('exams', c.exams, pack.exams.length);
  checkCount('cheatsheets', c.cheatsheets, pack.cheatsheets.length);
  checkCount('flashcards', c.flashcards, pack.flashcards.length);
  checkCount('materials', c.materials, pack.materials.length);
  checkCount('contexts', c.contexts, pack.contexts.length);

  for (const k of ['VERIFIED', 'PROVISIONAL', 'CONFLICTING', 'UNVERIFIED'] as const) {
    checkCount(`questionsByVerification.${k}`, c.questionsByVerification[k], verCounts[k]);
  }
  for (const k of [
    'ORIGINAL_FINAL_EXAM',
    'ORIGINAL_QUIZ',
    'ORIGINAL_OTHER_SOURCE',
    'ADAPTED_SOURCE',
    'GENERATED_PRACTICE',
  ] as const) {
    checkCount(`questionsBySourceType.${k}`, c.questionsBySourceType[k], srcCounts[k]);
  }

  return issues;
}
