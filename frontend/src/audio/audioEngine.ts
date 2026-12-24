/** Live audio: microphone analysis, push-to-talk recording, speech playback and analysis. */

export type AudioMode = 'none' | 'mic' | 'speech';

class AudioBus {
  private micAnalyser: AnalyserNode | null = null;
  private speechAnalyser: AnalyserNode | null = null;
  private micData: Uint8Array = new Uint8Array(0);
  private speechData: Uint8Array = new Uint8Array(0);
  active: AudioMode = 'none';
  level = 0;
  private levelSmooth = 0;

  setMicAnalyser(analyser: AnalyserNode | null) {
    this.micAnalyser = analyser;
    if (analyser) {
      this.micData = new Uint8Array(analyser.frequencyBinCount);
      if (this.active !== 'speech') this.active = 'mic';
    } else if (this.active === 'mic') {
      this.active = this.speechAnalyser ? 'speech' : 'none';
    }
  }

  setSpeechAnalyser(analyser: AnalyserNode | null) {
    this.speechAnalyser = analyser;
    if (analyser) {
      this.speechData = new Uint8Array(analyser.frequencyBinCount);
      this.active = 'speech';
    } else if (this.active === 'speech') {
      this.active = this.micAnalyser ? 'mic' : 'none';
    }
  }

  /** Returns the current frequency data (0..255). Length is 128 or 0 when silent. */
  getFrequencyData(): Uint8Array {
    const analyser = this.active === 'speech' ? this.speechAnalyser : this.active === 'mic' ? this.micAnalyser : null;
    if (!analyser) {
      this.levelSmooth *= 0.9;
      this.level = this.levelSmooth;
      return EMPTY;
    }
    const data = this.active === 'speech' ? this.speechData : this.micData;
    try {
      analyser.getByteFrequencyData(data);
    } catch {
      return EMPTY;
    }
    let sum = 0;
    for (let i = 0; i < data.length; i++) sum += data[i];
    const avg = sum / Math.max(1, data.length) / 255;
    this.levelSmooth = this.levelSmooth * 0.82 + avg * 0.18;
    this.level = Math.min(1, Math.max(this.levelSmooth * 1.6 - 0.02, 0));
    return data;
  }
}

const EMPTY = new Uint8Array(0);
export const audioBus = new AudioBus();

function makeAudioContext(): AudioContext {
  const Ctor = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
  return new Ctor();
}

export function base64ToArrayBuffer(base64: string): ArrayBuffer {
  const bin = atob(base64);
  const len = bin.length;
  const bytes = new Uint8Array(len);
  for (let i = 0; i < len; i++) bytes[i] = bin.charCodeAt(i);
  return bytes.buffer;
}

export function arrayBufferToBase64(buffer: ArrayBuffer): string {
  const bytes = new Uint8Array(buffer);
  let binary = '';
  const chunk = 0x8000;
  for (let i = 0; i < bytes.length; i += chunk) {
    binary += String.fromCharCode.apply(null, Array.from(bytes.subarray(i, i + chunk)));
  }
  return btoa(binary);
}

// ------------------------------------------------------------------ Microphone monitor (visualizer input)
let monitorStream: MediaStream | null = null;
let monitorCtx: AudioContext | null = null;

export async function startMicMonitor(deviceId?: number | null): Promise<boolean> {
  if (monitorStream) return true;
  if (!navigator.mediaDevices?.getUserMedia) return false;
  try {
    const constraints: MediaStreamConstraints = {
      audio: deviceId !== null && deviceId !== undefined ? { deviceId: { exact: String(deviceId) } } : true,
      video: false,
    };
    const stream = await navigator.mediaDevices.getUserMedia(constraints);
    const ctx = makeAudioContext();
    if (ctx.state === 'suspended') await ctx.resume();
    const source = ctx.createMediaStreamSource(stream);
    const analyser = ctx.createAnalyser();
    analyser.fftSize = 512;
    analyser.smoothingTimeConstant = 0.78;
    source.connect(analyser);
    monitorStream = stream;
    monitorCtx = ctx;
    audioBus.setMicAnalyser(analyser);
    return true;
  } catch {
    return false;
  }
}

