import { Activity, BatteryCharging, BatteryFull, BatteryLow, Cpu, HardDrive, MemoryStick, Network, Thermometer, Clock3, Zap } from 'lucide-react';
import { Panel, SegBar, formatUptime } from './ui';
import { useJarvis } from '../stores/useJarvis';

function Row({ icon, label, value, percent, sub, warnAt = 75, critAt = 90 }: {
  icon: React.ReactNode;
  label: string;
  value: string;
  percent?: number;
  sub?: string;
  warnAt?: number;
  critAt?: number;
}) {
  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between gap-2 text-xs">
        <span className="flex items-center gap-1.5 text-muted">
          <span className="text-cyan/80">{icon}</span>
          {label}
        </span>
        <span className="font-mono text-[0.78rem] text-ink">{value}</span>
      </div>
      {percent !== undefined && <SegBar value={percent} warnAt={warnAt} critAt={critAt} />}
      {sub && <div className="text-[0.64rem] text-muted/75">{sub}</div>}
    </div>
  );
}

export default function SystemVitals() {
  const vitals = useJarvis((s) => s.vitals);
  const platform = vitals?.platform ?? '—';
  const battery = vitals?.battery;

  return (
    <Panel
      title="System Vitals"
      icon={<Activity size={12} className="text-cyan" />}
      right={<span className="font-mono text-[0.6rem] normal-case tracking-normal text-muted">{platform}</span>}
    >
      <div className="scroll-area h-full space-y-3 p-3.5">
        {!vitals ? (
          <div className="flex h-full items-center justify-center text-xs text-muted">Waiting for telemetry…</div>
        ) : (
          <>
            <Row
              icon={<Cpu size={13} />}
              label="CPU"
              value={`${vitals.cpu_percent.toFixed(0)}%`}
              percent={vitals.cpu_percent}
              sub={`${vitals.cpu_cores} logical cores${vitals.cpu_freq_mhz ? ` · ${Math.round(vitals.cpu_freq_mhz)} MHz` : ''}`}
            />
            <Row
              icon={<MemoryStick size={13} />}
              label="Memory"
              value={`${vitals.ram_percent.toFixed(0)}%`}
              percent={vitals.ram_percent}
              sub={`${vitals.ram_used_gb.toFixed(1)} GB used of ${vitals.ram_total_gb.toFixed(1)} GB`}
            />
            {battery?.available && battery.percent !== null ? (
              <Row
                icon={battery.plugged ? <BatteryCharging size={13} /> : battery.percent < 20 ? <BatteryLow size={13} /> : <BatteryFull size={13} />}
                label="Battery"
                value={`${battery.percent.toFixed(0)}%`}
                percent={battery.percent}
                warnAt={25}
                critAt={15}
                sub={battery.plugged ? 'Charging' : 'Running on battery'}
              />
            ) : (
              <Row icon={<BatteryFull size={13} />} label="Battery" value="Not available" sub="No battery detected on this computer" />
            )}
            {vitals.gpu_percent !== null && vitals.gpu_percent !== undefined && (
              <Row icon={<Zap size={13} />} label="GPU" value={`${vitals.gpu_percent.toFixed(0)}%`} percent={vitals.gpu_percent} sub="NVIDIA GPU utilization" />
            )}
            {vitals.cpu_temp_c !== null && vitals.cpu_temp_c !== undefined && (
              <Row icon={<Thermometer size={13} />} label="CPU temperature" value={`${vitals.cpu_temp_c.toFixed(0)} °C`} sub="Sensor reading" />
            )}
            <Row
              icon={<HardDrive size={13} />}
              label="Disk"
              value={`${vitals.disk_percent.toFixed(0)}%`}
              percent={vitals.disk_percent}
              sub={`${vitals.disk_free_gb.toFixed(1)} GB free of ${vitals.disk_total_gb.toFixed(1)} GB`}
            />
            <div className="grid grid-cols-2 gap-2 pt-0.5">
              <div className="border border-cyan/10 bg-navy/50 px-2 py-1.5">
                <div className="flex items-center gap-1 text-[0.6rem] uppercase tracking-wider text-muted"><Clock3 size={10} /> Uptime</div>
                <div className="font-mono text-xs text-ink">{formatUptime(vitals.uptime_seconds)}</div>
              </div>
              <div className="border border-cyan/10 bg-navy/50 px-2 py-1.5">
                <div className="flex items-center gap-1 text-[0.6rem] uppercase tracking-wider text-muted"><Network size={10} /> Network</div>
                <div className={`font-mono text-xs ${vitals.network.connected ? 'text-success' : 'text-danger'}`}>{vitals.network.connected ? 'Connected' : 'Offline'}</div>
              </div>
            </div>
          </>
        )}
      </div>
    </Panel>
  );
}
