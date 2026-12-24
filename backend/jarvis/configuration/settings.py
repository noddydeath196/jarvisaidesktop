"""Persistent, validated user settings (no manual .env editing required)."""

from __future__ import annotations

import copy
import json
import threading
from typing import Any

from pydantic import BaseModel, Field, field_validator

from .paths import config_path

DEFAULTS: dict[str, Any] = {
    "general": {
        "user_name": "",
        "form_of_address": "Sir",
        "language": "en",
        "start_with_windows": False,
        "minimize_to_tray": True,
        "startup_greeting": True,
        "always_on_top": False,
        "setup_complete": False,
    },
    "ai": {
        "ollama_url": "http://127.0.0.1:11434",
        "model": "qwen3.5:4b",
        "context_size": 4096,
        "temperature": 0.7,
        "max_tokens": 512,
        "fast_mode": True,
        "reasoning_mode": False,
        "auto_start_ollama": True,
        "keep_alive": "10m",
    },
    "voice": {
        "enabled": True,
        "wake_word": "jarvis",
        "wake_sensitivity": 0.5,
        "voice": "en_GB-alan-medium",
        "speech_rate": 1.0,
        "speech_volume": 1.0,
        "stt_quality": "base",
        "input_device": None,
        "output_device": None,
        "auto_listen": True,
        "multilingual": False,
    },
    "camera": {
        "enabled": False,
        "device_id": 0,
        "resolution": "640x480",
        "tracking_fps": 15,
        "quality": "medium",
        "mirror_preview": True,
        "gestures": {
            "open_palm": True,
            "pinch_drag": True,
            "two_hand_zoom": True,
            "swipe": True,
            "thumbs_up": True,
            "fist": True,
            "victory": True,
        },
    },
    "appearance": {
        "transparency": 0.92,
        "animation_intensity": 1.0,
        "globe_quality": "high",
        "accent_color": "#00F0FF",
        "font_size": 1.0,
        "fullscreen": False,
        "reduced_motion": False,
        "performance_mode": False,
    },
    "weather": {
        "location_name": "London",
        "latitude": 51.5072,
        "longitude": -0.1276,
        "unit": "celsius",
        "auto_update": True,
    },
    "privacy": {
        "microphone_permission": False,
        "camera_permission": False,
        "desktop_automation_enabled": True,
        "notifications_enabled": True,
        "diagnostic_logs": True,
    },
    "advanced": {
        "telemetry_interval_ms": 1000,
    },
}

ALLOWED_GESTURES = [
    "open_palm", "pinch_drag", "two_hand_zoom", "swipe",
    "thumbs_up", "fist", "victory",
]


