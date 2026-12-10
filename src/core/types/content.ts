import type { z } from 'zod';
import {
  SUBJECT_REGISTRY,
  type SubjectCapabilities,
  type SubjectMeta,
  type SubjectMockExamProfile,
  type SubjectThemeTokens,
} from '@shared/subjects';
import type {
  AnswerBasisSchema,
  AnswerProvenanceSchema,
  ChapterSchema,
  CheatSheetEntryKindSchema,
  CheatSheetEntrySchema,
  CheatSheetGroupSchema,
  CheatSheetSchema,
  CodeBlockSchema,
  CompetingAnswerSchema,
  CourseCodeSchema,
  DifficultySchema,
  EvidenceTypeSchema,
  ExamAnswerKeyStatusSchema,
  ExamCompletenessSchema,
  ExamPrioritySchema,
  FigureKindSchema,
  FigureRefSchema,
  FlashcardKindSchema,
  FlashcardSchema,
  LessonComparisonTableSchema,
  LessonDefinitionSchema,
  LessonExampleSchema,
  LessonFormulaSchema,
  LessonFormulaVariableSchema,
  LessonPracticeFilterSchema,
  LessonSchema,
  LessonWorkedCalculationSchema,
  MaterialClassificationSchema,
  MaterialHasAnswersSchema,
  MaterialRecordSchema,
  MockExamBlueprintSchema,
  MockExamProfileSchema,
  NormalizedBBoxSchema,
  OriginalExamRefSchema,
  OriginalExamSchema,
  OriginalExamSourceTypeSchema,
  PiiStatusSchema,
  PublicationStatusSchema,
  QuestionCapabilitySchema,
  QuestionExplanationSchema,
  QuestionHintSchema,
  QuestionOptionSchema,
  QuestionSchema,
  QuestionSourceTypeSchema,
  QuestionTypeSchema,
  SharedContextSchema,
  ShortAnswerConfigSchema,
  ShortAnswerNormalizationPolicySchema,
  SourceReferenceSchema,
  SubjectCountsSchema,
  SubjectIdSchema,
  SubjectManifestSchema,
  SubjectPackSchema,
  SubjectPackShardsSchema,
  SubjectSourceTypeCountsSchema,
  SubjectVerificationCountsSchema,
  TableDataSchema,
  TextLayerStatusSchema,
  TopicSchema,
  VerificationStatusSchema,
  WrittenAnswerConfigSchema,
  WrittenRubricItemSchema,
} from '../schemas/content.schema';

export { SUBJECT_REGISTRY };
export type {
  SubjectCapabilities,
  SubjectMeta,
  SubjectMockExamProfile,
  SubjectThemeTokens,
};

