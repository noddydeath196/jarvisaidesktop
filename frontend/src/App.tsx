import { useEffect, useRef, useState } from 'react';
import { Brain, Hand, Moon, Radio, WifiOff } from 'lucide-react';
import TopBar from './components/TopBar';
import BottomBar from './components/BottomBar';
import SystemVitals from './components/SystemVitals';
import HandTracking from './components/HandTracking';
import HolographicEarth from './components/HolographicEarth';
import Visualizer from './components/Visualizer';
import AssistantPanel from './components/AssistantPanel';
import ClockPanel from './components/ClockPanel';
import WeatherPanel from './components/WeatherPanel';
import SystemLog from './components/SystemLog';
import CommandCenter from './components/CommandCenter';
import SettingsCenter from './components/SettingsCenter';
import MemoryPanel from './components/MemoryPanel';
import ActivityPanel from './components/ActivityPanel';
import Onboarding from './components/Onboarding';
import StartupScreen from './components/StartupScreen';
import Toasts from './components/Toasts';
import { useJarvis, syncMicMonitor } from './stores/useJarvis';

function GlobeCore() {
  const assistantState = useJarvis((s) => s.assistantState);
  const gestureActive = useJarvis((s) => s.gestureActive);
  const gestureLabel = useJarvis((s) => s.gestureLabel);
  const sleepMode = useJarvis((s) => s.sleepMode);
  const voiceStatus = useJarvis((s) => s.voiceStatus);
  const form = useJarvis((s) => s.settings.general.form_of_address) || 'Sir';
  const weather = useJarvis((s) => s.weather);
  const labels: Record<string, { title: string; detail: string; cls: string }> = {
    idle: { title: 'STANDBY', detail: 'All systems nominal', cls: 'text-cyan' },
    listening: { title: 'LISTENING', detail: 'Speak now…', cls: 'text-success' },
    thinking: { title: 'THINKING', detail: 'Processing request…', cls: 'text-warning' },
    speaking: { title: 'SPEAKING', detail: 'Delivering response…', cls: 'text-electric' },
    error: { title: 'ATTENTION', detail: 'Check system notices', cls: 'text-danger' },
    sleeping: { title: 'SLEEPING', detail: 'Wake me when you need me', cls: 'text-muted' },
  };
  const info = labels[assistantState] || labels.idle;
  const coordLat = weather?.latitude !== undefined ? `${Math.abs(weather.latitude).toFixed(2)}°${weather.latitude >= 0 ? 'N' : 'S'}` : '51.51°N';
  const coordLon = weather?.longitude !== undefined ? `${Math.abs(weather.longitude).toFixed(2)}°${weather.longitude >= 0 ? 'E' : 'W'}` : '0.13°W';

  return (
    <>
      <div className="pointer-events-none absolute left-3 top-3 z-10 space-y-1.5">
        <div className="chip !border-cyan/35 !bg-navy/70 backdrop-blur">
          <span className={`h-1.5 w-1.5 rounded-full ${assistantState === 'listening' || assistantState === 'thinking' ? 'animate-pulse' : ''} ${info.cls.replace('text-', 'bg-')}`} />
          <span className="text-[0.62rem] tracking-[0.16em] text-ink/90">AI CORE // <span className={info.cls}>{info.title}</span></span>
        </div>
        <div className="pl-1 text-[0.62rem] text-muted/75">{info.detail}</div>
        {gestureActive && (
          <div className="chip !border-success/40 !bg-success/10 backdrop-blur !text-success">
            <Hand size={11} /> Gesture control active · {gestureLabel.replace(/_/g, ' ')}
          </div>
        )}
      </div>

      <div className="pointer-events-none absolute right-3 top-14 z-10 text-right font-mono text-[0.6rem] leading-relaxed text-muted/70">
        <div>{coordLat} · {coordLon}</div>
        <div>ALT 1.00 · ORBIT {assistantState === 'thinking' ? 'SCANNING' : 'STABLE'}</div>
        <div>{weather?.location ? weather.location.toUpperCase() : 'GLOBAL NETWORK'}</div>
      </div>

      <div className="pointer-events-none absolute inset-x-0 bottom-2 z-10 flex items-center justify-center gap-3 text-[0.6rem] uppercase tracking-[0.2em] text-muted/60">
        <span>Drag to rotate</span>
        <span className="text-cyan/50">◆</span>
        <span>Scroll to zoom</span>
        {voiceStatus.running && !sleepMode && (
          <>
            <span className="text-cyan/50">◆</span>
            <span className="flex items-center gap-1"><Radio size={10} className="text-success" /> Wake word “{useJarvis.getState().settings.voice.wake_word}”</span>
          </>
        )}
      </div>

      {sleepMode && (
        <div className="pointer-events-none absolute inset-0 z-20 flex items-center justify-center bg-[#030B16]/65 backdrop-blur-[2px]">
          <div className="holo-panel max-w-sm px-6 py-5 text-center">
            <Moon size={26} className="mx-auto mb-2 text-cyan/80" />
            <div className="font-display text-sm uppercase tracking-[0.28em] text-ink">Sleep mode</div>
            <p className="mt-2 text-[0.74rem] leading-relaxed text-muted">JARVIS is resting, {form}. Press the microphone button or the power icon above to wake him.</p>
          </div>
        </div>
      )}
    </>
  );
}

