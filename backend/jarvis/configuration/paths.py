"""Windows storage conventions and data directory helpers.

Install dir: %LOCALAPPDATA%\\Programs\\JARVIS\\
Data dir:    %LOCALAPPDATA%\\JARVIS\\
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def data_dir() -> Path:
    override = os.environ.get("JARVIS_DATA_DIR")
    if override:
        return Path(override).expanduser().resolve()
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "JARVIS"
    # Non-Windows (development and CI on Linux/macOS).
    xdg = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(xdg) / "JARVIS"


SUBDIRS = ("config", "database", "models", "voices", "logs", "cache", "backups", "updates", "screenshots")


def ensure_data_dirs() -> Path:
    root = data_dir()
    for sub in SUBDIRS:
        (root / sub).mkdir(parents=True, exist_ok=True)
    return root


def subdir(name: str) -> Path:
    p = data_dir() / name
    p.mkdir(parents=True, exist_ok=True)
    return p


def config_path() -> Path:
    return subdir("config") / "settings.json"


def db_path() -> Path:
    return subdir("database") / "jarvis.db"


def logs_dir() -> Path:
    return subdir("logs")


def voices_dir() -> Path:
    return subdir("voices")


def models_dir() -> Path:
    return subdir("models")


def cache_dir() -> Path:
    return subdir("cache")


def token_path() -> Path:
    return subdir("config") / ".backend_token"


def resource_dir() -> Path:
    """Directory that holds bundled resources in a frozen (PyInstaller) build."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parents[2]
