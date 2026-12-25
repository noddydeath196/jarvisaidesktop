import { create } from 'zustand';
import { api, initBackend, wsUrl } from '../services/api';
import { JarvisSocket, type SocketStatus } from '../services/socket';
import { setCameraBus } from '../services/cameraBus';
import { audioBus, pttRecorder, speechPlayer, startMicMonitor, stopMicMonitor, micMonitorActive } from '../audio/audioEngine';
import type {
  AiStatus, AppItem, CameraStatus, ChatMessage, DiagnosticCheck, GestureEvent, LogEntry, MemoryItem,
  NoteItem, PendingAction, ReminderItem, Settings, TabId, TimerItem, Toast, Vitals, VoiceOption, VoiceStatus, WeatherData,
} from '../types';

export const DEFAULT_SETTINGS: Settings = {
  general: { user_name: '', form_of_address: 'Sir', language: 'en', start_with_windows: false, minimize_to_tray: true, startup_greeting: true, always_on_top: false, setup_complete: false },
  ai: { ollama_url: 'http://127.0.0.1:11434', model: 'qwen3.5:4b', context_size: 4096, temperature: 0.7, max_tokens: 512, fast_mode: true, reasoning_mode: false, auto_start_ollama: true, keep_alive: '10m' },
  voice: { enabled: true, wake_word: 'jarvis', wake_sensitivity: 0.5, voice: 'en_GB-alan-medium', speech_rate: 1.0, speech_volume: 1.0, stt_quality: 'base', input_device: null, output_device: null, auto_listen: true, multilingual: false },
  camera: { enabled: false, device_id: 0, resolution: '640x480', tracking_fps: 15, quality: 'medium', mirror_preview: true, gestures: { open_palm: true, pinch_drag: true, two_hand_zoom: true, swipe: true, thumbs_up: true, fist: true, victory: true } },
  appearance: { transparency: 0.92, animation_intensity: 1.0, globe_quality: 'high', accent_color: '#00F0FF', font_size: 1.0, fullscreen: false, reduced_motion: false, performance_mode: false },
  weather: { location_name: 'London', latitude: 51.5072, longitude: -0.1276, unit: 'celsius', auto_update: true },
  privacy: { microphone_permission: false, camera_permission: false, desktop_automation_enabled: true, notifications_enabled: true, diagnostic_logs: true },
  advanced: { telemetry_interval_ms: 1000 },
};

export interface DownloadState {
  active: boolean;
  model?: string;
  status: string;
  completed?: number;
  total?: number;
  percent?: number;
  error?: string;
}

interface JarvisState {
  booted: boolean;
  connection: SocketStatus;
  reconnectAttempt: number;
  tab: TabId;
  settings: Settings;
  settingsOpen: boolean;
  settingsSection: string;
  commandCenterOpen: boolean;
  onboardingOpen: boolean;
  compact: boolean;
  sleepMode: boolean;
  vitals: Vitals | null;
  logs: LogEntry[];
  conversation: ChatMessage[];
  streamingText: string;
  streamingRequestId: string | null;
  assistantState: string;
  errorDetail: string | null;
  pending: PendingAction | null;
  aiStatus: AiStatus;
  voiceStatus: VoiceStatus;
  cameraStatus: CameraStatus;
  voiceOptions: VoiceOption[];
  gestureActive: boolean;
  lastGesture: GestureEvent | null;
  gestureLabel: string;
  weather: WeatherData | null;
  weatherLoading: boolean;
  memories: MemoryItem[];
  notes: NoteItem[];
  reminders: ReminderItem[];
  timers: TimerItem[];
  apps: AppItem[];
  modelDownload: DownloadState;
  voiceDownload: DownloadState;
  sttDownload: DownloadState;
  voiceAssetMissing: string | null;
  diagnostics: DiagnosticCheck[] | null;
  diagnosticsSummary: { pass: number; fail: number; skipped: number } | null;
  diagnosticsRunning: boolean;
  repairResult: { success: boolean; actions: { action: string; success: boolean; detail?: string; error?: string }[] } | null;
  micTestResult: { success: boolean; rms?: number; peak?: number; signal_detected?: boolean; error?: string } | null;
  pttRecording: boolean;
  transcribing: boolean;
  toasts: Toast[];
  audioOutputLabel: string;
  hardwareInfo: Record<string, unknown> | null;
  modelPullSpeed: number;

