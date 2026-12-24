"""Windows toast notifications with graceful fallback."""

from __future__ import annotations

import sys


def send_notification(title: str, message: str) -> bool:
    if sys.platform != "win32":
        return False
    try:
        from winotify import Notification  # type: ignore
        toast = Notification(app_id="J.A.R.V.I.S.", title=title, msg=message, duration="short")
        toast.show()
        return True
    except Exception:
        return False
