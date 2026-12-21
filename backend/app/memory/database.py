"""
SQLite Database & Consent-Based Memory Layer for SolveMate AI (Level 2).

Stores:
1. Chat sessions (sessions)
2. Conversation messages & tool traces (messages)
3. Consent-based user preferences/memories (user_memories)

Uses Python's built-in sqlite3 module with parameterized queries to prevent SQL injection.
"""

import json
import logging
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("solvemate.memory.db")

DEFAULT_DB_PATH = Path(os.getenv("SQLITE_DB_PATH", "data/solvemate.db"))


def _utc_now() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


def get_connection(db_path: Path | str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """Open a SQLite connection, ensuring the parent folder and foreign keys exist."""
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: Path | str = DEFAULT_DB_PATH) -> None:
    """Create database tables if they do not already exist."""
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
                content TEXT NOT NULL,
                steps_json TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL,
                FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS user_memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                memory_key TEXT NOT NULL UNIQUE,
                memory_value TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'preference',
                consent_given INTEGER NOT NULL CHECK (consent_given = 1),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )
    logger.info("SQLite database initialized at %s", Path(db_path))


# --- Session & Conversation History Operations ---


def create_session(
    session_id: str,
    title: str = "New Chat",
    db_path: Path | str = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    """Create a chat session if it doesn't exist and return its metadata."""
    cleaned_id = session_id.strip()
    if not cleaned_id:
        raise ValueError("session_id cannot be empty.")

    cleaned_title = title.strip()[:120] or "New Chat"
    now = _utc_now()

    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO sessions (session_id, title, created_at, updated_at)
            VALUES (?, ?, ?, ?)
            """,
            (cleaned_id, cleaned_title, now, now),
        )
        row = conn.execute(
            "SELECT * FROM sessions WHERE session_id = ?",
            (cleaned_id,),
        ).fetchone()

    return dict(row)


def list_sessions(db_path: Path | str = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    """Return all chat sessions ordered by most recently updated."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM sessions ORDER BY updated_at DESC"
        ).fetchall()
    return [dict(row) for row in rows]


def delete_session(session_id: str, db_path: Path | str = DEFAULT_DB_PATH) -> bool:
    """Delete a session and all of its messages (via ON DELETE CASCADE)."""
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            "DELETE FROM sessions WHERE session_id = ?",
            (session_id.strip(),),
        )
    return cursor.rowcount > 0


def save_message(
    session_id: str,
    role: str,
    content: str,
    steps: list[dict[str, Any]] | None = None,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> int:
    """Save a single user or assistant message and update the session timestamp."""
    cleaned_id = session_id.strip()
    if not cleaned_id:
        raise ValueError("session_id cannot be empty.")
    if role not in ("user", "assistant"):
        raise ValueError("role must be 'user' or 'assistant'.")

    cleaned_content = content.strip()
    if not cleaned_content:
        raise ValueError("Message content cannot be empty.")

    now = _utc_now()
    steps_serialized = json.dumps(steps or [])
    auto_title = cleaned_content[:60] if role == "user" else "New Chat"

    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO sessions (session_id, title, created_at, updated_at)
            VALUES (?, ?, ?, ?)
            """,
            (cleaned_id, auto_title, now, now),
        )
        cursor = conn.execute(
            """
            INSERT INTO messages (session_id, role, content, steps_json, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (cleaned_id, role, cleaned_content, steps_serialized, now),
        )
        conn.execute(
            "UPDATE sessions SET updated_at = ? WHERE session_id = ?",
            (now, cleaned_id),
        )
        return int(cursor.lastrowid)


def get_session_messages(
    session_id: str,
    limit: int = 20,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> list[dict[str, Any]]:
    """Return the most recent messages for a session in chronological order."""
    safe_limit = max(1, min(limit, 100))

    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, session_id, role, content, steps_json, created_at
            FROM messages
            WHERE session_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (session_id.strip(), safe_limit),
        ).fetchall()

    messages: list[dict[str, Any]] = []
    for row in reversed(rows):
        item = dict(row)
        item["steps"] = json.loads(item.pop("steps_json"))
        messages.append(item)
    return messages


# --- Consent-Based User Memory Operations ---


def save_user_memory(
    memory_key: str,
    memory_value: str,
    category: str = "preference",
    consent_given: bool = False,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    """Store or update a user preference ONLY when explicit consent is True."""
    if not consent_given:
        raise ValueError("Cannot store user memory without explicit user consent.")

    cleaned_key = memory_key.strip().lower()
    cleaned_value = memory_value.strip()
    cleaned_category = category.strip().lower() or "preference"

    if not cleaned_key or not cleaned_value:
        raise ValueError("memory_key and memory_value cannot be empty.")

    now = _utc_now()
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO user_memories (memory_key, memory_value, category, consent_given, created_at, updated_at)
            VALUES (?, ?, ?, 1, ?, ?)
            ON CONFLICT(memory_key) DO UPDATE SET
                memory_value = excluded.memory_value,
                category = excluded.category,
                updated_at = excluded.updated_at
            """,
            (cleaned_key, cleaned_value, cleaned_category, now, now),
        )
        row = conn.execute(
            "SELECT * FROM user_memories WHERE memory_key = ?",
            (cleaned_key,),
        ).fetchone()

    return dict(row)


def list_user_memories(db_path: Path | str = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    """List all stored user memories so the user can inspect them."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM user_memories ORDER BY updated_at DESC"
        ).fetchall()
    return [dict(row) for row in rows]


def delete_user_memory(memory_id: int, db_path: Path | str = DEFAULT_DB_PATH) -> bool:
    """Delete a stored user memory by ID."""
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            "DELETE FROM user_memories WHERE id = ?",
            (memory_id,),
        )
    return cursor.rowcount > 0


if __name__ == "__main__":
    print("=== SolveMate AI: SQLite Memory Layer Verification ===")
    init_db()

    # 1. Test chat session + message persistence
    test_sid = "verify-session-001"
    create_session(test_sid, title="Database Verification Chat")
    save_message(test_sid, "user", "My exam is on 2027-01-10.")
    save_message(
        test_sid,
        "assistant",
        "Noted! I will keep that deadline in mind.",
        steps=[{"step_type": "tool_result", "tool_name": "days_until_deadline", "detail": "20 days"}],
    )
    loaded_msgs = get_session_messages(test_sid)
    print(f"1. Saved & loaded messages : {len(loaded_msgs)} message(s)")

    # 2. Test consent enforcement (MUST reject when consent_given=False)
    try:
        save_user_memory("preferred_style", "short bullets", consent_given=False)
        print("2. Consent guard           : FAILED (saved without consent!)")
    except ValueError as err:
        print(f"2. Consent guard           : PASSED ({err})")

    # 3. Test saving, reading, and deleting memory WITH consent
    saved_mem = save_user_memory(
        "preferred_style",
        "Keep answers concise with numbered steps",
        category="preference",
        consent_given=True,
    )
    all_mems = list_user_memories()
    print(f"3. Memory saved & listed   : {len(all_mems)} item(s) -> {saved_mem['memory_key']} = {saved_mem['memory_value']}")

    # 4. Clean up temporary verification data so DB stays fresh
    deleted_mem = delete_user_memory(saved_mem["id"])
    deleted_sess = delete_session(test_sid)
    print(f"4. Cleanup (delete tests)  : memory_deleted={deleted_mem}, session_deleted={deleted_sess}")
    print("======================================================")