function Overview() {
  const compact = useJarvis((s) => s.compact);
  const reduced = useJarvis((s) => s.settings.appearance.reduced_motion);

  const center = (
    <div className="flex min-h-0 min-w-0 flex-col gap-3">
      <div className="holo-panel relative min-h-[240px] flex-1 overflow-hidden">
        <HolographicEarth />
        {!reduced && <Visualizer />}
        <GlobeCore />
      </div>
      <AssistantPanel />
    </div>
  );

  if (compact) {
    return <div className="fade-in grid h-full min-h-0 grid-cols-1 gap-3">{center}</div>;
  }

  return (
    <div className="fade-in grid h-full min-h-0 grid-cols-1 gap-3 overflow-y-auto lg:grid-cols-[268px_minmax(0,1fr)] xl:grid-cols-[290px_minmax(0,1fr)_304px] 2xl:grid-cols-[308px_minmax(0,1fr)_324px] lg:overflow-hidden">
      {/* Left column */}
      <div className="flex min-h-0 flex-col gap-3 max-xl:min-h-[620px]">
        <div className="shrink-0"><SystemVitals /></div>
        <HandTracking />
      </div>

      {/* Center column */}
      {center}

      {/* Right column */}
      <div className="flex min-h-0 flex-col gap-3 max-xl:col-span-2 max-xl:min-h-[520px] xl:col-auto">
        <ClockPanel />
        <WeatherPanel />
        <SystemLog />
      </div>
    </div>
  );
}

