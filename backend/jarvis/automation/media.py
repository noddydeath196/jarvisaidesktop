"""Media keys and system volume control (Windows)."""

from __future__ import annotations

import ctypes
import sys
from typing import Any

IS_WINDOWS = sys.platform == "win32"

MEDIA_KEYS = {
    "next": 0xB0, "previous": 0xB1, "stop": 0xB2, "play_pause": 0xB3,
    "mute": 0xAD, "volume_down": 0xAE, "volume_up": 0xAF,
}
KEYEVENTF_KEYUP = 0x0002


def _press_vk(vk: int, times: int = 1) -> None:
    user32 = ctypes.windll.user32  # type: ignore[attr-defined]
    for _ in range(max(1, times)):
        user32.keybd_event(vk, 0, 0, 0)
        user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)


def media_action(action: str) -> dict[str, Any]:
    aliases = {
        "play": "play_pause", "pause": "play_pause", "toggle": "play_pause", "playpause": "play_pause",
        "play/pause": "play_pause", "next_track": "next", "next": "next", "skip": "next",
        "previous_track": "previous", "previous": "previous", "prev": "previous",
        "stop": "stop", "mute": "mute", "volume_down": "volume_down", "volume_up": "volume_up",
        "volumedown": "volume_down", "volumeup": "volume_up",
    }
    key = aliases.get((action or "").strip().lower())
    if not key:
        return {"success": False, "error": "Unknown media action."}
    if not IS_WINDOWS:
        return {"success": False, "error": "Media controls are supported on Windows only."}
    try:
        _press_vk(MEDIA_KEYS[key])
        return {"success": True, "action": key}
    except Exception as exc:
        return {"success": False, "error": f"Media key failed: {exc}"}


def adjust_volume(change: int) -> dict[str, Any]:
    if not IS_WINDOWS:
        return {"success": False, "error": "Volume control is supported on Windows only."}
    try:
        steps = min(20, max(1, abs(int(change)) // 2 or 1))
        _press_vk(MEDIA_KEYS["volume_up" if change > 0 else "volume_down"], steps)
        return {"success": True, "change": change, "steps": steps}
    except Exception as exc:
        return {"success": False, "error": f"Volume change failed: {exc}"}


def get_volume() -> dict[str, Any]:
    if not IS_WINDOWS:
        return {"success": False, "error": "Volume control is supported on Windows only.", "supported": False}
    try:
        from pycaw.pycaw import AudioUtilities  # type: ignore
        device = AudioUtilities.GetSpeakers()
        volume = device.EndpointVolume
        return {
            "success": True, "supported": True,
            "percent": round(float(volume.GetMasterVolumeLevelScalar()) * 100),
            "muted": bool(volume.GetMute()),
        }
    except Exception as exc:
        return {"success": False, "supported": False, "error": f"Volume read failed: {exc}"}


def set_volume(level: int) -> dict[str, Any]:
    if not IS_WINDOWS:
        return {"success": False, "error": "Volume control is supported on Windows only."}
    try:
        from pycaw.pycaw import AudioUtilities  # type: ignore
        level = max(0, min(100, int(level)))
        device = AudioUtilities.GetSpeakers()
        volume = device.EndpointVolume
        volume.SetMasterVolumeLevelScalar(level / 100.0, None)
        return {"success": True, "percent": level}
    except Exception as exc:
        return {"success": False,
                "error": f"Exact volume control needs a working Windows audio endpoint: {exc}"}


def set_mute(muted: bool) -> dict[str, Any]:
    if not IS_WINDOWS:
        return {"success": False, "error": "Mute is supported on Windows only."}
    try:
        from pycaw.pycaw import AudioUtilities  # type: ignore
        device = AudioUtilities.GetSpeakers()
        device.EndpointVolume.SetMute(1 if muted else 0, None)
        return {"success": True, "muted": muted}
    except Exception as exc:
        if muted:
            return media_action("mute")
        return {"success": False, "error": f"Unmute failed: {exc}"}
