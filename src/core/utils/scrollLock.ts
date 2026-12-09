/**
 * Reference-counted `document.body` scroll lock (`REG-006`).
 * Uses `data-es-scroll-locks` so nested overlays (e.g. mobile fullscreen reader
 * launching `PdfViewer` CSS fallback fullscreen) restore body overflow strictly
 * when the final active lock releases.
 */
export function acquireBodyScrollLock(): () => void {
  if (typeof document === 'undefined') return () => undefined;
  const body = document.body;
  const count = Number.parseInt(body.dataset.esScrollLocks ?? '0', 10) || 0;
  if (count === 0) {
    body.dataset.esPrevOverflow = body.style.overflow;
    body.style.overflow = 'hidden';
  }
  body.dataset.esScrollLocks = String(count + 1);

  let released = false;
  return () => {
    if (released) return;
    released = true;
    const current = Number.parseInt(body.dataset.esScrollLocks ?? '1', 10) || 1;
    const next = Math.max(0, current - 1);
    if (next === 0) {
      body.style.overflow = body.dataset.esPrevOverflow ?? '';
      delete body.dataset.esScrollLocks;
      delete body.dataset.esPrevOverflow;
    } else {
      body.dataset.esScrollLocks = String(next);
    }
  };
}
