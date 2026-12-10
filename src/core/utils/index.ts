export {
  normalizeNfc,
  stripVietnameseDiacritics,
  normalizeSearchQuery,
  tokenizeSearchQuery,
  matchesVietnameseSearch,
} from './vietnamese';

export {
  mulberry32,
  hashStringToSeed,
  seededShuffle,
  sampleDeterministic,
} from './random';

export {
  formatDurationSeconds,
  formatBytes,
  formatPercent,
  formatDateVi,
  formatRelativeDaysUntil,
  computeRemainingSeconds,
  compareSemestersDesc,
  formatSemesterLabel,
  type RelativeDaysResult,
} from './format';

export {
  THEME_STORAGE_KEY,
  resolveTheme,
  readStoredTheme,
  applyTheme,
  watchSystemTheme,
  type ThemePreference,
  type ResolvedTheme,
} from './theme';

export {
  isEditableTarget,
  normalizeShortcut,
  type KeyboardEventLike,
} from './shortcuts';

export {
  tokenizeMarkdown,
  tokenizeMarkdownBlocks,
  tokenizeInlineMarkdown,
  type BlockNode,
  type InlineNode,
  type TableAlignment,
} from './markdown';

export {
  STABLE_ID_REGEX,
  isValidStableId,
  slugifyAscii,
  createRuntimeId,
} from './id';