export function stopMicMonitor() {
  audioBus.setMicAnalyser(null);
  try {
    monitorStream?.getTracks().forEach((t) => t.stop());
  } catch { /* ignore */ }
  try {
    monitorCtx?.close();
  } catch { /* ignore */ }
  monitorStream = null;
  monitorCtx = null;
}

export function micMonitorActive() {
  return !!monitorStream;
}

// ------------------------------------------------------------------ Push-to-talk recorder
class PttRecorder {
  private stream: MediaStream | null = null;
  private ctx: AudioContext | null = null;
  private processor: ScriptProcessorNode | null = null;
  private source: MediaStreamAudioSourceNode | null = null;
  private chunks: Float32Array[] = [];
  private sampleRate = 48000;
  recording = false;

  async start(deviceId?: number | null): Promise<void> {
    if (this.recording) return;
    if (!navigator.mediaDevices?.getUserMedia) throw new Error('Microphone access is not available in this environment.');
    const constraints: MediaStreamConstraints = {
      audio: deviceId !== null && deviceId !== undefined ? { deviceId: { exact: String(deviceId) } } : true,
      video: false,
    };
    const stream = await navigator.mediaDevices.getUserMedia(constraints);
    const ctx = makeAudioContext();
    if (ctx.state === 'suspended') await ctx.resume();
    const source = ctx.createMediaStreamSource(stream);
    const analyser = ctx.createAnalyser();
    analyser.fftSize = 512;
    source.connect(analyser);
    const processor = ctx.createScriptProcessor(4096, 1, 1);
    const silent = ctx.createGain();
    silent.gain.value = 0;
    processor.connect(silent);
    silent.connect(ctx.destination);
    source.connect(processor);
    this.chunks = [];
    this.sampleRate = ctx.sampleRate;
    processor.onaudioprocess = (e) => {
      if (!this.recording) return;
      this.chunks.push(new Float32Array(e.inputBuffer.getChannelData(0)));
    };
    this.stream = stream;
    this.ctx = ctx;
    this.source = source;
    this.processor = processor;
    this.recording = true;
  }

  stop(): { base64: string; sampleRate: number; durationMs: number } {
    this.recording = false;
    try {
      this.processor?.disconnect();
      this.source?.disconnect();
    } catch { /* ignore */ }
    try {
      this.stream?.getTracks().forEach((t) => t.stop());
    } catch { /* ignore */ }
    try {
      this.ctx?.close();
    } catch { /* ignore */ }
    const sr = this.sampleRate;
    let total = 0;
    for (const c of this.chunks) total += c.length;
    const merged = new Float32Array(total);
    let offset = 0;
    for (const c of this.chunks) {
      merged.set(c, offset);
      offset += c.length;
    }
    // Downsample to 16 kHz mono Int16 PCM.
    const targetRate = 16000;
    const ratio = sr / targetRate;
    const outLen = Math.floor(total / ratio);
    const out = new Int16Array(outLen);
    for (let i = 0; i < outLen; i++) {
      const start = Math.floor(i * ratio);
      const end = Math.min(total, Math.floor((i + 1) * ratio));
      let sum = 0;
      for (let j = start; j < end; j++) sum += merged[j];
      const sample = end > start ? sum / (end - start) : 0;
      out[i] = Math.max(-1, Math.min(1, sample)) * 0x7fff;
    }
    const durationMs = Math.round((total / sr) * 1000);
    this.chunks = [];
    this.stream = null;
    this.ctx = null;
    this.processor = null;
    this.source = null;
    return { base64: arrayBufferToBase64(out.buffer), sampleRate: targetRate, durationMs };
  }
}

export const pttRecorder = new PttRecorder();

// ------------------------------------------------------------------ Speech playback with live analysis
export interface SpeechOptions {
  requestId?: string;
  onStart?: (duration: number) => void;
  onEnd?: () => void;
  notifyServer?: boolean;
}

class SpeechPlayer {
  private ctx: AudioContext | null = null;
  private gain: GainNode | null = null;
  private source: AudioBufferSourceNode | null = null;
  private queue: { buffer: AudioBuffer; opts: SpeechOptions }[] = [];
  playing = false;
  volume = 1.0;
  outputDeviceId: string | null = null;
  private onStartCb: ((duration: number) => void) | null = null;
  private onEmptyCb: (() => void) | null = null;
  private speechAnalyser: AnalyserNode | null = null;
  private generation = 0;
  private endTimer: number | null = null;

