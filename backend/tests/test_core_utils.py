"""Unit tests for calculator, unit conversion and time parsing."""

from datetime import datetime

from jarvis.utilities.calc import calculate, convert_units, format_number
from jarvis.utilities.timeparse import parse_reminder_time


def test_calculator_basic():
    assert calculate("2 + 2") == 4
    assert calculate("what is 12 * 3?") == 36
    assert calculate("(10 + 5) / 3") == 5
    assert calculate("2^10") == 1024
    assert calculate("sqrt(144)") == 12


def test_calculator_rejects_code():
    assert calculate("__import__('os').system('echo hi')") is None
    assert calculate("open('/etc/passwd')") is None
    assert calculate("hello world") is None
    assert calculate("9 ** 99999") is None


def test_unit_conversion():
    r = convert_units(10, "km", "miles")
    assert r and abs(r["result"] - 6.213712) < 0.01
    r = convert_units(100, "celsius", "fahrenheit")
    assert r and r["result"] == 212.0
    r = convert_units(5, "kg", "lb")
    assert r and abs(r["result"] - 11.0231) < 0.01
    assert convert_units(5, "kg", "km") is None


def test_format_number():
    assert format_number(1000) == "1,000"
    assert format_number(3.5) == "3.5"


def test_parse_relative_reminder():
    now = datetime(2026, 12, 24, 10, 0, 0).astimezone()
    r = parse_reminder_time("remind me in 20 minutes to study cybersecurity", now)
    assert r["due_at"] is not None
    assert "study cybersecurity" in r["cleaned"]
    due = datetime.fromisoformat(r["due_at"])
    assert due.hour == 10 and due.minute == 20


def test_parse_tomorrow_at_time():
    now = datetime(2026, 12, 24, 10, 0, 0).astimezone()
    r = parse_reminder_time("remind me tomorrow at 5 PM to study", now)
    due = datetime.fromisoformat(r["due_at"])
    assert due.day == 25 and due.hour == 17 and due.minute == 0
    assert r["cleaned"].lower().startswith("study")


def test_parse_time_rolls_to_next_day():
    now = datetime(2026, 12, 24, 22, 30, 0).astimezone()
    r = parse_reminder_time("remind me at 8 am to call mum", now)
    due = datetime.fromisoformat(r["due_at"])
    assert due.day == 25 and due.hour == 8


def test_parse_invalid_reminder():
    now = datetime(2026, 12, 24, 10, 0, 0).astimezone()
    r = parse_reminder_time("remind me to do something someday", now)
    assert r["due_at"] is None
    assert r["error"]
