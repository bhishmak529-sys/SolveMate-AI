"""
Vision & Image Reader Module for SolveMate AI (Level 5 — Fast Hybrid + 503 Resilient).
Supports explicit manual selection:
- ollama: strictly offline using installed local Ollama vision models (e.g., llava:latest)
- gemini: strictly online using Gemini Vision with automatic retry & sibling model fallback on 503
"""

import base64
import io
import logging
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

import requests
from requests.adapters import HTTPAdapter

from backend.app.core.config import get_settings
from backend.app.core.llm_factory import (
    DEFAULT_GEMINI_MODELS,
    get_gemini_api_key,
    has_gemini_api_key,
    normalize_ollama_url,
)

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
    "pixtral",
    "internvl",
)
VISION_FAMILY_HINTS = ("clip", "mllama", "qwen2vl", "qwen25vl", "qwen3vl", "vision")
NON_THINKING_HINTS = ("llava", "bakllava", "moondream", "minicpm-v")

_THINK_TAG_RE = re.compile(r"<think>(.*?)</think>", re.DOTALL | re.IGNORECASE)

_TAGS_OK_TTL_SECONDS = 60.0
_TAGS_FAIL_TTL_SECONDS = 10.0
_SHOW_OK_TTL_SECONDS = 300.0
_SHOW_FAIL_TTL_SECONDS = 30.0

_cache_lock = threading.Lock()
_tags_cache: dict[str, Any] = {"ts": 0.0, "ok": False, "entries": []}
_show_cache: dict[str, tuple[float, bool, dict[str, Any] | None]] = {}
_thread_local = threading.local()


def _get_ollama_session() -> requests.Session:
    """Thread-local keep-alive HTTP session bypassing system proxy for local Ollama."""
    session = getattr(_thread_local, "ollama_session", None)
    if session is None:
        session = requests.Session()
        session.trust_env = False
        adapter = HTTPAdapter(pool_connections=4, pool_maxsize=8)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        _thread_local.ollama_session = session
    return session


def _is_transient_gemini_error(exc: Exception) -> bool:
    """Detect temporary Google server overload / rate-limit errors (503/429/504)."""
    text = str(exc).lower()
    return any(
        marker in text
        for marker in (
            "503",
            "unavailable",
            "high demand",
            "overloaded",
            "temporarily",
            "resource_exhausted",
            "429",
            "deadline_exceeded",
            "504",
        )
    )


def detect_image_mime(image_bytes: bytes) -> str:
    """Validate image magic bytes and return canonical MIME type (PNG, JPEG, or WebP)."""
    if image_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if image_bytes.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if len(image_bytes) >= 12 and image_bytes[:4] == b"RIFF" and image_bytes[8:12] == b"WEBP":
        return "image/webp"
    raise ValueError("Unsupported or corrupted image file. Upload a valid PNG, JPEG, or WebP image.")


