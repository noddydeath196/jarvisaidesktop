"""Ollama local AI engine client: health, models, pull, streaming chat with tools."""

from __future__ import annotations

import asyncio
import json
import shutil
import subprocess
import sys
from typing import Any, AsyncIterator

import httpx


class OllamaError(RuntimeError):
    pass


class OllamaClient:
    def __init__(self, base_url: str = "http://127.0.0.1:11434") -> None:
        self.base_url = base_url.rstrip("/")
        self._proc: subprocess.Popen[bytes] | None = None
        self._started_by_us = False

    def _flags(self) -> int:
        return 0x08000000 if sys.platform == "win32" else 0  # CREATE_NO_WINDOW

    async def healthy(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=2.0) as client:
                r = await client.get(f"{self.base_url}/api/version")
                return r.status_code == 200
        except Exception:
            return False

    async def version(self) -> str | None:
        try:
            async with httpx.AsyncClient(timeout=2.0) as client:
                r = await client.get(f"{self.base_url}/api/version")
                if r.status_code == 200:
                    return r.json().get("version")
        except Exception:
            pass
        return None

    async def ensure_running(self, auto_start: bool = True) -> bool:
        if await self.healthy():
            return True
        if not auto_start:
            return False
        exe = shutil.which("ollama")
        if not exe and sys.platform == "win32":
            candidate = r"C:\Program Files\Ollama\ollama.exe"
            import os
            if os.path.exists(candidate):
                exe = candidate
        if not exe:
            return False
        try:
            self._proc = subprocess.Popen(
                [exe, "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=self._flags() if sys.platform == "win32" else 0,
            )
            self._started_by_us = True
        except Exception:
            return False
        for _ in range(20):
            await asyncio.sleep(0.5)
            if await self.healthy():
                return True
        return False

    async def list_models(self) -> list[dict[str, Any]]:
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                r = await client.get(f"{self.base_url}/api/tags")
                r.raise_for_status()
                models = r.json().get("models") or []
            out = []
            for m in models:
                out.append({
                    "name": m.get("name") or m.get("model"),
                    "size": m.get("size"),
                    "modified_at": m.get("modified_at"),
                    "family": (m.get("details") or {}).get("family"),
                    "parameters": (m.get("details") or {}).get("parameter_size"),
                    "quantization": (m.get("details") or {}).get("quantization_level"),
                })
            return out
        except Exception as exc:
            raise OllamaError(f"Ollama is not reachable at {self.base_url}: {exc}") from exc

    async def has_model(self, model: str) -> bool:
        try:
            models = await self.list_models()
        except OllamaError:
            return False
        want = model.strip().lower()
        for m in models:
            name = str(m.get("name", "")).lower()
            if name == want or name.split(":")[0] == want.split(":")[0] and ":" not in want:
                return True
        return False

    async def pull(self, model: str) -> AsyncIterator[dict[str, Any]]:
        """Stream download progress for a model."""
        payload = {"name": model, "stream": True}
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(30.0, read=None)) as client:
                async with client.stream("POST", f"{self.base_url}/api/pull", json=payload) as r:
                    r.raise_for_status()
                    async for line in r.aiter_lines():
                        if not line.strip():
                            continue
                        try:
                            obj = json.loads(line)
                        except json.JSONDecodeError:
                            continue
                        yield {
                            "status": obj.get("status", ""),
                            "total": obj.get("total"),
                            "completed": obj.get("completed"),
                            "digest": obj.get("digest"),
                            "error": obj.get("error"),
                        }
                        if obj.get("error"):
                            return
        except Exception as exc:
            yield {"status": "error", "error": str(exc)}

    async def preload(self, model: str, keep_alive: str = "10m") -> bool:
        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                r = await client.post(f"{self.base_url}/api/generate",
                                      json={"model": model, "keep_alive": keep_alive})
                return r.status_code == 200
        except Exception:
            return False

    async def unload(self, model: str) -> None:
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                await client.post(f"{self.base_url}/api/generate", json={"model": model, "keep_alive": 0})
        except Exception:
            pass

    async def chat_stream(
        self,
        model: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        options: dict[str, Any] | None = None,
        keep_alive: str = "10m",
        think: bool = False,
    ) -> AsyncIterator[dict[str, Any]]:
        """Yield events: token, tool_calls, done. Thinking content is dropped."""
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "stream": True,
            "options": options or {},
            "keep_alive": keep_alive,
            "think": bool(think),
        }
        if tools:
            payload["tools"] = tools
        tool_calls: list[dict[str, Any]] = []
        try:
            timeout = httpx.Timeout(connect=5.0, read=300.0, write=30.0, pool=5.0)
            async with httpx.AsyncClient(timeout=timeout) as client:
                async with client.stream("POST", f"{self.base_url}/api/chat", json=payload) as r:
                    if r.status_code >= 400:
                        body = (await r.aread()).decode("utf-8", "replace")[:500]
                        raise OllamaError(f"Ollama returned HTTP {r.status_code}: {body}")
                    async for line in r.aiter_lines():
                        if not line.strip():
                            continue
                        try:
                            obj = json.loads(line)
                        except json.JSONDecodeError:
                            continue
                        if obj.get("error"):
                            raise OllamaError(str(obj["error"]))
                        msg = obj.get("message") or {}
                        content = msg.get("content") or ""
                        if content:
                            yield {"type": "token", "content": content}
                        for call in msg.get("tool_calls") or []:
                            fn = call.get("function") or {}
                            args = fn.get("arguments")
                            if isinstance(args, str):
                                try:
                                    args = json.loads(args)
                                except json.JSONDecodeError:
                                    args = {}
                            tool_calls.append({"name": fn.get("name"), "arguments": args or {}})
                        if obj.get("done"):
                            if tool_calls:
                                yield {"type": "tool_calls", "tool_calls": tool_calls}
                            yield {"type": "done", "done_reason": obj.get("done_reason"),
                                   "eval_count": obj.get("eval_count"),
                                   "prompt_eval_count": obj.get("prompt_eval_count")}
        except OllamaError:
            raise
        except httpx.ConnectError as exc:
            raise OllamaError(f"Cannot connect to Ollama at {self.base_url}.") from exc
        except httpx.ReadTimeout as exc:
            raise OllamaError("The AI model took too long to respond.") from exc
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            raise OllamaError(f"Ollama request failed: {exc}") from exc
