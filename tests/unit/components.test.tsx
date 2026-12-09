import { useState } from 'react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import {
  CollapsiblePanel,
  CollapsiblePanelReopenButton,
  type CollapsiblePanelMode,
} from '@/components/CollapsiblePanel';
import { ConfirmModal } from '@/components/ConfirmModal';
import { MathText } from '@/components/MathText';
import {
  SourceLinkChip,
  type SourceLinkRouteState,
} from '@/components/SourceLinkChip';
import {
  SourceTypeBadge,
  StatusBadge,
  VerificationBadge,
} from '@/components/StatusBadge';

afterEach(() => {
  cleanup();
  document.body.style.overflow = '';
  delete document.body.dataset.esScrollLocks;
  delete document.body.dataset.esPrevOverflow;
});

describe('MathText', () => {
  it('renders inline and display KaTeX math expressions', () => {
    const content = [
      'Với trọng số $w_{i,j}$ và điều kiện $x < y$:',
      '',
      '$$',
      'L(w) = \\frac{1}{n} \\sum_{i=1}^{n} (y_i - \\hat{y}_i)^2',
      '$$',
    ].join('\n');

    const { container } = render(<MathText text={content} />);
    const katexSpans = container.querySelectorAll('.katex');
    expect(katexSpans.length).toBeGreaterThanOrEqual(3);

    const displayRegion = container.querySelector('.math-scroll.es-math-block');
    expect(displayRegion).not.toBeNull();
    expect(displayRegion?.querySelector('.katex-display')).not.toBeNull();
  });

  it('preserves currency values ($10, $10-$20) and escaped dollars (\\$) without triggering KaTeX', () => {
    const { container } = render(
      <MathText text="Chi phí $10 mỗi giờ, khoảng $10-$20, và ký hiệu \$x\$ không phải toán." />,
    );

    expect(container.querySelector('.katex')).toBeNull();
    expect(container.textContent).toContain('$10');
    expect(container.textContent).toContain('$10-$20');
    expect(container.textContent).toContain('$x$');
  });

  it('wraps markdown pipe tables inside .table-scroll for narrow-pane overflow safety', () => {
    const tableMd = [
      '| Mô hình | Độ phức tạp | Ghi chú |',
      '| :--- | :---: | ---: |',
      '| k-NN | $O(nd)$ | Lazy learner |',
      '| Naive Bayes | $O(nd)$ | Giả định độc lập |',
    ].join('\n');

    const { container } = render(<MathText text={tableMd} />);
    const scrollWrap = container.querySelector('.table-scroll');
    expect(scrollWrap).not.toBeNull();
    const table = scrollWrap?.querySelector('table');
    expect(table).not.toBeNull();
    expect(table?.querySelectorAll('thead th')).toHaveLength(3);
    expect(table?.querySelectorAll('tbody tr')).toHaveLength(2);
    expect(table?.textContent).toContain('Lazy learner');
  });

  it('never executes or injects raw <script> or HTML tags', () => {
    const payload = '<script>window.__xss=1</script><img src="x" onerror="window.__xss=2" />';
    const { container } = render(<MathText text={payload} />);

    expect(container.querySelector('script')).toBeNull();
    expect(container.querySelector('img')).toBeNull();
    expect(container.textContent).toContain('<script>window.__xss=1</script>');
    expect(container.textContent).toContain('<img src="x" onerror="window.__xss=2" />');
  });

  it('preserves Python/pseudocode identifiers with __ and _ verbatim while keeping **bold** and *italic*', () => {
    const { container } = render(
      <MathText text="Phương thức __init__(self) và foo__bar__baz cùng max_depth_val với **đậm** và _nghiêng_." />,
    );

    expect(container.querySelector('strong')?.textContent).toBe('đậm');
    expect(container.querySelectorAll('strong')).toHaveLength(1);
    expect(container.querySelector('em')?.textContent).toBe('nghiêng');
    expect(container.querySelectorAll('em')).toHaveLength(1);
    expect(container.textContent).toContain('__init__(self)');
    expect(container.textContent).toContain('foo__bar__baz');
    expect(container.textContent).toContain('max_depth_val');
  });
});