  // actions
  connect: () => void;
  handleMessage: (msg: Record<string, unknown>) => void;
  sendChat: (text: string) => boolean;
  cancelGeneration: () => void;
  setTab: (tab: TabId) => void;
  openSettings: (section?: string) => void;
  closeSettings: () => void;
  setCommandCenterOpen: (open: boolean) => void;
  setOnboardingOpen: (open: boolean) => void;
  dismissBoot: () => void;
  updateSettings: (patch: Record<string, unknown>) => Promise<void>;
  resetSettings: (section?: string) => Promise<void>;
  refreshAll: () => Promise<void>;
  refreshMemories: () => Promise<void>;
  refreshProductivity: () => Promise<void>;
  refreshStatus: () => Promise<void>;
  refreshWeather: (location?: string, force?: boolean) => Promise<void>;
  refreshAi: () => Promise<void>;
  refreshApps: () => Promise<void>;
  setWeatherLocation: (name: string, latitude: number, longitude: number) => Promise<void>;
  toggleCamera: (enabled: boolean) => Promise<void>;
  toggleVoice: (enabled: boolean) => Promise<void>;
  toggleSleep: () => Promise<void>;
  togglePtt: () => Promise<void>;
  testMic: () => Promise<void>;
  testSpeaker: () => Promise<void>;
  speakPreview: (text: string) => Promise<void>;
  downloadVoice: (voice?: string) => Promise<void>;
  downloadStt: (quality?: string) => Promise<void>;
  pullModel: (model?: string) => Promise<void>;
  selectModel: (model: string) => Promise<void>;
  runDiagnostics: () => Promise<void>;
  repair: () => Promise<void>;
  wipeData: () => Promise<void>;
  launchApp: (query: string) => Promise<void>;
  closeApp: (query: string) => Promise<boolean>;
  media: (action: string) => Promise<void>;
  quickCommand: (raw: string) => Promise<void>;
  addMemory: (content: string, category: string, pinned?: boolean) => Promise<void>;
  updateMemory: (id: number, patch: Record<string, unknown>) => Promise<void>;
  deleteMemory: (id: number) => Promise<void>;
  clearMemories: () => Promise<void>;
  importMemories: (data: unknown, replace: boolean) => Promise<void>;
  addNote: (title: string, content: string) => Promise<void>;
  updateNote: (id: number, title: string, content: string) => Promise<void>;
  deleteNote: (id: number) => Promise<void>;
  addReminder: (text: string, when: string) => Promise<boolean>;
  deleteReminder: (id: number) => Promise<void>;
  addTimer: (seconds: number, label: string) => Promise<void>;
  cancelTimer: (id: string) => Promise<void>;
  pushToast: (kind: Toast['kind'], title: string, message?: string) => void;
  dismissToast: (id: number) => void;
}

let socket: JarvisSocket | null = null;
let connectSeq = 0;
let toastSeq = 1;
let lastVoiceToast = 0;

function mergeDeep<T>(base: T, patch: Record<string, unknown>): T {
  const out: Record<string, unknown> = { ...(base as Record<string, unknown>) };
  for (const [k, v] of Object.entries(patch)) {
    const cur = out[k];
    if (v && typeof v === 'object' && !Array.isArray(v) && cur && typeof cur === 'object' && !Array.isArray(cur)) {
      out[k] = mergeDeep(cur, v as Record<string, unknown>);
    } else {
      out[k] = v;
    }
  }
  return out as T;
}

function newRequestId(): string {
  try {
    return crypto.randomUUID().slice(0, 12);
  } catch {
    return Math.random().toString(36).slice(2, 14);
  }
}

function playWakeChime() {
  try {
    const Ctor = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    const ctx = new Ctor();
    const now = ctx.currentTime;
    [880, 1320].forEach((freq, i) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = 'sine';
      osc.frequency.value = freq;
      gain.gain.setValueAtTime(0.0001, now + i * 0.12);
      gain.gain.exponentialRampToValueAtTime(0.12, now + i * 0.12 + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + i * 0.12 + 0.18);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now + i * 0.12);
      osc.stop(now + i * 0.12 + 0.22);
    });
    setTimeout(() => ctx.close().catch(() => undefined), 800);
  } catch { /* audio not available */ }
}

const TABS: TabId[] = ['overview', 'memory', 'activity'];

