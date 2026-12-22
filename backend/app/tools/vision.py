"""
Vision & Image Reader Module for SolveMate AI (Level 5 — Step 29).
Supports local Ollama vision models (auto-detected via /api/show capabilities)
and optional Gemini Vision via langchain-google-genai.
"""

import base64
import logging
import os
import time
from typing import Any

import requests

from backend.app.core.config import get_settings
from backend.app.core.llm_factory import DEFAULT_GEMINI_MODELS, list_ollama_models

logger = logging.getLogger("solvemate.vision")

MAX_IMAGE_BYTES = 8 * 1024 * 1024  # 8 MB
DEFAULT_VISION_PROMPT = (
    "Analyze this image clearly. Read any visible text, code, errors, or diagrams "
    "and explain the key findings or solution step by step."
)

VISION_NAME_HINTS = (
    "vl",
    "llava",
    "vision",
    "moondream",
    "minicpm-v",
    "bakllava",
    "gemma4",
    "ocr",
)

_VISION_CACHE_TTL_SECONDS = 30.0
_vision_models_cache: dict[str, Any] = {"ts": 0.0, "models": None}


def detect_image_mime(image_bytes: bytes) -> str:
    """Validate image magic bytes and return canonical MIME type (PNG, JPEG, or WebP)."""
    if image_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if image_bytes.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if len(image_bytes) >= 12 and image_bytes[:4] == b"RIFF" and image_bytes[8:12] == b"WEBP":
        return "image/webp"
    raise ValueError("Unsupported or corrupted image file. Upload a valid PNG, JPEG, or WebP image.")


def _ollama_model_has_vision(model_name: str, base_url: str) -> bool | None:
    """Query Ollama /api/show to check whether 'vision' appears in capabilities."""
    url = f"{base_url.rstrip('/')}/api/show"
    try:
        resp = requests.post(url, json={"model": model_name}, timeout=1.5)
        resp.raise_for_status()
        caps = resp.json().get("capabilities")
        if isinstance(caps, list):
            return "vision" in [str(c).strip().lower() for c in caps]
        return None
    except Exception as exc:
        logger.debug("Could not inspect /api/show for '%s': %s", model_name, exc)
        return None


def list_ollama_vision_models(force_refresh: bool = False) -> list[str]:
    """Return locally installed Ollama models that support vision (cached for 30s)."""
    now = time.monotonic()
    cached = _vision_models_cache.get("models")
    if (
        not force_refresh
        and cached is not None
        and (now - float(_vision_models_cache.get("ts", 0.0))) < _VISION_CACHE_TTL_SECONDS
    ):
        return list(cached)

    settings = get_settings()
    installed = list_ollama_models(force_refresh=force_refresh)
    vision_models: list[str] = []

    for model_name in installed:
        has_vision = _ollama_model_has_vision(model_name, settings.ollama_base_url)
        if has_vision is True:
            vision_models.append(model_name)
        elif has_vision is None and any(hint in model_name.lower() for hint in VISION_NAME_HINTS):
            vision_models.append(model_name)

    _vision_models_cache["ts"] = now
    _vision_models_cache["models"] = vision_models
    return list(vision_models)


def _extract_content_text(content: Any) -> str:
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text":
                parts.append(str(block.get("text", "")))
        return "".join(parts).strip()
    return str(content).strip()


def analyze_image_bytes(
    image_bytes: bytes,
    prompt: str = "",
    filename: str = "image",
    provider: str = "ollama",
    model_name: str | None = None,
) -> dict[str, Any]:
    """Analyze PNG/JPEG/WebP image bytes with local Ollama Vision or Gemini Vision."""
    if not image_bytes:
        raise ValueError("Uploaded image is empty.")
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise ValueError("Image exceeds 8 MB size limit.")

    mime_type = detect_image_mime(image_bytes)
    cleaned_prompt = (prompt or "").strip() or DEFAULT_VISION_PROMPT
    clean_provider = (provider or "ollama").strip().lower()
    image_b64 = base64.b64encode(image_bytes).decode("ascii")

    if clean_provider == "ollama":
        settings = get_settings()
        vision_models = list_ollama_vision_models()
        if not vision_models:
            raise ValueError(
                "No local Ollama vision model found. Pull one first: 'ollama pull qwen3-vl:4b' "
                "(or 'ollama pull qwen3-vl:2b' for faster light usage), then click Refresh Workspace."
            )

        requested = (model_name or "").strip()
        resolved_model = requested if requested in vision_models else vision_models[0]

        payload = {
            "model": resolved_model,
            "messages": [
                {
                    "role": "user",
                    "content": cleaned_prompt,
                    "images": [image_b64],
                }
            ],
            "stream": False,
            "keep_alive": "15m",
        }
        url = f"{settings.ollama_base_url.rstrip('/')}/api/chat"
        logger.info("Running Ollama vision | model=%s | file=%s", resolved_model, filename)
        resp = requests.post(url, json=payload, timeout=180)
        resp.raise_for_status()
        data = resp.json()
        answer = str(data.get("message", {}).get("content", "")).strip()
        return {
            "provider_used": "ollama",
            "model_used": resolved_model,
            "mime_type": mime_type,
            "filename": filename or "image",
            "answer": answer or "No text response was returned by the vision model.",
        }

    if clean_provider == "gemini":
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            raise ValueError("GEMINI_API_KEY is missing in .env.")
        try:
            from langchain_core.messages import HumanMessage
            from langchain_google_genai import ChatGoogleGenerativeAI
        except ImportError as exc:
            raise ValueError(
                "Install 'langchain-google-genai' (pip install langchain-google-genai) to use Gemini Vision."
            ) from exc

        resolved_model = (model_name or DEFAULT_GEMINI_MODELS[0]).strip()
        logger.info("Running Gemini vision | model=%s | file=%s", resolved_model, filename)
        llm = ChatGoogleGenerativeAI(
            model=resolved_model,
            google_api_key=api_key,
            temperature=0.1,
        )
        msg = HumanMessage(
            content=[
                {"type": "text", "text": cleaned_prompt},
                {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{image_b64}"}},
            ]
        )
        reply = llm.invoke([msg])
        answer = _extract_content_text(getattr(reply, "content", ""))
        return {
            "provider_used": "gemini",
            "model_used": resolved_model,
            "mime_type": mime_type,
            "filename": filename or "image",
            "answer": answer or "No text response was returned by Gemini Vision.",
        }

    raise ValueError(
        f"Unsupported vision provider: '{clean_provider}'. Use 'ollama' or 'gemini'."
    )


if __name__ == "__main__":
    print("=== SolveMate AI: Vision Model Check ===")
    print("Detected Ollama Vision Models:", list_ollama_vision_models(force_refresh=True))
    print("========================================")