"""Build the standalone JARVIS backend with PyInstaller and verify its imports.

Usage: python installer/scripts/build_backend.py [--skip-install]
Run from the project root on Windows with Python 3.11/3.12 (or in GitHub Actions).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
SPEC = ROOT / "installer" / "packaging" / "jarvis-backend.spec"
DIST = BACKEND / "dist" / "jarvis-backend"


def run(cmd: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess:
    print("+", " ".join(str(c) for c in cmd))
    return subprocess.run(cmd, cwd=str(cwd or ROOT))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-install", action="store_true", help="Do not pip install requirements (already installed)")
    args = parser.parse_args()

    if not args.skip_install:
        r = run([sys.executable, "-m", "pip", "install", "--upgrade", "pip", "wheel"])
        if r.returncode != 0:
            return r.returncode
        r = run([sys.executable, "-m", "pip", "install", "-r", str(BACKEND / "requirements.txt"), "pyinstaller==6.11.1"])
        if r.returncode != 0:
            return r.returncode

    r = run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", str(SPEC)], cwd=BACKEND)
    if r.returncode != 0:
        return r.returncode

    exe = DIST / ("jarvis-backend.exe" if sys.platform == "win32" else "jarvis-backend")
    if not exe.exists():
        print(f"[build_backend] ERROR: expected executable not found: {exe}")
        return 1

    print(f"[build_backend] Built {exe}")
    # Verify imports from inside the frozen bundle, not from the source tree.
    check = subprocess.run([str(exe), "--selfcheck"], capture_output=True, text=True, timeout=300, cwd=str(DIST))
    print(check.stdout[-6000:])
    if check.stderr:
        print(check.stderr[-3000:], file=sys.stderr)
    try:
        report = json.loads(check.stdout[check.stdout.find("{"):])
    except Exception:
        print("[build_backend] ERROR: selfcheck did not return JSON")
        return 1
    if check.returncode != 0 or not report.get("ok"):
        bad = [k for k, v in report.get("modules", {}).items() if not v.get("ok")]
        print(f"[build_backend] ERROR: frozen backend selfcheck failed. Failing modules: {', '.join(bad)}")
        return 1
    print("[build_backend] Frozen backend selfcheck passed: all required modules import correctly.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
