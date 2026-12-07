/* eslint-disable react-refresh/only-export-components -- shared studio UI helpers + constants live together by design */
import { useCallback, useEffect, useState } from 'react';

/** Tiny data hook: fetch + reload + error state for studio pages. */
export function useStudioData(loader, deps = []) {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const reload = useCallback(async () => {
    setLoading(true);
    try {
      const result = await loader();
      setData(result);
      setError('');
    } catch (err) {
      setError(err.message || 'Failed to load');
    } finally {
      setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  useEffect(() => { reload(); }, [reload]);
  return { data, error, loading, reload, setData };
}

export function ErrorBox({ error }) {
  if (!error) return null;
  return (
    <div className="mb-4 rounded-btn border border-danger/25 bg-danger-light px-4 py-3 text-caption text-danger-dark" role="alert">
      {error}
    </div>
  );
}

export function EmptyState({ title, hint }) {
  return (
    <div className="rounded-card border border-dashed border-border-strong px-6 py-10 text-center">
      <p className="font-semibold text-text-primary">{title}</p>
      {hint && <p className="mt-1 text-caption text-text-secondary">{hint}</p>}
    </div>
  );
}

export function StatusBadge({ status }) {
  const tones = {
    ready: 'bg-success-light text-success-dark',
    completed: 'bg-success-light text-success-dark',
    ok: 'bg-success-light text-success-dark',
    published: 'bg-success-light text-success-dark',
    pending: 'bg-warning-light text-warning-dark',
    in_review: 'bg-warning-light text-warning-dark',
    processing: 'bg-info-light text-info-dark',
    running: 'bg-info-light text-info-dark',
    draft: 'bg-primary-50 text-text-secondary',
    uploaded: 'bg-primary-50 text-text-secondary',
    failed: 'bg-danger-light text-danger-dark',
    rejected: 'bg-danger-light text-danger-dark',
  };
  return (
    <span className={`inline-flex rounded-pill px-2 py-0.5 text-micro font-semibold ${tones[status] || 'bg-primary-50 text-text-secondary'}`}>
      {status}
    </span>
  );
}

export function Field({ label, children, hint }) {
  return (
    <label className="block">
      <span className="mb-1 block text-micro font-semibold uppercase tracking-wide text-text-tertiary">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-micro text-text-tertiary">{hint}</span>}
    </label>
  );
}

export const inputCls = 'w-full rounded-input border border-border bg-surface px-3.5 py-2.5 text-body text-text-primary outline-none transition-colors placeholder:text-text-tertiary focus:border-primary focus:ring-2 focus:ring-primary/25 disabled:cursor-not-allowed disabled:opacity-70';
export const btnCls = 'inline-flex items-center justify-center gap-1.5 rounded-btn bg-primary px-4 py-2 text-caption font-semibold text-white transition-colors hover:bg-primary-light disabled:cursor-not-allowed disabled:opacity-50';
export const btnGhostCls = 'inline-flex items-center justify-center gap-1.5 rounded-btn border border-border-strong bg-surface px-3 py-1.5 text-caption font-semibold text-text-primary transition-colors hover:bg-primary-50 disabled:opacity-50';
export const btnDangerCls = 'inline-flex items-center justify-center gap-1.5 rounded-btn border border-danger/30 px-3 py-1.5 text-caption font-semibold text-danger transition-colors hover:bg-danger-light disabled:opacity-50';

export function Card({ children, className = '' }) {
  return <div className={`rounded-card border border-border bg-surface p-4 shadow-card ${className}`}>{children}</div>;
}

export function PageHeader({ title, subtitle, actions }) {
  return (
    <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
      <div className="min-w-0">
        <h1 className="text-h2 text-text-primary">{title}</h1>
        {subtitle && <p className="mt-1 max-w-2xl text-caption text-text-secondary">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  );
}

/** Human-readable token usage. Providers return varying extra fields
 * (queue_time etc.) — show only the canonical counters, never a raw JSON dump. */
export function formatTokenUsage(usage) {
  if (!usage || typeof usage !== 'object') return 'tokens not reported';
  const parts = [];
  if (typeof usage.prompt_tokens === 'number') parts.push(`${usage.prompt_tokens} prompt`);
  if (typeof usage.completion_tokens === 'number') parts.push(`${usage.completion_tokens} completion`);
  if (typeof usage.total_tokens === 'number') parts.push(`${usage.total_tokens} total`);
  if (parts.length === 0) return 'tokens not reported';
  return `${parts.join(' · ')} tokens`;
}

export function parseJsonField(text, fallback, label) {
  if (!text?.trim()) return fallback;
  try {
    return JSON.parse(text);
  } catch {
    throw new Error(`${label} must be valid JSON`);
  }
}
