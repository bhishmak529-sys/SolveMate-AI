"""
Dynamic Multi-Model LLM Factory & Smart Auto-Router (Level 5 — Cached & .env Safe).
Supports installed local Ollama models plus optional Groq and Gemini APIs.
"""

import logging
import os
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse, urlunparse

import requests
from langchain_ollama import ChatOllama

from backend.app.core.config import get_settings

logger = logging.getLogger("solvemate.llm_factory")

_OLLAMA_CACHE_TTL_SECONDS = 30.0
_OLLAMA_FALLBACK_TTL_SECONDS = 2.0
_ollama_models_cache: dict[str, Any] = {"ts": 0.0, "models": None, "ok": False}

CODE_KEYWORDS = (
    "code",
    "python",
    "c++",
    "cpp",
    "javascript",
    "typescript",
    "sql",
    "bug",
    "debug",
    "error",
    "function",
    "script",
    "refactor",
    "regex",
    "html",
    "css",
    "fastapi",
    "algorithm",
)

DEFAULT_GROQ_MODELS = [
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
]

DEFAULT_GEMINI_MODELS = [
    "gemini-3.8-flash",
    "gemini-3.5-flash-lite",
]


def _read_env_or_dotenv(names: tuple[str, ...]) -> str:
    """Read the first non-empty key from process environment, falling back to project .env."""
    for name in names:
        val = os.getenv(name, "").strip()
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
                if key.strip() in names:
                    cleaned = raw_val.strip().strip('"').strip("'")
                    if cleaned:
                        return cleaned
        except OSError as exc:
            logger.warning("Could not read .env at %s: %s", env_path, exc)
    return ""


def get_gemini_api_key() -> str:
    return _read_env_or_dotenv(("GEMINI_API_KEY", "GOOGLE_API_KEY"))


def has_gemini_api_key() -> bool:
    return bool(get_gemini_api_key())


def get_groq_api_key() -> str:
    return _read_env_or_dotenv(("GROQ_API_KEY",))


def normalize_ollama_url(base_url: str) -> str:
    """Use 127.0.0.1 instead of localhost to avoid IPv6 ::1 fallback delays on Windows."""
    cleaned = base_url.rstrip("/")
    parsed = urlparse(cleaned)
    if parsed.hostname == "localhost":
        netloc = f"127.0.0.1:{parsed.port}" if parsed.port else "127.0.0.1"
        return urlunparse(parsed._replace(netloc=netloc))
    return cleaned


def list_ollama_models(force_refresh: bool = False) -> list[str]:
    """Fetch locally installed Ollama models with TTL cache (short TTL on failure)."""
    now = time.monotonic()
    cached = _ollama_models_cache.get("models")
    ttl = _OLLAMA_CACHE_TTL_SECONDS if _ollama_models_cache.get("ok") else _OLLAMA_FALLBACK_TTL_SECONDS
    if (
        not force_refresh
        and cached is not None
        and (now - float(_ollama_models_cache.get("ts", 0.0))) < ttl
    ):
        return list(cached)

    settings = get_settings()
    base_url = normalize_ollama_url(settings.ollama_base_url)
    url = f"{base_url}/api/tags"
    ok = False
    try:
        resp = requests.get(url, timeout=4.0)
        resp.raise_for_status()
        models = [
            str(item.get("name", "")).strip()
            for item in resp.json().get("models", [])
            if item.get("name")
        ]
        chat_models = [m for m in models if "embed" not in m.lower()]
        resolved = chat_models or [settings.ollama_model]
        ok = bool(chat_models)
    except Exception as exc:
        logger.warning("Could not query Ollama %s (%s); using default model.", url, exc)
        resolved = [settings.ollama_model]

    _ollama_models_cache["ts"] = now
    _ollama_models_cache["models"] = resolved
    _ollama_models_cache["ok"] = ok
    return list(resolved)


def list_available_providers(force_refresh: bool = False) -> dict[str, Any]:
    """Return available local and cloud providers with configured status."""
    settings = get_settings()
    return {
        "default_provider": "ollama",
        "default_model": settings.ollama_model,
        "ollama_models": list_ollama_models(force_refresh=force_refresh),
        "groq_configured": bool(get_groq_api_key()),
        "groq_models": DEFAULT_GROQ_MODELS,
        "gemini_configured": has_gemini_api_key(),
        "gemini_models": DEFAULT_GEMINI_MODELS,
    }


def select_auto_model(
    query: str,
    installed_models: list[str],
    default_model: str,
) -> str:
    """Automatically pick a coding-focused local model for code queries if installed."""
    lowered = query.lower()
    is_code_query = any(kw in lowered for kw in CODE_KEYWORDS)

    if is_code_query:
        for model in installed_models:
            if "coder" in model.lower() or "code" in model.lower():
                return model

    if default_model in installed_models:
        return default_model
    return installed_models[0] if installed_models else default_model


def get_chat_model(
    provider: str = "ollama",
    model_name: str | None = None,
    temperature: float = 0.0,
) -> tuple[Any, str, str]:
    """Build and return (llm_instance, resolved_provider, resolved_model_name)."""
    settings = get_settings()
    clean_provider = (provider or "ollama").strip().lower()

    if clean_provider == "ollama":
        resolved_model = (model_name or settings.ollama_model).strip()
        llm = ChatOllama(
            model=resolved_model,
            base_url=normalize_ollama_url(settings.ollama_base_url),
            temperature=temperature,
            num_ctx=settings.ollama_num_ctx,
            keep_alive="15m",
        )
        return llm, "ollama", resolved_model

    if clean_provider == "groq":
        api_key = get_groq_api_key()
        if not api_key:
            raise ValueError("GROQ_API_KEY is missing in .env.")
        try:
            from langchain_groq import ChatGroq
        except ImportError as exc:
            raise ValueError(
                "Install 'langchain-groq' (pip install langchain-groq) to use Groq."
            ) from exc

        resolved_model = (model_name or DEFAULT_GROQ_MODELS[0]).strip()
        llm = ChatGroq(
            model=resolved_model,
            api_key=api_key,
            temperature=temperature,
        )
        return llm, "groq", resolved_model

    if clean_provider == "gemini":
        api_key = get_gemini_api_key()
        if not api_key:
            raise ValueError("GEMINI_API_KEY is missing in .env.")
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI
        except ImportError as exc:
            raise ValueError(
                "Install 'langchain-google-genai' (pip install langchain-google-genai) to use Gemini."
            ) from exc

        resolved_model = (model_name or DEFAULT_GEMINI_MODELS[0]).strip()
        llm = ChatGoogleGenerativeAI(
            model=resolved_model,
            api_key=api_key,
            temperature=temperature,
        )
        return llm, "gemini", resolved_model

    raise ValueError(f"Unsupported provider: '{clean_provider}'. Use ollama, groq, or gemini.")