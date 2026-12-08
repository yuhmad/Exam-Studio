/* eslint-disable react-refresh/only-export-components */
import type { ComponentType } from 'react';
import {
  BookOpen,
  CircleAlert,
  CircleCheck,
  CircleHelp,
  ClipboardCheck,
  Clock,
  Copy,
  EyeOff,
  FileCheck,
  GitCompareArrows,
  Globe,
  HardDrive,
  Minus,
  PieChart,
  Repeat2,
  Scale,
  Scissors,
  ShieldAlert,
  SignalHigh,
  SignalLow,
  SignalMedium,
  Sparkles,
  SquareCheck,
} from 'lucide-react';
import type {
  Difficulty,
  ExamCompleteness,
  PublicationStatus,
  QuestionSourceType,
  VerificationStatus,
} from '@/core/types';

type LucideIcon = ComponentType<{
  size?: number;
  strokeWidth?: number;
  className?: string;
  'aria-hidden'?: boolean;
}>;

type BadgeTone =
  | 'verify-verified'
  | 'verify-provisional'
  | 'verify-conflicting'
  | 'verify-unverified'
  | 'success'
  | 'warning'
  | 'error'
  | 'info'
  | 'infra'
  | 'accent'
  | 'neutral';

export interface StatusBadgeMeta {
  readonly label: string;
  readonly shortLabel: string;
  readonly tooltip: string;
  readonly tone: BadgeTone;
  readonly Icon: LucideIcon;
}

export const VERIFICATION_BADGE_META: Record<VerificationStatus, StatusBadgeMeta> = {
  VERIFIED: {
    label: 'Đã xác minh',
    shortLabel: 'Xác minh',
    tooltip:
      'Đáp án đã được xác nhận từ key chính thức hoặc chứng minh rõ từ slide/giáo trình gốc; được chấm điểm tự động chính thức.',
    tone: 'verify-verified',
    Icon: CircleCheck,
  },
  PROVISIONAL: {
    label: 'Tạm thời',
    shortLabel: 'Tạm thời',
    tooltip:
      'Đáp án tạm thời từ nguồn cộng đồng/sinh viên hoặc giải độc lập nhưng thiếu key chính thức; tách riêng khỏi điểm đã xác minh.',
    tone: 'verify-provisional',
    Icon: CircleAlert,
  },
  CONFLICTING: {
    label: 'Nguồn mâu thuẫn',
    shortLabel: 'Mâu thuẫn',
    tooltip:
      'Nhiều nguồn đáp án mâu thuẫn nhau hoặc trái với slide gốc. Không chấm điểm trừ tự động; hãy đối chiếu các nguồn được nêu.',
    tone: 'verify-conflicting',
    Icon: GitCompareArrows,
  },
  UNVERIFIED: {
    label: 'Chưa xác minh',
    shortLabel: 'Chưa X/M',
    tooltip:
      'Chưa có đáp án xác nhận đáng tin cậy hoặc ảnh scan mờ/thiếu dữ kiện. Không chấm điểm trừ tự động.',
    tone: 'verify-unverified',
    Icon: CircleHelp,
  },
};

export const SOURCE_TYPE_BADGE_META: Record<QuestionSourceType, StatusBadgeMeta> = {
  ORIGINAL_FINAL_EXAM: {
    label: 'Đề thi thật',
    shortLabel: 'Đề thật',
    tooltip: 'Câu hỏi trích từ đề thi cuối kỳ gốc của học phần.',
    tone: 'accent',
    Icon: FileCheck,
  },
  ORIGINAL_QUIZ: {
    label: 'Quiz LMS',
    shortLabel: 'Quiz LMS',
    tooltip: 'Câu hỏi trích từ bài quiz hàng tuần hoặc ngân hàng quiz LMS gốc.',
    tone: 'info',
    Icon: ClipboardCheck,
  },
  ORIGINAL_OTHER_SOURCE: {
    label: 'Tài liệu gốc',
    shortLabel: 'Tài liệu gốc',
    tooltip: 'Câu hỏi trích từ slide bài giảng, đề mẫu hoặc tài liệu bài tập gốc.',
    tone: 'infra',
    Icon: BookOpen,
  },
  ADAPTED_SOURCE: {
    label: 'Chuyển thể',
    shortLabel: 'Chuyển thể',
    tooltip: 'Câu hỏi được biên tập/chuyển thể sát nội dung từ tài liệu hoặc đề gốc.',
    tone: 'warning',
    Icon: Repeat2,
  },
  GENERATED_PRACTICE: {
    label: 'Tự biên soạn',
    shortLabel: 'Tự biên soạn',
    tooltip: 'Câu hỏi luyện tập bổ sung do Exam Studio biên soạn theo đề cương học phần.',
    tone: 'neutral',
    Icon: Sparkles,
  },
};

