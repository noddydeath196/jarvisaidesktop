import { AlertTriangle, CheckCircle2, Info, X, XCircle } from 'lucide-react';
import { useJarvis } from '../stores/useJarvis';

const STYLE: Record<string, string> = {
  info: 'border-cyan/35 bg-[#06192b]/95 text-ink',
  success: 'border-success/40 bg-[#041c1a]/95 text-ink',
  warn: 'border-warning/40 bg-[#1d1608]/95 text-ink',
  error: 'border-danger/45 bg-[#1f0a10]/95 text-ink',
};

const ICON: Record<string, React.ReactNode> = {
  info: <Info size={15} className="text-cyan" />,
  success: <CheckCircle2 size={15} className="text-success" />,
  warn: <AlertTriangle size={15} className="text-warning" />,
  error: <XCircle size={15} className="text-danger" />,
};

export default function Toasts() {
  const toasts = useJarvis((s) => s.toasts);
  const dismiss = useJarvis((s) => s.dismissToast);
  if (toasts.length === 0) return null;
  return (
    <div className="pointer-events-none fixed bottom-[70px] right-3 z-[80] flex w-[320px] max-w-[calc(100vw-24px)] flex-col gap-2">
      {toasts.map((t) => (
        <div key={t.id} className={`pointer-events-auto fade-in flex items-start gap-2 border px-3 py-2.5 shadow-[0_0_20px_rgba(0,0,0,0.45)] backdrop-blur ${STYLE[t.kind] || STYLE.info}`}>
          <span className="mt-0.5 shrink-0">{ICON[t.kind] || ICON.info}</span>
          <div className="min-w-0 flex-1">
            <div className="font-display text-[0.66rem] uppercase tracking-wider text-ink">{t.title}</div>
            {t.message && <div className="mt-0.5 break-words text-[0.72rem] leading-snug text-muted">{t.message}</div>}
          </div>
          <button type="button" className="shrink-0 text-muted hover:text-ink" onClick={() => dismiss(t.id)} aria-label="Dismiss">
            <X size={13} />
          </button>
        </div>
      ))}
    </div>
  );
}
