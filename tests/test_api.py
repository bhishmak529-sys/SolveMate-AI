"""
Automated verification tests for SolveMate AI (Level 5 — SSE Streaming + Vision Studio).
Runs against an isolated temporary SQLite database.
"""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

_TEMP_DIR = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["SQLITE_DB_PATH"] = str(Path(_TEMP_DIR.name) / "test_solvemate.db")

from fastapi.testclient import TestClient  # noqa: E402

from backend.app.main import app  # noqa: E402
from backend.app.tools.basic_tools import days_until_deadline, safe_calculator  # noqa: E402
from backend.app.tools.vision import detect_image_mime  # noqa: E402


class TestSolveMateAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client_cm = TestClient(app)
        cls.client = cls.client_cm.__enter__()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.client_cm.__exit__(None, None, None)
        _TEMP_DIR.cleanup()

    def test_health_and_models_endpoints(self) -> None:
        res = self.client.get("/health")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["status"], "ok")

        models_res = self.client.get("/api/models")
        self.assertEqual(models_res.status_code, 200)
        body = models_res.json()
        self.assertIn("ollama_models", body)
        self.assertIn("default_model", body)

    def test_vision_endpoints_and_mime_validation(self) -> None:
        self.assertEqual(detect_image_mime(b"\x89PNG\r\n\x1a\n" + b"\x00" * 16), "image/png")
        self.assertEqual(detect_image_mime(b"\xff\xd8\xff\xe0" + b"\x00" * 16), "image/jpeg")
        self.assertEqual(detect_image_mime(b"RIFF\x00\x00\x00\x00WEBP" + b"\x00" * 8), "image/webp")
        with self.assertRaises(ValueError):
            detect_image_mime(b"plain text disguised as image")

        models_res = self.client.get("/api/vision/models")
        self.assertEqual(models_res.status_code, 200)
        self.assertIn("ollama_vision_models", models_res.json())

        bad_file = self.client.post(
            "/api/vision/analyze",
            files={"file": ("fake.png", b"not-a-real-image", "image/png")},
            data={"prompt": "Describe this", "provider": "ollama"},
        )
        self.assertEqual(bad_file.status_code, 400)

        fake_result = {
            "provider_used": "ollama",
            "model_used": "qwen3-vl:4b",
            "mime_type": "image/png",
            "filename": "sample.png",
            "answer": "Detected a Python SyntaxError on line 4.",
        }
        with patch("backend.app.main.analyze_image_bytes", return_value=fake_result):
            ok_res = self.client.post(
                "/api/vision/analyze",
                files={"file": ("sample.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 24, "image/png")},
                data={"prompt": "Find the bug", "provider": "ollama", "model_name": "qwen3-vl:4b"},
            )
        self.assertEqual(ok_res.status_code, 200)
        self.assertEqual(ok_res.json()["model_used"], "qwen3-vl:4b")
        self.assertIn("SyntaxError", ok_res.json()["answer"])

    def test_python_sandbox_endpoint(self) -> None:
        safe = self.client.post("/api/sandbox/run", json={"code": "print(6 * 7)"})
        self.assertEqual(safe.status_code, 200)
        self.assertTrue(safe.json()["success"])
        self.assertEqual(safe.json()["stdout"].strip(), "42")

        blocked = self.client.post("/api/sandbox/run", json={"code": "import os\nprint(os.getcwd())"})
        self.assertEqual(blocked.status_code, 200)
        self.assertFalse(blocked.json()["success"])
        self.assertIn("Blocked import", blocked.json()["error"])

    def test_chat_stream_sse_validation_and_events(self) -> None:
        blank = self.client.post("/api/chat/stream", json={"message": "   "})
        self.assertEqual(blank.status_code, 400)

        def fake_stream(*_args, **_kwargs):
            yield {"type": "status", "message": "Using mock model", "provider_used": "ollama", "model_used": "qwen3:4b"}
            yield {"type": "token", "text": "Hello "}
            yield {"type": "token", "text": "World!"}
            yield {
                "type": "done",
                "session_id": "test-sse-1",
                "provider_used": "ollama",
                "model_used": "qwen3:4b",
                "answer": "Hello World!",
                "steps": [],
            }

        with patch("backend.app.main.stream_agent_query", side_effect=fake_stream):
            with self.client.stream("POST", "/api/chat/stream", json={"message": "Say hi"}) as res:
                self.assertEqual(res.status_code, 200)
                self.assertIn("text/event-stream", res.headers.get("content-type", ""))
                self.assertEqual(res.headers.get("cache-control"), "no-cache")
                self.assertEqual(res.headers.get("x-accel-buffering"), "no")
                raw_body = "".join(res.iter_text())

        self.assertIn("event: status", raw_body)
        self.assertIn("event: token", raw_body)
        self.assertIn("Hello World!", raw_body)
        self.assertIn("event: done", raw_body)

    def test_memory_consent_and_crud(self) -> None:
        denied = self.client.post(
            "/api/memories",
            json={
                "memory_key": "tone",
                "memory_value": "short bullets",
                "category": "preference",
                "consent_given": False,
            },
        )
        self.assertEqual(denied.status_code, 400)

        created = self.client.post(
            "/api/memories",
            json={
                "memory_key": "tone",
                "memory_value": "short bullets",
                "category": "preference",
                "consent_given": True,
            },
        )
        self.assertEqual(created.status_code, 201)
        mem_id = created.json()["id"]

        listed = self.client.get("/api/memories")
        self.assertEqual(listed.status_code, 200)
        self.assertTrue(any(m["id"] == mem_id for m in listed.json()))

        deleted = self.client.delete(f"/api/memories/{mem_id}")
        self.assertEqual(deleted.status_code, 200)

    def test_human_approved_task_and_checklist_flow(self) -> None:
        queued = self.client.post(
            "/api/tasks",
            json={
                "title": "Test Checklist Queue",
                "action_type": "save_checklist",
                "payload": {"project": "Unit Test Plan", "items": ["Step A", "Step B"]},
            },
        )
        self.assertEqual(queued.status_code, 201)
        task_id = queued.json()["id"]
        self.assertEqual(queued.json()["status"], "pending_approval")

        approved = self.client.post(f"/api/tasks/{task_id}/approve")
        self.assertEqual(approved.status_code, 200)
        self.assertEqual(approved.json()["status"], "executed")

        checklists = self.client.get("/api/checklists").json()
        self.assertGreaterEqual(len(checklists), 2)

        item_id = checklists[0]["id"]
        toggled = self.client.patch(f"/api/checklists/{item_id}", json={"is_done": True})
        self.assertEqual(toggled.status_code, 200)

        self.client.delete(f"/api/tasks/{task_id}")

    def test_basic_tools_safety(self) -> None:
        self.assertEqual(safe_calculator.invoke({"expression": "(45 * 4) / 3"}), "(45 * 4) / 3 = 60")
        unsafe = safe_calculator.invoke({"expression": "__import__('os').system('dir')"})
        self.assertTrue(unsafe.startswith("Error:"))

        bad_date = days_until_deadline.invoke({"target_date": "10-01-2027"})
        self.assertTrue(bad_date.startswith("Error:"))


if __name__ == "__main__":
    unittest.main()