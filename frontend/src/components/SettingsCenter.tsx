import { useEffect, useRef, useState } from 'react';
import {
  AlertTriangle, Camera, CheckCircle2, Cpu, Download, Eye, FileDown, FileText, FolderOpen, Gauge, HardDrive,
  Info, Loader2, Mic, Palette, RefreshCw, RotateCcw, Save, Settings2, Shield, SlidersHorizontal, Speaker,
  Stethoscope, Trash2, Volume2, Wrench, XCircle, Play,
} from 'lucide-react';
import { ConfirmDialog, Field, Modal, Slider, StatusDot, Toggle, formatBytes } from './ui';
import { api } from '../services/api';
import { useJarvis } from '../stores/useJarvis';

const SECTIONS = [
  { id: 'general', label: 'General', icon: <Settings2 size={14} /> },
  { id: 'ai', label: 'Artificial Intelligence', icon: <Cpu size={14} /> },
  { id: 'voice', label: 'Voice', icon: <Mic size={14} /> },
  { id: 'camera', label: 'Camera', icon: <Camera size={14} /> },
  { id: 'appearance', label: 'Appearance', icon: <Palette size={14} /> },
  { id: 'privacy', label: 'Privacy & Security', icon: <Shield size={14} /> },
  { id: 'diagnostics', label: 'Diagnostics & Advanced', icon: <Stethoscope size={14} /> },
];

function SettingSlider({ value, min, max, step, onCommit, format }: { value: number; min: number; max: number; step: number; onCommit: (v: number) => void; format?: (v: number) => string }) {
  const [v, setV] = useState(value);
  useEffect(() => setV(value), [value]);
  return (
    <div
      onPointerUp={() => { if (v !== value) onCommit(v); }}
      onKeyUp={() => { if (v !== value) onCommit(v); }}
      onBlur={() => { if (v !== value) onCommit(v); }}
    >
      <Slider value={v} min={min} max={max} step={step} onChange={setV} format={format} />
    </div>
  );
}

function Row({ label, hint, children }: { label: string; hint?: string; children: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-4 border-b border-cyan/8 py-2.5 last:border-0">
      <div className="min-w-0">
        <div className="text-[0.8rem] text-ink/95">{label}</div>
        {hint && <div className="mt-0.5 text-[0.68rem] leading-relaxed text-muted">{hint}</div>}
      </div>
      <div className="flex shrink-0 items-center gap-2">{children}</div>
    </div>
  );
}

function Card({ title, icon, children }: { title: string; icon?: React.ReactNode; children: React.ReactNode }) {
  return (
    <section className="border border-cyan/12 bg-navy/40 p-3.5">
      <h4 className="mb-2 flex items-center gap-1.5 font-display text-[0.66rem] uppercase tracking-[0.18em] text-cyan">{icon}{title}</h4>
      {children}
    </section>
  );
}

export default function SettingsCenter() {
  const open = useJarvis((s) => s.settingsOpen);
  const close = useJarvis((s) => s.closeSettings);
  const section = useJarvis((s) => s.settingsSection);
  const setSection = (id: string) => useJarvis.setState({ settingsSection: id });

  return (
    <Modal open={open} onClose={close} title="Settings Center" width="max-w-5xl">
      <div className="grid gap-4 md:grid-cols-[205px_1fr]">
        <nav className="flex flex-row flex-wrap gap-1 md:flex-col">
          {SECTIONS.map((s) => (
            <button
              key={s.id}
              type="button"
              onClick={() => setSection(s.id)}
              className={`flex items-center gap-2 border-l-2 px-3 py-2 text-left text-[0.76rem] transition-colors ${section === s.id ? 'border-cyan bg-cyan/10 text-cyan' : 'border-transparent text-muted hover:bg-cyan/5 hover:text-ink'}`}
            >
              {s.icon}
              {s.label}
            </button>
          ))}
        </nav>
        <div className="min-w-0">
          {section === 'general' && <GeneralTab />}
          {section === 'ai' && <AiTab />}
          {section === 'voice' && <VoiceTab />}
          {section === 'camera' && <CameraTab />}
          {section === 'appearance' && <AppearanceTab />}
          {section === 'privacy' && <PrivacyTab />}
          {section === 'diagnostics' && <DiagnosticsTab />}
        </div>
      </div>
    </Modal>
  );
}

// ------------------------------------------------------------------ General
function GeneralTab() {
  const settings = useJarvis((s) => s.settings);
  const updateSettings = useJarvis((s) => s.updateSettings);
  const setOnboardingOpen = useJarvis((s) => s.setOnboardingOpen);
  const g = settings.general;
  const bridge = window.jarvis;

  const onAutostart = async (v: boolean) => {
    if (bridge) {
      try { await bridge.app.setAutostart(v); } catch { /* settings still saved */ }
    }
    await updateSettings({ general: { start_with_windows: v } });
  };

  return (
    <div className="space-y-3">
      <Card title="Profile" icon={<Settings2 size={12} />}>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="User name">
            <input className="holo-input !text-xs" defaultValue={g.user_name} placeholder="e.g. Asim" onBlur={(e) => { if (e.target.value.trim() !== g.user_name) updateSettings({ general: { user_name: e.target.value.trim() } }); }} />
          </Field>
          <Field label="Preferred form of address">
            <input className="holo-input !text-xs" defaultValue={g.form_of_address} placeholder="Sir" onBlur={(e) => { const v = e.target.value.trim() || 'Sir'; if (v !== g.form_of_address) updateSettings({ general: { form_of_address: v } }); }} />
          </Field>
          <Field label="Language" hint="English is fully supported">
            <select className="holo-input !text-xs" value={g.language} onChange={(e) => updateSettings({ general: { language: e.target.value } })}>
              <option value="en">English</option>
            </select>
          </Field>
        </div>
      </Card>
      <Card title="Startup & window" icon={<SlidersHorizontal size={12} />}>
        <Row label="Start with Windows" hint="Launch JARVIS automatically when you sign in.">
          <Toggle checked={g.start_with_windows} onChange={onAutostart} />
        </Row>
        <Row label="Minimize to system tray" hint="Closing the window keeps JARVIS running in the tray.">
          <Toggle checked={g.minimize_to_tray} onChange={(v) => updateSettings({ general: { minimize_to_tray: v } })} />
        </Row>
        <Row label="Startup greeting" hint="JARVIS greets you and briefly reports readiness after launch.">
          <Toggle checked={g.startup_greeting} onChange={(v) => updateSettings({ general: { startup_greeting: v } })} />
        </Row>
        <Row label="Always on top" hint="Keep the JARVIS window above other windows.">
          <Toggle checked={g.always_on_top} onChange={(v) => updateSettings({ general: { always_on_top: v } })} />
        </Row>
        <Row label="Setup wizard" hint="Re-run the first-run configuration at any time. Your memories and settings are kept.">
          <button type="button" className="btn-ghost !py-1.5 !text-[0.7rem]" onClick={() => { useJarvis.setState({ settingsOpen: false }); setOnboardingOpen(true); }}>
            <Wrench size={12} /> Open setup wizard
          </button>
        </Row>
      </Card>
    </div>
  );
}