describe('StatusBadge & SourceTypeBadge', () => {
  it('renders all 4 Vietnamese verification statuses with semantic attributes', () => {
    const { container } = render(
      <div>
        <VerificationBadge value="VERIFIED" />
        <VerificationBadge value="PROVISIONAL" />
        <VerificationBadge value="CONFLICTING" />
        <VerificationBadge value="UNVERIFIED" />
      </div>,
    );

    expect(screen.getByText('Đã xác minh')).toBeInTheDocument();
    expect(screen.getByText('Đáp án tham khảo')).toBeInTheDocument();
    expect(screen.getByText('Đáp án còn mâu thuẫn')).toBeInTheDocument();
    expect(screen.getByText('Chưa đủ dữ kiện')).toBeInTheDocument();

    expect(
      container.querySelector('[data-badge-kind="verification"][data-badge-value="VERIFIED"]'),
    ).not.toBeNull();
    expect(
      container.querySelector('[data-badge-kind="verification"][data-badge-value="CONFLICTING"]'),
    ).not.toBeNull();
  });

  it('renders SourceTypeBadge and generic StatusBadge Vietnamese labels', () => {
    render(
      <div>
        <SourceTypeBadge value="ORIGINAL_FINAL_EXAM" />
        <SourceTypeBadge value="ORIGINAL_QUIZ" />
        <SourceTypeBadge value="ORIGINAL_OTHER_SOURCE" />
        <SourceTypeBadge value="ADAPTED_SOURCE" />
        <StatusBadge kind="source" value="GENERATED_PRACTICE" />
      </div>,
    );

    expect(screen.getByText('Đề thi thật')).toBeInTheDocument();
    expect(screen.getByText('Quiz LMS')).toBeInTheDocument();
    expect(screen.getByText('Tài liệu gốc')).toBeInTheDocument();
    expect(screen.getByText('Chuyển thể')).toBeInTheDocument();
    expect(screen.getByText('Tự biên soạn')).toBeInTheDocument();
  });
});

describe('CollapsiblePanel (REG-002 decoupled visibility)', () => {
  function Harness() {
    const [mode, setMode] = useState<CollapsiblePanelMode>('expanded');
    const [storedVerdict] = useState('Chính xác: chọn đúng hàm kích hoạt sigmoid.');

    return (
      <div>
        {mode === 'closed' && (
          <CollapsiblePanelReopenButton
            label="Mở lại kết quả"
            onReopen={() => setMode('expanded')}
          />
        )}
        <CollapsiblePanel
          mode={mode}
          onModeChange={(next) => setMode(next)}
          title="Kết quả kiểm tra"
        >
          <p>{storedVerdict}</p>
        </CollapsiblePanel>
      </div>
    );
  }

  it('transitions cleanly across expanded -> collapsed -> expanded -> closed -> reopened while preserving stored outcome', () => {
    render(<Harness />);

    // Initial expanded state
    expect(screen.getByText(/sigmoid/i)).toBeInTheDocument();
    const collapseBtn = screen.getByRole('button', { name: 'Thu gọn' });
    expect(collapseBtn).toHaveAttribute('aria-expanded', 'true');

    // Collapse keeps header visible, hides body
    fireEvent.click(collapseBtn);
    expect(screen.getByText('Kết quả kiểm tra')).toBeInTheDocument();
    expect(screen.queryByText(/sigmoid/i)).not.toBeInTheDocument();
    const expandBtn = screen.getByRole('button', { name: 'Mở rộng' });
    expect(expandBtn).toHaveAttribute('aria-expanded', 'false');

    // Re-expand restores body content
    fireEvent.click(expandBtn);
    expect(screen.getByText(/sigmoid/i)).toBeInTheDocument();

    // Close unmounts panel without losing storedVerdict; reopen button appears
    fireEvent.click(screen.getByRole('button', { name: 'Đóng bảng' }));
    expect(screen.queryByText('Kết quả kiểm tra')).not.toBeInTheDocument();
    const reopenBtn = screen.getByRole('button', { name: 'Mở lại kết quả' });

    fireEvent.click(reopenBtn);
    expect(screen.getByText('Kết quả kiểm tra')).toBeInTheDocument();
    expect(screen.getByText(/sigmoid/i)).toBeInTheDocument();
  });
});

describe('ConfirmModal (REG-006 scroll lock & confirm guard)', () => {
  beforeEach(() => {
    document.body.style.overflow = 'auto';
  });

  it('closes on Escape and restores body scroll lock on unmount', () => {
    const onCancel = vi.fn();
    const onConfirm = vi.fn();

    const { unmount } = render(
      <ConfirmModal
        open={true}
        title="Xác nhận nộp bài"
        description="Còn 2 câu chưa trả lời."
        onConfirm={onConfirm}
        onCancel={onCancel}
      />,
    );

    expect(screen.getByRole('dialog')).toBeInTheDocument();
    expect(document.body.style.overflow).toBe('hidden');
    expect(document.body.dataset.esScrollLocks).toBe('1');

    fireEvent.keyDown(window, { key: 'Escape' });
    expect(onCancel).toHaveBeenCalledTimes(1);

    // Unmounting while open MUST release scroll lock and restore previous overflow
    unmount();
    expect(document.body.style.overflow).toBe('auto');
    expect(document.body.dataset.esScrollLocks).toBeUndefined();
  });

  it('enforces requireConfirmText guard before activating confirm button', () => {
    const onCancel = vi.fn();
    const onConfirm = vi.fn();

    render(
      <ConfirmModal
        open={true}
        tone="danger"
        title="Đặt lại IT3190?"
        confirmLabel="Xóa dữ liệu IT3190"
        requireConfirmText="IT3190"
        requireConfirmHint='Nhập "IT3190" để xác nhận'
        onConfirm={onConfirm}
        onCancel={onCancel}
      />,
    );

    const confirmBtn = screen.getByRole('button', { name: 'Xóa dữ liệu IT3190' });
    expect(confirmBtn).toBeDisabled();

    const input = screen.getByRole('textbox');
    fireEvent.change(input, { target: { value: 'IT3180' } });
    expect(confirmBtn).toBeDisabled();

    fireEvent.change(input, { target: { value: 'it3190' } });
    expect(confirmBtn).toBeEnabled();

    fireEvent.click(confirmBtn);
    expect(onConfirm).toHaveBeenCalledTimes(1);
  });
});

