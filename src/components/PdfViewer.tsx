import {
  useCallback,
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
  type FormEvent,
  type KeyboardEvent as ReactKeyboardEvent,
  type ReactNode,
} from 'react';
import * as pdfjsLib from 'pdfjs-dist';
import pdfWorkerUrl from 'pdfjs-dist/build/pdf.worker.min.mjs?url';
import {
  AlertTriangle,
  ArrowLeft,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ChevronUp,
  Download,
  ExternalLink,
  FileWarning,
  ListTree,
  Maximize2,
  Minimize2,
  Moon,
  RefreshCw,
  ScanText,
  Search,
  Sun,
  X,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import type { NormalizedBBox, PublicationStatus } from '@/core/types';
import { isValidNormalizedBBox } from '@/core/engine/sourceViewer';
import { acquireBodyScrollLock } from '@/core/utils/scrollLock';
import { LoadingSkeleton } from './LoadingSkeleton';
import { PublicationBadge } from './StatusBadge';
import './sourceViewer.css';

type PdfLoadingTask = ReturnType<typeof pdfjsLib.getDocument>;
type PdfDocument = Awaited<PdfLoadingTask['promise']>;
type PdfPage = Awaited<ReturnType<PdfDocument['getPage']>>;
type PdfRenderTask = ReturnType<PdfPage['render']>;
type PdfOutlineRaw = NonNullable<Awaited<ReturnType<PdfDocument['getOutline']>>>;
type PdfOutlineNodeRaw = PdfOutlineRaw[number];

interface OutlineNode {
  readonly id: string;
  readonly title: string;
  readonly dest: PdfOutlineNodeRaw['dest'];
  readonly items: readonly OutlineNode[];
}

interface SearchMatch {
  readonly page: number;
  readonly occurrenceOnPage: number;
}

const MIN_ZOOM = 0.5;
const MAX_ZOOM = 2.5;
const ZOOM_STEP = 0.2;
const SCANNED_TOTAL_CHARS_THRESHOLD = 20;
const PDF_DIM_STORAGE_KEY = 'exam-studio-pdf-dim';

function readStoredPdfDim(): boolean {
  if (typeof window === 'undefined') return false;
  try {
    const raw = window.localStorage.getItem(PDF_DIM_STORAGE_KEY);
    return raw === '1' || raw === 'true';
  } catch {
    return false;
  }
}

function writeStoredPdfDim(enabled: boolean): void {
  if (typeof window === 'undefined') return;
  try {
    window.localStorage.setItem(PDF_DIM_STORAGE_KEY, enabled ? '1' : '0');
  } catch {
    // Ignore storage access restriction cleanly.
  }
}

let workerConfigured = false;
function ensurePdfWorker(): void {
  if (workerConfigured) return;
  if (pdfjsLib.GlobalWorkerOptions.workerSrc !== pdfWorkerUrl) {
    pdfjsLib.GlobalWorkerOptions.workerSrc = pdfWorkerUrl;
  }
  workerConfigured = true;
}

function clampZoom(value: number): number {
  return Math.round(Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, value)) * 100) / 100;
}

function clampPage(page: number, total: number): number {
  if (total <= 0) return 1;
  return Math.min(total, Math.max(1, Math.trunc(page)));
}

function isEditableElement(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  const tag = target.tagName;
  if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return true;
  return target.isContentEditable;
}

function isCancellationError(err: unknown): boolean {
  if (!err || typeof err !== 'object') return false;
  const name = 'name' in err ? String((err as { name: unknown }).name) : '';
  return name === 'RenderingCancelledException' || name === 'AbortException';
}

/**
 * Releases PDF.js document & worker resources across pdfjs-dist v4/v5 (`doc.destroy()`)
 * and v6 (`doc.cleanup(false)` + `doc.loadingTask.destroy()`).
 */
function destroyPdfDocument(doc: PdfDocument, alreadyDestroyedTask: PdfLoadingTask | null): void {
  const legacyDestroy = (doc as { destroy?: () => Promise<void> }).destroy;
  if (typeof legacyDestroy === 'function') {
    void legacyDestroy.call(doc).catch(() => undefined);
    return;
  }
  void doc
    .cleanup(false)
    .catch(() => undefined)
    .finally(() => {
      if (doc.loadingTask && doc.loadingTask !== alreadyDestroyedTask) {
        void doc.loadingTask.destroy().catch(() => undefined);
      }
    });
}

/**
 * Folds an NFC Vietnamese string to lowercase ASCII-diacritic-stripped characters
 * while returning an exact index map back into the original string.
 */
function foldWithIndexMap(raw: string): { folded: string; origIndices: number[] } {
  let folded = '';
  const origIndices: number[] = [];
  for (let i = 0; i < raw.length; i += 1) {
    const ch = raw[i]!;
    const stripped = ch
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .replace(/đ/g, 'd')
      .replace(/Đ/g, 'd')
      .toLowerCase();
    for (let j = 0; j < stripped.length; j += 1) {
      folded += stripped[j]!;
      origIndices.push(i);
    }
  }
  return { folded, origIndices };
}

function foldQuery(query: string): string {
  return query
    .normalize('NFC')
    .trim()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/đ/g, 'd')
    .replace(/Đ/g, 'd')
    .toLowerCase();
}

function countOccurrences(haystackFolded: string, needleFolded: string): number {
  if (!needleFolded) return 0;
  let count = 0;
  let pos = 0;
  while (pos <= haystackFolded.length - needleFolded.length) {
    const found = haystackFolded.indexOf(needleFolded, pos);
    if (found === -1) break;
    count += 1;
    pos = found + Math.max(1, needleFolded.length);
  }
  return count;
}

function extractTextFromItems(items: readonly unknown[]): string {
  const parts: string[] = [];
  for (const item of items) {
    if (item && typeof item === 'object' && 'str' in item) {
      const str = (item as { str: unknown }).str;
      if (typeof str === 'string') {
        parts.push(str);
      }
      if ('hasEOL' in item && (item as { hasEOL: unknown }).hasEOL === true) {
        parts.push(' ');
      }
    }
  }
  return parts.join('').normalize('NFC');
}

function mapOutlineItems(items: PdfOutlineRaw, prefix = 'ol'): OutlineNode[] {
  return items.map((item, idx) => {
    const id = `${prefix}-${idx}`;
    return {
      id,
      title: item.title || 'Mục không tiêu đề',
      dest: item.dest,
      items: item.items && item.items.length > 0 ? mapOutlineItems(item.items, id) : [],
    };
  });
}

