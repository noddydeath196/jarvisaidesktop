import { useEffect, useRef, useState } from 'react';
import { Camera, CameraOff, Eye, EyeOff, Hand } from 'lucide-react';
import { Panel, StatusDot, Toggle } from './ui';
import { cameraBus } from '../services/cameraBus';
import { api } from '../services/api';
import { useJarvis } from '../stores/useJarvis';

const GESTURE_GUIDE: { name: string; action: string }[] = [
  { name: 'Open palm', action: 'Activate gesture control' },
  { name: 'Pinch + drag', action: 'Rotate holographic Earth' },
  { name: 'Two-hand spread', action: 'Zoom in' },
  { name: 'Two-hand close', action: 'Zoom out' },
  { name: 'Swipe left / right', action: 'Previous / next panel' },
  { name: 'Thumbs up', action: 'Activate voice listening' },
  { name: 'Closed fist', action: 'Sleep or mute assistant' },
  { name: 'Victory sign', action: 'Toggle media playback' },
];

export default function HandTracking() {
  const cameraStatus = useJarvis((s) => s.cameraStatus);
  const settings = useJarvis((s) => s.settings);
  const toggleCamera = useJarvis((s) => s.toggleCamera);
  const updateSettings = useJarvis((s) => s.updateSettings);
  const refreshStatus = useJarvis((s) => s.refreshStatus);
  const gestureActive = useJarvis((s) => s.gestureActive);
  const pushToast = useJarvis((s) => s.pushToast);
  const imgRef = useRef<HTMLImageElement | null>(null);
  const [busy, setBusy] = useState(false);
  const [previewVisible, setPreviewVisible] = useState(true);
  const [liveGesture, setLiveGesture] = useState('none');
  const [liveFps, setLiveFps] = useState(0);

  useEffect(() => {
    refreshStatus();
  }, [refreshStatus]);

  // Pull preview frames from the camera bus into the image element at the
  // display refresh rate; only update React state for gesture/fps chips slowly.
  useEffect(() => {
    let raf = 0;
    let last = '';
    const tick = () => {
      raf = requestAnimationFrame(tick);
      const img = imgRef.current;
      if (img && cameraBus.image && cameraBus.image !== last) {
        last = cameraBus.image;
        img.src = last;
      }
    };
    raf = requestAnimationFrame(tick);
    const id = window.setInterval(() => {
      setLiveGesture((prev) => (prev === cameraBus.gesture ? prev : cameraBus.gesture));
      setLiveFps((prev) => (Math.abs(prev - cameraBus.fps) > 0.2 ? cameraBus.fps : prev));
    }, 250);
    return () => {
      cancelAnimationFrame(raf);
      window.clearInterval(id);
    };
  }, []);

  const devices = cameraStatus.devices && cameraStatus.devices.length > 0
    ? cameraStatus.devices
    : [{ index: 0, name: 'Default camera', width: 0, height: 0 }];

  const onToggle = async (next: boolean) => {
    setBusy(true);
    await toggleCamera(next);
    setBusy(false);
  };

  const onPreviewToggle = async () => {
    const next = !previewVisible;
    setPreviewVisible(next);
    try {
      await api('/api/camera/preview', { body: { visible: next } });
    } catch {
      pushToast('warn', 'Camera preview', 'Could not change preview visibility.');
    }
  };

  const onSelectDevice = async (index: number) => {
    const wasRunning = cameraStatus.running;
    await updateSettings({ camera: { device_id: index } });
    if (wasRunning) pushToast('info', 'Camera', 'Camera device changed. Restart hand tracking if the preview does not update.');
  };

  const error = cameraStatus.error;
  const running = cameraStatus.running;

  return (
    <Panel
      title="Hand Tracking"
      icon={<Hand size={12} className="text-cyan" />}
      right={
        <div className="flex items-center gap-2">
          <StatusDot ok={running} warn={!running && busy} label={running ? 'Live' : busy ? 'Starting' : 'Off'} />
          <Toggle checked={running} disabled={busy} onChange={onToggle} label="Enable camera and hand tracking" />
        </div>
      }
      className="flex-1"
    >
      <div className="scroll-area h-full space-y-2.5 p-3">
        <div className="relative aspect-[4/3] w-full overflow-hidden border border-cyan/20 bg-[#020810]">
          {running && previewVisible ? (
            <>
              <img ref={imgRef} alt="Live camera preview with hand skeleton" className="h-full w-full object-cover" draggable={false} />
              <div className="pointer-events-none absolute inset-x-0 top-0 flex items-center justify-between p-1.5">
                <span className="chip !border-cyan/40 !bg-navy/75 !py-0.5 !text-[0.58rem]">
                  <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-danger" /> LIVE
                </span>
                <span className="chip !border-cyan/40 !bg-navy/75 !py-0.5 font-mono !text-[0.58rem]">{liveGesture.replace(/_/g, ' ')}</span>
              </div>
              <div className="pointer-events-none absolute bottom-1.5 left-1.5 chip !border-cyan/30 !bg-navy/75 !py-0.5 !text-[0.56rem]">
                {liveFps.toFixed(1)} fps · gesture {gestureActive ? 'active' : 'standby'}
              </div>
              <button type="button" onClick={onPreviewToggle} className="absolute bottom-1.5 right-1.5 icon-btn !h-7 !w-7 !bg-navy/75" title="Hide preview (tracking continues)">
                <EyeOff size={13} />
              </button>
            </>
          ) : (
            <div className="flex h-full flex-col items-center justify-center gap-2 px-4 text-center">
              {running && !previewVisible ? (
                <>
                  <EyeOff size={26} className="text-cyan/60" />
                  <p className="text-xs text-muted">Preview hidden. Tracking is still active.</p>
                  <button type="button" className="btn-ghost !py-1 !text-[0.68rem]" onClick={onPreviewToggle}>
                    <Eye size={12} /> Show preview
                  </button>
                </>
              ) : (
                <>
                  <Camera size={26} className={error ? 'text-danger/70' : 'text-cyan/50'} />
                  <p className="text-xs text-muted">{error ? 'Camera unavailable' : 'Camera is off. Enable hand tracking to control JARVIS with gestures.'}</p>
                  {!error && (
                    <button type="button" className="btn-ghost !py-1 !text-[0.68rem]" disabled={busy} onClick={() => onToggle(true)}>
                      <Camera size={12} /> Enable camera
                    </button>
                  )}
                </>
              )}
            </div>
          )}
        </div>

        {error && (
          <div className="border border-danger/35 bg-danger/10 px-2.5 py-2 text-[0.7rem] leading-relaxed text-[#ffc2cc]">
            {error}
            <div className="mt-1 text-[0.64rem] text-muted">Check Windows Settings → Privacy &amp; security → Camera, close other apps using the camera, then try again.</div>
          </div>
        )}

        <div className="grid grid-cols-2 gap-2">
          <label className="block">
            <span className="mb-1 block text-[0.6rem] uppercase tracking-wider text-muted">Camera</span>
            <select className="holo-input !py-1.5 !text-[0.72rem]" value={settings.camera.device_id} disabled={running} onChange={(e) => onSelectDevice(Number(e.target.value))}>
              {devices.map((d) => (
                <option key={d.index} value={d.index}>
                  {d.name} {d.width ? `(${d.width}×${d.height})` : ''}
                </option>
              ))}
            </select>
          </label>
          <div>
            <span className="mb-1 block text-[0.6rem] uppercase tracking-wider text-muted">Preview</span>
            <button type="button" className="btn-ghost w-full !py-1.5 !text-[0.7rem]" disabled={!running} onClick={onPreviewToggle}>
              {previewVisible ? <Eye size={12} /> : <EyeOff size={12} />}
              {previewVisible ? 'Visible' : 'Hidden'}
            </button>
          </div>
        </div>

        <div className="border border-cyan/10 bg-navy/40">
          <div className="flex items-center gap-1.5 border-b border-cyan/10 px-2.5 py-1.5 text-[0.62rem] uppercase tracking-wider text-muted">
            <CameraOff size={11} /> Gesture guide
          </div>
          <ul className="scroll-area max-h-[150px] divide-y divide-cyan/5 px-2.5 py-1">
            {GESTURE_GUIDE.map((g) => (
              <li key={g.name} className="flex items-center justify-between gap-2 py-1 text-[0.68rem]">
                <span className="text-ink/90">{g.name}</span>
                <span className="text-right text-muted">{g.action}</span>
              </li>
            ))}
          </ul>
          {settings.privacy.camera_permission === false && (
            <div className="border-t border-cyan/10 px-2.5 py-1.5 text-[0.62rem] text-muted">
              Enabling the camera asks for your permission and turns on the camera privacy setting.
            </div>
          )}
        </div>
      </div>
    </Panel>
  );
}
