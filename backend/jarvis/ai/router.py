"""Fast deterministic command router.

Simple, unambiguous commands are handled here without waiting for an LLM.
Anything else returns None and goes to the language model.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from ..automation import apps as app_automation
from ..automation import media as media_automation
from ..automation import system as system_automation
from ..memory.store import MEMORY_CATEGORIES
from ..telemetry.system import get_vitals
from ..utilities.calc import calculate, convert_units, format_number
from ..utilities.timeparse import parse_reminder_time

KNOWN_WEBSITES = {
    "youtube": "https://www.youtube.com", "google": "https://www.google.com",
    "gmail": "https://mail.google.com", "github": "https://github.com",
    "whatsapp": "https://web.whatsapp.com", "twitter": "https://x.com",
    "x": "https://x.com", "facebook": "https://www.facebook.com",
    "instagram": "https://www.instagram.com", "linkedin": "https://www.linkedin.com",
    "netflix": "https://www.netflix.com", "chatgpt": "https://chatgpt.com",
    "maps": "https://maps.google.com", "translate": "https://translate.google.com",
    "stack overflow": "https://stackoverflow.com", "wikipedia": "https://www.wikipedia.org",
    "clicklytics": "https://www.youtube.com/@ClickLytics",
}
KNOWN_FOLDERS = ("home", "documents", "downloads", "desktop", "pictures", "music", "videos")
POLITE_PREFIX = re.compile(
    r"^(?:jarvis[\s,]+|hey\s+jarvis[\s,]+)?(?:please\s+|kindly\s+|can\s+you\s+|could\s+you\s+|would\s+you\s+|will\s+you\s+)?",
    re.I,
)
AFFIRMATIVE = re.compile(r"^(?:yes|yeah|yep|yup|sure|do it|go ahead|confirm|confirmed|proceed|affirmative)[.!\s]*$", re.I)
NEGATIVE = re.compile(r"^(?:no|nope|nah|cancel|stop|don'?t|do not|negative|abort)[.!\s]*$", re.I)


@dataclass
class RouteResult:
    handled: bool = True
    reply: str = ""
    data: dict[str, Any] | None = None
    pending: dict[str, Any] | None = None
    action: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)


def strip_wake(text: str, wake_word: str = "jarvis") -> str:
    t = (text or "").strip()
    w = (wake_word or "jarvis").strip().lower()
    low = t.lower()
    for prefix in (f"hey {w}", w):
        if low.startswith(prefix):
            rest = t[len(prefix):].lstrip(" ,.:;!-")
            if rest:
                return rest
            return ""
    return t


def is_affirmative(text: str) -> bool:
    return bool(AFFIRMATIVE.match((text or "").strip()))


def is_negative(text: str) -> bool:
    return bool(NEGATIVE.match((text or "").strip()))


class CommandRouter:
    def __init__(self, ctx: Any) -> None:
        self.ctx = ctx
        self.form = lambda: self.ctx.settings.get("general", "form_of_address", "Sir") or "Sir"

    # ------------------------------------------------------------------ public
    async def handle(self, raw_text: str) -> RouteResult | None:
        original = (raw_text or "").strip()
        text = strip_wake(original, self.ctx.settings.get("voice", "wake_word", "jarvis"))
        if not text:
            return None
        low = text.lower().strip(" ?!.")
        low = re.sub(r"^(?:please|kindly)\s+", "", low)
        form = self.form()

        handler = self._match_greeting(low)
        if handler:
            return RouteResult(reply=handler.format(form=form))

        # --- identity / address ---
        m = re.match(r"^(?:call me|address me as)\s+(.+)$", low)
        if m:
            new_form = m.group(1).strip().strip(".,!").title()[:24]
            self.ctx.settings.update({"general": {"form_of_address": new_form}})
            return RouteResult(reply=f"Very well. I shall address you as {new_form}.")
        m = re.match(r"^(?:i am|i'm)\s+from\s+([a-z][a-z .'-]{1,38})$", low)
        if m:
            place = m.group(1).strip(" .,!").title()[:40]
            self.ctx.db.add_memory(f"The user is from {place}.", "fact")
            await self.ctx.on_memory_changed()
            return RouteResult(reply=f"Noted, {form}. I shall remember that you are from {place}.")
        m = re.match(r"^my name is\s+([a-z][a-z .'-]{1,38})$", low)
        if not m:
            m = re.match(r"^(?:i am|i'm)\s+([a-z][a-z'-]{1,24})$", low)
            if m and m.group(1) in {
                "fine", "good", "okay", "ok", "sorry", "here", "back", "ready", "tired", "hungry", "busy",
                "bored", "happy", "sad", "angry", "awake", "sleepy", "cold", "hot", "well", "great", "alive",
                "listening", "home", "done", "sure", "curious", "confused", "lost", "late", "early",
            }:
                m = None
        if m and not re.search(r"\b(fine|good|okay|ok|sorry|here|back|ready|tired|hungry|studying|working|from)\b", low):
            name = m.group(1).strip().title()
            self.ctx.settings.update({"general": {"user_name": name}})
            self.ctx.db.add_memory(f"The user's name is {name}.", "fact", pinned=True)
            await self.ctx.on_memory_changed()
            return RouteResult(reply=f"Noted, {name}. I shall remember that.")

        # --- time / date ---
        if re.search(r"\b(what(?:'s| is) the time|what time is it|current time|tell me the time|time now)\b", low):
            t = system_automation.get_current_time()
            return RouteResult(reply=f"It is {t['time_24']}, {form}.", data={"time": t})
        if re.search(r"\b(what(?:'s| is) (?:the |today'?s )?date|what day is it(?: today)?|today'?s date)\b", low):
            d = system_automation.get_current_date()
            return RouteResult(reply=f"Today is {d['date']}, {form}.", data={"date": d})

        # --- system vitals ---
        r = await self._match_vitals(low, form)
        if r:
            return r

        # --- media / volume ---
        r = await self._match_volume(low, form)
        if r:
            return r
        r = await self._match_media(low, form)
        if r:
            return r

        # --- weather ---
        m = re.match(r"^(?:what(?:'s| is)|how(?:'s| is)|tell me|show(?: me)?)?\s*(?:the\s+)?(?:weather|temperature|forecast)(?:\s+(?:like\s+)?(?:in|for|at)\s+(.+))?$", low)
        if m:
            return await self._weather_reply((m.group(1) or "").strip(), form)

        # --- camera / voice control ---
        r = await self._match_device_control(low, form)
        if r:
            return r

        # --- memory / reminders / notes / timers ---
        r = await self._match_memory(low, text, form)
        if r:
            return r
        r = await self._match_reminders(low, text, form)
        if r:
            return r
        r = await self._match_notes(low, text, form)
        if r:
            return r
        r = await self._match_timers(low, form)
        if r:
            return r

        # --- unit conversion / calculations ---
        r = self._match_math(low, form)
        if r:
            return r

        # --- web / folders / screenshot / power ---
        r = await self._match_web(low, form)
        if r:
            return r
        r = self._match_screenshot_power(low, form)
        if r:
            return r

        # --- close applications (confirmation required) ---
        m = re.match(r"^(?:close|quit|exit|shut(?: down)?|kill)\s+(.+)$", low)
        if m and not re.match(r"^(the\s+)?(computer|pc|laptop|system|windows|machine)$", m.group(1).strip()):
            query = m.group(1).strip()
            query = re.sub(r"^(?:the\s+)?app(?:lication)?\s+", "", query)
            key, app = app_automation.resolve_app(query)
            if key and app:
                name = app.get("name", key)
                return RouteResult(
                    reply=f"Shall I close {name}, {form}? Say yes to confirm.",
                    pending={"type": "close_app", "params": {"query": key}, "description": f"Close {name}"},
                )

        # --- open applications / websites / folders ---
        r = await self._match_open(low, form)
        if r:
            return r

        # --- help ---
        if low in ("help", "what can you do", "commands", "show commands", "what are your commands"):
            return RouteResult(reply=(
                f"I can open applications, control media and volume, report system vitals, tell you the weather, "
                f"remember facts, set reminders and timers, and answer questions with the local AI model, {form}. "
                f"Try: 'Open Visual Studio Code', 'Remember that my name is Asim', or 'What is the weather in London'."
            ))

        return None

    # ------------------------------------------------------------------ helpers
    def _match_greeting(self, low: str) -> str | None:
        if low in ("are you there", "are you online", "you there", "jarvis are you there"):
            return "Always, {form}. How may I assist you?"
        if low in ("hello", "hi", "hey", "hello jarvis", "hi jarvis", "hey jarvis", "greetings"):
            return "Hello, {form}. How may I assist you?"
        if low in ("good morning", "morning"):
            return "Good morning, {form}. Shall I bring up your schedule and today's weather?"
        if low in ("good afternoon",):
            return "Good afternoon, {form}. How may I assist you?"
        if low in ("good evening",):
            return "Good evening, {form}. How may I assist you?"
        if low in ("thank you", "thanks", "thank you jarvis", "thanks jarvis", "cheers"):
            return "You are most welcome, {form}."
        if low in ("how are you", "how are you doing", "how's it going"):
            return "All systems are operating within normal parameters, {form}. How may I assist you?"
        if low in ("who are you", "what is your name", "what's your name", "introduce yourself"):
            return "I am J.A.R.V.I.S. - Just A Rather Very Intelligent System. Your local AI assistant, {form}."
        return None

    async def _match_vitals(self, low: str, form: str) -> RouteResult | None:
        if not re.search(
            r"\b(system (status|performance|vitals|health|info)|how is my (system|computer|laptop|pc)|"
            r"show (me )?(the )?vitals|vitals|battery( percentage| level| status)?|"
            r"cpu( usage| load| percent(age)?)?|ram( usage)?|memory usage|disk( usage| space)|uptime|network status)\b",
            low,
        ):
            return None
        # Only trigger on short, direct status questions.
        if len(low.split()) > 12 and "how is my" not in low and "system status" not in low:
            return None
        v = get_vitals()
        b = v["battery"]
        if re.fullmatch(r"(?:what(?:'s| is) (?:the |my )?)?battery(?: percentage| level| status)?", low):
            if not b.get("available"):
                return RouteResult(reply=f"I could not find a battery on this computer, {form}.")
            state = "and charging" if b.get("plugged") else "and running on battery"
            return RouteResult(reply=f"Your battery is at {b['percent']} percent, {form}, {state}.", data={"vitals": v})
        if re.fullmatch(r"(?:what(?:'s| is) (?:the |my )?)?(?:cpu|processor)(?: usage| load| percent(?:age)?)?", low):
            return RouteResult(reply=f"Your processor is operating at {v['cpu_percent']} percent, {form}.")
        if re.fullmatch(r"(?:what(?:'s| is) (?:the |my )?)?(?:ram|memory)(?: usage| percent(?:age)?)?", low):
            return RouteResult(reply=f"Memory usage is currently {v['ram_percent']} percent, {form}.")
        reply = (
            f"Your processor is operating at {v['cpu_percent']} percent, {form}. "
            f"Memory usage is currently {v['ram_percent']} percent. "
        )
        if b.get("available"):
            reply += f"Battery is at {b['percent']} percent and {'charging' if b.get('plugged') else 'on battery'}. "
        reply += f"Disk usage is {v['disk_percent']} percent."
        return RouteResult(reply=reply, data={"vitals": v})

    async def _match_volume(self, low: str, form: str) -> RouteResult | None:
        m = re.match(r"^(?:set|change|turn)?\s*(?:the\s+)?volume(?:\s+to)?\s+(\d{1,3})\s*%?$", low)
        if m:
            level = int(m.group(1))
            res = media_automation.set_volume(level)
            if res.get("success"):
                return RouteResult(reply=f"Volume set to {res.get('percent', level)} percent, {form}.", data={"volume": res})
            return RouteResult(reply=f"I could not set the volume, {form}. {res.get('error', '')}".strip())
        if low in ("mute", "mute volume", "mute the sound", "silence"):
            res = media_automation.media_action("mute")
            return RouteResult(reply=(f"Muted, {form}." if res.get("success") else f"I could not mute the audio, {form}."), data={"volume": res})
        if low in ("unmute", "unmute volume"):
            res = media_automation.set_mute(False)
            return RouteResult(reply=(f"Unmuted, {form}." if res.get("success") else f"I could not unmute the audio, {form}. {res.get('error', '')}".strip()))
        if re.search(r"\b(volume up|increase (the )?volume|turn (the )?volume up|raise (the )?volume|louder|turn it up|volume \+)\b", low):
            res = media_automation.media_action("volume_up")
            return RouteResult(reply=(f"Volume increased, {form}." if res.get("success") else f"I could not change the volume, {form}. {res.get('error', '')}".strip()))
        if re.search(r"\b(volume down|decrease (the )?volume|turn (the )?volume down|lower (the )?volume|quieter|turn it down|volume -)\b", low):
            res = media_automation.media_action("volume_down")
            return RouteResult(reply=(f"Volume decreased, {form}." if res.get("success") else f"I could not change the volume, {form}. {res.get('error', '')}".strip()))
        return None

    async def _match_media(self, low: str, form: str) -> RouteResult | None:
        mapping = [
            (r"^(?:next|skip)(?: (?:track|song|music))?$", "next", "Skipping to the next track, {form}."),
            (r"^(?:previous|last|back)(?: (?:track|song|music))?$", "previous", "Going back to the previous track, {form}."),
            (r"^(?:play(?: music| song)?|resume(?: music| playback)?|continue (?:music|playing))$", "play_pause", "Playing, {form}."),
            (r"^(?:pause(?: music| song| playback)?|stop (?:music| playback))$", "play_pause", "Paused, {form}."),
            (r"^(?:toggle media|play pause|play/pause)$", "play_pause", "Toggled playback, {form}."),
        ]
        for pattern, action, reply in mapping:
            if re.match(pattern, low):
                res = media_automation.media_action(action)
                if res.get("success"):
                    return RouteResult(reply=reply.format(form=form), data={"media": res})
                return RouteResult(reply=f"I could not control media playback, {form}. {res.get('error', '')}".strip())
        return None

    async def _weather_reply(self, location: str, form: str) -> RouteResult:
        try:
            data = await self.ctx.get_weather(location=location or None)
        except Exception as exc:
            return RouteResult(reply=f"I could not retrieve the weather right now, {form}. {exc}")
        unit = "C" if data.get("unit") == "celsius" else "F"
        loc = data.get("location") or "your area"
        temp = data.get("temperature")
        feels = data.get("feels_like")
        reply = f"It is currently {temp} degrees {unit} and {str(data.get('condition', 'unknown')).lower()} in {loc}, {form}."
        if feels is not None and feels != temp:
            reply += f" It feels like {feels} degrees."
        if data.get("humidity") is not None:
            reply += f" Humidity is {data.get('humidity')} percent"
        if data.get("wind_speed") is not None:
            reply += f" with wind at {data.get('wind_speed')} {data.get('wind_unit', 'km/h')}."
        else:
            reply += "."
        if data.get("error"):
            reply += f" ({data['error']})"
        return RouteResult(reply=reply, data={"weather": data})

    async def _match_device_control(self, low: str, form: str) -> RouteResult | None:
        if re.search(r"\b(turn on|enable|start|activate|switch on)\s+(the\s+)?(camera|hand tracking|webcam|gesture control)\b", low):
            res = await self.ctx.set_camera(True)
            if res.get("success"):
                return RouteResult(reply=f"Camera and hand tracking activated, {form}.", data={"camera": res})
            return RouteResult(reply=f"I could not activate the camera, {form}. {res.get('error', '')}".strip())
        if re.search(r"\b(turn off|disable|stop|deactivate|switch off)\s+(the\s+)?(camera|hand tracking|webcam|gesture control)\b", low):
            res = await self.ctx.set_camera(False)
            return RouteResult(reply=(f"Camera deactivated, {form}." if res.get("success") else f"I could not deactivate the camera, {form}. {res.get('error', '')}".strip()), data={"camera": res})
        if re.search(r"\b(enable|turn on|start)\s+(the\s+)?(microphone|voice assistant|listening)\b", low) or low == "listen":
            res = self.ctx.set_microphone(True)
            if res.get("success"):
                return RouteResult(reply=f"Voice assistant enabled, {form}. I am listening.", action="ptt", data={"voice": res})
            return RouteResult(reply=f"I could not enable the microphone, {form}. {res.get('error', '')}".strip())
        if re.search(r"\b(disable|turn off|stop)\s+(the\s+)?(microphone|voice assistant|listening)\b", low):
            res = self.ctx.set_microphone(False)
            return RouteResult(reply=f"Voice assistant disabled, {form}.", data={"voice": res})
        if low in ("go to sleep", "sleep mode", "sleep jarvis"):
            return RouteResult(reply=f"Entering sleep mode, {form}. Say 'Jarvis' or 'wake up' when you need me.", action="sleep")
        if low in ("wake up", "wake up jarvis", "are you awake"):
            return RouteResult(reply=f"I am awake, {form}. How may I assist you?", action="wake")
        return None

    def _guess_category(self, content: str) -> str:
        c = content.lower()
        if re.search(r"\b(prefer|favorite|favourite|like|love|hate|dislike)\b", c):
            return "preference"
        if "project" in c:
            return "project"
        if re.search(r"\b(goal|aim|want to|plan to|dream)\b", c):
            return "goal"
        if re.search(r"\b(birthday|anniversary|wedding|deadline)\b", c):
            return "date"
        return "fact"

    async def _match_memory(self, low: str, text: str, form: str) -> RouteResult | None:
        m = re.match(r"^(?:please\s+)?remember(?:\s+that)?\s+(.+)$", text, re.I)
        if m:
            content = m.group(1).strip().rstrip(".")
            if content and content.lower() not in ("what i said", "this"):
                mem = self.ctx.db.add_memory(content, self._guess_category(content))
                await self.ctx.on_memory_changed()
                return RouteResult(reply=f"I will remember that, {form}.", data={"memory": mem})

        if re.match(r"^(?:what do you remember|what do you know about|recall)(?:\s+about)?(?:\s+(.+))?$", low):
            q = re.match(r"^(?:what do you remember|what do you know about|recall)(?:\s+about)?(?:\s+(.+))?$", low)
            query = (q.group(1) or "").strip(" ?") if q else ""
            query = query.replace("my ", "").replace("me", "").strip() if query else ""
            items = self.ctx.db.list_memories(query=query or None, limit=20)
            if not items:
                return RouteResult(reply=(f"I do not have any saved memories about {query}, {form}." if query
                                          else f"I do not have any saved memories yet, {form}. Say 'Remember that...' to teach me."),
                                  data={"memories": []})
            lines = "; ".join(f"{x['content']}" for x in items[:5])
            return RouteResult(reply=f"Here is what I remember, {form}: {lines}.", data={"memories": items})

        m = re.match(r"^(?:please\s+)?forget(?:\s+that)?\s+(.+)$", low)
        if m:
            query = m.group(1).strip(" ?.")
            items = self.ctx.db.list_memories(query=query, limit=5)
            if not items:
                return RouteResult(reply=f"I could not find a saved memory matching that, {form}.")
            exact = [x for x in items if x["content"].lower().rstrip(".") == query]
            target = exact[0] if exact else items[0]
            return RouteResult(
                reply=f"Shall I delete the memory \"{target['content']}\", {form}? Say yes to confirm.",
                pending={"type": "delete_memory", "params": {"id": target["id"]}, "description": "Delete memory"},
            )
        return None

    async def _match_reminders(self, low: str, text: str, form: str) -> RouteResult | None:
        if re.match(r"^(?:show|list|what are)(?: me)?(?: my)? reminders\??$", low) or low == "my reminders":
            rems = self.ctx.db.list_reminders()
            if not rems:
                return RouteResult(reply=f"You have no pending reminders, {form}.")
            parts = []
            for r in rems[:6]:
                try:
                    dt = datetime.fromisoformat(r["due_at"]).astimezone()
                    when = dt.strftime("%A %d %B at %H:%M")
                except Exception:
                    when = r["due_at"]
                parts.append(f"{r['text']} on {when}")
            return RouteResult(reply=f"You have {len(rems)} reminder{'s' if len(rems) != 1 else ''}, {form}: {'; '.join(parts)}.",
                              data={"reminders": rems})
        m = re.match(r"^(?:please\s+)?(?:set\s+a\s+reminder\s+to|remind\s+me)\s+(.+)$", text, re.I)
        if m:
            parsed = parse_reminder_time(m.group(1))
            if not parsed.get("due_at"):
                return RouteResult(reply=f"I could not read the time for that reminder, {form}. Try 'remind me tomorrow at 5 PM to study'.")
            rem = self.ctx.db.add_reminder(parsed["cleaned"], parsed["due_at"])
            await self.ctx.on_memory_changed()
            dt = datetime.fromisoformat(rem["due_at"]).astimezone()
            return RouteResult(reply=f"Reminder set for {dt.strftime('%A %d %B at %H:%M')}, {form}: {rem['text']}.",
                              data={"reminder": rem})
        return None

    async def _match_notes(self, low: str, text: str, form: str) -> RouteResult | None:
        if re.match(r"^(?:show|list)(?: me)?(?: my)? notes\??$", low):
            notes = self.ctx.db.list_notes()
            if not notes:
                return RouteResult(reply=f"You have no saved notes, {form}.")
            titles = "; ".join(n["title"] for n in notes[:8])
            return RouteResult(reply=f"You have {len(notes)} note{'s' if len(notes) != 1 else ''}, {form}: {titles}.", data={"notes": notes})
        m = re.match(r"^(?:take|make|create|add|write)?\s*a?\s*note(?:\s+(?:that|saying|about))?[:\s]+(.+)$", text, re.I)
        if m:
            content = m.group(1).strip()
            title = content[:60] + ("..." if len(content) > 60 else "")
            note = self.ctx.db.add_note(title, content)
            await self.ctx.on_memory_changed()
            return RouteResult(reply=f"Note saved, {form}.", data={"note": note})
        return None

    async def _match_timers(self, low: str, form: str) -> RouteResult | None:
        if re.match(r"^(?:cancel|stop|clear)\s+(?:all\s+)?timers?\??$", low):
            timers = self.ctx.timers.list()
            for t in timers:
                self.ctx.timers.cancel(t["id"])
            return RouteResult(reply=(f"Cancelled {len(timers)} timer{'s' if len(timers) != 1 else ''}, {form}." if timers
                                      else f"There are no active timers, {form}."))
        m = re.match(r"^(?:set|start|create)\s+(?:a\s+)?timer\s+for\s+(.+)$", low)
        if m:
            spec = m.group(1)
            total = 0
            for n, unit in re.findall(r"(\d+)\s*(hours?|hrs?|h|minutes?|mins?|m|seconds?|secs?|s)\b", spec):
                v = int(n)
                if unit.startswith("h"):
                    total += v * 3600
                elif unit.startswith("m"):
                    total += v * 60
                else:
                    total += v
            if total <= 0:
                return RouteResult(reply=f"Please tell me how long the timer should run, {form}.")
            timer = self.ctx.timers.start(total, "Timer")
            return RouteResult(reply=f"Timer set for {_human_duration(total)}, {form}.", data={"timer": {"id": timer.id, "seconds": total}})
        return None

    def _match_math(self, low: str, form: str) -> RouteResult | None:
        m = re.match(r"^(?:convert\s+)?(-?\d+(?:\.\d+)?)\s*([a-z]+)\s+(?:to|in|into)\s+([a-z]+)$", low)
        if m:
            res = convert_units(float(m.group(1)), m.group(2), m.group(3))
            if res:
                return RouteResult(reply=f"{format_number(res['value'])} {res['from']} is {format_number(res['result'])} {res['to']}, {form}.")
        expr = re.sub(r"^(?:what is|what's|calculate|compute|how much is)\s+", "", low).strip(" ?")
        if re.fullmatch(r"[-+*/().\d\s^%]+", expr) and any(c in expr for c in "+-*/^%"):
            val = calculate(expr)
            if val is not None:
                return RouteResult(reply=f"That is {format_number(val)}, {form}.")
        return None

    async def _match_web(self, low: str, form: str) -> RouteResult | None:
        m = re.match(r"^(?:search(?: the web)?(?: for)?|google|look up)\s+(.+)$", low)
        if m:
            res = system_automation.search_web(m.group(1))
            if res.get("success"):
                return RouteResult(reply=f"Searching the web for {m.group(1)}, {form}.", data={"web": res})
            return RouteResult(reply=f"I could not open the browser, {form}. {res.get('error', '')}".strip())
        m = re.match(r"^(?:go to|visit|open)\s+((?:https?://)?[\w.-]+\.[a-z]{2,}(?:/\S*)?)$", low)
        if m:
            res = system_automation.open_website(m.group(1))
            if res.get("success"):
                return RouteResult(reply=f"Opening {m.group(1)}, {form}.", data={"web": res})
            return RouteResult(reply=f"I could not open that website, {form}. {res.get('error', '')}".strip())
        m = re.match(r"^open\s+(?:the\s+)?(.+?)\s+folder$", low)
        if m and m.group(1).strip() in KNOWN_FOLDERS:
            res = system_automation.open_folder(m.group(1).strip())
            return RouteResult(reply=(f"Opening your {m.group(1).strip()} folder, {form}." if res.get("success")
                                      else f"I could not open that folder, {form}. {res.get('error', '')}".strip()), data={"folder": res})
        if low in ("open my computer", "open file explorer", "open explorer"):
            res = app_automation.launch_application("file explorer")
            return RouteResult(reply=(f"Opening File Explorer, {form}." if res.get("success")
                                      else f"I could not open File Explorer, {form}. {res.get('error', '')}".strip()), data={"app": res})
        for site, url in KNOWN_WEBSITES.items():
            if re.fullmatch(rf"(?:open|launch)\s+{re.escape(site)}", low):
                res = system_automation.open_website(url)
                return RouteResult(reply=(f"Opening {site.title()}, {form}." if res.get("success")
                                          else f"I could not open {site}, {form}. {res.get('error', '')}".strip()), data={"web": res})
        return None

    def _match_screenshot_power(self, low: str, form: str) -> RouteResult | None:
        if low in ("take a screenshot", "screenshot", "capture the screen", "take screenshot"):
            return RouteResult(reply=f"Shall I capture your screen, {form}? Say yes to confirm.",
                              pending={"type": "screenshot", "params": {}, "description": "Capture the screen"})
        power_map = [
            (r"^(?:lock|lock the|lock my)\s*(?:computer|pc|laptop|screen|system)$", "lock", "lock your computer"),
            (r"^(?:sleep|hibernate)\s*(?:the|my)?\s*(?:computer|pc|laptop|system)$", "sleep", "put your computer to sleep"),
            (r"^(?:restart|reboot)\s*(?:the|my)?\s*(?:computer|pc|laptop|system)$", "restart", "restart your computer"),
            (r"^(?:shut ?down|power off|turn off|shutdown)\s*(?:the|my)?\s*(?:computer|pc|laptop|system)$", "shutdown", "shut down your computer"),
        ]
        for pattern, action, desc in power_map:
            if re.match(pattern, low):
                return RouteResult(
                    reply=f"Shall I {desc}, {form}? Say yes to confirm.",
                    pending={"type": "power", "params": {"action": action}, "description": desc.capitalize()},
                )
        return None

    async def _match_open(self, low: str, form: str) -> RouteResult | None:
        m = re.match(r"^(?:open|launch|start|run)\s+(?:the\s+)?(.+)$", low)
        if not m:
            return None
        query = m.group(1).strip()
        if query.startswith(("a ", "an ", "the ", "my ")):
            return None
        key, app = app_automation.resolve_app(query)
        if key and app:
            res = await self.ctx.tool_executor.execute("open_application", {"application": query})
            if res.get("success"):
                return RouteResult(reply=f"Opening {res.get('app', app.get('name', key))}, {form}.", data={"app": res})
            return RouteResult(reply=f"I could not open {app.get('name', key)}, {form}. {res.get('error', '')}".strip())
        return None

    async def execute_pending(self, pending: dict[str, Any]) -> RouteResult:
        form = self.form()
        ptype = pending.get("type")
        params = pending.get("params") or {}
        if ptype == "close_app":
            res = await self.ctx.tool_executor.execute("close_application", {"application": params.get("query", "")})
            if res.get("success"):
                return RouteResult(reply=f"Closed {res.get('app', 'the application')}, {form}.", data={"app": res})
            return RouteResult(reply=f"I could not close it, {form}. {res.get('error', '')}".strip())
        if ptype == "delete_memory":
            res = await self.ctx.tool_executor.execute("delete_memory", {"id": params.get("id")})
            if res.get("success"):
                return RouteResult(reply=f"Deleted that memory, {form}.", data={"memory": res})
            return RouteResult(reply=f"I could not delete that memory, {form}. {res.get('error', '')}".strip())
        if ptype == "screenshot":
            res = system_automation.take_screenshot(save=True)
            if res.get("success"):
                return RouteResult(reply=f"Screenshot saved, {form}.", data={"screenshot": {"path": res.get("path")}})
            return RouteResult(reply=f"I could not capture the screen, {form}. {res.get('error', '')}".strip())
        if ptype == "power":
            res = system_automation.power_action(params.get("action", ""), confirmed=True)
            if res.get("success"):
                return RouteResult(reply=f"{pending.get('description', 'Action')} confirmed, {form}.")
            return RouteResult(reply=f"I could not complete that action, {form}. {res.get('error', '')}".strip())
        return RouteResult(reply=f"I am not sure how to do that, {form}.")


def _human_duration(seconds: int) -> str:
    h, rem = divmod(int(seconds), 3600)
    m, s = divmod(rem, 60)
    parts = []
    if h:
        parts.append(f"{h} hour{'s' if h != 1 else ''}")
    if m:
        parts.append(f"{m} minute{'s' if m != 1 else ''}")
    if s:
        parts.append(f"{s} second{'s' if s != 1 else ''}")
    return " ".join(parts) or "0 seconds"