def _optimize_image_bytes(image_bytes: bytes, mime_type: str, max_side: int) -> tuple[bytes, str]:
    """Shrink oversized images when Pillow is installed so vision inference runs faster."""
    if len(image_bytes) < 350 * 1024:
        return image_bytes, mime_type
    try:
        from PIL import Image
    except ImportError:
        return image_bytes, mime_type

    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            width, height = img.size
            if max(width, height) <= max_side:
                return image_bytes, mime_type
            ratio = max_side / float(max(width, height))
            new_size = (max(1, int(width * ratio)), max(1, int(height * ratio)))
            resized = img.resize(new_size, Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            if mime_type == "image/png" and resized.mode in ("RGBA", "LA"):
                resized.save(buf, format="PNG", optimize=True)
                return buf.getvalue(), "image/png"
            if resized.mode != "RGB":
                resized = resized.convert("RGB")
            resized.save(buf, format="JPEG", quality=88, optimize=True)
            return buf.getvalue(), "image/jpeg"
    except Exception:
        return image_bytes, mime_type


def _fetch_ollama_tags(force_refresh: bool = False) -> tuple[list[dict[str, Any]], bool, str]:
    """Fetch and cache Ollama /api/tags once (fast 1s connect / 2s read timeout)."""
    settings = get_settings()
    base_url = normalize_ollama_url(settings.ollama_base_url)
    now = time.monotonic()

    with _cache_lock:
        ttl = _TAGS_OK_TTL_SECONDS if _tags_cache["ok"] else _TAGS_FAIL_TTL_SECONDS
        if not force_refresh and _tags_cache["ts"] > 0.0 and (now - _tags_cache["ts"]) < ttl:
            return list(_tags_cache["entries"]), bool(_tags_cache["ok"]), base_url

    tags_url = f"{base_url}/api/tags"
    entries: list[dict[str, Any]] = []
    ok = False
    try:
        resp = _get_ollama_session().get(tags_url, timeout=(1.0, 2.0))
        resp.raise_for_status()
        raw_models = resp.json().get("models", [])
        if isinstance(raw_models, list):
            entries = [item for item in raw_models if isinstance(item, dict)]
        ok = True
    except Exception as exc:
        logger.warning("Could not query Ollama %s (%s).", tags_url, type(exc).__name__)

    with _cache_lock:
        _tags_cache["ts"] = time.monotonic()
        _tags_cache["ok"] = ok
        _tags_cache["entries"] = entries

    return list(entries), ok, base_url


def _fetch_ollama_model_info(
    model_name: str,
    base_url: str,
    force_refresh: bool = False,
) -> dict[str, Any] | None:
    """Cached POST /api/show lookup for a single model."""
    now = time.monotonic()
    with _cache_lock:
        cached = _show_cache.get(model_name)
        if cached and not force_refresh:
            ts, ok, data = cached
            ttl = _SHOW_OK_TTL_SECONDS if ok else _SHOW_FAIL_TTL_SECONDS
            if (now - ts) < ttl:
                return data

    url = f"{base_url}/api/show"
    data: dict[str, Any] | None = None
    ok = False
    try:
        resp = _get_ollama_session().post(
            url,
            json={"model": model_name},
            timeout=(1.0, 2.0),
        )
        resp.raise_for_status()
        parsed = resp.json()
        if isinstance(parsed, dict):
            data = parsed
            ok = True
    except Exception as exc:
        logger.debug("Could not inspect /api/show for '%s': %s", model_name, exc)

    with _cache_lock:
        _show_cache[model_name] = (time.monotonic(), ok, data)
    return data


def _looks_like_vision_from_tag(item: dict[str, Any], model_name: str) -> bool:
    """Zero-network vision detection from /api/tags metadata and model name."""
    lowered = model_name.lower()
    if any(hint in lowered for hint in VISION_NAME_HINTS):
        return True

    tag_caps = item.get("capabilities")
    if isinstance(tag_caps, list):
        if "vision" in [str(c).strip().lower() for c in tag_caps]:
            return True

    details = item.get("details")
    if isinstance(details, dict):
        families = details.get("families")
        if isinstance(families, list):
            lower_families = [str(f).strip().lower() for f in families]
            if any(hint in fam for fam in lower_families for hint in VISION_FAMILY_HINTS):
                return True
        family = str(details.get("family") or "").strip().lower()
        if any(hint in family for hint in VISION_FAMILY_HINTS):
            return True

    return False


def get_ollama_model_lists(
    force_refresh: bool = False,
    deep_probe: bool = False,
) -> dict[str, Any]:
    """
    Return chat models, vision models, and Ollama status from a single cached /api/tags call.
    By default deep_probe=False so /api/snapshot never blocks on sequential /api/show requests.
    """
    settings = get_settings()
    entries, ollama_online, base_url = _fetch_ollama_tags(force_refresh=force_refresh)

    chat_models: list[str] = []
    vision_models: list[str] = []
    unknown_candidates: list[str] = []

    for item in entries:
        model_name = str(item.get("name", "")).strip()
        if not model_name:
            continue

        lowered = model_name.lower()
        tag_caps = item.get("capabilities")
        if isinstance(tag_caps, list):
            lower_caps = [str(c).strip().lower() for c in tag_caps]
            if "embedding" in lower_caps and "completion" not in lower_caps:
                continue
        if "embed" in lowered:
            continue

        chat_models.append(model_name)

        if _looks_like_vision_from_tag(item, model_name):
            vision_models.append(model_name)
            continue

        with _cache_lock:
            cached = _show_cache.get(model_name)
        if cached and cached[1] and isinstance(cached[2], dict):
            caps = cached[2].get("capabilities")
            if isinstance(caps, list) and "vision" in [str(c).strip().lower() for c in caps]:
                vision_models.append(model_name)
            continue

        unknown_candidates.append(model_name)

    if deep_probe and ollama_online and unknown_candidates:
        with ThreadPoolExecutor(max_workers=4) as executor:
            futures = {
                executor.submit(_fetch_ollama_model_info, name, base_url, force_refresh): name
                for name in unknown_candidates
            }
            for future in as_completed(futures):
                name = futures[future]
                try:
                    info = future.result()
                except Exception:
                    continue
                if info and isinstance(info.get("capabilities"), list):
                    if "vision" in [str(c).strip().lower() for c in info["capabilities"]]:
                        if name not in vision_models:
                            vision_models.append(name)

    if not chat_models:
        chat_models = [settings.ollama_model]

    return {
        "chat_models": chat_models,
        "vision_models": vision_models,
        "ollama_online": ollama_online,
        "ollama_base_url": base_url,
    }


def list_ollama_vision_models(force_refresh: bool = False) -> list[str]:
    """Return locally installed Ollama models that support vision."""
    return get_ollama_model_lists(
        force_refresh=force_refresh,
        deep_probe=force_refresh,
    )["vision_models"]


def _get_think_override(model_info: dict[str, Any] | None) -> bool | str | None:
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


def _run_ollama_vision(
    image_bytes: bytes,
    mime_type: str,
    cleaned_prompt: str,
    filename: str,
    model_name: str | None = None,
) -> dict[str, Any]:
    info = get_ollama_model_lists(force_refresh=False, deep_probe=False)
    base_url = info["ollama_base_url"]
    vision_models = info["vision_models"]

    if not info["ollama_online"]:
        raise requests.exceptions.ConnectionError(
            "Ollama local server respond nahi kar raha (127.0.0.1:11434)."
        )

    if not vision_models:
        raise ValueError(
            "Koi local Ollama vision model nahi mila. Ollama mein 'llava:latest' installed check karein "
            "ya Online (Gemini) select karein."
        )

    requested = (model_name or "").strip()
    resolved_model = requested if requested in vision_models else vision_models[0]

    opt_bytes, opt_mime = _optimize_image_bytes(image_bytes, mime_type, max_side=1280)
    image_b64 = base64.b64encode(opt_bytes).decode("ascii")

    think_override: bool | str | None = None
    if not any(hint in resolved_model.lower() for hint in NON_THINKING_HINTS):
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
        "keep_alive": "10m",
        "options": {
            "num_predict": 1536 if think_override is not None else 1024,
            "num_ctx": 4096,
        },
    }
    if think_override is not None:
        payload["think"] = think_override

    url = f"{base_url}/api/chat"
    logger.info(
        "Running Ollama vision | model=%s | file=%s | mime=%s | bytes=%d | think=%s",
        resolved_model,
        filename,
        opt_mime,
        len(opt_bytes),
        payload.get("think", "default"),
    )
    session = _get_ollama_session()
    resp = session.post(url, json=payload, timeout=(5.0, 120.0))
    if resp.status_code == 400 and "think" in payload and "think" in resp.text.lower():
        payload.pop("think", None)
        resp = session.post(url, json=payload, timeout=(5.0, 120.0))
    resp.raise_for_status()

    data = resp.json()
    message = data.get("message") if isinstance(data.get("message"), dict) else {}
    content, thinking = _extract_content_and_thinking(message)
    done_reason = str(data.get("done_reason") or "unknown")
    eval_count = data.get("eval_count", 0)

    if content:
        answer = content
    elif thinking:
        answer = (
            f"> **Note:** `{resolved_model}` ne apna jawab `thinking` trace mein diya "
            f"(`done_reason={done_reason}`, `eval_count={eval_count}`).\n\n{thinking}"
        )
    else:
        answer = (
            f"`{resolved_model}` ne khaali response diya "
            f"(`done_reason={done_reason}`, `eval_count={eval_count}`). "
            "Dense screenshots/OCR ke liye Online (Gemini) mode try karein."
        )

    return {
        "provider_used": "ollama",
        "model_used": resolved_model,
        "mime_type": opt_mime,
        "filename": filename or "image",
        "answer": answer,
    }


