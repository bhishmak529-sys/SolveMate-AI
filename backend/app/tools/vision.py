"""
Vision & Image Reader Module for SolveMate AI (Level 5 — Step 29).
Supports local Ollama vision models (handles thinking variants + instruct models)
and optional Gemini Vision via langchain-google-genai.
"""

import base64
import logging
import os
import re
import time
from typing import Any

import requests

from backend.app.core.config import get_settings
from backend.app.core.llm_factory import DEFAULT_GEMINI_MODELS, normalize_ollama_url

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

_THINK_TAG_RE = re.compile(r"<think>(.*?)</think>", re.DOTALL | re.IGNORECASE)
_VISION_CACHE_TTL_SECONDS = 30.0
_VISION_EMPTY_TTL_SECONDS = 2.0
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


def _fetch_ollama_model_info(model_name: str, base_url: str) -> dict[str, Any] | None:
    """Fetch /api/show metadata for an installed Ollama model."""
    url = f"{base_url}/api/show"
    try:
        resp = requests.post(url, json={"model": model_name}, timeout=4.0)
        resp.raise_for_status()
        data = resp.json()
        return data if isinstance(data, dict) else None
    except Exception as exc:
        logger.warning("Could not inspect /api/show for '%s': %s", model_name, exc)
        return None


def _get_think_override(model_info: dict[str, Any] | None) -> bool | str | None:
    """Pick the lightest supported 'think' setting from /api/show metadata."""
    if not model_info:
        return None

    thinking_meta = model_info.get("thinking")
    if isinstance(thinking_meta, dict):
        values = thinking_meta.get("values")
        if isinstance(values, list):
            if False in values:
                return False
            for level in ("none", "minimal", "low"):
                if level in values:
                    return level
            return None

    caps = model_info.get("capabilities")
    if isinstance(caps, list) and "thinking" in [str(c).strip().lower() for c in caps]:
        return False

    return None


def _extract_content_and_thinking(message: dict[str, Any]) -> tuple[str, str]:
    """Separate visible answer content and reasoning trace (including inline <think> tags)."""
    content = str(message.get("content") or "").strip()
    thinking = str(message.get("thinking") or "").strip()

    if content:
        matches = _THINK_TAG_RE.findall(content)
        if matches:
            inline_thinking = "\n\n".join(m.strip() for m in matches if m.strip())
            cleaned = _THINK_TAG_RE.sub("", content).strip()
            if inline_thinking:
                thinking = f"{thinking}\n\n{inline_thinking}".strip() if thinking else inline_thinking
            content = cleaned

    return content, thinking


def list_ollama_vision_models(force_refresh: bool = False) -> list[str]:
    """Return locally installed Ollama models that support vision (short TTL if empty)."""
    now = time.monotonic()
    cached = _vision_models_cache.get("models")
    ttl = _VISION_CACHE_TTL_SECONDS if cached else _VISION_EMPTY_TTL_SECONDS
    if (
        not force_refresh
        and cached is not None
        and (now - float(_vision_models_cache.get("ts", 0.0))) < ttl
    ):
        return list(cached)

    settings = get_settings()
    base_url = normalize_ollama_url(settings.ollama_base_url)
    tags_url = f"{base_url}/api/tags"
    vision_models: list[str] = []

    try:
        resp = requests.get(tags_url, timeout=5.0)
        resp.raise_for_status()
        entries = resp.json().get("models", [])
    except Exception as exc:
        logger.warning("Could not query Ollama %s for vision models: %s", tags_url, exc)
        _vision_models_cache["ts"] = now
        _vision_models_cache["models"] = []
        return []

    for item in entries:
        model_name = str(item.get("name", "")).strip()
        if not model_name or "embed" in model_name.lower():
            continue

        tag_caps = item.get("capabilities")
        if isinstance(tag_caps, list):
            lower_caps = [str(c).strip().lower() for c in tag_caps]
            if "vision" in lower_caps:
                vision_models.append(model_name)
                continue
            if "embedding" in lower_caps and "completion" not in lower_caps:
                continue

        info = _fetch_ollama_model_info(model_name, base_url)
        caps = info.get("capabilities") if info else None
        if isinstance(caps, list):
            if "vision" in [str(c).strip().lower() for c in caps]:
                vision_models.append(model_name)
        elif any(hint in model_name.lower() for hint in VISION_NAME_HINTS):
            vision_models.append(model_name)

    logger.info("Detected Ollama vision models from %s: %s", base_url, vision_models)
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
        base_url = normalize_ollama_url(settings.ollama_base_url)
        vision_models = list_ollama_vision_models()
        if not vision_models:
            raise ValueError(
                "No local Ollama vision model found. Pull one first: 'ollama pull qwen3-vl:2b-instruct' "
                "(direct non-thinking model), then click Refresh Workspace."
            )

        requested = (model_name or "").strip()
        resolved_model = requested if requested in vision_models else vision_models[0]

        model_info = _fetch_ollama_model_info(resolved_model, base_url)
        think_override = _get_think_override(model_info)

        payload: dict[str, Any] = {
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
            "options": {
                "num_predict": 2048,
                "num_ctx": 8192,
            },
        }
        if think_override is not None:
            payload["think"] = think_override

        url = f"{base_url}/api/chat"
        logger.info(
            "Running Ollama vision | model=%s | file=%s | think=%s",
            resolved_model,
            filename,
            payload.get("think", "default"),
        )
        resp = requests.post(url, json=payload, timeout=180)
        if resp.status_code == 400 and "think" in payload and "think" in resp.text.lower():
            logger.info("Model '%s' rejected 'think' parameter; retrying without it.", resolved_model)
            payload.pop("think", None)
            resp = requests.post(url, json=payload, timeout=180)
        resp.raise_for_status()

        data = resp.json()
        message = data.get("message") if isinstance(data.get("message"), dict) else {}
        content, thinking = _extract_content_and_thinking(message)
        done_reason = str(data.get("done_reason") or "unknown")
        eval_count = data.get("eval_count", 0)

        logger.info(
            "Ollama vision finished | model=%s | content_len=%d | thinking_len=%d | done_reason=%s | eval_count=%s",
            resolved_model,
            len(content),
            len(thinking),
            done_reason,
            eval_count,
        )

        if content:
            answer = content
        elif thinking:
            answer = (
                f"> **Note:** `{resolved_model}` ne apna jawab `thinking` trace mein diya "
                f"(final `content` khaali tha, `done_reason={done_reason}`, `eval_count={eval_count}`). "
                "Seedhe aur fast answer ke liye `ollama pull qwen3-vl:2b-instruct` try karein.\n\n"
                f"{thinking}"
            )
        else:
            answer = (
                f"`{resolved_model}` ne khaali response diya "
                f"(`done_reason={done_reason}`, `eval_count={eval_count}`). "
                "Isse fix karne ke liye `ollama pull qwen3-vl:2b-instruct` run karein "
                "ya dropdown se `llava:latest` select karke dubara try karein."
            )

        return {
            "provider_used": "ollama",
            "model_used": resolved_model,
            "mime_type": mime_type,
            "filename": filename or "image",
            "answer": answer,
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