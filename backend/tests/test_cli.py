"""Basic CLI entry-point checks (python -m jarvis)."""

import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]


def test_cli_version():
    r = subprocess.run([sys.executable, "-m", "jarvis", "--version"], cwd=str(BACKEND), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "2.0.0"


def test_cli_refuses_public_bind():
    r = subprocess.run([sys.executable, "-m", "jarvis", "--host", "0.0.0.0", "--port", "8798"], cwd=str(BACKEND), capture_output=True, text=True, timeout=60)
    assert r.returncode == 2
    assert "loopback" in r.stderr.lower()
