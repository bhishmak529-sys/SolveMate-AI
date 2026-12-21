"""
SolveMate AI — Level 2 Complete Streamlit Frontend
(Sessions, Consent-Based Memory, Web Search, and Document RAG).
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


def call_backend(
    method: str,
    endpoint: str,
    payload: dict[str, Any] | None = None,
    files: dict[str, Any] | None = None,
    timeout: int = REQUEST_TIMEOUT_SECONDS,
) -> tuple[Any | None, str | None]:
    url = f"{BACKEND_URL}{endpoint}"
    try:
        response = requests.request(
            method=method.upper(),
            url=url,
            json=payload,
            files=files,
            timeout=timeout,
        )
        response.raise_for_status()
        return response.json(), None
    except requests.exceptions.ConnectionError:
        return None, "Cannot connect to FastAPI backend. Make sure uvicorn is running."
    except requests.exceptions.Timeout:
        return None, f"Request timed out after {timeout}s. Check Ollama."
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


def init_session_state() -> None:
    if "active_session_id" not in st.session_state:
        st.session_state.active_session_id = None
    if "messages" not in st.session_state:
        st.session_state.messages = []


def load_session_into_chat(session_id: str) -> str | None:
    data, error = call_backend("GET", f"/api/sessions/{session_id}/messages?limit=50", timeout=15)
    if error:
        return error

    st.session_state.active_session_id = session_id
    st.session_state.messages = [
        {
            "role": msg.get("role", "assistant"),
            "content": msg.get("content", ""),
            "steps": msg.get("steps", []),
        }
        for msg in (data or [])
    ]
    return None


def start_new_chat() -> None:
    st.session_state.active_session_id = None
    st.session_state.messages = []


# --- UI Rendering Helpers ---


def render_execution_steps(steps: list[dict[str, Any]]) -> None:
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
    with st.sidebar:
        st.title("SolveMate AI")
        st.caption("Think. Research. Plan. Execute. Verify.")
        st.divider()

        page = st.radio(
            "Navigation",
            options=["AI Chat", "Task Planner", "Documents (RAG)", "Memory Management"],
        )

        st.divider()
        st.subheader("System Status")
        health, health_err = call_backend("GET", "/health", timeout=5)
        if health:
            st.success(f"Backend: {health.get('status', 'ok').upper()}")
            st.caption(f"Model: `{health.get('model', 'unknown')}`")
            st.caption(f"API: `{BACKEND_URL}`")
        else:
            st.error(health_err or "Backend unavailable")

        if page == "AI Chat":
            st.divider()
            st.subheader("Chat Sessions")

            if st.button("+ New Chat", type="primary", width="stretch"):
                start_new_chat()
                st.rerun()

            sessions, sess_err = call_backend("GET", "/api/sessions", timeout=10)
            if sess_err:
                st.caption(f"Could not load sessions: {sess_err}")
            elif not sessions:
                st.caption("No saved chats yet. Send a message to start one.")
            else:
                for sess in sessions[:15]:
                    sid = sess.get("session_id", "")
                    raw_title = sess.get("title", "Untitled Chat").strip()
                    label = raw_title if len(raw_title) <= 32 else f"{raw_title[:29]}..."
                    is_active = sid == st.session_state.active_session_id

                    if st.button(
                        label,
                        key=f"session_btn_{sid}",
                        type="primary" if is_active else "secondary",
                        width="stretch",
                    ):
                        load_err = load_session_into_chat(sid)
                        if load_err:
                            st.error(load_err)
                        else:
                            st.rerun()

            if st.session_state.active_session_id:
                st.divider()
                if st.button("Delete Current Chat", width="stretch"):
                    _, del_err = call_backend(
                        "DELETE",
                        f"/api/sessions/{st.session_state.active_session_id}",
                        timeout=10,
                    )
                    if del_err:
                        st.error(del_err)
                    else:
                        start_new_chat()
                        st.rerun()

        st.divider()
        st.caption("Level 2 active: Sessions, Memory, Web Search & Document RAG.")

    return page


def render_chat_page() -> None:
    st.header("AI Chat")
    if st.session_state.active_session_id:
        st.caption(f"Active Session: `{st.session_state.active_session_id}` (Saved in SQLite)")
    else:
        st.caption("New conversation — saved automatically in SQLite when you send a message.")

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg["role"] == "assistant":
                render_execution_steps(msg.get("steps", []))

    user_prompt = st.chat_input(
        "Ask anything (math, deadlines, web search, or questions about uploaded PDFs)...",
        max_chars=2000,
    )

    if user_prompt:
        st.session_state.messages.append({"role": "user", "content": user_prompt})
        with st.chat_message("user"):
            st.markdown(user_prompt)

        payload: dict[str, Any] = {"message": user_prompt}
        if st.session_state.active_session_id:
            payload["session_id"] = st.session_state.active_session_id

        with st.chat_message("assistant"):
            with st.spinner("SolveMate AI is thinking, checking memory and tools..."):
                data, error = call_backend("POST", "/api/chat", payload=payload)

            if error:
                st.error(error)
                st.session_state.messages.append(
                    {"role": "assistant", "content": f"Error: {error}", "steps": []}
                )
            elif data:
                st.session_state.active_session_id = data.get("session_id")
                st.session_state.messages.append(
                    {
                        "role": "assistant",
                        "content": data.get("answer", "No response returned."),
                        "steps": data.get("steps", []),
                    }
                )
                st.rerun()


def render_planner_page() -> None:
    st.header("Task Planner")
    st.caption("Steps shown here are proposed actions only.")

    problem_text = st.text_area(
        "Describe your problem in detail:",
        placeholder="Example: I have exams in 3 weeks with 4 tough subjects...",
        height=140,
        max_chars=2000,
    )

    if st.button("Generate Action Plan", type="primary", width="stretch"):
        cleaned = problem_text.strip()
        if not cleaned:
            st.warning("Please describe your problem first.")
            return

        with st.spinner("Analyzing problem and creating a structured plan..."):
            data, error = call_backend("POST", "/api/plan", payload={"message": cleaned})

        if error or not data:
            st.error(error or "Empty response from backend.")
            return

        plan = data.get("plan", {})
        quality_issues = data.get("quality_issues", [])

        st.subheader("Problem Analysis")
        st.markdown(f"**Category:** `{plan.get('category', 'general')}`")
        st.markdown(f"**Summary:** {plan.get('problem_summary', '')}")

        st.subheader("Proposed Action Steps")
        for idx, step in enumerate(plan.get("action_steps", []), start=1):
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


def render_documents_page() -> None:
    st.header("Documents (RAG)")
    st.caption("Upload PDF, TXT, or Markdown files. Ask questions about them in AI Chat.")

    uploaded_file = st.file_uploader(
        "Choose a document (max 10 MB)",
        type=["pdf", "txt", "md"],
    )

    if uploaded_file is not None:
        if st.button("Upload & Index Document", type="primary"):
            with st.spinner(f"Indexing {uploaded_file.name} with local Ollama embeddings..."):
                files_payload = {
                    "file": (
                        uploaded_file.name,
                        uploaded_file.getvalue(),
                        uploaded_file.type or "application/octet-stream",
                    )
                }
                data, err = call_backend(
                    "POST",
                    "/api/documents/upload",
                    files=files_payload,
                    timeout=180,
                )
            if err:
                st.error(err)
            elif data:
                st.success(
                    f"Indexed `{data.get('filename')}` "
                    f"({data.get('page_count')} page(s), {data.get('chunk_count')} chunk(s))."
                )
                st.rerun()

    st.divider()
    st.subheader("Indexed Documents")

    docs, docs_err = call_backend("GET", "/api/documents", timeout=15)
    if docs_err:
        st.error(docs_err)
        return

    if not docs:
        st.info("No documents uploaded yet.")
        return

    for doc in docs:
        doc_id = doc.get("id")
        with st.container(border=True):
            info_col, btn_col = st.columns([5, 1])
            with info_col:
                st.markdown(f"**`{doc.get('filename', '')}`**")
                st.caption(
                    f"Pages: {doc.get('page_count', 0)} | "
                    f"Chunks: {doc.get('chunk_count', 0)} | "
                    f"Added: {doc.get('created_at', '')}"
                )
            with btn_col:
                if st.button("Delete", key=f"del_doc_{doc_id}", width="stretch"):
                    _, del_err = call_backend("DELETE", f"/api/documents/{doc_id}", timeout=15)
                    if del_err:
                        st.error(del_err)
                    else:
                        st.rerun()


def render_memory_page() -> None:
    st.header("Memory Management")
    st.caption("Stored locally in SQLite only with your explicit consent.")

    st.subheader("Add or Update a Preference")
    with st.form("add_memory_form", clear_on_submit=True):
        col1, col2 = st.columns([2, 1])
        with col1:
            memory_key = st.text_input(
                "Preference Key",
                placeholder="e.g., preferred_style, study_goal",
                max_chars=100,
            )
        with col2:
            category = st.selectbox("Category", options=["preference", "goal", "workflow", "general"])

        memory_value = st.text_area(
            "What should SolveMate AI remember?",
            placeholder="e.g., Keep answers concise with numbered steps.",
            height=90,
            max_chars=500,
        )

        consent_given = st.checkbox(
            "I explicitly give consent to store this preference locally in SQLite.",
            value=False,
        )

        if st.form_submit_button("Save Preference", type="primary"):
            if not memory_key.strip() or not memory_value.strip():
                st.warning("Both Preference Key and Value are required.")
            elif not consent_given:
                st.error("Consent is required before saving any user memory.")
            else:
                _, save_err = call_backend(
                    "POST",
                    "/api/memories",
                    payload={
                        "memory_key": memory_key.strip(),
                        "memory_value": memory_value.strip(),
                        "category": category,
                        "consent_given": True,
                    },
                    timeout=15,
                )
                if save_err:
                    st.error(save_err)
                else:
                    st.success(f"Saved preference `{memory_key.strip().lower()}`.")
                    st.rerun()

    st.divider()
    st.subheader("Saved Preferences")

    memories, mem_err = call_backend("GET", "/api/memories", timeout=15)
    if mem_err:
        st.error(mem_err)
        return

    if not memories:
        st.info("No saved memories yet.")
        return

    for item in memories:
        mem_id = item.get("id")
        with st.container(border=True):
            info_col, btn_col = st.columns([5, 1])
            with info_col:
                st.markdown(
                    f"**`{item.get('memory_key', '')}`** &nbsp;·&nbsp; *{item.get('category', 'preference')}*"
                )
                st.write(item.get("memory_value", ""))
                st.caption(f"Updated: {item.get('updated_at', '')}")
            with btn_col:
                if st.button("Delete", key=f"del_mem_{mem_id}", width="stretch"):
                    _, del_err = call_backend("DELETE", f"/api/memories/{mem_id}", timeout=15)
                    if del_err:
                        st.error(del_err)
                    else:
                        st.rerun()


def main() -> None:
    init_session_state()
    active_page = render_sidebar()

    if active_page == "AI Chat":
        render_chat_page()
    elif active_page == "Task Planner":
        render_planner_page()
    elif active_page == "Documents (RAG)":
        render_documents_page()
    else:
        render_memory_page()


if __name__ == "__main__":
    main()