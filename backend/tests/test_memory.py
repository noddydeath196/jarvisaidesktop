"""SQLite persistence tests for memories, notes, reminders and conversations."""

import tempfile
from pathlib import Path

from jarvis.memory.store import Database


def _db():
    d = tempfile.mkdtemp(prefix="jarvis-db-")
    return Database(str(Path(d) / "test.db"))


def test_memory_crud_and_search():
    db = _db()
    m = db.add_memory("The user's name is Asim.", "fact", pinned=True)
    assert m["id"] and m["pinned"] == 1
    m2 = db.add_memory("The user is studying computer science.", "fact")
    assert len(db.list_memories()) == 2
    assert len(db.list_memories(query="Asim")) == 1
    assert db.list_memories()[0]["id"] == m["id"]  # pinned first
    updated = db.update_memory(m2["id"], content="The user studies computer science and cybersecurity.")
    assert "cybersecurity" in updated["content"]
    assert db.delete_memory(m2["id"]) is True
    assert len(db.list_memories()) == 1
    db.close()


def test_memory_rejects_empty():
    db = _db()
    try:
        db.add_memory("   ")
        assert False, "expected ValueError"
    except ValueError:
        pass
    db.close()


def test_reminders_lifecycle():
    db = _db()
    r = db.add_reminder("Study", "2020-01-01T00:00:00+00:00")
    assert len(db.due_reminders()) == 1
    db.mark_reminder_fired(r["id"])
    assert db.due_reminders() == []
    assert db.list_reminders() == []
    assert len(db.list_reminders(include_fired=True)) == 1
    db.close()


def test_notes_and_conversations():
    db = _db()
    n = db.add_note("Idea", "Build JARVIS")
    assert n["title"] == "Idea"
    db.update_note(n["id"], content="Build JARVIS today")
    assert db.list_notes()[0]["content"] == "Build JARVIS today"
    db.add_message("user", "hello")
    db.add_message("assistant", "Hello, Sir.")
    assert [m["role"] for m in db.recent_messages()] == ["user", "assistant"]
    assert db.delete_note(n["id"]) is True
    db.close()


def test_export_import_and_wipe():
    db = _db()
    db.add_memory("Asim's favourite colour is cyan", "preference")
    db.add_note("Note", "Body")
    db.add_reminder("Call", "2030-01-01T10:00:00+00:00")
    exported = db.export_all()
    assert len(exported["memories"]) == 1

    db2 = _db()
    counts = db2.import_all(exported)
    assert counts == {"memories": 1, "reminders": 1, "notes": 1}
    assert db2.list_memories()[0]["content"].startswith("Asim")
    removed = db2.wipe_personal_data()
    assert removed["memories"] == 1 and removed["notes"] == 1
    assert db2.list_memories() == []
    db.close()
    db2.close()


def test_persistence_across_reopen():
    d = tempfile.mkdtemp(prefix="jarvis-db-")
    path = str(Path(d) / "persist.db")
    db = Database(path)
    db.add_memory("Persistent fact", "fact")
    db.close()
    db2 = Database(path)
    assert db2.list_memories()[0]["content"] == "Persistent fact"
    db2.close()
