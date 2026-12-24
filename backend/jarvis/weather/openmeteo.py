"""Live weather from Open-Meteo (no API key required), with local cache."""

from __future__ import annotations

import json
import time
from typing import Any

import httpx

from ..configuration.paths import cache_dir

GEO_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
CACHE_TTL_SECONDS = 600

WMO_CODES: dict[int, tuple[str, str]] = {
    0: ("Clear sky", "clear"), 1: ("Mainly clear", "clear"), 2: ("Partly cloudy", "cloudy"),
    3: ("Overcast", "cloudy"), 45: ("Fog", "fog"), 48: ("Depositing rime fog", "fog"),
    51: ("Light drizzle", "rain"), 53: ("Moderate drizzle", "rain"), 55: ("Dense drizzle", "rain"),
    56: ("Light freezing drizzle", "rain"), 57: ("Dense freezing drizzle", "rain"),
    61: ("Slight rain", "rain"), 63: ("Moderate rain", "rain"), 65: ("Heavy rain", "rain"),
    66: ("Light freezing rain", "rain"), 67: ("Heavy freezing rain", "rain"),
    71: ("Slight snow", "snow"), 73: ("Moderate snow", "snow"), 75: ("Heavy snow", "snow"),
    77: ("Snow grains", "snow"), 80: ("Slight rain showers", "rain"), 81: ("Moderate rain showers", "rain"),
    82: ("Violent rain showers", "rain"), 85: ("Slight snow showers", "snow"), 86: ("Heavy snow showers", "snow"),
    95: ("Thunderstorm", "storm"), 96: ("Thunderstorm with hail", "storm"), 99: ("Thunderstorm with heavy hail", "storm"),
}

CITY_FALLBACKS = [
    {"name": "London", "country": "United Kingdom", "latitude": 51.5072, "longitude": -0.1276, "timezone": "Europe/London"},
    {"name": "New York", "country": "United States", "latitude": 40.7128, "longitude": -74.0060, "timezone": "America/New_York"},
    {"name": "Karachi", "country": "Pakistan", "latitude": 24.8607, "longitude": 67.0011, "timezone": "Asia/Karachi"},
    {"name": "Dubai", "country": "United Arab Emirates", "latitude": 25.2048, "longitude": 55.2708, "timezone": "Asia/Dubai"},
    {"name": "Tokyo", "country": "Japan", "latitude": 35.6762, "longitude": 139.6503, "timezone": "Asia/Tokyo"},
    {"name": "Sydney", "country": "Australia", "latitude": -33.8688, "longitude": 151.2093, "timezone": "Australia/Sydney"},
    {"name": "Paris", "country": "France", "latitude": 48.8566, "longitude": 2.3522, "timezone": "Europe/Paris"},
    {"name": "Berlin", "country": "Germany", "latitude": 52.52, "longitude": 13.405, "timezone": "Europe/Berlin"},
]


def describe_code(code: int | None) -> tuple[str, str]:
    if code is None:
        return ("Unknown", "unknown")
    return WMO_CODES.get(int(code), ("Unknown", "unknown"))


def _cache_file() -> str:
    return str(cache_dir() / "weather_cache.json")