describe('SourceLinkChip', () => {
  it('builds /subject/:id/library/:materialId?page=N&returnTo=... deep link', () => {
    render(
      <MemoryRouter initialEntries={['/subject/it3190/practice']}>
        <SourceLinkChip
          subjectId="it3190"
          materialId="it3190-mat-004"
          title="Slide Ch.04 SVM"
          page={12}
          questionNumber="14"
          returnTo="/subject/it3190/practice?chapter=it3190-ch-04"
          returnLabel="Quay lại câu 14"
        />
      </MemoryRouter>,
    );

    const link = screen.getByRole('link');
    const href = link.getAttribute('href') ?? '';
    expect(href).toContain('/subject/it3190/library/it3190-mat-004?');

    const parsed = new URL(href, 'https://exam-studio.local');
    expect(parsed.pathname).toBe('/subject/it3190/library/it3190-mat-004');
    expect(parsed.searchParams.get('page')).toBe('12');
    expect(parsed.searchParams.get('returnTo')).toBe(
      '/subject/it3190/practice?chapter=it3190-ch-04',
    );
    expect(parsed.searchParams.get('returnLabel')).toBe('Quay lại câu 14');
    expect(link).toHaveTextContent('Slide Ch.04 SVM');
    expect(link).toHaveTextContent('tr. 12');
    expect(link).toHaveTextContent('Câu 14');
  });

  it('sanitizes external, protocol-relative, and backslash returnTo in both href and router location.state', () => {
    let capturedState: SourceLinkRouteState | null = null;
    function StateProbe() {
      const loc = useLocation();
      capturedState = (loc.state as SourceLinkRouteState | null) ?? null;
      return <div data-testid="dest-probe">{loc.pathname}</div>;
    }

    const { unmount } = render(
      <MemoryRouter initialEntries={['/origin']}>
        <Routes>
          <Route
            path="/origin"
            element={
              <SourceLinkChip
                subjectId="it3120"
                materialId="it3120-mat-001"
                title="Slide UML"
                page={5}
                returnTo="https://evil.com/phish"
                returnLabel="Quay lại"
              />
            }
          />
          <Route path="/subject/:subjectId/library/:materialId" element={<StateProbe />} />
        </Routes>
      </MemoryRouter>,
    );

    const firstLink = screen.getByRole('link');
    const firstHref = firstLink.getAttribute('href') ?? '';
    const firstParsed = new URL(firstHref, 'https://exam-studio.local');
    expect(firstParsed.searchParams.get('page')).toBe('5');
    expect(firstParsed.searchParams.get('returnTo')).toBeNull();
    expect(firstHref).not.toContain('evil.com');

    fireEvent.click(firstLink);
    expect(screen.getByTestId('dest-probe')).toHaveTextContent(
      '/subject/it3120/library/it3120-mat-001',
    );
    expect(capturedState).not.toBeNull();
    expect((capturedState as SourceLinkRouteState | null)?.returnTo).toBeUndefined();
    unmount();

    for (const bad of ['//evil.com/phish', '/\\evil.com']) {
      capturedState = null;
      render(
        <MemoryRouter initialEntries={['/origin']}>
          <Routes>
            <Route
              path="/origin"
              element={
                <SourceLinkChip
                  subjectId="it3120"
                  materialId="it3120-mat-001"
                  title="Slide UML"
                  page={5}
                  returnTo={bad}
                />
              }
            />
            <Route path="/subject/:subjectId/library/:materialId" element={<StateProbe />} />
          </Routes>
        </MemoryRouter>,
      );

      const link = screen.getByRole('link');
      const href = link.getAttribute('href') ?? '';
      const parsed = new URL(href, 'https://exam-studio.local');
      expect(parsed.searchParams.get('returnTo')).toBeNull();
      fireEvent.click(link);
      expect((capturedState as SourceLinkRouteState | null)?.returnTo).toBeUndefined();
      cleanup();
    }
  });
});