export const useJarvis = create<JarvisState>((set, get) => ({
  booted: false,
  connection: 'closed',
  reconnectAttempt: 0,
  tab: 'overview',
  settings: DEFAULT_SETTINGS,
  settingsOpen: false,
  settingsSection: 'general',
  commandCenterOpen: false,
  onboardingOpen: false,
  compact: false,
  sleepMode: false,
  vitals: null,
  logs: [],
  conversation: [],
  streamingText: '',
  streamingRequestId: null,
  assistantState: 'idle',
  errorDetail: null,
  pending: null,
  aiStatus: { ollama_url: 'http://127.0.0.1:11434', ollama_ok: false, ollama_version: null, models: [], model: 'qwen3.5:4b', model_available: false, last_error: null, state: 'idle' },
  voiceStatus: { running: false, state: 'off', available: false, stt_available: false, tts_available: false, voice_installed: false },
  cameraStatus: { running: false, error: null, gesture: 'none', fps: 0, opencv: false, mediapipe: false },
  voiceOptions: [],
  gestureActive: false,
  lastGesture: null,
  gestureLabel: 'none',
  weather: null,
  weatherLoading: false,
  memories: [],
  notes: [],
  reminders: [],
  timers: [],
  apps: [],
  modelDownload: { active: false, status: '' },
  voiceDownload: { active: false, status: '' },
  sttDownload: { active: false, status: '' },
  voiceAssetMissing: null,
  diagnostics: null,
  diagnosticsSummary: null,
  diagnosticsRunning: false,
  repairResult: null,
  micTestResult: null,
  pttRecording: false,
  transcribing: false,
  toasts: [],
  audioOutputLabel: 'System default',
  hardwareInfo: null,
  modelPullSpeed: 0,

  connect: () => {
    const seq = ++connectSeq;
    socket?.close();
    socket = null;
    initBackend()
      .then(() => {
        if (seq !== connectSeq) return;
        socket = new JarvisSocket(wsUrl(), (msg) => get().handleMessage(msg), (status, attempt) => {
          if (seq !== connectSeq) return;
          set({ connection: status, reconnectAttempt: attempt || 0 });
          if (status === 'open') {
            set({ booted: true });
          }
        });
        socket.connect();
      })
      .catch(() => {
        if (seq !== connectSeq) return;
        // Backend not ready yet: show progress and try again shortly.
        set({ connection: 'reconnecting', reconnectAttempt: (get().reconnectAttempt || 0) + 1 });
        window.setTimeout(() => {
          if (seq === connectSeq) get().connect();
        }, 2000);
      });
    speechPlayer.setHooks(
      (duration) => {
        socket?.send({ type: 'speech_started', duration });
        set({ assistantState: 'speaking' });
      },
      () => {
        socket?.send({ type: 'speech_done' });
        set((s) => ({ assistantState: s.assistantState === 'speaking' ? 'idle' : s.assistantState }));
      },
    );
  },

  dismissBoot: () => set({ booted: true }),

  handleMessage: (msg) => {
    const type = msg.type as string;
    const getState = get;
    switch (type) {
      case 'hello': {
        const settings = msg.settings as Settings;
        const conv = ((msg.conversation as ChatMessage[]) || []).map((m) => ({ ...m }));
        set({
          settings: mergeDeep(DEFAULT_SETTINGS, settings as unknown as Record<string, unknown>),
          logs: (msg.logs as LogEntry[]) || [],
          conversation: conv,
          aiStatus: { ...getState().aiStatus, ...(msg.ai as AiStatus) },
          voiceStatus: { ...getState().voiceStatus, ...(msg.voice as VoiceStatus) },
          cameraStatus: { ...getState().cameraStatus, ...(msg.camera as CameraStatus) },
          assistantState: (msg.state as string) || 'idle',
          pending: (msg.pending as PendingAction) || null,
          weather: (msg.weather as WeatherData) || getState().weather,
          hardwareInfo: (msg.hardware as Record<string, unknown>) || null,
          voiceOptions: Object.entries((msg.voice_catalog as Record<string, { label: string; language: string; quality: string }>) || {}).map(([id, v]) => ({ id, label: v.label, language: v.language, quality: v.quality })),
          onboardingOpen: !settings?.general?.setup_complete,
        });
        speechPlayer.setVolume(settings?.voice?.speech_volume ?? 1);
        getState().refreshAll();
        break;
      }
      case 'telemetry':
        set({ vitals: msg.vitals as Vitals });
        break;
      case 'log': {
        const entry = msg.entry as LogEntry;
        set((s) => ({ logs: [...s.logs.slice(-399), entry] }));
        break;
      }
      case 'user_message': {
        const text = String(msg.text || '');
        set((s) => {
          const last = s.conversation[s.conversation.length - 1];
          if (last && last.role === 'user' && last.content === text) return {};
          return { conversation: [...s.conversation.slice(-99), { role: 'user', content: text }] };
        });
        break;
      }
      case 'assistant_state':
        set({ assistantState: String(msg.state || 'idle'), errorDetail: msg.state === 'error' ? String(msg.detail || 'AI error') : null });
        break;
      case 'assistant_start':
        set({ streamingText: '', streamingRequestId: String(msg.request_id || ''), assistantState: 'thinking', errorDetail: null });
        break;
      case 'assistant_token':
        if (String(msg.request_id || '') === getState().streamingRequestId || !getState().streamingRequestId) {
          set((s) => ({ streamingText: s.streamingText + String(msg.token || '') }));
        }
        break;
      case 'assistant_done': {
        const text = String(msg.text || '');
        set((s) => ({
          conversation: [...s.conversation.slice(-99), { role: 'assistant', content: text }],
          streamingText: '',
          streamingRequestId: null,
        }));
        break;
      }
      case 'assistant_error': {
        const error = String(msg.error || 'The AI engine reported an error.');
        set((s) => ({
          conversation: [...s.conversation.slice(-99), { role: 'assistant', content: error, error: true }],
          streamingText: '',
          streamingRequestId: null,
          assistantState: 'error',
          errorDetail: error,
        }));
        break;
      }
      case 'assistant_cancelled':
        set({ streamingText: '', streamingRequestId: null, assistantState: 'idle' });
        break;
      case 'speech': {
        const audio = String(msg.audio || '');
        if (!audio) break;
        const reqId = msg.request_id as string | undefined;
        speechPlayer.enqueueWav(audio, { requestId: reqId, notifyServer: true }).catch(() => {
          socket?.send({ type: 'speech_done' });
          set({ assistantState: 'idle' });
        });
        break;
      }
      case 'pending':
        set({ pending: (msg.pending as PendingAction) || null });
        break;
      case 'ai_status':
        set((s) => ({ aiStatus: { ...s.aiStatus, ...(msg as unknown as AiStatus) } }));
        break;
      case 'voice_status':
        set((s) => ({ voiceStatus: { ...s.voiceStatus, ...(msg as unknown as VoiceStatus) } }));
        break;
      case 'voice': {
        if (msg.event === 'wake') {
          playWakeChime();
          set({ assistantState: 'listening', gestureActive: false });
          getState().pushToast('info', 'Wake word detected', 'Listening for your command, Sir.');
        } else if (msg.event === 'transcript') {
          const text = String(msg.text || '').trim();
          if (text) getState().sendChat(text);
        } else if (msg.event === 'error') {
          const now = Date.now();
          if (now - lastVoiceToast > 5000) {
            lastVoiceToast = now;
            getState().pushToast('error', 'Voice error', String(msg.error || 'Voice processing failed'));
          }
        } else if (msg.state === 'listening') {
          set({ assistantState: 'listening' });
        } else if (msg.state === 'sleeping') {
          set((s) => ({ assistantState: s.assistantState === 'listening' ? 'idle' : s.assistantState }));
        } else if (msg.state === 'off' && msg.error) {
          getState().pushToast('error', 'Voice service stopped', String(msg.error));
        }
        if (msg.state) set((s) => ({ voiceStatus: { ...s.voiceStatus, state: String(msg.state) } }));
        break;
      }
      case 'camera':
        set((s) => ({
          cameraStatus: {
            ...s.cameraStatus,
            running: msg.running !== undefined ? Boolean(msg.running) : s.cameraStatus.running,
            error: msg.error !== undefined ? (msg.error as string | null) : (msg.running ? null : s.cameraStatus.error),
            gesture: msg.gesture !== undefined ? String(msg.gesture) : s.cameraStatus.gesture,
            fps: msg.fps !== undefined ? Number(msg.fps) : s.cameraStatus.fps,
          },
          gestureLabel: msg.gesture !== undefined ? String(msg.gesture) : s.gestureLabel,
        }));
        break;
      case 'camera_frame':
        setCameraBus({
          image: `data:image/jpeg;base64,${String(msg.image || '')}`,
          gesture: String(msg.gesture || 'none'),
          fps: Number(msg.fps || 0),
          hands: Number(msg.hands || 0),
        });
        break;
      case 'gesture': {
        const ev = msg as unknown as GestureEvent;
        const g = { ...ev, ts: Date.now() };
        set({ lastGesture: g, gestureLabel: String(ev.gesture || 'none') });
        const action = String(ev.action || '');
        if (action === 'activate_gesture_interaction') set({ gestureActive: true });
        else if (action === 'previous_panel' || action === 'next_panel') {
          const idx = TABS.indexOf(getState().tab);
          const next = action === 'next_panel' ? (idx + 1) % TABS.length : (idx - 1 + TABS.length) % TABS.length;
          set({ tab: TABS[next] });
        } else if (action === 'voice_listen') {
          if (getState().voiceStatus.running) {
            socket?.send({ type: 'ptt' });
          } else {
            getState().togglePtt();
          }
        } else if (action === 'sleep_mute') {
          getState().toggleSleep();
        } else if (action === 'toggle_media') {
          getState().media('play_pause');
        }
        break;
      }
      case 'memory_changed': {
        if (Array.isArray(msg.memories)) set({ memories: msg.memories as MemoryItem[] });
        getState().refreshProductivity();
        break;
      }
      case 'settings_changed':
        if (msg.settings) {
          const s = mergeDeep(DEFAULT_SETTINGS, msg.settings as Record<string, unknown>);
          set({ settings: s });
          set((st) => ({ sleepMode: !s.voice.enabled && !s.privacy.microphone_permission ? st.sleepMode : st.sleepMode }));
        }
        break;
      case 'weather':
        set({ weather: (msg.weather as WeatherData) || getState().weather, weatherLoading: false });
        break;
      case 'media': {
        const res = msg.result as { success?: boolean; error?: string } | undefined;
        if (res && res.success === false) getState().pushToast('warn', 'Media control', res.error || 'This action is not available on this system.');
        break;
      }
      case 'ai_pull': {
        const total = Number(msg.total || 0);
        const completed = Number(msg.completed || 0);
        const status = String(msg.status || '');
        const active = !['success', 'error'].includes(status);
        set({
          modelDownload: {
            active,
            model: String(msg.model || ''),
            status,
            total,
            completed,
            percent: total > 0 ? Math.min(100, Math.round((completed / total) * 100)) : status === 'success' ? 100 : undefined,
            error: msg.error ? String(msg.error) : undefined,
          },
        });
        if (status === 'success') {
          getState().pushToast('success', 'AI model ready', `${String(msg.model || '')} is installed.`);
          getState().refreshAi();
        } else if (status === 'error') {
          getState().pushToast('error', 'Model download failed', String(msg.error || 'Ollama did not complete the download.'));
        }
        break;
      }
      case 'voice_download': {
        const status = String(msg.status || '');
        set({ voiceDownload: { active: status === 'started', model: String(msg.voice || ''), status, error: msg.error ? String(msg.error) : undefined } });
        if (status === 'done') {
          set({ voiceAssetMissing: null });
          getState().pushToast('success', 'Voice ready', 'The speech voice finished downloading.');
          getState().refreshStatus();
        } else if (status === 'error') {
          getState().pushToast('error', 'Voice download failed', String(msg.error || ''));
        }
        break;
      }
      case 'stt_download': {
        const status = String(msg.status || '');
        set({ sttDownload: { active: status === 'started', model: String(msg.quality || ''), status, error: msg.error ? String(msg.error) : undefined } });
        if (status === 'done') getState().pushToast('success', 'Speech recognition ready', 'The Whisper model is downloaded.');
        else if (status === 'error') getState().pushToast('error', 'Speech model download failed', String(msg.error || ''));
        break;
      }
      case 'voice_asset_missing':
        set({ voiceAssetMissing: String(msg.voice || '') });
        break;
      case 'reminder': {
        const rem = msg.reminder as ReminderItem;
        getState().pushToast('info', 'Reminder', rem?.text || '');
        if (window.jarvis) window.jarvis.app.showNotification('J.A.R.V.I.S. Reminder', rem?.text || '').catch(() => undefined);
        getState().refreshProductivity();
        break;
      }
      case 'timer_fired': {
        const t = msg.timer as { label?: string };
        getState().pushToast('info', 'Timer finished', t?.label || '');
        getState().refreshProductivity();
        break;
      }
      case 'settings_updated':
        break;
      default:
        break;
    }
  },

  pushToast: (kind, title, message) => {
    const id = toastSeq++;
    set((s) => ({ toasts: [...s.toasts.slice(-4), { id, kind, title, message }] }));
    window.setTimeout(() => get().dismissToast(id), 5000);
  },
  dismissToast: (id) => set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) })),
  setTab: (tab) => set({ tab }),
  openSettings: (section) => set({ settingsOpen: true, settingsSection: section || get().settingsSection }),
  closeSettings: () => set({ settingsOpen: false }),
  setCommandCenterOpen: (open) => set({ commandCenterOpen: open }),
  setOnboardingOpen: (open) => set({ onboardingOpen: open }),

  sendChat: (text) => {
    const trimmed = text.trim();
    if (!trimmed) return false;
    // Quick commands typed into any chat input are handled locally (notes, timers, settings...).
    if (trimmed.startsWith('/')) {
      void get().quickCommand(trimmed);
      return true;
    }
    if (!socket || !socket.isOpen) {
      get().pushToast('error', 'Not connected', 'The JARVIS backend is not connected yet.');
      return false;
    }
    const requestId = newRequestId();
    set({ streamingText: '', streamingRequestId: requestId, assistantState: 'thinking', errorDetail: null });
    socket.send({ type: 'chat', text: trimmed, request_id: requestId });
    return true;
  },

  cancelGeneration: () => {
    socket?.send({ type: 'cancel' });
    speechPlayer.stop();
    set({ streamingText: '', streamingRequestId: null, assistantState: 'idle' });
  },

  updateSettings: async (patch) => {
    const before = get().settings;
    const optimistic = mergeDeep(before, patch);
    set({ settings: optimistic });
    try {
      const res = await api<{ settings: Settings }>('/api/settings', { method: 'PUT', body: { settings: patch } });
      set({ settings: mergeDeep(DEFAULT_SETTINGS, res.settings as unknown as Record<string, unknown>) });
      speechPlayer.setVolume(res.settings.voice.speech_volume);
      const voicePatch = patch.voice as Record<string, unknown> | undefined;
      if (voicePatch && 'output_device' in voicePatch) {
        speechPlayer.setOutputDevice(res.settings.voice.output_device !== null ? String(res.settings.voice.output_device) : null);
      }
    } catch (err) {
      set({ settings: before });
      get().pushToast('error', 'Settings not saved', err instanceof Error ? err.message : String(err));
    }
  },

  resetSettings: async (section) => {
    try {
      const res = await api<{ settings: Settings }>('/api/settings/reset', { method: 'POST', body: section ? { section } : {} });
      set({ settings: mergeDeep(DEFAULT_SETTINGS, res.settings as unknown as Record<string, unknown>) });
      get().pushToast('success', 'Settings restored', section ? `${section} settings were reset.` : 'All settings were reset to defaults.');
      get().refreshStatus();
    } catch (err) {
      get().pushToast('error', 'Reset failed', err instanceof Error ? err.message : String(err));
    }
  },

  refreshAll: async () => {
    await get().refreshStatus();
    await Promise.all([get().refreshMemories(), get().refreshProductivity(), get().refreshApps(), get().refreshAi()]);
    get().refreshWeather();
  },

  refreshStatus: async () => {
    try {
      const [status, voice, camera] = await Promise.all([
        api<Record<string, unknown>>('/api/status'),
        api<VoiceStatus>('/api/voice/status'),
        api<CameraStatus>('/api/camera/status'),
      ]);
      set((s) => ({
        aiStatus: { ...s.aiStatus, ...(status.ai as AiStatus) },
        voiceStatus: { ...s.voiceStatus, ...voice },
        cameraStatus: { ...s.cameraStatus, ...camera, devices: camera.devices },
        assistantState: String(status.state || s.assistantState),
        pending: (status.pending as PendingAction) || null,
      }));
    } catch { /* socket events will update state when connected */ }
  },

  refreshMemories: async () => {
    try {
      const r = await api<{ memories: MemoryItem[] }>('/api/memory');
      set({ memories: r.memories });
    } catch { /* ignore */ }
  },

  refreshProductivity: async () => {
    try {
      const [notes, reminders, timers] = await Promise.all([
        api<{ notes: NoteItem[] }>('/api/notes'),
        api<{ reminders: ReminderItem[] }>('/api/reminders'),
        api<{ timers: TimerItem[] }>('/api/timers'),
      ]);
      set({ notes: notes.notes, reminders: reminders.reminders, timers: timers.timers });
    } catch { /* ignore */ }
  },

  refreshWeather: async (location, force) => {
    set({ weatherLoading: true });
    try {
      const q = location ? `?location=${encodeURIComponent(location)}` : force ? '?refresh=true' : '';
      const r = await api<{ success: boolean; weather: WeatherData | null; error?: string }>(`/api/weather${q}`);
      if (r.success && r.weather) set({ weather: r.weather, weatherLoading: false });
      else set({ weatherLoading: false });
    } catch {
      set({ weatherLoading: false });
    }
  },

  setWeatherLocation: async (name, latitude, longitude) => {
    set({ weatherLoading: true });
    try {
      const r = await api<{ success: boolean; weather: WeatherData }>('/api/weather/location', { body: { name, latitude, longitude } });
      set({ weather: r.weather, weatherLoading: false });
    } catch (err) {
      set({ weatherLoading: false });
      get().pushToast('error', 'Weather location', err instanceof Error ? err.message : String(err));
    }
  },

  refreshAi: async () => {
    try {
      const r = await api<AiStatus>('/api/ai/models');
      set((s) => ({ aiStatus: { ...s.aiStatus, ollama_ok: r.ollama_ok, models: r.models, model_available: r.model_available } }));
    } catch { /* ignore */ }
  },

  refreshApps: async () => {
    try {
      const r = await api<{ applications: AppItem[] }>('/api/system/apps');
      set({ apps: r.applications });
    } catch { /* ignore */ }
  },

  toggleCamera: async (enabled) => {
    try {
      if (enabled && !get().settings.privacy.camera_permission) {
        await get().updateSettings({ privacy: { camera_permission: true } });
      }
      const res = await api<{ success: boolean; error?: string }>(enabled ? '/api/camera/start' : '/api/camera/stop');
      if (!res.success) {
        get().pushToast('error', 'Camera', res.error || 'Could not start the camera.');
        if (enabled && !get().settings.privacy.camera_permission) await get().updateSettings({ camera: { enabled: false } });
      }
      await get().refreshStatus();
    } catch (err) {
      get().pushToast('error', 'Camera', err instanceof Error ? err.message : String(err));
    }
  },

  toggleVoice: async (enabled) => {
    try {
      if (enabled && !get().settings.privacy.microphone_permission) {
        await get().updateSettings({ privacy: { microphone_permission: true } });
      }
      const res = await api<{ success: boolean; error?: string }>(enabled ? '/api/voice/start' : '/api/voice/stop');
      if (!res.success) get().pushToast('error', 'Voice assistant', res.error || 'Could not start the microphone.');
      await syncMicMonitor();
      await get().refreshStatus();
    } catch (err) {
      get().pushToast('error', 'Voice assistant', err instanceof Error ? err.message : String(err));
    }
  },

  toggleSleep: async () => {
    const next = !get().sleepMode;
    set({ sleepMode: next });
    if (next) {
      socket?.send({ type: 'cancel' });
      speechPlayer.stop();
      await api('/api/voice/stop').catch(() => undefined);
      set({ assistantState: 'sleeping' });
      get().pushToast('info', 'Sleep mode', 'JARVIS is resting. Use the microphone button or wake him from the assistant panel.');
    } else {
      if (get().settings.privacy.microphone_permission && get().settings.voice.enabled) {
        await api('/api/voice/start').catch(() => undefined);
      }
      set({ assistantState: 'idle' });
      get().pushToast('success', 'JARVIS is awake', 'How may I assist you, Sir?');
    }
    get().refreshStatus();
  },

  togglePtt: async () => {
    const state = get();
    if (state.pttRecording) {
      try {
        const { base64, sampleRate, durationMs } = pttRecorder.stop();
        set({ pttRecording: false });
        if (durationMs < 350) {
          get().pushToast('warn', 'Recording too short', 'Hold the microphone button a little longer.');
          return;
        }
        set({ transcribing: true, assistantState: 'thinking' });
        const res = await api<{ success: boolean; text: string; error?: string }>('/api/voice/transcribe', {
          method: 'POST',
          body: { pcm_base64: base64, sample_rate: sampleRate },
        });
        set({ transcribing: false, assistantState: 'idle' });
        if (!res.success) {
          get().pushToast('error', 'Speech recognition', res.error || 'Speech recognition failed.');
          return;
        }
        const text = (res.text || '').trim();
        if (!text) {
          get().pushToast('warn', 'No speech detected', 'I did not catch that. Please try again.');
          return;
        }
        get().sendChat(text);
      } catch (err) {
        set({ pttRecording: false, transcribing: false, assistantState: 'idle' });
        get().pushToast('error', 'Microphone', err instanceof Error ? err.message : String(err));
      }
      return;
    }
    if (get().sleepMode) set({ sleepMode: false });
    if (!get().settings.privacy.microphone_permission) {
      await get().updateSettings({ privacy: { microphone_permission: true } });
    }
    try {
      stopMicMonitor();
      await pttRecorder.start(get().settings.voice.input_device);
      set({ pttRecording: true, assistantState: 'listening' });
      speechPlayer.stop();
    } catch (err) {
      get().pushToast('error', 'Microphone unavailable', err instanceof Error ? err.message : 'Microphone permission was denied. Check Windows microphone privacy settings.');
    }
  },

  testMic: async () => {
    try {
      set({ micTestResult: null });
      const res = await api<{ success: boolean; rms?: number; peak?: number; signal_detected?: boolean; error?: string }>('/api/voice/test-mic', { body: { seconds: 2 } });
      set({ micTestResult: res });
      if (res.success) get().pushToast(res.signal_detected ? 'success' : 'warn', 'Microphone test', res.signal_detected ? `Signal detected (RMS ${res.rms}).` : 'The microphone is very quiet. Check that it is not muted.');
      else get().pushToast('error', 'Microphone test', res.error || 'Test failed.');
    } catch (err) {
      get().pushToast('error', 'Microphone test', err instanceof Error ? err.message : String(err));
    }
  },

  testSpeaker: async () => {
    try {
      const res = await api<{ success: boolean; audio?: string; error?: string; note?: string }>('/api/voice/test-speaker', { body: {} });
      if (res.success && res.audio) {
        await speechPlayer.enqueueWav(res.audio, {});
        get().pushToast('info', 'Speaker test', res.note || 'Playing a test sound.');
      } else get().pushToast('error', 'Speaker test', res.error || 'Could not play a test sound.');
    } catch (err) {
      get().pushToast('error', 'Speaker test', err instanceof Error ? err.message : String(err));
    }
  },

  speakPreview: async (text) => {
    try {
      const res = await api<{ success: boolean; audio?: string; error?: string; needs_download?: boolean }>('/api/voice/tts', { body: { text } });
      if (res.success && res.audio) await speechPlayer.enqueueWav(res.audio, {});
      else {
        get().pushToast('warn', 'Voice preview', res.needs_download ? 'Download the selected voice first.' : res.error || 'Speech synthesis is unavailable.');
      }
    } catch (err) {
      get().pushToast('error', 'Voice preview', err instanceof Error ? err.message : String(err));
    }
  },

  downloadVoice: async (voice) => {
    const v = voice || get().settings.voice.voice;
    set({ voiceDownload: { active: true, model: v, status: 'started' } });
    try {
      const res = await api<{ success: boolean; error?: string }>('/api/voice/download', { body: { voice: v } });
      if (!res.success) {
        set({ voiceDownload: { active: false, model: v, status: 'error', error: res.error } });
        get().pushToast('error', 'Voice download failed', res.error || '');
      }
    } catch (err) {
      set({ voiceDownload: { active: false, model: v, status: 'error', error: String(err) } });
      get().pushToast('error', 'Voice download failed', err instanceof Error ? err.message : String(err));
    }
  },

  downloadStt: async (quality) => {
    const q = quality || get().settings.voice.stt_quality;
    set({ sttDownload: { active: true, model: q, status: 'started' } });
    try {
      const res = await api<{ success: boolean; error?: string }>('/api/voice/download-stt', { body: { quality: q } });
      if (!res.success) {
        set({ sttDownload: { active: false, model: q, status: 'error', error: res.error } });
        get().pushToast('error', 'Speech model download failed', res.error || '');
      }
    } catch (err) {
      set({ sttDownload: { active: false, model: q, status: 'error', error: String(err) } });
      get().pushToast('error', 'Speech model download failed', err instanceof Error ? err.message : String(err));
    }
  },

  pullModel: async (model) => {
    const m = model || get().settings.ai.model;
    if (!socket?.isOpen) {
      get().pushToast('error', 'Not connected', 'The backend is not connected.');
      return;
    }
    set({ modelDownload: { active: true, model: m, status: 'starting', percent: 0 } });
    socket.send({ type: 'pull_model', model: m });
  },

  selectModel: async (model) => {
    try {
      await api('/api/ai/select', { body: { model } });
      await get().updateSettings({ ai: { model } });
      await get().refreshAi();
      get().pushToast('success', 'AI model selected', model);
    } catch (err) {
      get().pushToast('error', 'Model selection failed', err instanceof Error ? err.message : String(err));
    }
  },

  runDiagnostics: async () => {
    set({ diagnosticsRunning: true });
    try {
      const res = await api<{ checks: DiagnosticCheck[]; summary: { pass: number; fail: number; skipped: number } }>('/api/diagnostics/run');
      set({ diagnostics: res.checks, diagnosticsSummary: res.summary, diagnosticsRunning: false });
    } catch (err) {
      set({ diagnosticsRunning: false });
      get().pushToast('error', 'Diagnostics failed', err instanceof Error ? err.message : String(err));
    }
  },

  repair: async () => {
    set({ diagnosticsRunning: true, repairResult: null });
    try {
      const res = await api<{ success: boolean; actions: { action: string; success: boolean; detail?: string; error?: string }[] }>('/api/diagnostics/repair');
      set({ repairResult: res, diagnosticsRunning: false });
      get().pushToast(res.success ? 'success' : 'warn', 'Repair complete', res.success ? 'All repair steps succeeded.' : 'Some steps need attention. See the diagnostics list.');
      get().refreshStatus();
      get().refreshAi();
    } catch (err) {
      set({ diagnosticsRunning: false });
      get().pushToast('error', 'Repair failed', err instanceof Error ? err.message : String(err));
    }
  },

  wipeData: async () => {
    try {
      await api('/api/privacy/wipe', { body: { confirm: true } });
      set({ memories: [], notes: [], reminders: [] });
      get().pushToast('success', 'Personal data deleted', 'Memories, notes, reminders and conversations were removed.');
    } catch (err) {
      get().pushToast('error', 'Delete failed', err instanceof Error ? err.message : String(err));
    }
  },

  launchApp: async (query) => {
    try {
      const res = await api<{ success: boolean; app?: string; error?: string }>('/api/system/apps/launch', { body: { application: query } });
      if (res.success) get().pushToast('success', 'Application launched', res.app || query);
      else get().pushToast('error', 'Could not open application', res.error || query);
    } catch (err) {
      get().pushToast('error', 'Could not open application', err instanceof Error ? err.message : String(err));
    }
  },

  closeApp: async (query) => {
    try {
      const res = await api<{ success: boolean; app?: string; message?: string; error?: string }>('/api/system/apps/close', { body: { application: query, confirm: true } });
      if (res.success) get().pushToast('success', 'Application closed', res.message || res.app || query);
      else get().pushToast('error', 'Could not close application', res.error || query);
      get().refreshApps();
      return res.success;
    } catch (err) {
      get().pushToast('error', 'Could not close application', err instanceof Error ? err.message : String(err));
      return false;
    }
  },

  media: async (action) => {
    try {
      await api('/api/system/media', { body: { action } });
    } catch (err) {
      get().pushToast('error', 'Media control', err instanceof Error ? err.message : String(err));
    }
  },

  quickCommand: async (raw) => {
    const text = raw.trim();
    if (!text.startsWith('/')) {
      get().sendChat(text);
      return;
    }
    const [cmdRaw, ...rest] = text.split(/\s+/);
    const cmd = cmdRaw.toLowerCase();
    const arg = rest.join(' ').trim();
    const st = get();
    switch (cmd) {
      case '/note':
        if (arg) {
          await st.addNote(arg.slice(0, 60), arg);
          st.pushToast('success', 'Note saved', arg.slice(0, 60));
        } else {
          set({ tab: 'memory', commandCenterOpen: false });
          st.pushToast('info', 'Notes', 'Type your note in the Notes section.');
        }
        break;
      case '/weather':
        set({ commandCenterOpen: false, tab: 'overview' });
        await st.refreshWeather(arg || undefined, true);
        break;
      case '/camera':
        set({ commandCenterOpen: false });
        await st.toggleCamera(!st.cameraStatus.running);
        break;
      case '/listen':
        set({ commandCenterOpen: false });
        await st.togglePtt();
        break;
      case '/vitals': {
        set({ commandCenterOpen: false, tab: 'overview' });
        const v = st.vitals;
        st.pushToast('info', 'System vitals', v ? `CPU ${v.cpu_percent}% · RAM ${v.ram_percent}%${v.battery.available ? ` · Battery ${v.battery.percent}%` : ''}` : 'Waiting for telemetry...');
        break;
      }
      case '/memory':
        set({ commandCenterOpen: false, tab: 'memory' });
        if (arg) await st.addMemory(arg, 'fact');
        break;
      case '/reminder':
        if (!arg) {
          set({ tab: 'memory', commandCenterOpen: false });
          st.pushToast('info', 'Reminders', 'Add a reminder in the Reminders section, or say "Remind me tomorrow at 5 PM to study".');
        } else {
          const ok = await st.addReminder(arg, '');
          if (ok) st.pushToast('success', 'Reminder set', arg);
        }
        break;
      case '/timer': {
        const m = arg.match(/^(\d+)\s*([smh]?)$/);
        const seconds = m ? Number(m[1]) * (m[2] === 'h' ? 3600 : m[2] === 'm' || m[2] === '' ? 60 : 1) : 300;
        await st.addTimer(seconds, 'Command Center timer');
        st.pushToast('success', 'Timer started', `${Math.round(seconds / 60)} minute(s).`);
        set({ commandCenterOpen: false });
        break;
      }
      case '/settings':
        set({ commandCenterOpen: false, settingsOpen: true });
        break;
      case '/help':
        st.pushToast('info', 'Quick commands', '/note, /weather [city], /camera, /listen, /vitals, /memory [fact], /reminder <text>, /timer 5m, /settings, /help');
        break;
      default:
        st.pushToast('warn', 'Unknown command', `${cmd} is not a quick command. Type /help.`);
    }
  },

  addMemory: async (content, category, pinned = false) => {
    try {
      await api('/api/memory', { body: { content, category, pinned } });
      await get().refreshMemories();
    } catch (err) {
      get().pushToast('error', 'Memory', err instanceof Error ? err.message : String(err));
    }
  },
  updateMemory: async (id, patch) => {
    try {
      await api(`/api/memory/${id}`, { method: 'PUT', body: patch });
      await get().refreshMemories();
    } catch (err) {
      get().pushToast('error', 'Memory', err instanceof Error ? err.message : String(err));
    }
  },
  deleteMemory: async (id) => {
    try {
      await api(`/api/memory/${id}`, { method: 'DELETE' });
      await get().refreshMemories();
    } catch (err) {
      get().pushToast('error', 'Memory', err instanceof Error ? err.message : String(err));
    }
  },
  clearMemories: async () => {
    try {
      const res = await api<{ removed: number }>('/api/memory/clear', { body: { confirm: true } });
      await get().refreshMemories();
      get().pushToast('success', 'Memories cleared', `${res.removed} memories removed.`);
    } catch (err) {
      get().pushToast('error', 'Memory', err instanceof Error ? err.message : String(err));
    }
  },
  importMemories: async (data, replace) => {
    try {
      const res = await api<{ imported: { memories: number; notes: number; reminders: number } }>('/api/memory/import', { body: { data, replace } });
      await Promise.all([get().refreshMemories(), get().refreshProductivity()]);
      get().pushToast('success', 'Import complete', `${res.imported.memories} memories, ${res.imported.notes} notes, ${res.imported.reminders} reminders.`);
    } catch (err) {
      get().pushToast('error', 'Import failed', err instanceof Error ? err.message : String(err));
    }
  },

  addNote: async (title, content) => {
    try {
      await api('/api/notes', { body: { title, content } });
      await get().refreshProductivity();
    } catch (err) {
      get().pushToast('error', 'Notes', err instanceof Error ? err.message : String(err));
    }
  },
  updateNote: async (id, title, content) => {
    try {
      await api(`/api/notes/${id}`, { method: 'PUT', body: { title, content } });
      await get().refreshProductivity();
    } catch (err) {
      get().pushToast('error', 'Notes', err instanceof Error ? err.message : String(err));
    }
  },
  deleteNote: async (id) => {
    try {
      await api(`/api/notes/${id}`, { method: 'DELETE' });
      await get().refreshProductivity();
    } catch (err) {
      get().pushToast('error', 'Notes', err instanceof Error ? err.message : String(err));
    }
  },
  addReminder: async (text, when) => {
    try {
      await api('/api/reminders', { body: { text, when } });
      await get().refreshProductivity();
      return true;
    } catch (err) {
      get().pushToast('error', 'Reminder', err instanceof Error ? err.message : String(err));
      return false;
    }
  },
  deleteReminder: async (id) => {
    try {
      await api(`/api/reminders/${id}`, { method: 'DELETE' });
      await get().refreshProductivity();
    } catch (err) {
      get().pushToast('error', 'Reminder', err instanceof Error ? err.message : String(err));
    }
  },
  addTimer: async (seconds, label) => {
    try {
      await api('/api/timers', { body: { seconds, label } });
      await get().refreshProductivity();
    } catch (err) {
      get().pushToast('error', 'Timer', err instanceof Error ? err.message : String(err));
    }
  },
  cancelTimer: async (id) => {
    await api(`/api/timers/${id}`, { method: 'DELETE' }).catch(() => undefined);
    await get().refreshProductivity();
  },
}));

/** Keep the mic analyser synchronized with voice/permission settings. */
export async function syncMicMonitor() {
  const s = useJarvis.getState();
  if (s.settings.privacy.microphone_permission && s.settings.voice.enabled && !s.pttRecording) {
    if (!micMonitorActive() && !speechPlayer.playing) {
      const ok = await startMicMonitor(s.settings.voice.input_device);
      if (!ok) audioBus.active = 'none';
    }
  } else if (micMonitorActive() && !s.pttRecording) {
    stopMicMonitor();
  }
}
