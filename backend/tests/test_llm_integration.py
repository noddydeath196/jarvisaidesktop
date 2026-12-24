"""End-to-end chat test against a local Ollama-compatible stub server.

This verifies our real HTTP client streaming, tool-call loop and tool execution
without needing the Ollama binary or a multi-gigabyte model. It does NOT test
Ollama itself or the qwen3.5:4b model.
"""

import json
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from conftest import AUTH, TOKEN


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


STUB_REQUESTS = []


class StubHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/version":
            self._json({"version": "0.0.0-stub"})
        elif self.path == "/api/tags":
            self._json({"models": [{"name": "qwen3.5:4b", "size": 2600000000, "details": {"family": "qwen", "parameter_size": "4B", "quantization_level": "Q4_K_M"}}]})
        else:
            self._json({"error": "not found"}, 404)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw or b"{}")
        except Exception:
            payload = {}
        if self.path == "/api/chat":
            STUB_REQUESTS.append(payload)
            messages = payload.get("messages", [])
            has_tool_result = any(m.get("role") == "tool" for m in messages)
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson")
            self.end_headers()

            def send(obj):
                self.wfile.write((json.dumps(obj) + "\n").encode())
                self.wfile.flush()

            if not has_tool_result and payload.get("tools"):
                # First round: ask the client to execute a structured tool.
                send({"message": {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "get_current_time", "arguments": {}}}]}, "done": False})
                send({"message": {"role": "assistant", "content": ""}, "done": True, "done_reason": "stop", "eval_count": 5})
            else:
                tool_content = ""
                for m in messages:
                    if m.get("role") == "tool":
                        tool_content = str(m.get("content", ""))
                tool_ok = "success" in tool_content and "true" in tool_content.lower()
                text = "The local time was retrieved successfully, Sir." if tool_ok else "I could not read the time, Sir."
                for word in text.split(" "):
                    send({"message": {"role": "assistant", "content": word + " "}, "done": False})
                send({"message": {"role": "assistant", "content": ""}, "done": True, "done_reason": "stop", "eval_count": 20})
        elif self.path in ("/api/generate",):
            self._json({"response": "", "done": True})
        else:
            self._json({"error": "not found"}, 404)


@pytest.fixture(scope="module")
def stub_url():
    port = _free_port()
    server = ThreadingHTTPServer(("127.0.0.1", port), StubHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    time.sleep(0.2)
    yield f"http://127.0.0.1:{port}"
    server.shutdown()
    server.server_close()


def test_llm_streaming_and_tool_loop(client, stub_url):
    STUB_REQUESTS.clear()
    ctx = client.app.state.ctx
    original_url = ctx.settings.get("ai", "ollama_url")
    ctx.settings.update({"ai": {"ollama_url": stub_url, "model": "qwen3.5:4b"}})
    try:
        status = client.get("/api/ai/status", headers=AUTH).json()
        # Status may not be refreshed yet; force a refresh through the models endpoint.
        models = client.get("/api/ai/models", headers=AUTH).json()
        assert models["ollama_ok"] is True
        assert models["model_available"] is True
        assert models["models"][0]["name"] == "qwen3.5:4b"

        with client.websocket_connect(f"/ws?token={TOKEN}") as ws:
            hello = ws.receive_json()
            assert hello["type"] == "hello"
            ws.send_json({"type": "chat", "text": "Tell me something interesting about space", "request_id": "llm1"})
            tokens = ""
            done = None
            for _ in range(300):
                msg = ws.receive_json()
                if msg.get("type") == "assistant_token" and msg.get("request_id") == "llm1":
                    tokens += msg.get("token", "")
                if msg.get("type") == "assistant_done" and msg.get("request_id") == "llm1":
                    done = msg
                    break
                if msg.get("type") == "assistant_error":
                    raise AssertionError(f"unexpected AI error: {msg}")
            assert done is not None, "no assistant_done received"
            assert "retrieved successfully" in done["text"]
            assert tokens.strip() == done["text"].strip()
            assert len(STUB_REQUESTS) == 2, "expected tool round + final answer round"
            first = STUB_REQUESTS[0]
            assert first["model"] == "qwen3.5:4b"
            assert first["stream"] is True
            assert first["options"]["num_ctx"] == 4096
            assert any(t["function"]["name"] == "get_current_time" for t in first["tools"])
            second = STUB_REQUESTS[1]
            tool_msgs = [m for m in second["messages"] if m.get("role") == "tool"]
            assert tool_msgs and '"success": true' in tool_msgs[0]["content"]
            assert "time" in tool_msgs[0]["content"]
    finally:
        ctx.settings.update({"ai": {"ollama_url": original_url}})
        ctx.ollama = type(ctx.ollama)(original_url)
        client.get("/api/ai/models", headers=AUTH)


def test_llm_error_when_engine_offline(client):
    ctx = client.app.state.ctx
    original_url = ctx.settings.get("ai", "ollama_url")
    ctx.ollama = type(ctx.ollama)("http://127.0.0.1:9")  # unreachable port
    ctx.settings.update({"ai": {"ollama_url": "http://127.0.0.1:9"}})
    ctx.ollama_ok = False
    ctx.model_available = False
    try:
        with client.websocket_connect(f"/ws?token={TOKEN}") as ws:
            ws.receive_json()
            ws.send_json({"type": "chat", "text": "Write a poem about the ocean", "request_id": "off1"})
            done = None
            for _ in range(120):
                msg = ws.receive_json()
                if msg.get("type") in ("assistant_done", "assistant_error") and msg.get("request_id") == "off1":
                    done = msg
                    break
            assert done is not None
            text = done.get("text") or done.get("error") or ""
            assert "Ollama" in text or "AI engine" in text or "cannot reach" in text.lower()
    finally:
        ctx.settings.update({"ai": {"ollama_url": original_url}})
        ctx.ollama = type(ctx.ollama)(original_url)
        client.get("/api/ai/models", headers=AUTH)
