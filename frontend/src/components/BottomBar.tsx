import { useState } from 'react';
import { Command, Mic, Pause, Play, SkipBack, SkipForward, Volume1, Volume2, VolumeX } from 'lucide-react';
import { useJarvis } from '../stores/useJarvis';

export default function BottomBar() {
  const sendChat = useJarvis((s) => s.sendChat);
  const media = useJarvis((s) => s.media);
  const togglePtt = useJarvis((s) => s.togglePtt);
  const pttRecording = useJarvis((s) => s.pttRecording);
  const setCommandCenterOpen = useJarvis((s) => s.setCommandCenterOpen);
  const commandCenterOpen = useJarvis((s) => s.commandCenterOpen);
  const voiceStatus = useJarvis((s) => s.voiceStatus);
  const settings = useJarvis((s) => s.settings);
  const [text, setText] = useState('');
  const [playing, setPlaying] = useState(false);

  const submit = () => {
    const t = text.trim();
    if (!t) return;
    if (t.startsWith('/')) {
      useJarvis.getState().quickCommand(t);
    } else if (sendChat(t)) {
      setText('');
    }
  };

  const onPlayPause = async () => {
    setPlaying((p) => !p);
    await media('play_pause');
  };

  return (
    <footer className="relative z-20 flex h-[58px] shrink-0 items-center gap-2 border-t border-cyan/15 bg-[#040d19]/88 px-3 backdrop-blur-md">
      <button type="button" className={`btn-holo shrink-0 ${commandCenterOpen ? '!brightness-125' : ''}`} onClick={() => setCommandCenterOpen(!commandCenterOpen)} title="Open Command Center">
        <Command size={13} /> <span className="hidden md:inline">Command Center</span>
      </button>

      <div className="flex min-w-0 flex-1 items-center">
        <input
          id="jarvis-command-input"
          className="holo-input !py-2 !text-[0.8rem]"
          placeholder="Type a command… e.g. “Open Chrome”, “What is the weather in London?”, “Remember that…”"
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter') {
              e.preventDefault();
              submit();
            }
          }}
          aria-label="Command input"
        />
        <button type="button" className="btn-ghost ml-1.5 shrink-0 !border-cyan/40 !bg-cyan/15" onClick={submit} disabled={!text.trim()} title="Run command">
          Run
        </button>
      </div>

      <div className="flex shrink-0 items-center gap-1 border-l border-cyan/15 pl-2">
        <button type="button" className={`icon-btn !h-8 !w-8 ${pttRecording ? '!border-danger !bg-danger/25 !text-danger' : ''}`} onClick={() => togglePtt()} title={pttRecording ? 'Stop recording' : 'Voice activation (push to talk)'}>
          <Mic size={15} className={pttRecording ? 'animate-pulse' : ''} />
        </button>
        <button type="button" className="icon-btn !h-8 !w-8" onClick={() => media('previous')} title="Previous track">
          <SkipBack size={14} />
        </button>
        <button type="button" className="icon-btn !h-8 !w-8" onClick={onPlayPause} title="Play / pause">
          {playing ? <Pause size={14} /> : <Play size={14} />}
        </button>
        <button type="button" className="icon-btn !h-8 !w-8" onClick={() => media('next')} title="Next track">
          <SkipForward size={14} />
        </button>
        <button type="button" className="icon-btn !h-8 !w-8" onClick={() => media('volume_down')} title="Volume down">
          <Volume1 size={14} />
        </button>
        <button type="button" className="icon-btn !h-8 !w-8" onClick={() => media('volume_up')} title="Volume up">
          <Volume2 size={14} />
        </button>
        <button type="button" className="icon-btn !h-8 !w-8" onClick={() => media('mute')} title="Mute">
          <VolumeX size={14} />
        </button>
      </div>

      <div className="hidden min-w-[128px] shrink-0 items-center gap-1.5 border-l border-cyan/15 pl-2.5 text-[0.62rem] uppercase tracking-wider text-muted xl:flex" title="Audio output status">
        <Volume2 size={13} className={voiceStatus.tts_available ? 'text-success' : 'text-warning'} />
        <div className="leading-tight">
          <div className="text-ink/85">Audio output</div>
          <div className={voiceStatus.tts_available ? 'text-success' : 'text-warning'}>
            {voiceStatus.tts_available ? (voiceStatus.voice_installed ? `Voice ready · ${Math.round(settings.voice.speech_volume * 100)}%` : 'Voice model missing') : 'Text only'}
          </div>
        </div>
      </div>
    </footer>
  );
}
