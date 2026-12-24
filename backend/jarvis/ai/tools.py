"""Structured tools for the language model + validated execution."""

from __future__ import annotations

import time
from typing import Any, Callable, Awaitable

from ..automation import apps as app_automation
from ..automation import media as media_automation
from ..automation import system as system_automation
from ..memory.store import MEMORY_CATEGORIES
from ..telemetry.system import get_vitals
from ..utilities.timeparse import parse_reminder_time


def _schema(name: str, description: str, properties: dict[str, Any] | None = None,
            required: list[str] | None = None) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties or {},
                "required": required or [],
            },
        },
    }


TOOL_SCHEMAS: list[dict[str, Any]] = [
    _schema("open_application", "Open an allowlisted installed application by name.",
            {"application": {"type": "string", "description": "Application name, for example 'Visual Studio Code' or 'Chrome'."}},
            ["application"]),
    _schema("close_application", "Close a running application. Requires user confirmation.",
            {"application": {"type": "string"}}, ["application"]),
    _schema("list_applications", "List apps that JARVIS can open on this computer."),
    _schema("open_website", "Open an http or https URL in the default browser.",
            {"url": {"type": "string"}}, ["url"]),
    _schema("search_web", "Search the web in the default browser.",
            {"query": {"type": "string"}}, ["query"]),
    _schema("media_control", "Control media playback and volume keys.",
            {"action": {"type": "string", "enum": ["play_pause", "play", "pause", "next", "previous", "stop", "mute"]}},
            ["action"]),
    _schema("set_volume", "Set the system volume to a percentage, or adjust it.",
            {"level": {"type": "integer", "minimum": 0, "maximum": 100},
             "change": {"type": "integer", "minimum": -100, "maximum": 100}}),
    _schema("get_system_status", "Get real system telemetry: CPU, RAM, battery, disk, uptime."),
    _schema("get_battery_status", "Get real battery percentage and charging state."),
    _schema("get_weather", "Get current weather and forecast. Optionally for a city name.",
            {"location": {"type": "string"}}, []),
    _schema("save_memory", "Save a personal fact, preference, project or goal about the user.",
            {"content": {"type": "string"},
             "category": {"type": "string", "enum": ["fact", "preference", "project", "goal", "note", "date", "summary", "instruction"]}},
            ["content"]),
    _schema("recall_memory", "Search saved personal memories.",
            {"query": {"type": "string"}, "category": {"type": "string"}}, []),
    _schema("delete_memory", "Delete a saved memory by id. Confirm the target first.",
            {"id": {"type": "integer"}}, ["id"]),
    _schema("create_note", "Create a note.",
            {"title": {"type": "string"}, "content": {"type": "string"}}, ["title"]),
    _schema("create_reminder", "Create a reminder. 'when' accepts natural language like 'tomorrow at 5 PM' or 'in 20 minutes'.",
            {"text": {"type": "string"}, "when": {"type": "string"}}, ["text", "when"]),
    _schema("list_reminders", "List pending reminders."),
    _schema("set_timer", "Start a countdown timer in seconds.",
            {"seconds": {"type": "integer", "minimum": 1, "maximum": 86400}, "label": {"type": "string"}},
            ["seconds"]),
    _schema("get_current_time", "Get the current local time."),
    _schema("get_current_date", "Get today's date and weekday."),
    _schema("toggle_camera", "Turn the camera and hand tracking on or off.",
            {"enabled": {"type": "boolean"}}, ["enabled"]),
    _schema("toggle_microphone", "Enable or disable the microphone voice assistant.",
            {"enabled": {"type": "boolean"}}, ["enabled"]),
]

DESTRUCTIVE_TOOLS = {"close_application", "delete_memory"}


