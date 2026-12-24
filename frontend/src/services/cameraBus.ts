/** Lightweight mutable holder for camera preview frames (avoids store re-renders at 15 fps). */

export interface CameraFrame {
  image: string;
  gesture: string;
  fps: number;
  hands: number;
  ts: number;
}

export const cameraBus: CameraFrame = { image: '', gesture: 'none', fps: 0, hands: 0, ts: 0 };

export function setCameraBus(frame: Partial<CameraFrame>) {
  Object.assign(cameraBus, frame, { ts: Date.now() });
}
