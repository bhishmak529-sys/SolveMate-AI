"""
n8n Webhook Automation Tool for SolveMate AI (Step 31 — Human-in-the-Loop Safe).
Allows the AI Chat/Voice agent to queue outbound webhook POST tasks for n8n
into the Approvals queue without ever auto-firing external requests.
"""

import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from langchain_core.tools import tool

from backend.app.automation.task_executor import create_pending_task

logger = logging.getLogger("solvemate.n8n_tool")

DEFAULT_LOCAL_N8N_WEBHOOK = "http://localhost:5678/webhook/solvemate"
MAX_TITLE_CHARS = 160
MAX_MESSAGE_CHARS = 4000


def get_default_n8n_webhook_url() -> str:
    """Read N8N_WEBHOOK_URL from process env or project .env, falling back to local n8n."""
    val = os.getenv("N8N_WEBHOOK_URL", "").strip()
    if val:
        return val

    env_path = Path(__file__).resolve().parents[3] / ".env"
    if env_path.is_file():
        try:
            for raw_line in env_path.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, raw_val = line.split("=", 1)
                if key.strip() == "N8N_WEBHOOK_URL":
                    cleaned = raw_val.strip().strip('"').strip("'")
                    if cleaned:
                        return cleaned
        except OSError as exc:
            logger.warning("Could not read .env for N8N_WEBHOOK_URL: %s", exc)

    return DEFAULT_LOCAL_N8N_WEBHOOK


def _validate_webhook_url(url: str) -> str:
    cleaned = (url or "").strip() or get_default_n8n_webhook_url()
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(
            f"Invalid webhook URL '{cleaned}'. Use a valid http:// or https:// URL."
        )
    return cleaned


def _parse_extra_payload(payload_json: str) -> dict[str, Any]:
    raw = (payload_json or "").strip()
    if not raw:
        return {}
    parsed = json.loads(raw)
    if not isinstance(parsed, dict):
        raise ValueError("payload_json must be a valid JSON object (e.g., '{\"priority\": \"high\"}').")
    return parsed


def build_n8n_task_payload(
    title: str,
    message: str,
    payload_json: str = "",
    webhook_url: str = "",
) -> tuple[str, dict[str, Any]]:
    """Validate and construct (clean_title, webhook_post_payload) for the approval queue."""
    clean_title = (title or "").strip()[:MAX_TITLE_CHARS]
    clean_message = (message or "").strip()[:MAX_MESSAGE_CHARS]
    if not clean_title:
        raise ValueError("Task title cannot be empty.")
    if not clean_message:
        raise ValueError("Message content for n8n cannot be empty.")

    target_url = _validate_webhook_url(webhook_url)
    extra_data = _parse_extra_payload(payload_json)

    data: dict[str, Any] = {
        "source": "SolveMate AI",
        "title": clean_title,
        "message": clean_message,
        "queued_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    for key, value in extra_data.items():
        if key not in ("source", "queued_at_utc"):
            data[key] = value

    return clean_title, {"url": target_url, "data": data}


@tool
def queue_n8n_webhook(
    title: str,
    message: str,
    payload_json: str = "",
    webhook_url: str = "",
) -> str:
    """
    Queue an n8n webhook automation task for human approval (never auto-executes).
    Use this when the user asks to send a summary, reminder, alert, report, or JSON data to n8n.

    Args:
        title: Short descriptive title for the approval queue (max 160 chars).
        message: Main text, summary, or report content to send to the n8n workflow.
        payload_json: Optional JSON object string with extra fields (e.g., '{"category": "study", "priority": "high"}').
        webhook_url: Optional custom n8n webhook URL. Leave empty to use the configured default N8N_WEBHOOK_URL.
    """
    try:
        clean_title, task_payload = build_n8n_task_payload(
            title=title,
            message=message,
            payload_json=payload_json,
            webhook_url=webhook_url,
        )
    except json.JSONDecodeError as exc:
        return f"Could not queue n8n webhook: invalid payload_json ({exc}). Pass a valid JSON object string."
    except ValueError as exc:
        return f"Could not queue n8n webhook: {exc}"

    try:
        task = create_pending_task(
            title=clean_title,
            action_type="webhook_post",
            payload=task_payload,
        )
    except Exception as exc:
        logger.exception("Failed to queue n8n webhook task")
        return f"Failed to save n8n task in approval queue: {exc}"

    return (
        f"Queued n8n webhook task #{task['id']} ('{task['title']}') with status 'pending_approval'.\n"
        f"Target URL: {task_payload['url']}\n"
        f"Next step: Open 'Approvals & Tasks' in SolveMate AI and click 'Approve & Execute' to send it."
    )


if __name__ == "__main__":
    print("=== SolveMate AI: n8n Tool Check ===")
    resolved_url = get_default_n8n_webhook_url()
    t_title, t_payload = build_n8n_task_payload(
        title="Test n8n Alert",
        message="SolveMate AI n8n tool is ready.",
        payload_json='{"mode": "self_check"}',
    )
    print("Default Webhook URL :", resolved_url)
    print("Sample Task Title   :", t_title)
    print("Sample Payload      :", json.dumps(t_payload, indent=2))
    print("====================================")