export type SubjectId = z.infer<typeof SubjectIdSchema>;
export type CourseCode = z.infer<typeof CourseCodeSchema>;
export type QuestionType = z.infer<typeof QuestionTypeSchema>;
export type QuestionCapability = z.infer<typeof QuestionCapabilitySchema>;
export type ShortAnswerNormalizationPolicy = z.infer<typeof ShortAnswerNormalizationPolicySchema>;
export type ShortAnswerConfig = z.infer<typeof ShortAnswerConfigSchema>;
export type WrittenRubricItem = z.infer<typeof WrittenRubricItemSchema>;
export type WrittenAnswerConfig = z.infer<typeof WrittenAnswerConfigSchema>;
export type QuestionSourceType = z.infer<typeof QuestionSourceTypeSchema>;
export type VerificationStatus = z.infer<typeof VerificationStatusSchema>;
export type AnswerBasis = z.infer<typeof AnswerBasisSchema>;
export type PublicationStatus = z.infer<typeof PublicationStatusSchema>;
export type EvidenceType = z.infer<typeof EvidenceTypeSchema>;
export type Difficulty = z.infer<typeof DifficultySchema>;
export type MaterialClassification = z.infer<typeof MaterialClassificationSchema>;
export type TextLayerStatus = z.infer<typeof TextLayerStatusSchema>;
export type MaterialHasAnswers = z.infer<typeof MaterialHasAnswersSchema>;
export type PiiStatus = z.infer<typeof PiiStatusSchema>;
export type NormalizedBBox = z.infer<typeof NormalizedBBoxSchema>;
export type SourceReference = z.infer<typeof SourceReferenceSchema>;
export type CompetingAnswer = z.infer<typeof CompetingAnswerSchema>;
export type AnswerProvenance = z.infer<typeof AnswerProvenanceSchema>;
export type FigureKind = z.infer<typeof FigureKindSchema>;
export type FigureRef = z.infer<typeof FigureRefSchema>;
export type TableData = z.infer<typeof TableDataSchema>;
export type CodeBlock = z.infer<typeof CodeBlockSchema>;
export type QuestionOption = z.infer<typeof QuestionOptionSchema>;
export type QuestionExplanation = z.infer<typeof QuestionExplanationSchema>;
export type QuestionHint = z.infer<typeof QuestionHintSchema>;
export type OriginalExamRef = z.infer<typeof OriginalExamRefSchema>;
export type Question = z.infer<typeof QuestionSchema>;
export type SharedContext = z.infer<typeof SharedContextSchema>;
export type ExamPriority = z.infer<typeof ExamPrioritySchema>;
export type Topic = z.infer<typeof TopicSchema>;
export type Chapter = z.infer<typeof ChapterSchema>;
export type LessonDefinition = z.infer<typeof LessonDefinitionSchema>;
export type LessonFormulaVariable = z.infer<typeof LessonFormulaVariableSchema>;
export type LessonFormula = z.infer<typeof LessonFormulaSchema>;
export type LessonExample = z.infer<typeof LessonExampleSchema>;
export type LessonWorkedCalculation = z.infer<typeof LessonWorkedCalculationSchema>;
export type LessonComparisonTable = z.infer<typeof LessonComparisonTableSchema>;
export type LessonPracticeFilter = z.infer<typeof LessonPracticeFilterSchema>;
export type Lesson = z.infer<typeof LessonSchema>;
export type ExamCompleteness = z.infer<typeof ExamCompletenessSchema>;
export type ExamAnswerKeyStatus = z.infer<typeof ExamAnswerKeyStatusSchema>;
export type OriginalExamSourceType = z.infer<typeof OriginalExamSourceTypeSchema>;
export type OriginalExam = z.infer<typeof OriginalExamSchema>;
export type CheatSheetEntryKind = z.infer<typeof CheatSheetEntryKindSchema>;
export type CheatSheetEntry = z.infer<typeof CheatSheetEntrySchema>;
export type CheatSheetGroup = z.infer<typeof CheatSheetGroupSchema>;
export type CheatSheet = z.infer<typeof CheatSheetSchema>;
export type FlashcardKind = z.infer<typeof FlashcardKindSchema>;
export type Flashcard = z.infer<typeof FlashcardSchema>;
export type MaterialRecord = z.infer<typeof MaterialRecordSchema>;
export type SubjectPackShards = z.infer<typeof SubjectPackShardsSchema>;
export type SubjectVerificationCounts = z.infer<typeof SubjectVerificationCountsSchema>;
export type SubjectSourceTypeCounts = z.infer<typeof SubjectSourceTypeCountsSchema>;
export type SubjectCounts = z.infer<typeof SubjectCountsSchema>;
export type MockExamBlueprint = z.infer<typeof MockExamBlueprintSchema>;
export type MockExamProfile = z.infer<typeof MockExamProfileSchema>;
export type SubjectManifest = z.infer<typeof SubjectManifestSchema>;
export type SubjectPack = z.infer<typeof SubjectPackSchema>;

export type VerificationDisplayMeta = {
  status: VerificationStatus;
  labelVi: string;
  shortLabelVi: string;
  autoGradableOfficial: boolean;
  autoGradableIndicative: boolean;
  descriptionVi: string;
};

export const VERIFICATION_META: Record<VerificationStatus, VerificationDisplayMeta> = {
  VERIFIED: {
    status: 'VERIFIED',
    labelVi: 'Đã xác minh',
    shortLabelVi: 'Xác minh',
    autoGradableOfficial: true,
    autoGradableIndicative: true,
    descriptionVi:
      'Có đáp án chính thức hoặc chứng minh rõ từ slide/giáo trình/tính toán gốc, đã qua kiểm tra độc lập.',
  },
  PROVISIONAL: {
    status: 'PROVISIONAL',
    labelVi: 'Đáp án tham khảo',
    shortLabelVi: 'Tham khảo',
    autoGradableOfficial: false,
    autoGradableIndicative: true,
    descriptionVi:
      'Dựa trên nguồn cộng đồng/sinh viên hoặc giải độc lập nhưng chưa có key chính thức; tách khỏi điểm xác minh.',
  },
  CONFLICTING: {
    status: 'CONFLICTING',
    labelVi: 'Đáp án còn mâu thuẫn',
    shortLabelVi: 'Mâu thuẫn',
    autoGradableOfficial: false,
    autoGradableIndicative: false,
    descriptionVi:
      'Nhiều nguồn đáp án bất đồng hoặc trái slide gốc. Không chấm điểm trừ tự động; hiển thị đối chiếu các nguồn.',
  },
  UNVERIFIED: {
    status: 'UNVERIFIED',
    labelVi: 'Chưa đủ dữ kiện',
    shortLabelVi: 'Thiếu dữ kiện',
    autoGradableOfficial: false,
    autoGradableIndicative: false,
    descriptionVi:
      'Chưa có đáp án đáng tin cậy hoặc ảnh gốc mờ/thiếu dữ kiện. Không chấm điểm trừ tự động.',
  },
};

/**
 * Runtime binary PDF record stored strictly inside browser IndexedDB (`customPdfs`).
 * Never transmitted over the network or embedded inside JSON backup exports.
 */
export interface CustomPdfRecord {
  pdfId: string;
  subjectId: SubjectId;
  fileName: string;
  mimeType: string;
  sizeBytes: number;
  sha256?: string;
  pageCount?: number | null;
  blob: Blob;
  localOnly: true;
  importedAt: number;
  updatedAt: number;
}
