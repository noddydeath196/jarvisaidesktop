import { useEffect, useMemo, useState } from 'react';
import {
  AppWindow, Camera, FolderOpen, Lock, LogOut, Music, Pause, Play, Plus, Power, RotateCcw, SkipBack, SkipForward,
  Terminal, Volume1, Volume2, VolumeX, XCircle, MonitorDown, Moon, Globe, FilePlus2,
} from 'lucide-react';
import { Modal, ConfirmDialog } from './ui';
import { api } from '../services/api';
import { useJarvis } from '../stores/useJarvis';

const QUICK_COMMANDS: { cmd: string; needsArg: boolean; hint: string }[] = [
  { cmd: '/note', needsArg: true, hint: 'Create a note: /note Buy milk' },
  { cmd: '/weather', needsArg: false, hint: 'Refresh weather (optionally /weather London)' },
  { cmd: '/camera', needsArg: false, hint: 'Toggle camera & hand tracking' },
  { cmd: '/listen', needsArg: false, hint: 'Push-to-talk voice input' },
  { cmd: '/vitals', needsArg: false, hint: 'Show current CPU / RAM / battery' },
  { cmd: '/memory', needsArg: false, hint: 'Open memory, or /memory <fact> to save' },
  { cmd: '/reminder', needsArg: true, hint: 'Add reminder: /reminder tomorrow at 5 PM study' },
  { cmd: '/timer', needsArg: true, hint: 'Start a timer: /timer 10m' },
  { cmd: '/settings', needsArg: false, hint: 'Open settings' },
  { cmd: '/help', needsArg: false, hint: 'List quick commands' },
];

interface ConfirmState {
  title: string;
  message: string;
  confirmLabel: string;
  danger?: boolean;
  action: () => Promise<void> | void;
}