/**
 * Safely replaces text inside rendered PDF.js TextLayer spans with `<mark>` highlights
 * (zero `innerHTML`, preserves original text in `dataset.esOrigText` so highlights update cleanly).
 */
function applyTextLayerHighlights(
  container: HTMLElement,
  queryFolded: string,
  activeOccurrenceOnPage: number,
): void {
  const spans = Array.from(container.querySelectorAll<HTMLElement>('span'));
  let seen = 0;
  let activeMark: HTMLElement | null = null;

  for (const span of spans) {
    if (span.getAttribute('role') === 'img') continue;
    // Skip wrapper spans that contain nested element children other than our marks
    const hasNonMarkElement = Array.from(span.children).some(
      (child) => !child.classList.contains('es-pdf-match'),
    );
    if (hasNonMarkElement) continue;

    const orig = span.dataset.esOrigText ?? span.textContent ?? '';
    if (span.dataset.esOrigText === undefined) {
      span.dataset.esOrigText = orig;
    }

    if (!queryFolded || orig.length === 0) {
      if (span.querySelector('.es-pdf-match')) {
        span.textContent = orig;
      }
      continue;
    }

    const nfcOrig = orig.normalize('NFC');
    const { folded, origIndices } = foldWithIndexMap(nfcOrig);
    if (!folded.includes(queryFolded)) {
      if (span.querySelector('.es-pdf-match')) {
        span.textContent = orig;
      }
      continue;
    }

    const frag = document.createDocumentFragment();
    let origCursor = 0;
    let foldedPos = 0;

    while (foldedPos <= folded.length - queryFolded.length) {
      const hitIdx = folded.indexOf(queryFolded, foldedPos);
      if (hitIdx === -1) break;

      const hitStartOrig = origIndices[hitIdx] ?? origCursor;
      const lastFoldedIdx = hitIdx + queryFolded.length - 1;
      const hitEndOrig = (origIndices[lastFoldedIdx] ?? hitStartOrig) + 1;

      if (hitStartOrig > origCursor) {
        frag.appendChild(document.createTextNode(nfcOrig.slice(origCursor, hitStartOrig)));
      }

      const mark = document.createElement('mark');
      mark.className = 'es-pdf-match';
      if (seen === activeOccurrenceOnPage) {
        mark.classList.add('es-pdf-match--active');
        activeMark = mark;
      }
      mark.textContent = nfcOrig.slice(hitStartOrig, hitEndOrig);
      frag.appendChild(mark);

      seen += 1;
      origCursor = hitEndOrig;
      foldedPos = hitIdx + Math.max(1, queryFolded.length);
    }

    if (origCursor < nfcOrig.length) {
      frag.appendChild(document.createTextNode(nfcOrig.slice(origCursor)));
    }

    span.replaceChildren(frag);
  }

  if (activeMark && typeof activeMark.scrollIntoView === 'function') {
    activeMark.scrollIntoView({ block: 'center', inline: 'nearest', behavior: 'smooth' });
  }
}

export interface PdfViewerProps {
  /** URL string, binary buffer, or Blob. Pass `null`/`undefined` with `unavailableReason` for restricted PDFs. */
  source: string | Uint8Array | ArrayBuffer | Blob | null | undefined;
  title: string;
  /** Semantic heading level for the toolbar document title (defaults to `'h2'`). */
  titleAs?: 'h1' | 'h2';
  subtitle?: string;
  initialPage?: number;
  /** Increment to force jumping back to `initialPage` even when its numeric value is unchanged. */
  pageJumpNonce?: number;
  onPageChange?: (page: number, total: number) => void;
  /** Optional trustworthy normalized `[0..1]` question bounding box (never faked for page-level refs). */
  highlightBox?: NormalizedBBox | null;
  /** 1-based page on which `highlightBox` applies; renders only while viewing this page. */
  highlightPage?: number;
  downloadUrl?: string;
  openNewTabUrl?: string;
  returnLabel?: string;
  /** Accessible label & tooltip for the contextual return button when visible label is shortened. */
  returnAriaLabel?: string;
  onReturn?: () => void;
  /** Optional compact close button rendered at the trailing edge of the toolbar (for inline split pane). */
  onClose?: () => void;
  /** Compact chrome layout for narrow desktop split panes. */
  compact?: boolean;
  /** Optional extra controls rendered in the compact toolbar right before fullscreen toggle. */
  toolbarExtra?: ReactNode;
  filename?: string;
  /** Displayed instead of attempting PDF fetch when publication rights restrict viewing. */
  unavailableReason?: string;
  unavailableTitle?: string;
  /** Optional action block rendered inside the restricted/unavailable notice (e.g. local-only IndexedDB picker). */
  unavailableAction?: ReactNode;
  publicationStatus?: PublicationStatus;
  allowDownload?: boolean;
  className?: string;
}

