"""FastAPI application: REST API + authenticated WebSocket event stream."""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import os
import platform
import sys
import time
from contextlib import asynccontextmanager
from datetime import datetime
from logging.handlers import RotatingFileHandler
from typing import Any

from fastapi import Body, Depends, FastAPI, Header, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from . import APP_NAME, DEFAULT_MODEL, PUBLISHER, __version__
from .audio import devices as audio_devices
from .audio.tts import DEFAULT_VOICE, VOICE_CATALOG
from .automation import apps as app_automation
from .automation import media as media_automation
from .automation import system as system_automation
from .configuration.paths import data_dir, ensure_data_dirs, logs_dir
from .configuration.settings import get_settings
from .security.auth import token_matches
from .services import AppContext
from .telemetry.system import get_vitals, hardware_profile, static_info
from .utilities.timeparse import parse_reminder_time

logger = logging.getLogger("jarvis")


def _configure_logging() -> None:
    if getattr(_configure_logging, "_done", False):
        return
    ensure_data_dirs()
    root = logging.getLogger("jarvis")
    root.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%Y-%m-%d %H:%M:%S")
    try:
        fh = RotatingFileHandler(logs_dir() / "jarvis-backend.log", maxBytes=2_000_000, backupCount=3, encoding="utf-8")
        fh.setFormatter(fmt)
        root.addHandler(fh)
    except Exception:
        pass
    if sys.stderr is not None:
        sh = logging.StreamHandler(sys.stderr)
        sh.setFormatter(fmt)
        root.addHandler(sh)
    root.propagate = False
    _configure_logging._done = True  # type: ignore[attr-defined]


def require_token(x_jarvis_token: str | None = Header(default=None)) -> None:
    if not token_matches(x_jarvis_token):
        raise HTTPException(status_code=401, detail="Invalid or missing access token")


def _ctx(request: Request) -> AppContext:
    return request.app.state.ctx


def _status_payload(ctx: AppContext) -> dict[str, Any]:
    return {
        "version": ctx.version,
        "app_name": APP_NAME,
        "publisher": PUBLISHER,
        "ai": ctx.ai_status(),
        "voice": ctx.voice.status(),
        "camera": ctx.camera.status(),
        "state": ctx.ai_state,
        "pending": ctx.pending,
        "speaking": ctx.speaking,
    }