class ToolExecutor:
    """Executes validated tool calls. Every result is structured."""

    def __init__(self, ctx: Any) -> None:
        self.ctx = ctx
        self._handlers: dict[str, Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]] = {
            "open_application": self._open_application,
            "close_application": self._close_application,
            "list_applications": self._list_applications,
            "open_website": self._open_website,
            "search_web": self._search_web,
            "media_control": self._media_control,
            "set_volume": self._set_volume,
            "get_system_status": self._get_system_status,
            "get_battery_status": self._get_battery_status,
            "get_weather": self._get_weather,
            "save_memory": self._save_memory,
            "recall_memory": self._recall_memory,
            "delete_memory": self._delete_memory,
            "create_note": self._create_note,
            "create_reminder": self._create_reminder,
            "list_reminders": self._list_reminders,
            "set_timer": self._set_timer,
            "get_current_time": self._get_current_time,
            "get_current_date": self._get_current_date,
            "toggle_camera": self._toggle_camera,
            "toggle_microphone": self._toggle_microphone,
        }

    def allowed(self) -> bool:
        return bool(self.ctx.settings.get("privacy", "desktop_automation_enabled", True))

    async def execute(self, name: str, args: dict[str, Any] | None) -> dict[str, Any]:
        args = args if isinstance(args, dict) else {}
        handler = self._handlers.get(name)
        if not handler:
            return {"success": False, "error": f"Unknown tool: {name}"}
        try:
            result = await handler(args)
            if isinstance(result, dict):
                result.setdefault("success", True)
                return result
            return {"success": True, "result": result}
        except Exception as exc:
            return {"success": False, "error": f"{name} failed: {exc}"}

    async def _open_application(self, a: dict[str, Any]) -> dict[str, Any]:
        if not self.allowed():
            return {"success": False, "error": "Desktop automation is disabled in Settings > Privacy."}
        name = str(a.get("application", "")).strip()
        if not name:
            return {"success": False, "error": "application is required"}
        return app_automation.launch_application(name)

    async def _close_application(self, a: dict[str, Any]) -> dict[str, Any]:
        if not self.allowed():
            return {"success": False, "error": "Desktop automation is disabled in Settings > Privacy."}
        name = str(a.get("application", "")).strip()
        if not name:
            return {"success": False, "error": "application is required"}
        return app_automation.close_application(name)

    async def _list_applications(self, a: dict[str, Any]) -> dict[str, Any]:
        apps = app_automation.list_applications()
        return {"success": True, "applications": [{"name": x["name"], "available": x["available"],
                                                   "running": x["running"]} for x in apps]}

    async def _open_website(self, a: dict[str, Any]) -> dict[str, Any]:
        return system_automation.open_website(str(a.get("url", "")))

    async def _search_web(self, a: dict[str, Any]) -> dict[str, Any]:
        return system_automation.search_web(str(a.get("query", "")))

    async def _media_control(self, a: dict[str, Any]) -> dict[str, Any]:
        return media_automation.media_action(str(a.get("action", "")))

    async def _set_volume(self, a: dict[str, Any]) -> dict[str, Any]:
        if "level" in a and a["level"] is not None:
            try:
                level = int(a["level"])
            except (TypeError, ValueError):
                return {"success": False, "error": "level must be a number"}
            return media_automation.set_volume(level)
        try:
            change = int(a.get("change", 0))
        except (TypeError, ValueError):
            return {"success": False, "error": "change must be a number"}
        if not change:
            return {"success": False, "error": "Provide level or change"}
        return media_automation.adjust_volume(change)

    async def _get_system_status(self, a: dict[str, Any]) -> dict[str, Any]:
        v = get_vitals()
        return {"success": True, "cpu_percent": v["cpu_percent"], "ram_percent": v["ram_percent"],
                "ram_used_gb": v["ram_used_gb"], "ram_total_gb": v["ram_total_gb"],
                "disk_percent": v["disk_percent"], "battery": v["battery"],
                "uptime_seconds": v["uptime_seconds"], "network": v["network"]}

    async def _get_battery_status(self, a: dict[str, Any]) -> dict[str, Any]:
        b = get_vitals()["battery"]
        if not b.get("available"):
            return {"success": False, "error": "No battery detected on this computer."}
        return {"success": True, **b}

    async def _get_weather(self, a: dict[str, Any]) -> dict[str, Any]:
        location = str(a.get("location", "")).strip()
        try:
            data = await self.ctx.get_weather(location=location or None)
            return {"success": True, "location": data.get("location"), "temperature": data.get("temperature"),
                    "unit": "C" if data.get("unit") == "celsius" else "F", "condition": data.get("condition"),
                    "feels_like": data.get("feels_like"), "humidity": data.get("humidity"),
                    "wind_speed": data.get("wind_speed"), "wind_unit": data.get("wind_unit"),
                    "forecast": [{"date": d["date"], "condition": d["condition"], "max": d["temp_max"],
                                  "min": d["temp_min"]} for d in (data.get("daily") or [])[:3]]}
        except Exception as exc:
            return {"success": False, "error": f"Weather is unavailable: {exc}"}

    async def _save_memory(self, a: dict[str, Any]) -> dict[str, Any]:
        content = str(a.get("content", "")).strip()
        if not content:
            return {"success": False, "error": "content is required"}
        category = str(a.get("category", "fact"))
        if category not in MEMORY_CATEGORIES:
            category = "fact"
        m = self.ctx.db.add_memory(content, category)
        await self.ctx.on_memory_changed()
        return {"success": True, "memory": m}

    async def _recall_memory(self, a: dict[str, Any]) -> dict[str, Any]:
        query = str(a.get("query", "")).strip() or None
        category = str(a.get("category", "")).strip() or None
        items = self.ctx.db.list_memories(category=category, query=query, limit=50)
        return {"success": True, "memories": [{"id": m["id"], "category": m["category"],
                                               "content": m["content"], "pinned": bool(m["pinned"])} for m in items]}

    async def _delete_memory(self, a: dict[str, Any]) -> dict[str, Any]:
        try:
            mem_id = int(a.get("id"))
        except (TypeError, ValueError):
            return {"success": False, "error": "A numeric memory id is required"}
        existing = self.ctx.db.get_memory(mem_id)
        if not existing:
            return {"success": False, "error": "Memory not found"}
        self.ctx.db.delete_memory(mem_id)
        await self.ctx.on_memory_changed()
        return {"success": True, "deleted": existing["content"]}

    async def _create_note(self, a: dict[str, Any]) -> dict[str, Any]:
        title = str(a.get("title", "")).strip()
        if not title:
            return {"success": False, "error": "title is required"}
        note = self.ctx.db.add_note(title, str(a.get("content", "")))
        await self.ctx.on_memory_changed()
        return {"success": True, "note": note}

    async def _create_reminder(self, a: dict[str, Any]) -> dict[str, Any]:
        text = str(a.get("text", "")).strip()
        when = str(a.get("when", "")).strip()
        if not text or not when:
            return {"success": False, "error": "text and when are required"}
        parsed = parse_reminder_time(when)
        if not parsed.get("due_at"):
            return {"success": False, "error": parsed.get("error") or "Could not read the reminder time."}
        rem = self.ctx.db.add_reminder(text, parsed["due_at"])
        await self.ctx.on_memory_changed()
        return {"success": True, "reminder": rem}

    async def _list_reminders(self, a: dict[str, Any]) -> dict[str, Any]:
        return {"success": True, "reminders": self.ctx.db.list_reminders()}

    async def _set_timer(self, a: dict[str, Any]) -> dict[str, Any]:
        try:
            seconds = int(a.get("seconds", 0))
        except (TypeError, ValueError):
            return {"success": False, "error": "seconds must be a number"}
        if seconds <= 0 or seconds > 86400:
            return {"success": False, "error": "seconds must be between 1 and 86400"}
        timer = self.ctx.timers.start(seconds, str(a.get("label", "Timer"))[:80])
        return {"success": True, "timer": {"id": timer.id, "label": timer.label, "seconds": timer.seconds}}

    async def _get_current_time(self, a: dict[str, Any]) -> dict[str, Any]:
        return {"success": True, **system_automation.get_current_time()}

    async def _get_current_date(self, a: dict[str, Any]) -> dict[str, Any]:
        return {"success": True, **system_automation.get_current_date()}

    async def _toggle_camera(self, a: dict[str, Any]) -> dict[str, Any]:
        enabled = bool(a.get("enabled", True))
        return await self.ctx.set_camera(enabled)

    async def _toggle_microphone(self, a: dict[str, Any]) -> dict[str, Any]:
        enabled = bool(a.get("enabled", True))
        return self.ctx.set_microphone(enabled)
