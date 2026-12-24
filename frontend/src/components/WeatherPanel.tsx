import { useEffect, useState } from 'react';
import { Cloud, CloudFog, CloudLightning, CloudRain, CloudSnow, CloudSun, Droplets, MapPin, RefreshCw, Search, Sun, Wind, X } from 'lucide-react';
import { Panel } from './ui';
import { api } from '../services/api';
import { useJarvis } from '../stores/useJarvis';
import type { WeatherData } from '../types';

function WeatherIcon({ icon, size = 16, className = '' }: { icon: string; size?: number; className?: string }) {
  const cls = className || 'text-cyan';
  switch (icon) {
    case 'clear':
      return <Sun size={size} className={`${cls} text-warning`} />;
    case 'cloudy':
      return <CloudSun size={size} className={cls} />;
    case 'rain':
      return <CloudRain size={size} className={`${cls} text-electric`} />;
    case 'snow':
      return <CloudSnow size={size} className="text-ink" />;
    case 'storm':
      return <CloudLightning size={size} className="text-warning" />;
    case 'fog':
      return <CloudFog size={size} className={cls} />;
    default:
      return <Cloud size={size} className={cls} />;
  }
}

interface CityResult {
  name: string;
  country: string;
  admin1?: string;
  latitude: number;
  longitude: number;
}