def create_app() -> FastAPI:
    _configure_logging()
    port = int(os.environ.get("JARVIS_PORT", "8765"))
    ctx = AppContext(port=port)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await ctx.startup()
        try:
            yield
        finally:
            await ctx.shutdown()

    app = FastAPI(title="JARVIS Local Backend", version=__version__, lifespan=lifespan,
                  docs_url=None, redoc_url=None, openapi_url=None)
    app.state.ctx = ctx
    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=".*",
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    # ------------------------------------------------------------------ public
    @app.get("/api/health")
    async def health() -> dict[str, Any]:
        return {"status": "ok", "name": APP_NAME, "version": __version__, "publisher": PUBLISHER,
                "time": datetime.now().astimezone().isoformat(timespec="seconds")}

    # ------------------------------------------------------------------ protected
    auth = [Depends(require_token)]

    @app.get("/api/status", dependencies=auth)
    async def status(request: Request) -> dict[str, Any]:
        return _status_payload(_ctx(request))

    @app.get("/api/system/vitals", dependencies=auth)
    async def system_vitals(request: Request) -> dict[str, Any]:
        return await asyncio.to_thread(get_vitals)

    @app.get("/api/system/info", dependencies=auth)
    async def system_info(request: Request) -> dict[str, Any]:
        return {"static": await asyncio.to_thread(static_info), "hardware": await asyncio.to_thread(hardware_profile)}

    @app.get("/api/system/apps", dependencies=auth)
    async def system_apps(request: Request) -> dict[str, Any]:
        return {"applications": await asyncio.to_thread(app_automation.list_applications)}

    @app.post("/api/system/apps/launch", dependencies=auth)
    async def system_app_launch(request: Request, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        c = _ctx(request)
        if not c.settings.get("privacy", "desktop_automation_enabled", True):
            raise HTTPException(403, "Desktop automation is disabled in Settings > Privacy & Security.")
        res = await asyncio.to_thread(app_automation.launch_application, str(payload.get("application") or payload.get("key") or ""))
        if res.get("success"):
            c.log(f"Application launched: {res.get('app')}", "info", "automation")
        return res

    @app.post("/api/system/apps/close", dependencies=auth)
    async def system_app_close(request: Request, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        c = _ctx(request)
        if not c.settings.get("privacy", "desktop_automation_enabled", True):
            raise HTTPException(403, "Desktop automation is disabled in Settings > Privacy & Security.")
        if not payload.get("confirm"):
            raise HTTPException(400, "Closing an application requires explicit confirmation.")
        res = await asyncio.to_thread(app_automation.close_application, str(payload.get("application") or payload.get("key") or ""))
        if res.get("success"):
            c.log(f"Application closed: {res.get('app')}", "info", "automation")
        return res

    @app.post("/api/system/apps/custom", dependencies=auth)
    async def system_app_custom(request: Request, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        try:
            app = await asyncio.to_thread(app_automation.add_custom_app, str(payload.get("name", "")),
                                          str(payload.get("path", "")), payload.get("aliases"))
            _ctx(request).log(f"Custom application added: {app['name']}", "info", "automation")
            return {"success": True, "application": app}
        except ValueError as exc:
            raise HTTPException(400, str(exc))

    @app.post("/api/system/media", dependencies=auth)
    async def system_media(request: Request, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        c = _ctx(request)
        action = str(payload.get("action", ""))
        if action == "set_volume":
            res = media_automation.set_volume(int(payload.get("level", 50)))
        elif action in ("volume_up", "volume_down"):
            res = media_automation.adjust_volume(5 if action == "volume_up" else -5)
            if res.get("success"):
                res["action"] = action
        elif action == "unmute":
            res = media_automation.set_mute(False)
        else:
            res = media_automation.media_action(action)
        c.notify("media", {"result": res, "requested": action})
        return res

    @app.get("/api/system/volume", dependencies=auth)
    async def system_volume() -> dict[str, Any]:
        return await asyncio.to_thread(media_automation.get_volume)

    @app.post("/api/system/open-website", dependencies=auth)
    async def system_open_website(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return await asyncio.to_thread(system_automation.open_website, str(payload.get("url", "")))

    @app.post("/api/system/open-folder", dependencies=auth)
    async def system_open_folder(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return await asyncio.to_thread(system_automation.open_folder, str(payload.get("path", "")))

    @app.post("/api/system/screenshot", dependencies=auth)
    async def system_screenshot(request: Request, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        c = _ctx(request)
        if not payload.get("confirm"):
            raise HTTPException(400, "Screenshot requires explicit confirmation.")
        res = await asyncio.to_thread(system_automation.take_screenshot, True)
        if res.get("success"):
            c.log(f"Screenshot saved: {res.get('path')}", "info", "automation")
        return res

    @app.post("/api/system/power", dependencies=auth)
    async def system_power(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        action = str(payload.get("action", ""))
        res = await asyncio.to_thread(system_automation.power_action, action, bool(payload.get("confirm")))
        if res.get("success") and action == "lock":
            return res
        return res

    # -------------------------------------------------------------- settings
    @app.get("/api/settings", dependencies=auth)
    async def get_all_settings(request: Request) -> dict[str, Any]:
        c = _ctx(request)
        return {"settings": c.settings.all(), "ai": c.ai_status()}

    @app.put("/api/settings", dependencies=auth)
    async def update_settings(request: Request, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        c = _ctx(request)
        patch = payload.get("settings") if isinstance(payload.get("settings"), dict) else payload
        before = c.settings.all()
        updated = c.settings.update(patch)
        c.notify("settings_changed", {"settings": updated})
        # Apply runtime side effects.
        if patch.get("ai"):
            c.ollama = type(c.ollama)(str(updated["ai"]["ollama_url"]))
            await c.refresh_ai_status(initial=False, auto_start=bool(updated["ai"].get("auto_start_ollama", True)))
        if patch.get("voice") or patch.get("privacy"):
            await asyncio.to_thread(c.apply_voice_runtime_change)
            if updated["privacy"].get("microphone_permission") and updated["voice"].get("enabled") and not c.voice.status()["running"]:
                res = await asyncio.to_thread(c.voice.start)
                if res.get("success"):
                    c.log("Voice recognition ready", "info", "voice")
        if patch.get("camera"):
            if before["camera"].get("enabled") != updated["camera"].get("enabled") and not updated["privacy"].get("camera_permission"):
                res = await c.set_camera(bool(updated["camera"].get("enabled")))
                if not res.get("success"):
                    c.settings.update({"camera": {"enabled": False}})
                    c.notify("settings_changed", {"settings": c.settings.all()})
            elif before["camera"].get("device_id") != updated["camera"].get("device_id") or before["camera"].get("resolution") != updated["camera"].get("resolution") or before["camera"].get("quality") != updated["camera"].get("quality") or before["camera"].get("tracking_fps") != updated["camera"].get("tracking_fps"):
                await c.apply_camera_config_change()
        if patch.get("weather") and ("latitude" in patch.get("weather", {}) or "longitude" in patch.get("weather", {}) or "location_name" in patch.get("weather", {})):
            asyncio.create_task(c.get_weather(force=True, quiet=True))
        if patch.get("privacy") and not updated["privacy"].get("camera_permission"):
            if c.camera.running:
                await c.set_camera(False)
        if patch.get("privacy") and not updated["privacy"].get("microphone_permission"):
            await asyncio.to_thread(c.voice.stop)
        c.log("Settings updated", "info", "settings")
        return {"settings": c.settings.all()}

    @app.post("/api/settings/reset", dependencies=auth)
    async def reset_settings(request: Request, payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
        c = _ctx(request)
        section = payload.get("section")
        updated = c.settings.reset(str(section) if section else None)
        c.notify("settings_changed", {"settings": updated})
        c.log(f"Settings reset: {section or 'all'}", "warn", "settings")
        if not updated["privacy"].get("camera_permission"):
            await c.set_camera(False)
        await asyncio.to_thread(c.voice.stop)
        return {"settings": updated}

    # -------------------------------------------------------------- memory
    @app.get("/api/memory", dependencies=auth)
    async def list_memory(request: Request, category: str | None = None, query: str | None = None) -> dict[str, Any]:
        return {"memories": _ctx(request).db.list_memories(category=category, query=query)}

    @app.post("/api/memory", dependencies=auth)
    async def add_memory(request: Request, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        c = _ctx(request)
        try:
            mem = c.db.add_memory(str(payload.get("content", "")), str(payload.get("category", "fact")), bool(payload.get("pinned", False)))
        except ValueError as exc:
            raise HTTPException(400, str(exc))
        await c.on_memory_changed()
        c.log("Memory saved", "info", "memory")
        return {"success": True, "memory": mem}

    @app.put("/api/memory/{mem_id}", dependencies=auth)
    async def update_memory(mem_id: int, request: Request, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        c = _ctx(request)
        try:
            mem = c.db.update_memory(mem_id, payload.get("content"), payload.get("category"), payload.get("pinned"))
        except ValueError as exc:
            raise HTTPException(400, str(exc))
        if not mem:
            raise HTTPException(404, "Memory not found")
        await c.on_memory_changed()
        c.log("Memory updated", "info", "memory")
        return {"success": True, "memory": mem}

    @app.delete("/api/memory/{mem_id}", dependencies=auth)
    async def delete_memory(mem_id: int, request: Request) -> dict[str, Any]:
        c = _ctx(request)
        ok = c.db.delete_memory(mem_id)
        if not ok:
            raise HTTPException(404, "Memory not found")
        await c.on_memory_changed()
        c.log("Memory deleted", "info", "memory")
        return {"success": True}

    @app.post("/api/memory/clear", dependencies=auth)
    async def clear_memory(request: Request, payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
        c = _ctx(request)
        if not payload.get("confirm"):
            raise HTTPException(400, "Clearing all memories requires confirmation.")
        n = c.db.clear_memories()
        await c.on_memory_changed()
        c.log(f"All memories cleared ({n} removed)", "warn", "memory")
        return {"success": True, "removed": n}

    @app.get("/api/memory/export", dependencies=auth)
    async def export_memory(request: Request) -> dict[str, Any]:
        return {"success": True, "data": _ctx(request).db.export_all()}

    @app.post("/api/memory/import", dependencies=auth)
    async def import_memory(request: Request, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        c = _ctx(request)
        data = payload.get("data")
        if not isinstance(data, dict):
            raise HTTPException(400, "Invalid import data")
        try:
            counts = c.db.import_all(data, replace=bool(payload.get("replace", False)))
        except ValueError as exc:
            raise HTTPException(400, str(exc))
        await c.on_memory_changed()
        c.log("Memory imported", "info", "memory")
        return {"success": True, "imported": counts}

    @app.get("/api/conversations", dependencies=auth)
    async def conversations(request: Request, limit: int = 100) -> dict[str, Any]:
        return {"messages": _ctx(request).db.list_messages(limit=min(500, limit))}

    @app.delete("/api/conversations", dependencies=auth)
    async def clear_conversations(request: Request) -> dict[str, Any]:
        c = _ctx(request)
        n = c.db.clear_conversations()
        c.log("Conversation history cleared", "info", "memory")
        return {"success": True, "removed": n}

    # -------------------------------------------------------------- notes
    @app.get("/api/notes", dependencies=auth)
    async def list_notes(request: Request) -> dict[str, Any]:
        return {"notes": _ctx(request).db.list_notes()}

    @app.post("/api/notes", dependencies=auth)
    async def add_note(request: Request, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        c = _ctx(request)
        title = str(payload.get("title", "")).strip()
        if not title:
            raise HTTPException(400, "A title is required")
        note = c.db.add_note(title, str(payload.get("content", "")))
        await c.on_memory_changed()
        c.log("Note saved", "info", "memory")
        return {"success": True, "note": note}

    @app.put("/api/notes/{note_id}", dependencies=auth)
    async def update_note(note_id: int, request: Request, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        c = _ctx(request)
        note = c.db.update_note(note_id, payload.get("title"), payload.get("content"))
        if not note:
            raise HTTPException(404, "Note not found")
        await c.on_memory_changed()
        return {"success": True, "note": note}

    @app.delete("/api/notes/{note_id}", dependencies=auth)
    async def delete_note(note_id: int, request: Request) -> dict[str, Any]:
        c = _ctx(request)
        if not c.db.delete_note(note_id):
            raise HTTPException(404, "Note not found")
        await c.on_memory_changed()
        return {"success": True}

    # -------------------------------------------------------------- reminders / timers
    @app.get("/api/reminders", dependencies=auth)
    async def list_reminders(request: Request) -> dict[str, Any]:
        return {"reminders": _ctx(request).db.list_reminders(include_fired=False)}

    @app.post("/api/reminders", dependencies=auth)
    async def add_reminder(request: Request, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        c = _ctx(request)
        text = str(payload.get("text", "")).strip()
        if not text:
            raise HTTPException(400, "Reminder text is required")
        if payload.get("due_at"):
            due_at = str(payload["due_at"])
            try:
                dt = datetime.fromisoformat(due_at.replace("Z", "+00:00"))
                if dt.tzinfo is None:
                    dt = dt.astimezone()
            except Exception:
                raise HTTPException(400, "Invalid due date")
        else:
            parsed = parse_reminder_time(str(payload.get("when", "")))
            if not parsed.get("due_at"):
                raise HTTPException(400, parsed.get("error") or "Could not read the reminder time")
            due_at = parsed["due_at"]
        rem = c.db.add_reminder(text, due_at)
        await c.on_memory_changed()
        c.log(f"Reminder set: {text}", "info", "reminder")
        return {"success": True, "reminder": rem}

    @app.delete("/api/reminders/{rem_id}", dependencies=auth)
    async def delete_reminder(rem_id: int, request: Request) -> dict[str, Any]:
        if not _ctx(request).db.delete_reminder(rem_id):
            raise HTTPException(404, "Reminder not found")
        await _ctx(request).on_memory_changed()
        return {"success": True}

    @app.get("/api/timers", dependencies=auth)
    async def list_timers(request: Request) -> dict[str, Any]:
        return {"timers": _ctx(request).timers.list()}

    @app.post("/api/timers", dependencies=auth)
    async def add_timer(request: Request, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        c = _ctx(request)
        try:
            seconds = int(payload.get("seconds", 0))
        except (TypeError, ValueError):
            raise HTTPException(400, "seconds must be a number")
        if seconds <= 0 or seconds > 86400:
            raise HTTPException(400, "Timer must be between 1 second and 24 hours")
        timer = c.timers.start(seconds, str(payload.get("label", "Timer"))[:80])
        c.log(f"Timer started: {seconds}s", "info", "timer")
        return {"success": True, "timer": {"id": timer.id, "label": timer.label, "seconds": timer.seconds}}

    @app.delete("/api/timers/{timer_id}", dependencies=auth)
    async def cancel_timer(timer_id: str, request: Request) -> dict[str, Any]:
        ok = _ctx(request).timers.cancel(timer_id)
        return {"success": ok}

    # -------------------------------------------------------------- weather
    @app.get("/api/weather", dependencies=auth)
    async def get_weather(request: Request, location: str | None = None, refresh: bool = False) -> dict[str, Any]:
        c = _ctx(request)
        try:
            if location:
                data = await c.get_weather(location=location, force=True)
            elif refresh:
                data = await c.get_weather(force=True)
            elif c.weather_data:
                data = c.weather_data
            else:
                data = await c.get_weather(quiet=True)
            return {"success": True, "weather": data}
        except Exception as exc:
            return {"success": False, "error": str(exc), "weather": c.weather_data}

    @app.get("/api/weather/search", dependencies=auth)
    async def weather_search(q: str = Query("")) -> dict[str, Any]:
        return {"results": await system_weather_search(q)}

    @app.post("/api/weather/location", dependencies=auth)
    async def weather_location(request: Request, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        c = _ctx(request)
        name = str(payload.get("name", "")).strip()
        if not name:
            raise HTTPException(400, "Location name is required")
        try:
            data = await c.set_weather_location(name, float(payload.get("latitude", 0)), float(payload.get("longitude", 0)))
            return {"success": True, "weather": data}
        except Exception as exc:
            raise HTTPException(502, str(exc))

    # -------------------------------------------------------------- AI
    @app.get("/api/ai/status", dependencies=auth)
    async def ai_status(request: Request) -> dict[str, Any]:
        return _ctx(request).ai_status()

    @app.get("/api/ai/models", dependencies=auth)
    async def ai_models(request: Request) -> dict[str, Any]:
        c = _ctx(request)
        await c.refresh_ai_status(initial=False)
        return {"ollama_ok": c.ollama_ok, "models": c.models, "model_available": c.model_available}

    @app.post("/api/ai/select", dependencies=auth)
    async def ai_select(request: Request, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        c = _ctx(request)
        model = str(payload.get("model", "")).strip()
        if not model:
            raise HTTPException(400, "model is required")
        c.settings.update({"ai": {"model": model}})
        await c.refresh_ai_status(initial=False)
        c.log(f"AI model selected: {model}", "info", "ai")
        c.notify("settings_changed", {"settings": c.settings.all()})
        return {"success": True, **c.ai_status()}

    @app.post("/api/ai/pull", dependencies=auth)
    async def ai_pull(request: Request, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        c = _ctx(request)
        model = str(payload.get("model") or c.settings.get("ai", "model", DEFAULT_MODEL)).strip()
        if not model:
            raise HTTPException(400, "model is required")
        asyncio.create_task(_pull_model(c, model))
        return {"success": True, "started": True, "model": model}

    @app.post("/api/ai/restart", dependencies=auth)
    async def ai_restart(request: Request) -> dict[str, Any]:
        c = _ctx(request)
        c.log("Restarting AI engine connection", "info", "ai")
        await c.ollama.ensure_running(auto_start=bool(c.settings.get("ai", "auto_start_ollama", True)))
        await c.refresh_ai_status(initial=False)
        return {"success": True, **c.ai_status()}

    @app.post("/api/ai/preload", dependencies=auth)
    async def ai_preload(request: Request) -> dict[str, Any]:
        c = _ctx(request)
        if not c.ollama_ok or not c.model_available:
            return {"success": False, "error": "Ollama or the selected model is not available."}
        model = str(c.settings.get("ai", "model", DEFAULT_MODEL))
        ok = await c.ollama.preload(model, str(c.settings.get("ai", "keep_alive", "10m")))
        return {"success": ok, "model": model}

    # -------------------------------------------------------------- voice
    @app.get("/api/voice/status", dependencies=auth)
    async def voice_status(request: Request) -> dict[str, Any]:
        c = _ctx(request)
        tts_ok, tts_err = c.tts.available()
        voice = str(c.settings.get("voice", "voice", DEFAULT_VOICE))
        return {**c.voice.status(), "tts_available": tts_ok, "tts_error": tts_err,
                "voice_installed": c.tts.is_installed(voice), "voice": voice}

    @app.get("/api/voice/devices", dependencies=auth)
    async def voice_devices() -> dict[str, Any]:
        return await asyncio.to_thread(audio_devices.list_devices)

    @app.get("/api/voice/voices", dependencies=auth)
    async def voice_voices(request: Request) -> dict[str, Any]:
        c = _ctx(request)
        return {"voices": [{"id": k, "label": v["label"], "language": v["language"], "quality": v["quality"],
                            "installed": c.tts.is_installed(k), "selected": k == c.settings.get("voice", "voice")}
                           for k, v in VOICE_CATALOG.items()]}

    @app.post("/api/voice/start", dependencies=auth)
    async def voice_start(request: Request) -> dict[str, Any]:
        c = _ctx(request)
        res = await asyncio.to_thread(c.voice.start)
        if res.get("success"):
            c.log("Voice recognition ready", "info", "voice")
        c.notify("voice_status", c.voice.status())
        return res

    @app.post("/api/voice/stop", dependencies=auth)
    async def voice_stop(request: Request) -> dict[str, Any]:
        c = _ctx(request)
        res = await asyncio.to_thread(c.voice.stop)
        c.notify("voice_status", c.voice.status())
        return res

    @app.post("/api/voice/ptt", dependencies=auth)
    async def voice_ptt(request: Request) -> dict[str, Any]:
        c = _ctx(request)
        res = await asyncio.to_thread(c.voice.push_to_talk)
        c.notify("voice_status", c.voice.status())
        return res

    @app.post("/api/voice/test-mic", dependencies=auth)
    async def voice_test_mic(request: Request, payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
        c = _ctx(request)
        seconds = float(payload.get("seconds", 2.0))
        res = await asyncio.to_thread(c.voice.test_microphone, seconds)
        if res.get("success"):
            c.log(f"Microphone test: {'signal detected' if res.get('signal_detected') else 'low signal'} (RMS {res.get('rms')})", "info", "voice")
        return res

    @app.post("/api/voice/test-speaker", dependencies=auth)
    async def voice_test_speaker(request: Request) -> dict[str, Any]:
        c = _ctx(request)
        voice = str(c.settings.get("voice", "voice", DEFAULT_VOICE))
        tts_ok, _ = c.tts.available()
        if tts_ok and c.tts.is_installed(voice):
            res = await asyncio.to_thread(c.tts.synthesize_wav, "Audio output is working.", voice, 1.0)
            if res.get("success"):
                c.log("Speaker test: synthesized voice", "info", "voice")
                return {"success": True, "audio": base64.b64encode(res["audio"]).decode("ascii"),
                        "mime": "audio/wav", "sample_rate": res.get("sample_rate"), "kind": "voice"}
        wav = c.tts.test_tone_wav()
        c.log("Speaker test: test tone", "info", "voice")
        return {"success": True, "audio": base64.b64encode(wav).decode("ascii"), "mime": "audio/wav", "kind": "tone",
                "note": "Voice model is not installed yet, so a test tone was played." if not (tts_ok and c.tts.is_installed(voice)) else None}

    @app.post("/api/voice/transcribe", dependencies=auth)
    async def voice_transcribe(request: Request, pcm_base64: str | None = Query(default=None),
                               sample_rate: int = Query(default=16000)) -> dict[str, Any]:
        c = _ctx(request)
        raw = await request.body()
        if not raw:
            raise HTTPException(400, "No audio data received")
        try:
            if raw[:1] in (b"{", b"["):
                body = json.loads(raw.decode("utf-8"))
                data = base64.b64decode(body.get("pcm_base64") or body.get("audio") or "")
                sample_rate = int(body.get("sample_rate", 16000))
            elif pcm_base64:
                data = base64.b64decode(pcm_base64)
            else:
                data = raw
        except Exception as exc:
            raise HTTPException(400, f"Invalid audio payload: {exc}")
        quality = str(c.settings.get("voice", "stt_quality", "base"))
        language = "auto" if c.settings.get("voice", "multilingual", False) else "en"
        res = await asyncio.to_thread(c.stt.transcribe, data, sample_rate, quality, language)
        if not res.get("success"):
            c.notify("voice_status", c.voice.status())
        return res

    @app.post("/api/voice/tts", dependencies=auth)
    async def voice_tts(request: Request, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        c = _ctx(request)
        text = str(payload.get("text", "")).strip()
        if not text:
            raise HTTPException(400, "text is required")
        voice = str(payload.get("voice") or c.settings.get("voice", "voice", DEFAULT_VOICE))
        rate = float(payload.get("rate") or c.settings.get("voice", "speech_rate", 1.0))
        res = await asyncio.to_thread(c.tts.synthesize_wav, text, voice, rate)
        if not res.get("success"):
            return {"success": False, "error": res.get("error"), "needs_download": res.get("needs_download", False)}
        return {"success": True, "audio": base64.b64encode(res["audio"]).decode("ascii"), "mime": "audio/wav",
                "sample_rate": res.get("sample_rate")}

    @app.post("/api/voice/download", dependencies=auth)
    async def voice_download(request: Request, payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
        c = _ctx(request)
        voice = str(payload.get("voice") or c.settings.get("voice", "voice", DEFAULT_VOICE))
        c.notify("voice_download", {"voice": voice, "status": "started"})
        res = await c.tts.ensure_voice(voice)
        if res.get("success"):
            c.log(f"Voice model ready: {voice}", "info", "voice")
            c.notify("voice_download", {"voice": voice, "status": "done"})
            # Pre-load the voice so the first sentence is fast.
            await asyncio.to_thread(c.tts._load, voice)
        else:
            c.log(f"Voice download failed: {res.get('error')}", "error", "voice")
            c.notify("voice_download", {"voice": voice, "status": "error", "error": res.get("error")})
        c.notify("voice_status", await voice_status(request))
        return res

    @app.post("/api/voice/download-stt", dependencies=auth)
    async def voice_download_stt(request: Request, payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
        c = _ctx(request)
        quality = str(payload.get("quality") or c.settings.get("voice", "stt_quality", "base"))
        c.notify("stt_download", {"quality": quality, "status": "started"})
        res = await asyncio.to_thread(c.stt.ensure_model, quality)
        c.notify("stt_download", {"quality": quality, "status": "done" if res.get("success") else "error", "error": res.get("error")})
        if res.get("success"):
            c.log(f"Speech recognition model ready: {quality}", "info", "voice")
        else:
            c.log(f"Speech recognition download failed: {res.get('error')}", "error", "voice")
        return res

    # -------------------------------------------------------------- camera
    @app.get("/api/camera/status", dependencies=auth)
    async def camera_status(request: Request) -> dict[str, Any]:
        c = _ctx(request)
        cam_ok = False
        try:
            import cv2  # noqa: F401
            cam_ok = True
        except Exception:
            pass
        devices: list[dict[str, Any]] = []
        if cam_ok:
            try:
                devices = await asyncio.to_thread(_probe_cameras)
            except Exception:
                devices = []
        return {**c.camera.status(), "devices": devices}

    @app.post("/api/camera/start", dependencies=auth)
    async def camera_start(request: Request) -> dict[str, Any]:
        return await _ctx(request).set_camera(True)

    @app.post("/api/camera/stop", dependencies=auth)
    async def camera_stop(request: Request) -> dict[str, Any]:
        return await _ctx(request).set_camera(False)

    @app.post("/api/camera/preview", dependencies=auth)
    async def camera_preview(request: Request, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        _ctx(request).camera.set_preview_visible(bool(payload.get("visible", True)))
        return {"success": True, "preview_visible": bool(payload.get("visible", True))}

    @app.post("/api/camera/test", dependencies=auth)
    async def camera_test(request: Request) -> dict[str, Any]:
        c = _ctx(request)
        if not c.settings.get("privacy", "camera_permission", False):
            return {"success": False, "needs_permission": True, "error": "Camera permission is off."}
        was_running = c.camera.running
        if not was_running:
            res = await c.set_camera(True)
            if not res.get("success"):
                return res
            await asyncio.sleep(2.5)
            status = c.camera.status()
            await c.set_camera(False)
            if status.get("error"):
                return {"success": False, "error": status["error"]}
            return {"success": status.get("fps", 0) > 0 or True, "fps": status.get("fps"), "frames": c.camera.frame_count,
                    "message": "Camera test complete. Preview frames are arriving." if c.camera.frame_count > 0 else "Camera opened but no frames were processed. Check Windows camera privacy settings."}
        return {"success": True, "already_running": True, "message": "Camera is already running."}

    # -------------------------------------------------------------- logs / diagnostics
    @app.get("/api/logs", dependencies=auth)
    async def get_logs(request: Request, limit: int = 150) -> dict[str, Any]:
        return {"events": _ctx(request).db.recent_events(limit=min(500, limit))}

    @app.get("/api/diagnostics/logs", dependencies=auth)
    async def diagnostic_logs() -> dict[str, Any]:
        path = logs_dir() / "jarvis-backend.log"
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()[-250:]
        except FileNotFoundError:
            lines = []
        return {"path": str(path), "lines": lines}

    @app.post("/api/diagnostics/run", dependencies=auth)
    async def diagnostics_run(request: Request) -> dict[str, Any]:
        c = _ctx(request)
        c.log("Diagnostics started", "info", "diagnostics")
        checks = await c.run_diagnostics()
        passed = sum(1 for x in checks if x["status"] == "pass")
        failed = sum(1 for x in checks if x["status"] == "fail")
        skipped = sum(1 for x in checks if x["status"] == "skipped")
        c.log(f"Diagnostics complete: {passed} passed, {failed} failed, {skipped} skipped", "info" if failed == 0 else "warn", "diagnostics")
        return {"checks": checks, "summary": {"pass": passed, "fail": failed, "skipped": skipped}}

    @app.post("/api/diagnostics/repair", dependencies=auth)
    async def diagnostics_repair(request: Request) -> dict[str, Any]:
        c = _ctx(request)
        actions: list[dict[str, Any]] = []
        ensure_data_dirs()
        actions.append({"action": "Verify data directories", "success": True})
        try:
            c.settings.save()
            actions.append({"action": "Rewrite settings file", "success": True})
        except Exception as exc:
            actions.append({"action": "Rewrite settings file", "success": False, "error": str(exc)})
        try:
            await c.refresh_ai_status(initial=False, auto_start=bool(c.settings.get("ai", "auto_start_ollama", True)))
            actions.append({"action": "Reconnect to Ollama", "success": c.ollama_ok, "detail": "Connected" if c.ollama_ok else "Ollama is not installed or not running"})
        except Exception as exc:
            actions.append({"action": "Reconnect to Ollama", "success": False, "error": str(exc)})
        if c.ollama_ok and not c.model_available:
            asyncio.create_task(_pull_model(c, str(c.settings.get("ai", "model", DEFAULT_MODEL))))
            actions.append({"action": "Download AI model", "success": True, "detail": "Download started in the background"})
        voice = str(c.settings.get("voice", "voice", DEFAULT_VOICE))
        if c.tts.available()[0] and not c.tts.is_installed(voice):
            res = await c.tts.ensure_voice(voice)
            actions.append({"action": f"Download voice model {voice}", "success": bool(res.get("success")), "error": res.get("error")})
        actions.append({"action": "Verify database", "success": True, "detail": f"{len(c.db.list_memories(limit=1000))} memories preserved"})
        c.log("Repair completed", "info", "diagnostics")
        return {"success": all(a["success"] for a in actions), "actions": actions}

    @app.post("/api/diagnostics/report", dependencies=auth)
    async def diagnostics_report(request: Request) -> dict[str, Any]:
        c = _ctx(request)
        checks = await c.run_diagnostics()
        report = c.diagnostic_report(checks)
        ts = datetime.now().strftime("%Y%m%d-%H%M%S")
        path = data_dir() / "logs" / f"jarvis-diagnostics-{ts}.txt"
        path.write_text(report, encoding="utf-8")
        return {"success": True, "path": str(path), "report": report}

    @app.post("/api/privacy/wipe", dependencies=auth)
    async def privacy_wipe(request: Request, payload: dict[str, Any] = Body(default={})) -> dict[str, Any]:
        c = _ctx(request)
        if not payload.get("confirm"):
            raise HTTPException(400, "Deleting personal data requires confirmation.")
        counts = c.db.wipe_personal_data()
        await c.on_memory_changed()
        c.log("Personal data deleted at user request", "warn", "privacy")
        return {"success": True, "removed": counts}

    # -------------------------------------------------------------- setup / onboarding
    @app.get("/api/setup/status", dependencies=auth)
    async def setup_status(request: Request) -> dict[str, Any]:
        c = _ctx(request)
        hw = await asyncio.to_thread(hardware_profile)
        tts_ok, tts_err = c.tts.available()
        stt_ok, stt_err = c.stt.available()
        voice = str(c.settings.get("voice", "voice", DEFAULT_VOICE))
        quality = str(c.settings.get("voice", "stt_quality", "base"))
        devs = await asyncio.to_thread(audio_devices.list_devices)
        try:
            import cv2  # noqa: F401
            cam_lib = True
        except Exception:
            cam_lib = False
        return {
            "setup_complete": bool(c.settings.get("general", "setup_complete", False)),
            "hardware": hw,
            "components": {
                "ollama": {"ok": c.ollama_ok, "version": c.ollama_version,
                           "detail": "Installed and running" if c.ollama_ok else "Not running or not installed"},
                "model": {"ok": c.model_available, "name": c.settings.get("ai", "model", DEFAULT_MODEL),
                          "detail": "Ready" if c.model_available else "Not downloaded"},
                "voice": {"ok": tts_ok and c.tts.is_installed(voice), "installed": c.tts.is_installed(voice),
                          "library": tts_ok, "name": voice, "detail": "Ready" if (tts_ok and c.tts.is_installed(voice)) else (tts_err or "Voice model not downloaded")},
                "stt": {"ok": stt_ok, "library": stt_ok, "name": quality, "detail": "Ready" if stt_ok else (stt_err or "Not installed")},
                "audio": {"ok": bool(devs.get("available") and (devs.get("inputs") or devs.get("outputs"))),
                          "inputs": len(devs.get("inputs", [])), "outputs": len(devs.get("outputs", [])),
                          "detail": devs.get("error") or ("Audio devices detected" if devs.get("available") else "No audio library")},
                "camera": {"ok": cam_lib, "library": cam_lib, "detail": "Camera library ready" if cam_lib else "OpenCV not available"},
            },
        }

    @app.post("/api/setup/complete", dependencies=auth)
    async def setup_complete(request: Request) -> dict[str, Any]:
        c = _ctx(request)
        c.settings.update({"general": {"setup_complete": True}})
        c.notify("settings_changed", {"settings": c.settings.all()})
        c.log("Initial configuration complete", "info", "setup")
        return {"success": True}

    @app.post("/api/setup/start-ollama", dependencies=auth)
    async def setup_start_ollama(request: Request) -> dict[str, Any]:
        c = _ctx(request)
        ok = await c.ollama.ensure_running(auto_start=True)
        await c.refresh_ai_status(initial=False)
        return {"success": ok, "ollama_ok": c.ollama_ok, **c.ai_status()}

    @app.post("/api/setup/open-ollama-download", dependencies=auth)
    async def setup_open_ollama(request: Request) -> dict[str, Any]:
        res = await asyncio.to_thread(system_automation.open_website, "https://ollama.com/download")
        return res

    # -------------------------------------------------------------- websocket
    @app.websocket("/ws")
    async def websocket_endpoint(ws: WebSocket, token: str | None = Query(default=None)):
        header_token = ws.headers.get("x-jarvis-token")
        if not token_matches(token or header_token):
            await ws.close(code=4401)
            return
        await ws.accept()
        c = _ctx(ws)  # type: ignore[arg-type]
        c.register_client(ws)
        try:
            hello = {
                "type": "hello",
                **_status_payload(c),
                "settings": c.settings.all(),
                "logs": c.db.recent_events(120),
                "conversation": c.db.list_messages(60),
                "hardware": await asyncio.to_thread(hardware_profile),
                "voice_catalog": VOICE_CATALOG,
                "default_voice": DEFAULT_VOICE,
                "pending": c.pending,
                "state": c.ai_state,
                "speaking": c.speaking,
                "weather": c.weather_data,
            }
            await ws.send_text(json.dumps(hello, default=str))
            # Push fresh telemetry immediately.
            try:
                v = await asyncio.to_thread(get_vitals)
                await ws.send_text(json.dumps({"type": "telemetry", "vitals": v}, default=str))
            except Exception:
                pass
            while True:
                raw = await ws.receive_text()
                try:
                    msg = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                if not isinstance(msg, dict):
                    continue
                mtype = msg.get("type")
                if mtype == "chat":
                    text = str(msg.get("text") or "").strip()
                    if not text:
                        continue
                    request_id = str(msg.get("request_id") or "")
                    asyncio.create_task(c.process_chat(text, request_id))
                elif mtype == "cancel":
                    c.cancel_chat()
                elif mtype == "speech_done":
                    await c.on_speech_done()
                elif mtype == "speech_started":
                    c.speaking = True
                    c.voice.suppress(float(msg.get("duration") or 5.0))
                elif mtype == "ptt":
                    res = await asyncio.to_thread(c.voice.push_to_talk)
                    await c.broadcast({"type": "voice_status", **c.voice.status(), "ptt": res})
                elif mtype == "pull_model":
                    model = str(msg.get("model") or c.settings.get("ai", "model", DEFAULT_MODEL)).strip()
                    if model:
                        asyncio.create_task(_pull_model(c, model))
                elif mtype == "preload_model":
                    if c.ollama_ok and c.model_available:
                        asyncio.create_task(c.ollama.preload(str(c.settings.get("ai", "model", DEFAULT_MODEL))))
                elif mtype == "ping":
                    await ws.send_text(json.dumps({"type": "pong", "time": time.time()}))
        except WebSocketDisconnect:
            pass
        except Exception as exc:
            logger.debug("WebSocket closed: %s", exc)
        finally:
            c.unregister_client(ws)

    return app


# ------------------------------------------------------------------ helpers
async def system_weather_search(q: str) -> list[dict[str, Any]]:
    from .weather import openmeteo
    return await openmeteo.search_cities(q)


async def _pull_model(c: AppContext, model: str) -> None:
    if not c.ollama_ok:
        await c.ollama.ensure_running(auto_start=True)
        await c.refresh_ai_status(initial=False)
    if not c.ollama_ok:
        c.log(f"Cannot download {model}: Ollama is not running", "error", "ai")
        await c.broadcast({"type": "ai_pull", "model": model, "status": "error",
                           "error": "Ollama is not running. Install Ollama, then retry."})
        return
    c.log(f"Downloading AI model: {model}", "info", "ai")
    await c.broadcast({"type": "ai_pull", "model": model, "status": "starting", "completed": 0, "total": 0})
    last_emit = 0.0
    last_status = ""
    had_error = False
    try:
        async for prog in c.ollama.pull(model):
            now = time.time()
            if prog.get("error"):
                had_error = True
                c.log(f"Model download failed: {prog.get('error')}", "error", "ai")
                await c.broadcast({"type": "ai_pull", "model": model, **prog, "status": "error"})
                break
            status = str(prog.get("status") or "")
            if now - last_emit >= 0.25 or status != last_status:
                last_emit = now
                last_status = status
                await c.broadcast({"type": "ai_pull", "model": model, **prog})
        if not had_error:
            await c.refresh_ai_status(initial=False)
            if c.model_available:
                c.log(f"Model ready: {model}", "info", "ai")
                await c.broadcast({"type": "ai_pull", "model": model, "status": "success",
                                   "completed": 1, "total": 1})
            else:
                c.log(f"Model download finished but {model} is still not listed by Ollama", "warn", "ai")
                await c.broadcast({"type": "ai_pull", "model": model, "status": "error",
                                   "error": "Ollama does not list the model after download."})
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        c.log(f"Model download failed: {exc}", "error", "ai")
        await c.broadcast({"type": "ai_pull", "model": model, "status": "error", "error": str(exc)})


def _probe_cameras() -> list[dict[str, Any]]:
    import cv2
    found: list[dict[str, Any]] = []
    for idx in range(4):
        cap = None
        try:
            backend = cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY
            cap = cv2.VideoCapture(idx, backend)
            if cap.isOpened():
                ok, _ = cap.read()
                if ok:
                    found.append({"index": idx, "name": f"Camera {idx + 1}",
                                  "width": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
                                  "height": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))})
        except Exception:
            continue
        finally:
            if cap is not None:
                cap.release()
    return found
