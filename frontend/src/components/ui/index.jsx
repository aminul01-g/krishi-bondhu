/**
 * Shared UI primitives.
 *
 * These are the only building blocks pages should use for common patterns.
 * Keep them dependency-free and accessible: every interactive element has a
 * visible focus state, a 44px+ touch target where it is a primary action, and
 * an accessible name.
 */
/* eslint-disable react-refresh/only-export-components -- primitives and the
   tiny `cx` helper are intentionally exported from one design-system module. */
import { forwardRef, useId } from 'react';
import { ChevronDown, Loader, X } from './Icons.jsx';

export function cx(...parts) {
  return parts.filter(Boolean).join(' ');
}

/* ── Button ─────────────────────────────────────────────────────────── */

const BUTTON_VARIANTS = {
  primary: 'bg-primary text-white hover:bg-primary-light active:bg-primary-dark shadow-sm',
  secondary: 'bg-primary-50 text-primary-dark border border-primary-200 hover:bg-primary-100',
  outline: 'border border-border-strong text-text-primary bg-surface hover:bg-primary-50 hover:border-primary-300',
  ghost: 'text-text-secondary hover:bg-primary-50 hover:text-primary-dark',
  danger: 'bg-danger text-white hover:bg-danger-dark',
  accent: 'bg-accent text-text-primary hover:bg-accent-light',
};

const BUTTON_SIZES = {
  sm: 'min-h-9 px-3 text-caption gap-1.5',
  md: 'min-h-11 px-4 text-body gap-2',
  lg: 'min-h-12 px-6 text-body-lg gap-2',
};

export const Button = forwardRef(function Button(
  { variant = 'primary', size = 'md', loading = false, icon = null, fullWidth = false, className = '', children, disabled, type = 'button', ...props },
  ref,
) {
  return (
    <button
      ref={ref}
      type={type}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={cx(
        'inline-flex items-center justify-center rounded-btn font-semibold transition-colors duration-fast',
        'disabled:cursor-not-allowed disabled:opacity-50',
        BUTTON_VARIANTS[variant] || BUTTON_VARIANTS.primary,
        BUTTON_SIZES[size] || BUTTON_SIZES.md,
        fullWidth && 'w-full',
        className,
      )}
      {...props}
    >
      {loading ? <Loader size={18} /> : icon}
      {children}
    </button>
  );
});

export const IconButton = forwardRef(function IconButton(
  { label, variant = 'ghost', size = 'md', className = '', children, ...props },
  ref,
) {
  const dims = size === 'sm' ? 'h-9 w-9' : 'h-11 w-11';
  return (
    <button
      ref={ref}
      type="button"
      aria-label={label}
      title={label}
      className={cx(
        'inline-flex items-center justify-center rounded-full transition-colors duration-fast',
        'disabled:cursor-not-allowed disabled:opacity-50',
        dims,
        BUTTON_VARIANTS[variant] || BUTTON_VARIANTS.ghost,
        className,
      )}
      {...props}
    >
      {children}
    </button>
  );
});

/* ── Surfaces ───────────────────────────────────────────────────────── */

export function Card({ as: Tag = 'div', interactive = false, className = '', children, ...props }) {
  return (
    <Tag
      className={cx(
        'rounded-card border border-border bg-surface shadow-card',
        interactive && 'transition-shadow duration-base hover:shadow-elevated',
        className,
      )}
      {...props}
    >
      {children}
    </Tag>
  );
}

const BADGE_TONES = {
  neutral: 'bg-primary-50 text-text-secondary border-border',
  success: 'bg-success-light text-success-dark border-success/20',
  warning: 'bg-warning-light text-warning-dark border-warning/20',
  danger: 'bg-danger-light text-danger-dark border-danger/20',
  info: 'bg-info-light text-info-dark border-info/20',
  accent: 'bg-accent/15 text-accent-dark border-accent/30',
};

export function Badge({ tone = 'neutral', className = '', children }) {
  return (
    <span className={cx('inline-flex items-center gap-1 rounded-pill border px-2 py-0.5 text-micro font-semibold', BADGE_TONES[tone] || BADGE_TONES.neutral, className)}>
      {children}
    </span>
  );
}

/* ── Form controls ──────────────────────────────────────────────────── */

export function Field({ label, hint, error, required = false, htmlFor, children, className = '' }) {
  return (
    <div className={cx('flex flex-col gap-1.5', className)}>
      {label ? (
        <label htmlFor={htmlFor} className="text-caption font-semibold text-text-primary">
          {label}
          {required ? <span className="ml-0.5 text-danger" aria-hidden="true">*</span> : null}
        </label>
      ) : null}
      {children}
      {error ? (
        <p className="text-micro font-medium text-danger" role="alert">{error}</p>
      ) : hint ? (
        <p className="text-micro text-text-tertiary">{hint}</p>
      ) : null}
    </div>
  );
}

const CONTROL_CLASS =
  'w-full rounded-input border border-border bg-surface px-3.5 py-2.5 text-body text-text-primary ' +
  'placeholder:text-text-tertiary transition-colors duration-fast ' +
  'focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/25 ' +
  'disabled:cursor-not-allowed disabled:bg-primary-50 disabled:opacity-70';

export const Input = forwardRef(function Input({ className = '', ...props }, ref) {
  return <input ref={ref} className={cx(CONTROL_CLASS, className)} {...props} />;
});

