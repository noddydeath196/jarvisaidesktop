# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for the standalone JARVIS backend (Windows x64).

Builds backend/dist/jarvis-backend/ (one-dir mode for reliable native DLL
loading and faster startup) containing jarvis-backend.exe and all Python
packages, native libraries and model support files.
"""

import os
from pathlib import Path

from PyInstaller.utils.hooks import collect_all

SPEC_DIR = Path(SPECPATH).resolve()  # type: ignore[name-defined]
ROOT = SPEC_DIR.parents[1]
BACKEND = ROOT / "backend"

datas = []
binaries = []
hiddenimports = [
    "jarvis", "jarvis.__main__", "jarvis.server", "jarvis.services",
    "uvicorn.logging", "uvicorn.loops", "uvicorn.loops.auto", "uvicorn.protocols",
    "uvicorn.protocols.http", "uvicorn.protocols.http.auto", "uvicorn.protocols.websockets",
    "uvicorn.protocols.websockets.auto", "uvicorn.lifespan", "uvicorn.lifespan.on",
    "websockets.legacy", "websockets.legacy.server",
    "email.mime.multipart", "email.mime.text",
]

# Heavy packages with data files and compiled extensions.
PACKAGES_WITH_DATA = [
    "mediapipe", "faster_whisper", "ctranslate2", "onnxruntime", "tokenizers", "av",
    "huggingface_hub", "piper_tts", "openwakeword", "sounddevice", "cv2", "numpy",
    "scipy", "matplotlib", "sklearn",
    "pycaw", "comtypes", "winotify", "certifi", "httpx", "httpcore",
]
for pkg in PACKAGES_WITH_DATA:
    try:
        d, b, h = collect_all(pkg)
        datas += d
        binaries += b
        hiddenimports += h
        print(f"[spec] collect_all({pkg}): {len(d)} data, {len(b)} binaries, {len(h)} hidden imports")
    except Exception as exc:  # package not installed on this platform (for example win-only deps on CI cache)
        print(f"[spec] collect_all({pkg}) skipped: {exc}")

# openwakeword imports scipy at runtime (scipy.io.wavfile, scipy.signal). scipy's
# compiled extension modules must be copied as binaries, not only its Python files.
# mediapipe imports matplotlib at import time. Both are collected above.
hiddenimports += [
    "scipy", "scipy.io.wavfile", "scipy.signal", "scipy.special",
    "matplotlib", "matplotlib.pyplot", "matplotlib.backends",
]
# Tk stays excluded; matplotlib uses its non-interactive Agg backend in the frozen app.


# The backend source is pure Python; pass it as data as well so runtime helpers
# (such as resource lookups next to the package) keep working.
datas += [(str(BACKEND / "jarvis"), "jarvis")]

a = Analysis(
    [str(SPEC_DIR / "backend_entry.py")],
    pathex=[str(BACKEND)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "torch", "torchaudio", "torchvision", "tensorflow", "PyQt5", "PySide6", "IPython", "pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="jarvis-backend",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,  # stdout is captured through hidden pipes by Electron (no visible console)
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ROOT / "resources" / "icons" / "icon.ico") if (ROOT / "resources" / "icons" / "icon.ico").exists() else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="jarvis-backend",
)
