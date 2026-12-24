"""Test configuration: isolated data directory and test token."""

import os
import tempfile

_TMP = tempfile.mkdtemp(prefix="jarvis-tests-")
os.environ["JARVIS_DATA_DIR"] = _TMP
os.environ["JARVIS_TOKEN"] = "test-token-1234567890"
os.environ["JARVIS_PORT"] = "8799"

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest  # noqa: E402

TOKEN = "test-token-1234567890"
AUTH = {"X-Jarvis-Token": TOKEN}


@pytest.fixture(scope="session")
def client():
    from fastapi.testclient import TestClient
    from jarvis.server import create_app

    app = create_app()
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def anyio_backend():
    return "asyncio"
