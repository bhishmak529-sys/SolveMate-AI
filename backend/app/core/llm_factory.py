"""
Dynamic Multi-Model LLM Factory & Smart Auto-Router (Level 4).
Supports all local Ollama models (auto-detected) plus optional Groq and Gemini APIs.
"""

import logging
import os
from typing import Any

import requests
from langchain_ollama import ChatOllama

from backend.app.core.config import get_settings

logger = logging.getLogger("solvemate.llm_factory")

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
    "gemini-2.5-flash",
    "gemini-2.5-pro",
]


def list_ollama_models() -> list[str]:
    """Fetch all locally installed Ollama models from /api/tags."""
    settings = get_settings()
    url = f"{settings.ollama_base_url.rstrip('/')}/api/tags"
    try:
        resp = requests.get(url, timeout=3)
        resp.raise_for_status()
        models = [
            str(item.get("name", "")).strip()
            for item in resp.json().get("models", [])
            if item.get("name")
        ]
        # Exclude embedding-only models from chat list
        chat_models = [m for m in models if "embed" not in m.lower()]
        return chat_models or [settings.ollama_model]
    except Exception as exc:
        logger.warning("Could not query Ollama /api/tags (%s); using default model.", exc)
        return [settings.ollama_model]


def list_available_providers() -> dict[str, Any]:
    """Return available local and cloud providers with configured status."""
    settings = get_settings()
    return {
        "default_provider": "ollama",
        "default_model": settings.ollama_model,
        "ollama_models": list_ollama_models(),
        "groq_configured": bool(os.getenv("GROQ_API_KEY", "").strip()),
        "groq_models": DEFAULT_GROQ_MODELS,
        "gemini_configured": bool(os.getenv("GEMINI_API_KEY", "").strip()),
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
            base_url=settings.ollama_base_url,
            temperature=temperature,
            num_ctx=settings.ollama_num_ctx,
        )
        return llm, "ollama", resolved_model

    if clean_provider == "groq":
        api_key = os.getenv("GROQ_API_KEY", "").strip()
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
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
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
            google_api_key=api_key,
            temperature=temperature,
        )
        return llm, "gemini", resolved_model

    raise ValueError(f"Unsupported provider: '{clean_provider}'. Use ollama, groq, or gemini.")


if __name__ == "__main__":
    info = list_available_providers()
    print("=== SolveMate AI: LLM Factory Check ===")
    print("Providers :", info)
    picked = select_auto_model(
        "Write a Python function to reverse a linked list",
        info["ollama_models"],
        info["default_model"],
    )
    print("Auto-Routed Code Model:", picked)
    print("=======================================")