export const DIFFICULTY_BADGE_META: Record<Difficulty, StatusBadgeMeta> = {
  FOUNDATION: {
    label: 'Nền tảng',
    shortLabel: 'Nền tảng',
    tooltip: 'Mức độ nền tảng: nhận biết khái niệm, định nghĩa và quy tắc cơ bản.',
    tone: 'success',
    Icon: SignalLow,
  },
  STANDARD: {
    label: 'Chuẩn',
    shortLabel: 'Chuẩn',
    tooltip: 'Mức độ chuẩn cuối kỳ: thông hiểu và vận dụng trực tiếp kiến thức.',
    tone: 'info',
    Icon: SignalMedium,
  },
  ADVANCED: {
    label: 'Nâng cao',
    shortLabel: 'Nâng cao',
    tooltip: 'Mức độ nâng cao: phân tích, tổng hợp, tính toán nhiều bước hoặc bẫy lý thuyết.',
    tone: 'error',
    Icon: SignalHigh,
  },
  UNCLASSIFIED: {
    label: 'Chưa phân loại',
    shortLabel: 'Chưa rõ',
    tooltip: 'Câu hỏi chưa được gắn mức độ khó cụ thể.',
    tone: 'neutral',
    Icon: Minus,
  },
};

export const COMPLETENESS_BADGE_META: Record<ExamCompleteness, StatusBadgeMeta> = {
  COMPLETE: {
    label: 'Đầy đủ',
    shortLabel: 'Đủ đề',
    tooltip: 'Đề gốc đã được số hóa đầy đủ toàn bộ số câu theo bản tài liệu.',
    tone: 'success',
    Icon: SquareCheck,
  },
  PARTIAL: {
    label: 'Một phần',
    shortLabel: 'Một phần',
    tooltip: 'Đề gốc mới khôi phục được một phần số câu (một số câu bị thiếu/mờ ở nguồn).',
    tone: 'warning',
    Icon: PieChart,
  },
  EXCERPT: {
    label: 'Trích đoạn',
    shortLabel: 'Trích đoạn',
    tooltip: 'Chỉ bao gồm một số câu trích chọn từ đề gốc.',
    tone: 'neutral',
    Icon: Scissors,
  },
};

export const PUBLICATION_BADGE_META: Record<PublicationStatus, StatusBadgeMeta> = {
  APPROVED_PUBLIC: {
    label: 'Công khai',
    shortLabel: 'Công khai',
    tooltip: 'Tài liệu đã được duyệt quyền phát hành công khai trên bản web.',
    tone: 'success',
    Icon: Globe,
  },
  APPROVED_OPEN_LICENSE: {
    label: 'Giấy phép mở',
    shortLabel: 'Mở',
    tooltip: 'Tài liệu thuộc giấy phép mở, được phép phân phối công khai.',
    tone: 'success',
    Icon: Scale,
  },
  PENDING_OWNER_REVIEW: {
    label: 'Chờ duyệt quyền',
    shortLabel: 'Chờ duyệt',
    tooltip:
      'Tài liệu chưa được duyệt phân phối công khai. Có thể xem ở môi trường local dev hoặc tự nạp bản cá nhân.',
    tone: 'warning',
    Icon: Clock,
  },
  HOLD_PRIVACY: {
    label: 'Tạm giữ (riêng tư)',
    shortLabel: 'Riêng tư',
    tooltip: 'Tài liệu tạm giữ do chứa thông tin cá nhân (PII) và không phát hành công khai.',
    tone: 'error',
    Icon: ShieldAlert,
  },
  REDACTION_REQUIRED: {
    label: 'Cần che thông tin',
    shortLabel: 'Cần che',
    tooltip: 'Tài liệu cần che mờ thông tin nhạy cảm trước khi phát hành công khai.',
    tone: 'error',
    Icon: EyeOff,
  },
  LOCAL_ONLY: {
    label: 'Chỉ lưu cục bộ',
    shortLabel: 'Cục bộ',
    tooltip: 'Tài liệu chỉ lưu trên trình duyệt/máy cá nhân, không tải lên máy chủ.',
    tone: 'infra',
    Icon: HardDrive,
  },
  DUPLICATE_ALIAS: {
    label: 'Bản trùng lặp',
    shortLabel: 'Trùng lặp',
    tooltip: 'Tệp trùng mã băm SHA-256 với một tài liệu gốc khác đã được lập chỉ mục.',
    tone: 'neutral',
    Icon: Copy,
  },
};

