"""Webcam hand tracking service using OpenCV + MediaPipe Hands.

Runs in a background thread, independent from the UI and API loop. The camera
is only opened after explicit user permission and is released on stop/close.
"""

from __future__ import annotations

import base64
import threading
import time
from typing import Any

from .gestures import GestureEngine

HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12), (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20), (0, 17),
]


class CameraService:
    def __init__(self, ctx: Any) -> None:
        self.ctx = ctx
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._cap: Any = None
        self._hands: Any = None
        self._lock = threading.Lock()
        self.error: str | None = None
        self.running = False
        self.gesture = "none"
        self.fps = 0.0
        self.frame_count = 0
        self.last_frame_ts = 0.0
        self._engine: GestureEngine | None = None
        self._preview_visible = True

    def status(self) -> dict[str, Any]:
        try:
            import cv2  # noqa: F401
            cv_ok = True
        except Exception:
            cv_ok = False
        try:
            import mediapipe  # noqa: F401
            mp_ok = True
        except Exception:
            mp_ok = False
        return {
            "running": self.running,
            "error": self.error,
            "gesture": self.gesture,
            "fps": round(self.fps, 1),
            "opencv": cv_ok,
            "mediapipe": mp_ok,
            "thread_alive": bool(self._thread and self._thread.is_alive()),
        }

    def set_preview_visible(self, visible: bool) -> None:
        self._preview_visible = bool(visible)

    def start(self) -> dict[str, Any]:
        if self.running:
            return {"success": True, "already_running": True}
        if not self.ctx.settings.get("privacy", "camera_permission", False):
            return {"success": False, "needs_permission": True,
                    "error": "Camera permission is off. Enable it in Settings > Privacy & Security or in the setup wizard."}
        try:
            import cv2  # noqa: F401
            import mediapipe as mp  # noqa: F401
        except Exception as exc:
            self.error = f"Computer vision libraries are not installed: {exc}"
            return {"success": False, "error": self.error}
        self.error = None
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="jarvis-camera", daemon=True)
        self._thread.start()
        # Give the camera a moment to open so we can report a real status.
        for _ in range(30):
            if self.running or self.error:
                break
            time.sleep(0.1)
        if self.error:
            return {"success": False, "error": self.error}
        return {"success": True, "running": self.running}

    def stop(self) -> dict[str, Any]:
        self._stop.set()
        t = self._thread
        if t and t.is_alive() and t is not threading.current_thread():
            t.join(timeout=4.0)
        self._release()
        self.running = False
        self.gesture = "none"
        self._thread = None
        self.ctx.notify("camera", {"running": False, "error": None, "gesture": "none"})
        return {"success": True, "running": False}

    def _release(self) -> None:
        try:
            if self._cap is not None:
                self._cap.release()
        except Exception:
            pass
        self._cap = None
        try:
            if self._hands is not None:
                self._hands.close()
        except Exception:
            pass
        self._hands = None

    def _run(self) -> None:
        try:
            import cv2
            import mediapipe as mp
        except Exception as exc:
            self.error = f"Computer vision libraries are not available: {exc}"
            return
        settings_cam = self.ctx.settings.get("camera")
        device = int(settings_cam.get("device_id", 0) or 0)
        w, h = 640, 480
        try:
            w, h = [int(x) for x in str(settings_cam.get("resolution", "640x480")).lower().split("x")][:2]
        except Exception:
            pass
        target_fps = max(5, int(settings_cam.get("tracking_fps", 15) or 15))
        model_complexity = 1 if settings_cam.get("quality") == "high" else 0
        mirror = bool(settings_cam.get("mirror_preview", True))

        try:
            import sys
            backend = cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY
            cap = cv2.VideoCapture(device, backend)
            if not cap.isOpened():
                cap = cv2.VideoCapture(device)
            if not cap.isOpened():
                self.error = f"Could not open camera device {device}. Check that it is connected and not used by another app."
                self.ctx.notify("camera", {"running": False, "error": self.error})
                return
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, w)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
            self._cap = cap
            hands_mp = mp.solutions.hands
            self._hands = hands_mp.Hands(
                static_image_mode=False, max_num_hands=2, model_complexity=model_complexity,
                min_detection_confidence=0.6, min_tracking_confidence=0.5,
            )
        except Exception as exc:
            self.error = f"Camera initialisation failed: {exc}"
            self._release()
            self.ctx.notify("camera", {"running": False, "error": self.error})
            return

        gestures_cfg = settings_cam.get("gestures") or {}
        engine = GestureEngine(gestures_cfg)
        self._engine = engine
        self.running = True
        self.error = None
        self.ctx.notify("camera", {"running": True, "error": None, "gesture": "none"})
        self.ctx.log("Camera activated", "info", "camera")
        interval = 1.0 / target_fps
        last_frame = 0.0
        fps_window_start = time.time()
        fps_frames = 0
        last_preview_emit = 0.0
        failing_reads = 0

        try:
            while not self._stop.is_set():
                now = time.time()
                if now - last_frame < interval:
                    time.sleep(0.005)
                    continue
                last_frame = now
                ok, frame = cap.read()
                if not ok or frame is None:
                    failing_reads += 1
                    if failing_reads > 40:
                        self.error = "The camera stopped sending frames. It may have been disconnected."
                        self.ctx.notify("camera", {"running": False, "error": self.error})
                        break
                    time.sleep(0.05)
                    continue
                failing_reads = 0
                if mirror:
                    frame = cv2.flip(frame, 1)
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                rgb.flags.writeable = False
                try:
                    result = self._hands.process(rgb)
                except Exception as exc:
                    self.error = f"Hand tracking failed: {exc}"
                    break
                hands_payload: list[dict[str, Any]] = []
                overlay = frame.copy()
                if result.multi_hand_landmarks:
                    h, fw = frame.shape[:2]
                    for i, hand_lm in enumerate(result.multi_hand_landmarks):
                        handedness = "Right"
                        try:
                            if result.multi_handedness and i < len(result.multi_handedness):
                                handedness = result.multi_handedness[i].classification[0].label
                        except Exception:
                            pass
                        pts = []
                        for lm in hand_lm.landmark:
                            pts.append((lm.x, lm.y, lm.z))
                            cx, cy = int(lm.x * fw), int(lm.y * h)
                            cv2.circle(overlay, (cx, cy), 3, (255, 240, 0), -1)
                        for a, b in HAND_CONNECTIONS:
                            pa, pb = hand_lm.landmark[a], hand_lm.landmark[b]
                            cv2.line(overlay, (int(pa.x * fw), int(pa.y * h)),
                                     (int(pb.x * fw), int(pb.y * h)), (255, 119, 0), 1)
                        hands_payload.append({"landmarks": pts, "handedness": handedness})

                # Required by MediaPipe for better tracking accuracy with multiple hands.
                events = engine.update(hands_payload, now)
                self.gesture = engine.current_gesture
                for ev in events:
                    if ev.get("action") == "activate_gesture_interaction":
                        self.ctx.log("Gesture detected: open palm - interaction active", "info", "gesture")
                    elif ev.get("action") in ("voice_listen", "sleep_mute", "toggle_media", "previous_panel", "next_panel"):
                        self.ctx.log(f"Gesture detected: {ev['gesture'].replace('_', ' ')}", "info", "gesture")
                    self.ctx.notify("gesture", ev)

                self.frame_count += 1
                fps_frames += 1
                self.last_frame_ts = now
                if now - fps_window_start >= 1.0:
                    self.fps = fps_frames / (now - fps_window_start)
                    fps_frames = 0
                    fps_window_start = now

                if self._preview_visible and (now - last_preview_emit >= max(0.066, interval)):
                    last_preview_emit = now
                    try:
                        small = cv2.resize(overlay, (480, 360))
                        enc_ok, jpg = cv2.imencode(".jpg", small, [int(cv2.IMWRITE_JPEG_QUALITY), 68])
                        if enc_ok:
                            self.ctx.notify("camera_frame", {
                                "image": base64.b64encode(jpg.tobytes()).decode("ascii"),
                                "gesture": self.gesture,
                                "landmarks": [h["landmarks"] for h in hands_payload],
                                "hands": len(hands_payload),
                                "fps": round(self.fps, 1),
                            })
                    except Exception:
                        pass
                if int(now * 2) != int((now - interval) * 2):
                    self.ctx.notify("camera", {"running": True, "gesture": self.gesture,
                                               "fps": round(self.fps, 1), "hands": len(hands_payload),
                                               "error": self.error})
        except Exception as exc:
            self.error = f"Camera loop failed: {exc}"
        finally:
            self.running = False
            self._release()
            self.ctx.notify("camera", {"running": False, "error": self.error, "gesture": "none"})
            if self.error:
                self.ctx.log(f"Camera stopped: {self.error}", "error", "camera")
