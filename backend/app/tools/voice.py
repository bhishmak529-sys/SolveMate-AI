"""
Voice Command Module for SolveMate AI (Level 5 — Step 30: STT + TTS).
Lightweight & disk-friendly with explicit Online / Offline provider selection:
- STT Online  : Groq Whisper API (whisper-large-v3-turbo / whisper-large-v3)
- STT Offline : Optional local faster-whisper (lazy import, no forced download)
- TTS Online  : edge-tts neural voices (Indian English & Hindi)
- TTS Offline : Windows built-in SAPI5 (System.Speech, zero extra packages) or pyttsx3
"""

import asyncio
import importlib.util
import logging
import os
import re
import subprocess
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import requests

from backend.app.core.llm_factory import get_groq_api_key

logger = logging.getLogger("solvemate.voice")

GROQ_TRANSCRIPTION_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
MAX_AUDIO_BYTES = 15 * 1024 * 1024  # 15 MB (well inside Groq's 25 MB free-tier limit)
MAX_TTS_CHARS = 1200

DEFAULT_GROQ_STT_MODELS = [
    "whisper-large-v3-turbo",
    "whisper-large-v3",
]

EDGE_TTS_VOICES: dict[str, str] = {
    "en-IN-NeerjaNeural": "Indian English (Neerja · Female)",
    "en-IN-PrabhatNeural": "Indian English (Prabhat · Male)",
    "hi-IN-SwaraNeural": "Hindi (Swara · Female)",
    "hi-IN-MadhurNeural": "Hindi (Madhur · Male)",
}

SUPPORTED_AUDIO_EXTS: dict[str, str] = {
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".webm": "audio/webm",
    ".ogg": "audio/ogg",
    ".m4a": "audio/mp4",
    ".mp4": "audio/mp4",
    ".flac": "audio/flac",
    ".mpeg": "audio/mpeg",
    ".mpga": "audio/mpeg",
}

_FENCED_CODE_RE = re.compile(r"```[\s\S]*?```")
_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
_URL_RE = re.compile(r"https?://\S+")
_MD_SYMBOLS_RE = re.compile(r"[`*_~#>|]+")
_WHITESPACE_RE = re.compile(r"\s+")

_offline_whisper_lock = threading.Lock()
_offline_whisper_model: Any = None


def _is_module_installed(module_name: str) -> bool:
    return importlib.util.find_spec(module_name) is not None


def has_groq_api_key() -> bool:
    return bool(get_groq_api_key())


def get_voice_capabilities() -> dict[str, Any]:
    """Return available STT and TTS providers without downloading any models."""
    offline_tts_ready = os.name == "nt" or _is_module_installed("pyttsx3")
    return {
        "stt": {
            "groq_ready": has_groq_api_key(),
            "groq_models": DEFAULT_GROQ_STT_MODELS,
            "offline_ready": _is_module_installed("faster_whisper"),
        },
        "tts": {
            "edge_ready": _is_module_installed("edge_tts"),
            "edge_voices": EDGE_TTS_VOICES,
            "offline_ready": offline_tts_ready,
            "offline_engine": "windows-sapi5" if os.name == "nt" else "pyttsx3",
        },
    }


def _detect_audio_format(audio_bytes: bytes, filename: str) -> tuple[str, str]:
    """Resolve a safe filename and MIME type using magic bytes and extension."""
    ext = Path(filename or "recording.wav").suffix.lower()

    if len(audio_bytes) >= 12 and audio_bytes[:4] == b"RIFF" and audio_bytes[8:12] == b"WAVE":
        return "recording.wav", "audio/wav"
    if audio_bytes.startswith(b"OggS"):
        return "recording.ogg", "audio/ogg"
    if audio_bytes.startswith(b"fLaC"):
        return "recording.flac", "audio/flac"
    if audio_bytes.startswith(b"\x1a\x45\xdf\xa3"):
        return "recording.webm", "audio/webm"
    if audio_bytes.startswith((b"ID3", b"\xff\xfb", b"\xff\xf3", b"\xff\xf2")):
        return "recording.mp3", "audio/mpeg"
    if len(audio_bytes) >= 8 and audio_bytes[4:8] == b"ftyp":
        return "recording.m4a", "audio/mp4"

    if ext in SUPPORTED_AUDIO_EXTS:
        return f"recording{ext}", SUPPORTED_AUDIO_EXTS[ext]

    raise ValueError(
        "Unsupported audio format. Please record via mic or upload WAV, MP3, WebM, OGG, M4A, or FLAC."
    )


