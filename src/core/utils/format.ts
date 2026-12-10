const BYTE_UNITS = ['B', 'KB', 'MB', 'GB'] as const;
const DATE_ONLY_ISO_REGEX = /^(\d{4})-(\d{2})-(\d{2})$/;
const MS_PER_DAY = 86_400_000;

export interface RelativeDaysResult {
  daysLeft: number;
  label: string;
  isPast: boolean;
  isToday: boolean;
}

function pad2(value: number): string {
  return String(value).padStart(2, '0');
}

function parseDateSafe(input: string | Date): Date | null {
  if (input instanceof Date) {
    return Number.isNaN(input.getTime()) ? null : input;
  }
  const trimmed = input.trim();
  if (trimmed.length === 0) {
    return null;
  }
  const dateOnlyMatch = DATE_ONLY_ISO_REGEX.exec(trimmed);
  if (dateOnlyMatch !== null) {
    const year = Number(dateOnlyMatch[1]);
    const month = Number(dateOnlyMatch[2]);
    const day = Number(dateOnlyMatch[3]);
    const localDate = new Date(year, month - 1, day);
    if (
      localDate.getFullYear() !== year ||
      localDate.getMonth() !== month - 1 ||
      localDate.getDate() !== day
    ) {
      return null;
    }
    return localDate;
  }
  const parsed = new Date(trimmed);
  return Number.isNaN(parsed.getTime()) ? null : parsed;
}

/**
 * Formats a non-negative duration in seconds as `MM:SS` or `HH:MM:SS`.
 * Negative or non-finite values are clamped to `00:00`.
 */
export function formatDurationSeconds(totalSeconds: number): string {
  if (!Number.isFinite(totalSeconds) || totalSeconds <= 0) {
    return '00:00';
  }
  const clamped = Math.floor(totalSeconds);
  const hours = Math.floor(clamped / 3600);
  const minutes = Math.floor((clamped % 3600) / 60);
  const seconds = clamped % 60;
  if (hours > 0) {
    return `${pad2(hours)}:${pad2(minutes)}:${pad2(seconds)}`;
  }
  return `${pad2(minutes)}:${pad2(seconds)}`;
}

/**
 * Formats a byte count using base-1024 units (`B`, `KB`, `MB`, `GB`).
 */
export function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) {
    return '0 B';
  }
  let unitIndex = 0;
  let value = bytes;
  while (value >= 1024 && unitIndex < BYTE_UNITS.length - 1) {
    value /= 1024;
    unitIndex += 1;
  }
  const unit = BYTE_UNITS[unitIndex] ?? 'GB';
  if (unitIndex === 0) {
    return `${Math.floor(value)} ${unit}`;
  }
  const formatted =
    value >= 100
      ? String(Math.round(value))
      : value.toFixed(1).replace(/\.0$/, '');
  return `${formatted} ${unit}`;
}

/**
 * Formats a ratio as a percentage string. Handles `0/0`, zero/negative denominators,
 * and non-finite inputs cleanly by returning `'0%'`.
 */
export function formatPercent(
  numerator: number,
  denominator: number,
  decimals = 0,
): string {
  if (
    !Number.isFinite(numerator) ||
    !Number.isFinite(denominator) ||
    denominator <= 0
  ) {
    return '0%';
  }
  const safeDecimals = Number.isFinite(decimals)
    ? Math.max(0, Math.min(6, Math.floor(decimals)))
    : 0;
  const rawPct = (numerator / denominator) * 100;
  if (safeDecimals === 0) {
    const rounded = Math.round(rawPct);
    return `${rounded === 0 ? 0 : rounded}%`;
  }
  const fixed = rawPct.toFixed(safeDecimals);
  const normalized = Number(fixed) === 0 ? (0).toFixed(safeDecimals) : fixed;
  return `${normalized}%`;
}

/**
 * Formats an ISO string or Date instance using Vietnamese `dd/MM/yyyy` order.
 * Returns an empty string for invalid dates.
 */
export function formatDateVi(isoOrDate: string | Date): string {
  const date = parseDateSafe(isoOrDate);
  if (date === null) {
    return '';
  }
  return `${pad2(date.getDate())}/${pad2(date.getMonth() + 1)}/${date.getFullYear()}`;
}

/**
 * Computes DST-safe calendar days remaining until `examDateIso` relative to `now`.
 * Returns `null` when `examDateIso` is null, empty, or invalid.
 */
export function formatRelativeDaysUntil(
  examDateIso: string | null,
  now: Date = new Date(),
): RelativeDaysResult | null {
  if (examDateIso === null) {
    return null;
  }
  const target = parseDateSafe(examDateIso);
  if (target === null || Number.isNaN(now.getTime())) {
    return null;
  }
  const targetUtc = Date.UTC(
    target.getFullYear(),
    target.getMonth(),
    target.getDate(),
  );
  const nowUtc = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate());
  const daysLeft = Math.round((targetUtc - nowUtc) / MS_PER_DAY);

  if (daysLeft === 0) {
    return { daysLeft: 0, label: 'Hôm nay', isPast: false, isToday: true };
  }
  if (daysLeft === 1) {
    return { daysLeft: 1, label: 'Ngày mai', isPast: false, isToday: false };
  }
  if (daysLeft > 1) {
    return {
      daysLeft,
      label: `Còn ${daysLeft} ngày`,
      isPast: false,
      isToday: false,
    };
  }
  if (daysLeft === -1) {
    return { daysLeft: -1, label: 'Hôm qua', isPast: true, isToday: false };
  }
  return {
    daysLeft,
    label: `Đã qua ${Math.abs(daysLeft)} ngày`,
    isPast: true,
    isToday: false,
  };
}

