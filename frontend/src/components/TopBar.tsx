import { Activity, Brain, Cpu, LayoutDashboard, Maximize2, Minus, PanelTopClose, PanelTopOpen, Pin, Settings, WifiOff, X } from 'lucide-react';
import { useJarvis } from '../stores/useJarvis';
import type { TabId } from '../types';

const TABS: { id: TabId; label: string; icon: React.ReactNode }[] = [
  { id: 'overview', label: 'Overview', icon: <LayoutDashboard size={13} /> },
  { id: 'memory', label: 'Memory', icon: <Brain size={13} /> },
  { id: 'activity', label: 'Activity', icon: <Activity size={13} /> },
];

export default function TopBar() {
  const tab = useJarvis((s) => s.tab);
  const setTab = useJarvis((s) => s.setTab);
  const ai = useJarvis((s) => s.aiStatus);
  const connection = useJarvis((s) => s.connection);
  const openSettings = useJarvis((s) => s.openSettings);
  const settingsOpen = useJarvis((s) => s.settingsOpen);
  const alwaysOnTop = useJarvis((s) => s.settings.general.always_on_top);
  const compact = useJarvis((s) => s.compact);
  const updateSettings = useJarvis((s) => s.updateSettings);
  const bridge = typeof window !== 'undefined' ? window.jarvis : undefined;
  const aiOnline = ai.ollama_ok && ai.model_available;

  const toggleCompact = () => {
    const next = !compact;
    useJarvis.setState({ compact: next });
    bridge?.window.setCompact(next).catch(() => undefined);
  };

  const toggleAlwaysOnTop = () => {
    const next = !alwaysOnTop;
    useJarvis.setState((s) => ({ settings: { ...s.settings, general: { ...s.settings.general, always_on_top: next } } }));
    if (bridge) bridge.window.setAlwaysOnTop(next).catch(() => undefined);
    else useJarvis.getState().updateSettings({ general: { always_on_top: next } });
    if (bridge) useJarvis.getState().updateSettings({ general: { always_on_top: next } });
  };

  return (
    <header className="drag-region relative z-20 flex h-[54px] shrink-0 items-center justify-between gap-3 border-b border-cyan/15 bg-[#040d19]/85 px-3 backdrop-blur-md">
      {/* Brand */}
      <div className="no-drag flex min-w-0 items-center gap-2.5">
        <div className="relative h-9 w-9 shrink-0">
          <img src="./jarvis-logo.svg" alt="JARVIS logo" className="h-9 w-9 drop-shadow-[0_0_10px_rgba(0,240,255,0.5)]" draggable={false} />
          <span className="absolute inset-0 animate-ping rounded-full border border-cyan/25" style={{ animationDuration: '4s' }} />
        </div>
        <div className="min-w-0 leading-tight">
          <div className="font-display text-[0.92rem] font-semibold tracking-[0.28em] text-ink glow-text">J.A.R.V.I.S.</div>
          <div className="hidden truncate text-[0.52rem] uppercase tracking-[0.24em] text-muted xl:block">Just A Rather Very Intelligent System</div>
        </div>
      </div>

      {/* Tabs */}
      <nav className="no-drag flex items-center gap-0.5 self-end">
        {TABS.map((t) => (
          <button key={t.id} type="button" className={`tab-btn flex items-center gap-1.5 ${tab === t.id ? 'active' : ''}`} onClick={() => setTab(t.id)}>
            {t.icon}
            {t.label}
          </button>
        ))}
      </nav>

      {/* Status + window controls */}
      <div className="no-drag flex min-w-0 items-center gap-2">
        {connection !== 'open' && (
          <span className="chip !border-warning/40 !bg-warning/10 !text-warning">
            <WifiOff size={11} className="blinking" />
            {connection === 'reconnecting' ? 'Reconnecting' : 'Connecting'}
          </span>
        )}
        <button
          type="button"
          onClick={() => openSettings('ai')}
          className={`chip cursor-pointer transition-colors hover:border-cyan ${aiOnline ? '!border-success/40 !bg-success/10 !text-success' : '!border-warning/40 !bg-warning/10 !text-warning'}`}
          title={aiOnline ? 'Local AI engine connected' : ai.ollama_ok ? `Model ${ai.model} is not installed` : 'Ollama is not reachable'}
        >
          <Cpu size={11} />
          <span className="hidden sm:inline">{aiOnline ? `AI Online · ${ai.model}` : ai.ollama_ok ? 'Model missing' : 'AI Offline'}</span>
          <span className="sm:hidden">{aiOnline ? 'AI' : 'Offline'}</span>
        </button>
        <button type="button" className={`icon-btn !h-8 !w-8 ${alwaysOnTop ? 'active' : ''}`} title="Always on top" onClick={toggleAlwaysOnTop}>
          <Pin size={14} />
        </button>
        <button type="button" className={`icon-btn !h-8 !w-8 ${compact ? 'active' : ''}`} title={compact ? 'Exit compact mode' : 'Compact assistant mode'} onClick={toggleCompact}>
          {compact ? <PanelTopOpen size={14} /> : <PanelTopClose size={14} />}
        </button>
        <button type="button" className={`icon-btn !h-8 !w-8 ${settingsOpen ? 'active' : ''}`} title="Settings" onClick={() => (settingsOpen ? useJarvis.setState({ settingsOpen: false }) : openSettings())}>
          <Settings size={15} />
        </button>
        {bridge && (
          <div className="ml-1 flex items-center gap-1 border-l border-cyan/15 pl-2">
            <button type="button" className="icon-btn !h-7 !w-7 !border-transparent !bg-transparent" title="Minimize" onClick={() => bridge.window.minimize()}>
              <Minus size={14} />
            </button>
            <button type="button" className="icon-btn !h-7 !w-7 !border-transparent !bg-transparent" title="Maximize" onClick={() => bridge.window.toggleMaximize()}>
              <Maximize2 size={12} />
            </button>
            <button type="button" className="icon-btn !h-7 !w-7 !border-transparent !bg-transparent hover:!border-danger hover:!bg-danger/25 hover:!text-white" title="Close" onClick={() => bridge.window.close()}>
              <X size={15} />
            </button>
          </div>
        )}
      </div>
    </header>
  );
}
