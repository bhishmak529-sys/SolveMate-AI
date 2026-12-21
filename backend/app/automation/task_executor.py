"""
Human-Approved Task Automation & Checklist Executor (Level 3).
Tasks are queued as 'pending_approval' and only execute after explicit user approval.
"""

import json
import logging
import os
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("solvemate.automation")

DEFAULT_DB_PATH = Path(os.getenv("SQLITE_DB_PATH", "data/solvemate.db"))
EXPORTS_DIR = Path("data/exports")


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _get_connection(db_path: Path | str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_automation_db(db_path: Path | str = DEFAULT_DB_PATH) -> None:
    with _get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS automation_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                action_type TEXT NOT NULL CHECK (action_type IN ('save_markdown_report', 'save_checklist', 'webhook_post')),
                payload_json TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending_approval'
                    CHECK (status IN ('pending_approval', 'executed', 'rejected', 'failed')),
                result_text TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS checklists (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_name TEXT NOT NULL,
                item_text TEXT NOT NULL,
                is_done INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );
            """
        )


def create_pending_task(
    title: str,
    action_type: str,
    payload: dict[str, Any],
    db_path: Path | str = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    init_automation_db(db_path)
    now = _utc_now()
    with _get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO automation_tasks (title, action_type, payload_json, status, result_text, created_at, updated_at)
            VALUES (?, ?, ?, 'pending_approval', '', ?, ?)
            """,
            (title.strip()[:160], action_type, json.dumps(payload), now, now),
        )
        row = conn.execute(
            "SELECT * FROM automation_tasks WHERE id = ?",
            (cursor.lastrowid,),
        ).fetchone()
    return _row_to_task(row)


def _row_to_task(row: sqlite3.Row) -> dict[str, Any]:
    item = dict(row)
    item["payload"] = json.loads(item.pop("payload_json"))
    return item


def list_tasks(
    status: str | None = None,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> list[dict[str, Any]]:
    init_automation_db(db_path)
    with _get_connection(db_path) as conn:
        if status:
            rows = conn.execute(
                "SELECT * FROM automation_tasks WHERE status = ? ORDER BY id DESC",
                (status,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM automation_tasks ORDER BY id DESC"
            ).fetchall()
    return [_row_to_task(r) for r in rows]


def _safe_markdown_path(raw_name: str) -> Path:
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    stem = re.sub(r"[^a-zA-Z0-9_-]+", "_", Path(raw_name).stem).strip("_") or "solvemate_report"
    target = (EXPORTS_DIR / f"{stem[:60]}.md").resolve()
    if EXPORTS_DIR.resolve() not in target.parents:
        raise ValueError("Invalid export path.")
    return target


def approve_and_execute_task(
    task_id: int,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    init_automation_db(db_path)
    with _get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM automation_tasks WHERE id = ?",
            (task_id,),
        ).fetchone()
        if not row:
            raise ValueError("Task not found.")
        task = _row_to_task(row)
        if task["status"] != "pending_approval":
            raise ValueError(f"Task is already '{task['status']}'.")

    action_type = task["action_type"]
    payload = task["payload"]
    now = _utc_now()

    try:
        if action_type == "save_markdown_report":
            file_path = _safe_markdown_path(str(payload.get("filename", "report.md")))
            content = str(payload.get("content", "")).strip()
            if not content:
                raise ValueError("Report content is empty.")
            file_path.write_text(content, encoding="utf-8")
            result_text = f"Saved report to {file_path}"

        elif action_type == "save_checklist":
            project = str(payload.get("project", "SolveMate Plan")).strip()[:120]
            items = [str(x).strip() for x in payload.get("items", []) if str(x).strip()]
            if not items:
                raise ValueError("Checklist has no items.")
            with _get_connection(db_path) as conn:
                conn.executemany(
                    "INSERT INTO checklists (project_name, item_text, is_done, created_at) VALUES (?, ?, 0, ?)",
                    [(project, text, now) for text in items],
                )
            result_text = f"Added {len(items)} checklist item(s) under '{project}'."

        elif action_type == "webhook_post":
            url = str(payload.get("url", "")).strip()
            if not url.startswith(("http://", "https://")):
                raise ValueError("Webhook URL must start with http:// or https://")
            resp = requests.post(url, json=payload.get("data", {}), timeout=10)
            resp.raise_for_status()
            result_text = f"Webhook POST succeeded (HTTP {resp.status_code})."

        else:
            raise ValueError(f"Unsupported action_type: {action_type}")

        new_status = "executed"
    except Exception as exc:
        new_status = "failed"
        result_text = f"Execution failed: {exc}"

    with _get_connection(db_path) as conn:
        conn.execute(
            "UPDATE automation_tasks SET status = ?, result_text = ?, updated_at = ? WHERE id = ?",
            (new_status, result_text, now, task_id),
        )
        updated = conn.execute(
            "SELECT * FROM automation_tasks WHERE id = ?",
            (task_id,),
        ).fetchone()
    return _row_to_task(updated)


def reject_task(task_id: int, db_path: Path | str = DEFAULT_DB_PATH) -> dict[str, Any]:
    init_automation_db(db_path)
    now = _utc_now()
    with _get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM automation_tasks WHERE id = ?", (task_id,)).fetchone()
        if not row:
            raise ValueError("Task not found.")
        conn.execute(
            "UPDATE automation_tasks SET status = 'rejected', result_text = 'Rejected by user.', updated_at = ? WHERE id = ?",
            (now, task_id),
        )
        updated = conn.execute("SELECT * FROM automation_tasks WHERE id = ?", (task_id,)).fetchone()
    return _row_to_task(updated)


def delete_task(task_id: int, db_path: Path | str = DEFAULT_DB_PATH) -> bool:
    init_automation_db(db_path)
    with _get_connection(db_path) as conn:
        cursor = conn.execute("DELETE FROM automation_tasks WHERE id = ?", (task_id,))
    return cursor.rowcount > 0


def list_checklists(db_path: Path | str = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    init_automation_db(db_path)
    with _get_connection(db_path) as conn:
        rows = conn.execute("SELECT * FROM checklists ORDER BY id DESC").fetchall()
    return [dict(r) for r in rows]


def toggle_checklist_item(item_id: int, is_done: bool, db_path: Path | str = DEFAULT_DB_PATH) -> bool:
    init_automation_db(db_path)
    with _get_connection(db_path) as conn:
        cursor = conn.execute(
            "UPDATE checklists SET is_done = ? WHERE id = ?",
            (1 if is_done else 0, item_id),
        )
    return cursor.rowcount > 0


def delete_checklist_item(item_id: int, db_path: Path | str = DEFAULT_DB_PATH) -> bool:
    init_automation_db(db_path)
    with _get_connection(db_path) as conn:
        cursor = conn.execute("DELETE FROM checklists WHERE id = ?", (item_id,))
    return cursor.rowcount > 0