/**
 * Wall-clock safe remaining seconds calculation for mock exam countdown recovery.
 * Rounds fractional positive milliseconds up so `1..999ms` still displays `1s`.
 */
export function computeRemainingSeconds(
  endsAtMs: number,
  nowMs: number = Date.now(),
): number {
  if (!Number.isFinite(endsAtMs) || !Number.isFinite(nowMs)) {
    return 0;
  }
  const diffMs = endsAtMs - nowMs;
  if (diffMs <= 0) {
    return 0;
  }
  return Math.ceil(diffMs / 1000);
}

const EXTERNAL_SEMESTER_LABELS: Readonly<Record<string, string>> = {
  'hust-exercises': 'Bài tập & Slide luyện tập HUST',
  'external-uet': 'Tham khảo UET-VNU',
  'external-ptit': 'Tham khảo PTIT',
  'external-tdtu': 'Tham khảo TDTU',
  'external-hcmut': 'Tham khảo HCMUT (BKHCM)',
  'external-uit': 'Tham khảo UIT',
};

interface ParsedSemesterKey {
  readonly tier: number;
  readonly sortScore: number;
  readonly normalized: string;
}

function parseSemesterKey(raw: string): ParsedSemesterKey {
  const trimmed = raw.trim();
  const lower = trimmed.toLowerCase();

  // Tier 0: Official HUST academic semesters (e.g. `2025.1`, `20242`, `2024.2`, `2020-2021-HK1`)
  const dotMatch = /^(\d{4})\.(\d)$/.exec(trimmed);
  if (dotMatch) {
    const year = Number.parseInt(dotMatch[1]!, 10);
    const term = Number.parseInt(dotMatch[2]!, 10);
    return { tier: 0, sortScore: year * 10 + term, normalized: lower };
  }
  const compactMatch = /^(\d{4})(\d)$/.exec(trimmed);
  if (compactMatch) {
    const year = Number.parseInt(compactMatch[1]!, 10);
    const term = Number.parseInt(compactMatch[2]!, 10);
    return { tier: 0, sortScore: year * 10 + term, normalized: lower };
  }
  const academicMatch = /^(\d{4})-(\d{4})-hk(\d)$/i.exec(trimmed);
  if (academicMatch) {
    const year = Number.parseInt(academicMatch[1]!, 10);
    const term = Number.parseInt(academicMatch[3]!, 10);
    return { tier: 0, sortScore: year * 10 + term, normalized: lower };
  }
  const yearOnlyMatch = /^(\d{4})$/.exec(trimmed);
  if (yearOnlyMatch) {
    const year = Number.parseInt(yearOnlyMatch[1]!, 10);
    return { tier: 0, sortScore: year * 10, normalized: lower };
  }

  // Tier 1: HUST exercise decks / non-semester HUST collections
  if (lower === 'hust-exercises' || lower.startsWith('hust-')) {
    return { tier: 1, sortScore: 0, normalized: lower };
  }

  // Tier 2: External university reference sets
  if (lower.startsWith('external-')) {
    return { tier: 2, sortScore: 0, normalized: lower };
  }

  // Tier 3: Other labels (still check if any 4-digit year appears)
  const fallbackYear = /\b(20\d{2})\b/.exec(trimmed);
  if (fallbackYear) {
    return {
      tier: 0,
      sortScore: Number.parseInt(fallbackYear[1]!, 10) * 10,
      normalized: lower,
    };
  }
  return { tier: 3, sortScore: 0, normalized: lower };
}

/**
 * Sorts semester identifiers so official HUST semesters appear FIRST (newest to oldest,
 * e.g. `2025.1` -> `2024.2` -> `2024.1`), followed by HUST exercise decks, followed by
 * external university reference sets.
 */
export function compareSemestersDesc(a: string, b: string): number {
  const pa = parseSemesterKey(a);
  const pb = parseSemesterKey(b);
  if (pa.tier !== pb.tier) {
    return pa.tier - pb.tier;
  }
  if (pa.sortScore !== pb.sortScore) {
    return pb.sortScore - pa.sortScore;
  }
  return pa.normalized.localeCompare(pb.normalized, 'vi');
}

/**
 * Formats semester identifiers and non-semester collection slugs into clean Vietnamese UI labels.
 * Never exposes raw kebab-case slugs like `hust-exercises` or `external-uet`.
 */
export function formatSemesterLabel(raw: string): string {
  const trimmed = raw.trim();
  if (!trimmed) return '';
  const lower = trimmed.toLowerCase();

  const known = EXTERNAL_SEMESTER_LABELS[lower];
  if (known) return known;

  if (/^\d{5}$/.test(trimmed)) {
    return `HK ${trimmed.slice(0, 4)}.${trimmed.slice(4)}`;
  }
  if (/^\d{4}\.\d$/.test(trimmed)) {
    return `HK ${trimmed}`;
  }
  const academicMatch = /^(\d{4})-(\d{4})-hk(\d)$/i.exec(trimmed);
  if (academicMatch) {
    return `HK${academicMatch[3]} ${academicMatch[1]}–${academicMatch[2]}`;
  }
  if (lower.startsWith('external-')) {
    const school = trimmed.slice('external-'.length).replace(/[-_]+/g, ' ').trim().toUpperCase();
    return school ? `Tham khảo ${school}` : 'Đề tham khảo trường ngoài';
  }
  if (lower.startsWith('hust-')) {
    return 'Học liệu luyện tập HUST';
  }
  return trimmed;
}