interface StatusBadgeCommonProps {
  size?: 'sm' | 'md';
  showIcon?: boolean;
  compact?: boolean;
  className?: string;
  title?: string;
}

export type StatusBadgeProps = StatusBadgeCommonProps &
  (
    | { kind: 'verification'; value: VerificationStatus }
    | { kind: 'source'; value: QuestionSourceType }
    | { kind: 'difficulty'; value: Difficulty }
    | { kind: 'completeness'; value: ExamCompleteness }
    | { kind: 'publication'; value: PublicationStatus }
  );

function resolveMeta(props: StatusBadgeProps): StatusBadgeMeta {
  switch (props.kind) {
    case 'verification':
      return VERIFICATION_BADGE_META[props.value];
    case 'source':
      return SOURCE_TYPE_BADGE_META[props.value];
    case 'difficulty':
      return DIFFICULTY_BADGE_META[props.value];
    case 'completeness':
      return COMPLETENESS_BADGE_META[props.value];
    case 'publication':
      return PUBLICATION_BADGE_META[props.value];
  }
}

export function StatusBadge(props: StatusBadgeProps) {
  const { size = 'sm', showIcon = true, compact = false, className, title } = props;
  const meta = resolveMeta(props);
  const { Icon } = meta;
  const displayLabel = compact ? meta.shortLabel : meta.label;
  const iconSize = size === 'md' ? 14 : 12;

  const classes = [
    'es-badge',
    `es-badge--${size}`,
    `es-badge--${meta.tone}`,
    className ?? '',
  ]
    .filter(Boolean)
    .join(' ');

  return (
    <span
      className={classes}
      title={title ?? meta.tooltip}
      data-badge-kind={props.kind}
      data-badge-value={props.value}
    >
      {showIcon && (
        <Icon size={iconSize} strokeWidth={2} className="es-badge__icon" aria-hidden={true} />
      )}
      <span className="es-badge__label">{displayLabel}</span>
    </span>
  );
}

export function VerificationBadge({
  value,
  ...rest
}: StatusBadgeCommonProps & { value: VerificationStatus }) {
  return <StatusBadge kind="verification" value={value} {...rest} />;
}

export function SourceTypeBadge({
  value,
  ...rest
}: StatusBadgeCommonProps & { value: QuestionSourceType }) {
  return <StatusBadge kind="source" value={value} {...rest} />;
}

export function DifficultyBadge({
  value,
  ...rest
}: StatusBadgeCommonProps & { value: Difficulty }) {
  return <StatusBadge kind="difficulty" value={value} {...rest} />;
}

export function CompletenessBadge({
  value,
  ...rest
}: StatusBadgeCommonProps & { value: ExamCompleteness }) {
  return <StatusBadge kind="completeness" value={value} {...rest} />;
}

export function PublicationBadge({
  value,
  ...rest
}: StatusBadgeCommonProps & { value: PublicationStatus }) {
  return <StatusBadge kind="publication" value={value} {...rest} />;
}