export default function App() {
  const connect = useJarvis((s) => s.connect);
  const started = useRef(false);
  const greeted = useRef(false);
  const connection = useJarvis((s) => s.connection);
  const tab = useJarvis((s) => s.tab);
  const settings = useJarvis((s) => s.settings);
  const [splashMin, setSplashMin] = useState(false);

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    connect();
    const t = window.setTimeout(() => setSplashMin(true), 2100);
    return () => window.clearTimeout(t);
  }, [connect]);

  // Apply appearance settings to the DOM and the Electron window.
  useEffect(() => {
    const a = settings.appearance;
    const root = document.documentElement;
    root.style.setProperty('--accent', a.accent_color);
    root.style.setProperty('--font-scale', String(a.font_size));
    document.body.classList.toggle('reduced-motion', a.reduced_motion);
    document.body.classList.toggle('perf-mode', a.performance_mode);
    const bridge = window.jarvis;
    if (bridge) {
      bridge.window.setOpacity(a.transparency).catch(() => undefined);
      bridge.window.setAlwaysOnTop(settings.general.always_on_top).catch(() => undefined);
      bridge.window.setFullScreen(a.fullscreen).catch(() => undefined);
    }
  }, [settings.appearance, settings.general.always_on_top]);

  // Keep the microphone analyser in sync with permissions and voice state.
  useEffect(() => {
    syncMicMonitor();
  }, [settings.privacy.microphone_permission, settings.voice.enabled, settings.voice.input_device]);

  // One-time startup greeting once connected.
  useEffect(() => {
    if (connection !== 'open' || greeted.current) return;
    const st = useJarvis.getState();
    if (!st.settings.general.setup_complete) return;
    greeted.current = true;
    if (!st.settings.general.startup_greeting) return;
    if (!st.voiceStatus.tts_available || !st.voiceStatus.voice_installed) return;
    const hour = new Date().getHours();
    const part = hour < 12 ? 'Good morning' : hour < 18 ? 'Good afternoon' : 'Good evening';
    const address = st.settings.general.user_name || st.settings.general.form_of_address || 'Sir';
    window.setTimeout(() => {
      if (useJarvis.getState().connection === 'open' && !useJarvis.getState().onboardingOpen) {
        useJarvis.getState().speakPreview(`${part}, ${address}. All systems are online and ready.`);
      }
    }, 900);
  }, [connection]);

  // Electron global push-to-talk shortcut + tray commands.
  useEffect(() => {
    const bridge = window.jarvis;
    if (!bridge) return;
    const offPtt = bridge.app.onGlobalPTT(() => useJarvis.getState().togglePtt());
    const offTray = bridge.app.onTrayCommand((cmd) => {
      const st = useJarvis.getState();
      if (cmd === 'settings') st.openSettings();
      else if (cmd === 'ptt') st.togglePtt();
      else if (cmd === 'sleep') st.toggleSleep();
      else if (cmd === 'command-center') st.setCommandCenterOpen(true);
    });
    return () => {
      offPtt?.();
      offTray?.();
    };
  }, []);

  // Keyboard shortcuts.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const st = useJarvis.getState();
      if (e.key === 'Escape') {
        if (st.commandCenterOpen) st.setCommandCenterOpen(false);
        else if (st.settingsOpen) st.closeSettings();
        return;
      }
      const mod = e.ctrlKey || e.metaKey;
      if (mod && e.shiftKey && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        st.setCommandCenterOpen(true);
      } else if (mod && e.shiftKey && e.key.toLowerCase() === 's') {
        e.preventDefault();
        st.openSettings();
      } else if (mod && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        st.setCommandCenterOpen(true);
      } else if (mod && e.key.toLowerCase() === 'm') {
        e.preventDefault();
        st.togglePtt();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const showSplash = !(splashMin && connection === 'open');

  return (
    <div className="app-bg relative h-full w-full overflow-hidden">
      <div className="app-grid" />
      <div className="app-vignette" />
      <div className="scanline-overlay pointer-events-none fixed inset-0 z-[1] opacity-25" style={{ background: 'repeating-linear-gradient(0deg, transparent 0px, transparent 2px, rgba(0,240,255,0.025) 3px, transparent 4px)' }} />

      <div className="app-frame">
        <TopBar />
        <main className="relative flex min-h-0 flex-1 flex-col px-3 pb-3 pt-3">
          {connection === 'open' ? (
            <>
              {tab === 'overview' && <Overview />}
              {tab === 'memory' && <MemoryPanel />}
              {tab === 'activity' && <ActivityPanel />}
            </>
          ) : (
            <div className="flex h-full flex-col items-center justify-center gap-3 text-center">
              <WifiOff size={32} className="text-warning/80" />
              <div className="font-display text-sm uppercase tracking-[0.2em] text-ink">Reconnecting to the local backend…</div>
              <p className="max-w-md text-[0.76rem] leading-relaxed text-muted">
                The JARVIS engine is starting or restarting. The interface reconnects automatically.
              </p>
            </div>
          )}
        </main>
        <BottomBar />
      </div>

      <CommandCenter />
      <SettingsCenter />
      <MemoryTabShortcut />
      <Onboarding />
      <Toasts />
      <StartupScreen visible={showSplash} />

      <div className="pointer-events-none fixed bottom-1 left-1/2 z-[60] -translate-x-1/2 select-none text-[0.52rem] tracking-[0.2em] text-muted/30">
        CLICKLYTICS · JARVIS 2.0.0
      </div>
    </div>
  );
}

/** Opens the memory tab when the brain icon is activated with keyboard shortcut Ctrl+Shift+B. */
function MemoryTabShortcut() {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key.toLowerCase() === 'b') {
        e.preventDefault();
        useJarvis.getState().setTab('memory');
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);
  return null;
}

export { Brain };
