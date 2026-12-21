"""
Main Tool-Calling Agent for SolveMate AI (Level 1 Foundation).

Uses the current LangChain v1 create_agent API (built on top of LangGraph)
with local Ollama inference, basic deterministic tools, and call limits.
"""

import logging
import sys
from typing import Any

from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware
from langchain_ollama import ChatOllama

from backend.app.core.config import get_settings
from backend.app.tools.basic_tools import BASIC_TOOLS

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("solvemate.main_agent")

SYSTEM_PROMPT = (
    "You are SolveMate AI, a practical, honest problem-solving agent. "
    "Use the available tools whenever exact math, today's date/time, or a deadline "
    "countdown is needed — never guess dates or arithmetic in your head.\n\n"
    "Rules:\n"
    "1. Call get_current_datetime if the user asks about today's date or time.\n"
    "2. Call days_until_deadline with a YYYY-MM-DD date for countdowns.\n"
    "3. Call safe_calculator for arithmetic expressions.\n"
    "4. If no tool is needed, answer directly and concisely.\n"
    "5. Never pretend you searched the internet or performed external actions."
)


def build_main_agent():
    """Create and return the compiled SolveMate AI tool-calling agent graph."""
    settings = get_settings()

    llm = ChatOllama(
        model=settings.ollama_model,
        base_url=settings.ollama_base_url,
        temperature=0.0,
        num_ctx=settings.ollama_num_ctx,
    )

    # Safety net: stop gracefully if the LLM keeps calling tools in a loop
    call_limiter = ModelCallLimitMiddleware(
        run_limit=6,
        exit_behavior="end",
    )

    agent = create_agent(
        model=llm,
        tools=BASIC_TOOLS,
        system_prompt=SYSTEM_PROMPT,
        middleware=[call_limiter],
    )
    return agent


def run_agent_query(user_query: str) -> dict[str, Any]:
    """Run a single user query through the main agent with strict step limits."""
    cleaned_query = user_query.strip()
    if not cleaned_query:
        raise ValueError("Query cannot be empty.")

    logger.info("Running SolveMate AI main agent...")
    agent = build_main_agent()

    result = agent.invoke(
        {"messages": [{"role": "user", "content": cleaned_query}]},
        config={"recursion_limit": 30},
    )
    return result


def print_execution_trace(result: dict[str, Any]) -> None:
    """Print each step (tool calls, tool outputs, and final answer) clearly."""
    messages = result.get("messages", [])
    print("\n--- Agent Execution Steps ---")
    for msg in messages:
        msg_type = getattr(msg, "type", "")
        tool_calls = getattr(msg, "tool_calls", None)

        if msg_type == "ai" and tool_calls:
            for call in tool_calls:
                print(f"  [AI -> TOOL CALL] {call.get('name')}({call.get('args')})")
        elif msg_type == "tool":
            tool_name = getattr(msg, "name", "tool")
            print(f"  [TOOL -> AI]      {tool_name}: {msg.content}")
        elif msg_type == "ai" and msg.content:
            print(f"\n=== Final Answer ===\n{msg.content}\n====================")


if __name__ == "__main__":
    test_query = (
        "Today I need to finish 120 pages of revision before my deadline on 2027-01-10. "
        "First check how many days are left until 2027-01-10, then calculate how many pages "
        "per day I should study using the calculator."
    )

    try:
        output = run_agent_query(test_query)
        print_execution_trace(output)
    except Exception as exc:
        logger.error("Main agent failed: %s", exc)
        sys.exit(1)