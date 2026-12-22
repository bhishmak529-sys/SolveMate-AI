"""
Unit tests for SolveMate AI Voice Command Mode (Step 30 — STT & TTS).
Uses mocks so tests run fast and offline without external API calls.
"""

import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.tools.voice import clean_text_for_speech


class TestSolveMateVoiceAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(app)

    def test_voice_status_endpoint(self) -> None:
        resp = self.client.get("/api/voice/status")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("stt", data)
        self.assertIn("tts", data)
        self.assertIn("groq_ready", data["stt"])
        self.assertIn("offline_ready", data["tts"])

    def test_clean_text_for_speech_strips_markdown_and_code(self) -> None:
        raw = (
            "Hello **SolveMate**!\n"
            "```python\nprint('secret')\n```\n"
            "Read [FastAPI Docs](https://fastapi.tiangolo.com) and https://example.com"
        )
        cleaned = clean_text_for_speech(raw)
        self.assertIn("SolveMate", cleaned)
        self.assertIn("Code block omitted.", cleaned)
        self.assertIn("FastAPI Docs", cleaned)
        self.assertNotIn("**", cleaned)
        self.assertNotIn("https://", cleaned)

    def test_voice_transcribe_validation_and_mocked_success(self) -> None:
        # 1. Empty audio -> 400
        empty_resp = self.client.post(
            "/api/voice/transcribe",
            data={"provider": "groq", "language": "auto"},
            files={"file": ("empty.wav", b"", "audio/wav")},
        )
        self.assertEqual(empty_resp.status_code, 400)

        # 2. Unsupported file format -> 400
        bad_resp = self.client.post(
            "/api/voice/transcribe",
            data={"provider": "groq", "language": "auto"},
            files={"file": ("notes.txt", b"not-audio-bytes", "text/plain")},
        )
        self.assertEqual(bad_resp.status_code, 400)

        # 3. Valid WAV bytes (mocked backend transcription) -> 200
        mock_result = {
            "provider_used": "groq",
            "model_used": "whisper-large-v3-turbo",
            "text": "Explain Python decorators simply.",
            "language": "en",
        }
        fake_wav = b"RIFF\x24\x00\x00\x00WAVEfmt "
        with patch("backend.app.main.transcribe_audio_bytes", return_value=mock_result):
            ok_resp = self.client.post(
                "/api/voice/transcribe",
                data={"provider": "groq", "language": "en"},
                files={"file": ("recording.wav", fake_wav, "audio/wav")},
            )
        self.assertEqual(ok_resp.status_code, 200)
        body = ok_resp.json()
        self.assertEqual(body["provider_used"], "groq")
        self.assertEqual(body["text"], "Explain Python decorators simply.")

    def test_voice_speak_validation_and_mocked_success(self) -> None:
        # 1. Blank whitespace text -> 400
        blank_resp = self.client.post(
            "/api/voice/speak",
            json={"text": "   ", "provider": "edge"},
        )
        self.assertEqual(blank_resp.status_code, 400)

        # 2. Valid text (mocked audio bytes) -> 200
        mock_audio = {
            "provider_used": "edge",
            "voice_used": "en-IN-NeerjaNeural",
            "mime_type": "audio/mpeg",
            "audio_bytes": b"ID3fake-mp3-bytes",
        }
        with patch("backend.app.main.synthesize_speech_bytes", return_value=mock_audio):
            ok_resp = self.client.post(
                "/api/voice/speak",
                json={
                    "text": "SolveMate AI voice test.",
                    "provider": "edge",
                    "voice": "en-IN-NeerjaNeural",
                },
            )
        self.assertEqual(ok_resp.status_code, 200)
        self.assertEqual(ok_resp.content, b"ID3fake-mp3-bytes")
        self.assertTrue(ok_resp.headers.get("content-type", "").startswith("audio/mpeg"))
        self.assertEqual(ok_resp.headers.get("x-voice-provider"), "edge")


if __name__ == "__main__":
    unittest.main()