"""Local wake-word detection.

Default phrases ("jarvis", "hey jarvis") use the OpenWakeWord model when it is
installed. Any other activation phrase uses a small Faster-Whisper model on a
rolling audio window (higher CPU cost, documented in the UI).
"""

from __future__ import annotations

import re
import threading
from typing import Any

DEFAULT_PHRASES = ("jarvis", "hey jarvis", "ok jarvis", "jarvis?")


class WakeWordDetector:
    def __init__(self, stt_engine: Any = None) -> None:
        self.stt = stt_engine
        self._oww: Any = None
        self._oww_phrase: str | None = None
        self._lock = threading.Lock()
        self.last_error: str | None = None

    def _load_oww(self, phrase: str) -> Any:
        with self._lock:
            if self._oww is not None and self._oww_phrase == phrase:
                return self._oww
            from openwakeword.model import Model  # type: ignore
            model_name = "hey_jarvis" if phrase in ("jarvis", "hey jarvis", "ok jarvis", "jarvis?") else phrase
            self._oww = Model(wakeword_models=[model_name], inference_framework="onnx")
            self._oww_phrase = phrase
            return self._oww

    def engine_for(self, phrase: str) -> str:
        phrase = (phrase or "jarvis").strip().lower()
        if phrase in DEFAULT_PHRASES:
            try:
                import openwakeword  # noqa: F401
                return "openwakeword"
            except Exception:
                pass
        if self.stt is not None and self.stt.available()[0]:
            return "whisper"
        return "none"

    def detect(self, pcm16_16k: Any, phrase: str = "jarvis", sensitivity: float = 0.5) -> bool:
        """pcm16_16k: numpy int16 array at 16 kHz."""
        phrase = (phrase or "jarvis").strip().lower()
        engine = self.engine_for(phrase)
        if engine == "openwakeword":
            try:
                oww = self._load_oww(phrase)
                scores = oww.predict(pcm16_16k)
                threshold = max(0.2, min(0.95, 1.0 - 0.55 * float(sensitivity)))
                if scores:
                    return max(float(v) for v in scores.values()) >= threshold
                return False
            except Exception as exc:
                self.last_error = str(exc)
                return False
        if engine == "whisper":
            try:
                res = self.stt.transcribe(pcm16_16k, 16000, quality="tiny", language="en") if hasattr(self.stt, "transcribe") else {}
                if not res.get("success"):
                    return False
                text = (res.get("text") or "").lower().strip()
                words = re.findall(r"[a-z']+", text)
                target = re.findall(r"[a-z']+", phrase)
                if not target or not words:
                    return False
                n = len(target)
                return any(words[i:i + n] == target for i in range(0, len(words) - n + 1))
            except Exception as exc:
                self.last_error = str(exc)
                return False
        return False
