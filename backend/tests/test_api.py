"""API integration tests using FastAPI TestClient (real app, real SQLite, no AI model needed)."""

from conftest import AUTH, TOKEN


def test_health_is_public(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok" and body["version"] == "2.0.0" and body["publisher"] == "ClickLytics"


def test_auth_is_required(client):
    assert client.get("/api/status").status_code == 401
    assert client.get("/api/status", headers={"X-Jarvis-Token": "wrong"}).status_code == 401
    r = client.get("/api/status", headers=AUTH)
    assert r.status_code == 200
    assert "ai" in r.json() and "voice" in r.json() and "camera" in r.json()


def test_vitals_are_real(client):
    r = client.get("/api/system/vitals", headers=AUTH)
    assert r.status_code == 200
    v = r.json()
    assert 0 <= v["cpu_percent"] <= 100
    assert 0 < v["ram_percent"] <= 100
    assert v["ram_total_gb"] > 0
    assert v["platform"]


def test_settings_roundtrip_and_persistence(client):
    r = client.put("/api/settings", headers=AUTH, json={"general": {"form_of_address": "Boss"}})
    assert r.status_code == 200
    assert r.json()["settings"]["general"]["form_of_address"] == "Boss"
    s = client.get("/api/settings", headers=AUTH).json()["settings"]
    assert s["general"]["form_of_address"] == "Boss"
    r = client.put("/api/settings", headers=AUTH, json={"general": {"form_of_address": "Sir"}})
    assert r.json()["settings"]["general"]["form_of_address"] == "Sir"
    # Reject non-loopback Ollama URLs
    r = client.put("/api/settings", headers=AUTH, json={"ai": {"ollama_url": "http://evil.example.com"}})
    assert r.json()["settings"]["ai"]["ollama_url"].startswith("http://127.0.0.1")


def test_memory_endpoints(client):
    r = client.post("/api/memory", headers=AUTH, json={"content": "API test memory", "category": "fact"})
    assert r.status_code == 200
    mem_id = r.json()["memory"]["id"]
    r = client.get("/api/memory?query=API%20test", headers=AUTH)
    assert any(m["id"] == mem_id for m in r.json()["memories"])
    r = client.put(f"/api/memory/{mem_id}", headers=AUTH, json={"content": "Updated API memory", "pinned": True})
    assert r.json()["memory"]["pinned"] == 1
    r = client.delete(f"/api/memory/{mem_id}", headers=AUTH)
    assert r.json()["success"] is True
    assert client.post("/api/memory", headers=AUTH, json={"content": ""}).status_code == 400
    export = client.get("/api/memory/export", headers=AUTH).json()
    assert export["success"] and "memories" in export["data"]


def test_clear_memory_requires_confirmation(client):
    assert client.post("/api/memory/clear", headers=AUTH, json={}).status_code == 400


def test_notes_and_reminders(client):
    r = client.post("/api/notes", headers=AUTH, json={"title": "Test note", "content": "Hello"})
    assert r.status_code == 200
    nid = r.json()["note"]["id"]
    assert any(n["id"] == nid for n in client.get("/api/notes", headers=AUTH).json()["notes"])
    assert client.delete(f"/api/notes/{nid}", headers=AUTH).json()["success"] is True

    r = client.post("/api/reminders", headers=AUTH, json={"text": "Test reminder", "when": "tomorrow at 5 PM"})
    assert r.status_code == 200
    rid = r.json()["reminder"]["id"]
    assert any(x["id"] == rid for x in client.get("/api/reminders", headers=AUTH).json()["reminders"])
    assert client.post("/api/reminders", headers=AUTH, json={"text": "Bad", "when": "someday"}).status_code == 400
    assert client.delete(f"/api/reminders/{rid}", headers=AUTH).json()["success"] is True


def test_timers(client):
    r = client.post("/api/timers", headers=AUTH, json={"seconds": 60, "label": "Test"})
    assert r.status_code == 200
    tid = r.json()["timer"]["id"]
    assert any(t["id"] == tid for t in client.get("/api/timers", headers=AUTH).json()["timers"])
    assert client.delete(f"/api/timers/{tid}", headers=AUTH).json()["success"] is True
    assert client.post("/api/timers", headers=AUTH, json={"seconds": -1}).status_code == 400


def test_desktop_automation_disable_blocks_launch(client):
    client.put("/api/settings", headers=AUTH, json={"privacy": {"desktop_automation_enabled": False}})
    r = client.post("/api/system/apps/launch", headers=AUTH, json={"application": "chrome"})
    assert r.status_code == 403
    client.put("/api/settings", headers=AUTH, json={"privacy": {"desktop_automation_enabled": True}})
    apps = client.get("/api/system/apps", headers=AUTH).json()["applications"]
    assert len(apps) >= 10


def test_close_and_power_require_confirmation(client):
    assert client.post("/api/system/apps/close", headers=AUTH, json={"application": "notepad"}).status_code == 400
    r = client.post("/api/system/power", headers=AUTH, json={"action": "shutdown", "confirm": False}).json()
    assert r.get("requires_confirmation") is True


def test_diagnostics_and_report(client):
    r = client.post("/api/diagnostics/run", headers=AUTH)
    assert r.status_code == 200
    body = r.json()
    assert body["summary"]["pass"] >= 6
    names = {c["name"] for c in body["checks"]}
    assert {"Backend service", "Database", "Ollama service", "AI model", "Configuration"} <= names
    rep = client.post("/api/diagnostics/report", headers=AUTH)
    assert rep.status_code == 200 and "Diagnostic Report" in rep.json()["report"]


def test_logs_contain_real_events(client):
    events = client.get("/api/logs", headers=AUTH).json()["events"]
    messages = [e["message"] for e in events]
    assert "AI engine initialized" in messages


def test_websocket_requires_token(client):
    import pytest
    from starlette.websockets import WebSocketDisconnect
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws?token=wrong") as ws:
            ws.receive_json()


def test_websocket_chat_deterministic(client):
    with client.websocket_connect(f"/ws?token={TOKEN}") as ws:
        hello = ws.receive_json()
        assert hello["type"] == "hello" and hello["version"] == "2.0.0"
        assert "settings" in hello and "logs" in hello
        ws.send_json({"type": "chat", "text": "what time is it", "request_id": "t1"})
        done = None
        tokens = ""
        for _ in range(80):
            msg = ws.receive_json()
            if msg.get("type") == "assistant_token" and msg.get("request_id") == "t1":
                tokens += msg.get("token", "")
            if msg.get("type") == "assistant_done" and msg.get("request_id") == "t1":
                done = msg
                break
        assert done is not None
        assert "It is" in done["text"] and "Sir" in done["text"]
        assert tokens == done["text"]
        ws.send_json({"type": "ping"})
        for _ in range(20):
            m = ws.receive_json()
            if m.get("type") == "pong":
                break
            assert m.get("type") != "error"


def test_setup_status(client):
    r = client.get("/api/setup/status", headers=AUTH)
    assert r.status_code == 200
    body = r.json()
    assert "hardware" in body and "components" in body
    for key in ("ollama", "model", "voice", "stt", "audio", "camera"):
        assert key in body["components"]


def test_camera_and_voice_permissions(client):
    r = client.post("/api/camera/start", headers=AUTH).json()
    assert r["success"] is False and r.get("needs_permission") is True
    r = client.post("/api/voice/start", headers=AUTH).json()
    assert r["success"] is False and r.get("needs_permission") is True
    r = client.post("/api/system/screenshot", headers=AUTH, json={})
    assert r.status_code == 400
