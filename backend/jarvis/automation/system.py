"""System utilities: time, websites, folders, screenshots, power actions."""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import urllib.parse
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import Any

IS_WINDOWS = sys.platform == "win32"
_ALLOWED_URL_SCHEMES = ("http://", "https://")
DESTRUCTIVE_ACTIONS = ("lock", "sleep", "restart", "shutdown")


def get_current_time() -> dict[str, Any]:
    now = datetime.now().astimezone()
    return {"time": now.strftime("%H:%M:%S"), "time_24": now.strftime("%H:%M"),
            "timezone": now.tzname() or "local", "iso": now.isoformat()}


def get_current_date() -> dict[str, Any]:
    now = datetime.now().astimezone()
    return {"date": now.strftime("%A, %d %B %Y"), "day": now.strftime("%A"),
            "iso": now.date().isoformat()}


def open_website(url: str) -> dict[str, Any]:
    url = (url or "").strip()
    if not url:
        return {"success": False, "error": "No URL given."}
    if not url.lower().startswith(_ALLOWED_URL_SCHEMES):
        url = "https://" + url
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return {"success": False, "error": "Only valid http and https links are allowed."}
    try:
        webbrowser.open(url, new=2)
        return {"success": True, "url": url}
    except Exception as exc:
        return {"success": False, "error": f"Could not open browser: {exc}"}


def search_web(query: str) -> dict[str, Any]:
    query = (query or "").strip()
    if not query:
        return {"success": False, "error": "Empty search query."}
    url = "https://www.google.com/search?q=" + urllib.parse.quote_plus(query)
    return open_website(url)


def open_folder(path: str = "") -> dict[str, Any]:
    raw = os.path.expandvars((path or "").strip().strip('"'))
    home = Path.home()
    named = {
        "home": home, "documents": home / "Documents", "downloads": home / "Downloads",
        "desktop": home / "Desktop", "pictures": home / "Pictures", "music": home / "Music",
        "videos": home / "Videos",
    }
    target = named.get(raw.lower(), Path(raw)) if raw else home
    if not target.exists() or not target.is_dir():
        return {"success": False, "error": f"Folder not found: {raw or str(target)}"}
    try:
        if IS_WINDOWS:
            os.startfile(str(target))  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(target)])
        else:
            subprocess.Popen(["xdg-open", str(target)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"success": True, "path": str(target)}
    except Exception as exc:
        return {"success": False, "error": f"Could not open folder: {exc}"}


def take_screenshot(save: bool = True) -> dict[str, Any]:
    """Capture the screen. Requires explicit user authorization at the API layer."""
    from ..configuration.paths import subdir
    import base64
    import io
    try:
        image = None
        if IS_WINDOWS:
            from PIL import ImageGrab
            image = ImageGrab.grab()
        else:
            from PIL import ImageGrab
            image = ImageGrab.grab()
        if image is None:
            return {"success": False, "error": "Screen capture returned no image."}
        buf = io.BytesIO()
        image.save(buf, format="PNG")
        data = buf.getvalue()
        path = ""
        if save:
            ts = datetime.now().strftime("%Y%m%d-%H%M%S")
            p = subdir("screenshots") / f"jarvis-screenshot-{ts}.png"
            p.write_bytes(data)
            path = str(p)
        return {"success": True, "path": path, "size_bytes": len(data),
                "image_base64": base64.b64encode(data).decode("ascii")}
    except Exception as exc:
        return {"success": False, "error": f"Screenshot failed: {exc}"}


def power_action(action: str, confirmed: bool = False) -> dict[str, Any]:
    action = (action or "").strip().lower()
    if action not in DESTRUCTIVE_ACTIONS:
        return {"success": False, "error": "Unknown power action."}
    if not confirmed:
        return {"success": False, "requires_confirmation": True,
                "error": f"{action.capitalize()} requires explicit confirmation."}
    if not IS_WINDOWS:
        return {"success": False, "error": f"{action.capitalize()} is supported on Windows only."}
    try:
        if action == "lock":
            ctypes.windll.user32.LockWorkStation()  # type: ignore[attr-defined]
            return {"success": True, "action": "lock"}
        if action == "sleep":
            subprocess.run(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"], check=False, timeout=10)
            return {"success": True, "action": "sleep"}
        if action == "restart":
            subprocess.run(["shutdown", "/r", "/t", "10", "/c", "JARVIS restart requested"], check=False, timeout=10)
            return {"success": True, "action": "restart", "note": "Windows restarts in 10 seconds. Run 'shutdown /a' to cancel."}
        if action == "shutdown":
            subprocess.run(["shutdown", "/s", "/t", "10", "/c", "JARVIS shutdown requested"], check=False, timeout=10)
            return {"success": True, "action": "shutdown", "note": "Windows shuts down in 10 seconds. Run 'shutdown /a' to cancel."}
    except Exception as exc:
        return {"success": False, "error": f"{action.capitalize()} failed: {exc}"}
    return {"success": False, "error": "Unhandled power action."}
