"""Gesture classification tests using synthetic 21-point hand landmarks."""

from jarvis.vision.gestures import GestureEngine, classify_hand


def _hand(thumb_ext=False, fingers=(False, False, False, False)):
    """Build 21 landmarks with configurable extended fingers."""
    pts = [(0.0, 0.0, 0.0)] * 21
    pts[0] = (0.5, 0.95, 0.0)          # wrist
    # palm / MCP joints
    pts[1] = (0.42, 0.85, 0.0)         # thumb CMC
    pts[2] = (0.35, 0.78, 0.0)         # thumb MCP
    pts[3] = (0.30, 0.72, 0.0)         # thumb IP
    pts[4] = (0.24, 0.66, 0.0) if thumb_ext else (0.38, 0.80, 0.0)  # thumb TIP
    mcp_x = [0.42, 0.50, 0.58, 0.66]
    names = ["index", "middle", "ring", "pinky"]
    for i, name in enumerate(names):
        base_x = mcp_x[i]
        mcp = 5 + i * 4 if name != "pinky" else 17
        pts[mcp] = (base_x, 0.60, 0.0)
        ext = fingers[i]
        tip_y = 0.20 if ext else 0.62
        pip_y = 0.40 if ext else 0.52
        pts[mcp + 1] = (base_x, pip_y, 0.0)
        pts[mcp + 2] = (base_x, (pip_y + tip_y) / 2, 0.0)
        pts[mcp + 3] = (base_x, tip_y, 0.0)
    # Joint layout: index 5-8, middle 9-12, ring 13-16, pinky 17-20
    return pts


def test_open_palm():
    r = classify_hand(_hand(True, (True, True, True, True)))
    assert r["gesture"] == "open_palm"
    assert r["confidence"] > 0.6


def test_fist():
    r = classify_hand(_hand(False, (False, False, False, False)))
    assert r["gesture"] == "fist"


def test_victory():
    r = classify_hand(_hand(False, (True, True, False, False)))
    assert r["gesture"] == "victory"


def test_thumbs_up():
    pts = _hand(True, (False, False, False, False))
    pts[4] = (0.45, 0.15, 0.0)  # thumb above wrist
    r = classify_hand(pts)
    assert r["gesture"] == "thumbs_up"


def test_pinch():
    pts = _hand(False, (False, False, False, False))
    # Move thumb tip and index tip close together
    pts[4] = (0.50, 0.55, 0.0)
    pts[8] = (0.51, 0.56, 0.0)
    pts[6] = (0.50, 0.58, 0.0)
    pts[7] = (0.50, 0.56, 0.0)
    r = classify_hand(pts)
    assert r["gesture"] == "pinch"
    assert r["pinch"] < 0.32


def test_engine_debounces_and_emits_discrete():
    eng = GestureEngine()
    open_hand = {"landmarks": _hand(True, (True, True, True, True)), "handedness": "Right"}
    ev1 = eng.update([open_hand], now=100.0)
    ev2 = eng.update([open_hand], now=100.1)
    assert any(e["gesture"] == "open_palm" and e["action"] == "activate_gesture_interaction" for e in ev2)
    # Cooldown blocks a second activation
    ev3 = eng.update([open_hand], now=100.5)
    assert not any(e["gesture"] == "open_palm" for e in ev3)
    # After cooldown it can fire again
    ev4 = eng.update([open_hand], now=104.0)
    assert any(e["gesture"] == "open_palm" for e in ev4)


def test_engine_swipe_and_pinch_drag():
    eng = GestureEngine()
    fist = {"landmarks": _hand(False, (False, False, False, False)), "handedness": "Right"}
    # Move the palm across the frame for a swipe
    events = []
    for i in range(12):
        lm = _hand(False, (False, False, False, False))
        dx = -0.25 + i * 0.04
        lm = [(x + dx, y, z) for (x, y, z) in lm]
        events += eng.update([{"landmarks": lm, "handedness": "Right"}], now=200.0 + i * 0.05)
    assert any(e["gesture"] in ("swipe_left", "swipe_right") for e in events)


def test_engine_pinch_drag_emits_rotation():
    eng = GestureEngine()
    base = _hand(False, (False, False, False, False))
    base[4] = (0.50, 0.55, 0.0)
    base[8] = (0.51, 0.56, 0.0)
    base[6] = (0.50, 0.58, 0.0)
    base[7] = (0.50, 0.56, 0.0)
    eng.update([{"landmarks": base, "handedness": "Right"}], now=300.0)
    eng.update([{"landmarks": base, "handedness": "Right"}], now=300.05)
    moved = [(x + 0.05, y, z) for (x, y, z) in base]
    eng.update([{"landmarks": moved, "handedness": "Right"}], now=300.1)
    moved2 = [(x + 0.10, y, z) for (x, y, z) in base]
    events = eng.update([{"landmarks": moved2, "handedness": "Right"}], now=300.15)
    assert any(e["action"] == "rotate" for e in events)
