"""In-process timers and alarms that emit events through a callback."""

from __future__ import annotations

import asyncio
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable


@dataclass
class Timer:
    id: str
    label: str
    seconds: int
    ends_at: float
    created_at: float = field(default_factory=time.time)
    cancelled: bool = False


class TimerManager:
    def __init__(self, on_fire: Callable[[Timer], Awaitable[None]]) -> None:
        self._timers: dict[str, Timer] = {}
        self._handles: dict[str, asyncio.Task[None]] = {}
        self._on_fire = on_fire

    def start(self, seconds: int, label: str = "Timer") -> Timer:
        seconds = max(1, int(seconds))
        timer = Timer(id=uuid.uuid4().hex[:8], label=label, seconds=seconds, ends_at=time.time() + seconds)
        self._timers[timer.id] = timer

        async def run() -> None:
            try:
                await asyncio.sleep(seconds)
                if not timer.cancelled:
                    await self._on_fire(timer)
            except asyncio.CancelledError:
                pass
            finally:
                if not timer.cancelled:
                    self._handles.pop(timer.id, None)

        self._handles[timer.id] = asyncio.create_task(run())
        return timer

    def cancel(self, timer_id: str) -> bool:
        timer = self._timers.get(timer_id)
        if not timer or timer.cancelled:
            return False
        timer.cancelled = True
        handle = self._handles.pop(timer_id, None)
        if handle:
            handle.cancel()
        return True

    def list(self) -> list[dict[str, Any]]:
        now = time.time()
        return [
            {"id": t.id, "label": t.label, "seconds": t.seconds,
             "remaining": max(0, int(round(t.ends_at - now))), "ends_at": t.ends_at}
            for t in self._timers.values() if not t.cancelled and t.ends_at > now - 1
        ]

    def shutdown(self) -> None:
        for handle in list(self._handles.values()):
            handle.cancel()
        self._handles.clear()