def clean_text_for_speech(text: str, max_chars: int = MAX_TTS_CHARS) -> str:
    """Strip markdown formatting and code blocks so TTS sounds natural."""
    cleaned = (text or "").strip()
    if not cleaned:
        return ""

    cleaned = _FENCED_CODE_RE.sub(" Code block omitted. ", cleaned)
    cleaned = _MD_LINK_RE.sub(r"\1", cleaned)
    cleaned = _URL_RE.sub("", cleaned)
    cleaned = _MD_SYMBOLS_RE.sub(" ", cleaned)
    cleaned = _WHITESPACE_RE.sub(" ", cleaned).strip()

    if len(cleaned) > max_chars:
        clipped = cleaned[:max_chars]
        last_break = max(clipped.rfind(". "), clipped.rfind("? "), clipped.rfind("! "))
        if last_break > max_chars // 2:
            cleaned = clipped[: last_break + 1].strip()
        else:
            cleaned = clipped.rsplit(" ", 1)[0].strip() + "..."

    return cleaned


def _transcribe_groq(
    audio_bytes: bytes,
    safe_filename: str,
    mime_type: str,
    model_name: str | None = None,
    language: str | None = None,
) -> dict[str, Any]:
    api_key = get_groq_api_key()
    if not api_key:
        raise ValueError(
            "GROQ_API_KEY .env file mein missing hai. Key add karein ya Offline STT use karein."
        )

    requested = (model_name or "").strip()
    resolved_model = (
        requested if requested in DEFAULT_GROQ_STT_MODELS else DEFAULT_GROQ_STT_MODELS[0]
    )

    data: dict[str, str] = {
        "model": resolved_model,
        "response_format": "json",
        "temperature": "0",
    }
    clean_lang = (language or "").strip().lower()
    if clean_lang and clean_lang != "auto":
        data["language"] = clean_lang

    logger.info(
        "Running Groq Whisper STT | model=%s | file=%s | bytes=%d | lang=%s",
        resolved_model,
        safe_filename,
        len(audio_bytes),
        clean_lang or "auto",
    )

    resp = requests.post(
        GROQ_TRANSCRIPTION_URL,
        headers={"Authorization": f"Bearer {api_key}"},
        data=data,
        files={"file": (safe_filename, audio_bytes, mime_type)},
        timeout=(10.0, 60.0),
    )
    resp.raise_for_status()
    payload = resp.json()
    transcript = str(payload.get("text") or "").strip()

    return {
        "provider_used": "groq",
        "model_used": resolved_model,
        "text": transcript,
        "language": clean_lang or "auto",
    }


def _transcribe_offline(
    audio_bytes: bytes,
    safe_filename: str,
    language: str | None = None,
) -> dict[str, Any]:
    global _offline_whisper_model

    if not _is_module_installed("faster_whisper"):
        raise ValueError(
            "Offline STT ke liye 'faster-whisper' installed nahi hai. "
            "Bina extra disk space ke Online (Groq Whisper) select karein."
        )

    from faster_whisper import WhisperModel

    ext = Path(safe_filename).suffix or ".wav"
    tmp_path = ""
    try:
        with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
            tmp.write(audio_bytes)
            tmp_path = tmp.name

        with _offline_whisper_lock:
            if _offline_whisper_model is None:
                _offline_whisper_model = WhisperModel("tiny", device="cpu", compute_type="int8")

            clean_lang = (language or "").strip().lower()
            kwargs: dict[str, Any] = {"beam_size": 1}
            if clean_lang and clean_lang != "auto":
                kwargs["language"] = clean_lang

            segments, info = _offline_whisper_model.transcribe(tmp_path, **kwargs)
            transcript = " ".join(seg.text.strip() for seg in segments if seg.text.strip()).strip()
            detected_lang = getattr(info, "language", clean_lang or "auto")

        return {
            "provider_used": "offline",
            "model_used": "faster-whisper-tiny",
            "text": transcript,
            "language": str(detected_lang or "auto"),
        }
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def transcribe_audio_bytes(
    audio_bytes: bytes,
    filename: str = "recording.wav",
    provider: str = "groq",
    model_name: str | None = None,
    language: str | None = None,
) -> dict[str, Any]:
    """Transcribe recorded or uploaded audio bytes into text."""
    if not audio_bytes:
        raise ValueError("Uploaded audio is empty.")
    if len(audio_bytes) > MAX_AUDIO_BYTES:
        raise ValueError("Audio file exceeds 15 MB size limit.")

    safe_filename, mime_type = _detect_audio_format(audio_bytes, filename)
    clean_provider = (provider or "groq").strip().lower()

    if clean_provider == "groq":
        return _transcribe_groq(audio_bytes, safe_filename, mime_type, model_name, language)
    if clean_provider == "offline":
        return _transcribe_offline(audio_bytes, safe_filename, language)

    raise ValueError(
        f"Unsupported STT provider: '{clean_provider}'. Choose 'groq' (Online) or 'offline'."
    )


async def _edge_tts_collect_bytes(cleaned_text: str, voice: str) -> bytes:
    import edge_tts

    communicator = edge_tts.Communicate(cleaned_text, voice=voice)
    chunks = bytearray()
    async for chunk in communicator.stream():
        if chunk.get("type") == "audio" and chunk.get("data"):
            chunks.extend(chunk["data"])
    return bytes(chunks)


