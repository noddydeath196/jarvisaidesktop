import { useEffect, useState } from 'react';
import { CalendarDays, Clock3 } from 'lucide-react';
import { Panel } from './ui';

export default function ClockPanel() {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const id = window.setInterval(() => setNow(new Date()), 1000);
    return () => window.clearInterval(id);
  }, []);
  const hh = String(now.getHours()).padStart(2, '0');
  const mm = String(now.getMinutes()).padStart(2, '0');
  const ss = String(now.getSeconds()).padStart(2, '0');
  const date = now.toLocaleDateString(undefined, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' });
  const weekday = now.toLocaleDateString(undefined, { weekday: 'long' });
  let tz = '';
  try {
    tz = Intl.DateTimeFormat().resolvedOptions().timeZone || '';
  } catch {
    tz = '';
  }
  const offsetMin = -now.getTimezoneOffset();
  const offsetSign = offsetMin >= 0 ? '+' : '-';
  const offH = Math.floor(Math.abs(offsetMin) / 60);
  const offM = Math.abs(offsetMin) % 60;
  const utc = `UTC${offsetSign}${String(offH).padStart(2, '0')}:${String(offM).padStart(2, '0')}`;

  return (
    <Panel title="Local Time" icon={<Clock3 size={12} className="text-cyan" />} right={<span className="font-mono text-[0.6rem] normal-case tracking-normal text-muted">{utc}</span>}>
      <div className="px-4 py-3">
        <div className="flex items-baseline justify-center font-display leading-none tracking-wider">
          <span className="text-[2.35rem] text-ink glow-text">
            {hh}
            <span className={`mx-0.5 ${now.getSeconds() % 2 === 0 ? 'opacity-100' : 'opacity-30'}`}>:</span>
            {mm}
          </span>
          <span className="ml-2 font-mono text-base text-cyan">{ss}</span>
        </div>
        <div className="mt-2 flex items-center justify-center gap-1.5 text-center text-[0.74rem] text-ink/90">
          <CalendarDays size={12} className="text-cyan/70" />
          {date}
        </div>
        <div className="mt-1 flex items-center justify-center gap-2 text-[0.64rem] uppercase tracking-wider text-muted">
          <span>{weekday}</span>
          {tz && <span className="text-cyan/60">· {tz}</span>}
        </div>
      </div>
    </Panel>
  );
}
