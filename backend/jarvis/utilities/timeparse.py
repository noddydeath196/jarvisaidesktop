"""Natural-language time parsing for reminders."""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Any


def _to_24h(hour: int, minute: int, ampm: str | None) -> tuple[int, int]:
    if ampm:
        ampm = ampm.lower().replace(".", "")
        hour = hour % 12
        if ampm == "pm":
            hour += 12
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError("Invalid time")
    return hour, minute


def _time_from_str(s: str) -> tuple[int, int] | None:
    s = s.strip().lower()
    m = re.match(r"^(\d{1,2})(?::(\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)?$", s)
    if not m:
        return None
    try:
        return _to_24h(int(m.group(1)), int(m.group(2) or 0), m.group(3))
    except ValueError:
        return None


def parse_reminder_time(text: str, now: datetime | None = None) -> dict[str, Any]:
    """Parse phrases like 'tomorrow at 5 PM', 'in 10 minutes', 'today at 18:30'.

    Returns {"due_at": iso|None, "cleaned": text_without_time, "repeat": ...}
    """
    now = now or datetime.now().astimezone()
    raw = text.strip()
    working = raw
    due: datetime | None = None
    repeat = None

    m = re.search(r"\bin\s+(\d+)\s*(seconds?|secs?|minutes?|mins?|hours?|hrs?|days?)\b", working, re.I)
    if m:
        n = int(m.group(1))
        unit = m.group(2).lower()
        if unit.startswith("sec"):
            due = now + timedelta(seconds=n)
        elif unit.startswith("min"):
            due = now + timedelta(minutes=n)
        elif unit.startswith("h"):
            due = now + timedelta(hours=n)
        else:
            due = now + timedelta(days=n)
        working = (working[:m.start()] + working[m.end():]).strip()

    if due is None:
        day_offset = None
        m_day = re.search(r"\b(today|tomorrow|tonight)\b", working, re.I)
        if m_day:
            word = m_day.group(1).lower()
            day_offset = 0 if word in ("today", "tonight") else 1
            working = (working[:m_day.start()] + working[m_day.end():]).strip()
            if word == "tonight":
                # "tonight" without explicit time means 20:00
                pass
        m_wd = re.search(r"\b(next|this)?\s*(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", working, re.I)
        if m_wd:
            days = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
            target = days.index(m_wd.group(2).lower())
            delta = (target - now.weekday()) % 7
            if delta == 0 or (m_wd.group(1) or "").lower() == "next":
                delta = delta + 7 if delta != 0 else 7
            day_offset = delta
            working = (working[:m_wd.start()] + working[m_wd.end():]).strip()

        m_at = re.search(r"\b(?:at|by|around)\s+(\d{1,2}(?::\d{2})?\s*(?:am|pm|a\.m\.|p\.m\.)?)", working, re.I)
        if not m_at:
            m_at = re.search(r"\b(\d{1,2}\s*(?:am|pm))\b", working, re.I)
        if m_at:
            tm = _time_from_str(m_at.group(1))
            if tm is None:
                return {"due_at": None, "cleaned": raw, "error": "I could not read that time."}
            hour, minute = tm
            base = now
            if day_offset is not None:
                base = now + timedelta(days=day_offset)
            elif (hour, minute) <= (now.hour, now.minute) or (hour, minute) == (0, 0) and now.hour >= 22:
                base = now + timedelta(days=1)
            due = base.replace(hour=hour, minute=minute, second=0, microsecond=0)
            working = (working[:m_at.start()] + working[m_at.end():]).strip()
        elif day_offset is not None:
            base = (now + timedelta(days=day_offset))
            hour = 20 if re.search(r"\btonight\b", raw, re.I) else 9
            if day_offset == 0:
                hour = max(now.hour + 1, 9)
                if hour > 23:
                    base = base + timedelta(days=1)
                    hour = 9
            due = base.replace(hour=hour, minute=0, second=0, microsecond=0)
        elif re.search(r"\btonight\b", working, re.I):
            due = now.replace(hour=20, minute=0, second=0, microsecond=0)
            if due <= now:
                due = due + timedelta(days=1)
            working = re.sub(r"\btonight\b", "", working, flags=re.I).strip()

    if re.search(r"\b(every\s+day|daily)\b", raw, re.I):
        repeat = "daily"

    working = re.sub(r"\b(remind\s+me|reminder|set\s+a\s+reminder|please)\b", "", working, flags=re.I)
    working = re.sub(r"^\s*(to|that|about|for)\b", "", working, flags=re.I).strip(" ,.-")
    working = re.sub(r"\s{2,}", " ", working).strip()
    return {
        "due_at": due.isoformat(timespec="seconds") if due else None,
        "cleaned": working or raw,
        "repeat": repeat,
        "error": None if due else "I could not read that time.",
    }
