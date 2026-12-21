"""
Stage 1.1 Verification Script for SolveMate AI.

Verifies that Python can communicate with a locally running Ollama model
using the official langchain-ollama integration.
"""

import logging
import os
import sys
import time

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_ollama import ChatOllama

# Clean logging setup
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("solvemate.verify_llm")


def get_local_llm() -> ChatOllama:
    """Environment variables se ChatOllama model configure karta hai."""
    model_name = os.getenv("OLLAMA_MODEL", "qwen3:4b")
    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

    logger.info("Initializing ChatOllama | model=%s | base_url=%s", model_name, base_url)

    return ChatOllama(
        model=model_name,
        base_url=base_url,
        temperature=0.2,
    )


def run_verification() -> None:
    """Local LLM ko ek test prompt bhej kar response verify karta hai."""
    llm = get_local_llm()

    messages = [
        SystemMessage(
            content=(
                "You are SolveMate AI, a concise, practical problem-solving assistant. "
                "Respond in 2 short sentences."
            )
        ),
        HumanMessage(
            content="Confirm you are online and state one way you can help a user solve a complex problem."
        ),
    ]

    logger.info("Sending test prompt to local Ollama model...")
    start_time = time.perf_counter()

    try:
        response = llm.invoke(messages)
        elapsed_seconds = time.perf_counter() - start_time

        print("\n--- SolveMate AI Local LLM Response ---")
        print(response.content)
        print("---------------------------------------")
        logger.info("Success! Response received in %.2f seconds.", elapsed_seconds)

    except Exception as exc:
        logger.error("Failed to communicate with Ollama: %s", exc)
        logger.error(
            "Checklist: (1) Kya Ollama chal raha hai? (2) Kya 'ollama pull qwen3:4b' complete hua?"
        )
        sys.exit(1)


if __name__ == "__main__":
    run_verification()