import { useEffect, useRef } from 'react';
import { ScrollText } from 'lucide-react';
import { LEVEL_COLORS, Panel, formatClockTime } from './ui';
import { useJarvis } from '../stores/useJarvis';

export default function SystemLog() {
  const logs = useJarvis((s) => s.logs);
  const setTab = useJarvis((s) => s.setTab);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ block: 'end' });
  }, [logs.length]);

  const recent = logs.slice(-80);

  return (
    <Panel
      title="System Log"
      icon={<ScrollText size={12} className="text-cyan" />}
      right={
        <button type="button" className="text-[0.58rem] uppercase tracking-wider text-cyan/70 hover:text-cyan" onClick={() => setTab('activity')}>
          View all
        </button>
      }
      className="flex-1"
    >
      <div className="scroll-area h-full px-2.5 py-1.5">
        {recent.length === 0 ? (
          <div className="flex h-full items-center justify-center text-xs text-muted">No events yet.</div>
        ) : (
          <ul className="space-y-1">
            {recent.map((e, i) => (
              <li key={`${e.id}-${i}`} className="flex items-start gap-1.5 font-mono text-[0.66rem] leading-snug">
                <span className="shrink-0 text-muted/60">{formatClockTime(e.created_at)}</span>
                <span className={`mt-[5px] h-1 w-1 shrink-0 rounded-full ${e.level === 'error' ? 'bg-danger' : e.level === 'warn' || e.level === 'warning' ? 'bg-warning' : 'bg-cyan'}`} />
                <span className={`min-w-0 break-words ${LEVEL_COLORS[e.level] || 'text-ink/80'}`}>{e.message}</span>
              </li>
            ))}
          </ul>
        )}
        <div ref={bottomRef} />
      </div>
    </Panel>
  );
}