def _synthesize_edge_tts(cleaned_text: str, voice: str | None = None) -> dict[str, Any]:
    if not _is_module_installed("edge_tts"):
        raise ValueError(
            "Online Neural Voice ke liye 'pip install edge-tts' chalayein, ya Offline TTS select karein."
        )

    requested_voice = (voice or "").strip()
    resolved_voice = (
        requested_voice if requested_voice in EDGE_TTS_VOICES else next(iter(EDGE_TTS_VOICES))
    )

    logger.info("Running Edge TTS | voice=%s | chars=%d", resolved_voice, len(cleaned_text))

    # Run inside a dedicated worker thread so it never conflicts with FastAPI's event loop.
    with ThreadPoolExecutor(max_workers=1) as pool:
        audio_bytes = pool.submit(
            lambda: asyncio.run(_edge_tts_collect_bytes(cleaned_text, resolved_voice))
        ).result(timeout=30)

    if not audio_bytes:
        raise RuntimeError("Edge TTS returned empty audio.")

    return {
        "provider_used": "edge",
        "voice_used": resolved_voice,
        "mime_type": "audio/mpeg",
        "audio_bytes": audio_bytes,
    }


def _synthesize_offline_tts(cleaned_text: str) -> dict[str, Any]:
    """Generate offline WAV audio via Windows SAPI5 (zero installs) or pyttsx3 fallback."""
    if os.name == "nt":
        in_path = ""
        out_path = ""
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", suffix=".txt", delete=False
            ) as fin:
                fin.write(cleaned_text)
                in_path = fin.name

            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as fout:
                out_path = fout.name

            ps_script = (
                "Add-Type -AssemblyName System.Speech; "
                "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                "$s.Rate = 0; "
                "$s.SetOutputToWaveFile($env:SM_TTS_OUT); "
                "$t = [System.IO.File]::ReadAllText($env:SM_TTS_IN, [System.Text.Encoding]::UTF8); "
                "$s.Speak($t); "
                "$s.Dispose();"
            )
            env = os.environ.copy()
            env["SM_TTS_IN"] = in_path
            env["SM_TTS_OUT"] = out_path

            proc = subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
                env=env,
                capture_output=True,
                text=True,
                timeout=25,
                check=False,
            )
            if proc.returncode != 0:
                err_msg = (proc.stderr or proc.stdout or "Unknown PowerShell TTS error").strip()
                raise RuntimeError(f"Windows offline TTS failed: {err_msg[:220]}")

            wav_bytes = Path(out_path).read_bytes()
            if not wav_bytes:
                raise RuntimeError("Windows offline TTS generated an empty WAV file.")

            return {
                "provider_used": "offline",
                "voice_used": "windows-sapi5",
                "mime_type": "audio/wav",
                "audio_bytes": wav_bytes,
            }
        finally:
            for p in (in_path, out_path):
                if p and os.path.exists(p):
                    try:
                        os.remove(p)
                    except OSError:
                        pass

    if not _is_module_installed("pyttsx3"):
        raise ValueError("Offline TTS ke liye non-Windows systems par 'pip install pyttsx3' chalayein.")

    import pyttsx3

    out_path = ""
    try:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as fout:
            out_path = fout.name
        engine = pyttsx3.init()
        engine.save_to_file(cleaned_text, out_path)
        engine.runAndWait()
        wav_bytes = Path(out_path).read_bytes()
        return {
            "provider_used": "offline",
            "voice_used": "pyttsx3",
            "mime_type": "audio/wav",
            "audio_bytes": wav_bytes,
        }
    finally:
        if out_path and os.path.exists(out_path):
            try:
                os.remove(out_path)
            except OSError:
                pass


def synthesize_speech_bytes(
    text: str,
    provider: str = "edge",
    voice: str | None = None,
) -> dict[str, Any]:
    """Convert AI response text into playable MP3 (online Edge) or WAV (offline) audio bytes."""
    cleaned = clean_text_for_speech(text)
    if not cleaned:
        raise ValueError("No speakable text found to convert to audio.")

    clean_provider = (provider or "edge").strip().lower()
    if clean_provider == "edge":
        return _synthesize_edge_tts(cleaned, voice=voice)
    if clean_provider == "offline":
        return _synthesize_offline_tts(cleaned)

    raise ValueError(
        f"Unsupported TTS provider: '{clean_provider}'. Choose 'edge' (Online) or 'offline'."
    )


if __name__ == "__main__":
    print("=== SolveMate AI: Voice Module Check ===")
    caps = get_voice_capabilities()
    print("Capabilities:", caps)
    if caps["tts"]["offline_ready"]:
        sample = synthesize_speech_bytes("SolveMate AI voice module is ready.", provider="offline")
        print(
            f"Offline TTS Test OK -> {sample['voice_used']} "
            f"({sample['mime_type']}, {len(sample['audio_bytes'])} bytes)"
        )
    print("========================================")