  setHooks(onStart: (duration: number) => void, onEmpty: () => void) {
    this.onStartCb = onStart;
    this.onEmptyCb = onEmpty;
  }

  private ensureCtx(): AudioContext {
    if (!this.ctx) {
      this.ctx = makeAudioContext();
      this.gain = this.ctx.createGain();
      this.gain.gain.value = this.volume;
      const analyser = this.ctx.createAnalyser();
      analyser.fftSize = 512;
      analyser.smoothingTimeConstant = 0.7;
      this.gain.connect(analyser);
      analyser.connect(this.ctx.destination);
      this.speechAnalyser = analyser;
      const anyCtx = this.ctx as AudioContext & { setSinkId?: (id: string) => Promise<void> };
      if (this.outputDeviceId && anyCtx.setSinkId) {
        anyCtx.setSinkId(this.outputDeviceId).catch(() => undefined);
      }
    }
    return this.ctx;
  }

  async setOutputDevice(deviceId: string | null) {
    this.outputDeviceId = deviceId;
    const anyCtx = this.ctx as (AudioContext & { setSinkId?: (id: string) => Promise<void> }) | null;
    if (anyCtx?.setSinkId && deviceId) {
      try { await anyCtx.setSinkId(deviceId); } catch { /* device may not support selection */ }
    }
  }

  setVolume(v: number) {
    this.volume = Math.max(0, Math.min(1, v));
    if (this.gain) this.gain.gain.value = this.volume;
  }

  async enqueueWav(base64: string, opts: SpeechOptions = {}): Promise<void> {
    const ctx = this.ensureCtx();
    if (ctx.state === 'suspended') {
      try { await ctx.resume(); } catch { /* ignore */ }
    }
    const buf = base64ToArrayBuffer(base64);
    let decoded: AudioBuffer;
    try {
      decoded = await ctx.decodeAudioData(buf);
    } catch {
      // Retry with a copy (some engines detach the buffer).
      decoded = await ctx.decodeAudioData(buf.slice(0));
    }
    this.queue.push({ buffer: decoded, opts });
    if (!this.playing) this.playNext();
  }

  private playNext() {
    const ctx = this.ensureCtx();
    const next = this.queue.shift();
    if (!next) {
      this.playing = false;
      this.source = null;
      audioBus.setSpeechAnalyser(null);
      this.onEmptyCb?.();
      return;
    }
    if (ctx.state !== 'running') {
      // Audio output is blocked (browser autoplay policy) or unavailable. Do not leave the
      // assistant stuck in the speaking state: release it immediately.
      next.opts.onEnd?.();
      if (!this.queue.length) {
        this.playing = false;
        this.source = null;
        audioBus.setSpeechAnalyser(null);
        this.onEmptyCb?.();
      } else {
        this.playNext();
      }
      return;
    }
    const gen = this.generation;
    const src = ctx.createBufferSource();
    src.buffer = next.buffer;
    src.connect(this.gain!);
    this.source = src;
    this.playing = true;
    audioBus.setSpeechAnalyser(this.speechAnalyser);
    const duration = next.buffer.duration;
    const finish = () => {
      if (gen !== this.generation) return;
      if (this.endTimer !== null) {
        window.clearTimeout(this.endTimer);
        this.endTimer = null;
      }
      next.opts.onEnd?.();
      this.playNext();
    };
    if (next.opts.notifyServer) this.onStartCb?.(duration);
    next.opts.onStart?.(duration);
    src.onended = finish;
    try {
      src.start();
    } catch {
      finish();
      return;
    }
    // Safety net: if the audio clock is paused or the device is lost, onended may never fire.
    this.endTimer = window.setTimeout(finish, Math.max(600, duration * 1000 + 1500));
  }

  stop() {
    this.generation += 1;
    if (this.endTimer !== null) {
      window.clearTimeout(this.endTimer);
      this.endTimer = null;
    }
    this.queue = [];
    try {
      this.source?.stop();
    } catch { /* ignore */ }
    this.source = null;
    this.playing = false;
    audioBus.setSpeechAnalyser(null);
    this.onEmptyCb?.();
  }
}

export const speechPlayer = new SpeechPlayer();
