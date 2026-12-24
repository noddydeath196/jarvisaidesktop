"""Entry point: python -m jarvis [--host 127.0.0.1] [--port 8765].

Also supports:
  --version    print the version and exit
  --selfcheck  import every runtime dependency and report JSON (used by builds)
"""

from __future__ import annotations

import argparse
import importlib
import json
import os
import sys

from . import __version__


def selfcheck() -> int:
    """Import every runtime dependency. Returns 0 only if all required imports work."""
    modules = {
        # core
        "fastapi": True, "uvicorn": True, "httpx": True, "psutil": True, "pydantic": True,
        "sqlite3": True, "websockets": True, "cryptography.fernet": True, "PIL.ImageGrab": True,
        # audio
        "numpy": True, "sounddevice": True, "faster_whisper": True, "piper_tts": True, "openwakeword": True,
        # vision
        "cv2": True, "mediapipe": True,
    }
    results: dict[str, dict[str, object]] = {}
    ok = True
    for name, required in modules.items():
        try:
            importlib.import_module(name)
            results[name] = {"ok": True}
        except Exception as exc:  # pragma: no cover - exercised only in broken bundles
            results[name] = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
            if required:
                ok = False
    print(json.dumps({"version": __version__, "ok": ok, "modules": results}, indent=2))
    return 0 if ok else 1


def main() -> None:
    parser = argparse.ArgumentParser(prog="jarvis", description="JARVIS local backend")
    parser.add_argument("--host", default=os.environ.get("JARVIS_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("JARVIS_PORT", "8765")))
    parser.add_argument("--reload", action="store_true")
    parser.add_argument("--version", action="store_true")
    parser.add_argument("--selfcheck", action="store_true")
    args = parser.parse_args()

    if args.version:
        print(__version__)
        return
    if args.selfcheck:
        sys.exit(selfcheck())

    # Security: never bind the backend to a non-loopback address.
    if args.host not in ("127.0.0.1", "localhost", "::1"):
        print("JARVIS backend refuses to bind to a non-loopback interface.", file=sys.stderr)
        sys.exit(2)

    from .configuration.paths import ensure_data_dirs
    from .security.auth import get_or_create_token

    ensure_data_dirs()
    token = get_or_create_token()
    os.environ["JARVIS_TOKEN"] = token

    import uvicorn

    from .server import create_app

    app = create_app()
    uvicorn.run(
        app,
        host=args.host,
        port=args.port,
        log_level=os.environ.get("JARVIS_LOG_LEVEL", "info"),
        access_log=False,
        ws_ping_interval=20,
        ws_ping_timeout=20,
    )


if __name__ == "__main__":
    main()