// ------------------------------------------------------------------ AI
function AiTab() {
  const settings = useJarvis((s) => s.settings);
  const ai = useJarvis((s) => s.aiStatus);
  const download = useJarvis((s) => s.modelDownload);
  const updateSettings = useJarvis((s) => s.updateSettings);
  const refreshAi = useJarvis((s) => s.refreshAi);
  const refreshStatus = useJarvis((s) => s.refreshStatus);
  const pullModel = useJarvis((s) => s.pullModel);
  const selectModel = useJarvis((s) => s.selectModel);
  const pushToast = useJarvis((s) => s.pushToast);
  const [customModel, setCustomModel] = useState(settings.ai.model);
  const [busy, setBusy] = useState<string | null>(null);
  const [speed, setSpeed] = useState(0);
  const lastSample = useRef<{ t: number; c: number }>({ t: 0, c: 0 });
  const cfg = settings.ai;
  const installedNames = ai.models.map((m) => m.name);

  useEffect(() => {
    refreshAi();
    refreshStatus();
  }, [refreshAi, refreshStatus]);

  useEffect(() => {
    if (!download.active || !download.completed) {
      setSpeed(0);
      lastSample.current = { t: 0, c: 0 };
      return;
    }
    const now = Date.now();
    const prev = lastSample.current;
    if (prev.t && now > prev.t && download.completed >= prev.c) {
      setSpeed(((download.completed - prev.c) / ((now - prev.t) / 1000)));
    }
    lastSample.current = { t: now, c: download.completed };
  }, [download.completed, download.active]);

  const restartEngine = async () => {
    setBusy('restart');
    try {
      await api('/api/ai/restart', { body: {} });
      await refreshAi();
      await refreshStatus();
      pushToast('success', 'AI engine', 'Connection to Ollama was refreshed.');
    } catch (err) {
      pushToast('error', 'AI engine', err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(null);
    }
  };

  const preload = async () => {
    setBusy('preload');
    try {
      const r = await api<{ success: boolean; error?: string }>('/api/ai/preload', { body: {} });
      pushToast(r.success ? 'success' : 'warn', 'Model preload', r.success ? `${cfg.model} is loaded and ready for fast answers.` : r.error || 'Could not preload the model.');
    } catch (err) {
      pushToast('error', 'Model preload', err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="space-y-3">
      <Card title="Ollama connection" icon={<Cpu size={12} />}>
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
          <StatusDot ok={ai.ollama_ok} warn={false} label={ai.ollama_ok ? `Connected${ai.ollama_version ? ` · v${ai.ollama_version}` : ''}` : 'Offline'} />
          <div className="flex gap-1.5">
            <button type="button" className="btn-ghost !py-1.5 !text-[0.7rem]" onClick={() => { refreshAi(); refreshStatus(); }}><RefreshCw size={12} /> Refresh</button>
            <button type="button" className="btn-ghost !py-1.5 !text-[0.7rem]" disabled={busy === 'restart'} onClick={restartEngine}><RotateCcw size={12} /> {busy === 'restart' ? 'Restarting…' : 'Restart AI engine'}</button>
          </div>
        </div>
        {!ai.ollama_ok && (
          <div className="mb-2 border border-warning/30 bg-warning/10 p-2.5 text-[0.72rem] leading-relaxed text-warning">
            Ollama is not reachable at {ai.ollama_url}. Install Ollama from <span className="font-mono">ollama.com/download</span>, start it, then press Refresh. JARVIS can start Ollama automatically when it is installed.
            <div className="mt-2 flex flex-wrap gap-1.5">
              <button type="button" className="btn-ghost !border-warning/50 !py-1 !text-[0.68rem] !text-warning" onClick={() => api('/api/setup/start-ollama', { body: {} }).then(() => refreshAi()).catch(() => undefined)}>Try to start Ollama</button>
              <button type="button" className="btn-ghost !border-warning/50 !py-1 !text-[0.68rem] !text-warning" onClick={() => api('/api/setup/open-ollama-download', { body: {} }).catch(() => undefined)}>Open Ollama download page</button>
            </div>
          </div>
        )}
        <Row label="Ollama server URL" hint="Local loopback only. Remote addresses are rejected for your privacy.">
          <input className="holo-input !w-[220px] !py-1.5 !text-xs" defaultValue={cfg.ollama_url} onBlur={(e) => { if (e.target.value.trim() && e.target.value.trim() !== cfg.ollama_url) updateSettings({ ai: { ollama_url: e.target.value.trim() } }); }} />
        </Row>
        <Row label="Start Ollama automatically" hint="If Ollama is installed but not running, JARVIS tries to start it.">
          <Toggle checked={cfg.auto_start_ollama} onChange={(v) => updateSettings({ ai: { auto_start_ollama: v } })} />
        </Row>
      </Card>

      <Card title="Models" icon={<HardDrive size={12} />}>
        <div className="mb-2 text-[0.72rem] text-muted">
          Default model: <span className="font-mono text-cyan">qwen3.5:4b</span>. It runs locally and keeps your conversations private.
        </div>
        {ai.ollama_ok && ai.models.length === 0 && (
          <div className="mb-2 border border-warning/30 bg-warning/10 p-2 text-[0.72rem] text-warning">No models are installed yet. Download the default model below.</div>
        )}
        <ul className="mb-3 space-y-1.5">
          {ai.models.map((m) => {
            const selected = m.name === cfg.model;
            return (
              <li key={m.name} className={`flex items-center justify-between gap-2 border px-2.5 py-1.5 text-xs ${selected ? 'border-cyan/45 bg-cyan/10' : 'border-cyan/10 bg-navy/40'}`}>
                <div className="min-w-0">
                  <div className="truncate font-mono text-ink">{m.name}</div>
                  <div className="text-[0.62rem] text-muted">{[m.parameters, m.quantization, m.size ? formatBytes(m.size) : ''].filter(Boolean).join(' · ') || 'Installed'}</div>
                </div>
                {selected ? (
                  <span className="chip !border-success/40 !text-success"><CheckCircle2 size={11} /> Selected</span>
                ) : (
                  <button type="button" className="btn-ghost !py-1 !text-[0.68rem]" onClick={() => selectModel(m.name)}>Use</button>
                )}
              </li>
            );
          })}
        </ul>
        <div className="grid gap-2 sm:grid-cols-[1fr_auto_auto]">
          <input className="holo-input !py-1.5 !text-xs" value={customModel} onChange={(e) => setCustomModel(e.target.value)} placeholder="Model name, e.g. qwen3.5:4b" />
          <button type="button" className="btn-holo !py-1.5" disabled={download.active || !customModel.trim() || !ai.ollama_ok} onClick={() => pullModel(customModel.trim())}>
            <Download size={12} /> {installedNames.includes(customModel.trim()) ? 'Re-download' : 'Download model'}
          </button>
          <button type="button" className="btn-ghost !py-1.5 !text-[0.7rem]" disabled={busy === 'preload' || !ai.model_available} onClick={preload}>
            <Play size={12} /> {busy === 'preload' ? 'Loading…' : 'Preload'}
          </button>
        </div>
        {download.active && (
          <div className="mt-2 border border-cyan/20 bg-navy/60 p-2.5">
            <div className="mb-1 flex items-center justify-between text-[0.68rem]">
              <span className="flex items-center gap-1.5 text-cyan"><Loader2 size={12} className="animate-spin" /> {download.model} · {download.status}</span>
              <span className="font-mono text-muted">{download.percent !== undefined ? `${download.percent}%` : '…'}</span>
            </div>
            <div className="h-1.5 w-full bg-cyan/10">
              <div className="h-full bg-cyan shadow-[0_0_10px_#00F0FF] transition-all" style={{ width: `${download.percent ?? 3}%` }} />
            </div>
            <div className="mt-1 flex justify-between font-mono text-[0.62rem] text-muted">
              <span>{formatBytes(download.completed)} / {formatBytes(download.total)}</span>
              <span>{speed > 0 ? `${formatBytes(speed)}/s` : ''}</span>
            </div>
          </div>
        )}
        {download.error && <div className="mt-2 border border-danger/35 bg-danger/10 p-2 text-[0.7rem] text-danger">{download.error}</div>}
      </Card>

      <Card title="Inference" icon={<Gauge size={12} />}>
        <Field label="Model" hint="Used for conversations, complex requests and tool selection.">
          <select className="holo-input !py-1.5 !text-xs" value={cfg.model} onChange={(e) => selectModel(e.target.value)}>
            {!installedNames.includes(cfg.model) && <option value={cfg.model}>{cfg.model} (not installed)</option>}
            {installedNames.map((n) => (
              <option key={n} value={n}>{n}</option>
            ))}
          </select>
        </Field>
        <div className="mt-3 grid gap-3 sm:grid-cols-3">
          <Field label="Context length" hint="tokens">
            <select className="holo-input !py-1.5 !text-xs" value={cfg.context_size} onChange={(e) => updateSettings({ ai: { context_size: Number(e.target.value) } })}>
              {[2048, 4096, 8192, 16384].map((n) => (
                <option key={n} value={n}>{n}</option>
              ))}
            </select>
          </Field>
          <Field label="Response length" hint="max tokens">
            <select className="holo-input !py-1.5 !text-xs" value={cfg.max_tokens} onChange={(e) => updateSettings({ ai: { max_tokens: Number(e.target.value) } })}>
              {[256, 512, 768, 1024, 2048].map((n) => (
                <option key={n} value={n}>{n}</option>
              ))}
            </select>
          </Field>
          <div>
            <Field label="Temperature" hint={cfg.temperature.toFixed(2)}>
              <SettingSlider value={cfg.temperature} min={0} max={1.5} step={0.05} format={(v) => v.toFixed(2)} onCommit={(v) => updateSettings({ ai: { temperature: v } })} />
            </Field>
          </div>
        </div>
        <div className="mt-2">
          <Row label="Fast response mode" hint="Disables extended reasoning for ordinary commands so answers come quickly.">
            <Toggle checked={cfg.fast_mode} onChange={(v) => updateSettings({ ai: { fast_mode: v } })} />
          </Row>
          <Row label="Reasoning mode" hint="Allows the model to think longer for hard questions when Fast mode is off. Internal reasoning is never displayed.">
            <Toggle checked={cfg.reasoning_mode} onChange={(v) => updateSettings({ ai: { reasoning_mode: v } })} />
          </Row>
          <Row label="Keep model in memory" hint="How long Ollama keeps the model loaded between requests.">
            <select className="holo-input !w-[120px] !py-1.5 !text-xs" value={cfg.keep_alive} onChange={(e) => updateSettings({ ai: { keep_alive: e.target.value } })}>
              {['5m', '10m', '30m', '1h'].map((k) => (
                <option key={k} value={k}>{k}</option>
              ))}
            </select>
          </Row>
        </div>
        <p className="mt-2 text-[0.68rem] leading-relaxed text-muted">
          Hardware profile: {(() => { const hw = useJarvis.getState().hardwareInfo as { ram_total_gb?: number; cpu_cores?: number; tier?: string } | null; return hw ? `${hw.ram_total_gb} GB RAM, ${hw.cpu_cores} logical cores, ${hw.tier} profile` : 'not detected'; })()}. On 8 GB laptops, keep the context length at 2048–4096 for smooth performance.
        </p>
      </Card>
    </div>
  );
}

// ------------------------------------------------------------------ Voice
interface AudioDevices {
  available: boolean;
  error?: string;
  inputs: { index: number; name: string; default?: boolean }[];
  outputs: { index: number; name: string; default?: boolean }[];
}

function VoiceTab() {
  const settings = useJarvis((s) => s.settings);
  const voiceStatus = useJarvis((s) => s.voiceStatus);
  const voiceOptions = useJarvis((s) => s.voiceOptions);
  const voiceDownload = useJarvis((s) => s.voiceDownload);
  const sttDownload = useJarvis((s) => s.sttDownload);
  const micTestResult = useJarvis((s) => s.micTestResult);
  const updateSettings = useJarvis((s) => s.updateSettings);
  const toggleVoice = useJarvis((s) => s.toggleVoice);
  const downloadVoice = useJarvis((s) => s.downloadVoice);
  const downloadStt = useJarvis((s) => s.downloadStt);
  const testMic = useJarvis((s) => s.testMic);
  const testSpeaker = useJarvis((s) => s.testSpeaker);
  const speakPreview = useJarvis((s) => s.speakPreview);
  const refreshStatus = useJarvis((s) => s.refreshStatus);
  const pushToast = useJarvis((s) => s.pushToast);
  const v = settings.voice;
  const [devices, setDevices] = useState<AudioDevices | null>(null);
  const [voices, setVoices] = useState(voiceOptions);

  const loadDevices = async () => {
    try {
      const d = await api<AudioDevices>('/api/voice/devices');
      setDevices(d);
    } catch (err) {
      setDevices({ available: false, error: err instanceof Error ? err.message : String(err), inputs: [], outputs: [] });
    }
  };
  const loadVoices = async () => {
    try {
      const r = await api<{ voices: typeof voiceOptions }>('/api/voice/voices');
      setVoices(r.voices);
    } catch { /* ignore */ }
  };

  useEffect(() => {
    loadDevices();
    loadVoices();
    refreshStatus();
  }, []);
  useEffect(() => {
    if (!voiceDownload.active) loadVoices();
  }, [voiceDownload.active]);

  return (
    <div className="space-y-3">
      <Card title="Voice assistant" icon={<Mic size={12} />}>
        <Row label="Enable voice assistant" hint="Continuously listens for the wake word and transcribes voice commands locally. Requires microphone permission.">
          <Toggle checked={v.enabled} onChange={(next) => toggleVoice(next)} />
        </Row>
        <div className="mt-2 flex flex-wrap items-center gap-2 text-[0.68rem] text-muted">
          <StatusDot ok={!!voiceStatus.running} warn={v.enabled && !voiceStatus.running} label={voiceStatus.running ? `Running · ${voiceStatus.state}` : 'Stopped'} />
          <span>Wake engine: <span className="font-mono text-ink/80">{voiceStatus.wake_engine || 'none'}</span></span>
          <span>Speech recognition: <span className={voiceStatus.stt_available ? 'text-success' : 'text-warning'}>{voiceStatus.stt_available ? 'ready' : 'unavailable'}</span></span>
          <button type="button" className="btn-ghost !py-0.5 !text-[0.62rem]" onClick={() => { refreshStatus(); loadDevices(); }}><RefreshCw size={10} /> Refresh</button>
        </div>
        {voiceStatus.error && <div className="mt-2 border border-warning/30 bg-warning/10 p-2 text-[0.68rem] text-warning">{voiceStatus.error}</div>}
        <div className="mt-3 grid gap-3 sm:grid-cols-2">
          <Field label="Microphone" hint={devices?.available ? `${devices.inputs.length} found` : 'audio library missing'}>
            <select className="holo-input !py-1.5 !text-xs" value={v.input_device === null ? '' : String(v.input_device)} onChange={(e) => updateSettings({ voice: { input_device: e.target.value === '' ? null : Number(e.target.value) } })}>
              <option value="">System default</option>
              {devices?.inputs.map((d) => (
                <option key={d.index} value={d.index}>{d.name}{d.default ? ' (default)' : ''}</option>
              ))}
            </select>
          </Field>
          <Field label="Speaker / audio output">
            <select className="holo-input !py-1.5 !text-xs" value={v.output_device === null ? '' : String(v.output_device)} onChange={(e) => updateSettings({ voice: { output_device: e.target.value === '' ? null : Number(e.target.value) } })}>
              <option value="">System default</option>
              {devices?.outputs.map((d) => (
                <option key={d.index} value={d.index}>{d.name}{d.default ? ' (default)' : ''}</option>
              ))}
            </select>
          </Field>
          <Field label="Wake phrase" hint="Default: Jarvis">
            <input className="holo-input !py-1.5 !text-xs" defaultValue={v.wake_word} onBlur={(e) => { const w = e.target.value.trim().toLowerCase() || 'jarvis'; if (w !== v.wake_word) updateSettings({ voice: { wake_word: w } }); }} />
          </Field>
          <Field label="Wake-word sensitivity" hint={v.wake_sensitivity.toFixed(2)}>
            <SettingSlider value={v.wake_sensitivity} min={0.1} max={0.95} step={0.05} format={(x) => x.toFixed(2)} onCommit={(x) => updateSettings({ voice: { wake_sensitivity: x } })} />
          </Field>
        </div>
        <p className="mt-2 text-[0.66rem] leading-relaxed text-muted">
          “Jarvis” and “hey Jarvis” use the low-power OpenWakeWord engine when available. Custom phrases fall back to small-model speech recognition and use more CPU.
        </p>
      </Card>

      <Card title="Speech recognition" icon={<FileText size={12} />}>
        <div className="grid gap-3 sm:grid-cols-3">
          <Field label="Recognition quality" hint="higher = slower">
            <select className="holo-input !py-1.5 !text-xs" value={v.stt_quality} onChange={(e) => updateSettings({ voice: { stt_quality: e.target.value } })}>
              {['tiny', 'base', 'small', 'medium'].map((q) => (
                <option key={q} value={q}>{q}</option>
              ))}
            </select>
          </Field>
          <div className="flex items-end">
            <button type="button" className="btn-ghost w-full !py-1.5 !text-[0.7rem]" disabled={sttDownload.active} onClick={() => downloadStt(v.stt_quality)}>
              <Download size={12} /> {sttDownload.active ? 'Downloading…' : 'Download Whisper model'}
            </button>
          </div>
          <div className="flex items-end">
            <Row label="Multilingual" hint="Auto-detect language">
              <Toggle checked={v.multilingual} onChange={(x) => updateSettings({ voice: { multilingual: x } })} />
            </Row>
          </div>
        </div>
        {sttDownload.error && <div className="mt-2 border border-danger/35 bg-danger/10 p-2 text-[0.68rem] text-danger">{sttDownload.error}</div>}
        {!voiceStatus.stt_available && (
          <div className="mt-2 border border-warning/30 bg-warning/10 p-2 text-[0.68rem] text-warning">
            Faster-Whisper is not available in this installation. Use Diagnostics &amp; Repair to check and repair dependencies.
          </div>
        )}
      </Card>

      <Card title="Voice synthesis" icon={<Volume2 size={12} />}>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Voice" hint={`${voices.length} voices`}>
            <select
              className="holo-input !py-1.5 !text-xs"
              value={v.voice}
              onChange={(e) => updateSettings({ voice: { voice: e.target.value } })}
            >
              {voices.map((vo) => (
                <option key={vo.id} value={vo.id}>{vo.label}{vo.installed ? ' ✓' : ' (download needed)'}</option>
              ))}
            </select>
          </Field>
          <div className="flex items-end">
            <button type="button" className="btn-ghost w-full !py-1.5 !text-[0.7rem]" disabled={voiceDownload.active} onClick={() => downloadVoice(v.voice)}>
              <Download size={12} /> {voiceDownload.active ? 'Downloading voice…' : `Download ${v.voice}`}
            </button>
          </div>
          <Field label="Speaking speed" hint={`${v.speech_rate.toFixed(2)}×`}>
            <SettingSlider value={v.speech_rate} min={0.6} max={1.6} step={0.05} format={(x) => `${x.toFixed(2)}×`} onCommit={(x) => updateSettings({ voice: { speech_rate: x } })} />
          </Field>
          <Field label="Speech volume" hint={`${Math.round(v.speech_volume * 100)}%`}>
            <SettingSlider value={v.speech_volume} min={0} max={1} step={0.05} format={(x) => `${Math.round(x * 100)}%`} onCommit={(x) => updateSettings({ voice: { speech_volume: x } })} />
          </Field>
        </div>
        <div className="mt-2 flex flex-wrap gap-1.5">
          <button type="button" className="btn-ghost !py-1.5 !text-[0.7rem]" onClick={() => speakPreview(`Good evening, ${settings.general.form_of_address || 'Sir'}. How may I assist you?`)}>
            <Play size={12} /> Preview voice
          </button>
          <button type="button" className="btn-ghost !py-1.5 !text-[0.7rem]" onClick={() => testSpeaker()}><Speaker size={12} /> Test speaker</button>
          <button type="button" className="btn-ghost !py-1.5 !text-[0.7rem]" onClick={() => testMic()}><Mic size={12} /> Test microphone (2 s)</button>
        </div>
        {micTestResult && (
          <div className={`mt-2 border p-2 text-[0.68rem] ${micTestResult.success ? 'border-cyan/25 bg-cyan/5 text-ink/85' : 'border-danger/35 bg-danger/10 text-danger'}`}>
            {micTestResult.success
              ? `Microphone: ${micTestResult.signal_detected ? 'signal detected' : 'very low signal'} · RMS ${micTestResult.rms} · peak ${micTestResult.peak}`
              : micTestResult.error}
          </div>
        )}
        {!voiceStatus.tts_available && (
          <div className="mt-2 border border-warning/30 bg-warning/10 p-2 text-[0.68rem] text-warning">
            Piper speech synthesis is not available in this installation, so JARVIS replies with text only.
          </div>
        )}
        {voiceStatus.tts_available && !voiceStatus.voice_installed && (
          <div className="mt-2 border border-warning/30 bg-warning/10 p-2 text-[0.68rem] text-warning">
            The voice model “{v.voice}” is not downloaded yet. Download it to hear JARVIS speak.
          </div>
        )}
        {voiceDownload.error && <div className="mt-2 border border-danger/35 bg-danger/10 p-2 text-[0.68rem] text-danger">{voiceDownload.error}</div>}
      </Card>
    </div>
  );
}

// ------------------------------------------------------------------ Camera
const GESTURE_LIST: { key: string; label: string }[] = [
  { key: 'open_palm', label: 'Open palm — activate gesture interaction' },
  { key: 'pinch_drag', label: 'Pinch + drag — rotate the Earth' },
  { key: 'two_hand_zoom', label: 'Two-hand expansion / contraction — zoom' },
  { key: 'swipe', label: 'Swipe left / right — switch panels' },
  { key: 'thumbs_up', label: 'Thumbs up — voice listening' },
  { key: 'fist', label: 'Closed fist — sleep / mute assistant' },
  { key: 'victory', label: 'Victory sign — toggle media playback' },
];

function CameraTab() {
  const settings = useJarvis((s) => s.settings);
  const cameraStatus = useJarvis((s) => s.cameraStatus);
  const updateSettings = useJarvis((s) => s.updateSettings);
  const toggleCamera = useJarvis((s) => s.toggleCamera);
  const refreshStatus = useJarvis((s) => s.refreshStatus);
  const pushToast = useJarvis((s) => s.pushToast);
  const c = settings.camera;
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    refreshStatus();
  }, [refreshStatus]);

  const testCamera = async () => {
    setBusy(true);
    try {
      const r = await api<{ success: boolean; message?: string; error?: string; needs_permission?: boolean }>('/api/camera/test', { body: {} });
      if (r.success) pushToast('success', 'Camera test', r.message || 'Camera test completed.');
      else pushToast('error', 'Camera test', r.error || 'Camera test failed.');
      refreshStatus();
    } catch (err) {
      pushToast('error', 'Camera test', err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };

  const devices = cameraStatus.devices && cameraStatus.devices.length > 0 ? cameraStatus.devices : [{ index: 0, name: 'Default camera', width: 0, height: 0 }];

  return (
    <div className="space-y-3">
      <Card title="Camera & hand tracking" icon={<Camera size={12} />}>
        <Row label="Enable hand tracking" hint="Opens the camera and tracks hand landmarks with MediaPipe. The camera is released when disabled or when JARVIS closes.">
          <Toggle checked={c.enabled} onChange={(v) => toggleCamera(v)} />
        </Row>
        <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[0.68rem]">
          <div className="flex items-center gap-2">
            <StatusDot ok={cameraStatus.running} warn={false} label={cameraStatus.running ? `Running · ${cameraStatus.fps} fps` : 'Off'} />
            <span>OpenCV: <span className={cameraStatus.opencv ? 'text-success' : 'text-danger'}>{cameraStatus.opencv ? 'ready' : 'missing'}</span></span>
            <span>MediaPipe: <span className={cameraStatus.mediapipe ? 'text-success' : 'text-danger'}>{cameraStatus.mediapipe ? 'ready' : 'missing'}</span></span>
          </div>
          <button type="button" className="btn-ghost !py-1 !text-[0.68rem]" disabled={busy} onClick={testCamera}><Camera size={12} /> {busy ? 'Testing…' : 'Test camera'}</button>
        </div>
        {cameraStatus.error && <div className="mt-2 border border-danger/35 bg-danger/10 p-2 text-[0.68rem] text-danger">{cameraStatus.error}</div>}
        <div className="mt-3 grid gap-3 sm:grid-cols-2">
          <Field label="Camera device">
            <select className="holo-input !py-1.5 !text-xs" value={c.device_id} onChange={(e) => updateSettings({ camera: { device_id: Number(e.target.value) } })}>
              {devices.map((d) => (
                <option key={d.index} value={d.index}>{d.name}{d.width ? ` (${d.width}×${d.height})` : ''}</option>
              ))}
            </select>
          </Field>
          <Field label="Resolution">
            <select className="holo-input !py-1.5 !text-xs" value={c.resolution} onChange={(e) => updateSettings({ camera: { resolution: e.target.value } })}>
              {['320x240', '640x480', '1280x720'].map((r) => (
                <option key={r} value={r}>{r}</option>
              ))}
            </select>
          </Field>
          <Field label="Tracking quality">
            <select className="holo-input !py-1.5 !text-xs" value={c.quality} onChange={(e) => updateSettings({ camera: { quality: e.target.value } })}>
              <option value="low">Low — fastest</option>
              <option value="medium">Medium — balanced</option>
              <option value="high">High — most accurate</option>
            </select>
          </Field>
          <Field label="Tracking frame rate" hint={`${c.tracking_fps} fps`}>
            <SettingSlider value={c.tracking_fps} min={5} max={30} step={1} format={(x) => `${x} fps`} onCommit={(x) => updateSettings({ camera: { tracking_fps: x } })} />
          </Field>
        </div>
        <Row label="Mirror preview" hint="Matches a mirror so gestures feel natural.">
          <Toggle checked={c.mirror_preview} onChange={(v) => updateSettings({ camera: { mirror_preview: v } })} />
        </Row>
      </Card>
      <Card title="Gesture configuration" icon={<Eye size={12} />}>
        {GESTURE_LIST.map((g) => (
          <Row key={g.key} label={g.label}>
            <Toggle checked={!!c.gestures[g.key]} onChange={(v) => updateSettings({ camera: { gestures: { [g.key]: v } } })} />
          </Row>
        ))}
        <p className="mt-2 text-[0.66rem] leading-relaxed text-muted">Gestures are smoothed and debounced so accidental activations are ignored. The camera only activates after you grant permission.</p>
      </Card>
    </div>
  );
}

// ------------------------------------------------------------------ Appearance
const ACCENTS = ['#00F0FF', '#0077FF', '#7C5CFF', '#00FFCC', '#FFB547'];

function AppearanceTab() {
  const settings = useJarvis((s) => s.settings);
  const updateSettings = useJarvis((s) => s.updateSettings);
  const a = settings.appearance;
  const bridge = window.jarvis;

  const toggleFullscreen = async (v: boolean) => {
    if (bridge) await bridge.window.setFullScreen(v).catch(() => undefined);
    await updateSettings({ appearance: { fullscreen: v } });
  };

  return (
    <div className="space-y-3">
      <Card title="Visual style" icon={<Palette size={12} />}>
        <div className="space-y-3">
          <Field label="Window transparency" hint={`${Math.round(a.transparency * 100)}% opaque`}>
            <SettingSlider value={a.transparency} min={0.55} max={1} step={0.01} format={(x) => `${Math.round(x * 100)}%`} onCommit={(x) => updateSettings({ appearance: { transparency: x } })} />
          </Field>
          <Field label="Animation intensity" hint={`${Math.round(a.animation_intensity * 100)}%`}>
            <SettingSlider value={a.animation_intensity} min={0} max={1.5} step={0.05} format={(x) => `${Math.round(x * 100)}%`} onCommit={(x) => updateSettings({ appearance: { animation_intensity: x } })} />
          </Field>
          <Field label="Font size" hint={`${Math.round(a.font_size * 100)}%`}>
            <SettingSlider value={a.font_size} min={0.85} max={1.3} step={0.01} format={(x) => `${Math.round(x * 100)}%`} onCommit={(x) => updateSettings({ appearance: { font_size: x } })} />
          </Field>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Globe quality" hint="GPU usage">
              <select className="holo-input !py-1.5 !text-xs" value={a.globe_quality} onChange={(e) => updateSettings({ appearance: { globe_quality: e.target.value } })}>
                <option value="low">Low — integrated graphics</option>
                <option value="medium">Medium — balanced</option>
                <option value="high">High — crisp points and stars</option>
              </select>
            </Field>
            <Field label="Accent colour">
              <div className="flex items-center gap-2">
                <input type="color" value={a.accent_color} onChange={(e) => updateSettings({ appearance: { accent_color: e.target.value } })} className="h-8 w-10 cursor-pointer border border-cyan/25 bg-transparent p-0.5" aria-label="Accent colour" />
                <div className="flex gap-1">
                  {ACCENTS.map((c) => (
                    <button key={c} type="button" title={c} className={`h-6 w-6 border ${a.accent_color.toLowerCase() === c.toLowerCase() ? 'border-white' : 'border-cyan/25'}`} style={{ background: c }} onClick={() => updateSettings({ appearance: { accent_color: c } })} />
                  ))}
                </div>
              </div>
            </Field>
          </div>
        </div>
      </Card>
      <Card title="Window & performance" icon={<SlidersHorizontal size={12} />}>
        <Row label="Full-screen mode" hint="Hides the window frame and fills the display.">
          <Toggle checked={a.fullscreen} onChange={toggleFullscreen} />
        </Row>
        <Row label="Reduced motion" hint="Disables rotation and decorative animations for comfort.">
          <Toggle checked={a.reduced_motion} onChange={(v) => updateSettings({ appearance: { reduced_motion: v } })} />
        </Row>
        <Row label="Performance mode" hint="Lower globe quality, no stars, lighter effects. Recommended on older laptops.">
          <Toggle checked={a.performance_mode} onChange={(v) => updateSettings({ appearance: { performance_mode: v } })} />
        </Row>
        <p className="mt-2 text-[0.66rem] leading-relaxed text-muted">The interface scales automatically with Windows display scaling. On 1366×768 screens, compact mode hides the side columns so the globe and conversation get more space.</p>
      </Card>
    </div>
  );
}

// ------------------------------------------------------------------ Privacy
function PrivacyTab() {
  const settings = useJarvis((s) => s.settings);
  const updateSettings = useJarvis((s) => s.updateSettings);
  const wipeData = useJarvis((s) => s.wipeData);
  const pushToast = useJarvis((s) => s.pushToast);
  const p = settings.privacy;
  const [confirmWipe, setConfirmWipe] = useState(false);
  const [confirmLogs, setConfirmLogs] = useState(false);

  const clearConversations = async () => {
    try {
      await api('/api/conversations', { method: 'DELETE' });
      useJarvis.setState({ conversation: [] });
      pushToast('success', 'Conversation cleared', 'Chat history removed.');
    } catch (err) {
      pushToast('error', 'Conversation', err instanceof Error ? err.message : String(err));
    }
  };

  const clearLogs = async () => {
    try {
      await api('/api/settings', { method: 'PUT', body: { settings: { advanced: { telemetry_interval_ms: settings.advanced.telemetry_interval_ms } } } });
      setConfirmLogs(false);
      pushToast('info', 'Event log', 'Diagnostic log retention is controlled by the log settings.');
    } catch { /* ignore */ }
  };

  return (
    <div className="space-y-3">
      <Card title="Permissions" icon={<Shield size={12} />}>
        <Row label="Microphone permission" hint="Allows wake-word detection and speech recognition. Audio is processed locally and never uploaded.">
          <Toggle checked={p.microphone_permission} onChange={(v) => updateSettings({ privacy: { microphone_permission: v } })} />
        </Row>
        <Row label="Camera permission" hint="Allows webcam hand tracking. The camera stays off until you enable hand tracking.">
          <Toggle checked={p.camera_permission} onChange={(v) => updateSettings({ privacy: { camera_permission: v } })} />
        </Row>
        <Row label="Desktop automation permission" hint="Allows JARVIS to open allowlisted applications, control media and volume, and open websites.">
          <Toggle checked={p.desktop_automation_enabled} onChange={(v) => updateSettings({ privacy: { desktop_automation_enabled: v } })} />
        </Row>
        <Row label="Windows notifications" hint="Shows reminders and timers as Windows toast notifications.">
          <Toggle checked={p.notifications_enabled} onChange={(v) => updateSettings({ privacy: { notifications_enabled: v } })} />
        </Row>
        <Row label="Diagnostic logs" hint="Writes technical lifecycle events to a local log file. Tokens and memory content are never logged.">
          <Toggle checked={p.diagnostic_logs} onChange={(v) => updateSettings({ privacy: { diagnostic_logs: v } })} />
        </Row>
      </Card>
      <Card title="Local data" icon={<HardDrive size={12} />}>
        <p className="mb-2 text-[0.72rem] leading-relaxed text-muted">
          Memories, notes, reminders and conversations are stored in a local SQLite database on this computer. Nothing is sent to ClickLytics or any cloud service. The local backend only listens on 127.0.0.1 and requires a per-install token.
        </p>
        <div className="flex flex-wrap gap-1.5">
          <button type="button" className="btn-ghost !py-1.5 !text-[0.7rem]" onClick={clearConversations}><Trash2 size={12} /> Clear conversation history</button>
          <button type="button" className="btn-ghost danger !py-1.5 !text-[0.7rem]" onClick={() => setConfirmWipe(true)}><Trash2 size={12} /> Delete all personal data…</button>
        </div>
        <p className="mt-2 text-[0.66rem] text-muted">Deleting personal data removes memories, notes, reminders and conversations. Settings and downloaded models are kept.</p>
      </Card>
      <ConfirmDialog
        open={confirmWipe}
        title="Delete all personal data"
        message="This permanently deletes all memories, notes, reminders and conversation history. Settings and AI models are kept. Continue?"
        confirmLabel="Delete everything"
        danger
        onCancel={() => setConfirmWipe(false)}
        onConfirm={async () => { setConfirmWipe(false); await wipeData(); }}
      />
      <ConfirmDialog
        open={confirmLogs}
        title="Event log"
        message="Event logs are small local records of system activity. Use Diagnostics to view backend logs."
        confirmLabel="OK"
        onCancel={() => setConfirmLogs(false)}
        onConfirm={clearLogs}
      />
    </div>
  );
}

// ------------------------------------------------------------------ Diagnostics
function DiagnosticsTab() {
  const checks = useJarvis((s) => s.diagnostics);
  const summary = useJarvis((s) => s.diagnosticsSummary);
  const running = useJarvis((s) => s.diagnosticsRunning);
  const repairResult = useJarvis((s) => s.repairResult);
  const runDiagnostics = useJarvis((s) => s.runDiagnostics);
  const repair = useJarvis((s) => s.repair);
  const testMic = useJarvis((s) => s.testMic);
  const testSpeaker = useJarvis((s) => s.testSpeaker);
  const toggleCamera = useJarvis((s) => s.toggleCamera);
  const cameraStatus = useJarvis((s) => s.cameraStatus);
  const resetSettings = useJarvis((s) => s.resetSettings);
  const openSettings = useJarvis((s) => s.openSettings);
  const pullModel = useJarvis((s) => s.pullModel);
  const ai = useJarvis((s) => s.aiStatus);
  const pushToast = useJarvis((s) => s.pushToast);
  const [confirmReset, setConfirmReset] = useState(false);
  const [logLines, setLogLines] = useState<string[] | null>(null);
  const [showLogs, setShowLogs] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const bridge = window.jarvis;

  useEffect(() => {
    runDiagnostics();
  }, []);

  const loadLogs = async () => {
    try {
      const r = await api<{ lines: string[]; path: string }>('/api/diagnostics/logs');
      setLogLines(r.lines);
      setShowLogs(true);
    } catch (err) {
      pushToast('error', 'Logs', err instanceof Error ? err.message : String(err));
    }
  };

  const exportReport = async () => {
    try {
      const r = await api<{ success: boolean; report: string; path: string }>('/api/diagnostics/report', { body: {} });
      const blob = new Blob([r.report], { type: 'text/plain' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `JARVIS-diagnostic-report-${new Date().toISOString().slice(0, 10)}.txt`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      pushToast('success', 'Report exported', 'Diagnostic report downloaded. It contains no personal data.');
    } catch (err) {
      pushToast('error', 'Report', err instanceof Error ? err.message : String(err));
    }
  };

  const testCamera = async () => {
    setBusy('camera');
    try {
      const r = await api<{ success: boolean; message?: string; error?: string }>('/api/camera/test', { body: {} });
      if (r.success) pushToast('success', 'Camera test', r.message || 'Camera test completed.');
      else pushToast('error', 'Camera test', r.error || 'Camera test failed.');
    } catch (err) {
      pushToast('error', 'Camera test', err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(null);
    }
  };

  const verifyModel = async () => {
    setBusy('model');
    try {
      const r = await api<{ ollama_ok: boolean; model_available: boolean }>('/api/ai/models');
      if (r.model_available) pushToast('success', 'AI model verified', `${ai.model} is installed and ready.`);
      else pushToast('warn', 'AI model missing', r.ollama_ok ? `${ai.model} is not installed. Use “Download” to fetch it.` : 'Ollama is not reachable.');
    } catch (err) {
      pushToast('error', 'AI model', err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(null);
    }
  };

  const restartBackend = async () => {
    if (!bridge) {
      pushToast('info', 'Restart backend', 'Backend restart is handled by the desktop app. In the browser preview, restart the backend process.');
      return;
    }
    setBusy('backend');
    try {
      const r = await bridge.app.restartBackend();
      if (r.success) pushToast('success', 'Backend', 'Backend restart requested. The interface will reconnect automatically.');
      else pushToast('error', 'Backend', r.error || 'Could not restart backend.');
    } catch (err) {
      pushToast('error', 'Backend', err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="space-y-3">
      <Card title="Diagnostics & Repair" icon={<Stethoscope size={12} />}>
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
          {summary ? (
            <div className="flex items-center gap-2 text-[0.7rem]">
              <span className="chip !border-success/40 !text-success">{summary.pass} passed</span>
              <span className={`chip ${summary.fail ? '!border-danger/45 !text-danger' : ''}`}>{summary.fail} failed</span>
              <span className="chip">{summary.skipped} skipped</span>
            </div>
          ) : <span className="text-xs text-muted">Checks every runtime component with real tests.</span>}
          <button type="button" className="btn-holo !py-1.5" disabled={running} onClick={() => runDiagnostics()}>
            <Stethoscope size={12} /> {running ? 'Running…' : 'Run diagnostics'}
          </button>
        </div>
        {checks && (
          <ul className="scroll-area max-h-[240px] space-y-1">
            {checks.map((c) => (
              <li key={c.name} className={`flex items-start gap-2 border px-2 py-1.5 text-[0.72rem] ${c.status === 'pass' ? 'border-cyan/10 bg-navy/40' : c.status === 'fail' ? 'border-danger/30 bg-danger/10' : 'border-cyan/10 bg-navy/30 opacity-70'}`}>
                {c.status === 'pass' ? <CheckCircle2 size={13} className="mt-0.5 shrink-0 text-success" /> : c.status === 'fail' ? <XCircle size={13} className="mt-0.5 shrink-0 text-danger" /> : <AlertTriangle size={13} className="mt-0.5 shrink-0 text-warning" />}
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-ink/95">{c.name}</span>
                    <span className={`text-[0.6rem] uppercase tracking-wider ${c.status === 'pass' ? 'text-success' : c.status === 'fail' ? 'text-danger' : 'text-warning'}`}>{c.status}</span>
                  </div>
                  <div className="text-[0.66rem] text-muted" style={{ userSelect: 'text' }}>{c.detail}</div>
                  {c.status === 'fail' && c.repair && <div className="text-[0.66rem] text-warning">Repair suggestion: {c.repair}</div>}
                </div>
              </li>
            ))}
          </ul>
        )}
        {repairResult && (
          <div className="mt-2 space-y-1 border border-cyan/15 bg-navy/40 p-2">
            {repairResult.actions.map((a, i) => (
              <div key={i} className="flex items-start gap-1.5 text-[0.68rem]">
                {a.success ? <CheckCircle2 size={12} className="mt-0.5 shrink-0 text-success" /> : <XCircle size={12} className="mt-0.5 shrink-0 text-danger" />}
                <span className="text-ink/85">{a.action}{a.detail ? ` — ${a.detail}` : ''}{a.error ? ` — ${a.error}` : ''}</span>
              </div>
            ))}
          </div>
        )}
      </Card>

      <Card title="Repair tools" icon={<Wrench size={12} />}>
        <div className="flex flex-wrap gap-1.5">
          <button type="button" className="btn-ghost !py-1.5 !text-[0.7rem]" disabled={running} onClick={async () => { await repair(); await runDiagnostics(); }}><Wrench size={12} /> Repair installation</button>
          <button type="button" className="btn-ghost !py-1.5 !text-[0.7rem]" disabled={busy === 'backend'} onClick={restartBackend}><RotateCcw size={12} /> Restart backend</button>
          <button type="button" className="btn-ghost !py-1.5 !text-[0.7rem]" onClick={() => api('/api/ai/restart', { body: {} }).then(() => { pushToast('success', 'AI engine', 'Connection refreshed.'); runDiagnostics(); }).catch(() => undefined)}><RefreshCw size={12} /> Restart AI engine</button>
          <button type="button" className="btn-ghost !py-1.5 !text-[0.7rem]" onClick={() => testMic()}><Mic size={12} /> Test microphone</button>
          <button type="button" className="btn-ghost !py-1.5 !text-[0.7rem]" onClick={() => testSpeaker()}><Speaker size={12} /> Test speakers</button>
          <button type="button" className="btn-ghost !py-1.5 !text-[0.7rem]" disabled={busy === 'camera'} onClick={testCamera}><Camera size={12} /> {busy === 'camera' ? 'Testing…' : 'Test camera'}</button>
          <button type="button" className="btn-ghost !py-1.5 !text-[0.7rem]" disabled={busy === 'model'} onClick={verifyModel}><Cpu size={12} /> Verify AI model</button>
          <button type="button" className="btn-ghost !py-1.5 !text-[0.7rem]" onClick={() => loadLogs()}><FileText size={12} /> Open logs</button>
          <button type="button" className="btn-ghost !py-1.5 !text-[0.7rem]" onClick={() => exportReport()}><FileDown size={12} /> Export diagnostic report</button>
          {bridge && <button type="button" className="btn-ghost !py-1.5 !text-[0.7rem]" onClick={() => bridge.app.openLogs()}><FolderOpen size={12} /> Logs folder</button>}
          <button type="button" className="btn-ghost danger !py-1.5 !text-[0.7rem]" onClick={() => setConfirmReset(true)}><RotateCcw size={12} /> Restore default settings</button>
        </div>
        {showLogs && (
          <div className="mt-2">
            <div className="mb-1 flex items-center justify-between text-[0.64rem] text-muted">
              <span>Technical backend log (last 250 lines)</span>
              <button type="button" className="text-cyan hover:underline" onClick={() => setShowLogs(false)}>Hide</button>
            </div>
            <div className="code-block scroll-area max-h-[180px] !text-[0.62rem]" style={{ userSelect: 'text' }}>{logLines && logLines.length ? logLines.join('\n') : 'Log file is empty.'}</div>
          </div>
        )}
        {!ai.ollama_ok && (
          <p className="mt-2 text-[0.68rem] text-muted">Ollama is not connected. Use “Restart AI engine”, or install Ollama from ollama.com, then run diagnostics again.</p>
        )}
        {cameraStatus.running && <p className="mt-2 text-[0.68rem] text-muted">The camera is currently active. Disable hand tracking to release it: <button type="button" className="text-cyan underline" onClick={() => toggleCamera(false)}>Stop camera</button></p>}
      </Card>

      <Card title="About JARVIS" icon={<Info size={12} />}>
        <div className="grid gap-2 text-[0.72rem] sm:grid-cols-2">
          <div><span className="text-muted">Product:</span> JARVIS AI Desktop Assistant</div>
          <div><span className="text-muted">Version:</span> {bridge?.versions.app || '2.0.0'}</div>
          <div><span className="text-muted">Publisher:</span> ClickLytics</div>
          <div><span className="text-muted">Default AI model:</span> qwen3.5:4b</div>
          <div><span className="text-muted">Default wake word:</span> Jarvis</div>
          <div><span className="text-muted">Platform:</span> Windows 10 / 11 (x64)</div>
        </div>
        <p className="mt-2 text-[0.66rem] leading-relaxed text-muted">
          Built with Electron, React, Three.js, FastAPI, Ollama, Faster-Whisper, Piper, OpenWakeWord, MediaPipe and OpenCV. Weather by Open-Meteo. Local and private by design.
        </p>
        <div className="mt-2 flex flex-wrap gap-1.5">
          <button type="button" className="btn-ghost !py-1 !text-[0.68rem]" onClick={() => api('/api/system/open-website', { body: { url: 'https://www.youtube.com/@ClickLytics' } }).catch(() => undefined)}>ClickLytics on YouTube</button>
          <button type="button" className="btn-ghost !py-1 !text-[0.68rem]" onClick={() => bridge?.app.openExternal('https://github.com/ollama/ollama').catch(() => undefined)} disabled={!bridge}>Ollama</button>
        </div>
      </Card>

      <ConfirmDialog
        open={confirmReset}
        title="Restore default settings"
        message="Reset all settings to their defaults? Memories, notes, reminders and downloaded models are preserved. Permissions you granted will be turned off."
        confirmLabel="Reset settings"
        danger
        onCancel={() => setConfirmReset(false)}
        onConfirm={async () => { setConfirmReset(false); await resetSettings(); openSettings('diagnostics'); }}
      />
    </div>
  );
}
