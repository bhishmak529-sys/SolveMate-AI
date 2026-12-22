"""
Unit tests for SolveMate AI n8n Webhook Automation Tool (Step 31 — HITL Safe).
Runs offline using mocks without touching the live SQLite database or network.
"""

import json
import os
import unittest
from unittest.mock import patch

from backend.app.agents.main_agent import ALL_TOOLS
from backend.app.tools.n8n_tool import (
    build_n8n_task_payload,
    get_default_n8n_webhook_url,
    queue_n8n_webhook,
)


class TestSolveMateN8nTool(unittest.TestCase):
    def test_n8n_tool_registered_in_main_agent(self) -> None:
        tool_names = [tool.name for tool in ALL_TOOLS]
        self.assertIn("queue_n8n_webhook", tool_names)

    def test_default_webhook_url_uses_env_override(self) -> None:
        with patch.dict(
            os.environ,
            {"N8N_WEBHOOK_URL": "https://n8n.example.com/webhook/custom"},
            clear=False,
        ):
            self.assertEqual(
                get_default_n8n_webhook_url(),
                "https://n8n.example.com/webhook/custom",
            )

    def test_build_n8n_task_payload_valid_and_preserves_reserved_fields(self) -> None:
        title, payload = build_n8n_task_payload(
            title="Study Check",
            message="Step 31 connected",
            payload_json='{"priority": "high", "source": "spoofed"}',
            webhook_url="http://localhost:5678/webhook/solvemate",
        )
        self.assertEqual(title, "Study Check")
        self.assertEqual(payload["url"], "http://localhost:5678/webhook/solvemate")
        self.assertEqual(payload["data"]["source"], "SolveMate AI")
        self.assertEqual(payload["data"]["priority"], "high")
        self.assertIn("queued_at_utc", payload["data"])

    def test_build_n8n_task_payload_validation_errors(self) -> None:
        with self.assertRaises(ValueError):
            build_n8n_task_payload(title="   ", message="Valid message")

        with self.assertRaises(ValueError):
            build_n8n_task_payload(title="Valid title", message="")

        with self.assertRaises(ValueError):
            build_n8n_task_payload(
                title="Bad URL",
                message="Hello",
                webhook_url="ftp://localhost:5678/webhook",
            )

        with self.assertRaises(ValueError):
            build_n8n_task_payload(
                title="Bad Payload Type",
                message="Hello",
                payload_json='["not", "an", "object"]',
            )

        with self.assertRaises(json.JSONDecodeError):
            build_n8n_task_payload(
                title="Malformed JSON",
                message="Hello",
                payload_json="{invalid_json",
            )

    def test_queue_n8n_webhook_queues_pending_task_mocked(self) -> None:
        fake_task = {
            "id": 99,
            "title": "Daily Digest",
            "status": "pending_approval",
        }
        with patch(
            "backend.app.tools.n8n_tool.create_pending_task",
            return_value=fake_task,
        ) as mock_create:
            result = queue_n8n_webhook.invoke(
                {
                    "title": "Daily Digest",
                    "message": "All systems operational.",
                    "payload_json": '{"category": "study"}',
                    "webhook_url": "http://localhost:5678/webhook/solvemate",
                }
            )

        mock_create.assert_called_once()
        _, kwargs = mock_create.call_args
        self.assertEqual(kwargs["action_type"], "webhook_post")
        self.assertEqual(kwargs["title"], "Daily Digest")
        self.assertEqual(kwargs["payload"]["url"], "http://localhost:5678/webhook/solvemate")
        self.assertIn("#99", result)
        self.assertIn("pending_approval", result)

    def test_queue_n8n_webhook_handles_invalid_json_gracefully(self) -> None:
        result = queue_n8n_webhook.invoke(
            {
                "title": "Broken JSON Test",
                "message": "Should return friendly error.",
                "payload_json": "{broken",
            }
        )
        self.assertIn("invalid payload_json", result)


if __name__ == "__main__":
    unittest.main()