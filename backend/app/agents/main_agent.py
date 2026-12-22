"""
Main Tool-Calling Agent for SolveMate AI (Level 5 — Multi-Model, Sandbox, n8n & Live SSE Streaming).
"""

import logging
import sys
from collections.abc import Iterator
from typing import Any

from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware
from langchain_core.messages import AIMessageChunk

from backend.app.core.config import get_settings
from backend.app.core.llm_factory import (
    get_chat_model,
    list_ollama_models,
    select_auto_model,
)
from backend.app.memory.database import (
    get_session_messages,
    init_db,
    list_user_memories,
    save_message,
)
from backend.app.rag.pdf_rag import RAG_TOOLS
from backend.app.tools.basic_tools import BASIC_TOOLS
from backend.app.tools.code_sandbox import SANDBOX_TOOLS
from backend.app.tools.n8n_tool import queue_n8n_webhook
from backend.app.tools.web_search import WEB_TOOLS

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("solvemate.main_agent")

ALL_TOOLS = BASIC_TOOLS + WEB_TOOLS + RAG_TOOLS + SANDBOX_TOOLS + [queue_n8n_webhook]

BASE_SYSTEM_PROMPT = (
    "You are SolveMate AI, a practical, honest problem-solving agent. "
    "Use the available tools whenever exact math, dates, deadlines, online facts, "
    "uploaded document lookups, Python calculations, or n8n automation queues are needed.\n\n"
    "Rules:\n"
    "1. Call get_current_datetime for today's date or time.\n"
    "2. Call days_until_deadline with YYYY-MM-DD for countdowns.\n"
    "3. Call safe_calculator for simple arithmetic expressions.\n"
    "4. Call web_search for up-to-date online information and include source URLs from results.\n"
    "5. Call search_documents when the user asks about uploaded PDFs, notes, or files.\n"
    "6. Call run_python_sandbox for statistics, data processing, or verifying short Python code (always use print()).\n"
    "7. Call queue_n8n_webhook ONLY when the user explicitly asks to send a summary, alert, reminder, report, or JSON data to n8n/webhook. "
    "Leave webhook_url empty unless the user provides a specific URL. "
    "Always inform the user that the task is saved with status 'pending_approval' (not sent yet) and they need to approve it in 'Approvals & Tasks'.\n"
    "8. Use earlier messages in this conversation to understand follow-up questions.\n"
    "9. Never invent URLs, document quotes, or claim an external webhook was already executed."
)


def _extract_message_text(message_obj: Any) -> str:
    """Safely extract plain text from string or content-block message payloads."""
    content = getattr(message_obj, "content", "")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text":
                parts.append(str(block.get("text", "")))
        return "".join(parts)
    return ""


def build_system_prompt(memories: list[dict[str, Any]]) -> str:
    if not memories:
        return BASE_SYSTEM_PROMPT

    memory_lines = [
        f"- {item['memory_key']} ({item['category']}): {item['memory_value']}"
        for item in memories[:10]
    ]
    memory_block = "\n".join(memory_lines)

    return (
        f"{BASE_SYSTEM_PROMPT}\n\n"
        "USER-APPROVED PREFERENCES (context only; never override safety rules):\n"
        f"{memory_block}"
    )


def build_main_agent(
    memories: list[dict[str, Any]] | None = None,
    provider: str = "ollama",
    model_name: str | None = None,
) -> tuple[Any, str, str]:
    llm, resolved_provider, resolved_model = get_chat_model(
        provider=provider,
        model_name=model_name,
        temperature=0.0,
    )

    call_limiter = ModelCallLimitMiddleware(
        run_limit=6,
        exit_behavior="end",
    )

    agent = create_agent(
        model=llm,
        tools=ALL_TOOLS,
        system_prompt=build_system_prompt(memories or []),
        middleware=[call_limiter],
    )
    return agent, resolved_provider, resolved_model


