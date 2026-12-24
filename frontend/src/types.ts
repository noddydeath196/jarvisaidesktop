export type AiState = 'idle' | 'thinking' | 'speaking' | 'error' | 'listening' | 'sleeping';
export type TabId = 'overview' | 'memory' | 'activity';

export interface Vitals {
  cpu_percent: number;
  cpu_cores: number;
  cpu_freq_mhz: number | null;
  ram_percent: number;
  ram_used_gb: number;
  ram_total_gb: number;
  disk_percent: number;
  disk_free_gb: number;
  disk_total_gb: number;
  battery: { percent: number | null; plugged: boolean | null; available: boolean };
  cpu_temp_c: number | null;
  gpu_percent: number | null;
  uptime_seconds: number;
  network: { connected: boolean };
  timestamp: number;
  platform: string;
  platform_release: string;
  hostname: string;
  process_memory_mb: number;
}

export interface LogEntry {
  id: number;
  level: string;
  source: string;
  message: string;
  created_at: string;
}

export interface ChatMessage {
  id?: number;
  role: 'user' | 'assistant' | 'system';
  content: string;
  created_at?: string;
  streaming?: boolean;
  error?: boolean;
}

export interface MemoryItem {
  id: number;
  category: string;
  content: string;
  pinned: number;
  created_at: string;
  updated_at: string;
}

export interface NoteItem {
  id: number;
  title: string;
  content: string;
  created_at: string;
  updated_at: string;
}

export interface ReminderItem {
  id: number;
  text: string;
  due_at: string;
  fired: number;
  created_at: string;
}

export interface TimerItem {
  id: string;
  label: string;
  seconds: number;
  remaining: number;
  ends_at: number;
}

export interface AppItem {
  key: string;
  name: string;
  available: boolean;
  path: string | null;
  custom: boolean;
  running: boolean;
}

export interface AiStatus {
  ollama_url: string;
  ollama_ok: boolean;
  ollama_version: string | null;
  models: { name: string; size?: number; parameters?: string; quantization?: string }[];
  model: string;
  model_available: boolean;
  last_error: string | null;
  state: string;
}

export interface VoiceStatus {
  running?: boolean;
  state?: string;
  available?: boolean;
  sounddevice?: boolean;
  stt_available?: boolean;
  stt_error?: string | null;
  wake_engine?: string;
  error?: string | null;
  rms?: number;
  tts_available?: boolean;
  tts_error?: string | null;
  voice_installed?: boolean;
  voice?: string;
}

export interface CameraStatus {
  running: boolean;
  error: string | null;
  gesture: string;
  fps: number;
  opencv: boolean;
  mediapipe: boolean;
  devices?: { index: number; name: string; width: number; height: number }[];
}

export interface GestureEvent {
  gesture: string;
  action?: string;
  dx?: number;
  dy?: number;
  factor?: number;
  confidence?: number;
  hand?: string;
  ts: number;
}

export interface WeatherDay {
  date: string;
  code: number;
  condition: string;
  icon: string;
  temp_max: number;
  temp_min: number;
  precip_prob: number | null;
}

export interface WeatherHour {
  time: string;
  temp: number;
  condition: string;
  icon: string;
  precip_prob: number | null;
}

export interface WeatherData {
  location: string;
  latitude: number;
  longitude: number;
  timezone: string;
  unit: string;
  temperature: number;
  feels_like: number;
  humidity: number;
  wind_speed: number;
  wind_unit: string;
  is_day: boolean;
  condition: string;
  icon: string;
  observed_at: string;
  hourly: WeatherHour[];
  daily: WeatherDay[];
  fetched_at?: number;
  cached?: boolean;
  stale?: boolean;
  error?: string;
}

export interface Settings {
  general: {
    user_name: string;
    form_of_address: string;
    language: string;
    start_with_windows: boolean;
    minimize_to_tray: boolean;
    startup_greeting: boolean;
    always_on_top: boolean;
    setup_complete: boolean;
  };
  ai: {
    ollama_url: string;
    model: string;
    context_size: number;
    temperature: number;
    max_tokens: number;
    fast_mode: boolean;
    reasoning_mode: boolean;
    auto_start_ollama: boolean;
    keep_alive: string;
  };
  voice: {
    enabled: boolean;
    wake_word: string;
    wake_sensitivity: number;
    voice: string;
    speech_rate: number;
    speech_volume: number;
    stt_quality: string;
    input_device: number | null;
    output_device: number | null;
    auto_listen: boolean;
    multilingual: boolean;
  };
  camera: {
    enabled: boolean;
    device_id: number;
    resolution: string;
    tracking_fps: number;
    quality: string;
    mirror_preview: boolean;
    gestures: Record<string, boolean>;
  };
  appearance: {
    transparency: number;
    animation_intensity: number;
    globe_quality: string;
    accent_color: string;
    font_size: number;
    fullscreen: boolean;
    reduced_motion: boolean;
    performance_mode: boolean;
  };
  weather: {
    location_name: string;
    latitude: number;
    longitude: number;
    unit: string;
    auto_update: boolean;
  };
  privacy: {
    microphone_permission: boolean;
    camera_permission: boolean;
    desktop_automation_enabled: boolean;
    notifications_enabled: boolean;
    diagnostic_logs: boolean;
  };
  advanced: { telemetry_interval_ms: number };
}

export interface DiagnosticCheck {
  name: string;
  status: 'pass' | 'fail' | 'skipped';
  detail: string;
  repair: string | null;
}

export interface VoiceOption {
  id: string;
  label: string;
  language: string;
  quality: string;
  installed?: boolean;
  selected?: boolean;
}

export interface Toast {
  id: number;
  kind: 'info' | 'success' | 'warn' | 'error';
  title: string;
  message?: string;
}

export interface PendingAction {
  type: string;
  params: Record<string, unknown>;
  description: string;
}