def _load_cache() -> dict[str, Any] | None:
    try:
        with open(_cache_file(), "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _write_cache(data: dict[str, Any]) -> None:
    try:
        with open(_cache_file(), "w", encoding="utf-8") as f:
            json.dump(data, f)
    except Exception:
        pass


async def search_cities(query: str, count: int = 6) -> list[dict[str, Any]]:
    query = (query or "").strip()
    if not query:
        return list(CITY_FALLBACKS)
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            r = await client.get(GEO_URL, params={"name": query, "count": count, "language": "en", "format": "json"})
            r.raise_for_status()
            results = r.json().get("results") or []
        out = []
        for item in results:
            out.append({
                "name": item.get("name"),
                "country": item.get("country") or item.get("admin1") or "",
                "admin1": item.get("admin1") or "",
                "latitude": item.get("latitude"),
                "longitude": item.get("longitude"),
                "timezone": item.get("timezone") or "auto",
            })
        if out:
            return out
    except Exception:
        pass
    q = query.lower()
    matches = [c for c in CITY_FALLBACKS if q in c["name"].lower() or q in c["country"].lower()]
    return matches or [c for c in CITY_FALLBACKS if c["name"].lower() == q] or list(CITY_FALLBACKS)


async def fetch_weather(latitude: float, longitude: float, location_name: str = "",
                        unit: str = "celsius", force: bool = False) -> dict[str, Any]:
    cached = _load_cache()
    key = (round(float(latitude), 3), round(float(longitude), 3), unit)
    if (not force and cached and cached.get("key") == list(key)
            and time.time() - float(cached.get("fetched_at", 0)) < CACHE_TTL_SECONDS):
        return {**cached["data"], "cached": True}

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": "temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m,is_day",
        "hourly": "temperature_2m,weather_code,precipitation_probability",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        "timezone": "auto",
        "forecast_days": 7,
        "wind_speed_unit": "kmh",
    }
    if unit == "fahrenheit":
        params["temperature_unit"] = "fahrenheit"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            r = await client.get(FORECAST_URL, params=params)
            r.raise_for_status()
            raw = r.json()
        data = _normalise(raw, location_name, unit)
        _write_cache({"key": list(key), "fetched_at": time.time(), "data": data})
        return {**data, "cached": False}
    except Exception as exc:
        if cached and cached.get("data"):
            stale = cached["data"]
            return {**stale, "cached": True, "stale": True, "error": f"Offline - showing cached weather ({type(exc).__name__})"}
        raise WeatherUnavailable(str(exc)) from exc


class WeatherUnavailable(RuntimeError):
    pass


def _normalise(raw: dict[str, Any], location_name: str, unit: str) -> dict[str, Any]:
    cur = raw.get("current") or {}
    desc, icon = describe_code(cur.get("weather_code"))
    hourly = raw.get("hourly") or {}
    daily = raw.get("daily") or {}
    times = hourly.get("time") or []
    now_prefix = str(cur.get("time", ""))[:13]
    start = 0
    for i, t in enumerate(times):
        if str(t)[:13] >= now_prefix:
            start = i
            break
    hourly_out = []
    for i in range(start, min(start + 12, len(times))):
        code = (hourly.get("weather_code") or [None] * len(times))[i]
        hdesc, hicon = describe_code(code)
        hourly_out.append({
            "time": times[i],
            "temp": (hourly.get("temperature_2m") or [None] * len(times))[i],
            "code": code,
            "condition": hdesc,
            "icon": hicon,
            "precip_prob": (hourly.get("precipitation_probability") or [None] * len(times))[i],
        })
    days = daily.get("time") or []
    daily_out = []
    for i in range(min(7, len(days))):
        code = (daily.get("weather_code") or [None] * len(days))[i]
        ddesc, dicon = describe_code(code)
        daily_out.append({
            "date": days[i],
            "code": code,
            "condition": ddesc,
            "icon": dicon,
            "temp_max": (daily.get("temperature_2m_max") or [None] * len(days))[i],
            "temp_min": (daily.get("temperature_2m_min") or [None] * len(days))[i],
            "precip_prob": (daily.get("precipitation_probability_max") or [None] * len(days))[i],
        })
    return {
        "location": location_name or "",
        "latitude": raw.get("latitude"),
        "longitude": raw.get("longitude"),
        "timezone": raw.get("timezone") or "",
        "unit": unit,
        "temperature": cur.get("temperature_2m"),
        "feels_like": cur.get("apparent_temperature"),
        "humidity": cur.get("relative_humidity_2m"),
        "wind_speed": cur.get("wind_speed_10m"),
        "wind_unit": "km/h",
        "is_day": bool(cur.get("is_day", 1)),
        "code": cur.get("weather_code"),
        "condition": desc,
        "icon": icon,
        "observed_at": cur.get("time"),
        "hourly": hourly_out,
        "daily": daily_out,
        "fetched_at": time.time(),
    }
