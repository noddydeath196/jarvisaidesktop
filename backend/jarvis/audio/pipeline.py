"""Continuous local voice pipeline: wake word -> VAD recording -> transcription.

The microphone is only opened when the user grants microphone permission.
Events are emitted through the application context so the UI stays in sync.
"""

from __future__ import annotations

import threading
import time
from typing import Any

SAMPLE_RATE = 16000
FRAME = 1280  # 80 ms at 16 kHz
WAKE_THRESHOLD_ENERGY = 0.004
SPEECH_START_RATIO = 3.2
SILENCE_SECONDS = 1.1
MAX_RECORD_SECONDS = 14.0
PRE_ROLL_FRAMES = 4


class VoiceService:
    def __init__(self, ctx: Any, stt: Any, wake: Any) -> None:
        self.ctx = ctx
        self.stt = stt
        self.wake = wake
        self.state: str = "off"  # off | sleeping | listening | transcribing
        self.available = True
        self.error: str | None = None
        self.last_rms: float = 0.0
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._stream: Any = None
        self._ptt_requested = threading.Event()
        self._suppress_until = 0.0
        self._noise_floor = 0.004

    def status(self) -> dict[str, Any]:
        try:
            import sounddevice  # noqa: F401
            sd_ok = True
        except Exception:
            sd_ok = False
        stt_ok, stt_err = self.stt.available() if self.stt else (False, "STT missing")
        return {
            "running": bool(self._thread and self._thread.is_alive()),
            "state": self.state,
            "available": self.available and sd_ok,
            "sounddevice": sd_ok,
            "stt_available": stt_ok,
            "stt_error": stt_err,
            "wake_engine": self.wake.engine_for(self.ctx.settings.get("voice", "wake_word", "jarvis")) if self.wake else "none",
            "error": self.error,
            "rms": round(self.last_rms, 5),
        }

    def start(self) -> dict[str, Any]:
        if not self.ctx.settings.get("privacy", "microphone_permission", False):
            return {"success": False, "needs_permission": True,
                    "error": "Microphone permission is off. Enable it in Settings > Privacy & Security or in the setup wizard."}
        if not self.ctx.settings.get("voice", "enabled", True):
            return {"success": False, "error": "Voice assistant is disabled in Settings > Voice."}
        if self._thread and self._thread.is_alive():
            return {"success": True, "state": self.state, "already_running": True}
        try:
            import sounddevice  # noqa: F401
        except Exception as exc:
            self.error = f"Audio input library is not available: {exc}"
            self.available = False
            return {"success": False, "error": self.error}
        self._stop.clear()
        self._ptt_requested.clear()
        self.error = None
        self.state = "sleeping"
        self._thread = threading.Thread(target=self._run, name="jarvis-voice", daemon=True)
        self._thread.start()
        return {"success": True, "state": self.state}

    def stop(self) -> dict[str, Any]:
        self._stop.set()
        thread = self._thread
        if thread and thread.is_alive() and thread is not threading.current_thread():
            thread.join(timeout=3.0)
        self._close_stream()
        self._thread = None
        self.state = "off"
        return {"success": True, "state": "off"}

    def _close_stream(self) -> None:
        try:
            if self._stream is not None:
                self._stream.stop()
                self._stream.close()
        except Exception:
            pass
        self._stream = None

    def suppress(self, seconds: float) -> None:
        """Pause listening while JARVIS is speaking (prevents self-hearing)."""
        self._suppress_until = max(self._suppress_until, time.time() + max(0.0, seconds))

    def push_to_talk(self) -> dict[str, Any]:
        if not (self._thread and self._thread.is_alive()):
            res = self.start()
            if not res.get("success"):
                return res
        self._suppress_until = 0.0
        self._ptt_requested.set()
        return {"success": True, "state": "listening"}

    def _set_state(self, state: str) -> None:
        self.state = state
        self.ctx.notify("voice", {"state": state})

    def _run(self) -> None:
        try:
            import numpy as np
            import sounddevice as sd
        except Exception as exc:
            self.error = f"Audio libraries are not available: {exc}"
            self.available = False
            self.state = "off"
            self.ctx.notify("voice", {"state": "off", "error": self.error})
            return

        device = self.ctx.settings.get("voice", "input_device", None)
        try:
            stream = sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="int16",
                                    blocksize=FRAME, device=device)
            stream.start()
            self._stream = stream
        except Exception as exc:
            self.error = f"Could not open the microphone: {exc}"
            self.state = "off"
            self.ctx.notify("voice", {"state": "off", "error": self.error})
            return

        wake_buffer = np.zeros(SAMPLE_RATE * 2, dtype=np.int16)
        phrase = self.ctx.settings.get("voice", "wake_word", "jarvis")
        sensitivity = float(self.ctx.settings.get("voice", "wake_sensitivity", 0.5))
        recording: list[Any] = []
        pre_roll: list[Any] = []
        speech_started_at = 0.0
        silence_frames = 0
        speaking_frames = 0
        listening = False
        last_wake_check = 0.0

        try:
            while not self._stop.is_set():
                data, _overflow = stream.read(FRAME)
                frame = np.frombuffer(data.tobytes(), dtype=np.int16) if not isinstance(data, np.ndarray) else data.reshape(-1).astype(np.int16)
                if frame.size < FRAME:
                    frame = np.pad(frame, (0, FRAME - frame.size))
                now = time.time()
                rms = float(np.sqrt(np.mean((frame.astype(np.float32) / 32768.0) ** 2)))
                self.last_rms = rms
                if now < self._suppress_until:
                    # JARVIS is speaking: ignore audio, flush recording.
                    if listening:
                        listening = False
                        recording = []
                        pre_roll = []
                        self._set_state("sleeping")
                    continue

                if self._ptt_requested.is_set() or listening:
                    if not listening:
                        self._ptt_requested.clear()
                        listening = True
                        recording = list(pre_roll[-PRE_ROLL_FRAMES:])
                        speech_started_at = now
                        silence_frames = 0
                        speaking_frames = 0
                        self._set_state("listening")
                    recording.append(frame.copy())
                    threshold = max(0.007, self._noise_floor * 2.5)
                    if rms > threshold:
                        speaking_frames += 1
                        silence_frames = 0
                    else:
                        if speaking_frames > 0:
                            silence_frames += 1
                    elapsed = now - speech_started_at
                    if speaking_frames >= 3 and silence_frames * (FRAME / SAMPLE_RATE) >= SILENCE_SECONDS:
                        listening = False
                        self._finish_recording(recording)
                        recording = []
                        pre_roll = []
                    elif elapsed >= MAX_RECORD_SECONDS:
                        listening = False
                        self._finish_recording(recording)
                        recording = []
                        pre_roll = []
                    continue

                # Not in an utterance: adapt noise floor and look for the wake word.
                self._noise_floor = 0.98 * self._noise_floor + 0.02 * rms
                pre_roll.append(frame.copy())
                if len(pre_roll) > PRE_ROLL_FRAMES:
                    pre_roll.pop(0)
                wake_buffer = np.concatenate([wake_buffer[FRAME:], frame])
                if now - last_wake_check >= 0.25:
                    last_wake_check = now
                    if rms > WAKE_THRESHOLD_ENERGY and self.wake is not None:
                        try:
                            if self.wake.detect(wake_buffer, phrase, sensitivity):
                                self._on_wake()
                                wake_buffer = np.zeros(SAMPLE_RATE * 2, dtype=np.int16)
                        except Exception:
                            pass
        except Exception as exc:
            self.error = f"Microphone stream stopped: {exc}"
            self.ctx.notify("voice", {"state": "off", "error": self.error})
        finally:
            self._close_stream()
            self.state = "off"

    def _on_wake(self) -> None:
        self._ptt_requested.set()
        self.ctx.notify("voice", {"event": "wake"})

    def _finish_recording(self, recording: list[Any]) -> None:
        import numpy as np
        self._set_state("transcribing")
        audio = np.concatenate(recording) if recording else np.zeros(0, dtype=np.int16)
        quality = self.ctx.settings.get("voice", "stt_quality", "base")
        language = "auto" if self.ctx.settings.get("voice", "multilingual", False) else "en"
        result = self.stt.transcribe(audio, SAMPLE_RATE, quality=quality, language=language)
        if not result.get("success"):
            self.ctx.notify("voice", {"event": "error", "error": result.get("error")})
        else:
            text = (result.get("text") or "").strip()
            if text:
                self.ctx.notify("voice", {"event": "transcript", "text": text})
        if not self._stop.is_set():
            self._set_state("sleeping")

    def test_microphone(self, seconds: float = 2.0) -> dict[str, Any]:
        try:
            import numpy as np
            import sounddevice as sd
        except Exception as exc:
            return {"success": False, "error": f"Audio input library is not available: {exc}"}
        device = self.ctx.settings.get("voice", "input_device", None)
        try:
            frames = int(SAMPLE_RATE * max(0.5, min(5.0, seconds)))
            data = sd.rec(frames, samplerate=SAMPLE_RATE, channels=1, dtype="int16", device=device)
            sd.wait()
            arr = data.reshape(-1).astype(np.float32) / 32768.0
            rms = float(np.sqrt(np.mean(arr ** 2))) if arr.size else 0.0
            peak = float(np.max(np.abs(arr))) if arr.size else 0.0
            return {"success": True, "rms": round(rms, 5), "peak": round(peak, 4),
                    "signal_detected": rms > 0.004, "seconds": seconds}
        except Exception as exc:
            return {"success": False, "error": f"Microphone test failed: {exc}"}
