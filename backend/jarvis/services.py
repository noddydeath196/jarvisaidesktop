"""Application context: owns every service and coordinates real-time events."""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import threading
import time
import uuid
from collections import deque
from typing import Any

from . import DEFAULT_MODEL, __version__
from .ai.ollama import OllamaClient, OllamaError
from .ai.prompts import build_system_prompt
from .ai.router import CommandRouter, is_affirmative, is_negative, strip_wake
from .ai.tools import DESTRUCTIVE_TOOLS, TOOL_SCHEMAS, ToolExecutor
from .audio import devices as audio_devices
from .audio.pipeline import VoiceService
from .audio.stt import STTEngine
from .audio.tts import DEFAULT_VOICE, VOICE_CATALOG, TTSEngine
from .audio.wake import WakeWordDetector
from .automation import apps as app_automation
from .configuration.settings import get_settings
from .memory.store import Database, get_db
from .telemetry.system import get_vitals, hardware_profile
from .utilities.notifications import send_notification
from .utilities.timers import Timer, TimerManager
from .vision.hands import CameraService
from .weather import openmeteo

logger = logging.getLogger("jarvis")


class AppContext:
    def __init__(self, port: int = 8765) -> None:
        self.port = port
        self.settings = get_settings()
        self.db: Database = get_db()
        self.ollama = OllamaClient(self.settings.get("ai", "ollama_url"))
        self.stt = STTEngine()
        self.tts = TTSEngine()
        self.wake = WakeWordDetector(self.stt)
        self.timers = TimerManager(self._on_timer_fire)
        self.voice = VoiceService(self, self.stt, self.wake)
        self.camera = CameraService(self)
        self.tool_executor = ToolExecutor(self)
        self.router = CommandRouter(self)

        self.loop: asyncio.AbstractEventLoop | None = None
        self.clients: set[Any] = set()
        self._client_lock = threading.Lock()
        self.pending: dict[str, Any] | None = None
        self.chat_task: asyncio.Task[None] | None = None
        self.chat_request_id: str | None = None
        self.chat_cancelled = False
        self.ai_state = "idle"
        self.speaking = False
        self.ollama_ok = False
        self.ollama_version: str | None = None
        self.models: list[dict[str, Any]] = []
        self.model_available = False
        self.last_ai_error: str | None = None
        self._prev_ollama_ok: bool | None = None
        self._prev_model_ok: bool | None = None
        self.weather_data: dict[str, Any] | None = None
        self._tasks: list[asyncio.Task[Any]] = []
        self._tts_logged_error = False
        self._speech_lock = asyncio.Lock()
        self._speech_generation = 0
        self._speech_watchdog: asyncio.Task[None] | None = None
        self._speech_watchdog_min = 4.0
        self.started = False
        self.version = __version__

    # -------------------------------------------------------------- lifecycle
    async def startup(self) -> None:
        self.loop = asyncio.get_running_loop()
        self.started = True
        self.log("AI engine initialized", "info", "ai")
        self.log(f"Backend service started on 127.0.0.1:{self.port}", "info", "system")

        should_start_voice = bool(
            self.settings.get("privacy", "microphone_permission", False)
            and self.settings.get("voice", "enabled", True)
        )
        await self.refresh_ai_status(initial=True, auto_start=bool(self.settings.get("ai", "auto_start_ollama", True)))

        if should_start_voice:
            res = await asyncio.to_thread(self.voice.start)
            if res.get("success"):
                self.log("Voice recognition ready. Wake word: " + str(self.settings.get("voice", "wake_word", "jarvis")), "info", "voice")
            else:
                self.log(f"Voice service did not start: {res.get('error')}", "warn", "voice")
        if self.settings.get("privacy", "camera_permission", False) and self.settings.get("camera", "enabled", False):
            res = await self.set_camera(True)
            if not res.get("success"):
                self.log(f"Camera did not start: {res.get('error')}", "warn", "camera")

        self._tasks = [
            asyncio.create_task(self._telemetry_loop(), name="jarvis-telemetry"),
            asyncio.create_task(self._reminder_loop(), name="jarvis-reminders"),
            asyncio.create_task(self._ai_monitor_loop(), name="jarvis-ai-monitor"),
            asyncio.create_task(self._weather_loop(), name="jarvis-weather"),
        ]
        # Warm the weather panel without blocking startup.
        asyncio.create_task(self._quiet_weather())
        self.log("J.A.R.V.I.S. ready", "info", "system")

    async def shutdown(self) -> None:
        self.started = False
        for task in self._tasks:
            task.cancel()
        self._tasks.clear()
        if self.chat_task and not self.chat_task.done():
            self.chat_task.cancel()
        self.timers.shutdown()
        await asyncio.to_thread(self.voice.stop)
        await asyncio.to_thread(self.camera.stop)
        self.db.close()
        self.log("JARVIS shutdown complete", "info", "system")

    # ------------------------------------------------------------- broadcasting
    def notify(self, kind: str, payload: dict[str, Any]) -> None:
        """Thread-safe event broadcast to every connected UI."""
        msg = {"type": kind, **payload}
        if self.loop is None or not self.loop.is_running():
            return
        try:
            running = asyncio.get_running_loop()
        except RuntimeError:
            running = None
        if running is self.loop:
            self.loop.create_task(self.broadcast(msg))
        else:
            asyncio.run_coroutine_threadsafe(self.broadcast(msg), self.loop)

    async def broadcast(self, message: dict[str, Any]) -> None:
        data = json.dumps(message, default=str)
        with self._client_lock:
            clients = list(self.clients)
        for ws in clients:
            try:
                await ws.send_text(data)
            except Exception:
                with self._client_lock:
                    self.clients.discard(ws)

    def register_client(self, ws: Any) -> None:
        with self._client_lock:
            self.clients.add(ws)

    def unregister_client(self, ws: Any) -> None:
        with self._client_lock:
            self.clients.discard(ws)

    def log(self, message: str, level: str = "info", source: str = "system") -> dict[str, Any]:
        try:
            entry = self.db.add_event(message, level, source)
        except Exception:
            ts = time.strftime("%Y-%m-%dT%H:%M:%S")
            entry = {"id": 0, "level": level, "source": source, "message": message, "created_at": ts}
        lvl = {"info": logging.INFO, "warn": logging.WARNING, "warning": logging.WARNING, "error": logging.ERROR}.get(level, logging.INFO)
        logger.log(lvl, "[%s] %s", source, message)
        self.notify("log", {"entry": entry})
        return entry

    def set_ai_state(self, state: str, detail: str | None = None) -> None:
        self.ai_state = state
        self.notify("assistant_state", {"state": state, "detail": detail})
        if state == "error":
            self.log(detail or "AI error", "error", "ai")

    # -------------------------------------------------------------- ai status
    async def refresh_ai_status(self, initial: bool = False, auto_start: bool = False) -> dict[str, Any]:
        cfg = self.settings.get("ai")
        if self.ollama.base_url != str(cfg.get("ollama_url")).rstrip("/"):
            self.ollama = OllamaClient(str(cfg.get("ollama_url")))
        was_ok = self.ollama_ok
        ok = await self.ollama.healthy()
        if not ok and auto_start and cfg.get("auto_start_ollama", True):
            ok = await self.ollama.ensure_running(auto_start=True)
        self.ollama_ok = ok
        self.ollama_version = await self.ollama.version() if ok else None
        model = str(cfg.get("model", DEFAULT_MODEL))
        if ok:
            try:
                self.models = await self.ollama.list_models()
            except OllamaError:
                self.models = []
            self.model_available = await self.ollama.has_model(model)
        else:
            self.models = []
            self.model_available = False

        if initial or was_ok != self.ollama_ok:
            if self.ollama_ok:
                self.log(f"Ollama connected{f' (v{self.ollama_version})' if self.ollama_version else ''}", "info", "ai")
            elif not initial:
                self.log("Ollama connection lost. Will retry automatically.", "warn", "ai")
            else:
                self.log("Ollama is not reachable. AI chat will be unavailable until it starts.", "warn", "ai")
        if (initial or self._prev_model_ok != self.model_available) and self.ollama_ok:
            if self.model_available:
                self.log(f"AI model ready: {model}", "info", "ai")
            else:
                self.log(f"AI model not installed: {model}. Download it in Settings > Artificial Intelligence.", "warn", "ai")
        self._prev_ollama_ok = self.ollama_ok
        self._prev_model_ok = self.model_available

        status = self.ai_status()
        self.notify("ai_status", status)
        return status

    def ai_status(self) -> dict[str, Any]:
        model = str(self.settings.get("ai", "model", DEFAULT_MODEL))
        return {
            "ollama_url": self.ollama.base_url,
            "ollama_ok": self.ollama_ok,
            "ollama_version": self.ollama_version,
            "models": self.models,
            "model": model,
            "model_available": self.model_available,
            "last_error": self.last_ai_error,
            "state": self.ai_state,
        }

    async def _ai_monitor_loop(self) -> None:
        try:
            while True:
                await asyncio.sleep(15)
                if not self.clients:
                    continue
                await self.refresh_ai_status(initial=False, auto_start=False)
        except asyncio.CancelledError:
            return

    # -------------------------------------------------------------- telemetry
    async def _telemetry_loop(self) -> None:
        try:
            while True:
                interval = float(self.settings.get("advanced", "telemetry_interval_ms", 1000)) / 1000.0
                try:
                    vitals = await asyncio.to_thread(get_vitals)
                    self.notify("telemetry", {"vitals": vitals})
                except Exception as exc:
                    logger.debug("telemetry failed: %s", exc)
                await asyncio.sleep(max(0.25, interval))
        except asyncio.CancelledError:
            return

    # -------------------------------------------------------------- weather
    async def get_weather(self, location: str | None = None, force: bool = False,
                          quiet: bool = False) -> dict[str, Any]:
        w = self.settings.get("weather")
        unit = str(w.get("unit", "celsius"))
        name = str(w.get("location_name", ""))
        lat, lon = float(w.get("latitude", 51.5072)), float(w.get("longitude", -0.1276))
        if location:
            matches = await openmeteo.search_cities(location, count=1)
            if not matches:
                raise openmeteo.WeatherUnavailable(f"I could not find a place named '{location}'.")
            top = matches[0]
            lat, lon = float(top["latitude"]), float(top["longitude"])
            name = f"{top['name']}, {top['country']}" if top.get("country") else str(top["name"])
        data = await openmeteo.fetch_weather(lat, lon, name, unit, force=force)
        self.weather_data = data
        self.notify("weather", {"weather": data})
        if not quiet:
            self.log(f"Weather updated for {name}: {data.get('temperature')}°{'C' if unit == 'celsius' else 'F'}, {data.get('condition')}", "info", "weather")
        return data

    async def _quiet_weather(self) -> None:
        try:
            await asyncio.wait_for(self.get_weather(quiet=True), timeout=12.0)
        except Exception:
            pass

    async def _weather_loop(self) -> None:
        try:
            while True:
                await asyncio.sleep(600)
                if not self.settings.get("weather", "auto_update", True):
                    continue
                try:
                    await self.get_weather(quiet=True)
                except Exception:
                    pass
        except asyncio.CancelledError:
            return

    async def set_weather_location(self, name: str, latitude: float, longitude: float) -> dict[str, Any]:
        self.settings.update({"weather": {"location_name": name, "latitude": float(latitude), "longitude": float(longitude)}})
        self.notify("settings_changed", {"settings": self.settings.all()})
        return await self.get_weather(force=True)

    # -------------------------------------------------------------- memory
    async def on_memory_changed(self) -> None:
        self.notify("memory_changed", {"memories": self.db.list_memories(limit=200)})

    # -------------------------------------------------------------- devices
    async def set_camera(self, enabled: bool) -> dict[str, Any]:
        if enabled:
            if not self.settings.get("privacy", "camera_permission", False):
                return {"success": False, "needs_permission": True,
                        "error": "Camera permission is off. Enable it in Settings > Privacy & Security or in the setup wizard."}
            self.settings.update({"camera": {"enabled": True}})
            res = await asyncio.to_thread(self.camera.start)
            self.notify("settings_changed", {"settings": self.settings.all()})
            return res
        self.settings.update({"camera": {"enabled": False}})
        res = await asyncio.to_thread(self.camera.stop)
        self.notify("settings_changed", {"settings": self.settings.all()})
        return res

    def set_microphone(self, enabled: bool) -> dict[str, Any]:
        if enabled:
            if not self.settings.get("privacy", "microphone_permission", False):
                return {"success": False, "needs_permission": True,
                        "error": "Microphone permission is off. Enable it in Settings > Privacy & Security or in the setup wizard."}
            self.settings.update({"voice": {"enabled": True}})
            res = self.voice.start()
            if res.get("success"):
                self.log("Voice recognition ready", "info", "voice")
            self.notify("settings_changed", {"settings": self.settings.all()})
            return res
        self.settings.update({"voice": {"enabled": False}})
        res = self.voice.stop()
        self.log("Voice assistant disabled", "info", "voice")
        self.notify("settings_changed", {"settings": self.settings.all()})
        return res

    def apply_voice_runtime_change(self) -> None:
        """Restart the voice pipeline after voice/device settings changed."""
        was_running = bool(self.voice._thread and self.voice._thread.is_alive())
        if not was_running:
            return
        self.voice.stop()
        if self.settings.get("privacy", "microphone_permission", False) and self.settings.get("voice", "enabled", True):
            res = self.voice.start()
            if not res.get("success"):
                self.log(f"Voice service restart failed: {res.get('error')}", "warn", "voice")

    async def apply_camera_config_change(self) -> None:
        if self.camera.running and self.settings.get("camera", "enabled", False):
            await asyncio.to_thread(self.camera.stop)
            await asyncio.to_thread(self.camera.start)

    # -------------------------------------------------------------- reminders / timers
    async def _reminder_loop(self) -> None:
        try:
            while True:
                await asyncio.sleep(10)
                try:
                    due = self.db.due_reminders()
                except Exception:
                    due = []
                for rem in due:
                    self.db.mark_reminder_fired(rem["id"])
                    self.notify("memory_changed", {"memories": self.db.list_memories(limit=200)})
                    self.notify("reminder", {"reminder": rem})
                    self.log(f"Reminder: {rem['text']}", "info", "reminder")
                    if self.settings.get("privacy", "notifications_enabled", True):
                        send_notification("J.A.R.V.I.S. Reminder", rem["text"])
                    form = self.settings.get("general", "form_of_address", "Sir") or "Sir"
                    await self.speak(f"Reminder, {form}. {rem['text']}")
        except asyncio.CancelledError:
            return

    async def _on_timer_fire(self, timer: Timer) -> None:
        self.notify("timer_fired", {"timer": {"id": timer.id, "label": timer.label}})
        self.log(f"Timer finished: {timer.label}", "info", "timer")
        if self.settings.get("privacy", "notifications_enabled", True):
            send_notification("J.A.R.V.I.S. Timer", f"{timer.label} finished.")
        form = self.settings.get("general", "form_of_address", "Sir") or "Sir"
        await self.speak(f"Your timer has finished, {form}.")

    # -------------------------------------------------------------- TTS
    async def speak(self, text: str, request_id: str | None = None) -> bool:
        text = (text or "").strip()
        if not text or not self.settings.get("voice", "enabled", True):
            return False
        ok, err = self.tts.available()
        if not ok:
            if not self._tts_logged_error:
                self._tts_logged_error = True
                self.log(f"Speech synthesis is unavailable: {err}", "warn", "voice")
                self.notify("voice_status", self.voice.status())
            return False
        voice = str(self.settings.get("voice", "voice", DEFAULT_VOICE))
        if not self.tts.is_installed(voice):
            self.notify("voice_asset_missing", {"voice": voice})
            return False
        rate = float(self.settings.get("voice", "speech_rate", 1.0))
        self.set_ai_state("speaking")
        try:
            result = await asyncio.to_thread(self.tts.synthesize_wav, text, voice, rate)
        except Exception as exc:
            result = {"success": False, "error": str(exc)}
        if not result.get("success"):
            self.log(f"Speech synthesis failed: {result.get('error')}", "warn", "voice")
            self.set_ai_state("idle")
            return False
        audio: bytes = result["audio"]
        sr = int(result.get("sample_rate") or 22050)
        duration = len(audio) / float(sr * 2.0)
        # Prevent JARVIS from hearing its own voice.
        self.voice.suppress(duration + 0.5)
        self.speaking = True
        self._speech_generation += 1
        generation = self._speech_generation
        old_watchdog = self._speech_watchdog
        if old_watchdog is not None and not old_watchdog.done():
            old_watchdog.cancel()
        self._speech_watchdog = asyncio.create_task(self._watch_speech(generation, duration))
        self.notify("speech", {
            "audio": base64.b64encode(audio).decode("ascii"),
            "mime": "audio/wav",
            "request_id": request_id,
            "text": text,
            "duration": round(duration, 2),
            "sample_rate": sr,
        })
        return True

    async def _watch_speech(self, generation: int, duration: float) -> None:
        """Recover if the renderer never acknowledges the end of speech playback.

        A missing acknowledgement (blocked autoplay, closed window, audio device loss)
        must never leave JARVIS stuck in the speaking state.
        """
        try:
            await asyncio.sleep(max(self._speech_watchdog_min, float(duration) + 6.0))
        except asyncio.CancelledError:
            return
        if generation == self._speech_generation and self.speaking:
            logger.warning("Speech playback acknowledgement timed out; resetting state to idle")
            await self.on_speech_done()

    async def on_speech_done(self) -> None:
        self._speech_generation += 1
        watchdog = self._speech_watchdog
        self._speech_watchdog = None
        if watchdog is not None and watchdog is not asyncio.current_task() and not watchdog.done():
            watchdog.cancel()
        self.speaking = False
        self.set_ai_state("idle")
        self.voice.suppress(0.25)

    # -------------------------------------------------------------- chat
    def cancel_chat(self) -> bool:
        if self.chat_task and not self.chat_task.done():
            self.chat_cancelled = True
            self.chat_task.cancel()
            self.set_ai_state("idle")
            self.log("Response generation stopped by user", "info", "ai")
            return True
        return False

    async def process_chat(self, text: str, request_id: str | None = None) -> None:
        text = (text or "").strip()
        if not text:
            return
        request_id = request_id or uuid.uuid4().hex[:12]
        if self.chat_task and not self.chat_task.done():
            self.chat_cancelled = True
            self.chat_task.cancel()
            try:
                await self.chat_task
            except (asyncio.CancelledError, Exception):
                pass
        self.chat_cancelled = False
        self.chat_request_id = request_id
        self.chat_task = asyncio.create_task(self._chat_impl(text, request_id), name="jarvis-chat")
        try:
            await self.chat_task
        except asyncio.CancelledError:
            pass

    async def _chat_impl(self, text: str, request_id: str) -> None:
        self.db.add_message("user", text)
        self.notify("user_message", {"text": text, "request_id": request_id})
        try:
            # ---------- pending confirmation ----------
            if self.pending:
                pending = self.pending
                self.pending = None
                self.notify("pending", {"pending": None})
                if is_negative(text):
                    await self._finish_reply(request_id, f"Cancelled, {self._form()}.", speak=True)
                    return
                if is_affirmative(text):
                    await self._begin_stream(request_id)
                    res = await self.router.execute_pending(pending)
                    await self._finish_reply(request_id, res.reply, speak=True, data=res.data, already_started=True)
                    return

            # ---------- deterministic router ----------
            self.set_ai_state("thinking")
            result = await self.router.handle(text)
            if result is not None:
                if result.pending:
                    self.pending = result.pending
                    self.notify("pending", {"pending": self.pending})
                await self._begin_stream(request_id)
                await self._finish_reply(request_id, result.reply, speak=True, data=result.data, already_started=True)
                return

            # ---------- language model ----------
            await self._llm_chat(text, request_id)
        except asyncio.CancelledError:
            self.set_ai_state("idle")
            await self.broadcast({"type": "assistant_cancelled", "request_id": request_id})
            raise
        except Exception as exc:
            self.last_ai_error = str(exc)
            self._set_error(str(exc))

    def _form(self) -> str:
        return self.settings.get("general", "form_of_address", "Sir") or "Sir"

    async def _begin_stream(self, request_id: str) -> None:
        self.set_ai_state("thinking")
        await self.broadcast({"type": "assistant_start", "request_id": request_id})

    async def _finish_reply(self, request_id: str, text: str, speak: bool = True,
                            data: dict[str, Any] | None = None, already_started: bool = False) -> None:
        text = (text or "").strip() or "I'm sorry, I don't have a response for that."
        if not already_started:
            await self.broadcast({"type": "assistant_start", "request_id": request_id})
        # Display as a short stream so the UI shows the assistant "thinking" then delivering.
        if len(text) > 1:
            await self.broadcast({"type": "assistant_token", "request_id": request_id, "token": text})
        self.db.add_message("assistant", text)
        await self.broadcast({"type": "assistant_done", "request_id": request_id, "text": text, "data": data})
        self.speaking = False
        if speak:
            asyncio.create_task(self._speak_then_idle(text, request_id))
        else:
            self.set_ai_state("idle")

    async def _speak_then_idle(self, text: str, request_id: str) -> None:
        try:
            ok = await self.speak(text, request_id)
            if not ok:
                self.set_ai_state("idle")
        except Exception:
            self.set_ai_state("idle")

    def _set_error(self, error: str) -> None:
        self.set_ai_state("error", error)
        self.notify("ai_status", self.ai_status())

    def _llm_error_message(self, exc: Exception) -> str:
        form = self._form()
        if not isinstance(exc, OllamaError):
            return f"Something went wrong while processing that request, {form}. {exc}"
        msg = str(exc)
        model = str(self.settings.get("ai", "model", DEFAULT_MODEL))
        if "Cannot connect" in msg or "not reachable" in msg:
            return (f"I cannot reach the local AI engine, {form}. Start Ollama, or check the connection in "
                    f"Settings > Artificial Intelligence. Deterministic commands still work.")
        if "not found" in msg.lower() or "model" in msg.lower() and "not" in msg.lower():
            return f"The model {model} is not available, {form}. Open Settings > Artificial Intelligence to download it."
        return f"The AI engine reported an error, {form}. {msg}"

    async def _llm_chat(self, text: str, request_id: str) -> None:
        form = self._form()
        cfg = self.settings.get("ai")
        model = str(cfg.get("model", DEFAULT_MODEL))
        if not self.ollama_ok:
            await self.refresh_ai_status(initial=False, auto_start=bool(cfg.get("auto_start_ollama", True)))
        if not self.ollama_ok:
            await self._begin_stream(request_id)
            await self._finish_reply(request_id, self._llm_error_message(OllamaError("Cannot connect to Ollama")), speak=True, already_started=True)
            return
        if not self.model_available:
            await self.refresh_ai_status(initial=False, auto_start=False)
        if not self.model_available:
            await self._begin_stream(request_id)
            await self._finish_reply(
                request_id,
                f"The model {model} is not installed yet, {form}. Open Settings > Artificial Intelligence and "
                f"select Download next to {model}.",
                speak=True, already_started=True,
            )
            return

        memories = self.db.list_memories(limit=40)
        try:
            vitals = await asyncio.to_thread(get_vitals)
        except Exception:
            vitals = None
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": build_system_prompt(self.settings.all(), memories, vitals)}
        ]
        for m in self.db.recent_messages(limit=10):
            if m["role"] in ("user", "assistant"):
                messages.append({"role": m["role"], "content": m["content"]})
        # Ensure the current user message is present exactly once at the end.
        if not messages or messages[-1]["role"] != "user" or messages[-1]["content"] != text:
            messages.append({"role": "user", "content": text})

        options = {
            "num_ctx": int(cfg.get("context_size", 4096)),
            "temperature": float(cfg.get("temperature", 0.7)),
            "num_predict": int(cfg.get("max_tokens", 512)),
        }
        keep_alive = str(cfg.get("keep_alive", "10m"))
        think = bool(cfg.get("reasoning_mode", False)) and not bool(cfg.get("fast_mode", True))

        await self._begin_stream(request_id)
        full_text = ""
        max_rounds = 4
        for round_no in range(max_rounds):
            round_text = ""
            tool_calls: list[dict[str, Any]] = []
            try:
                async for ev in self.ollama.chat_stream(
                    model=model, messages=messages, tools=TOOL_SCHEMAS,
                    options=options, keep_alive=keep_alive, think=think,
                ):
                    if self.chat_cancelled:
                        raise asyncio.CancelledError()
                    etype = ev.get("type")
                    if etype == "token":
                        chunk = ev.get("content", "")
                        if chunk:
                            round_text += chunk
                            full_text += chunk
                            await self.broadcast({"type": "assistant_token", "request_id": request_id, "token": chunk})
                    elif etype == "tool_calls":
                        tool_calls.extend(ev.get("tool_calls") or [])
                    elif etype == "done":
                        break
            except OllamaError as exc:
                self.last_ai_error = str(exc)
                self.log(f"AI request failed: {exc}", "error", "ai")
                if not full_text:
                    self._set_error(str(exc))
                    await self.broadcast({"type": "assistant_error", "request_id": request_id, "error": self._llm_error_message(exc)})
                    self.set_ai_state("error", str(exc))
                    return
                break

            if not tool_calls:
                break

            # Execute validated tool calls, then ask the model for a final answer.
            tool_calls = tool_calls[:4]
            messages.append({
                "role": "assistant",
                "content": round_text,
                "tool_calls": [{"function": {"name": tc["name"], "arguments": tc["arguments"]}} for tc in tool_calls],
            })
            stop_for_pending: str | None = None
            for tc in tool_calls:
                name = str(tc.get("name", ""))
                args = tc.get("arguments") or {}
                self.log(f"Tool call: {name}", "info", "ai")
                if name == "close_application":
                    query = str(args.get("application", "")).strip()
                    key, app = app_automation.resolve_app(query)
                    if key and app:
                        self.pending = {"type": "close_app", "params": {"query": key},
                                        "description": f"Close {app.get('name', key)}"}
                        self.notify("pending", {"pending": self.pending})
                        stop_for_pending = f"Shall I close {app.get('name', key)}, {form}? Say yes to confirm."
                        break
                if name == "delete_memory":
                    try:
                        mem_id = int(args.get("id"))
                    except (TypeError, ValueError):
                        mem_id = None
                    if mem_id is not None:
                        mem = self.db.get_memory(mem_id)
                        if mem:
                            self.pending = {"type": "delete_memory", "params": {"id": mem_id},
                                            "description": "Delete memory"}
                            self.notify("pending", {"pending": self.pending})
                            stop_for_pending = f"Shall I delete the memory \"{mem['content']}\", {form}? Say yes to confirm."
                            break
                if name not in {s["function"]["name"] for s in TOOL_SCHEMAS}:
                    result = {"success": False, "error": f"Unknown tool: {name}"}
                else:
                    result = await self.tool_executor.execute(name, args)
                messages.append({"role": "tool", "tool_name": name, "content": json.dumps(result, default=str)})
            if stop_for_pending:
                full_text = (full_text + "\n" + stop_for_pending).strip() if full_text else stop_for_pending
                await self.broadcast({"type": "assistant_token", "request_id": request_id, "token": stop_for_pending})
                break
            if round_no == max_rounds - 1:
                break

        final = (full_text or "").strip()
        if not final:
            final = f"I completed the request, {form}."
        self.db.add_message("assistant", final)
        await self.broadcast({"type": "assistant_done", "request_id": request_id, "text": final})
        self.speaking = False
        asyncio.create_task(self._speak_then_idle(final, request_id))

    # -------------------------------------------------------------- diagnostics
    async def run_diagnostics(self) -> list[dict[str, Any]]:
        checks: list[dict[str, Any]] = []

        def add(name: str, ok: bool, detail: str, repair: str | None = None, skipped: bool = False) -> None:
            checks.append({"name": name, "status": "skipped" if skipped else ("pass" if ok else "fail"),
                           "detail": detail, "repair": repair})

        import sys
        add("Python runtime", sys.version_info >= (3, 11), f"Python {sys.version.split()[0]}", None)

        add("Backend service", True, f"Running on 127.0.0.1:{self.port} (v{self.version})")
        try:
            import fastapi  # noqa: F401
            add("FastAPI", True, "FastAPI import OK")
        except Exception as exc:
            add("FastAPI", False, str(exc), "Repair installation")
        try:
            import uvicorn  # noqa: F401
            add("Uvicorn server", True, "Uvicorn import OK")
        except Exception as exc:
            add("Uvicorn server", False, str(exc), "Repair installation")
        try:
            import websockets  # noqa: F401
            add("WebSockets", True, "WebSockets import OK")
        except Exception:
            try:
                import wsproto  # noqa: F401
                add("WebSockets", True, "Uvicorn WebSocket backend (wsproto) OK")
            except Exception as exc:
                add("WebSockets", False, str(exc), "Repair installation")
        try:
            from cryptography.fernet import Fernet  # noqa: F401
            add("Cryptography", True, "Fernet import OK")
        except Exception as exc:
            add("Cryptography", False, str(exc), "Repair installation")
        add("Database", True, f"SQLite OK ({len(self.db.list_memories(limit=1000))} memories, {len(self.db.list_notes())} notes)")

        await self.refresh_ai_status(initial=False, auto_start=False)
        add("Ollama service", self.ollama_ok,
            f"Connected at {self.ollama.base_url}" + (f", version {self.ollama_version}" if self.ollama_version else "")
            if self.ollama_ok else "Not reachable. Install or start Ollama.",
            None if self.ollama_ok else "Restart AI engine")
        model = str(self.settings.get("ai", "model", DEFAULT_MODEL))
        add("AI model", self.model_available,
            f"{model} is installed" if self.model_available else f"{model} is not installed",
            None if self.model_available else "Download the model in Settings > AI")

        # Audio
        try:
            import sounddevice  # noqa: F401
            add("Audio library", True, "sounddevice import OK")
            devs = await asyncio.to_thread(audio_devices.list_devices)
            ins, outs = devs.get("inputs", []), devs.get("outputs", [])
            add("Microphone", bool(ins), (f"{len(ins)} input device(s): " + (ins[0]["name"] if ins else "")) if ins else "No microphone detected",
                None if ins else "Check Windows microphone privacy settings")
            add("Speakers", bool(outs), (f"{len(outs)} output device(s): " + (outs[0]["name"] if outs else "")) if outs else "No output device detected")
        except Exception as exc:
            add("Audio library", False, str(exc), "Repair installation")
        stt_ok, stt_err = self.stt.available()
        add("Speech recognition", stt_ok, "Faster-Whisper import OK" if stt_ok else str(stt_err or "Unavailable"), None if stt_ok else "Repair installation")
        add("Speech recognition model", self.stt.ensure_model(str(self.settings.get("voice", "stt_quality", "base")))["success"] if stt_ok else False,
            "Whisper model loaded" if stt_ok else "Requires speech recognition library", None if stt_ok else "Repair installation", skipped=not stt_ok)
        tts_ok, tts_err = self.tts.available()
        voice = str(self.settings.get("voice", "voice", DEFAULT_VOICE))
        add("Voice synthesis", tts_ok, "Piper import OK" if tts_ok else str(tts_err or "Unavailable"), None if tts_ok else "Repair installation")
        add("Voice model", self.tts.is_installed(voice), f"{voice} installed" if self.tts.is_installed(voice) else f"{voice} not downloaded",
            None if self.tts.is_installed(voice) else "Download the voice in Settings > Voice", skipped=not tts_ok)

        # Vision
        cam = self.camera.status()
        add("OpenCV", cam["opencv"], "OpenCV import OK" if cam["opencv"] else "Not installed", None if cam["opencv"] else "Repair installation")
        add("MediaPipe", cam["mediapipe"], "MediaPipe import OK" if cam["mediapipe"] else "Not installed", None if cam["mediapipe"] else "Repair installation")

        # Desktop automation
        auto_ok = bool(self.settings.get("privacy", "desktop_automation_enabled", True))
        add("Desktop automation", auto_ok, "Enabled" if auto_ok else "Disabled in Settings > Privacy & Security")
        try:
            import psutil  # noqa: F401
            add("System telemetry", True, "psutil import OK")
        except Exception as exc:
            add("System telemetry", False, str(exc), "Repair installation")

        # Config + storage
        try:
            from .configuration.paths import config_path, data_dir, db_path
            import json
            json.loads(config_path().read_text(encoding="utf-8"))
            add("Configuration", True, f"Valid settings at {config_path()}")
        except Exception as exc:
            add("Configuration", False, f"Settings unreadable: {exc}", "Restore default settings")
        try:
            import shutil
            from .configuration.paths import data_dir as _dd
            usage = shutil.disk_usage(str(_dd()))
            free_gb = usage.free / (1024 ** 3)
            add("Available storage", free_gb > 2, f"{free_gb:.1f} GB free", None if free_gb > 2 else "Free disk space")
        except Exception as exc:
            add("Available storage", False, str(exc))
        hw = hardware_profile()
        add("Hardware compatibility", hw["ram_ok"] and hw["disk_ok"],
            f"{hw['ram_total_gb']} GB RAM, {hw['cpu_cores']} logical cores, {hw['tier']} profile",
            None if hw["ram_ok"] else "8 GB RAM or more is recommended")
        return checks

    def diagnostic_report(self, checks: list[dict[str, Any]]) -> str:
        import datetime
        lines = [
            "J.A.R.V.I.S. Diagnostic Report",
            "=" * 40,
            f"Generated: {datetime.datetime.now().astimezone().isoformat(timespec='seconds')}",
            f"Version: {self.version}",
            f"Backend: 127.0.0.1:{self.port}",
            "",
        ]
        for c in checks:
            lines.append(f"[{c['status'].upper():7}] {c['name']}: {c['detail']}")
            if c.get("repair") and c["status"] == "fail":
                lines.append(f"          Suggested repair: {c['repair']}")
        lines.append("")
        lines.append("No personal memory content, tokens, or credentials are included in this report.")
        return "\n".join(lines)
