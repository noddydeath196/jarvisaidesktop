"""Local speech-to-text with Faster-Whisper (lazy loading, cached models)."""

from __future__ import annotations

import threading
from typing import Any

from ..configuration.paths import models_dir

_MODEL_LOCK = threading.Lock()


class STTEngine:
    def __init__(self) -> None:
        self._models: dict[str, Any] = {}
        self._load_lock = threading.Lock()
        self.last_error: str | None = None

    def available(self) -> tuple[bool, str | None]:
        try:
            import faster_whisper  # noqa: F401
            return True, None
        except Exception as exc:
            return False, f"Faster-Whisper is not installed: {exc}"

    def _load(self, quality: str):
        quality = quality if quality in ("tiny", "base", "small", "medium") else "base"
        with self._load_lock:
            if quality in self._models:
                return self._models[quality]
            from faster_whisper import WhisperModel  # type: ignore
            model = WhisperModel(
                quality,
                device="cpu",
                compute_type="int8",
                download_root=str(models_dir() / "whisper"),
                cpu_threads=4,
            )
            self._models[quality] = model
            return model

    def ensure_model(self, quality: str = "base") -> dict[str, Any]:
        ok, err = self.available()
        if not ok:
            return {"success": False, "error": err}
        try:
            self._load(quality)
            return {"success": True, "model": quality}
        except Exception as exc:
            self.last_error = str(exc)
            return {"success": False, "error": f"Could not load speech recognition model '{quality}': {exc}"}

    def transcribe(self, audio: bytes | Any, sample_rate: int = 16000, quality: str = "base",
                   language: str = "en") -> dict[str, Any]:
        ok, err = self.available()
        if not ok:
            return {"success": False, "text": "", "error": err}
        try:
            import numpy as np
            if isinstance(audio, (bytes, bytearray, memoryview)):
                arr = np.frombuffer(bytes(audio), dtype=np.int16).astype(np.float32) / 32768.0
            else:
                arr = np.asarray(audio, dtype=np.float32)
                if arr.dtype != np.float32:
                    arr = arr.astype(np.float32)
                if arr.size and float(np.max(np.abs(arr))) > 1.5:
                    arr = arr / 32768.0
            if arr.size == 0:
                return {"success": True, "text": "", "error": None}
            if sample_rate != 16000:
                arr = _resample(arr, sample_rate, 16000)
            model = self._load(quality)
            segments, info = model.transcribe(
                arr, language=None if language == "auto" else language,
                beam_size=1, vad_filter=True, condition_on_previous_text=False,
            )
            text = " ".join(seg.text.strip() for seg in segments).strip()
            return {"success": True, "text": text, "language": getattr(info, "language", language), "error": None}
        except Exception as exc:
            self.last_error = str(exc)
            return {"success": False, "text": "", "error": f"Speech recognition failed: {exc}"}


def _resample(arr: Any, src: int, dst: int) -> Any:
    import numpy as np
    if src == dst or arr.size == 0:
        return arr
    duration = arr.size / float(src)
    n_dst = int(round(duration * dst))
    if n_dst <= 0:
        return arr[:0]
    x_old = np.linspace(0.0, duration, num=arr.size, endpoint=False)
    x_new = np.linspace(0.0, duration, num=n_dst, endpoint=False)
    return np.interp(x_new, x_old, arr).astype(np.float32)
