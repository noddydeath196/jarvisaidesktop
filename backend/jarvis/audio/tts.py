"""Local text-to-speech with Piper. Voices download on demand into the data dir."""

from __future__ import annotations

import io
import threading
import wave
from typing import Any

import httpx

from ..configuration.paths import voices_dir

HF_BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main"

VOICE_CATALOG: dict[str, dict[str, Any]] = {
    "en_GB-alan-medium": {
        "label": "Alan - Calm British male (default)",
        "language": "en_GB", "quality": "medium",
        "path": "en/en_GB/alan/medium/en_GB-alan-medium",
    },
    "en_GB-northern_english_male-medium": {
        "label": "Northern English male",
        "language": "en_GB", "quality": "medium",
        "path": "en/en_GB/northern_english_male/medium/en_GB-northern_english_male-medium",
    },
    "en_GB-alba-medium": {
        "label": "Alba - Scottish female",
        "language": "en_GB", "quality": "medium",
        "path": "en/en_GB/alba/medium/en_GB-alba-medium",
    },
    "en_US-ryan-high": {
        "label": "Ryan - American male",
        "language": "en_US", "quality": "high",
        "path": "en/en_US/ryan/high/en_US-ryan-high",
    },
    "en_US-lessac-medium": {
        "label": "Lessac - American female",
        "language": "en_US", "quality": "medium",
        "path": "en/en_US/lessac/medium/en_US-lessac-medium",
    },
}

DEFAULT_VOICE = "en_GB-alan-medium"


class TTSEngine:
    def __init__(self) -> None:
        self._voices: dict[str, Any] = {}
        self._lock = threading.Lock()
        self.last_error: str | None = None

    def available(self) -> tuple[bool, str | None]:
        try:
            import piper_tts  # noqa: F401
            return True, None
        except Exception:
            try:
                import piper.voice  # noqa: F401
                return True, None
            except Exception as exc:
                return False, f"Piper TTS is not installed: {exc}"

    def voice_files(self, voice: str) -> tuple[str, str]:
        base = voices_dir()
        onnx = base / f"{voice}.onnx"
        config = base / f"{voice}.onnx.json"
        return str(onnx), str(config)

    def is_installed(self, voice: str) -> bool:
        onnx, cfg = self.voice_files(voice)
        import os
        return os.path.exists(onnx) and os.path.exists(cfg) and os.path.getsize(onnx) > 1_000_000

    async def ensure_voice(self, voice: str = DEFAULT_VOICE) -> dict[str, Any]:
        info = VOICE_CATALOG.get(voice)
        if not info:
            return {"success": False, "error": f"Unknown voice: {voice}"}
        onnx, cfg = self.voice_files(voice)
        import os
        if self.is_installed(voice):
            return {"success": True, "voice": voice, "already_installed": True}
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(30.0, read=600.0), follow_redirects=True) as client:
                for remote, local in ((info["path"] + ".onnx", onnx), (info["path"] + ".onnx.json", cfg)):
                    url = f"{HF_BASE}/{remote}"
                    tmp = local + ".part"
                    async with client.stream("GET", url) as r:
                        r.raise_for_status()
                        with open(tmp, "wb") as f:
                            async for chunk in r.aiter_bytes(1 << 16):
                                f.write(chunk)
                    os.replace(tmp, local)
            if not self.is_installed(voice):
                return {"success": False, "error": "Voice download was incomplete."}
            return {"success": True, "voice": voice, "already_installed": False}
        except Exception as exc:
            return {"success": False, "error": f"Could not download voice '{voice}': {exc}"}

    def _load(self, voice: str):
        with self._lock:
            if voice in self._voices:
                return self._voices[voice]
            try:
                from piper_tts import PiperVoice  # type: ignore
            except Exception:
                from piper.voice import PiperVoice  # type: ignore
            onnx, cfg = self.voice_files(voice)
            v = PiperVoice.load(onnx, config_path=cfg)
            self._voices[voice] = v
            return v

    def synthesize_wav(self, text: str, voice: str = DEFAULT_VOICE, rate: float = 1.0) -> dict[str, Any]:
        ok, err = self.available()
        if not ok:
            return {"success": False, "error": err, "audio": None}
        text = (text or "").strip()
        if not text:
            return {"success": False, "error": "No text to speak.", "audio": None}
        if not self.is_installed(voice):
            return {"success": False, "error": f"Voice '{voice}' is not downloaded yet.", "audio": None, "needs_download": True}
        try:
            v = self._load(voice)
            rate = max(0.5, min(2.0, float(rate or 1.0)))
            length_scale = 1.0 / rate
            sample_rate = int(getattr(v.config, "sample_rate", 22050))
            buf = io.BytesIO()
            pcm = b""
            try:
                from piper_tts import SynthesisConfig  # type: ignore
                syn_config = SynthesisConfig(length_scale=length_scale, normalize_audio=True)
                chunks = v.synthesize(text, syn_config=syn_config)
                pcm = b"".join(
                    (chunk.audio_int16_bytes() if callable(chunk.audio_int16_bytes) else chunk.audio_int16_bytes)
                    for chunk in chunks
                )
            except ImportError:
                # Legacy Piper API (piper-tts <= 1.2)
                try:
                    chunks = v.synthesize_stream_raw(text, length_scale=length_scale)
                    pcm = b"".join(chunks)
                except TypeError:
                    with wave.open(buf, "wb") as wf:
                        wf.setnchannels(1)
                        wf.setsampwidth(2)
                        wf.setframerate(sample_rate)
                        v.synthesize(text, wf, length_scale=length_scale)
                    pcm = None  # already written
            if pcm is not None:
                with wave.open(buf, "wb") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)
                    wf.setframerate(sample_rate)
                    wf.writeframes(pcm)
            audio = buf.getvalue()
            if len(audio) < 100:
                return {"success": False, "error": "Speech synthesis produced no audio.", "audio": None}
            return {"success": True, "audio": audio, "sample_rate": sample_rate, "error": None}
        except Exception as exc:
            self.last_error = str(exc)
            return {"success": False, "error": f"Speech synthesis failed: {exc}", "audio": None}

    def test_tone_wav(self) -> bytes:
        """A short 440 Hz tone used only to test the speakers when TTS is unavailable."""
        import math
        import struct
        sr = 22050
        frames = bytearray()
        for i in range(int(sr * 0.6)):
            env = min(1.0, i / 400.0) * min(1.0, (sr * 0.6 - i) / 1200.0)
            frames += struct.pack("<h", int(9000 * env * math.sin(2 * math.pi * 440 * i / sr)))
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(bytes(frames))
        return buf.getvalue()