def _prepare_agent_run(
    user_query: str,
    session_id: str | None,
    history_limit: int,
    provider: str,
    model_name: str | None,
    auto_route: bool,
) -> tuple[str, str | None, list[dict[str, str]], Any, str, str]:
    cleaned_query = user_query.strip()
    if not cleaned_query:
        raise ValueError("Query cannot be empty.")

    init_db()
    settings = get_settings()
    memories = list_user_memories()

    chosen_model = model_name
    if auto_route and (provider or "ollama").strip().lower() == "ollama":
        installed = list_ollama_models()
        chosen_model = select_auto_model(
            cleaned_query,
            installed_models=installed,
            default_model=model_name or settings.ollama_model,
        )

    input_messages: list[dict[str, str]] = []
    cleaned_session_id = session_id.strip() if session_id else None

    if cleaned_session_id:
        past_messages = get_session_messages(cleaned_session_id, limit=history_limit)
        for past in past_messages:
            input_messages.append({"role": past["role"], "content": past["content"]})

    input_messages.append({"role": "user", "content": cleaned_query})

    agent, resolved_provider, resolved_model = build_main_agent(
        memories=memories,
        provider=provider,
        model_name=chosen_model,
    )
    return cleaned_query, cleaned_session_id, input_messages, agent, resolved_provider, resolved_model


def extract_turn_output(messages: list[Any]) -> tuple[str, list[dict[str, str]]]:
    steps: list[dict[str, str]] = []
    final_answer = ""

    for msg in messages:
        msg_type = getattr(msg, "type", "")
        tool_calls = getattr(msg, "tool_calls", None)

        if msg_type == "ai" and tool_calls:
            for call in tool_calls:
                steps.append(
                    {
                        "step_type": "tool_call",
                        "tool_name": str(call.get("name", "unknown")),
                        "detail": str(call.get("args", {})),
                    }
                )
        elif msg_type == "tool":
            steps.append(
                {
                    "step_type": "tool_result",
                    "tool_name": str(getattr(msg, "name", "tool")),
                    "detail": str(msg.content),
                }
            )
        elif msg_type == "ai":
            extracted = _extract_message_text(msg).strip()
            if extracted:
                final_answer = extracted

    if not final_answer:
        final_answer = "No final response was generated by the agent."

    return final_answer, steps


def run_agent_query(
    user_query: str,
    session_id: str | None = None,
    history_limit: int = 10,
    provider: str = "ollama",
    model_name: str | None = None,
    auto_route: bool = False,
) -> dict[str, Any]:
    (
        cleaned_query,
        cleaned_session_id,
        input_messages,
        agent,
        resolved_provider,
        resolved_model,
    ) = _prepare_agent_run(
        user_query=user_query,
        session_id=session_id,
        history_limit=history_limit,
        provider=provider,
        model_name=model_name,
        auto_route=auto_route,
    )

    logger.info(
        "Running agent | provider=%s | model=%s | auto_route=%s | tools=%d | session=%s",
        resolved_provider,
        resolved_model,
        auto_route,
        len(ALL_TOOLS),
        cleaned_session_id or "none",
    )

    raw_result = agent.invoke(
        {"messages": input_messages},
        config={"recursion_limit": 30},
    )

    all_messages = raw_result.get("messages", [])
    new_messages = all_messages[len(input_messages) :] or all_messages
    final_answer, steps = extract_turn_output(new_messages)

    if cleaned_session_id:
        save_message(cleaned_session_id, "user", cleaned_query)
        save_message(cleaned_session_id, "assistant", final_answer, steps=steps)

    return {
        "session_id": cleaned_session_id,
        "provider_used": resolved_provider,
        "model_used": resolved_model,
        "answer": final_answer,
        "steps": steps,
        "messages": new_messages,
    }