export default function CommandCenter() {
  const open = useJarvis((s) => s.commandCenterOpen);
  const close = () => useJarvis.setState({ commandCenterOpen: false });
  const apps = useJarvis((s) => s.apps);
  const refreshApps = useJarvis((s) => s.refreshApps);
  const launchApp = useJarvis((s) => s.launchApp);
  const closeApp = useJarvis((s) => s.closeApp);
  const media = useJarvis((s) => s.media);
  const quickCommand = useJarvis((s) => s.quickCommand);
  const pushToast = useJarvis((s) => s.pushToast);
  const toggleCamera = useJarvis((s) => s.toggleCamera);
  const cameraRunning = useJarvis((s) => s.cameraStatus.running);
  const openSettings = useJarvis((s) => s.openSettings);
  const [query, setQuery] = useState('');
  const [customName, setCustomName] = useState('');
  const [customPath, setCustomPath] = useState('');
  const [addingCustom, setAddingCustom] = useState(false);
  const [confirm, setConfirm] = useState<ConfirmState | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (open) refreshApps();
  }, [open, refreshApps]);

  const quickApps = useMemo(() => apps.filter((a) => ['chrome', 'edge', 'firefox', 'vscode', 'windows_terminal', 'explorer', 'calculator', 'notepad', 'spotify', 'word', 'excel', 'discord', 'steam'].includes(a.key)), [apps]);
  const customApps = useMemo(() => apps.filter((a) => a.custom), [apps]);
  const runningApps = useMemo(() => apps.filter((a) => a.running && a.key !== 'explorer'), [apps]);

  const runQuick = (raw: string) => {
    if (!raw.trim()) return;
    close();
    quickCommand(raw.trim());
  };

  const onChip = (cmd: string, needsArg: boolean) => {
    if (needsArg) {
      setQuery(`${cmd} `);
      document.getElementById('cc-quick-input')?.focus();
    } else {
      runQuick(cmd);
    }
  };

  const addCustom = async () => {
    if (!customName.trim() || !customPath.trim()) {
      pushToast('warn', 'Custom application', 'Enter a name and the full path to an .exe file.');
      return;
    }
    setAddingCustom(true);
    try {
      await api('/api/system/apps/custom', { body: { name: customName, path: customPath } });
      setCustomName('');
      setCustomPath('');
      await refreshApps();
      pushToast('success', 'Custom application added', 'You can now open it by name.');
    } catch (err) {
      pushToast('error', 'Could not add application', err instanceof Error ? err.message : String(err));
    } finally {
      setAddingCustom(false);
    }
  };

  const systemPower = (action: 'lock' | 'sleep' | 'restart' | 'shutdown', label: string, danger = false) => {
    const descriptions: Record<string, string> = {
      lock: 'Shall I lock your computer, Sir?',
      sleep: 'Shall I put your computer to sleep, Sir?',
      restart: 'Shall I restart your computer? Windows restarts in 10 seconds. Save any open work first.',
      shutdown: 'Shall I shut down your computer? Windows shuts down in 10 seconds. Save any open work first.',
    };
    setConfirm({
      title: label,
      message: descriptions[action],
      confirmLabel: label,
      danger,
      action: async () => {
        const res = await api<{ success: boolean; error?: string; note?: string }>('/api/system/power', { body: { action, confirm: true } });
        if (res.success) pushToast('success', label, res.note || 'Command sent to Windows.');
        else pushToast('error', label, res.error || 'The action failed.');
      },
    });
  };

  const runConfirm = async () => {
    if (!confirm) return;
    setBusy(true);
    try {
      await confirm.action();
    } catch (err) {
      pushToast('error', confirm.title, err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
      setConfirm(null);
    }
  };

  return (
    <>
      <Modal open={open} onClose={close} title="Command Center" width="max-w-5xl">
        <div className="grid gap-4 lg:grid-cols-3">
          {/* Quick commands */}
          <section className="lg:col-span-3">
            <h3 className="mb-2 font-display text-[0.68rem] uppercase tracking-[0.18em] text-cyan">Quick commands</h3>
            <div className="flex gap-2">
              <input
                id="cc-quick-input"
                className="holo-input"
                placeholder="Type a quick command or a normal request, e.g. /timer 5m"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') runQuick(query);
                }}
              />
              <button type="button" className="btn-holo" onClick={() => runQuick(query)} disabled={!query.trim()}>
                Run
              </button>
            </div>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {QUICK_COMMANDS.map((q) => (
                <button key={q.cmd} type="button" className="btn-ghost !px-2.5 !py-1 !text-[0.68rem]" title={q.hint} onClick={() => onChip(q.cmd, q.needsArg)}>
                  {q.cmd}
                </button>
              ))}
            </div>
          </section>

          {/* Applications */}
          <section className="lg:col-span-2">
            <h3 className="mb-2 font-display text-[0.68rem] uppercase tracking-[0.18em] text-cyan">Applications</h3>
            <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-3">
              {quickApps.map((a) => (
                <button
                  key={a.key}
                  type="button"
                  className={`btn-ghost justify-between !px-2.5 !py-2 !text-[0.72rem] ${!a.available ? 'opacity-60' : ''}`}
                  title={a.available ? `Open ${a.name}` : `${a.name} was not found on this computer`}
                  onClick={() => {
                    launchApp(a.key);
                    close();
                  }}
                >
                  <span className="truncate">{a.name}</span>
                  {a.running ? <span className="h-1.5 w-1.5 rounded-full bg-success" title="Running" /> : a.available ? <AppWindow size={12} /> : <span className="text-[0.55rem] text-muted">Not found</span>}
                </button>
              ))}
              {customApps.map((a) => (
                <button key={a.key} type="button" className="btn-ghost justify-between !px-2.5 !py-2 !text-[0.72rem]" title={a.path || ''} onClick={() => { launchApp(a.key); close(); }}>
                  <span className="truncate">{a.name}</span>
                  <AppWindow size={12} />
                </button>
              ))}
            </div>
            <div className="mt-3 border border-cyan/10 bg-navy/40 p-2.5">
              <div className="mb-1.5 flex items-center gap-1.5 text-[0.68rem] uppercase tracking-wider text-muted">
                <Plus size={11} /> Add custom application
              </div>
              <div className="flex flex-col gap-1.5 sm:flex-row">
                <input className="holo-input !py-1.5 !text-xs" placeholder="Name" value={customName} onChange={(e) => setCustomName(e.target.value)} />
                <input className="holo-input !py-1.5 !text-xs sm:flex-1" placeholder="Full path to .exe, e.g. C:\\Tools\\App.exe" value={customPath} onChange={(e) => setCustomPath(e.target.value)} />
                <button type="button" className="btn-ghost !py-1.5 !text-[0.7rem]" disabled={addingCustom} onClick={addCustom}>
                  <FilePlus2 size={12} /> Add
                </button>
              </div>
            </div>
          </section>

          {/* Media controls */}
          <section>
            <h3 className="mb-2 font-display text-[0.68rem] uppercase tracking-[0.18em] text-cyan">Media controls</h3>
            <div className="grid grid-cols-3 gap-1.5">
              <button type="button" className="btn-ghost !py-2" title="Previous track" onClick={() => media('previous')}><SkipBack size={14} /></button>
              <button type="button" className="btn-ghost !py-2" title="Play / pause" onClick={() => media('play_pause')}><Play size={14} /></button>
              <button type="button" className="btn-ghost !py-2" title="Pause" onClick={() => media('pause')}><Pause size={14} /></button>
              <button type="button" className="btn-ghost !py-2" title="Next track" onClick={() => media('next')}><SkipForward size={14} /></button>
              <button type="button" className="btn-ghost !py-2" title="Mute" onClick={() => media('mute')}><VolumeX size={14} /></button>
              <button type="button" className="btn-ghost !py-2" title="Unmute" onClick={() => media('unmute')}><Volume2 size={14} /></button>
              <button type="button" className="btn-ghost !py-2" title="Volume down" onClick={() => media('volume_down')}><Volume1 size={14} /></button>
              <button type="button" className="btn-ghost !py-2" title="Volume up" onClick={() => media('volume_up')}><Volume2 size={14} /></button>
              <button type="button" className="btn-ghost !py-2" title="Stop" onClick={() => media('stop')}><Music size={14} /></button>
            </div>

            <h3 className="mb-2 mt-4 font-display text-[0.68rem] uppercase tracking-[0.18em] text-cyan">System tools</h3>
            <div className="grid grid-cols-2 gap-1.5">
              <button
                type="button"
                className="btn-ghost !justify-start !py-2 !text-[0.7rem]"
                onClick={() => setConfirm({
                  title: 'Take screenshot', message: 'Shall I capture your screen and save it to the JARVIS screenshots folder, Sir?', confirmLabel: 'Capture screen',
                  action: async () => {
                    const res = await api<{ success: boolean; path?: string; error?: string }>('/api/system/screenshot', { body: { confirm: true } });
                    if (res.success) pushToast('success', 'Screenshot saved', res.path || '');
                    else pushToast('error', 'Screenshot', res.error || 'Capture failed.');
                  },
                })}
              >
                <Camera size={13} /> Screenshot
              </button>
              <button type="button" className="btn-ghost !justify-start !py-2 !text-[0.7rem]" onClick={() => { toggleCamera(!cameraRunning); close(); }}>
                <MonitorDown size={13} /> {cameraRunning ? 'Stop camera' : 'Start camera'}
              </button>
              <button type="button" className="btn-ghost !justify-start !py-2 !text-[0.7rem]" onClick={() => api('/api/system/open-folder', { body: { path: 'documents' } }).catch(() => undefined)}>
                <FolderOpen size={13} /> Documents
              </button>
              <button type="button" className="btn-ghost !justify-start !py-2 !text-[0.7rem]" onClick={() => api('/api/system/open-folder', { body: { path: 'downloads' } }).catch(() => undefined)}>
                <FolderOpen size={13} /> Downloads
              </button>
              <button type="button" className="btn-ghost !justify-start !py-2 !text-[0.7rem]" onClick={() => { api('/api/system/open-website', { body: { url: 'https://www.youtube.com/@ClickLytics' } }).catch(() => undefined); close(); }}>
                <Globe size={13} /> ClickLytics
              </button>
              <button type="button" className="btn-ghost !justify-start !py-2 !text-[0.7rem]" onClick={() => { close(); openSettings('diagnostics'); }}>
                <Terminal size={13} /> Diagnostics
              </button>
              <button type="button" className="btn-ghost !justify-start !py-2 !text-[0.7rem]" onClick={() => systemPower('lock', 'Lock computer')}>
                <Lock size={13} /> Lock
              </button>
              <button type="button" className="btn-ghost !justify-start !py-2 !text-[0.7rem]" onClick={() => systemPower('sleep', 'Sleep computer')}>
                <Moon size={13} /> Sleep
              </button>
              <button type="button" className="btn-ghost danger !justify-start !py-2 !text-[0.7rem]" onClick={() => systemPower('restart', 'Restart computer', true)}>
                <RotateCcw size={13} /> Restart
              </button>
              <button type="button" className="btn-ghost danger !justify-start !py-2 !text-[0.7rem]" onClick={() => systemPower('shutdown', 'Shut down computer', true)}>
                <Power size={13} /> Shut down
              </button>
            </div>
          </section>

          {/* Running apps */}
          <section className="lg:col-span-3">
            <h3 className="mb-2 font-display text-[0.68rem] uppercase tracking-[0.18em] text-cyan">Close running applications</h3>
            {runningApps.length === 0 ? (
              <p className="text-xs text-muted">No managed applications are running right now. Open one above and it will appear here.</p>
            ) : (
              <div className="flex flex-wrap gap-1.5">
                {runningApps.map((a) => (
                  <button
                    key={a.key}
                    type="button"
                    className="btn-ghost danger !px-2.5 !py-1.5 !text-[0.7rem]"
                    onClick={() => setConfirm({
                      title: `Close ${a.name}`,
                      message: `Shall I close ${a.name}, Sir? Unsaved work in that application may be lost.`,
                      confirmLabel: `Close ${a.name}`,
                      danger: true,
                      action: async () => {
                        await closeApp(a.key);
                      },
                    })}
                  >
                    <XCircle size={13} /> {a.name}
                  </button>
                ))}
              </div>
            )}
            <div className="mt-2 flex items-center gap-1.5 text-[0.62rem] text-muted">
              <LogOut size={11} /> Closing an application always asks for confirmation first.
            </div>
          </section>
        </div>
      </Modal>

      <ConfirmDialog
        open={!!confirm}
        title={confirm?.title || ''}
        message={confirm?.message || ''}
        confirmLabel={confirm?.confirmLabel}
        danger={confirm?.danger}
        busy={busy}
        onCancel={() => setConfirm(null)}
        onConfirm={runConfirm}
      />
    </>
  );
}
