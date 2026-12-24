import { useEffect, useRef } from 'react';
import { audioBus } from '../audio/audioEngine';
import { useJarvis } from '../stores/useJarvis';

/** Circular frequency-reactive visualizer drawn around the globe from live audio data. */
export default function Visualizer() {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const aiState = useJarvis((s) => s.assistantState);
  const reduced = useJarvis((s) => s.settings.appearance.reduced_motion);
  const perf = useJarvis((s) => s.settings.appearance.performance_mode);
  const stateRef = useRef(aiState);
  stateRef.current = aiState;
  const reducedRef = useRef(reduced);
  reducedRef.current = reduced;
  const perfRef = useRef(perf);
  perfRef.current = perf;

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    let raf = 0;
    let w = 0;
    let h = 0;
    const bars = 84;
    const smooth = new Float32Array(bars);
    const wave = new Float32Array(180);
    let waveSmooth = new Float32Array(180);

    const resize = () => {
      const rect = canvas.parentElement?.getBoundingClientRect();
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      w = rect?.width || 600;
      h = rect?.height || 420;
      canvas.width = Math.max(1, Math.floor(w * dpr));
      canvas.height = Math.max(1, Math.floor(h * dpr));
      canvas.style.width = `${w}px`;
      canvas.style.height = `${h}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };
    resize();
    const ro = new ResizeObserver(resize);
    if (canvas.parentElement) ro.observe(canvas.parentElement);

    const draw = (t: number) => {
      raf = requestAnimationFrame(draw);
      ctx.clearRect(0, 0, w, h);
      const cx = w / 2;
      const cy = h / 2;
      const size = Math.min(w, h);
      const baseR = size * 0.355;
      const data = audioBus.getFrequencyData();
      const hasAudio = data.length > 0;
      const st = stateRef.current;
      const accent = st === 'error' ? '255, 181, 71' : '0, 240, 255';
      const level = hasAudio ? audioBus.level : 0;
      const sensitivity = st === 'listening' || st === 'speaking' ? 1.15 : 0.85;

      // Outer compass ring with ticks and cardinal marks
      ctx.save();
      ctx.translate(cx, cy);
      const ticks = 120;
      for (let i = 0; i < ticks; i++) {
        const a = (i / ticks) * Math.PI * 2 - Math.PI / 2;
        const major = i % 10 === 0;
        const r1 = baseR + size * 0.105;
        const r2 = r1 + (major ? size * 0.02 : size * 0.009);
        ctx.strokeStyle = `rgba(${accent}, ${major ? 0.55 : 0.22})`;
        ctx.lineWidth = major ? 1.4 : 1;
        ctx.beginPath();
        ctx.moveTo(Math.cos(a) * r1, Math.sin(a) * r1);
        ctx.lineTo(Math.cos(a) * r2, Math.sin(a) * r2);
        ctx.stroke();
      }
      ctx.strokeStyle = `rgba(${accent}, 0.18)`;
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.arc(0, 0, baseR + size * 0.095, 0, Math.PI * 2);
      ctx.stroke();

      // Cardinal labels
      ctx.font = `600 ${Math.max(10, size * 0.024)}px Orbitron, sans-serif`;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillStyle = `rgba(${accent}, 0.72)`;
      const labelR = baseR + size * 0.148;
      (['N', 'E', 'S', 'W'] as const).forEach((label, i) => {
        const a = (i * Math.PI) / 2 - Math.PI / 2;
        ctx.fillText(label, Math.cos(a) * labelR, Math.sin(a) * labelR);
      });

      // Frequency bars around the globe
      for (let i = 0; i < bars; i++) {
        let target = 0;
        if (hasAudio) {
          const idx = Math.min(data.length - 1, Math.floor((i / bars) * data.length * 0.72) + 1);
          target = (data[idx] / 255) * sensitivity;
        }
        // Ambient idle motion so the ring stays alive, but bars only rise with real audio.
        if (!reducedRef.current) target = Math.max(target, 0.035 + Math.sin(t * 0.0012 + i * 0.35) * 0.02);
        smooth[i] = smooth[i] * 0.78 + target * 0.22;
        const angle = (i / bars) * Math.PI * 2 - Math.PI / 2;
        const len = size * 0.012 + smooth[i] * size * 0.095;
        const r1 = baseR + size * 0.018;
        ctx.strokeStyle = `rgba(${accent}, ${0.28 + smooth[i] * 0.65})`;
        ctx.lineWidth = Math.max(1.4, size * 0.006);
        ctx.lineCap = 'round';
        ctx.beginPath();
        ctx.moveTo(Math.cos(angle) * r1, Math.sin(angle) * r1);
        ctx.lineTo(Math.cos(angle) * (r1 + len), Math.sin(angle) * (r1 + len));
        ctx.stroke();
      }

      // Circular waveform ring from live frequencies
      if (hasAudio && !perfRef.current) {
        for (let i = 0; i < wave.length; i++) {
          const idx = Math.floor((i / wave.length) * data.length);
          wave[i] = (data[idx] / 255 - 0.25) * sensitivity;
        }
        for (let i = 0; i < wave.length; i++) waveSmooth[i] = waveSmooth[i] * 0.72 + wave[i] * 0.28;
        ctx.beginPath();
        for (let i = 0; i <= wave.length; i++) {
          const k = i % wave.length;
          const a = (k / wave.length) * Math.PI * 2 - Math.PI / 2;
          const r = baseR + size * 0.065 + waveSmooth[k] * size * 0.035;
          const x = Math.cos(a) * r;
          const y = Math.sin(a) * r;
          if (i === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.closePath();
        ctx.strokeStyle = `rgba(${accent}, ${0.3 + level * 0.5})`;
        ctx.lineWidth = 1.6;
        ctx.shadowColor = `rgba(${accent}, 0.7)`;
        ctx.shadowBlur = 12;
        ctx.stroke();
        ctx.shadowBlur = 0;
      } else if (!reducedRef.current) {
        // Subtle idle technical ring
        ctx.beginPath();
        ctx.arc(0, 0, baseR + size * 0.065, 0, Math.PI * 2);
        ctx.strokeStyle = `rgba(${accent}, 0.12)`;
        ctx.lineWidth = 1;
        ctx.setLineDash([4, 10]);
        ctx.lineDashOffset = -t * 0.008;
        ctx.stroke();
        ctx.setLineDash([]);
      }

      // State-coloured centre glow behind the Earth
      if (st === 'speaking' || st === 'listening') {
        const g = ctx.createRadialGradient(0, 0, baseR * 0.4, 0, 0, baseR * 1.25);
        g.addColorStop(0, `rgba(${accent}, ${0.05 + level * 0.14})`);
        g.addColorStop(1, 'rgba(0,0,0,0)');
        ctx.fillStyle = g;
        ctx.beginPath();
        ctx.arc(0, 0, baseR * 1.25, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.restore();
    };
    raf = requestAnimationFrame(draw);
    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
    };
  }, []);

  return <canvas ref={canvasRef} className="pointer-events-none absolute inset-0 z-[5] h-full w-full" aria-hidden="true" />;
}