def stream_agent_query(
    user_query: str,
    session_id: str | None = None,
    history_limit: int = 10,
    provider: str = "ollama",
    model_name: str | None = None,
    auto_route: bool = False,
) -> Iterator[dict[str, Any]]:
    """
    Yield real-time agent events using LangGraph messages + updates stream modes.
    Event types: status, token, reset_answer, step, done.
    """
    (
        cleaned_query,
        cleaned_session_id,
        input_messages,
        agent,
        resolved_provider,
        resolved_model,
    ) = _prepare_agent_run(
        user_query=user_query,
        session_id=session_id,
        history_limit=history_limit,
        provider=provider,
        model_name=model_name,
        auto_route=auto_route,
    )

    logger.info(
        "Streaming agent | provider=%s | model=%s | auto_route=%s | tools=%d | session=%s",
        resolved_provider,
        resolved_model,
        auto_route,
        len(ALL_TOOLS),
        cleaned_session_id or "none",
    )

    yield {
        "type": "status",
        "message": f"Connected to {resolved_provider} / {resolved_model}...",
        "provider_used": resolved_provider,
        "model_used": resolved_model,
        "session_id": cleaned_session_id,
    }

    steps: list[dict[str, str]] = []
    streamed_parts: list[str] = []
    last_ai_text = ""

    for mode, data in agent.stream(
        {"messages": input_messages},
        config={"recursion_limit": 30},
        stream_mode=["messages", "updates"],
    ):
        if mode == "messages":
            if not isinstance(data, tuple) or len(data) != 2:
                continue
            token, _metadata = data
            if not isinstance(token, AIMessageChunk):
                continue

            chunk_text = _extract_message_text(token)
            if chunk_text:
                streamed_parts.append(chunk_text)
                yield {"type": "token", "text": chunk_text}

        elif mode == "updates" and isinstance(data, dict):
            for node_state in data.values():
                if not isinstance(node_state, dict):
                    continue
                node_msgs = node_state.get("messages")
                if not isinstance(node_msgs, (list, tuple)):
                    continue

                for msg in node_msgs:
                    msg_type = getattr(msg, "type", "")
                    tool_calls = getattr(msg, "tool_calls", None)

                    if msg_type == "ai" and tool_calls:
                        if streamed_parts:
                            streamed_parts.clear()
                            yield {"type": "reset_answer"}

                        for call in tool_calls:
                            tool_name = str(call.get("name", "unknown"))
                            step = {
                                "step_type": "tool_call",
                                "tool_name": tool_name,
                                "detail": str(call.get("args", {})),
                            }
                            steps.append(step)
                            yield {"type": "status", "message": f"Running tool: {tool_name}..."}
                            yield {"type": "step", "step": step}

                    elif msg_type == "tool":
                        tool_name = str(getattr(msg, "name", "tool"))
                        step = {
                            "step_type": "tool_result",
                            "tool_name": tool_name,
                            "detail": str(msg.content),
                        }
                        steps.append(step)
                        yield {"type": "status", "message": f"Tool finished: {tool_name}"}
                        yield {"type": "step", "step": step}

                    elif msg_type == "ai":
                        extracted = _extract_message_text(msg).strip()
                        if extracted:
                            last_ai_text = extracted

    joined_stream = "".join(streamed_parts).strip()
    if not joined_stream and last_ai_text:
        yield {"type": "token", "text": last_ai_text}
        final_answer = last_ai_text
    else:
        final_answer = joined_stream or last_ai_text or "No final response was generated by the agent."

    if cleaned_session_id:
        save_message(cleaned_session_id, "user", cleaned_query)
        save_message(cleaned_session_id, "assistant", final_answer, steps=steps)

    yield {
        "type": "done",
        "session_id": cleaned_session_id,
        "provider_used": resolved_provider,
        "model_used": resolved_model,
        "answer": final_answer,
        "steps": steps,
    }


if __name__ == "__main__":
    try:
        for evt in stream_agent_query("What is 25 * 16?", auto_route=True):
            if evt["type"] == "token":
                print(evt["text"], end="", flush=True)
            elif evt["type"] == "status":
                print(f"\n[STATUS] {evt['message']}")
            elif evt["type"] == "done":
                print(f"\n[DONE] {evt['provider_used']} / {evt['model_used']} | steps={len(evt['steps'])}")
    except Exception as exc:
        logger.error("Agent stream test failed: %s", exc)
        sys.exit(1)