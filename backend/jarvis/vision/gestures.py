"""Gesture classification and temporal stabilisation for MediaPipe hand landmarks.

Landmarks are 21 points (x, y, z) normalised to the image. Works on plain
Python lists, so it is fully unit-testable without a camera.
"""

from __future__ import annotations

import math
import time
from collections import Counter, deque
from typing import Any

TIP = {"thumb": 4, "index": 8, "middle": 12, "ring": 16, "pinky": 20}
PIP = {"thumb": 3, "index": 6, "middle": 10, "ring": 14, "pinky": 18}
MCP = {"index": 5, "middle": 9, "ring": 13, "pinky": 17}

# Gesture -> action mapping requested by the product specification.
GESTURE_ACTIONS = {
    "open_palm": "activate_gesture_interaction",
    "pinch_drag": "rotate",
    "two_hand_expand": "zoom_in",
    "two_hand_contract": "zoom_out",
    "swipe_left": "previous_panel",
    "swipe_right": "next_panel",
    "thumbs_up": "voice_listen",
    "fist": "sleep_mute",
    "victory": "toggle_media",
}

DISCRETE_GESTURES = {"open_palm", "thumbs_up", "fist", "victory", "swipe_left", "swipe_right"}


def _pt(lm: Any, i: int) -> tuple[float, float, float]:
    if isinstance(lm, dict):
        return float(lm["x"]), float(lm["y"]), float(lm.get("z", 0.0))
    if hasattr(lm, "x"):
        return float(lm.x), float(lm.y), float(getattr(lm, "z", 0.0))
    return float(lm[i][0]), float(lm[i][1]), float(lm[i][2] if len(lm[i]) > 2 else 0.0)


def _dist(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2)


