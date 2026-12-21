"""
Automated verification tests for SolveMate AI (API, Memory Consent, Automation & Tools).
Runs against an isolated temporary SQLite database.
"""

import os
import tempfile
import unittest
from pathlib import Path

_TEMP_DIR = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["SQLITE_DB_PATH"] = str(Path(_TEMP_DIR.name) / "test_solvemate.db")

from fastapi.testclient import TestClient  # noqa: E402

from backend.app.main import app  # noqa: E402
from backend.app.tools.basic_tools import days_until_deadline, safe_calculator  # noqa: E402


class TestSolveMateAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client_cm = TestClient(app)
        cls.client = cls.client_cm.__enter__()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.client_cm.__exit__(None, None, None)
        _TEMP_DIR.cleanup()

    def test_health_endpoint(self) -> None:
        res = self.client.get("/health")
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["status"], "ok")
        self.assertIn("model", body)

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