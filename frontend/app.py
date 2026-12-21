"""
SolveMate AI — Level 1 Streamlit Frontend.

Connects to the local FastAPI backend over HTTP/JSON to provide:
1. AI Chat with transparent tool execution steps.
2. Structured Task Planner with quality-check warnings.
"""

import os
from typing import Any

import requests
import streamlit as st

BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")
REQUEST_TIMEOUT_SECONDS = 120

st.set_page_config(
    page_title="SolveMate AI",
    layout="wide",
    initial_sidebar_state="expanded",
)


# --- Backend API Helpers ---


def check_backend_health() -> tuple[dict[str, Any] | None, str | None]:
    """Call GET /health to verify FastAPI is reachable."""
    try:
        response = requests.get(f"{BACKEND_URL}/health", timeout=5)
        response.raise_for_status()
        return response.json(), None
    except requests.exceptions.ConnectionError:
        return None, "Backend offline. Start FastAPI in Terminal 1."
    except requests.exceptions.RequestException as exc:
        return None, f"Health check failed: {exc}"


def call_backend_post(
    endpoint: str, payload: dict[str, Any]
) -> tuple[dict[str, Any] | None, str | None]:
    """Send a POST JSON request to the FastAPI backend with safe error handling."""
    try:
        response = requests.post(
            f"{BACKEND_URL}{endpoint}",
            json=payload,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        return response.json(), None
    except requests.exceptions.ConnectionError:
        return None, "Cannot connect to FastAPI backend. Make sure Terminal 1 is running."
    except requests.exceptions.Timeout:
        return None, f"Request timed out after {REQUEST_TIMEOUT_SECONDS}s. Check Ollama."
    except requests.exceptions.HTTPError as exc:
        detail = "Backend returned an error."
        if exc.response is not None:
            try:
                detail = str(exc.response.json().get("detail", detail))
            except ValueError:
                pass
        return None, detail
    except requests.exceptions.RequestException as exc:
        return None, f"Unexpected network error: {exc}"


# --- UI Rendering Helpers ---


def render_execution_steps(steps: list[dict[str, Any]]) -> None:
    """Display tool calls and tool outputs transparently inside an expander."""
    if not steps:
        return

    with st.expander(f"Agent Execution Steps ({len(steps)})", expanded=False):
        for step in steps:
            step_type = step.get("step_type", "")
            tool_name = step.get("tool_name", "unknown")
            detail = step.get("detail", "")

            if step_type == "tool_call":
                st.markdown(f"**Call -> `{tool_name}`**")
                st.code(detail, language="text")
            elif step_type == "tool_result":
                st.markdown(f"**Result <- `{tool_name}`**")
                st.info(detail)


def render_sidebar() -> str:
    """Render navigation and live backend health status in the sidebar."""
    with st.sidebar:
        st.title("SolveMate AI")
        st.caption("Think. Research. Plan. Execute. Verify.")
        st.divider()

        page = st.radio(
            "Navigation",
            options=["AI Chat", "Task Planner"],
        )

        st.divider()
        st.subheader("System Status")
        health, error = check_backend_health()
        if health:
            st.success(f"Backend: {health.get('status', 'ok').upper()}")
            st.caption(f"Model: `{health.get('model', 'unknown')}`")
            st.caption(f"API: `{BACKEND_URL}`")
        else:
            st.error(error or "Backend unavailable")

        if page == "AI Chat":
            if st.button("Clear Chat History", width="stretch"):
                st.session_state.messages = []
                st.rerun()

        st.divider()
        st.caption("Level 1 active: Local AI Chat & Planner. Research, RAG, and n8n come in Level 2-3.")

    return page


def render_chat_page() -> None:
    """Render the interactive chat interface backed by POST /api/chat."""
    st.header("AI Chat")
    st.caption(
        "Ask a problem involving dates, deadlines, or calculations. "
        "Tool calls and results are shown under each reply."
    )

    if "messages" not in st.session_state:
        st.session_state.messages = []

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg["role"] == "assistant":
                render_execution_steps(msg.get("steps", []))

    user_prompt = st.chat_input(
        "Describe your problem (max 2000 characters)...",
        max_chars=2000,
    )

    if user_prompt:
        st.session_state.messages.append({"role": "user", "content": user_prompt})
        with st.chat_message("user"):
            st.markdown(user_prompt)

        with st.chat_message("assistant"):
            with st.spinner("SolveMate AI is thinking and checking tools..."):
                data, error = call_backend_post("/api/chat", {"message": user_prompt})

            if error:
                st.error(error)
                st.session_state.messages.append(
                    {"role": "assistant", "content": f"Error: {error}", "steps": []}
                )
            elif data:
                answer = data.get("answer", "No response returned.")
                steps = data.get("steps", [])
                st.markdown(answer)
                render_execution_steps(steps)
                st.session_state.messages.append(
                    {"role": "assistant", "content": answer, "steps": steps}
                )


def render_planner_page() -> None:
    """Render the structured problem planner backed by POST /api/plan."""
    st.header("Task Planner")
    st.caption(
        "Note: Steps shown here are proposed actions only. "
        "No external tasks are executed automatically in Level 1."
    )

    problem_text = st.text_area(
        "Describe your problem in detail:",
        placeholder=(
            "Example: I have college exams in 3 weeks with 4 tough subjects "
            "and I keep getting distracted by my phone."
        ),
        height=140,
        max_chars=2000,
    )

    if st.button("Generate Action Plan", type="primary", width="stretch"):
        cleaned = problem_text.strip()
        if not cleaned:
            st.warning("Please describe your problem first.")
            return

        with st.spinner("Analyzing problem and creating a structured plan..."):
            data, error = call_backend_post("/api/plan", {"message": cleaned})

        if error:
            st.error(error)
            return

        if not data:
            st.error("Empty response from backend.")
            return

        plan = data.get("plan", {})
        quality_issues = data.get("quality_issues", [])

        st.subheader("Problem Analysis")
        st.markdown(f"**Category:** `{plan.get('category', 'general')}`")
        st.markdown(f"**Summary:** {plan.get('problem_summary', '')}")

        st.subheader("Proposed Action Steps")
        action_steps = plan.get("action_steps", [])
        for idx, step in enumerate(action_steps, start=1):
            st.markdown(f"{idx}. {step}")

        questions = plan.get("clarification_questions", [])
        if plan.get("needs_clarification") and questions:
            st.subheader("Clarification Questions")
            for idx, question in enumerate(questions, start=1):
                st.markdown(f"{idx}. {question}")

        if quality_issues:
            st.warning("Quality Check Warnings:\n" + "\n".join(f"- {item}" for item in quality_issues))
        else:
            st.success("Quality Check Passed: action steps and questions are properly separated.")


def main() -> None:
    """Main Streamlit app entrypoint."""
    active_page = render_sidebar()
    if active_page == "AI Chat":
        render_chat_page()
    else:
        render_planner_page()


if __name__ == "__main__":
    main()