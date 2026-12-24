"""Safe calculator and unit conversion (AST based, no eval)."""

from __future__ import annotations

import ast
import math
import operator
import re
from typing import Any, Callable

_BIN: dict[type, Callable[[float, float], float]] = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY: dict[type, Callable[[float], float]] = {ast.UAdd: operator.pos, ast.USub: operator.neg}
_FUNCS: dict[str, Callable[..., float]] = {
    "sqrt": math.sqrt, "sin": math.sin, "cos": math.cos, "tan": math.tan,
    "log": math.log, "log10": math.log10, "abs": abs, "round": round,
    "floor": math.floor, "ceil": math.ceil, "exp": math.exp,
}
_CONSTS = {"pi": math.pi, "e": math.e, "tau": math.tau}
_PREFIX = re.compile(r"^(?:what\s+is|what's|calculate|compute|evaluate|how\s+much\s+is)\s+", re.I)


def _eval_node(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return float(node.value)
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN:
        left, right = _eval_node(node.left), _eval_node(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 10000:
            raise ValueError("Exponent too large")
        result = _BIN[type(node.op)](left, right)
        if abs(result) > 1e300 or isinstance(result, complex):
            raise ValueError("Result out of range")
        return result
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
        return _UNARY[type(node.op)](_eval_node(node.operand))
    if isinstance(node, ast.Name) and node.id.lower() in _CONSTS:
        return _CONSTS[node.id.lower()]
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _FUNCS:
        args = [_eval_node(a) for a in node.args]
        return float(_FUNCS[node.func.id](*args))
    raise ValueError("Unsupported expression")


def calculate(expr: str) -> float | None:
    """Evaluate a simple arithmetic expression. Returns None when not arithmetic."""
    if not expr or len(expr) > 200:
        return None
    s = expr.strip().rstrip("?!. ").lower()
    m = _PREFIX.match(s)
    body = s[m.end():] if m else s
    body = body.replace("^", "**").replace("×", "*").replace("÷", "/").replace(",", "").strip()
    if not body or len(body) > 200 or not re.search(r"\d", body):
        return None
    if not re.fullmatch(r"[0-9a-z_+\-*/().\s]+", body):
        return None
    # Require arithmetic intent: an operator or a function call.
    has_func = bool(re.search(r"\b(?:sqrt|sin|cos|tan|log10|log|abs|round|floor|ceil|exp)\s*\(", body))
    if not (has_func or re.search(r"[*/%]|(?<=\d)\s*-\s*(?=\d)|\d\s*\+\s*\d|\d\s*-\s*\d", body)):
        return None
    try:
        tree = ast.parse(body, mode="eval")
        val = _eval_node(tree)
        if math.isnan(val) or math.isinf(val):
            return None
        return val
    except Exception:
        return None


def format_number(value: float) -> str:
    if abs(value - round(value)) < 1e-9:
        return f"{int(round(value)):,}"
    return f"{value:,.6g}"


_LENGTH = {"mm": 0.001, "cm": 0.01, "m": 1.0, "km": 1000.0, "in": 0.0254, "ft": 0.3048,
           "yd": 0.9144, "mi": 1609.344}
_MASS = {"mg": 1e-6, "g": 1e-3, "kg": 1.0, "oz": 0.0283495, "lb": 0.453592}
_UNIT_ALIASES = {
    "kilometers": "km", "kilometres": "km", "km": "km", "kilometer": "km", "kilometre": "km",
    "meters": "m", "metres": "m", "meter": "m", "metre": "m", "m": "m",
    "centimeters": "cm", "centimetres": "cm", "cm": "cm", "millimeters": "mm", "millimetres": "mm", "mm": "mm",
    "miles": "mi", "mile": "mi", "mi": "mi", "feet": "ft", "foot": "ft", "ft": "ft",
    "inches": "in", "inch": "in", "in": "in", "yards": "yd", "yard": "yd", "yd": "yd",
    "kilograms": "kg", "kilogram": "kg", "kg": "kg", "grams": "g", "gram": "g", "g": "g",
    "pounds": "lb", "pound": "lb", "lbs": "lb", "lb": "lb", "ounces": "oz", "ounce": "oz", "oz": "oz",
    "milligrams": "mg", "mg": "mg",
}


def convert_units(value: float, from_unit: str, to_unit: str) -> dict[str, Any] | None:
    f = _UNIT_ALIASES.get(from_unit.lower().strip())
    t = _UNIT_ALIASES.get(to_unit.lower().strip())
    if not f or not t:
        if from_unit.lower().startswith(("c", "f", "k")) and to_unit.lower().startswith(("c", "f", "k")):
            return _convert_temp(value, from_unit, to_unit)
        return None
    if f in _LENGTH and t in _LENGTH:
        result = value * _LENGTH[f] / _LENGTH[t]
    elif f in _MASS and t in _MASS:
        result = value * _MASS[f] / _MASS[t]
    else:
        return None
    return {"value": value, "from": f, "to": t, "result": round(result, 6)}


def _convert_temp(value: float, from_unit: str, to_unit: str) -> dict[str, Any] | None:
    fu, tu = from_unit.lower()[0], to_unit.lower()[0]
    if fu not in "cfk" or tu not in "cfk":
        return None
    celsius = {"c": value, "f": (value - 32) * 5 / 9, "k": value - 273.15}[fu]
    result = {"c": celsius, "f": celsius * 9 / 5 + 32, "k": celsius + 273.15}[tu]
    return {"value": value, "from": fu, "to": tu, "result": round(result, 2)}