export const Textarea = forwardRef(function Textarea({ className = '', rows = 4, ...props }, ref) {
  return <textarea ref={ref} rows={rows} className={cx(CONTROL_CLASS, 'resize-y', className)} {...props} />;
});

export const Select = forwardRef(function Select({ className = '', children, ...props }, ref) {
  return (
    <div className="relative">
      <select ref={ref} className={cx(CONTROL_CLASS, 'appearance-none pr-10', className)} {...props}>
        {children}
      </select>
      <ChevronDown size={18} className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-text-tertiary" />
    </div>
  );
});

/* ── Structure & feedback ───────────────────────────────────────────── */

export function PageHeader({ title, subtitle, action, className = '' }) {
  return (
    <header className={cx('flex items-start justify-between gap-3', className)}>
      <div className="min-w-0">
        <h1 className="truncate text-h2 text-text-primary">{title}</h1>
        {subtitle ? <p className="mt-0.5 text-caption text-text-secondary">{subtitle}</p> : null}
      </div>
      {action ? <div className="shrink-0">{action}</div> : null}
    </header>
  );
}

export function SectionHeader({ title, action, id }) {
  return (
    <div className="mb-2 flex items-center justify-between gap-3">
      <h2 id={id} className="text-h3 text-text-primary">{title}</h2>
      {action}
    </div>
  );
}

export function EmptyState({ icon = null, title, description, action }) {
  return (
    <div className="flex flex-col items-center gap-2 rounded-card border border-dashed border-border-strong bg-surface/60 px-6 py-10 text-center">
      {icon ? <div className="mb-1 text-text-tertiary" aria-hidden="true">{icon}</div> : null}
      <p className="text-body font-semibold text-text-primary">{title}</p>
      {description ? <p className="max-w-sm text-caption text-text-secondary">{description}</p> : null}
      {action ? <div className="mt-2">{action}</div> : null}
    </div>
  );
}

export function Skeleton({ className = '' }) {
  return <div className={cx('animate-pulse rounded-btn bg-border/70', className)} aria-hidden="true" />;
}

export function Spinner({ size = 20, label = 'Loading' }) {
  return <Loader size={size} role="status" aria-label={label} className="text-primary" />;
}

const ALERT_TONES = {
  info: 'border-info/25 bg-info-light text-info-dark',
  success: 'border-success/25 bg-success-light text-success-dark',
  warning: 'border-warning/25 bg-warning-light text-warning-dark',
  danger: 'border-danger/25 bg-danger-light text-danger-dark',
};

export function Alert({ tone = 'info', title, children, onDismiss, className = '' }) {
  return (
    <div role={tone === 'danger' ? 'alert' : 'status'} className={cx('flex items-start gap-2 rounded-btn border px-3.5 py-3 text-caption', ALERT_TONES[tone] || ALERT_TONES.info, className)}>
      <div className="min-w-0 flex-1">
        {title ? <p className="font-semibold">{title}</p> : null}
        {children ? <div className={title ? 'mt-0.5' : ''}>{children}</div> : null}
      </div>
      {onDismiss ? (
        <button type="button" onClick={onDismiss} aria-label="Dismiss" className="rounded-full p-1 hover:bg-black/5">
          <X size={16} />
        </button>
      ) : null}
    </div>
  );
}

export function ProgressBar({ value = 0, tone = 'primary', label }) {
  const pct = Math.max(0, Math.min(100, Number(value) || 0));
  const tones = { primary: 'bg-primary', warning: 'bg-warning', danger: 'bg-danger', accent: 'bg-accent' };
  return (
    <div
      role="progressbar"
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={Math.round(pct)}
      aria-label={label}
      className="h-2 w-full overflow-hidden rounded-pill bg-border/70"
    >
      <div className={cx('h-full rounded-pill transition-all duration-slow', tones[tone] || tones.primary)} style={{ width: `${pct}%` }} />
    </div>
  );
}

export function Stat({ label, value, hint, tone = 'default' }) {
  const tones = {
    default: 'text-text-primary',
    success: 'text-success-dark',
    warning: 'text-warning-dark',
    danger: 'text-danger-dark',
  };
  return (
    <div>
      <p className="text-micro font-semibold uppercase tracking-wide text-text-tertiary">{label}</p>
      <p className={cx('mt-0.5 text-h2 font-bold tabular-nums', tones[tone] || tones.default)}>{value}</p>
      {hint ? <p className="text-micro text-text-tertiary">{hint}</p> : null}
    </div>
  );
}

export function Tabs({ tabs, value, onChange, label = 'Sections', className = '' }) {
  const id = useId();
  return (
    <div role="tablist" aria-label={label} className={cx('flex gap-1 overflow-x-auto rounded-btn bg-primary-50 p-1', className)}>
      {tabs.map((tab) => {
        const active = tab.value === value;
        return (
          <button
            key={tab.value}
            role="tab"
            type="button"
            id={`${id}-tab-${tab.value}`}
            aria-selected={active}
            aria-controls={`${id}-panel-${tab.value}`}
            onClick={() => onChange(tab.value)}
            className={cx(
              'min-h-9 whitespace-nowrap rounded-[9px] px-3 text-caption font-semibold transition-colors duration-fast',
              active ? 'bg-surface text-primary-dark shadow-sm' : 'text-text-secondary hover:text-primary-dark',
            )}
          >
            {tab.label}
          </button>
        );
      })}
    </div>
  );
}