def _dist2(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def classify_hand(landmarks: Any) -> dict[str, Any]:
    """Classify a single hand. Returns gesture, confidence and finger states."""
    pts = [_pt(landmarks, i) for i in range(21)]
    wrist = pts[0]
    scale = max(_dist2(wrist, pts[MCP["middle"]]), 1e-4)

    fingers: dict[str, bool] = {}
    # Four fingers: tip further from the wrist than the PIP joint and above it.
    for name in ("index", "middle", "ring", "pinky"):
        tip, pip, mcp = pts[TIP[name]], pts[PIP[name]], pts[MCP[name]]
        extended = _dist2(tip, wrist) > _dist2(pip, wrist) * 1.12 and tip[1] < mcp[1]
        fingers[name] = bool(extended)
    # Thumb: tip far from the index MCP and away from the palm.
    thumb_tip, thumb_ip, index_mcp = pts[4], pts[3], pts[5]
    fingers["thumb"] = bool(_dist2(thumb_tip, pts[17]) > _dist2(thumb_ip, pts[17]) * 1.12
                            and _dist2(thumb_tip, wrist) > scale * 0.95)

    extended_count = sum(1 for v in fingers.values() if v)
    four_extended = sum(1 for k, v in fingers.items() if k != "thumb" and v)
    pinch = _dist2(pts[4], pts[8]) / scale

    center = (pts[9][0], pts[9][1])
    gesture = "none"
    confidence = 0.0

    if pinch < 0.32 and four_extended in (0, 1) and not fingers["ring"] and not fingers["pinky"]:
        gesture, confidence = "pinch", 1.0 - pinch / 0.32
    elif four_extended >= 4 and fingers["thumb"]:
        gesture, confidence = "open_palm", 0.95
    elif four_extended == 4:
        gesture, confidence = "open_palm", 0.85
    elif fingers["index"] and fingers["middle"] and not fingers["ring"] and not fingers["pinky"]:
        spread = _dist2(pts[8], pts[12]) / scale
        gesture, confidence = ("victory", 0.95) if spread > 0.35 else ("victory", 0.65)
    elif fingers["thumb"] and four_extended == 0 and thumb_tip[1] < wrist[1] - scale * 0.35:
        gesture, confidence = "thumbs_up", 0.92
    elif four_extended == 0 and not fingers["thumb"]:
        gesture, confidence = "fist", 0.95
    elif four_extended == 0 and fingers["thumb"]:
        gesture, confidence = "fist", 0.7

    return {
        "gesture": gesture,
        "confidence": round(float(confidence), 3),
        "fingers": fingers,
        "pinch": round(float(pinch), 3),
        "center": [round(float(center[0]), 4), round(float(center[1]), 4)],
        "pinch_center": [round(float((pts[4][0] + pts[8][0]) / 2), 4), round(float((pts[4][1] + pts[8][1]) / 2), 4)],
        "scale": round(float(scale), 4),
    }


class GestureEngine:
    """Stabilises raw classifications over time, adds swipe detection and cooldowns."""

    def __init__(self, enabled: dict[str, bool] | None = None) -> None:
        self.enabled = {
            "open_palm": True, "pinch_drag": True, "two_hand_zoom": True, "swipe": True,
            "thumbs_up": True, "fist": True, "victory": True,
        }
        if enabled:
            self.enabled.update({k: bool(v) for k, v in enabled.items() if k in self.enabled})
        self._history: dict[str, deque[str]] = {}
        self._last_emit: dict[str, float] = {}
        self._swipe_history: deque[tuple[float, float]] = deque(maxlen=30)
        self._pinch_anchors: dict[str, tuple[float, float]] = {}
        self._zoom_history: deque[float] = deque(maxlen=12)
        self._last_two_ratio: float | None = None
        self.interaction_active = False
        self.cooldown = 1.1
        self.current_gesture = "none"

    def _stable(self, hand_key: str, raw: str, window: int = 3, need: int = 2) -> str:
        hist = self._history.setdefault(hand_key, deque(maxlen=window))
        hist.append(raw)
        counts = Counter(hist)
        label, n = counts.most_common(1)[0]
        return label if n >= need else "none"

    def _can_emit(self, key: str, now: float, cooldown: float | None = None) -> bool:
        last = self._last_emit.get(key, 0.0)
        if now - last >= (cooldown if cooldown is not None else self.cooldown):
            self._last_emit[key] = now
            return True
        return False

    def reset(self) -> None:
        self._history.clear()
        self._swipe_history.clear()
        self._pinch_anchors.clear()
        self._zoom_history.clear()
        self._last_two_ratio = None
        self.interaction_active = False
        self.current_gesture = "none"

    def update(self, hands: list[dict[str, Any]], now: float | None = None) -> list[dict[str, Any]]:
        """hands: [{"landmarks": [...21...], "handedness": "Left"/"Right"}]."""
        now = time.time() if now is None else now
        events: list[dict[str, Any]] = []
        classified: list[dict[str, Any]] = []
        for idx, hand in enumerate(hands or []):
            cls = classify_hand(hand.get("landmarks"))
            key = str(hand.get("handedness") or f"hand{idx}")
            cls["handedness"] = key
            cls["stable_gesture"] = self._stable(key, cls["gesture"])
            classified.append(cls)

        if not classified:
            self.current_gesture = "none"
            self._pinch_anchors.clear()
            self._last_two_ratio = None
            return events

        # ---- two-hand zoom ----
        if len(classified) >= 2 and self.enabled.get("two_hand_zoom", True):
            a, b = classified[0], classified[1]
            scale = max(1e-4, (a["scale"] + b["scale"]) / 2)
            ratio = _dist2((a["center"][0], a["center"][1]), (b["center"][0], b["center"][1])) / scale
            self._zoom_history.append(ratio)
            if self._last_two_ratio is not None:
                delta = ratio - self._last_two_ratio
                if abs(delta) > 0.12:
                    factor = max(0.85, min(1.18, 1.0 + delta * 0.5))
                    gesture = "two_hand_expand" if delta > 0 else "two_hand_contract"
                    events.append({
                        "gesture": gesture, "confidence": min(1.0, abs(delta) / 0.35),
                        "action": GESTURE_ACTIONS[gesture], "factor": round(factor, 4),
                    })
                    self.current_gesture = gesture
            self._last_two_ratio = ratio
        else:
            self._last_two_ratio = None

        # ---- primary hand ----
        primary = classified[0]
        stable = primary["stable_gesture"]
        key = primary["handedness"]
        self.current_gesture = stable if stable != "none" else primary["gesture"]
        conf = primary["confidence"]

        # Swipe detection from palm center motion (only when not pinching).
        cx, cy = primary["center"]
        self._swipe_history.append((now, cx))
        if self.enabled.get("swipe", True) and primary["pinch"] > 0.4:
            recent = [x for (t, x) in self._swipe_history if now - t <= 0.5]
            if len(recent) >= 6:
                dx = recent[-1] - recent[0]
                if abs(dx) > 0.28:
                    gesture = "swipe_right" if dx > 0 else "swipe_left"
                    if self._can_emit(gesture, now, cooldown=1.0):
                        events.append({"gesture": gesture, "confidence": min(1.0, abs(dx) / 0.5),
                                       "action": GESTURE_ACTIONS[gesture], "hand": key})
                        self._swipe_history.clear()

        if stable == "pinch" and self.enabled.get("pinch_drag", True):
            px, py = primary["pinch_center"]
            anchor = self._pinch_anchors.get(key)
            if anchor is None:
                self._pinch_anchors[key] = (px, py)
            else:
                dx, dy = px - anchor[0], py - anchor[1]
                if abs(dx) + abs(dy) > 0.0008:
                    self._pinch_anchors[key] = (px, py)
                    events.append({
                        "gesture": "pinch_drag", "confidence": conf,
                        "action": "rotate", "dx": round(dx, 4), "dy": round(dy, 4), "hand": key,
                    })
        else:
            self._pinch_anchors.pop(key, None)

        if stable in ("open_palm", "thumbs_up", "fist", "victory"):
            if self.enabled.get(stable, True):
                if stable == "open_palm":
                    if stable != self.current_gesture or True:
                        pass
                cooldown = 2.5 if stable == "open_palm" else 1.2
                if self._can_emit(stable, now, cooldown=cooldown):
                    events.append({
                        "gesture": stable, "confidence": conf,
                        "action": GESTURE_ACTIONS[stable], "hand": key,
                    })
                    if stable == "open_palm":
                        self.interaction_active = True

        return events