class SettingsStore:
    """Thread-safe JSON settings store with deep merge and automatic save."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._data: dict[str, Any] = copy.deepcopy(DEFAULTS)
        self.load()

    def load(self) -> None:
        path = config_path()
        if path.exists():
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    self._data = _deep_merge(copy.deepcopy(DEFAULTS), raw)
            except Exception:
                # Keep a backup of corrupt settings, then fall back to defaults.
                try:
                    path.replace(path.with_suffix(".corrupt.json"))
                except OSError:
                    pass
        self.save()

    def save(self) -> None:
        with self._lock:
            path = config_path()
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._data, indent=2), encoding="utf-8")
            tmp.replace(path)

    def all(self) -> dict[str, Any]:
        with self._lock:
            return copy.deepcopy(self._data)

    def get(self, section: str, key: str | None = None, default: Any = None) -> Any:
        with self._lock:
            sec = self._data.get(section, {})
            if key is None:
                return copy.deepcopy(sec)
            return copy.deepcopy(sec.get(key, default))

    def update(self, patch: dict[str, Any]) -> dict[str, Any]:
        """Merge a partial update. Unknown sections/keys are ignored."""
        with self._lock:
            for section, values in (patch or {}).items():
                if section not in DEFAULTS or not isinstance(values, dict):
                    continue
                for key, value in values.items():
                    if key not in DEFAULTS[section]:
                        continue
                    self._data[section][key] = _coerce(DEFAULTS[section][key], value)
            _validate(self._data)
            self.save()
            return self.all()

    def reset(self, section: str | None = None) -> dict[str, Any]:
        with self._lock:
            if section and section in DEFAULTS:
                self._data[section] = copy.deepcopy(DEFAULTS[section])
            elif section is None:
                self._data = copy.deepcopy(DEFAULTS)
            self.save()
            return self.all()


def _deep_merge(base: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    for k, v in patch.items():
        if k in base and isinstance(base[k], dict) and isinstance(v, dict):
            base[k] = _deep_merge(base[k], v)
        elif k in base:
            base[k] = _coerce(base[k], v)
    return base


def _coerce(template: Any, value: Any) -> Any:
    try:
        if template is None:
            return value
        if isinstance(template, bool):
            return bool(value)
        if isinstance(template, int) and not isinstance(template, bool):
            return int(value)
        if isinstance(template, float):
            return float(value)
        if isinstance(template, str):
            return str(value)
        if isinstance(template, dict) and isinstance(value, dict):
            out = dict(template)
            for k, v in value.items():
                if k in template:
                    out[k] = _coerce(template[k], v)
            return out
    except (TypeError, ValueError):
        return template
    return value


def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def _validate(data: dict[str, Any]) -> None:
    ai = data["ai"]
    ai["context_size"] = int(_clamp(float(ai["context_size"]), 512, 32768))
    ai["temperature"] = _clamp(float(ai["temperature"]), 0.0, 2.0)
    ai["max_tokens"] = int(_clamp(float(ai["max_tokens"]), 32, 8192))
    if not ai["ollama_url"].startswith(("http://127.0.0.1", "http://localhost")):
        ai["ollama_url"] = DEFAULTS["ai"]["ollama_url"]
    voice = data["voice"]
    voice["wake_sensitivity"] = _clamp(float(voice["wake_sensitivity"]), 0.1, 1.0)
    voice["speech_rate"] = _clamp(float(voice["speech_rate"]), 0.5, 2.0)
    voice["speech_volume"] = _clamp(float(voice["speech_volume"]), 0.0, 1.0)
    if voice["stt_quality"] not in ("tiny", "base", "small", "medium"):
        voice["stt_quality"] = "base"
    cam = data["camera"]
    cam["tracking_fps"] = int(_clamp(float(cam["tracking_fps"]), 5, 30))
    if cam["resolution"] not in ("640x480", "1280x720", "320x240"):
        cam["resolution"] = "640x480"
    ap = data["appearance"]
    ap["transparency"] = _clamp(float(ap["transparency"]), 0.55, 1.0)
    ap["animation_intensity"] = _clamp(float(ap["animation_intensity"]), 0.0, 1.5)
    ap["font_size"] = _clamp(float(ap["font_size"]), 0.85, 1.3)
    if ap["globe_quality"] not in ("low", "medium", "high"):
        ap["globe_quality"] = "high"
    if not isinstance(ap["accent_color"], str) or not ap["accent_color"].startswith("#"):
        ap["accent_color"] = "#00F0FF"
    if data["weather"]["unit"] not in ("celsius", "fahrenheit"):
        data["weather"]["unit"] = "celsius"
    data["advanced"]["telemetry_interval_ms"] = int(
        _clamp(float(data["advanced"]["telemetry_interval_ms"]), 250, 10000)
    )
    form = (data["general"].get("form_of_address") or "Sir").strip()
    data["general"]["form_of_address"] = form[:24] or "Sir"
    data["general"]["user_name"] = (data["general"].get("user_name") or "").strip()[:40]


class SettingsPatch(BaseModel):
    """Loose nested patch model; section validation is done by SettingsStore."""

    model_config = {"extra": "allow"}

    @field_validator("*", mode="before")
    @classmethod
    def _noop(cls, v: Any) -> Any:
        return v


_store: SettingsStore | None = None
_store_lock = threading.Lock()


def get_settings() -> SettingsStore:
    global _store
    with _store_lock:
        if _store is None:
            _store = SettingsStore()
        return _store