export default function WeatherPanel() {
  const weather = useJarvis((s) => s.weather);
  const loading = useJarvis((s) => s.weatherLoading);
  const refreshWeather = useJarvis((s) => s.refreshWeather);
  const setWeatherLocation = useJarvis((s) => s.setWeatherLocation);
  const settings = useJarvis((s) => s.settings);
  const updateSettings = useJarvis((s) => s.updateSettings);
  const [searchOpen, setSearchOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [results, setResults] = useState<CityResult[]>([]);
  const [searching, setSearching] = useState(false);

  useEffect(() => {
    if (weather) return;
    refreshWeather();
  }, []);

  useEffect(() => {
    if (!searchOpen) return;
    const q = query.trim();
    if (q.length < 2) {
      setResults([]);
      return;
    }
    const id = window.setTimeout(async () => {
      setSearching(true);
      try {
        const r = await api<{ results: CityResult[] }>(`/api/weather/search?q=${encodeURIComponent(q)}`);
        setResults(r.results.slice(0, 6));
      } catch {
        setResults([]);
      } finally {
        setSearching(false);
      }
    }, 350);
    return () => window.clearTimeout(id);
  }, [query, searchOpen]);

  const unit = weather?.unit || settings.weather.unit;
  const symbol = unit === 'fahrenheit' ? '°F' : '°C';

  const toggleUnit = async () => {
    const next = unit === 'celsius' ? 'fahrenheit' : 'celsius';
    await updateSettings({ weather: { unit: next } });
    await refreshWeather(undefined, true);
  };

  const pickCity = async (c: CityResult) => {
    const label = c.country ? `${c.name}, ${c.country}` : c.name;
    setSearchOpen(false);
    setQuery('');
    setResults([]);
    await setWeatherLocation(label, c.latitude, c.longitude);
  };

  const w: WeatherData | null = weather;
  const nowHour = new Date().getHours();
  const nextHours = w ? w.hourly.slice(0, 6) : [];

  return (
    <Panel
      title="Weather"
      icon={<CloudSun size={12} className="text-cyan" />}
      right={
        <div className="flex items-center gap-1">
          <button type="button" className="icon-btn !h-6 !w-6 !border-transparent !bg-transparent !text-[0.6rem] font-mono" title="Switch temperature unit" onClick={toggleUnit}>
            {unit === 'celsius' ? '°C' : '°F'}
          </button>
          <button type="button" className="icon-btn !h-6 !w-6 !border-transparent !bg-transparent" title="Refresh weather" onClick={() => refreshWeather(undefined, true)}>
            <RefreshCw size={11} className={loading ? 'animate-spin' : ''} />
          </button>
          <button type="button" className="icon-btn !h-6 !w-6 !border-transparent !bg-transparent" title="Change location" onClick={() => setSearchOpen((v) => !v)}>
            {searchOpen ? <X size={12} /> : <Search size={12} />}
          </button>
        </div>
      }
      className="flex-1"
    >
      <div className="scroll-area h-full p-3">
        {searchOpen && (
          <div className="mb-2 border border-cyan/20 bg-navy/70 p-2">
            <input
              autoFocus
              className="holo-input !py-1.5 !text-xs"
              placeholder="Search city, e.g. Karachi"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
            <div className="mt-1.5 space-y-1">
              {searching && <div className="text-[0.68rem] text-muted">Searching…</div>}
              {!searching && query.trim().length >= 2 && results.length === 0 && <div className="text-[0.68rem] text-muted">No matching cities.</div>}
              {results.map((c, i) => (
                <button key={`${c.latitude}-${c.longitude}-${i}`} type="button" className="flex w-full items-center justify-between gap-2 border border-transparent px-2 py-1 text-left text-xs hover:border-cyan/30 hover:bg-cyan/10" onClick={() => pickCity(c)}>
                  <span className="text-ink">{c.name}</span>
                  <span className="truncate text-[0.66rem] text-muted">{[c.admin1, c.country].filter(Boolean).join(', ')}</span>
                </button>
              ))}
            </div>
          </div>
        )}

        {!w ? (
          <div className="flex h-full flex-col items-center justify-center gap-2 text-xs text-muted">
            {loading ? 'Loading weather…' : 'Weather is unavailable right now.'}
            {!loading && (
              <button type="button" className="btn-ghost !py-1 !text-[0.68rem]" onClick={() => refreshWeather(undefined, true)}>
                <RefreshCw size={11} /> Retry
              </button>
            )}
          </div>
        ) : (
          <div className="space-y-2.5">
            <div className="flex items-start justify-between gap-2">
              <div>
                <div className="flex items-center gap-1 text-[0.68rem] text-muted">
                  <MapPin size={11} className="text-cyan" />
                  <span className="truncate">{w.location || settings.weather.location_name}</span>
                </div>
                <div className="mt-1 flex items-end gap-2">
                  <span className="font-display text-[2rem] leading-none text-ink glow-text">{Math.round(w.temperature)}°</span>
                  <div className="pb-0.5">
                    <div className="text-xs text-ink/90">{w.condition}</div>
                    <div className="text-[0.64rem] text-muted">Feels like {Math.round(w.feels_like)}°{symbol === '°F' ? 'F' : 'C'}</div>
                  </div>
                </div>
              </div>
              <WeatherIcon icon={w.icon} size={40} />
            </div>

            <div className="grid grid-cols-2 gap-2 text-[0.7rem]">
              <div className="flex items-center gap-1.5 border border-cyan/10 bg-navy/45 px-2 py-1.5">
                <Droplets size={12} className="text-electric" />
                <span className="text-muted">Humidity</span>
                <span className="ml-auto font-mono text-ink">{w.humidity}%</span>
              </div>
              <div className="flex items-center gap-1.5 border border-cyan/10 bg-navy/45 px-2 py-1.5">
                <Wind size={12} className="text-cyan" />
                <span className="text-muted">Wind</span>
                <span className="ml-auto font-mono text-ink">{Math.round(w.wind_speed)} {w.wind_unit}</span>
              </div>
            </div>

            {nextHours.length > 0 && (
              <div>
                <div className="mb-1 text-[0.6rem] uppercase tracking-wider text-muted">Next hours</div>
                <div className="grid grid-cols-6 gap-1">
                  {nextHours.map((h, i) => (
                    <div key={h.time} className={`flex flex-col items-center gap-1 border px-1 py-1.5 ${i === 0 ? 'border-cyan/35 bg-cyan/10' : 'border-cyan/10 bg-navy/40'}`}>
                      <span className="font-mono text-[0.6rem] text-muted">{i === 0 ? 'Now' : h.time.slice(11, 16)}</span>
                      <WeatherIcon icon={h.icon} size={14} />
                      <span className="font-mono text-[0.68rem] text-ink">{Math.round(h.temp)}°</span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {w.daily.length > 0 && (
              <div>
                <div className="mb-1 text-[0.6rem] uppercase tracking-wider text-muted">7-day forecast</div>
                <ul className="divide-y divide-cyan/10">
                  {w.daily.map((d) => {
                    const dt = new Date(`${d.date}T12:00:00`);
                    const day = dt.toLocaleDateString(undefined, { weekday: 'short' });
                    return (
                      <li key={d.date} className="flex items-center gap-2 py-1 text-[0.7rem]">
                        <span className="w-9 text-muted">{day}</span>
                        <WeatherIcon icon={d.icon} size={14} />
                        <span className="min-w-0 flex-1 truncate text-[0.66rem] text-muted">{d.condition}</span>
                        <span className="font-mono text-ink">{Math.round(d.temp_max)}°</span>
                        <span className="font-mono text-muted">{Math.round(d.temp_min)}°</span>
                      </li>
                    );
                  })}
                </ul>
              </div>
            )}

            {(w.cached || w.stale || w.error) && (
              <div className="border border-warning/30 bg-warning/10 px-2 py-1 text-[0.64rem] text-warning">
                {w.error || 'Showing cached weather data. Updates resume when you are online.'}
              </div>
            )}
            <div className="text-right text-[0.56rem] uppercase tracking-wider text-muted/60">Source: Open-Meteo · {nowHour}:00 local</div>
          </div>
        )}
      </div>
    </Panel>
  );
}
