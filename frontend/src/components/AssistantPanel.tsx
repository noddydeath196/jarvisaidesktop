import { useEffect, useMemo, useRef, useState } from 'react';
import { AlertTriangle, Bot, Download, Mic, Moon, Send, Square, Sun, User, Volume2 } from 'lucide-react';
import { useJarvis } from '../stores/useJarvis';

const STATE_LABEL: Record<string, { text: string; color: string }> = {
  idle: { text: 'Standby — ready for your command', color: 'bg-cyan' },
  listening: { text: 'Listening…', color: 'bg-success' },
  thinking: { text: 'Processing request…', color: 'bg-warning' },
  speaking: { text: 'Speaking…', color: 'bg-electric' },
  error: { text: 'Attention needed', color: 'bg-danger' },
  sleeping: { text: 'Sleep mode', color: 'bg-muted' },
};

export default function AssistantPanel() {
  const conversation = useJarvis((s) => s.conversation);
  const streamingText = useJarvis((s) => s.streamingText);
  const assistantState = useJarvis((s) => s.assistantState);
  const aiStatus = useJarvis((s) => s.aiStatus);
  const voiceStatus = useJarvis((s) => s.voiceStatus);
  const sleepMode = useJarvis((s) => s.sleepMode);
  const pending = useJarvis((s) => s.pending);
  const pttRecording = useJarvis((s) => s.pttRecording);
  const transcribing = useJarvis((s) => s.transcribing);
  const voiceAssetMissing = useJarvis((s) => s.voiceAssetMissing);
  const voiceDownload = useJarvis((s) => s.voiceDownload);
  const sendChat = useJarvis((s) => s.sendChat);
  const cancelGeneration = useJarvis((s) => s.cancelGeneration);
  const togglePtt = useJarvis((s) => s.togglePtt);
  const toggleSleep = useJarvis((s) => s.toggleSleep);
  const downloadVoice = useJarvis((s) => s.downloadVoice);
  const openSettings = useJarvis((s) => s.openSettings);
  const pullModel = useJarvis((s) => s.pullModel);
  const modelDownload = useJarvis((s) => s.modelDownload);
  const [text, setText] = useState('');
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);

  const busy = assistantState === 'thinking' || assistantState === 'speaking' || !!streamingText;
  const stateInfo = STATE_LABEL[assistantState] || STATE_LABEL.idle;
  const visibleMessages = useMemo(() => conversation.slice(-30), [conversation]);

  useEffect(() => {
    const el = scrollRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [conversation.length, streamingText]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === '/' && document.activeElement?.tagName !== 'INPUT' && document.activeElement?.tagName !== 'TEXTAREA' && !useJarvis.getState().settingsOpen && !useJarvis.getState().commandCenterOpen) {
        const target = document.getElementById('jarvis-command-input') as HTMLInputElement | null;
        if (target && document.activeElement !== target) {
          // Slash is typed by the user; keep native focus behaviour but make it easy to reach.
        }
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const submit = () => {
    const t = text.trim();
    if (!t) return;
    if (sendChat(t)) setText('');
  };

  const modelMissing = aiStatus.ollama_ok && !aiStatus.model_available && aiStatus.model !== '';

  return (
    <section className="holo-panel flex h-[38%] min-h-[210px] max-h-[330px] shrink-0 flex-col">
      {/* State bar */}
      <div className="flex shrink-0 items-center justify-between gap-2 border-b border-cyan/10 px-3 py-1.5">
        <div className="flex min-w-0 items-center gap-2 text-[0.68rem]">
          <span className={`h-2 w-2 shrink-0 rounded-full ${stateInfo.color} ${assistantState === 'listening' || assistantState === 'thinking' ? 'animate-pulse' : ''}`} />
          <span className="truncate uppercase tracking-wider text-muted">{stateInfo.text}</span>
        </div>
        <div className="flex shrink-0 items-center gap-1.5">
          {transcribing && <span className="chip !border-warning/40 !text-warning">Transcribing…</span>}
          {voiceStatus.wake_engine && voiceStatus.wake_engine !== 'none' && voiceStatus.running && !sleepMode && (
            <span className="chip hidden !text-[0.58rem] lg:inline-flex">Wake: “{useJarvis.getState().settings.voice.wake_word}”</span>
          )}
          <button type="button" className={`icon-btn !h-6 !w-6 ${sleepMode ? 'active' : ''}`} title={sleepMode ? 'Wake JARVIS' : 'Sleep mode'} onClick={() => toggleSleep()}>
            {sleepMode ? <Moon size={12} /> : <Sun size={12} />}
          </button>
        </div>
      </div>

      {/* Notices */}
      {modelMissing && (
        <div className="flex shrink-0 items-center justify-between gap-2 border-b border-warning/25 bg-warning/10 px-3 py-1.5 text-[0.68rem] text-warning">
          <span className="flex min-w-0 items-center gap-1.5">
            <AlertTriangle size={12} className="shrink-0" />
            <span className="truncate">Model {aiStatus.model} is not installed. Deterministic commands still work.</span>
          </span>
          <button type="button" className="btn-ghost !border-warning/50 !py-0.5 !text-[0.62rem] !text-warning" disabled={modelDownload.active} onClick={() => pullModel(aiStatus.model)}>
            <Download size={11} /> {modelDownload.active ? `${modelDownload.percent ?? 0}%` : 'Download'}
          </button>
        </div>
      )}
      {!aiStatus.ollama_ok && (
        <div className="flex shrink-0 items-center justify-between gap-2 border-b border-warning/25 bg-warning/10 px-3 py-1.5 text-[0.68rem] text-warning">
          <span className="flex min-w-0 items-center gap-1.5">
            <AlertTriangle size={12} className="shrink-0" />
            <span className="truncate">Local AI engine (Ollama) is offline. Commands still work.</span>
          </span>
          <button type="button" className="btn-ghost !py-0.5 !text-[0.62rem]" onClick={() => openSettings('ai')}>Fix</button>
        </div>
      )}
      {voiceAssetMissing && (
        <div className="flex shrink-0 items-center justify-between gap-2 border-b border-electric/30 bg-electric/10 px-3 py-1.5 text-[0.68rem] text-ink">
          <span className="flex min-w-0 items-center gap-1.5">
            <Volume2 size={12} className="shrink-0 text-cyan" />
            <span className="truncate">Voice model “{voiceAssetMissing}” is not downloaded, so replies are text only.</span>
          </span>
          <button type="button" className="btn-ghost !py-0.5 !text-[0.62rem]" disabled={voiceDownload.active} onClick={() => downloadVoice(voiceAssetMissing)}>
            <Download size={11} /> {voiceDownload.active ? 'Downloading…' : 'Get voice'}
          </button>
        </div>
      )}
      {pending && (
        <div className="shrink-0 border-b border-warning/25 bg-warning/10 px-3 py-1 text-[0.66rem] text-warning">
          Awaiting confirmation: {pending.description}. Say or type “yes” to confirm, or “no” to cancel.
        </div>
      )}

      {/* Conversation */}
      <div ref={scrollRef} className="scroll-area min-h-0 flex-1 space-y-2 px-3 py-2">
        {visibleMessages.length === 0 && !streamingText && (
          <div className="flex h-full flex-col items-center justify-center gap-1.5 text-center">
            <Bot size={22} className="text-cyan/60" />
            <p className="font-display text-[0.72rem] uppercase tracking-[0.2em] text-cyan/80">How may I assist you{useJarvis.getState().settings.general.form_of_address ? `, ${useJarvis.getState().settings.general.form_of_address}` : ''}?</p>
            <p className="max-w-md text-[0.7rem] leading-relaxed text-muted">
              Try “Open Visual Studio Code”, “What is the weather in London?”, “Remember that I am studying computer science”, or ask anything with the local AI model.
            </p>
          </div>
        )}
        {visibleMessages.map((m, i) => (
          <div key={m.id ?? i} className={`flex items-start gap-2 ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
            {m.role !== 'user' && (
              <span className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center border ${m.error ? 'border-danger/50 text-danger' : 'border-cyan/35 text-cyan'} bg-navy/70`}>
                <Bot size={11} />
              </span>
            )}
            <div className={`max-w-[84%] px-2.5 py-1.5 text-[0.8rem] leading-relaxed ${m.role === 'user' ? 'border border-electric/35 bg-electric/15 text-ink' : m.error ? 'border border-danger/35 bg-danger/10 text-[#ffc2cc]' : 'border border-cyan/15 bg-navy/55 text-ink/95'}`}>
              <div className="whitespace-pre-wrap break-words" style={{ userSelect: 'text' }}>{m.content}</div>
            </div>
            {m.role === 'user' && (
              <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center border border-electric/45 bg-electric/20 text-ink">
                <User size={11} />
              </span>
            )}
          </div>
        ))}
        {streamingText && (
          <div className="flex items-start gap-2">
            <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center border border-cyan/35 bg-navy/70 text-cyan">
              <Bot size={11} />
            </span>
            <div className="max-w-[84%] border border-cyan/15 bg-navy/55 px-2.5 py-1.5 text-[0.8rem] leading-relaxed text-ink/95">
              <span className="whitespace-pre-wrap break-words" style={{ userSelect: 'text' }}>{streamingText}</span>
              <span className="ml-0.5 inline-block h-3 w-1.5 animate-pulse bg-cyan align-middle" />
            </div>
          </div>
        )}
      </div>

      {/* Input row */}
      <div className="flex shrink-0 items-center gap-1.5 border-t border-cyan/12 p-2">
        <input
          ref={inputRef}
          className="holo-input !py-2 !text-[0.8rem]"
          placeholder={pttRecording ? 'Recording… press the microphone to stop' : sleepMode ? 'JARVIS is sleeping…' : 'Ask JARVIS anything or type /help…'}
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault();
              submit();
            }
          }}
          aria-label="Message JARVIS"
        />
        <button type="button" className="btn-holo !px-3 !py-2" onClick={submit} disabled={!text.trim()} title="Send message (Enter)">
          <Send size={13} /> <span className="hidden xl:inline">Send</span>
        </button>
        <button
          type="button"
          className={`icon-btn !h-[34px] !w-[34px] ${pttRecording ? '!border-danger !bg-danger/25 !text-danger' : ''}`}
          onClick={() => togglePtt()}
          title={pttRecording ? 'Stop recording and transcribe' : 'Push to talk'}
        >
          <Mic size={15} className={pttRecording ? 'animate-pulse' : ''} />
        </button>
        <button type="button" className="icon-btn !h-[34px] !w-[34px]" onClick={() => cancelGeneration()} disabled={!busy} title="Stop generation">
          <Square size={13} />
        </button>
      </div>
    </section>
  );
}
