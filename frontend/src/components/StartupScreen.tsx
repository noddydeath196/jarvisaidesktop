import { useEffect, useState } from 'react';
import { RefreshCw } from 'lucide-react';
import { useJarvis } from '../stores/useJarvis';

const LINES = [
  'Initialising J.A.R.V.I.S. core…',
  'Verifying local runtime components…',
  'Connecting to the local backend service…',
  'Starting real-time telemetry…',
  'Connecting to local AI engine…',
  'Bringing holographic interface online…',
];

export default function StartupScreen({ visible }: { visible: boolean }) {
  const connection = useJarvis((s) => s.connection);
  const attempt = useJarvis((s) => s.reconnectAttempt);
  const connect = useJarvis((s) => s.connect);
  const [line, setLine] = useState(0);
  const [slow, setSlow] = useState(false);

  useEffect(() => {
    if (!visible) return;
    setLine(0);
    setSlow(false);
    const lineTimer = window.setInterval(() => setLine((l) => Math.min(LINES.length - 1, l + 1)), 420);
    const slowTimer = window.setTimeout(() => setSlow(true), 6000);
    return () => {
      window.clearInterval(lineTimer);
      window.clearTimeout(slowTimer);
    };
  }, [visible]);

  if (!visible) return null;

  return (
    <div className="fixed inset-0 z-[100] flex flex-col items-center justify-center overflow-hidden bg-[#030B16]">
      <div className="app-grid" />
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_55%_55%_at_50%_50%,rgba(0,119,255,0.22),transparent_70%)]" />

      <div className="relative flex flex-col items-center px-6 text-center">
        <div className="relative mb-5 flex h-36 w-36 items-center justify-center">
          <span className="absolute inset-0 rounded-full border border-cyan/25" />
          <span className="absolute inset-[-14px] rounded-full border border-dashed border-cyan/30" style={{ animation: 'spinSlow 14s linear infinite' }} />
          <span className="absolute inset-[10px] rounded-full border border-cyan/40" style={{ animation: 'spinSlow 9s linear infinite reverse' }}>
            <span className="absolute left-1/2 top-[-3px] h-1.5 w-1.5 -translate-x-1/2 rounded-full bg-cyan shadow-[0_0_10px_#00F0FF]" />
          </span>
          <span className="absolute inset-[24px] rounded-full border border-electric/50" style={{ animation: 'spinSlow 5s linear infinite' }}>
            <span className="absolute bottom-[-3px] left-1/2 h-1.5 w-1.5 -translate-x-1/2 rounded-full bg-electric shadow-[0_0_10px_#0077FF]" />
          </span>
          <img src="./jarvis-logo.svg" alt="JARVIS logo" className="relative h-20 w-20 drop-shadow-[0_0_24px_rgba(0,240,255,0.7)]" />
        </div>

        <h1 className="font-display text-2xl font-semibold tracking-[0.42em] text-ink glow-text">J.A.R.V.I.S.</h1>
        <p className="mt-1 font-display text-[0.62rem] uppercase tracking-[0.34em] text-cyan/75">Just A Rather Very Intelligent System</p>

        <div className="mt-8 h-1 w-64 overflow-hidden bg-cyan/10 sm:w-80">
          <div className="boot-bar h-full bg-cyan shadow-[0_0_14px_#00F0FF]" />
        </div>

        <div className="mt-4 h-5 font-mono text-[0.7rem] text-muted">
          {slow && connection !== 'open' ? (
            <span className="text-warning">Waiting for the local backend{attempt > 0 ? ` (reconnect attempt ${attempt})` : ''}…</span>
          ) : (
            <span>{LINES[line]}</span>
          )}
        </div>

        {slow && connection !== 'open' && (
          <div className="mt-4 max-w-sm space-y-2 border border-warning/30 bg-warning/10 p-3 text-[0.72rem] leading-relaxed text-warning">
            <div>The JARVIS backend is taking longer than expected to respond. It may still be starting, or a firewall or security tool may be blocking the local connection.</div>
            <button type="button" className="btn-ghost !border-warning/50 !py-1 !text-[0.68rem] !text-warning" onClick={() => connect()}>
              <RefreshCw size={12} /> Retry connection
            </button>
          </div>
        )}
      </div>

      <div className="absolute bottom-4 px-4 text-center font-mono text-[0.6rem] text-muted/50">
        ClickLytics · Version 2.0.0 · Local and private by design
      </div>
    </div>
  );
}
