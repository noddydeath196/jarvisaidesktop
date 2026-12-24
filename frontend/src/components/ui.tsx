import React, { useEffect } from 'react';
import { X } from 'lucide-react';

export function Panel({ title, icon, right, children, className = '', scan = false, bodyClassName = '' }: {
  title?: string;
  icon?: React.ReactNode;
  right?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
  scan?: boolean;
  bodyClassName?: string;
}) {
  return (
    <section className={`holo-panel ${scan ? 'scan' : ''} flex min-h-0 flex-col ${className}`}>
      {title && (
        <header className="panel-header shrink-0">
          <span className="flex min-w-0 items-center gap-1.5 truncate">
            <span className="title-dot" />
            {icon}
            <span className="truncate">{title}</span>
          </span>
          {right && <span className="flex shrink-0 items-center gap-1.5">{right}</span>}
        </header>
      )}
      <div className={`min-h-0 flex-1 ${bodyClassName}`}>{children}</div>
    </section>
  );
}

export function Toggle({ checked, onChange, disabled, label }: { checked: boolean; onChange: (v: boolean) => void; disabled?: boolean; label?: string }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      disabled={disabled}
      onClick={() => onChange(!checked)}
      className={`relative h-[20px] w-[40px] shrink-0 border transition-all ${checked ? 'border-cyan bg-cyan/25 shadow-glow' : 'border-cyan/25 bg-navy/70'} ${disabled ? 'opacity-40' : ''}`}
    >
      <span className={`absolute top-[2px] h-[14px] w-[14px] transition-all ${checked ? 'left-[22px] bg-cyan shadow-[0_0_10px_#00F0FF]' : 'left-[2px] bg-muted/70'}`} />
    </button>
  );
}

export function Slider({ value, min, max, step, onChange, format }: {
  value: number;
  min: number;
  max: number;
  step: number;
  onChange: (v: number) => void;
  format?: (v: number) => string;
}) {
  return (
    <div className="flex items-center gap-2">
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="h-1 w-full cursor-pointer appearance-none bg-cyan/20 accent-[#00F0FF]"
      />
      {format && <span className="w-12 shrink-0 text-right font-mono text-xs text-cyan">{format(value)}</span>}
    </div>
  );
}

export function SegBar({ value, segments = 18, warnAt = 75, critAt = 90 }: { value: number; segments?: number; warnAt?: number; critAt?: number }) {
  const filled = Math.round((Math.max(0, Math.min(100, value)) / 100) * segments);
  const cls = value >= critAt ? 'crit' : value >= warnAt ? 'warn' : '';
  return (
    <div className={`seg-bar ${cls}`}>
      {Array.from({ length: segments }).map((_, i) => (
        <span key={i} className={i < filled ? 'on' : ''} />
      ))}
    </div>
  );
}

export function Field({ label, hint, children, className = '' }: { label: string; hint?: string; children: React.ReactNode; className?: string }) {
  return (
    <label className={`block ${className}`}>
      <div className="mb-1 flex items-center justify-between gap-2">
        <span className="text-[0.72rem] uppercase tracking-wider text-muted">{label}</span>
        {hint && <span className="text-[0.66rem] text-muted/70">{hint}</span>}
      </div>
      {children}
    </label>
  );
}

export function Modal({ open, onClose, title, children, width = 'max-w-3xl', footer }: {
  open: boolean;
  onClose: () => void;
  title: string;
  children: React.ReactNode;
  width?: string;
  footer?: React.ReactNode;
}) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/65 p-3 backdrop-blur-sm" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className={`holo-panel fade-in flex max-h-[92vh] w-full ${width} flex-col`}>
        <header className="panel-header shrink-0 !py-3">
          <span className="flex items-center gap-2 text-ink">
            <span className="title-dot" />
            {title}
          </span>
          <button className="icon-btn !h-7 !w-7" onClick={onClose} aria-label="Close dialog">
            <X size={14} />
          </button>
        </header>
        <div className="scroll-area min-h-0 flex-1 p-4">{children}</div>
        {footer && <footer className="flex shrink-0 items-center justify-end gap-2 border-t border-cyan/10 px-4 py-3">{footer}</footer>}
      </div>
    </div>
  );
}

export function ConfirmDialog({ open, title, message, confirmLabel = 'Confirm', danger = false, onConfirm, onCancel, busy = false }: {
  open: boolean;
  title: string;
  message: string;
  confirmLabel?: string;
  danger?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
  busy?: boolean;
}) {
  return (
    <Modal open={open} onClose={onCancel} title={title} width="max-w-md">
      <p className="text-sm leading-relaxed text-ink/90">{message}</p>
      <div className="mt-5 flex justify-end gap-2">
        <button className="btn-ghost" onClick={onCancel} disabled={busy}>Cancel</button>
        <button className={`btn-ghost ${danger ? 'danger' : '!border-cyan !bg-cyan/20 !text-cyan'}`} onClick={onConfirm} disabled={busy}>
          {busy ? 'Working...' : confirmLabel}
        </button>
      </div>
    </Modal>
  );
}

export function StatusDot({ ok, warn, label }: { ok?: boolean; warn?: boolean; label?: string }) {
  return (
    <span className="inline-flex items-center gap-1.5 text-[0.68rem] uppercase tracking-wider">
      <span className={`inline-block h-2 w-2 rounded-full ${ok ? 'bg-success shadow-[0_0_8px_#00FFCC]' : warn ? 'bg-warning shadow-[0_0_8px_#FFB547]' : 'bg-danger shadow-[0_0_8px_#FF4567]'}`} />
      {label && <span className={ok ? 'text-success' : warn ? 'text-warning' : 'text-danger'}>{label}</span>}
    </span>
  );
}

// ---------------- formatting helpers ----------------
export function formatUptime(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds));
  const d = Math.floor(s / 86400);
  const h = Math.floor((s % 86400) / 3600);
  const m = Math.floor((s % 3600) / 60);
  if (d > 0) return `${d}d ${h}h ${m}m`;
  if (h > 0) return `${h}h ${m}m`;
  return `${m}m ${s % 60}s`;
}

export function formatBytes(bytes?: number): string {
  if (!bytes || bytes <= 0) return '0 B';
  const units = ['B', 'KB', 'MB', 'GB', 'TB'];
  const i = Math.min(units.length - 1, Math.floor(Math.log(bytes) / Math.log(1024)));
  return `${(bytes / 1024 ** i).toFixed(i >= 3 ? 2 : 1)} ${units[i]}`;
}

export function formatClockTime(iso: string): string {
  try {
    const d = new Date(iso);
    return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false });
  } catch {
    return iso;
  }
}

export function formatDateTime(iso: string): string {
  try {
    const d = new Date(iso);
    return d.toLocaleString([], { weekday: 'short', day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit', hour12: false });
  } catch {
    return iso;
  }
}

export function relativeTime(ts: number): string {
  const diff = Math.max(0, Math.floor((Date.now() - ts) / 1000));
  if (diff < 60) return `${diff}s ago`;
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
  return `${Math.floor(diff / 86400)}d ago`;
}

export const LEVEL_COLORS: Record<string, string> = {
  info: 'text-cyan',
  warn: 'text-warning',
  warning: 'text-warning',
  error: 'text-danger',
  debug: 'text-muted',
};