def _run_gemini_vision(
    image_bytes: bytes,
    mime_type: str,
    cleaned_prompt: str,
    filename: str,
    model_name: str | None = None,
) -> dict[str, Any]:
    api_key = get_gemini_api_key()
    if not api_key:
        raise ValueError(
            "GEMINI_API_KEY .env file mein missing hai. Key add karein ya Offline (Ollama) select karein."
        )
    try:
        from langchain_core.messages import HumanMessage
        from langchain_google_genai import ChatGoogleGenerativeAI
    except ImportError as exc:
        raise ValueError(
            "Gemini Vision ke liye 'pip install langchain-google-genai' chalayein."
        ) from exc

    opt_bytes, opt_mime = _optimize_image_bytes(image_bytes, mime_type, max_side=1800)
    image_b64 = base64.b64encode(opt_bytes).decode("ascii")

    requested = (model_name or "").strip()
    primary_model = requested if requested in DEFAULT_GEMINI_MODELS else DEFAULT_GEMINI_MODELS[0]
    candidate_models = [primary_model] + [m for m in DEFAULT_GEMINI_MODELS if m != primary_model]

    msg = HumanMessage(
        content=[
            {"type": "text", "text": cleaned_prompt},
            {"type": "image_url", "image_url": {"url": f"data:{opt_mime};base64,{image_b64}"}},
        ]
    )

    fields = getattr(ChatGoogleGenerativeAI, "model_fields", {})
    supports_thinking_level = "thinking_level" in fields or "reasoning_effort" in fields
    last_exc: Exception | None = None

    for idx, candidate in enumerate(candidate_models):
        logger.info(
            "Running Gemini vision | model=%s | attempt_candidate=%d/%d | file=%s | mime=%s | bytes=%d",
            candidate,
            idx + 1,
            len(candidate_models),
            filename,
            opt_mime,
            len(opt_bytes),
        )
        llm_kwargs: dict[str, Any] = {
            "model": candidate,
            "api_key": api_key,
            "timeout": 60,
            "max_retries": 1,
        }
        if supports_thinking_level:
            llm_kwargs["thinking_level"] = "low"

        llm = ChatGoogleGenerativeAI(**llm_kwargs)
        try:
            reply = llm.invoke([msg])
            answer = _extract_content_text(getattr(reply, "content", ""))
            return {
                "provider_used": "gemini",
                "model_used": candidate,
                "mime_type": opt_mime,
                "filename": filename or "image",
                "answer": answer or "No text response was returned by Gemini Vision.",
            }
        except Exception as exc:
            last_exc = exc
            if _is_transient_gemini_error(exc) and idx + 1 < len(candidate_models):
                logger.warning(
                    "Gemini model '%s' hit temporary load (%s); switching to '%s'.",
                    candidate,
                    type(exc).__name__,
                    candidate_models[idx + 1],
                )
                time.sleep(1.5)
                continue
            raise

    assert last_exc is not None
    raise last_exc


