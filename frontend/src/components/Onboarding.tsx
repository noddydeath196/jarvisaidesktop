import { useEffect, useState } from 'react';
import {
  ArrowLeft, ArrowRight, Camera, CheckCircle2, Cpu, Download, HardDrive, Loader2, Mic, MonitorCheck, Shield,
  Speaker, Sparkles, Volume2, XCircle,
} from 'lucide-react';
import { Modal, StatusDot, Toggle, formatBytes } from './ui';
import { api } from '../services/api';
import { useJarvis } from '../stores/useJarvis';

interface SetupStatus {
  setup_complete: boolean;
  hardware: {
    os: string; architecture: string; cpu: string; cpu_cores: number; ram_total_gb: number; disk_free_gb: number;
    tier: string; recommended_model: string; nvidia_gpu_detected: boolean; disk_ok: boolean; ram_ok: boolean; python: string;
  };
  components: Record<string, { ok: boolean; detail: string; version?: string | null; name?: string; installed?: boolean; library?: boolean; inputs?: number; outputs?: number }>;
}

const STEPS = ['Welcome', 'Hardware check', 'Local AI', 'Voice', 'Permissions', 'Finish'];

export default function Onboarding() {
  const open = useJarvis((s) => s.onboardingOpen);
  const close = () => useJarvis.setState({ onboardingOpen: false });
  const settings = useJarvis((s) => s.settings);
  const updateSettings = useJarvis((s) => s.updateSettings);
  const pushToast = useJarvis((s) => s.pushToast);
  const modelDownload = useJarvis((s) => s.modelDownload);
  const voiceDownload = useJarvis((s) => s.voiceDownload);
  const sttDownload = useJarvis((s) => s.sttDownload);
  const pullModel = useJarvis((s) => s.pullModel);
  const downloadVoice = useJarvis((s) => s.downloadVoice);
  const downloadStt = useJarvis((s) => s.downloadStt);
  const testSpeaker = useJarvis((s) => s.testSpeaker);
  const testMic = useJarvis((s) => s.testMic);
  const refreshStatus = useJarvis((s) => s.refreshStatus);
  const refreshAi = useJarvis((s) => s.refreshAi);
  const [step, setStep] = useState(0);
  const [status, setStatus] = useState<SetupStatus | null>(null);
  const [loading, setLoading] = useState(false);
  const [checking, setChecking] = useState(false);
  const [name, setName] = useState(settings.general.user_name);
  const [form, setForm] = useState(settings.general.form_of_address || 'Sir');
  const [finishing, setFinishing] = useState(false);
  const [startError, setStartError] = useState<string | null>(null);

  const loadStatus = async () => {
    setChecking(true);
    try {
      const s = await api<SetupStatus>('/api/setup/status');
      setStatus(s);
      setStartError(null);
    } catch (err) {
      setStartError(err instanceof Error ? err.message : String(err));
    } finally {
      setChecking(false);
    }
  };

  useEffect(() => {
    if (open) {
      loadStatus();
      setName(settings.general.user_name);
      setForm(settings.general.form_of_address || 'Sir');
    }
  }, [open]);

  // Refresh component statuses after downloads finish.
  useEffect(() => {
    if (!open) return;
    if (!modelDownload.active && !voiceDownload.active && !sttDownload.active && step > 0) loadStatus();
  }, [modelDownload.active, voiceDownload.active, sttDownload.active]);

  // Keep model download card in sync when the step is reached.
  useEffect(() => {
    if (step === 2) loadStatus();
    if (step === 3) loadStatus();
  }, [step]);

  if (!open) return null;

  const hw = status?.hardware;
  const comp = status?.components;
  const modelName = settings.ai.model;

  const skipSetup = async () => {
    await updateSettings({ general: { setup_complete: true } });
    close();
    pushToast('info', 'Setup skipped', 'You can open the setup wizard again from Settings > General.');
  };

  const finish = async () => {
    setFinishing(true);
    try {
      await updateSettings({ general: { user_name: name.trim(), form_of_address: form.trim() || 'Sir', setup_complete: true } });
      await api('/api/setup/complete', { body: {} });
      await refreshStatus();
      await refreshAi();
      close();
      pushToast('success', 'JARVIS is ready', `Welcome${name.trim() ? `, ${name.trim()}` : ''}. How may I assist you?`);
      if (settings.general.startup_greeting) {
        const st = useJarvis.getState();
        if (st.voiceStatus.tts_available && st.voiceStatus.voice_installed) {
          st.speakPreview(`Good to see you${name.trim() ? `, ${name.trim()}` : ''}. All systems are online.`);
        }
      }
    } catch (err) {
      pushToast('error', 'Setup', err instanceof Error ? err.message : String(err));
    } finally {
      setFinishing(false);
    }
  };

  const startOllama = async () => {
    setChecking(true);
    setStartError(null);
    try {
      const r = await api<{ success: boolean; error?: string }>('/api/setup/start-ollama', { body: {} });
      if (!r.success) setStartError('Ollama did not start automatically. Download and install it from ollama.com, open it once, then return here.');
    } catch (err) {
      setStartError(err instanceof Error ? err.message : String(err));
    } finally {
      await loadStatus();
      await refreshAi();
    }
  };

  const StepIcon = ({ ok }: { ok: boolean }) => (ok ? <CheckCircle2 size={15} className="text-success" /> : <XCircle size={15} className="text-warning" />);

  return (
    <Modal open={open} onClose={() => undefined} title="First-run setup — J.A.R.V.I.S." width="max-w-3xl">
      {/* Step indicator */}
      <div className="mb-4 flex flex-wrap items-center gap-1.5">
        {STEPS.map((s, i) => (
          <div key={s} className={`flex items-center gap-1.5 border px-2 py-1 text-[0.62rem] uppercase tracking-wider ${i === step ? 'border-cyan bg-cyan/15 text-cyan' : i < step ? 'border-success/40 bg-success/10 text-success' : 'border-cyan/12 text-muted'}`}>
            <span className="font-mono">{i + 1}</span> {s}
          </div>
        ))}
      </div>

      {step === 0 && (
        <div className="space-y-4 py-2 text-center">
          <img src="./jarvis-logo.svg" alt="JARVIS logo" className="mx-auto h-24 w-24 drop-shadow-[0_0_24px_rgba(0,240,255,0.5)]" />
          <h2 className="font-display text-lg uppercase tracking-[0.3em] text-ink glow-text">J.A.R.V.I.S.</h2>
          <p className="text-sm text-cyan/85">Just A Rather Very Intelligent System</p>
          <p className="mx-auto max-w-xl text-[0.8rem] leading-relaxed text-muted">
            Welcome. This short wizard sets up your private, local AI desktop assistant. JARVIS will check your hardware,
            help you download the local AI model and voice components, and ask for the permissions it needs.
            Everything runs on your computer, and you can change every choice later in Settings.
          </p>
          <div className="mx-auto grid max-w-xl grid-cols-1 gap-2 text-left text-[0.72rem] sm:grid-cols-3">
            <div className="border border-cyan/15 bg-navy/40 p-2.5"><Cpu size={14} className="mb-1 text-cyan" /> Local AI brain with Ollama</div>
            <div className="border border-cyan/15 bg-navy/40 p-2.5"><Mic size={14} className="mb-1 text-cyan" /> Voice: “Jarvis, are you there?”</div>
            <div className="border border-cyan/15 bg-navy/40 p-2.5"><Camera size={14} className="mb-1 text-cyan" /> Hand gestures and 3D Earth</div>
          </div>
          <div className="flex items-center justify-center gap-2 pt-2">
            <button type="button" className="btn-ghost" onClick={skipSetup}>Skip for now</button>
            <button type="button" className="btn-holo" onClick={() => setStep(1)}>Begin setup <ArrowRight size={13} /></button>
          </div>
        </div>
      )}

      {step === 1 && (
        <div className="space-y-3">
          <h3 className="font-display text-[0.8rem] uppercase tracking-[0.2em] text-cyan">Hardware check</h3>
          {!hw ? (
            <div className="flex items-center gap-2 py-8 text-sm text-muted"><Loader2 size={16} className="animate-spin" /> Analysing your computer…</div>
          ) : (
            <>
              <div className="grid gap-2 sm:grid-cols-2">
                {[
                  ['Operating system', hw.os],
                  ['Architecture', hw.architecture],
                  ['Processor', `${hw.cpu} · ${hw.cpu_cores} logical cores`],
                  ['Memory', `${hw.ram_total_gb} GB RAM ${hw.ram_ok ? '— enough for local AI' : '— 8 GB or more is recommended'}`],
                  ['Storage', `${hw.disk_free_gb} GB free ${hw.disk_ok ? '— enough for models' : '— less than 8 GB free'}`],
                  ['Graphics', hw.nvidia_gpu_detected ? 'NVIDIA GPU detected (optional acceleration)' : 'CPU / integrated graphics'],
                ].map(([k, v]) => (
                  <div key={k} className="border border-cyan/12 bg-navy/40 px-3 py-2">
                    <div className="text-[0.6rem] uppercase tracking-wider text-muted">{k}</div>
                    <div className="text-[0.78rem] text-ink/95">{v}</div>
                  </div>
                ))}
              </div>
              <div className="border border-cyan/20 bg-cyan/5 p-3 text-[0.76rem] text-ink/90">
                <Sparkles size={13} className="mr-1.5 inline text-cyan" />
                Profile: <span className="font-display uppercase text-cyan">{hw.tier}</span> · Recommended model: <span className="font-mono text-cyan">{hw.recommended_model}</span>
              </div>
              {!hw.ram_ok && <p className="text-[0.72rem] text-warning">Your computer has less than 8 GB of RAM. JARVIS will work, but a smaller AI model and the Low globe quality are recommended.</p>}
            </>
          )}
        </div>
      )}

      {step === 2 && (
        <div className="space-y-3">
          <h3 className="font-display text-[0.8rem] uppercase tracking-[0.2em] text-cyan">Local AI engine</h3>
          <p className="text-[0.76rem] leading-relaxed text-muted">
            JARVIS uses <span className="text-ink">Ollama</span> to run the language model locally on your computer. Nothing is sent to the internet.
          </p>
          <div className="space-y-2">
            <div className="flex items-center justify-between gap-2 border border-cyan/12 bg-navy/40 px-3 py-2">
              <div>
                <div className="text-sm text-ink">Ollama service</div>
                <div className="text-[0.68rem] text-muted">{comp?.ollama?.detail || 'Checking…'}</div>
              </div>
              <StepIcon ok={!!comp?.ollama?.ok} />
            </div>
            {!comp?.ollama?.ok && (
              <div className="border border-warning/30 bg-warning/10 p-3 text-[0.74rem] leading-relaxed text-warning">
                Ollama is not running or not installed. JARVIS can start it if it is installed. If it is not installed, download it from the official website, install it, and then press “Check again”.
                <div className="mt-2 flex flex-wrap gap-1.5">
                  <button type="button" className="btn-ghost !border-warning/50 !py-1 !text-[0.68rem] !text-warning" disabled={checking} onClick={startOllama}>Try to start Ollama</button>
                  <button type="button" className="btn-ghost !border-warning/50 !py-1 !text-[0.68rem] !text-warning" onClick={() => api('/api/setup/open-ollama-download', { body: {} }).catch(() => undefined)}>Open ollama.com/download</button>
                  <button type="button" className="btn-ghost !py-1 !text-[0.68rem]" disabled={checking} onClick={loadStatus}>{checking ? 'Checking…' : 'Check again'}</button>
                </div>
                {startError && <div className="mt-2 text-[0.68rem]">{startError}</div>}
              </div>
            )}
            <div className="flex items-center justify-between gap-2 border border-cyan/12 bg-navy/40 px-3 py-2">
              <div className="min-w-0">
                <div className="text-sm text-ink">AI model <span className="font-mono text-cyan">{modelName}</span></div>
                <div className="text-[0.68rem] text-muted">{comp?.model?.detail || 'Checking…'} · about 2.6 GB download</div>
              </div>
              {comp?.model?.ok ? <StepIcon ok /> : (
                <button type="button" className="btn-holo !py-1.5 shrink-0" disabled={!comp?.ollama?.ok || modelDownload.active} onClick={() => pullModel(modelName)}>
                  <Download size={12} /> {modelDownload.active ? 'Downloading…' : 'Download model'}
                </button>
              )}
            </div>
            {modelDownload.active && (
              <div className="border border-cyan/20 bg-navy/60 p-2.5">
                <div className="mb-1 flex items-center justify-between text-[0.68rem]">
                  <span className="flex items-center gap-1.5 text-cyan"><Loader2 size={12} className="animate-spin" /> {modelDownload.model} · {modelDownload.status}</span>
                  <span className="font-mono text-muted">{modelDownload.percent !== undefined ? `${modelDownload.percent}%` : '…'}</span>
                </div>
                <div className="h-1.5 w-full bg-cyan/10"><div className="h-full bg-cyan shadow-[0_0_10px_#00F0FF] transition-all" style={{ width: `${modelDownload.percent ?? 3}%` }} /></div>
                <div className="mt-1 flex justify-between font-mono text-[0.62rem] text-muted">
                  <span>{formatBytes(modelDownload.completed)} / {formatBytes(modelDownload.total)}</span>
                </div>
              </div>
            )}
            {modelDownload.error && <div className="border border-danger/35 bg-danger/10 p-2 text-[0.7rem] text-danger">{modelDownload.error}</div>}
            <p className="text-[0.68rem] text-muted">You can continue without downloading the model. Text commands like “open Chrome”, “what time is it” and “remember that…” still work. You can download the model later in Settings &gt; Artificial Intelligence.</p>
          </div>
        </div>
      )}

      {step === 3 && (
        <div className="space-y-3">
          <h3 className="font-display text-[0.8rem] uppercase tracking-[0.2em] text-cyan">Voice components</h3>
          <div className="space-y-2">
            <div className="flex items-center justify-between gap-2 border border-cyan/12 bg-navy/40 px-3 py-2">
              <div>
                <div className="text-sm text-ink">Audio devices</div>
                <div className="text-[0.68rem] text-muted">{comp?.audio?.ok ? `${comp?.audio?.inputs} microphone(s), ${comp?.audio?.outputs} speaker(s) detected` : comp?.audio?.detail || 'Checking…'}</div>
              </div>
              <StepIcon ok={!!comp?.audio?.ok} />
            </div>
            <div className="flex items-center justify-between gap-2 border border-cyan/12 bg-navy/40 px-3 py-2">
              <div className="min-w-0">
                <div className="text-sm text-ink">Speech recognition (Faster-Whisper)</div>
                <div className="text-[0.68rem] text-muted">{comp?.stt?.ok ? 'Ready. The Whisper model downloads automatically on first use.' : comp?.stt?.detail || 'Checking…'}</div>
              </div>
              <div className="flex shrink-0 items-center gap-1.5">
                {comp?.stt?.ok ? <StepIcon ok /> : null}
                <button type="button" className="btn-ghost !py-1.5 !text-[0.68rem]" disabled={!comp?.stt?.ok || sttDownload.active} onClick={() => downloadStt(settings.voice.stt_quality)}>
                  <Download size={12} /> {sttDownload.active ? 'Downloading…' : 'Pre-download model'}
                </button>
              </div>
            </div>
            <div className="flex items-center justify-between gap-2 border border-cyan/12 bg-navy/40 px-3 py-2">
              <div className="min-w-0">
                <div className="text-sm text-ink">Speech voice <span className="font-mono text-cyan">{settings.voice.voice}</span></div>
                <div className="text-[0.68rem] text-muted">Calm British male voice · about 60 MB</div>
              </div>
              {comp?.voice?.ok ? <StepIcon ok /> : (
                <button type="button" className="btn-holo !py-1.5 shrink-0" disabled={!comp?.voice?.library || voiceDownload.active || !comp?.voice?.ok && false} onClick={() => downloadVoice(settings.voice.voice)}>
                  <Download size={12} /> {voiceDownload.active ? 'Downloading…' : 'Download voice'}
                </button>
              )}
            </div>
            {voiceDownload.error && <div className="border border-danger/35 bg-danger/10 p-2 text-[0.7rem] text-danger">{voiceDownload.error}</div>}
            <div className="flex flex-wrap gap-1.5 border border-cyan/12 bg-navy/40 px-3 py-2.5">
              <button type="button" className="btn-ghost !py-1.5 !text-[0.7rem]" onClick={() => testSpeaker()}><Speaker size={12} /> Test speakers</button>
              <button type="button" className="btn-ghost !py-1.5 !text-[0.7rem]" onClick={() => testMic()}><Mic size={12} /> Test microphone (2 s)</button>
              <button type="button" className="btn-ghost !py-1.5 !text-[0.7rem]" onClick={loadStatus} disabled={checking}><Volume2 size={12} /> {checking ? 'Checking…' : 'Refresh status'}</button>
            </div>
            <p className="text-[0.68rem] text-muted">You can continue without voice. JARVIS will still work through text and the microphone push-to-talk button once speech recognition is available.</p>
          </div>
        </div>
      )}

      {step === 4 && (
        <div className="space-y-3">
          <h3 className="font-display text-[0.8rem] uppercase tracking-[0.2em] text-cyan">Permissions</h3>
          <p className="text-[0.76rem] leading-relaxed text-muted">You stay in control. Permissions can be changed at any time in Settings &gt; Privacy &amp; Security.</p>
          <div className="space-y-1">
            <div className="flex items-center justify-between gap-3 border-b border-cyan/8 py-2.5">
              <div>
                <div className="text-sm text-ink">Microphone</div>
                <div className="text-[0.68rem] text-muted">Wake word “{settings.voice.wake_word}”, voice commands, speech recognition. Audio stays on this computer.</div>
              </div>
              <Toggle checked={settings.privacy.microphone_permission} onChange={(v) => updateSettings({ privacy: { microphone_permission: v } })} />
            </div>
            <div className="flex items-center justify-between gap-3 border-b border-cyan/8 py-2.5">
              <div>
                <div className="text-sm text-ink">Camera</div>
                <div className="text-[0.68rem] text-muted">Hand tracking and gesture control. The camera only turns on when you enable Hand Tracking.</div>
              </div>
              <Toggle checked={settings.privacy.camera_permission} onChange={(v) => updateSettings({ privacy: { camera_permission: v } })} />
            </div>
            <div className="flex items-center justify-between gap-3 border-b border-cyan/8 py-2.5">
              <div>
                <div className="text-sm text-ink">Desktop automation</div>
                <div className="text-[0.68rem] text-muted">Open allowlisted applications, control media and volume, open websites. Destructive actions always ask for confirmation.</div>
              </div>
              <Toggle checked={settings.privacy.desktop_automation_enabled} onChange={(v) => updateSettings({ privacy: { desktop_automation_enabled: v } })} />
            </div>
            <div className="flex items-center justify-between gap-3 py-2.5">
              <div>
                <div className="text-sm text-ink">Windows notifications</div>
                <div className="text-[0.68rem] text-muted">Reminder and timer alerts.</div>
              </div>
              <Toggle checked={settings.privacy.notifications_enabled} onChange={(v) => updateSettings({ privacy: { notifications_enabled: v } })} />
            </div>
          </div>
          <div className="flex items-start gap-2 border border-cyan/20 bg-cyan/5 p-2.5 text-[0.7rem] leading-relaxed text-muted">
            <Shield size={14} className="mt-0.5 shrink-0 text-cyan" />
            Windows may also ask for microphone and camera access the first time. If you see an empty preview or silent microphone, enable them in Windows Settings → Privacy &amp; security.
          </div>
        </div>
      )}

      {step === 5 && (
        <div className="space-y-3">
          <h3 className="font-display text-[0.8rem] uppercase tracking-[0.2em] text-cyan">Finish setup</h3>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="block">
              <span className="mb-1 block text-[0.68rem] uppercase tracking-wider text-muted">What should JARVIS call you?</span>
              <input className="holo-input !text-xs" placeholder="Your name (optional)" value={name} onChange={(e) => setName(e.target.value)} />
            </label>
            <label className="block">
              <span className="mb-1 block text-[0.68rem] uppercase tracking-wider text-muted">Preferred form of address</span>
              <input className="holo-input !text-xs" placeholder="Sir" value={form} onChange={(e) => setForm(e.target.value)} />
            </label>
          </div>
          <div className="flex items-center justify-between gap-3 border border-cyan/12 bg-navy/40 px-3 py-2.5">
            <div>
              <div className="text-sm text-ink">Startup greeting</div>
              <div className="text-[0.68rem] text-muted">JARVIS greets you when the app opens.</div>
            </div>
            <Toggle checked={settings.general.startup_greeting} onChange={(v) => updateSettings({ general: { startup_greeting: v } })} />
          </div>
          <div className="grid gap-2 sm:grid-cols-2">
            <div className="flex items-center justify-between gap-2 border border-cyan/12 bg-navy/40 px-3 py-2 text-[0.74rem]">
              <span className="text-muted">AI service</span>
              <StatusDot ok={!!comp?.ollama?.ok} warn={false} label={comp?.ollama?.ok ? 'Connected' : 'Offline (optional)'} />
            </div>
            <div className="flex items-center justify-between gap-2 border border-cyan/12 bg-navy/40 px-3 py-2 text-[0.74rem]">
              <span className="text-muted">AI model</span>
              <StatusDot ok={!!comp?.model?.ok} warn={false} label={comp?.model?.ok ? 'Ready' : 'Not downloaded'} />
            </div>
            <div className="flex items-center justify-between gap-2 border border-cyan/12 bg-navy/40 px-3 py-2 text-[0.74rem]">
              <span className="text-muted">Voice output</span>
              <StatusDot ok={!!comp?.voice?.ok} warn={false} label={comp?.voice?.ok ? 'Ready' : 'Not downloaded'} />
            </div>
            <div className="flex items-center justify-between gap-2 border border-cyan/12 bg-navy/40 px-3 py-2 text-[0.74rem]">
              <span className="text-muted">Speech recognition</span>
              <StatusDot ok={!!comp?.stt?.ok} warn={false} label={comp?.stt?.ok ? 'Available' : 'Unavailable'} />
            </div>
          </div>
          <p className="text-[0.7rem] leading-relaxed text-muted">
            You can re-run this wizard at any time from Settings &gt; General. Your memories, notes and settings are always preserved.
          </p>
        </div>
      )}

      {/* Footer navigation */}
      <div className="mt-5 flex items-center justify-between gap-2 border-t border-cyan/10 pt-3">
        <button type="button" className="btn-ghost !py-1.5 !text-[0.7rem]" onClick={() => setStep((s) => Math.max(0, s - 1))} disabled={step === 0}>
          <ArrowLeft size={12} /> Back
        </button>
        <div className="flex items-center gap-2">
          {step >= 1 && step < 5 && <button type="button" className="btn-ghost !py-1.5 !text-[0.7rem]" onClick={skipSetup}>Skip setup</button>}
          {step < 5 ? (
            <button type="button" className="btn-holo" onClick={() => setStep((s) => Math.min(5, s + 1))}>
              {step === 0 ? 'Next' : step === 4 ? 'Personalise' : 'Continue'} <ArrowRight size={13} />
            </button>
          ) : (
            <button type="button" className="btn-holo" disabled={finishing} onClick={finish}>
              {finishing ? <Loader2 size={13} className="animate-spin" /> : <MonitorCheck size={13} />} {finishing ? 'Finishing…' : 'Finish & open JARVIS'}
            </button>
          )}
        </div>
      </div>
    </Modal>
  );
}
