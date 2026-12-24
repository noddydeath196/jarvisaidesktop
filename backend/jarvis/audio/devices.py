"""Microphone and speaker discovery via sounddevice (lazy import)."""

from __future__ import annotations

from typing import Any


def _sd():
    """Return (module, error). Distinguishes a missing package from a missing PortAudio library."""
    try:
        import sounddevice as sd  # type: ignore
        return sd, None
    except ModuleNotFoundError as exc:
        return None, f"The audio library 'sounddevice' is not installed ({exc}). Reinstall or repair JARVIS."
    except Exception as exc:
        return None, f"PortAudio (the system audio library) could not be loaded: {exc}. Reinstall JARVIS or install the audio driver."


def audio_available() -> bool:
    sd, _err = _sd()
    return sd is not None


def list_devices() -> dict[str, Any]:
    sd, err = _sd()
    if sd is None:
        return {"available": False, "error": err, "inputs": [], "outputs": []}
    inputs: list[dict[str, Any]] = []
    outputs: list[dict[str, Any]] = []
    try:
        devices = sd.query_devices()
        default_in, default_out = sd.default.device if isinstance(sd.default.device, (list, tuple)) else (sd.default.device, sd.default.device)
        hostapis = sd.query_hostapis()
        for idx, d in enumerate(devices):
            host = ""
            try:
                host = hostapis[d.get("hostapi", 0)].get("name", "")
            except Exception:
                pass
            item = {
                "index": idx,
                "name": d.get("name", f"Device {idx}"),
                "max_input_channels": d.get("max_input_channels", 0),
                "max_output_channels": d.get("max_output_channels", 0),
                "default_samplerate": d.get("default_samplerate"),
                "hostapi": host,
            }
            if d.get("max_input_channels", 0) > 0:
                item["default"] = idx == default_in
                inputs.append(item)
            if d.get("max_output_channels", 0) > 0:
                item["default"] = idx == default_out
                outputs.append(item)
        return {"available": True, "inputs": inputs, "outputs": outputs,
                "default_input": default_in, "default_output": default_out}
    except Exception as exc:
        return {"available": False, "error": f"Audio device query failed: {exc}", "inputs": [], "outputs": []}
