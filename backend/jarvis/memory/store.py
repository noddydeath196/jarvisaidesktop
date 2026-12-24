"""SQLite persistence for memories, conversations, reminders, notes and logs."""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from typing import Any

from ..configuration.paths import db_path

SCHEMA = """
CREATE TABLE IF NOT EXISTS memories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category TEXT NOT NULL DEFAULT 'fact',
    content TEXT NOT NULL,
    pinned INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL DEFAULT 'default',
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reminders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    text TEXT NOT NULL,
    due_at TEXT NOT NULL,
    fired INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    content TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    level TEXT NOT NULL DEFAULT 'info',
    source TEXT NOT NULL DEFAULT 'system',
    message TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_memories_category ON memories(category);
CREATE INDEX IF NOT EXISTS idx_messages_created ON messages(created_at);
CREATE INDEX IF NOT EXISTS idx_reminders_due ON reminders(due_at, fired);
"""

MEMORY_CATEGORIES = ("fact", "preference", "project", "goal", "note", "date", "summary", "instruction")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Database:
    def __init__(self, path: str | None = None) -> None:
        self.path = path or str(db_path())
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.executescript(SCHEMA)
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            try:
                self._conn.commit()
                self._conn.close()
            except Exception:
                pass

    # ---------------- memories ----------------
    def add_memory(self, content: str, category: str = "fact", pinned: bool = False) -> dict[str, Any]:
        content = content.strip()
        if not content:
            raise ValueError("Memory content is empty")
        category = category if category in MEMORY_CATEGORIES else "fact"
        ts = now_iso()
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO memories(category, content, pinned, created_at, updated_at) VALUES(?,?,?,?,?)",
                (category, content, int(pinned), ts, ts),
            )
            self._conn.commit()
            return self.get_memory(int(cur.lastrowid))  # type: ignore[arg-type]

    def get_memory(self, mem_id: int) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute("SELECT * FROM memories WHERE id=?", (mem_id,)).fetchone()
            return dict(row) if row else None

    def list_memories(
        self, category: str | None = None, query: str | None = None, limit: int = 200
    ) -> list[dict[str, Any]]:
        sql = "SELECT * FROM memories WHERE 1=1"
        args: list[Any] = []
        if category and category != "all":
            sql += " AND category=?"
            args.append(category)
        if query:
            sql += " AND content LIKE ?"
            args.append(f"%{query}%")
        sql += " ORDER BY pinned DESC, updated_at DESC LIMIT ?"
        args.append(int(limit))
        with self._lock:
            rows = self._conn.execute(sql, args).fetchall()
            return [dict(r) for r in rows]

    def update_memory(self, mem_id: int, content: str | None = None,
                      category: str | None = None, pinned: bool | None = None) -> dict[str, Any] | None:
        existing = self.get_memory(mem_id)
        if not existing:
            return None
        new_content = (content if content is not None else existing["content"]).strip()
        if not new_content:
            raise ValueError("Memory content is empty")
        new_cat = category if (category in MEMORY_CATEGORIES) else existing["category"]
        new_pin = int(pinned) if pinned is not None else existing["pinned"]
        with self._lock:
            self._conn.execute(
                "UPDATE memories SET content=?, category=?, pinned=?, updated_at=? WHERE id=?",
                (new_content, new_cat, new_pin, now_iso(), mem_id),
            )
            self._conn.commit()
        return self.get_memory(mem_id)

    def delete_memory(self, mem_id: int) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM memories WHERE id=?", (mem_id,))
            self._conn.commit()
            return cur.rowcount > 0

    def clear_memories(self) -> int:
        with self._lock:
            cur = self._conn.execute("DELETE FROM memories")
            self._conn.commit()
            return cur.rowcount

    # ---------------- conversations ----------------
    def add_message(self, role: str, content: str, session_id: str = "default") -> int:
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO messages(session_id, role, content, created_at) VALUES(?,?,?,?)",
                (session_id, role, content, now_iso()),
            )
            self._conn.commit()
            return int(cur.lastrowid)  # type: ignore[arg-type]

    def recent_messages(self, limit: int = 12, session_id: str = "default") -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT role, content, created_at FROM messages WHERE session_id=? ORDER BY id DESC LIMIT ?",
                (session_id, int(limit)),
            ).fetchall()
            return [dict(r) for r in reversed(rows)]

    def list_messages(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, role, content, created_at FROM messages ORDER BY id DESC LIMIT ?",
                (int(limit),),
            ).fetchall()
            return [dict(r) for r in reversed(rows)]

    def clear_conversations(self) -> int:
        with self._lock:
            cur = self._conn.execute("DELETE FROM messages")
            self._conn.commit()
            return cur.rowcount

    # ---------------- reminders ----------------
    def add_reminder(self, text: str, due_at: str) -> dict[str, Any]:
        text = text.strip()
        if not text:
            raise ValueError("Reminder text is empty")
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO reminders(text, due_at, fired, created_at) VALUES(?,?,0,?)",
                (text, due_at, now_iso()),
            )
            self._conn.commit()
            row = self._conn.execute("SELECT * FROM reminders WHERE id=?", (cur.lastrowid,)).fetchone()
            return dict(row)

    def list_reminders(self, include_fired: bool = False) -> list[dict[str, Any]]:
        sql = "SELECT * FROM reminders"
        if not include_fired:
            sql += " WHERE fired=0"
        sql += " ORDER BY due_at ASC"
        with self._lock:
            return [dict(r) for r in self._conn.execute(sql).fetchall()]

    def due_reminders(self) -> list[dict[str, Any]]:
        now = now_iso()
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM reminders WHERE fired=0 AND due_at<=? ORDER BY due_at ASC", (now,)
            ).fetchall()
            return [dict(r) for r in rows]

    def mark_reminder_fired(self, rem_id: int) -> None:
        with self._lock:
            self._conn.execute("UPDATE reminders SET fired=1 WHERE id=?", (rem_id,))
            self._conn.commit()

    def delete_reminder(self, rem_id: int) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM reminders WHERE id=?", (rem_id,))
            self._conn.commit()
            return cur.rowcount > 0

    # ---------------- notes ----------------
    def add_note(self, title: str, content: str = "") -> dict[str, Any]:
        ts = now_iso()
        title = (title or "").strip() or "Quick note"
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO notes(title, content, created_at, updated_at) VALUES(?,?,?,?)",
                (title, content, ts, ts),
            )
            self._conn.commit()
            row = self._conn.execute("SELECT * FROM notes WHERE id=?", (cur.lastrowid,)).fetchone()
            return dict(row)

    def list_notes(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM notes ORDER BY updated_at DESC").fetchall()
            return [dict(r) for r in rows]

    def update_note(self, note_id: int, title: str | None = None, content: str | None = None) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute("SELECT * FROM notes WHERE id=?", (note_id,)).fetchone()
            if not row:
                return None
            new_title = (title if title is not None else row["title"]).strip() or row["title"]
            new_content = content if content is not None else row["content"]
            self._conn.execute(
                "UPDATE notes SET title=?, content=?, updated_at=? WHERE id=?",
                (new_title, new_content, now_iso(), note_id),
            )
            self._conn.commit()
            return dict(self._conn.execute("SELECT * FROM notes WHERE id=?", (note_id,)).fetchone())

    def delete_note(self, note_id: int) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM notes WHERE id=?", (note_id,))
            self._conn.commit()
            return cur.rowcount > 0

    # ---------------- events / system log ----------------
    def add_event(self, message: str, level: str = "info", source: str = "system") -> dict[str, Any]:
        ts = now_iso()
        with self._lock:
            cur = self._conn.execute(
                "INSERT INTO events(level, source, message, created_at) VALUES(?,?,?,?)",
                (level, source, message, ts),
            )
            self._conn.commit()
            return {"id": int(cur.lastrowid), "level": level, "source": source,
                    "message": message, "created_at": ts}  # type: ignore[arg-type]

    def recent_events(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM events ORDER BY id DESC LIMIT ?", (int(limit),)
            ).fetchall()
            return [dict(r) for r in reversed(rows)]

    def clear_events(self) -> None:
        with self._lock:
            self._conn.execute("DELETE FROM events")
            self._conn.commit()

    # ---------------- export / import ----------------
    def export_all(self) -> dict[str, Any]:
        with self._lock:
            return {
                "version": 1,
                "exported_at": now_iso(),
                "memories": [dict(r) for r in self._conn.execute("SELECT * FROM memories").fetchall()],
                "reminders": [dict(r) for r in self._conn.execute("SELECT * FROM reminders").fetchall()],
                "notes": [dict(r) for r in self._conn.execute("SELECT * FROM notes").fetchall()],
            }

    def import_all(self, data: dict[str, Any], replace: bool = False) -> dict[str, int]:
        if not isinstance(data, dict):
            raise ValueError("Invalid import file")
        counts = {"memories": 0, "reminders": 0, "notes": 0}
        with self._lock:
            if replace:
                self._conn.execute("DELETE FROM memories")
                self._conn.execute("DELETE FROM reminders")
                self._conn.execute("DELETE FROM notes")
            for m in data.get("memories", []):
                if not isinstance(m, dict) or not str(m.get("content", "")).strip():
                    continue
                cat = m.get("category") if m.get("category") in MEMORY_CATEGORIES else "fact"
                ts = now_iso()
                self._conn.execute(
                    "INSERT INTO memories(category, content, pinned, created_at, updated_at) VALUES(?,?,?,?,?)",
                    (cat, str(m["content"]).strip()[:2000], int(bool(m.get("pinned"))), m.get("created_at") or ts, ts),
                )
                counts["memories"] += 1
            for r in data.get("reminders", []):
                if not isinstance(r, dict) or not str(r.get("text", "")).strip() or not r.get("due_at"):
                    continue
                self._conn.execute(
                    "INSERT INTO reminders(text, due_at, fired, created_at) VALUES(?,?,?,?)",
                    (str(r["text"]).strip()[:500], str(r["due_at"]), int(bool(r.get("fired"))), r.get("created_at") or now_iso()),
                )
                counts["reminders"] += 1
            for n in data.get("notes", []):
                if not isinstance(n, dict) or not str(n.get("title", "")).strip():
                    continue
                ts = now_iso()
                self._conn.execute(
                    "INSERT INTO notes(title, content, created_at, updated_at) VALUES(?,?,?,?)",
                    (str(n["title"]).strip()[:200], str(n.get("content", ""))[:10000], n.get("created_at") or ts, ts),
                )
                counts["notes"] += 1
            self._conn.commit()
        return counts

    def wipe_personal_data(self) -> dict[str, int]:
        with self._lock:
            counts = {
                "memories": self._conn.execute("DELETE FROM memories").rowcount,
                "messages": self._conn.execute("DELETE FROM messages").rowcount,
                "reminders": self._conn.execute("DELETE FROM reminders").rowcount,
                "notes": self._conn.execute("DELETE FROM notes").rowcount,
            }
            self._conn.commit()
        return counts


_db: Database | None = None
_db_lock = threading.Lock()


def get_db() -> Database:
    global _db
    with _db_lock:
        if _db is None:
            _db = Database()
        return _db
