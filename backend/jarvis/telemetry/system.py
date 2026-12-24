"""Real system telemetry via psutil. No simulated values."""

from __future__ import annotations

import platform
import socket
import subprocess
import sys
import time
from typing import Any

import psutil

_BOOT_TIME = psutil.boot_time()
_GPU_CACHE: dict[str, Any] = {"ts": 0.0, "value": None}


def get_vitals() -> dict[str, Any]:
    cpu = psutil.cpu_percent(interval=None)
    mem = psutil.virtual_memory()
    disk = psutil.disk_usage("/" if sys.platform != "win32" else "C:\\")
    battery = None
    try:
        b = psutil.sensors_battery()
        if b is not None:
            battery = {
                "percent": round(float(b.percent), 1),
                "plugged": bool(b.power_plugged),
                "available": True,
            }
    except Exception:
        battery = None
    if battery is None:
        battery = {"percent": None, "plugged": None, "available": False}

    temps = None
    try:
        t = psutil.sensors_temperatures() if hasattr(psutil, "sensors_temperatures") else None
        if t:
            for key in ("coretemp", "k10temp", "cpu_thermal", "acpitz", "cpu-thermal"):
                if key in t and t[key]:
                    temps = round(float(t[key][0].current), 1)
                    break
    except Exception:
        temps = None

    net = _network_status()
    return {
        "cpu_percent": round(float(cpu), 1),
        "cpu_cores": psutil.cpu_count(logical=True) or 0,
        "cpu_freq_mhz": _cpu_freq(),
        "ram_percent": round(float(mem.percent), 1),
        "ram_used_gb": round(mem.used / (1024 ** 3), 2),
        "ram_total_gb": round(mem.total / (1024 ** 3), 2),
        "disk_percent": round(float(disk.percent), 1),
        "disk_free_gb": round(disk.free / (1024 ** 3), 2),
        "disk_total_gb": round(disk.total / (1024 ** 3), 2),
        "battery": battery,
        "cpu_temp_c": temps,
        "gpu_percent": _gpu_percent(),
        "uptime_seconds": int(time.time() - _BOOT_TIME),
        "network": net,
        "timestamp": time.time(),
        "platform": platform.system(),
        "platform_release": platform.release(),
        "hostname": socket.gethostname(),
        "process_memory_mb": round(psutil.Process().memory_info().rss / (1024 ** 2), 1),
    }


def _cpu_freq() -> float | None:
    try:
        f = psutil.cpu_freq()
        return round(float(f.current), 0) if f else None
    except Exception:
        return None


def _gpu_percent() -> float | None:
    """Optional NVIDIA GPU utilization (nvidia-smi). Cached for 2 seconds."""
    now = time.time()
    if now - float(_GPU_CACHE["ts"]) < 2.0:
        return _GPU_CACHE["value"]
    _GPU_CACHE["ts"] = now
    value = None
    try:
        flags = 0x08000000 if sys.platform == "win32" else 0  # CREATE_NO_WINDOW
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=1.5, creationflags=flags,
        )
        if out.returncode == 0 and out.stdout.strip():
            value = round(float(out.stdout.strip().splitlines()[0]), 1)
    except Exception:
        value = None
    _GPU_CACHE["value"] = value
    return value


def _network_status() -> dict[str, Any]:
    try:
        counters = psutil.net_if_stats()
        active = any(st.isup for name, st in counters.items() if not name.lower().startswith("lo"))
        return {"connected": bool(active)}
    except Exception:
        return {"connected": False}


def static_info() -> dict[str, Any]:
    mem = psutil.virtual_memory()
    disk = psutil.disk_usage("/" if sys.platform != "win32" else "C:\\")
    return {
        "os": platform.platform(),
        "architecture": platform.machine(),
        "cpu": platform.processor() or "unknown",
        "cpu_cores": psutil.cpu_count(logical=True) or 0,
        "ram_total_gb": round(mem.total / (1024 ** 3), 2),
        "disk_free_gb": round(disk.free / (1024 ** 3), 2),
        "python": platform.python_version(),
    }


def hardware_profile() -> dict[str, Any]:
    """Summary used by the first-run wizard to recommend models and quality."""
    info = static_info()
    ram = info["ram_total_gb"]
    if ram < 10:
        tier, recommended = "entry", "qwen3.5:4b (4-bit quantized)"
    elif ram < 24:
        tier, recommended = "mainstream", "qwen3.5:4b"
    else:
        tier, recommended = "high", "qwen3.5:4b"
    gpu = _gpu_percent() is not None
    return {
        **info,
        "tier": tier,
        "recommended_model": recommended,
        "nvidia_gpu_detected": gpu,
        "disk_ok": info["disk_free_gb"] > 8,
        "ram_ok": ram >= 7.5,
    }
