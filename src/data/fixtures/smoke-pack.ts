/**
 * TEST FIXTURE ONLY — DO NOT IMPORT INTO PRODUCTION APPLICATION BUNDLES.
 *
 * Compact typed SubjectPack fixture (`it3190`) covering every contract branch:
 * - Question types: single_choice, multiple_choice, true_false
 * - Verification statuses: VERIFIED (with KaTeX), PROVISIONAL, CONFLICTING (2 competingAnswers), UNVERIFIED
 * - Entities: 1 chapter + 1 topic, 1 lesson (full §04.4 fields), 1 original exam (zero GENERATED_PRACTICE),
 *   1 cheat sheet, 1 flashcard, 1 material record, 1 shared context
 */

import type { SubjectPack } from '../../core/types';

export const SMOKE_PACK_IT3190: SubjectPack = {
  manifest: {
    schemaVersion: '1.0.0',
    subjectId: 'it3190',
    courseCode: 'IT3190',
    nameVi: 'Nhập môn Học máy & Khai phá dữ liệu',
    nameEn: 'Machine Learning & Data Mining',
    shortName: 'ML & DM',
    description: 'Fixture kiểm thử đơn vị (smoke-pack) cho bộ schema nội dung Exam Studio v1.0.0.',
    packVersion: '1.0.0-smoke',
    updatedAt: '2026-12-08T00:00:00Z',
    examDate: null,
    defaultMockBlueprint: {
      questionCount: 4,
      durationMinutes: 15,
      chapterQuotas: {
        'it3190-ch-01': 4,
      },
    },
    counts: {
      chapters: 1,
      topics: 1,
      lessons: 1,
      questions: 4,
      questionsByVerification: {
        VERIFIED: 1,
        PROVISIONAL: 1,
        CONFLICTING: 1,
        UNVERIFIED: 1,
      },
      questionsBySourceType: {
        ORIGINAL_FINAL_EXAM: 3,
        ORIGINAL_QUIZ: 1,
        ORIGINAL_OTHER_SOURCE: 0,
        ADAPTED_SOURCE: 0,
        GENERATED_PRACTICE: 0,
      },
      exams: 1,
      cheatsheets: 1,
      flashcards: 1,
      materials: 1,
      contexts: 1,
    },
    shards: {
      manifest: '/packs/it3190/manifest.json',
      chapters: '/packs/it3190/chapters.json',
      lessons: '/packs/it3190/lessons.json',
      questions: '/packs/it3190/questions.json',
      exams: '/packs/it3190/exams.json',
      cheatsheets: '/packs/it3190/cheatsheets.json',
      flashcards: '/packs/it3190/flashcards.json',
      materials: '/packs/it3190/materials.json',
      contexts: '/packs/it3190/contexts.json',
    },
  },
  materials: [
    {
      materialId: 'it3190-mat-001',
      subjectId: 'it3190',
      displayTitle: 'IT3190 — Đề mẫu smoke kiểm thử (Fixture)',
      originalFilename: 'smoke-sample-it3190.pdf',
      extension: 'pdf',
      mimeType: 'application/pdf',
      sizeBytes: 128000,
      sha256: '46da039a459e604b8890f85a68812fb072f4508b69d448d38ab62638292677f7',
      duplicateOf: null,
      duplicateAliases: [],
      nearDuplicateNote: null,
      r2ObjectKey: null,
      publicationStatus: 'PENDING_OWNER_REVIEW',
      piiStatus: 'CLEAN',
      pageCount: 12,
      textLayerStatus: 'FULL_TEXT',
      contentClassification: 'ORIGINAL_FINAL_EXAM',
      hasAnswers: 'COMMUNITY_OR_STUDENT',
      semester: '20241',
      relatedCourseCode: 'IT3190',
      sourceOrigin: 'Unit test smoke fixture',
    },
  ],
  chapters: [
    {
      id: 'it3190-ch-01',
      subjectId: 'it3190',
      order: 1,
      code: 'CH1',
      title: 'Cây quyết định & Tổng quát hóa mô hình',
      summary: 'Entropy, Information Gain, overfitting và đánh giá mô hình học có giám sát.',
      examWeightPercent: 25,
      estimatedMinutes: 45,
      topics: [
        {
          id: 'it3190-tp-decision-tree',
          subjectId: 'it3190',
          chapterId: 'it3190-ch-01',
          order: 1,
          title: 'Entropy, Gini & Chống quá khớp',
          summary: 'Tính độ hỗn loạn Entropy/Gini và chọn thuộc tính phân chia tốt nhất.',
          examPriority: 'CORE',
          keywords: ['entropy', 'information gain', 'gini', 'overfitting'],
          lessonIds: ['it3190-les-01-decision-tree'],
          sourceRefs: [
            {
              materialId: 'it3190-mat-001',
              pdfPage: 1,
              evidenceType: 'SLIDE',
            },
          ],
        },
      ],
      sourceRefs: [
        {
          materialId: 'it3190-mat-001',
          pdfPage: 1,
          evidenceType: 'SLIDE',
        },
      ],
    },
  ],
  contexts: [
    {
      id: 'it3190-ctx-binary-split',
      subjectId: 'it3190',
      title: 'Ngữ cảnh mẫu: Tập phân lớp nhị phân cân bằng',
      body: 'Xét tập huấn luyện $S$ gồm $10$ mẫu với $5$ mẫu dương ($+$) và $5$ mẫu âm ($-$).',
      tableData: {
        caption: 'Phân bố nhãn tập $S$',
        headers: ['Lớp', 'Số mẫu', 'Tỷ lệ $p_i$'],
        rows: [
          ['Dương (+)', 5, 0.5],
          ['Âm (-)', 5, 0.5],
        ],
      },
      figureRefs: [],
      sourceRefs: [
        {
          materialId: 'it3190-mat-001',
          pdfPage: 2,
          evidenceType: 'EXAM_PAPER',
        },
      ],
    },
  ],
  lessons: [
    {
      id: 'it3190-les-01-decision-tree',
      subjectId: 'it3190',
      chapterId: 'it3190-ch-01',
      topicId: 'it3190-tp-decision-tree',
      order: 1,
      title: 'Cây quyết định: Entropy, Information Gain & Overfitting',
      summary: 'Tổng hợp công thức đo độ bất thuần khiết và kỹ thuật cắt tỉa cây quyết định.',
      examPriority: 'CORE',
      objectives: [
        'Tính chính xác Shannon Entropy $H(S)$ và Information Gain $IG(S, A)$.',
        'Phân biệt Entropy với Gini impurity khi chọn thuộc tính phân nhánh.',
      ],
      foundations: [
        'Thuật toán ID3 chọn thuộc tính làm giảm Entropy nhiều nhất tại mỗi nút.',
      ],
      definitions: [
        {
          term: 'Shannon Entropy',
          symbol: 'H(S)',
          definition: 'Thước đo mức độ hỗn loạn nhãn của tập dữ liệu $S$ tính bằng bit.',
        },
      ],
      keyPoints: [
        'Với bài toán nhị phân, $H(S) \\in [0, 1]$ đạt $0$ khi thuần nhất và $1$ khi tỷ lệ $50/50$.',
        'Cây quá sâu dễ overfitting (lỗi train rất nhỏ, lỗi validation tăng).',
      ],
      formulas: [
        {
          name: 'Shannon Entropy',
          latex: 'H(S) = -\\sum_{i=1}^{c} p_i \\log_2 p_i',
          variables: [
            { symbol: 'c', meaning: 'Số lớp nhãn phân biệt' },
            { symbol: 'p_i', meaning: 'Tỷ lệ mẫu thuộc lớp $i$ trong tập $S$' },
          ],
          conditions: 'Quy ước $0 \\log_2 0 = 0$.',
        },
      ],
      examples: [
        {
          title: 'Tập thuần nhất so với tập cân bằng',
          context: 'So sánh $S_1 = (10+, 0-)$ và $S_2 = (5+, 5-)$.',
          analysis: '$H(S_1) = 0$ bit vì không còn bất định; $H(S_2) = 1$ bit vì bất định cực đại.',
          takeaway: 'Cây dừng phân nhánh khi $H(S) = 0$.',
        },
      ],
      workedCalculations: [
        {
          title: 'Tính Entropy cho $S = (5+, 5-)$',
          problem: 'Cho $p_+ = 0.5, p_- = 0.5$. Tính $H(S)$.',
          steps: [
            'Tính $\\log_2(0.5) = -1$.',
            'Thay vào công thức: $H(S) = -(0.5 \\cdot (-1) + 0.5 \\cdot (-1))$.',
          ],
          result: '$H(S) = 1$ bit',
        },
      ],
      comparisonTables: [
        {
          title: 'So sánh Entropy và Gini impurity (nhị phân)',
          headers: ['Chỉ số', 'Công thức', 'Cực đại khi $p=0.5$'],
          rows: [
            ['Entropy', '$-\\sum p_i \\log_2 p_i$', '$1.0$'],
            ['Gini', '$1 - \\sum p_i^2$', '$0.5$'],
          ],
        },
      ],
      diagrams: [],
      commonMistakes: [
        'Dùng $\\ln$ hoặc $\\log_{10}$ thay vì $\\log_2$ khi đề yêu cầu đơn vị bit.',
      ],
      mcqTraps: [
        'Nhầm giá trị cực đại của Gini ($0.5$) với Entropy ($1.0$).',
      ],
      selfCheckQuestionIds: ['it3190-q-smoke-001'],
      sourceRefs: [
        {
          materialId: 'it3190-mat-001',
          pdfPage: 1,
          evidenceType: 'SLIDE',
        },
      ],
      practiceTopicFilter: {
        chapterId: 'it3190-ch-01',
        topicId: 'it3190-tp-decision-tree',
      },
      estimatedMinutes: 20,
      contentVersion: '1.0.0',
    },
  ],
  questions: [
    // 1. single_choice + VERIFIED + KaTeX
    {
      id: 'it3190-q-smoke-001',
      subjectId: 'it3190',
      chapterId: 'it3190-ch-01',
      topicId: 'it3190-tp-decision-tree',
      questionType: 'single_choice',
      sharedContextId: 'it3190-ctx-binary-split',
      stem: 'Với tập nhị phân $S$ có $p_+ = 0.5$ và $p_- = 0.5$, giá trị Entropy $$H(S) = -\\sum_{i} p_i \\log_2 p_i$$ bằng bao nhiêu?',
      options: [
        { id: 'opt-a', label: 'A', text: '$0$' },
        { id: 'opt-b', label: 'B', text: '$0.5$' },
        { id: 'opt-c', label: 'C', text: '$1$' },
        { id: 'opt-d', label: 'D', text: '$2$' },
      ],
      correctOptionIds: ['opt-c'],
      verificationStatus: 'VERIFIED',
      answerProvenance: {
        basis: 'TEXTBOOK_OR_MATH_PROOF',
        primarySource: {
          materialId: 'it3190-mat-001',
          pdfPage: 2,
          originalQuestionNumber: 'Câu 1',
          evidenceType: 'COMPUTATION',
        },
        verifiedBy: 'smoke-test',
        verifiedAt: '2026-12-08',
        verificationNotes: 'Chứng minh toán học trực tiếp từ định nghĩa Shannon Entropy.',
        scriptVerified: true,
      },
      explanation: {
        summary: 'Entropy cực đại của phân lớp nhị phân cân bằng là $1$ bit.',
        correctReasoning: 'Vì $\\log_2(0.5) = -1$ nên $H(S) = -(0.5(-1) + 0.5(-1)) = 1$.',
        calculationSteps: [
          '$p_+ = 5/10 = 0.5,\\ p_- = 5/10 = 0.5$',
          '$H(S) = -0.5 \\log_2(0.5) - 0.5 \\log_2(0.5) = 0.5 + 0.5 = 1$',
        ],
        commonPitfalls: ['Nhầm với Gini impurity bằng $0.5$.'],
        keyTakeaway: 'Tập nhị phân cân bằng 50/50 luôn có $H(S) = 1$.',
      },
      optionExplanations: {
        'opt-a': 'Sai: $0$ ứng với tập thuần nhất hoàn toàn.',
        'opt-b': 'Sai: $0.5$ là Gini impurity, không phải Entropy.',
        'opt-c': 'Đúng: $H(0.5, 0.5) = 1$ bit.',
        'opt-d': 'Sai: Với $2$ lớp, $H(S) \\le \\log_2 2 = 1$.',
      },
      hints: [
        { level: 1, title: 'Gợi ý 1', content: 'Nhắc lại giá trị của $\\log_2(0.5)$.' },
        { level: 2, title: 'Gợi ý 2', content: 'Cẩn thận dấu trừ phía trước tổng $\\sum$.' },
        { level: 3, title: 'Lời giải tóm tắt', content: '$H(S) = -(0.5 \\times (-1) + 0.5 \\times (-1)) = 1$.' },
      ],
      difficulty: 'FOUNDATION',
      sourceType: 'ORIGINAL_FINAL_EXAM',
      sourceRefs: [
        {
          materialId: 'it3190-mat-001',
          pdfPage: 2,
          originalQuestionNumber: 'Câu 1',
          evidenceType: 'EXAM_PAPER',
        },
      ],
      relatedLessonIds: ['it3190-les-01-decision-tree'],
      figureRefs: [],
      originalExamRefs: [{ examId: 'it3190-exam-20241-smoke', questionNumber: '1' }],
      tags: ['entropy', 'katex'],
      contentVersion: '1.0.0',
      answerContractVersion: 1,
    },
    // 2. multiple_choice + PROVISIONAL
    {
      id: 'it3190-q-smoke-002',
      subjectId: 'it3190',
      chapterId: 'it3190-ch-01',
      topicId: 'it3190-tp-decision-tree',
      questionType: 'multiple_choice',
      stem: 'Những kỹ thuật nào giúp **giảm overfitting** cho cây quyết định? (Chọn tất cả phương án đúng)',
      options: [
        { id: 'opt-a', label: 'A', text: 'Giới hạn độ sâu tối đa (`max_depth`)' },
        { id: 'opt-b', label: 'B', text: 'Cắt tỉa sau khi dựng cây (post-pruning)' },
        { id: 'opt-c', label: 'C', text: 'Tăng số đặc trưng nhiễu ngẫu nhiên' },
        { id: 'opt-d', label: 'D', text: 'Bắt buộc mọi nút lá chỉ chứa đúng 1 mẫu' },
      ],
      correctOptionIds: ['opt-a', 'opt-b'],
      verificationStatus: 'PROVISIONAL',
      answerProvenance: {
        basis: 'COMMUNITY_OR_STUDENT_KEY',
        verificationNotes: 'Khớp key ôn tập cộng đồng và lý thuyết pruning; chờ đối chiếu key chính thức.',
      },
      explanation: {
        summary: 'Pre-pruning (`max_depth`) và post-pruning hạn chế độ phức tạp của cây.',
        correctReasoning: 'Giảm độ sâu và cắt tỉa nhánh ít ý nghĩa giúp mô hình tổng quát hóa tốt hơn trên tập kiểm thử.',
      },
      optionExplanations: {
        'opt-a': 'Đúng: pre-pruning ngăn cây học nhiễu.',
        'opt-b': 'Đúng: post-pruning loại bỏ nhánh kém trên validation.',
        'opt-c': 'Sai: đặc trưng nhiễu làm tăng nguy cơ quá khớp.',
        'opt-d': 'Sai: ép lá có 1 mẫu làm cây nhớ thuộc lòng dữ liệu huấn luyện.',
      },
      hints: [
        { level: 1, title: 'Gợi ý 1', content: 'Overfitting xảy ra khi cây quá phức tạp.' },
      ],
      difficulty: 'STANDARD',
      sourceType: 'ORIGINAL_QUIZ',
      sourceRefs: [
        {
          materialId: 'it3190-mat-001',
          pdfPage: 4,
          originalQuestionNumber: 'Câu 2',
          evidenceType: 'QUIZ',
        },
      ],
      relatedLessonIds: ['it3190-les-01-decision-tree'],
      figureRefs: [],
      originalExamRefs: [{ examId: 'it3190-exam-20241-smoke', questionNumber: '2' }],
      tags: ['overfitting', 'pruning'],
      contentVersion: '1.0.0',
      answerContractVersion: 1,
    },
    // 3. true_false + CONFLICTING (2 competingAnswers)
    {
      id: 'it3190-q-smoke-003',
      subjectId: 'it3190',
      chapterId: 'it3190-ch-01',
      topicId: 'it3190-tp-decision-tree',
      questionType: 'true_false',
      stem: 'Nhận định: *Chuẩn hóa thang đo đặc trưng (feature scaling) luôn bắt buộc trước khi huấn luyện cây quyết định CART.*',
      options: [
        { id: 'opt-true', label: 'A', text: 'Đúng' },
        { id: 'opt-false', label: 'B', text: 'Sai' },
      ],
      correctOptionIds: [],
      disableOptionShuffle: true,
      verificationStatus: 'CONFLICTING',
      answerProvenance: {
        basis: 'CONFLICTING_SOURCES',
        verificationNotes: 'Key sinh viên đánh dấu "Đúng" nhưng giáo trình CART chỉ rõ phân ngưỡng đơn biến bất biến với phép biến đổi đơn điệu.',
        competingAnswers: [
          {
            optionIds: ['opt-false'],
            sourceLabel: 'Slide bài giảng Decision Tree (tr. 6)',
            materialId: 'it3190-mat-001',
            pdfPage: 6,
            rationale: 'CART chia theo ngưỡng từng đặc trưng nên không phụ thuộc thang đo tuyến tính.',
          },
          {
            optionIds: ['opt-true'],
            sourceLabel: 'Bản tổng hợp đáp án sinh viên K65',
            materialId: 'it3190-mat-001',
            pdfPage: 11,
            rationale: 'Đánh dấu "Đúng" theo quy trình tiền xử lý chung (chưa giải thích ngoại lệ cây quyết định).',
          },
        ],
      },
      explanation: {
        summary: 'Câu hỏi có mâu thuẫn giữa key cộng đồng và slide chuẩn — không tự động chấm trừ điểm.',
        correctReasoning: 'Hãy xem kỹ 2 nguồn đối chiếu trong thẻ Mâu thuẫn nguồn trước khi kết luận.',
      },
      optionExplanations: {
        'opt-true': 'Được chọn bởi bản tổng hợp sinh viên (tr. 11).',
        'opt-false': 'Được ủng hộ bởi định nghĩa phân nhánh đơn biến trong slide (tr. 6).',
      },
      hints: [
        { level: 1, title: 'Gợi ý 1', content: 'Xét xem phép nhân một cột với hằng số dương có làm đổi thứ tự sắp xếp không.' },
      ],
      difficulty: 'STANDARD',
      sourceType: 'ORIGINAL_FINAL_EXAM',
      sourceRefs: [
        {
          materialId: 'it3190-mat-001',
          pdfPage: 6,
          originalQuestionNumber: 'Câu 3',
          evidenceType: 'EXAM_PAPER',
        },
      ],
      relatedLessonIds: ['it3190-les-01-decision-tree'],
      figureRefs: [],
      originalExamRefs: [{ examId: 'it3190-exam-20241-smoke', questionNumber: '3' }],
      tags: ['cart', 'scaling', 'conflicting'],
      contentVersion: '1.0.0',
      answerContractVersion: 1,
    },
    // 4. single_choice + UNVERIFIED
    {
      id: 'it3190-q-smoke-004',
      subjectId: 'it3190',
      chapterId: 'it3190-ch-01',
      topicId: 'it3190-tp-decision-tree',
      questionType: 'single_choice',
      stem: 'Trong đề scan câu 4 (thiếu bảng số liệu đính kèm), thuộc tính nào được chọn làm nút gốc?',
      options: [
        { id: 'opt-a', label: 'A', text: 'Outlook' },
        { id: 'opt-b', label: 'B', text: 'Humidity' },
        { id: 'opt-c', label: 'C', text: 'Wind' },
        { id: 'opt-d', label: 'D', text: 'Temperature' },
      ],
      correctOptionIds: [],
      verificationStatus: 'UNVERIFIED',
      answerProvenance: {
        basis: 'NO_KEY_AVAILABLE',
        verificationNotes: 'Trang scan gốc thiếu bảng dữ liệu và không có đáp án chính thức; giữ nguyên trạng thái UNVERIFIED.',
      },
      explanation: {
        summary: 'Chưa thể xác minh đáp án do thiếu dữ kiện gốc.',
        correctReasoning: 'Không áp dụng chấm tự động cho câu UNVERIFIED.',
      },
      optionExplanations: {},
      hints: [],
      difficulty: 'UNCLASSIFIED',
      sourceType: 'ORIGINAL_FINAL_EXAM',
      sourceRefs: [
        {
          materialId: 'it3190-mat-001',
          pdfPage: 8,
          originalQuestionNumber: 'Câu 4',
          evidenceType: 'EXAM_PAPER',
        },
      ],
      relatedLessonIds: ['it3190-les-01-decision-tree'],
      figureRefs: [],
      originalExamRefs: [{ examId: 'it3190-exam-20241-smoke', questionNumber: '4' }],
      tags: ['unverified'],
      contentVersion: '1.0.0',
      answerContractVersion: 1,
    },
  ],
  exams: [
    {
      id: 'it3190-exam-20241-smoke',
      subjectId: 'it3190',
      title: 'Đề mẫu kiểm thử Smoke IT3190 (2024.1)',
      semester: '20241',
      academicYear: '2024-2025',
      completeness: 'EXCERPT',
      expectedQuestionCount: 40,
      actualQuestionCount: 4,
      answerKeyStatus: 'MIXED',
      durationMinutes: 15,
      durationIsEstimated: true,
      gradingNote: 'Chỉ 1 câu VERIFIED được tính điểm chính thức; 1 câu PROVISIONAL tách riêng; 2 câu CONFLICTING/UNVERIFIED không auto-grade.',
      sourceMaterialId: 'it3190-mat-001',
      pdfPageStart: 2,
      pdfPageEnd: 8,
      questionOrder: [
        'it3190-q-smoke-001',
        'it3190-q-smoke-002',
        'it3190-q-smoke-003',
        'it3190-q-smoke-004',
      ],
      missingQuestionNotes: ['Fixture rút gọn chỉ gồm 4 câu đại diện cho 4 trạng thái xác minh.'],
      sourceType: 'ORIGINAL_FINAL_EXAM',
    },
  ],
  cheatsheets: [
    {
      id: 'it3190-cs-smoke',
      subjectId: 'it3190',
      chapterId: 'it3190-ch-01',
      title: 'Tóm tắt nhanh Cây quyết định (Fixture)',
      subtitle: 'Công thức Entropy, Gini và lưu ý chống overfitting',
      printColumnsDefault: 2,
      estimatedPrintPages: 1,
      groups: [
        {
          id: 'it3190-cs-grp-impurity',
          topicId: 'it3190-tp-decision-tree',
          title: 'Đo độ bất thuần khiết',
          order: 1,
          entries: [
            {
              id: 'it3190-cs-ent-01',
              kind: 'FORMULA',
              title: 'Shannon Entropy',
              body: 'Dùng logarit cơ số $2$; cực đại nhị phân bằng $1$.',
              latex: 'H(S) = -\\sum_{i=1}^{c} p_i \\log_2 p_i',
              highYield: true,
              sourceRef: {
                materialId: 'it3190-mat-001',
                pdfPage: 1,
                evidenceType: 'SLIDE',
              },
            },
          ],
        },
      ],
      updatedAt: '2026-12-08',
    },
  ],
  flashcards: [
    {
      id: 'it3190-fc-01-001',
      subjectId: 'it3190',
      chapterId: 'it3190-ch-01',
      topicId: 'it3190-tp-decision-tree',
      kind: 'FORMULA',
      front: 'Công thức **Shannon Entropy** $H(S)$ và giá trị cực đại cho bài toán nhị phân?',
      back: '$$H(S) = -\\sum_{i=1}^{c} p_i \\log_2 p_i$$ Cực đại nhị phân là **$1$ bit** khi $p_+ = p_- = 0.5$.',
      hint: 'Dùng $\\log_2$, khác với Gini impurity ($0.5$).',
      sourceRef: {
        materialId: 'it3190-mat-001',
        pdfPage: 1,
        evidenceType: 'SLIDE',
      },
      tags: ['entropy'],
      difficulty: 'FOUNDATION',
    },
  ],
};
