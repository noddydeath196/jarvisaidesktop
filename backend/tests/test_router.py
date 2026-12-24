"""Deterministic command router tests (no LLM, no Ollama required)."""

import asyncio

import pytest

from jarvis.ai.router import CommandRouter, strip_wake
from jarvis.services import AppContext


@pytest.fixture(scope="module")
def ctx():
    return AppContext(port=8799)


def run(coro):
    return asyncio.run(coro)


def test_strip_wake():
    assert strip_wake("Jarvis, what time is it") == "what time is it"
    assert strip_wake("hey jarvis open chrome") == "open chrome"
    assert strip_wake("what time is it") == "what time is it"


def test_greetings(ctx):
    router = ctx.router
    r = run(router.handle("Jarvis, are you there?"))
    assert r and "Always" in r.reply and "Sir" in r.reply
    r = run(router.handle("good morning"))
    assert r and "Good morning" in r.reply


def test_time_and_date(ctx):
    r = run(ctx.router.handle("what time is it"))
    assert r and "It is" in r.reply
    r = run(ctx.router.handle("what's the date today"))
    assert r and "Today is" in r.reply


def test_remember_recall_forget(ctx):
    r = run(ctx.router.handle("Jarvis, remember that my name is Asim"))
    assert r and "remember" in r.reply.lower()
    r = run(ctx.router.handle("what do you remember about my name"))
    assert r and "Asim" in r.reply
    r = run(ctx.router.handle("forget that my name is Asim"))
    assert r and r.pending and r.pending["type"] == "delete_memory"
    r2 = run(ctx.router.execute_pending(r.pending))
    assert "Deleted" in r2.reply


def test_vitals_uses_real_data(ctx):
    r = run(ctx.router.handle("how is my system performing"))
    assert r and "percent" in r.reply
    r = run(ctx.router.handle("battery"))
    assert r and ("battery" in r.reply.lower() or "could not find a battery" in r.reply.lower())


def test_calculator_and_units(ctx):
    r = run(ctx.router.handle("what is 12 * 3"))
    assert r and "36" in r.reply
    r = run(ctx.router.handle("convert 10 km to miles"))
    assert r and "6.21371" in r.reply


def test_timers(ctx):
    r = run(ctx.router.handle("set a timer for 2 minutes"))
    assert r and "2 minutes" in r.reply
    assert len(ctx.timers.list()) >= 1
    r = run(ctx.router.handle("cancel timers"))
    assert r and "Cancelled" in r.reply


def test_reminder_deterministic(ctx):
    r = run(ctx.router.handle("remind me tomorrow at 5 PM to study cybersecurity"))
    assert r and "Reminder set" in r.reply
    r = run(ctx.router.handle("show my reminders"))
    assert r and "reminders" in r.reply.lower() or "reminder" in r.reply.lower()


def test_pending_confirmations(ctx):
    r = run(ctx.router.handle("close spotify"))
    assert r and r.pending and r.pending["type"] == "close_app"
    r = run(ctx.router.handle("shut down the computer"))
    assert r and r.pending and r.pending["params"]["action"] == "shutdown"
    r = run(ctx.router.handle("take a screenshot"))
    assert r and r.pending and r.pending["type"] == "screenshot"


def test_help_routes_but_questions_do_not(ctx):
    r = run(ctx.router.handle("help"))
    assert r and "open applications" in r.reply
    assert run(ctx.router.handle("Explain quantum entanglement in simple words")) is None
    assert run(ctx.router.handle("Write a short poem about the ocean")) is None


def test_open_application_is_routed(ctx):
    r = run(ctx.router.handle("Open Google Chrome"))
    assert r and ("Chrome" in r.reply)


def test_tool_executor_validation(ctx):
    res = run(ctx.tool_executor.execute("open_application", {"application": "NotARealApp"}))
    assert res["success"] is False and "error" in res
    res = run(ctx.tool_executor.execute("unknown_tool", {}))
    assert res["success"] is False
    res = run(ctx.tool_executor.execute("set_timer", {"seconds": -5}))
    assert res["success"] is False
    res = run(ctx.tool_executor.execute("list_applications", {}))
    assert res["success"] is True and len(res["applications"]) >= 10


def test_memory_tool_and_recall(ctx):
    res = run(ctx.tool_executor.execute("save_memory", {"content": "The user is building a robot.", "category": "project"}))
    assert res["success"] is True
    res = run(ctx.tool_executor.execute("recall_memory", {"query": "robot"}))
    assert res["success"] is True and any("robot" in m["content"] for m in res["memories"])


def test_name_and_location_are_not_confused(ctx):
    ctx.settings.update({"general": {"user_name": "Asim", "form_of_address": "Sir"}})
    # "I am from India" must be stored as a location fact, not overwrite the user's name.
    r = run(ctx.router.handle("i am from india"))
    assert r and "from India" in r.reply
    assert ctx.settings.get("general", "user_name") == "Asim"
    mems = ctx.db.list_memories(query="from India")
    assert any("The user is from India." in m["content"] for m in mems)
    # "My name is X" still updates the name and pins a structured memory.
    r2 = run(ctx.router.handle("my name is Asim"))
    assert r2 and "Noted, Asim" in r2.reply
    assert ctx.settings.get("general", "user_name") == "Asim"
    # Ordinary "I am ..." sentences must fall through to the AI model instead of becoming names.
    assert run(ctx.router.handle("i am tired")) is None
    assert run(ctx.router.handle("i am studying computer science")) is None


def test_speech_watchdog_releases_stuck_speaking_state():
    async def scenario():
        c = AppContext(port=8799)
        c._speech_watchdog_min = 0.05
        c.speaking = True
        c.ai_state = "speaking"
        c._speech_generation += 1
        task = asyncio.create_task(c._watch_speech(c._speech_generation, -10.0))
        await asyncio.sleep(0.35)
        return c.speaking, c.ai_state, task.done()

    speaking, state, done = run(scenario())
    assert speaking is False
    assert state == "idle"
    assert done is True


def test_on_speech_done_cancels_watchdog():
    async def scenario():
        c = AppContext(port=8799)
        c.speaking = True
        c.ai_state = "speaking"
        c._speech_generation += 1
        task = asyncio.create_task(c._watch_speech(c._speech_generation, 30.0))
        c._speech_watchdog = task
        await asyncio.sleep(0.02)
        await c.on_speech_done()
        await asyncio.sleep(0.05)
        return c.speaking, c.ai_state, task.done(), c._speech_watchdog is None

    speaking, state, done, cleared = run(scenario())
    assert speaking is False and state == "idle" and done is True and cleared is True