export function PdfViewer({
  source,
  title,
  titleAs = 'h2',
  subtitle,
  initialPage = 1,
  pageJumpNonce = 0,
  onPageChange,
  highlightBox = null,
  highlightPage,
  downloadUrl,
  openNewTabUrl,
  returnLabel = 'Quay lại',
  returnAriaLabel,
  onReturn,
  onClose,
  compact = false,
  toolbarExtra,
  filename,
  unavailableReason,
  unavailableTitle = 'Tài liệu chưa mở trực tuyến',
  unavailableAction,
  publicationStatus,
  allowDownload = true,
  className,
}: PdfViewerProps) {
  const pageInputId = useId();
  const searchInputId = useId();
  const TitleHeading = titleAs;

  const rootRef = useRef<HTMLDivElement | null>(null);
  const stageRef = useRef<HTMLDivElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const textLayerRef = useRef<HTMLDivElement | null>(null);
  const searchInputRef = useRef<HTMLInputElement | null>(null);

  const pdfDocRef = useRef<PdfDocument | null>(null);
  const loadingTaskRef = useRef<PdfLoadingTask | null>(null);
  const renderTaskRef = useRef<PdfRenderTask | null>(null);
  const textLayerInstanceRef = useRef<InstanceType<typeof pdfjsLib.TextLayer> | null>(null);
  const docTokenRef = useRef(0);
  const renderTokenRef = useRef(0);
  const searchTokenRef = useRef(0);
  const pageTextCacheRef = useRef<Map<number, string>>(new Map());
  const onPageChangeRef = useRef(onPageChange);
  onPageChangeRef.current = onPageChange;

  const [reloadNonce, setReloadNonce] = useState(0);
  const [docStatus, setDocStatus] = useState<'idle' | 'loading' | 'ready' | 'error' | 'unavailable'>(
    () => (unavailableReason || source === null || source === undefined ? 'unavailable' : 'loading'),
  );
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [numPages, setNumPages] = useState(0);
  const [currentPage, setCurrentPage] = useState(() => Math.max(1, Math.trunc(initialPage)));
  const [pageInput, setPageInput] = useState(() => String(Math.max(1, Math.trunc(initialPage))));
  const [pageRendering, setPageRendering] = useState(false);

  const [fitWidth, setFitWidth] = useState(true);
  const [zoom, setZoom] = useState(1);
  const [stageWidth, setStageWidth] = useState(0);
  const [basePageWidth, setBasePageWidth] = useState(0);

  const [outline, setOutline] = useState<readonly OutlineNode[]>([]);
  const [outlineOpen, setOutlineOpen] = useState(false);

  const [isNativeFullscreen, setIsNativeFullscreen] = useState(false);
  const [isFallbackFullscreen, setIsFallbackFullscreen] = useState(false);
  const [dimmed, setDimmed] = useState<boolean>(readStoredPdfDim);

  const handleToggleDim = useCallback(() => {
    setDimmed((prev) => {
      const next = !prev;
      writeStoredPdfDim(next);
      return next;
    });
  }, []);

  const [searchOpen, setSearchOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [searching, setSearching] = useState(false);
  const [searchMatches, setSearchMatches] = useState<readonly SearchMatch[]>([]);
  const [activeMatchIdx, setActiveMatchIdx] = useState(-1);
  const [isScannedPdf, setIsScannedPdf] = useState(false);
  const [textLayerRenderVersion, setTextLayerRenderVersion] = useState(0);

  const [binaryObjectUrl, setBinaryObjectUrl] = useState<string | null>(null);

  const isFullscreen = isNativeFullscreen || isFallbackFullscreen;

  // Manage local binary ObjectURL cleanly so it is ALWAYS revoked on unmount/source change (REG-019)
  useEffect(() => {
    if (
      !allowDownload ||
      unavailableReason ||
      !source ||
      typeof source === 'string' ||
      (downloadUrl && openNewTabUrl)
    ) {
      setBinaryObjectUrl(null);
      return;
    }

    let blob: Blob;
    if (source instanceof Blob) {
      blob = source.type === 'application/pdf' ? source : new Blob([source], { type: 'application/pdf' });
    } else if (source instanceof Uint8Array) {
      blob = new Blob([source.slice()], { type: 'application/pdf' });
    } else {
      blob = new Blob([source.slice(0)], { type: 'application/pdf' });
    }

    const url = URL.createObjectURL(blob);
    setBinaryObjectUrl(url);
    return () => {
      URL.revokeObjectURL(url);
    };
  }, [source, allowDownload, unavailableReason, downloadUrl, openNewTabUrl]);

  const effectiveDownloadUrl = useMemo(() => {
    if (!allowDownload || unavailableReason) return undefined;
    if (downloadUrl) return downloadUrl;
    if (typeof source === 'string') return source;
    return binaryObjectUrl ?? undefined;
  }, [allowDownload, unavailableReason, downloadUrl, source, binaryObjectUrl]);

  const effectiveOpenTabUrl = useMemo(() => {
    if (unavailableReason) return undefined;
    if (openNewTabUrl) return openNewTabUrl;
    if (typeof source === 'string') return source;
    return allowDownload ? (binaryObjectUrl ?? undefined) : undefined;
  }, [unavailableReason, openNewTabUrl, source, allowDownload, binaryObjectUrl]);

  const effectiveFilename = useMemo(() => {
    if (filename) return filename.endsWith('.pdf') ? filename : `${filename}.pdf`;
    const safe = title
      .normalize('NFC')
      .replace(/[\\/:*?"<>|]+/g, '-')
      .trim();
    return `${safe || 'document'}.pdf`;
  }, [filename, title]);

  // Observe available stage width for crisp Fit Width calculation
  useEffect(() => {
    const el = stageRef.current;
    if (!el) return;

    const updateWidth = () => {
      const next = Math.max(0, el.clientWidth - 32);
      setStageWidth((prev) => (Math.abs(prev - next) >= 2 ? next : prev));
    };

    updateWidth();
    if (typeof ResizeObserver === 'function') {
      const ro = new ResizeObserver(updateWidth);
      ro.observe(el);
      return () => ro.disconnect();
    }
    window.addEventListener('resize', updateWidth);
    return () => window.removeEventListener('resize', updateWidth);
  }, [outlineOpen, isFullscreen, docStatus]);

  // Track native Fullscreen API changes
  useEffect(() => {
    const onFsChange = () => {
      setIsNativeFullscreen(document.fullscreenElement === rootRef.current);
    };
    document.addEventListener('fullscreenchange', onFsChange);
    return () => document.removeEventListener('fullscreenchange', onFsChange);
  }, []);

  // Body scroll lock for CSS fallback fullscreen (REG-006)
  useEffect(() => {
    if (!isFallbackFullscreen) return;
    const release = acquireBodyScrollLock();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        setIsFallbackFullscreen(false);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => {
      window.removeEventListener('keydown', onKey);
      release();
    };
  }, [isFallbackFullscreen]);

  // Sync external initialPage / explicit pageJumpNonce updates without reloading the same PDF document
  useEffect(() => {
    if (docStatus !== 'ready' || numPages <= 0) return;
    const next = clampPage(initialPage, numPages);
    setCurrentPage(next);
    setPageInput(String(next));
    onPageChangeRef.current?.(next, numPages);
  }, [initialPage, pageJumpNonce, docStatus, numPages]);

  // Load PDF document with strict stale-async & destroy cleanup (REG-003 + REG-019)
  useEffect(() => {
    docTokenRef.current += 1;
    const myToken = docTokenRef.current;
    searchTokenRef.current += 1;
    renderTokenRef.current += 1;
    let cancelled = false;

    const teardownActive = () => {
      if (renderTaskRef.current) {
        try {
          renderTaskRef.current.cancel();
        } catch {
          // ignore
        }
        renderTaskRef.current = null;
      }
      if (textLayerInstanceRef.current) {
        try {
          textLayerInstanceRef.current.cancel();
        } catch {
          // ignore
        }
        textLayerInstanceRef.current = null;
      }
      let destroyedTask: PdfLoadingTask | null = null;
      if (pdfDocRef.current) {
        const doc = pdfDocRef.current;
        pdfDocRef.current = null;
        if (loadingTaskRef.current && loadingTaskRef.current === doc.loadingTask) {
          loadingTaskRef.current = null;
        }
        destroyPdfDocument(doc, null);
        destroyedTask = doc.loadingTask;
      }
      if (loadingTaskRef.current && loadingTaskRef.current !== destroyedTask) {
        const lt = loadingTaskRef.current;
        loadingTaskRef.current = null;
        void lt.destroy().catch(() => undefined);
      }
      const canvas = canvasRef.current;
      if (canvas) {
        canvas.width = 0;
        canvas.height = 0;
      }
      if (textLayerRef.current) {
        textLayerRef.current.replaceChildren();
      }
      pageTextCacheRef.current.clear();
    };

    teardownActive();
    setOutline([]);
    setOutlineOpen(false);
    setSearchMatches([]);
    setActiveMatchIdx(-1);
    setIsScannedPdf(false);
    setErrorMessage(null);
    setBasePageWidth(0);

    if (unavailableReason || source === null || source === undefined) {
      setDocStatus('unavailable');
      setNumPages(0);
      return teardownActive;
    }

    setDocStatus('loading');

    const load = async () => {
      try {
        ensurePdfWorker();
        let loadingTask: PdfLoadingTask;

        if (typeof source === 'string') {
          loadingTask = pdfjsLib.getDocument({
            url: source,
            rangeChunkSize: 65536,
          });
        } else if (source instanceof Blob) {
          const buf = await source.arrayBuffer();
          if (cancelled || docTokenRef.current !== myToken) return;
          loadingTask = pdfjsLib.getDocument({ data: new Uint8Array(buf) });
        } else if (source instanceof Uint8Array) {
          loadingTask = pdfjsLib.getDocument({ data: source.slice() });
        } else {
          loadingTask = pdfjsLib.getDocument({ data: new Uint8Array(source.slice(0)) });
        }

        loadingTaskRef.current = loadingTask;
        const pdfDoc = await loadingTask.promise;

        if (cancelled || docTokenRef.current !== myToken) {
          destroyPdfDocument(pdfDoc, loadingTaskRef.current === loadingTask ? null : loadingTask);
          return;
        }

        pdfDocRef.current = pdfDoc;
        const total = pdfDoc.numPages;
        const startPage = clampPage(initialPage, total);
        setNumPages(total);
        setCurrentPage(startPage);
        setPageInput(String(startPage));
        setDocStatus('ready');
        onPageChangeRef.current?.(startPage, total);

        // Fetch optional outline non-blockingly
        try {
          const rawOutline = await pdfDoc.getOutline();
          if (!cancelled && docTokenRef.current === myToken && rawOutline && rawOutline.length > 0) {
            setOutline(mapOutlineItems(rawOutline));
          }
        } catch {
          // Outline is optional; ignore errors cleanly.
        }
      } catch (err) {
        if (cancelled || docTokenRef.current !== myToken || isCancellationError(err)) {
          return;
        }
        const msg =
          err instanceof Error && err.message
            ? err.message
            : 'Không thể tải hoặc giải mã tệp PDF.';
        setErrorMessage(msg);
        setDocStatus('error');
      }
    };

    void load();

    return () => {
      cancelled = true;
      docTokenRef.current += 1;
      teardownActive();
    };
    // initialPage intentionally read on document load; subsequent updates handled by dedicated effect.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [source, unavailableReason, reloadNonce]);

  const effectiveScale = useMemo(() => {
    if (fitWidth && stageWidth > 0 && basePageWidth > 0) {
      return clampZoom(stageWidth / basePageWidth);
    }
    return clampZoom(zoom);
  }, [fitWidth, stageWidth, basePageWidth, zoom]);

  // Render active page canvas + PDF.js v5 TextLayer with strict cancellation (REG-003)
  useEffect(() => {
    if (docStatus !== 'ready') return;
    const pdfDoc = pdfDocRef.current;
    const canvas = canvasRef.current;
    if (!pdfDoc || !canvas || numPages <= 0) return;

    renderTokenRef.current += 1;
    const myRenderToken = renderTokenRef.current;
    let cancelled = false;

    if (renderTaskRef.current) {
      try {
        renderTaskRef.current.cancel();
      } catch {
        // ignore
      }
      renderTaskRef.current = null;
    }
    if (textLayerInstanceRef.current) {
      try {
        textLayerInstanceRef.current.cancel();
      } catch {
        // ignore
      }
      textLayerInstanceRef.current = null;
    }

    setPageRendering(true);

    const renderPage = async () => {
      try {
        const page = await pdfDoc.getPage(currentPage);
        if (cancelled || renderTokenRef.current !== myRenderToken) return;

        const baseViewport = page.getViewport({ scale: 1 });
        if (Math.abs(baseViewport.width - basePageWidth) >= 1) {
          setBasePageWidth(baseViewport.width);
        }

        const targetScale =
          fitWidth && stageWidth > 0
            ? clampZoom(stageWidth / baseViewport.width)
            : clampZoom(zoom);

        const cssViewport = page.getViewport({ scale: targetScale });
        const dpr = Math.min(window.devicePixelRatio || 1, 2);

        canvas.width = Math.max(1, Math.floor(cssViewport.width * dpr));
        canvas.height = Math.max(1, Math.floor(cssViewport.height * dpr));
        canvas.style.width = `${cssViewport.width}px`;
        canvas.style.height = `${cssViewport.height}px`;

        const transform = dpr !== 1 ? [dpr, 0, 0, dpr, 0, 0] : undefined;
        const renderTask = page.render({
          canvas,
          viewport: cssViewport,
          transform,
        });
        renderTaskRef.current = renderTask;

        await renderTask.promise;
        if (cancelled || renderTokenRef.current !== myRenderToken) return;
        renderTaskRef.current = null;

        // Render selectable text layer for copy & in-PDF search highlighting
        const textLayerEl = textLayerRef.current;
        if (textLayerEl) {
          textLayerEl.replaceChildren();
          textLayerEl.style.setProperty('--total-scale-factor', String(cssViewport.scale));
          pdfjsLib.setLayerDimensions(textLayerEl, cssViewport);

          const textContent = await page.getTextContent();
          if (cancelled || renderTokenRef.current !== myRenderToken) return;

          if (!pageTextCacheRef.current.has(currentPage)) {
            pageTextCacheRef.current.set(
              currentPage,
              extractTextFromItems(textContent.items),
            );
          }

          const tl = new pdfjsLib.TextLayer({
            textContentSource: textContent,
            container: textLayerEl,
            viewport: cssViewport,
          });
          textLayerInstanceRef.current = tl;
          await tl.render();

          if (!cancelled && renderTokenRef.current === myRenderToken) {
            textLayerInstanceRef.current = null;
            setTextLayerRenderVersion((v) => v + 1);
          }
        }

        if (!cancelled && renderTokenRef.current === myRenderToken) {
          setPageRendering(false);
        }
      } catch (err) {
        if (cancelled || renderTokenRef.current !== myRenderToken || isCancellationError(err)) {
          return;
        }
        setPageRendering(false);
      }
    };

    void renderPage();

    return () => {
      cancelled = true;
      renderTokenRef.current += 1;
      if (renderTaskRef.current) {
        try {
          renderTaskRef.current.cancel();
        } catch {
          // ignore
        }
        renderTaskRef.current = null;
      }
      if (textLayerInstanceRef.current) {
        try {
          textLayerInstanceRef.current.cancel();
        } catch {
          // ignore
        }
        textLayerInstanceRef.current = null;
      }
    };
  }, [docStatus, numPages, currentPage, fitWidth, stageWidth, zoom, basePageWidth]);

  // Apply search highlights inside rendered TextLayer without re-rendering canvas
  const foldedQuery = useMemo(() => foldQuery(searchQuery), [searchQuery]);
  useEffect(() => {
    const el = textLayerRef.current;
    if (!el || docStatus !== 'ready') return;
    const activeMatch = activeMatchIdx >= 0 ? searchMatches[activeMatchIdx] : undefined;
    const activeOccurrence =
      activeMatch && activeMatch.page === currentPage
        ? activeMatch.occurrenceOnPage
        : -1;
    applyTextLayerHighlights(el, foldedQuery, activeOccurrence);
  }, [foldedQuery, activeMatchIdx, searchMatches, currentPage, docStatus, textLayerRenderVersion]);

  // Run cross-page text search lazily & detect scanned PDFs (no text layer)
  useEffect(() => {
    searchTokenRef.current += 1;
    const mySearchToken = searchTokenRef.current;

    if (docStatus !== 'ready' || !pdfDocRef.current || numPages <= 0) {
      setSearchMatches([]);
      setActiveMatchIdx(-1);
      setSearching(false);
      return;
    }

    if (!foldedQuery) {
      setSearchMatches([]);
      setActiveMatchIdx(-1);
      setSearching(false);
      return;
    }

    let cancelled = false;
    setSearching(true);

    const timer = window.setTimeout(async () => {
      const pdfDoc = pdfDocRef.current;
      if (!pdfDoc || cancelled || searchTokenRef.current !== mySearchToken) return;

      const allMatches: SearchMatch[] = [];
      let totalChars = 0;

      for (let p = 1; p <= numPages; p += 1) {
        if (cancelled || searchTokenRef.current !== mySearchToken) return;
        let text = pageTextCacheRef.current.get(p);
        if (text === undefined) {
          try {
            const page = await pdfDoc.getPage(p);
            const tc = await page.getTextContent();
            if (cancelled || searchTokenRef.current !== mySearchToken) return;
            text = extractTextFromItems(tc.items);
            pageTextCacheRef.current.set(p, text);
          } catch {
            text = '';
          }
        }
        totalChars += text.trim().length;
        const { folded } = foldWithIndexMap(text);
        const hits = countOccurrences(folded, foldedQuery);
        for (let occ = 0; occ < hits; occ += 1) {
          allMatches.push({ page: p, occurrenceOnPage: occ });
        }
      }

      if (cancelled || searchTokenRef.current !== mySearchToken) return;

      setIsScannedPdf(totalChars < SCANNED_TOTAL_CHARS_THRESHOLD);
      setSearchMatches(allMatches);
      setSearching(false);

      if (allMatches.length > 0) {
        // Prefer first match on or after the currently viewed page
        const firstOnOrAfter = allMatches.findIndex((m) => m.page >= currentPage);
        const chosenIdx = firstOnOrAfter >= 0 ? firstOnOrAfter : 0;
        const chosen = allMatches[chosenIdx]!;
        setActiveMatchIdx(chosenIdx);
        if (chosen.page !== currentPage) {
          setCurrentPage(chosen.page);
          setPageInput(String(chosen.page));
          onPageChangeRef.current?.(chosen.page, numPages);
        }
      } else {
        setActiveMatchIdx(-1);
      }
    }, 180);

    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
    // We intentionally only re-run search when query or document changes, not on page navigation.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [foldedQuery, docStatus, numPages]);

  const goToPage = useCallback(
    (target: number) => {
      if (numPages <= 0) return;
      const clamped = clampPage(target, numPages);
      setCurrentPage(clamped);
      setPageInput(String(clamped));
      onPageChangeRef.current?.(clamped, numPages);
      if (stageRef.current) {
        stageRef.current.scrollTop = 0;
      }
    },
    [numPages],
  );

  const handlePageSubmit = (e: FormEvent) => {
    e.preventDefault();
    const parsed = Number.parseInt(pageInput.trim(), 10);
    if (Number.isNaN(parsed)) {
      setPageInput(String(currentPage));
      return;
    }
    goToPage(parsed);
  };

  const handlePageBlur = () => {
    const parsed = Number.parseInt(pageInput.trim(), 10);
    if (Number.isNaN(parsed)) {
      setPageInput(String(currentPage));
      return;
    }
    const clamped = clampPage(parsed, numPages);
    if (clamped !== currentPage) {
      goToPage(clamped);
    } else {
      setPageInput(String(clamped));
    }
  };

  const handleZoomIn = useCallback(() => {
    setFitWidth(false);
    setZoom(clampZoom(effectiveScale + ZOOM_STEP));
  }, [effectiveScale]);

  const handleZoomOut = useCallback(() => {
    setFitWidth(false);
    setZoom(clampZoom(effectiveScale - ZOOM_STEP));
  }, [effectiveScale]);

  const handleFitWidth = useCallback(() => {
    setFitWidth(true);
  }, []);

  const handleToggleFullscreen = useCallback(async () => {
    const el = rootRef.current;
    if (!el) return;

    if (isFallbackFullscreen) {
      setIsFallbackFullscreen(false);
      return;
    }

    if (document.fullscreenElement === el) {
      try {
        await document.exitFullscreen();
      } catch {
        setIsNativeFullscreen(false);
      }
      return;
    }

    if (typeof el.requestFullscreen === 'function') {
      try {
        await el.requestFullscreen();
        return;
      } catch {
        // Fall through to CSS full-viewport overlay (e.g. iOS Safari / restricted WebView).
      }
    }
    setIsFallbackFullscreen(true);
  }, [isFallbackFullscreen]);

  const openSearchBar = useCallback(() => {
    setSearchOpen(true);
    window.requestAnimationFrame(() => {
      searchInputRef.current?.focus();
      searchInputRef.current?.select();
    });
  }, []);

  const closeSearchBar = useCallback(() => {
    setSearchOpen(false);
    setSearchQuery('');
    setSearchMatches([]);
    setActiveMatchIdx(-1);
  }, []);

  const stepMatch = useCallback(
    (delta: 1 | -1) => {
      if (searchMatches.length === 0) return;
      const nextIdx =
        activeMatchIdx < 0
          ? 0
          : (activeMatchIdx + delta + searchMatches.length) % searchMatches.length;
      const target = searchMatches[nextIdx]!;
      setActiveMatchIdx(nextIdx);
      if (target.page !== currentPage) {
        setCurrentPage(target.page);
        setPageInput(String(target.page));
        onPageChangeRef.current?.(target.page, numPages);
      }
    },
    [searchMatches, activeMatchIdx, currentPage, numPages],
  );

  const handleOutlineClick = useCallback(
    async (node: OutlineNode) => {
      const pdfDoc = pdfDocRef.current;
      const myToken = docTokenRef.current;
      if (!pdfDoc || !node.dest) return;
      try {
        const resolvedDest =
          typeof node.dest === 'string'
            ? await pdfDoc.getDestination(node.dest)
            : node.dest;
        if (!Array.isArray(resolvedDest) || docTokenRef.current !== myToken) return;
        const ref = resolvedDest[0];
        if (typeof ref === 'number') {
          goToPage(ref + 1);
          return;
        }
        if (ref && typeof ref === 'object') {
          const idx = await pdfDoc.getPageIndex(ref as Parameters<PdfDocument['getPageIndex']>[0]);
          if (docTokenRef.current === myToken) {
            goToPage(idx + 1);
          }
        }
      } catch {
        // Ignore invalid bookmark destinations cleanly.
      }
    },
    [goToPage],
  );

  const handleRootKeyDown = (e: ReactKeyboardEvent<HTMLDivElement>) => {
    const consumeKey = () => {
      e.preventDefault();
      e.stopPropagation();
      e.nativeEvent.stopPropagation();
    };

    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'f') {
      if (docStatus === 'ready') {
        consumeKey();
        openSearchBar();
      }
      return;
    }

    if (e.key === 'Escape' && searchOpen) {
      consumeKey();
      closeSearchBar();
      return;
    }

    if (isEditableElement(e.target)) return;

    if (docStatus !== 'ready') return;
    if (e.key === 'ArrowLeft' || e.key === 'PageUp') {
      consumeKey();
      goToPage(currentPage - 1);
    } else if (e.key === 'ArrowRight' || e.key === 'PageDown') {
      consumeKey();
      goToPage(currentPage + 1);
    } else if (e.key === '+' || e.key === '=') {
      consumeKey();
      handleZoomIn();
    } else if (e.key === '-') {
      consumeKey();
      handleZoomOut();
    } else if (e.key === '0') {
      consumeKey();
      handleFitWidth();
    }
  };

  const renderOutlineTree = (nodes: readonly OutlineNode[], depth = 0) => (
    <ul className="es-pdf-outline__list" style={depth > 0 ? { paddingLeft: '0.75rem' } : undefined}>
      {nodes.map((node) => (
        <li key={node.id} className="es-pdf-outline__item">
          <button
            type="button"
            className="es-pdf-outline__btn"
            onClick={() => void handleOutlineClick(node)}
            title={node.title}
          >
            {node.title}
          </button>
          {node.items.length > 0 && renderOutlineTree(node.items, depth + 1)}
        </li>
      ))}
    </ul>
  );

  const zoomPercent = Math.round(effectiveScale * 100);

  return (
    <section
      ref={rootRef}
      tabIndex={-1}
      onKeyDown={handleRootKeyDown}
      aria-label={`Trình xem PDF: ${title}`}
      className={[
        'es-pdf',
        compact ? 'es-pdf--compact' : '',
        dimmed ? 'es-pdf--dimmed' : '',
        isFallbackFullscreen ? 'es-pdf--fullscreen-fallback' : '',
        isNativeFullscreen ? 'es-pdf--fullscreen-native' : '',
        className ?? '',
      ]
        .filter(Boolean)
        .join(' ')}
    >
      {/* Fixed Toolbar (never shrinks inside flex column — REG-001) */}
      <header className="es-pdf__toolbar no-print">
        <div className="es-pdf__toolbar-left">
          {onReturn && (
            <button
              type="button"
              className="es-btn es-btn--secondary es-btn--sm es-pdf__return-btn"
              onClick={onReturn}
              aria-label={returnAriaLabel ?? returnLabel}
              title={returnAriaLabel ?? returnLabel}
            >
              <ArrowLeft size={15} strokeWidth={2} aria-hidden="true" />
              <span>{returnLabel}</span>
            </button>
          )}
          {outline.length > 0 && docStatus === 'ready' && (
            <button
              type="button"
              className={[
                'es-btn',
                outlineOpen ? 'es-btn--tint' : 'es-btn--ghost',
                'es-btn--sm',
                'es-btn--icon',
              ].join(' ')}
              onClick={() => setOutlineOpen((o) => !o)}
              aria-expanded={outlineOpen}
              aria-label="Bật/tắt mục lục tài liệu"
              title="Mục lục tài liệu"
            >
              <ListTree size={16} strokeWidth={2} aria-hidden="true" />
            </button>
          )}
          <div className="es-pdf__title-wrap">
            <TitleHeading className="es-pdf__title" title={title}>
              {title}
            </TitleHeading>
            {subtitle && (
              <div className="es-pdf__meta">
                <span className="es-pdf__subtitle">{subtitle}</span>
              </div>
            )}
          </div>
        </div>

        <div className="es-pdf__toolbar-controls">
          {docStatus === 'ready' && (
            <>
              {/* Page navigation */}
              <div className="es-pdf__group" role="group" aria-label="Điều hướng trang">
                <button
                  type="button"
                  className="es-btn es-btn--ghost es-btn--sm es-btn--icon"
                  onClick={() => goToPage(currentPage - 1)}
                  disabled={currentPage <= 1}
                  aria-label="Trang trước"
                  title="Trang trước (←)"
                >
                  <ChevronLeft size={16} strokeWidth={2} aria-hidden="true" />
                </button>
                <form className="es-pdf__page-form" onSubmit={handlePageSubmit}>
                  <label htmlFor={pageInputId} className="es-sr-only">
                    Số trang hiện tại
                  </label>
                  <input
                    id={pageInputId}
                    type="text"
                    inputMode="numeric"
                    pattern="[0-9]*"
                    className="es-pdf__page-input"
                    value={pageInput}
                    onChange={(e) => setPageInput(e.target.value)}
                    onBlur={handlePageBlur}
                    aria-label={`Trang ${currentPage} trên ${numPages}`}
                  />
                  <span className="es-pdf__page-total">/ {numPages}</span>
                </form>
                <button
                  type="button"
                  className="es-btn es-btn--ghost es-btn--sm es-btn--icon"
                  onClick={() => goToPage(currentPage + 1)}
                  disabled={currentPage >= numPages}
                  aria-label="Trang sau"
                  title="Trang sau (→)"
                >
                  <ChevronRight size={16} strokeWidth={2} aria-hidden="true" />
                </button>
              </div>

              {/* Search toggle */}
              <button
                type="button"
                className={[
                  'es-btn',
                  searchOpen ? 'es-btn--tint' : 'es-btn--ghost',
                  'es-btn--sm',
                  'es-btn--icon',
                ].join(' ')}
                onClick={() => (searchOpen ? closeSearchBar() : openSearchBar())}
                aria-expanded={searchOpen}
                aria-label="Tìm kiếm chữ trong PDF (Ctrl+F)"
                title="Tìm trong PDF (Ctrl+F)"
              >
                <Search size={15} strokeWidth={2} aria-hidden="true" />
              </button>

              {/* Zoom controls */}
              <div className="es-pdf__group" role="group" aria-label="Thu phóng">
                <button
                  type="button"
                  className="es-btn es-btn--ghost es-btn--sm es-btn--icon"
                  onClick={handleZoomOut}
                  disabled={effectiveScale <= MIN_ZOOM}
                  aria-label="Thu nhỏ"
                  title="Thu nhỏ (-)"
                >
                  <ZoomOut size={15} strokeWidth={2} aria-hidden="true" />
                </button>
                <button
                  type="button"
                  className={[
                    'es-btn',
                    fitWidth ? 'es-btn--tint' : 'es-btn--ghost',
                    'es-btn--sm',
                    'es-pdf__zoom-label',
                    'es-pdf__zoom-btn',
                  ].join(' ')}
                  onClick={handleFitWidth}
                  aria-pressed={fitWidth}
                  aria-live="polite"
                  aria-label={`Thu phóng ${zoomPercent}%, nhấn để vừa chiều rộng`}
                  title="Khớp chiều rộng (0)"
                >
                  {zoomPercent}%
                </button>
                <button
                  type="button"
                  className="es-btn es-btn--ghost es-btn--sm es-btn--icon"
                  onClick={handleZoomIn}
                  disabled={effectiveScale >= MAX_ZOOM}
                  aria-label="Phóng to"
                  title="Phóng to (+)"
                >
                  <ZoomIn size={15} strokeWidth={2} aria-hidden="true" />
                </button>
              </div>

              {/* Night-comfort dim toggle */}
              <button
                type="button"
                className={[
                  'es-btn',
                  dimmed ? 'es-btn--tint' : 'es-btn--ghost',
                  'es-btn--sm',
                  'es-pdf__dim-btn',
                ].join(' ')}
                onClick={handleToggleDim}
                aria-pressed={dimmed}
                aria-label="Làm dịu PDF"
                title={dimmed ? 'Tắt chế độ làm dịu PDF' : 'Làm dịu PDF (đỡ chói ban đêm)'}
              >
                {dimmed ? (
                  <Sun size={15} strokeWidth={2} aria-hidden="true" />
                ) : (
                  <Moon size={15} strokeWidth={2} aria-hidden="true" />
                )}
                <span className="es-pdf__dim-label">Làm dịu PDF</span>
              </button>
            </>
          )}

          {effectiveOpenTabUrl && (
            <a
              href={effectiveOpenTabUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="es-btn es-btn--ghost es-btn--sm es-btn--icon"
              aria-label="Mở PDF trong tab mới"
              title="Mở trong tab mới"
            >
              <ExternalLink size={15} strokeWidth={2} aria-hidden="true" />
            </a>
          )}

          {effectiveDownloadUrl && (
            <a
              href={effectiveDownloadUrl}
              download={effectiveFilename}
              className="es-btn es-btn--ghost es-btn--sm es-btn--icon"
              aria-label="Tải xuống tệp PDF"
              title={`Tải xuống (${effectiveFilename})`}
            >
              <Download size={15} strokeWidth={2} aria-hidden="true" />
            </a>
          )}

          {toolbarExtra}

          {docStatus === 'ready' && (
            <button
              type="button"
              className="es-btn es-btn--ghost es-btn--sm es-btn--icon"
              onClick={() => void handleToggleFullscreen()}
              aria-label={isFullscreen ? 'Thoát toàn màn hình' : 'Xem toàn màn hình'}
              title={isFullscreen ? 'Thoát toàn màn hình (Esc)' : 'Toàn màn hình'}
            >
              {isFullscreen ? (
                <Minimize2 size={15} strokeWidth={2} aria-hidden="true" />
              ) : (
                <Maximize2 size={15} strokeWidth={2} aria-hidden="true" />
              )}
            </button>
          )}

          {onClose && (
            <button
              type="button"
              className="es-btn es-btn--ghost es-btn--sm es-btn--icon"
              onClick={onClose}
              aria-label="Đóng khung tài liệu gốc"
              title="Đóng (Esc)"
            >
              <X size={16} strokeWidth={2} aria-hidden="true" />
            </button>
          )}
        </div>
      </header>

      {/* In-PDF Search Bar */}
      {searchOpen && docStatus === 'ready' && (
        <div className="es-pdf__search-bar no-print" role="search" aria-label="Tìm kiếm trong PDF">
          <div className="es-pdf__search-input-wrap">
            <Search size={14} strokeWidth={2} className="es-pdf__search-icon" aria-hidden="true" />
            <label htmlFor={searchInputId} className="es-sr-only">
              Từ khóa tìm kiếm trong PDF
            </label>
            <input
              ref={searchInputRef}
              id={searchInputId}
              type="search"
              className="es-input es-pdf__search-input"
              placeholder="Tìm chữ trong tài liệu (hỗ trợ không dấu)…"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  e.preventDefault();
                  stepMatch(e.shiftKey ? -1 : 1);
                } else if (e.key === 'Escape') {
                  e.preventDefault();
                  closeSearchBar();
                }
              }}
            />
          </div>

          <span className="es-pdf__search-count" aria-live="polite">
            {searching
              ? 'Đang tìm…'
              : foldedQuery
                ? searchMatches.length > 0
                  ? `${activeMatchIdx + 1} / ${searchMatches.length}`
                  : '0 / 0'
                : 'Nhập từ khóa'}
          </span>

          <div className="es-pdf__search-nav">
            <button
              type="button"
              className="es-btn es-btn--ghost es-btn--sm es-btn--icon"
              onClick={() => stepMatch(-1)}
              disabled={searchMatches.length === 0}
              aria-label="Kết quả trước (Shift+Enter)"
              title="Kết quả trước"
            >
              <ChevronUp size={15} strokeWidth={2} aria-hidden="true" />
            </button>
            <button
              type="button"
              className="es-btn es-btn--ghost es-btn--sm es-btn--icon"
              onClick={() => stepMatch(1)}
              disabled={searchMatches.length === 0}
              aria-label="Kết quả tiếp theo (Enter)"
              title="Kết quả tiếp theo"
            >
              <ChevronDown size={15} strokeWidth={2} aria-hidden="true" />
            </button>
            <button
              type="button"
              className="es-btn es-btn--ghost es-btn--sm es-btn--icon"
              onClick={closeSearchBar}
              aria-label="Đóng thanh tìm kiếm"
              title="Đóng tìm kiếm (Esc)"
            >
              <X size={15} strokeWidth={2} aria-hidden="true" />
            </button>
          </div>

          {isScannedPdf && foldedQuery && !searching && (
            <div className="es-pdf__scan-notice" role="status">
              <ScanText size={14} strokeWidth={2} aria-hidden="true" />
              <span>
                Tài liệu dạng ảnh scan (không có lớp văn bản) — chưa hỗ trợ tìm kiếm chữ trong PDF.
              </span>
            </div>
          )}
        </div>
      )}

      {/* Body: optional outline sidebar + scrollable viewport */}
      <div className="es-pdf__body">
        {outlineOpen && outline.length > 0 && docStatus === 'ready' && (
          <aside className="es-pdf-outline scroll-region no-print" aria-label="Mục lục tài liệu">
            <div className="es-pdf-outline__header">
              <span>Mục lục</span>
              <button
                type="button"
                className="es-btn es-btn--ghost es-btn--sm es-btn--icon"
                onClick={() => setOutlineOpen(false)}
                aria-label="Đóng mục lục"
              >
                <X size={14} strokeWidth={2} aria-hidden="true" />
              </button>
            </div>
            {renderOutlineTree(outline)}
          </aside>
        )}

        <div ref={stageRef} className="es-pdf__stage">
          {docStatus === 'unavailable' && (
            <div className="es-pdf__state" role="status">
              <FileWarning size={32} strokeWidth={1.6} className="es-pdf__state-icon" aria-hidden="true" />
              <h3 className="es-pdf__state-title">{unavailableTitle}</h3>
              {publicationStatus && (
                <div className="es-pdf__state-badge">
                  <PublicationBadge value={publicationStatus} size="md" />
                </div>
              )}
              <p className="es-pdf__state-desc">
                {unavailableReason ??
                  'Tài liệu này hiện chưa được mở trực tuyến. Bạn vẫn có thể ôn qua bài học và câu hỏi đã số hóa, hoặc tự thêm tệp PDF cá nhân ngay trên trình duyệt.'}
              </p>
              {unavailableAction}
            </div>
          )}

          {docStatus === 'loading' && (
            <LoadingSkeleton variant="pdf" label={`Đang tải tài liệu ${title}…`} />
          )}

          {docStatus === 'error' && (
            <div className="es-pdf__state es-pdf__state--error" role="alert">
              <AlertTriangle size={32} strokeWidth={1.7} className="es-pdf__state-icon" aria-hidden="true" />
              <h3 className="es-pdf__state-title">Không thể mở tệp PDF</h3>
              <p className="es-pdf__state-desc">
                {errorMessage ?? 'Đã xảy ra lỗi khi tải hoặc hiển thị tài liệu.'}
              </p>
              <div className="es-pdf__state-actions">
                <button
                  type="button"
                  className="es-btn es-btn--primary es-btn--md"
                  onClick={() => setReloadNonce((n) => n + 1)}
                >
                  <RefreshCw size={15} strokeWidth={2} aria-hidden="true" />
                  <span>Thử tải lại</span>
                </button>
                {effectiveOpenTabUrl && (
                  <a
                    href={effectiveOpenTabUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="es-btn es-btn--secondary es-btn--md"
                  >
                    <ExternalLink size={15} strokeWidth={2} aria-hidden="true" />
                    <span>Mở tab mới</span>
                  </a>
                )}
              </div>
            </div>
          )}

          <div
            className={[
              'es-pdf__page-frame',
              docStatus !== 'ready' ? 'es-pdf__page-frame--hidden' : '',
            ]
              .filter(Boolean)
              .join(' ')}
          >
            <canvas ref={canvasRef} className="es-pdf__canvas" />
            <div ref={textLayerRef} className="es-pdf-text-layer" />
            {docStatus === 'ready' &&
              isValidNormalizedBBox(highlightBox) &&
              (highlightPage === undefined || highlightPage === currentPage) && (
                <div
                  className="es-pdf__bbox-highlight"
                  data-pdf-bbox-highlight=""
                  aria-hidden="true"
                  style={{
                    left: `${highlightBox.x * 100}%`,
                    top: `${highlightBox.y * 100}%`,
                    width: `${highlightBox.w * 100}%`,
                    height: `${highlightBox.h * 100}%`,
                  }}
                />
              )}
            {pageRendering && docStatus === 'ready' && (
              <div className="es-pdf__rendering-pill" role="status" aria-live="polite">
                Đang hiển thị trang {currentPage}…
              </div>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
