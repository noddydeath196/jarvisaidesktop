import { useEffect, useMemo, useState } from 'react';
import { Activity, FileTerminal, MessageSquare, RefreshCw, Stethoscope, Trash2 } from 'lucide-react';
import { LEVEL_COLORS, Panel, formatClockTime, formatDateTime } from './ui';
import { api } from '../services/api';
import { useJarvis } from '../stores/useJarvis';

export default function ActivityPanel() {
  const logs = useJarvis((s) => s.logs);
  const conversation = useJarvis((s) => s.conversation);
  const openSettings = useJarvis((s) => s.openSettings);
  const pushToast = useJarvis((s) => s.pushToast);
  const [levelFilter, setLevelFilter] = useState<'all' | 'info' | 'warn' | 'error'>('all');
  const [backendLog, setBackendLog] = useState<string[] | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    api<{ events: typeof logs }>('/api/logs?limit=300').then((r) => useJarvis.setState({ logs: r.events })).catch(() => undefined);
  }, []);

  const filtered = useMemo(() => logs.filter((e) => {
    if (levelFilter === 'all') return true;
    if (levelFilter === 'warn') return e.level === 'warn' || e.level === 'warning';
    return e.level === levelFilter;
  }), [logs, levelFilter]);

  const loadBackendLog = async () => {
    setLoading(true);
    try {
      const r = await api<{ lines: string[]; path: string }>('/api/diagnostics/logs');
      setBackendLog(r.lines);
    } catch (err) {
      pushToast('error', 'Backend log', err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  };

  const clearConversation = async () => {
    try {
      await api('/api/conversations', { method: 'DELETE' });
      useJarvis.setState({ conversation: [] });
      pushToast('success', 'Conversation cleared', 'The chat history was removed.');
    } catch (err) {
      pushToast('error', 'Conversation', err instanceof Error ? err.message : String(err));
    }
  };

  return (
    <div className="flex h-full min-h-0 flex-col gap-3 fade-in">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1.5">
          {(['all', 'info', 'warn', 'error'] as const).map((l) => (
            <button key={l} type="button" className={`chip cursor-pointer ${levelFilter === l ? '!border-cyan !bg-cyan/20 !text-cyan' : ''}`} onClick={() => setLevelFilter(l)}>
              {l === 'all' ? `All events (${logs.length})` : l}
            </button>
          ))}
        </div>
        <button type="button" className="btn-ghost !py-1.5 !text-[0.7rem]" onClick={() => openSettings('diagnostics')}>
          <Stethoscope size={12} /> Open Diagnostics &amp; Repair
        </button>
      </div>

      <div className="grid min-h-0 flex-1 gap-3 lg:grid-cols-[1.15fr_1fr]">
        <Panel title="Event log" icon={<Activity size={12} className="text-cyan" />} className="min-h-0">
          <div className="scroll-area h-full p-3">
            {filtered.length === 0 ? (
              <div className="flex h-full items-center justify-center text-xs text-muted">No events at this level.</div>
            ) : (
              <ul className="space-y-1.5">
                {filtered.map((e, i) => (
                  <li key={`${e.id}-${i}`} className="flex items-start gap-2 border-b border-cyan/5 pb-1.5 font-mono text-[0.7rem]">
                    <span className="shrink-0 text-muted/60">{formatClockTime(e.created_at)}</span>
                    <span className="chip !shrink-0 !py-0 !text-[0.54rem]">{e.source}</span>
                    <span className={`min-w-0 flex-1 break-words ${LEVEL_COLORS[e.level] || 'text-ink/85'}`}>{e.message}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </Panel>

        <div className="flex min-h-0 flex-col gap-3">
          <Panel
            title={`Conversation history (${conversation.length})`}
            icon={<MessageSquare size={12} className="text-cyan" />}
            className="min-h-0 flex-1"
            right={
              <button type="button" className="icon-btn !h-6 !w-6 !border-transparent !bg-transparent hover:!text-danger" title="Clear conversation history" onClick={clearConversation} disabled={conversation.length === 0}>
                <Trash2 size={11} />
              </button>
            }
          >
            <div className="scroll-area h-full space-y-2 p-3">
              {conversation.length === 0 ? (
                <div className="flex h-full items-center justify-center text-xs text-muted">No conversation history yet.</div>
              ) : (
                conversation.map((m, i) => (
                  <div key={m.id ?? i} className={`border px-2.5 py-1.5 ${m.role === 'user' ? 'border-electric/30 bg-electric/10' : m.error ? 'border-danger/30 bg-danger/10' : 'border-cyan/12 bg-navy/45'}`}>
                    <div className="mb-0.5 flex items-center justify-between text-[0.58rem] uppercase tracking-wider text-muted">
                      <span>{m.role === 'user' ? 'You' : 'JARVIS'}</span>
                      {m.created_at && <span>{formatDateTime(m.created_at)}</span>}
                    </div>
                    <div className="whitespace-pre-wrap break-words text-[0.76rem] leading-relaxed text-ink/90" style={{ userSelect: 'text' }}>{m.content}</div>
                  </div>
                ))
              )}
            </div>
          </Panel>

          <Panel
            title="Backend log"
            icon={<FileTerminal size={12} className="text-cyan" />}
            className="min-h-0 flex-1"
            right={
              <div className="flex items-center gap-1">
                <button type="button" className="btn-ghost !py-0.5 !text-[0.62rem]" disabled={loading} onClick={loadBackendLog}>
                  <RefreshCw size={11} className={loading ? 'animate-spin' : ''} /> {backendLog ? 'Reload' : 'Load'}
                </button>
                {window.jarvis && (
                  <button type="button" className="btn-ghost !py-0.5 !text-[0.62rem]" onClick={() => window.jarvis?.app.openLogs()}>
                    Open folder
                  </button>
                )}
              </div>
            }
          >
            <div className="scroll-area h-full p-2.5">
              {!backendLog ? (
                <div className="flex h-full items-center justify-center text-center text-xs text-muted">
                  Load the technical backend log. Tokens and personal memory content are never written to it.
                </div>
              ) : backendLog.length === 0 ? (
                <div className="text-xs text-muted">The backend log file is empty.</div>
              ) : (
                <pre className="whitespace-pre-wrap break-words font-mono text-[0.64rem] leading-relaxed text-ink/80" style={{ userSelect: 'text' }}>{backendLog.join('\n')}</pre>
              )}
            </div>
          </Panel>
        </div>
      </div>
    </div>
  );
}
