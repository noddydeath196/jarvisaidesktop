"""Allowlisted application discovery and launching."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import psutil

from ..configuration.paths import data_dir

IS_WINDOWS = sys.platform == "win32"

# Allowlist of supported applications. Paths are candidates, not hard requirements.
APP_REGISTRY: dict[str, dict[str, Any]] = {
    "chrome": {"name": "Google Chrome", "aliases": ["chrome", "google chrome", "browser"],
               "exe": ["chrome.exe"], "paths": [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                                                r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"],
               "processes": ["chrome.exe"], "linux": ["google-chrome", "chromium", "chromium-browser"]},
    "edge": {"name": "Microsoft Edge", "aliases": ["edge", "microsoft edge"],
             "exe": ["msedge.exe"], "paths": [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                                              r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"],
             "processes": ["msedge.exe"], "linux": ["microsoft-edge"]},
    "firefox": {"name": "Mozilla Firefox", "aliases": ["firefox", "mozilla firefox"],
                "exe": ["firefox.exe"], "paths": [r"C:\Program Files\Mozilla Firefox\firefox.exe",
                                                  r"C:\Program Files (x86)\Mozilla Firefox\firefox.exe"],
                "processes": ["firefox.exe"], "linux": ["firefox"]},
    "vscode": {"name": "Visual Studio Code", "aliases": ["vs code", "vscode", "visual studio code", "code"],
               "exe": ["Code.exe"],
               "paths": [os.path.expandvars(r"%LOCALAPPDATA%\Programs\Microsoft VS Code\Code.exe"),
                         r"C:\Program Files\Microsoft VS Code\Code.exe"],
               "processes": ["Code.exe"], "linux": ["code"]},
    "windows_terminal": {"name": "Windows Terminal", "aliases": ["terminal", "windows terminal", "wt"],
                         "exe": ["wt.exe"], "paths": [],
                         "processes": ["WindowsTerminal.exe", "wt.exe"], "linux": []},
    "cmd": {"name": "Command Prompt", "aliases": ["command prompt", "cmd", "command prompt"],
            "exe": ["cmd.exe"], "paths": [r"C:\Windows\System32\cmd.exe"],
            "processes": ["cmd.exe"], "linux": []},
    "powershell": {"name": "PowerShell", "aliases": ["powershell", "power shell", "pwsh"],
                   "exe": ["powershell.exe", "pwsh.exe"],
                   "paths": [r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"],
                   "processes": ["powershell.exe", "pwsh.exe"], "linux": ["pwsh"]},
    "spotify": {"name": "Spotify", "aliases": ["spotify"],
                "exe": ["Spotify.exe"],
                "paths": [os.path.expandvars(r"%APPDATA%\Spotify\Spotify.exe"),
                          r"C:\Program Files\Spotify\Spotify.exe"],
                "processes": ["Spotify.exe"], "linux": ["spotify"]},
    "calculator": {"name": "Calculator", "aliases": ["calculator", "calc"],
                   "exe": ["calc.exe"], "paths": [r"C:\Windows\System32\calc.exe"],
                   "processes": ["CalculatorApp.exe", "Calculator.exe", "calc.exe"], "linux": ["gnome-calculator"]},
    "notepad": {"name": "Notepad", "aliases": ["notepad", "note pad"],
                "exe": ["notepad.exe"], "paths": [r"C:\Windows\System32\notepad.exe"],
                "processes": ["notepad.exe"], "linux": ["gedit", "kate"]},
    "explorer": {"name": "File Explorer", "aliases": ["file explorer", "explorer", "files"],
                 "exe": ["explorer.exe"], "paths": [r"C:\Windows\explorer.exe"],
                 "processes": ["explorer.exe"], "linux": ["nautilus", "dolphin", "thunar"]},
    "word": {"name": "Microsoft Word", "aliases": ["word", "microsoft word", "ms word"],
             "exe": ["WINWORD.EXE"], "paths": [], "processes": ["WINWORD.EXE"], "linux": ["libreoffice"]},
    "excel": {"name": "Microsoft Excel", "aliases": ["excel", "microsoft excel", "ms excel"],
              "exe": ["EXCEL.EXE"], "paths": [], "processes": ["EXCEL.EXE"], "linux": ["libreoffice"]},
    "discord": {"name": "Discord", "aliases": ["discord"],
                "exe": ["Discord.exe"], "paths": [os.path.expandvars(r"%LOCALAPPDATA%\Discord\Update.exe")],
                "processes": ["Discord.exe"], "linux": ["discord"]},
    "steam": {"name": "Steam", "aliases": ["steam"],
              "exe": ["steam.exe"], "paths": [r"C:\Program Files (x86)\Steam\steam.exe"],
              "processes": ["steam.exe"], "linux": ["steam"]},
}


def _custom_apps_file() -> Path:
    return data_dir() / "config" / "custom_apps.json"


def load_custom_apps() -> dict[str, dict[str, Any]]:
    try:
        raw = json.loads(_custom_apps_file().read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            return {str(k): v for k, v in raw.items() if isinstance(v, dict) and v.get("name") and v.get("path")}
    except Exception:
        pass
    return {}


def save_custom_apps(apps: dict[str, dict[str, Any]]) -> None:
    path = _custom_apps_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(apps, indent=2), encoding="utf-8")


def add_custom_app(name: str, path: str, aliases: list[str] | None = None) -> dict[str, Any]:
    name = (name or "").strip()
    path = (path or "").strip().strip('"')
    if not name or not path:
        raise ValueError("Name and path are required")
    p = Path(os.path.expandvars(path))
    if not p.exists() or not p.is_file():
        raise ValueError("The path must point to an existing file")
    key = "custom_" + "".join(ch.lower() if ch.isalnum() else "_" for ch in name)[:40].strip("_")
    custom = load_custom_apps()
    custom[key] = {
        "name": name,
        "aliases": [a.lower() for a in (aliases or [])] + [name.lower(), key.replace("_", " ")],
        "paths": [str(p)],
        "processes": [p.name],
        "custom": True,
    }
    save_custom_apps(custom)
    return {"key": key, **custom[key]}


def all_apps() -> dict[str, dict[str, Any]]:
    merged = {k: dict(v) for k, v in APP_REGISTRY.items()}
    merged.update(load_custom_apps())
    return merged


def _start_menu_shortcuts() -> list[Path]:
    if not IS_WINDOWS:
        return []
    roots = [
        Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs",
        Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData")) / "Microsoft" / "Windows" / "Start Menu" / "Programs",
    ]
    found: list[Path] = []
    for root in roots:
        try:
            found.extend(root.rglob("*.lnk"))
        except OSError:
            continue
    return found


def _find_exe(app: dict[str, Any]) -> str | None:
    for candidate in app.get("paths", []):
        if candidate and Path(candidate).exists():
            return candidate
    exes = app.get("exe", [])
    if IS_WINDOWS:
        for exe in exes:
            if exe.lower() in ("cmd.exe", "explorer.exe"):
                w = Path(r"C:\Windows\System32") / exe
                if w.exists():
                    return str(w)
            found = shutil.which(exe)
            if found:
                return found
        # Registry App Paths
        try:
            import winreg
            for exe in exes:
                for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
                    try:
                        with winreg.OpenKey(hive, rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{exe}") as key:
                            val, _ = winreg.QueryValueEx(key, None)
                            if val and Path(str(val).strip('"')).exists():
                                return str(val).strip('"')
                    except OSError:
                        continue
        except Exception:
            pass
        # Start Menu shortcuts matching the application name
        name = app.get("name", "").lower()
        for lnk in _start_menu_shortcuts():
            stem = lnk.stem.lower()
            if name and (stem == name or stem.startswith(name) or name in stem):
                return str(lnk)
    else:
        for exe in app.get("linux", []):
            found = shutil.which(exe)
            if found:
                return found
    return None


def resolve_app(query: str) -> tuple[str | None, dict[str, Any] | None]:
    q = (query or "").strip().lower().replace(".exe", "")
    if not q:
        return None, None
    apps = all_apps()
    for key, app in apps.items():
        names = [key, app.get("name", "").lower()] + [a.lower() for a in app.get("aliases", [])]
        if q in names:
            return key, app
    # Partial match: prefer longest matching alias contained in the query
    best: tuple[int, str | None, dict[str, Any] | None] = (0, None, None)
    for key, app in apps.items():
        names = [key, app.get("name", "").lower()] + [a.lower() for a in app.get("aliases", [])]
        for n in names:
            if len(n) >= 3 and n in q and len(n) > best[0]:
                best = (len(n), key, app)
    return best[1], best[2]


def list_applications() -> list[dict[str, Any]]:
    out = []
    for key, app in all_apps().items():
        target = _find_exe(app)
        out.append({
            "key": key,
            "name": app.get("name", key),
            "available": bool(target),
            "path": target,
            "custom": bool(app.get("custom")),
            "running": any(_process_running(p) for p in app.get("processes", [])),
        })
    return out


def _process_running(name: str) -> bool:
    target = name.lower()
    for p in psutil.process_iter(["name"]):
        try:
            if (p.info.get("name") or "").lower() == target:
                return True
        except Exception:
            continue
    return False


def launch_application(query: str) -> dict[str, Any]:
    key, app = resolve_app(query)
    if not key or not app:
        return {"success": False, "error": f"I could not find an application named '{query}' in the allowlist."}
    target = _find_exe(app)
    if not target:
        return {"success": False, "error": f"{app.get('name', key)} is not installed on this computer."}
    try:
        if IS_WINDOWS:
            if target.lower().endswith(".lnk") or target.lower().endswith(".exe") and "steam" not in target.lower():
                try:
                    os.startfile(target)  # type: ignore[attr-defined]
                except OSError:
                    subprocess.Popen([target], close_fds=True,
                                     creationflags=0x00000008 | 0x00000200)  # DETACHED | NEW_PROCESS_GROUP
            elif target.lower().endswith(".exe"):
                subprocess.Popen([target], close_fds=True,
                                 creationflags=0x00000008 | 0x00000200)
            else:
                os.startfile(target)  # type: ignore[attr-defined]
        else:
            subprocess.Popen([target], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True)
        return {"success": True, "app": app.get("name", key), "key": key, "path": target}
    except Exception as exc:
        return {"success": False, "error": f"Could not launch {app.get('name', key)}: {exc}"}


def close_application(query: str) -> dict[str, Any]:
    key, app = resolve_app(query)
    if not key or not app:
        return {"success": False, "error": f"I could not find an application named '{query}' in the allowlist."}
    procs_names = {p.lower() for p in app.get("processes", [])}
    targets = []
    for p in psutil.process_iter(["name", "pid"]):
        try:
            if (p.info.get("name") or "").lower() in procs_names and p.pid != os.getpid():
                targets.append(p)
        except Exception:
            continue
    if not targets:
        return {"success": False, "error": f"{app.get('name', key)} is not running."}
    closed = 0
    for p in targets:
        try:
            p.terminate()
            closed += 1
        except Exception:
            continue
    try:
        gone, alive = psutil.wait_procs(targets, timeout=3)
        for p in alive:
            try:
                p.kill()
            except Exception:
                pass
    except Exception:
        pass
    return {"success": closed > 0, "app": app.get("name", key), "closed_processes": closed,
            "message": f"Closed {app.get('name', key)} ({closed} process{'es' if closed != 1 else ''})."}