def analyze_image_bytes(
    image_bytes: bytes,
    prompt: str = "",
    filename: str = "image",
    provider: str = "ollama",
    model_name: str | None = None,
) -> dict[str, Any]:
    """Analyze PNG/JPEG/WebP bytes strictly with the user-chosen provider ('ollama' or 'gemini')."""
    if not image_bytes:
        raise ValueError("Uploaded image is empty.")
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise ValueError("Image exceeds 8 MB size limit.")

    mime_type = detect_image_mime(image_bytes)
    cleaned_prompt = (prompt or "").strip() or DEFAULT_VISION_PROMPT
    clean_provider = (provider or "ollama").strip().lower()

    if clean_provider == "ollama":
        return _run_ollama_vision(image_bytes, mime_type, cleaned_prompt, filename, model_name)

    if clean_provider == "gemini":
        return _run_gemini_vision(image_bytes, mime_type, cleaned_prompt, filename, model_name)

    raise ValueError(
        f"Unsupported vision provider: '{clean_provider}'. Choose 'ollama' (Offline) or 'gemini' (Online)."
    )


if __name__ == "__main__":
    print("=== SolveMate AI: Fast Vision Check ===")
    t0 = time.perf_counter()
    result = get_ollama_model_lists(force_refresh=True, deep_probe=True)
    ms = int((time.perf_counter() - t0) * 1000)
    print("Ollama Online                :", result["ollama_online"])
    print("Gemini API Key Configured    :", has_gemini_api_key())
    print("Chat Models                  :", result["chat_models"])
    print("Detected Ollama Vision Models:", result["vision_models"])
    print(f"Check Completed In           : {ms} ms")
    print("=======================================")