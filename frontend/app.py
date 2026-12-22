"""
SolveMate AI — Level 5 Bento Command Center UI (SSE Streaming + Vision + Voice + HITL n8n Bridge).
Features:
- Real-time word-by-word SSE streaming + live tool status trace in AI Chat
- Voice Command Mode (Mic Speech-to-Text via Groq/Offline + Listen Audio via Edge/Windows TTS)
- Vision Studio with direct Offline (Ollama) / Online (Gemini) switch
- Workflow Studio -> n8n Human-in-the-Loop (HITL) Approval Bridge
- Instant Command Bar + Elevated Bento Box Cards + /api/snapshot cache
"""

import json
import os
from typing import Any

import requests
import streamlit as st

from ui_components import (
    THEMES,
    inject_custom_css,
    render_bento_card_header,
    render_brand_block,
    render_capability_matrix,
    render_hero,
    render_kpi_grid,
    render_pipeline_stepper,
    render_section_heading,
    render_status_card,
    status_badge_html,
)

BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")
REQUEST_TIMEOUT_SECONDS = 180
DEFAULT_N8N_URL = "http://localhost:5678/webhook/solvemate"

st.set_page_config(
    page_title="SolveMate AI · Command Center",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_resource
def get_http_session() -> requests.Session:
    session = requests.Session()
    adapter = requests.adapters.HTTPAdapter(pool_connections=8, pool_maxsize=16)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session


# --- Backend API Layer ---


def call_backend(
    method: str,
    endpoint: str,
    payload: dict[str, Any] | None = None,
    data: dict[str, Any] | None = None,
    files: dict[str, Any] | None = None,
    timeout: int = REQUEST_TIMEOUT_SECONDS,
) -> tuple[Any | None, str | None]:
    url = f"{BACKEND_URL}{endpoint}"
    try:
        response = get_http_session().request(
            method=method.upper(),
            url=url,
            json=payload,
            data=data,
            files=files,
            timeout=timeout,
        )
        response.raise_for_status()
        return response.json(), None
    except requests.exceptions.ConnectionError:
        return None, "Cannot connect to FastAPI backend. Start uvicorn on port 8000."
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


def call_backend_bytes(
    method: str,
    endpoint: str,
    payload: dict[str, Any] | None = None,
    timeout: int = 45,
) -> tuple[bytes | None, str, str | None]:
    """Call backend endpoint that returns binary audio bytes (e.g., /api/voice/speak)."""
    url = f"{BACKEND_URL}{endpoint}"
    try:
        response = get_http_session().request(
            method=method.upper(),
            url=url,
            json=payload,
            timeout=timeout,
        )
        response.raise_for_status()
        mime = response.headers.get("content-type", "audio/mpeg").split(";")[0].strip()
        return response.content, mime, None
    except requests.exceptions.ConnectionError:
        return None, "", "Cannot connect to FastAPI backend. Start uvicorn on port 8000."
    except requests.exceptions.Timeout:
        return None, "", f"Voice request timed out after {timeout}s."
    except requests.exceptions.HTTPError as exc:
        detail = "Backend returned an error."
        if exc.response is not None:
            try:
                detail = str(exc.response.json().get("detail", detail))
            except ValueError:
                pass
        return None, "", detail
    except requests.exceptions.RequestException as exc:
        return None, "", f"Unexpected network error: {exc}"


def stream_chat_sse(payload: dict[str, Any]):
    """Yield (event_name, json_data) tuples from POST /api/chat/stream."""
    url = f"{BACKEND_URL}/api/chat/stream"
    with get_http_session().post(
        url,
        json=payload,
        headers={"Accept": "text/event-stream"},
        stream=True,
        timeout=(10, REQUEST_TIMEOUT_SECONDS),
    ) as resp:
        resp.raise_for_status()
        event_name = "message"
        data_lines: list[str] = []

        for raw_line in resp.iter_lines(decode_unicode=True):
            if raw_line is None:
                continue
            line = raw_line.rstrip("\r\n")
            if not line:
                if data_lines:
                    raw_payload = "\n".join(data_lines)
                    data_lines = []
                    try:
                        yield event_name, json.loads(raw_payload)
                    except json.JSONDecodeError:
                        pass
                    event_name = "message"
                continue
            if line.startswith(":"):
                continue
            if line.startswith("event:"):
                event_name = line[6:].strip()
            elif line.startswith("data:"):
                data_lines.append(line[5:].lstrip())

        if data_lines:
            try:
                yield event_name, json.loads("\n".join(data_lines))
            except json.JSONDecodeError:
                pass


DEFAULT_MODELS_INFO: dict[str, Any] = {
    "default_provider": "ollama",
    "default_model": "qwen3:4b",
    "ollama_models": ["qwen3:4b"],
    "groq_configured": False,
    "groq_models": ["openai/gpt-oss-120b", "openai/gpt-oss-20b"],
    "gemini_configured": False,
    "gemini_models": ["gemini-3.8-flash", "gemini-3.5-flash-lite"],
}

DEFAULT_VOICE_INFO: dict[str, Any] = {
    "stt": {
        "groq_ready": False,
        "groq_models": ["whisper-large-v3-turbo", "whisper-large-v3"],
        "offline_ready": False,
    },
    "tts": {
        "edge_ready": False,
        "edge_voices": {
            "en-IN-NeerjaNeural": "Indian English (Neerja · Female)",
            "en-IN-PrabhatNeural": "Indian English (Prabhat · Male)",
            "hi-IN-SwaraNeural": "Hindi (Swara · Female)",
            "hi-IN-MadhurNeural": "Hindi (Madhur · Male)",
        },
        "offline_ready": True,
        "offline_engine": "windows-sapi5",
    },
}


@st.cache_data(ttl=15, show_spinner=False)
def _fetch_snapshot_cached(backend_url: str, refresh_models: bool = False) -> dict[str, Any]:
    endpoint = "/api/snapshot?refresh_models=true" if refresh_models else "/api/snapshot"
    data, err = call_backend("GET", endpoint, timeout=12)
    if err or not data:
        return {
            "health": None,
            "health_err": err or "Backend unavailable",
            "models": DEFAULT_MODELS_INFO,
            "vision_models": [],
            "vision_gemini_ready": False,
            "voice": DEFAULT_VOICE_INFO,
            "n8n_webhook_url": DEFAULT_N8N_URL,
            "sessions": [],
            "tasks": [],
            "documents": [],
            "memories": [],
            "checklists": [],
        }

    return {
        "health": data.get("health"),
        "health_err": None,
        "models": data.get("models") or DEFAULT_MODELS_INFO,
        "vision_models": data.get("vision_models") or [],
        "vision_gemini_ready": bool(data.get("vision_gemini_ready", False)),
        "voice": data.get("voice") or DEFAULT_VOICE_INFO,
        "n8n_webhook_url": data.get("n8n_webhook_url") or DEFAULT_N8N_URL,
        "sessions": data.get("sessions") or [],
        "tasks": data.get("tasks") or [],
        "documents": data.get("documents") or [],
        "memories": data.get("memories") or [],
        "checklists": data.get("checklists") or [],
    }


def invalidate_workspace_cache() -> None:
    _fetch_snapshot_cached.clear()


# --- Session State & Fast Single-Pass Callbacks ---


def init_session_state() -> None:
    defaults: dict[str, Any] = {
        "active_page": "Command Center",
        "ui_theme": "Obsidian Crimson",
        "selected_provider": "ollama",
        "selected_model": "qwen3:4b",
        "auto_route": True,
        "active_session_id": None,
        "messages": [],
        "last_workflow": None,
        "wf_run_nonce": 0,
        "wf_n8n_notice": None,
        "queued_prompt": None,
        "ui_error": None,
        "force_refresh_models": False,
        "vision_provider": "ollama",
        "vision_prompt": (
            "Read any text, code, error messages, or diagrams in this image "
            "and explain the key findings or fix step by step."
        ),
        "vision_result": None,
        "voice_stt_provider": "groq",
        "voice_stt_language": "auto",
        "voice_tts_provider": "edge",
        "voice_tts_voice": "en-IN-NeerjaNeural",
        "voice_auto_speak": False,
        "voice_audio_nonce": 0,
        "voice_last_audio": None,
        "sandbox_code": (
            "import statistics\n"
            "scores = [78, 84, 91, 88, 95, 82]\n"
            "print('Count :', len(scores))\n"
            "print('Mean  :', round(statistics.mean(scores), 2))\n"
            "print('Median:', statistics.median(scores))\n"
        ),
        "sandbox_result": None,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def set_page_cb(page_name: str) -> None:
    st.session_state.active_page = page_name


def launch_prompt_in_chat_cb(prompt_text: str) -> None:
    st.session_state.active_session_id = None
    st.session_state.messages = []
    st.session_state.voice_last_audio = None
    st.session_state.queued_prompt = prompt_text
    st.session_state.active_page = "AI Chat"


def set_vision_prompt_cb(prompt_text: str) -> None:
    st.session_state.vision_prompt = prompt_text


def load_session_into_chat(session_id: str) -> str | None:
    data, error = call_backend("GET", f"/api/sessions/{session_id}/messages?limit=50", timeout=10)
    if error:
        return error

    st.session_state.active_session_id = session_id
    st.session_state.voice_last_audio = None
    st.session_state.messages = [
        {
            "role": msg.get("role", "assistant"),
            "content": msg.get("content", ""),
            "steps": msg.get("steps", []),
        }
        for msg in (data or [])
    ]
    return None


def select_session_cb(session_id: str, go_to_chat: bool = False) -> None:
    err = load_session_into_chat(session_id)
    if err:
        st.session_state.ui_error = err
    elif go_to_chat:
        st.session_state.active_page = "AI Chat"


def start_new_chat_cb() -> None:
    st.session_state.active_session_id = None
    st.session_state.messages = []
    st.session_state.voice_last_audio = None


def delete_active_chat_cb() -> None:
    sid = st.session_state.active_session_id
    if not sid:
        return
    _, del_err = call_backend("DELETE", f"/api/sessions/{sid}", timeout=10)
    if del_err:
        st.session_state.ui_error = del_err
    else:
        start_new_chat_cb()
        invalidate_workspace_cache()


def manual_refresh_cb() -> None:
    invalidate_workspace_cache()
    st.session_state.force_refresh_models = True


def queue_prompt_cb(prompt_text: str) -> None:
    st.session_state.queued_prompt = prompt_text


def set_sandbox_code_cb(snippet: str) -> None:
    st.session_state.sandbox_code = snippet


def task_action_cb(task_id: int, action: str) -> None:
    if action == "approve":
        _, err = call_backend("POST", f"/api/tasks/{task_id}/approve", timeout=30)
    elif action == "reject":
        _, err = call_backend("POST", f"/api/tasks/{task_id}/reject", timeout=15)
    else:
        _, err = call_backend("DELETE", f"/api/tasks/{task_id}", timeout=15)

    if err:
        st.session_state.ui_error = err
    else:
        invalidate_workspace_cache()


def toggle_checklist_cb(item_id: int) -> None:
    new_val = bool(st.session_state.get(f"chk_{item_id}", False))
    _, err = call_backend(
        "PATCH",
        f"/api/checklists/{item_id}",
        payload={"is_done": new_val},
        timeout=10,
    )
    if err:
        st.session_state.ui_error = err
    else:
        invalidate_workspace_cache()


def delete_checklist_cb(item_id: int) -> None:
    _, err = call_backend("DELETE", f"/api/checklists/{item_id}", timeout=10)
    if err:
        st.session_state.ui_error = err
    else:
        invalidate_workspace_cache()


def delete_document_cb(doc_id: int) -> None:
    _, err = call_backend("DELETE", f"/api/documents/{doc_id}", timeout=15)
    if err:
        st.session_state.ui_error = err
    else:
        invalidate_workspace_cache()


def delete_memory_cb(mem_id: int) -> None:
    _, err = call_backend("DELETE", f"/api/memories/{mem_id}", timeout=15)
    if err:
        st.session_state.ui_error = err
    else:
        invalidate_workspace_cache()


def build_chat_transcript_md(messages: list[dict[str, Any]]) -> str:
    lines = ["# SolveMate AI — Chat Transcript\n"]
    for msg in messages:
        role = "User" if msg["role"] == "user" else "SolveMate AI"
        lines.append(f"## {role}\n\n{msg['content']}\n")
    return "\n".join(lines)


def _synthesize_message_audio(msg_idx: int, text: str) -> str | None:
    """Call /api/voice/speak and store playable audio for the chosen assistant message."""
    tts_provider = st.session_state.voice_tts_provider
    tts_voice = st.session_state.voice_tts_voice if tts_provider == "edge" else None

    audio_bytes, mime, err = call_backend_bytes(
        "POST",
        "/api/voice/speak",
        payload={
            "text": text[:3500],
            "provider": tts_provider,
            "voice": tts_voice,
        },
        timeout=45,
    )
    if err or not audio_bytes:
        return err or "Audio synthesis returned empty output."

    st.session_state.voice_last_audio = {
        "msg_idx": msg_idx,
        "bytes": audio_bytes,
        "mime": mime or "audio/mpeg",
        "autoplay": True,
    }
    return None


# --- Shared UI Helpers ---


def render_execution_steps(steps: list[dict[str, Any]]) -> None:
    if not steps:
        return

    tool_names = [s.get("tool_name", "") for s in steps if s.get("step_type") == "tool_call"]
    label_suffix = f" · {', '.join(tool_names)}" if tool_names else ""

    with st.expander(f"⚡ Agent Execution Trace ({len(steps)} events{label_suffix})", expanded=False):
        for step in steps:
            step_type = step.get("step_type", "")
            tool_name = step.get("tool_name", "unknown")
            detail = step.get("detail", "")

            if step_type == "tool_call":
                st.markdown(f"**Tool Call -> `{tool_name}`**")
                st.code(detail, language="text")
            elif step_type == "tool_result":
                st.markdown(f"**Tool Result <- `{tool_name}`**")
                st.info(detail)


# --- Sidebar Navigation & Model Engine ---


def render_sidebar(snapshot: dict[str, Any]) -> str:
    pending_count = sum(1 for t in snapshot["tasks"] if t.get("status") == "pending_approval")
    models_info = snapshot["models"]
    vision_count = len(snapshot.get("vision_models") or [])
    gemini_ready = bool(snapshot.get("vision_gemini_ready") or models_info.get("gemini_configured"))

    with st.sidebar:
        render_brand_block()

        vision_badge = (
            f" ({vision_count}+G)" if (vision_count and gemini_ready)
            else (f" ({vision_count})" if vision_count else (" (G)" if gemini_ready else ""))
        )
        nav_items = [
            ("Command Center", "⌘  Command Center"),
            ("AI Chat", "💬  AI Chat & Voice"),
            ("AI Workflow", "⚡  Workflow Studio"),
            ("Vision Studio", f"👁  Vision Studio{vision_badge}"),
            ("Python Sandbox", "🐍  Python Sandbox"),
            (
                "Approvals & Checklists",
                f"✓  Approvals ({pending_count})" if pending_count else "✓  Approvals & Tasks",
            ),
            ("Task Planner", "🧭  Quick Planner"),
            ("Documents (RAG)", f"📄  Knowledge Vault ({len(snapshot['documents'])})"),
            ("Memory Management", f"🧠  Memory ({len(snapshot['memories'])})"),
        ]

        st.caption("WORKSPACE")
        for key, label in nav_items:
            is_active = st.session_state.active_page == key
            st.button(
                label,
                key=f"nav_{key}",
                type="primary" if is_active else "secondary",
                width="stretch",
                on_click=set_page_cb,
                args=(key,),
            )

        st.divider()
        st.caption("AI MODEL ENGINE")
        providers = ["ollama", "groq", "gemini"]
        if st.session_state.selected_provider not in providers:
            st.session_state.selected_provider = "ollama"

        st.selectbox(
            "Provider",
            options=providers,
            key="selected_provider",
            format_func=lambda p: (
                "Ollama (Local)" if p == "ollama"
                else (
                    f"Groq ({'Ready' if models_info.get('groq_configured') else 'Needs Key'})"
                    if p == "groq"
                    else f"Gemini ({'Ready' if models_info.get('gemini_configured') else 'Needs Key'})"
                )
            ),
            label_visibility="collapsed",
        )

        chosen_provider = st.session_state.selected_provider
        if chosen_provider == "ollama":
            model_options = models_info.get("ollama_models") or ["qwen3:4b"]
        elif chosen_provider == "groq":
            model_options = models_info.get("groq_models") or [
                "openai/gpt-oss-120b",
                "openai/gpt-oss-20b",
            ]
        else:
            model_options = models_info.get("gemini_models") or [
                "gemini-3.8-flash",
                "gemini-3.5-flash-lite",
            ]

        if st.session_state.selected_model not in model_options:
            st.session_state.selected_model = model_options[0]

        st.selectbox(
            "Model",
            options=model_options,
            key="selected_model",
            label_visibility="collapsed",
        )

        if chosen_provider == "ollama":
            st.toggle(
                "Auto-Route Code Queries",
                key="auto_route",
                help="Automatically switches to an installed local coding model when you ask coding questions.",
            )

        if st.session_state.active_page == "AI Chat":
            st.divider()
            st.caption("CHAT SESSIONS")
            st.button(
                "+ New Conversation",
                type="primary",
                width="stretch",
                on_click=start_new_chat_cb,
            )

            search_q = st.text_input(
                "Filter sessions",
                placeholder="Search chats...",
                label_visibility="collapsed",
            ).strip().lower()

            sessions = snapshot["sessions"]
            if search_q:
                sessions = [s for s in sessions if search_q in s.get("title", "").lower()]

            if not sessions:
                st.caption("No matching sessions.")
            else:
                for sess in sessions[:12]:
                    sid = sess.get("session_id", "")
                    raw_title = sess.get("title", "Untitled Chat").strip()
                    short_title = raw_title if len(raw_title) <= 28 else f"{raw_title[:25]}..."
                    is_curr = sid == st.session_state.active_session_id

                    st.button(
                        short_title,
                        key=f"sess_{sid}",
                        type="primary" if is_curr else "secondary",
                        width="stretch",
                        on_click=select_session_cb,
                        args=(sid, False),
                    )

            if st.session_state.active_session_id:
                st.button(
                    "🗑 Delete Active Chat",
                    width="stretch",
                    on_click=delete_active_chat_cb,
                )

        st.divider()
        st.caption("APPEARANCE")
        st.selectbox(
            "Theme",
            options=list(THEMES.keys()),
            key="ui_theme",
            label_visibility="collapsed",
        )

        st.button(
            "🔄 Refresh Workspace",
            width="stretch",
            on_click=manual_refresh_cb,
        )
        render_status_card(snapshot["health"], snapshot["health_err"], BACKEND_URL)

    return st.session_state.active_page


# --- Page 1: Next-Gen Bento Command Center Dashboard ---


def render_dashboard_page(snapshot: dict[str, Any]) -> None:
    active_model = f"{st.session_state.selected_provider}:{st.session_state.selected_model}"
    render_hero(
        "SolveMate Command Center",
        "Local-first multi-model AI agent workspace with SSE Streaming, Vision Studio, Voice Mode, RAG & Python Sandbox.",
        chips=[active_model, "Level 5 · Vision + Voice", "Fast Cache ON"],
    )

    checklists = snapshot["checklists"]
    done_items = sum(1 for c in checklists if c.get("is_done"))
    total_items = len(checklists)
    pct_done = int((done_items / total_items) * 100) if total_items else 0
    pending_tasks = sum(1 for t in snapshot["tasks"] if t.get("status") == "pending_approval")
    vision_models = snapshot.get("vision_models") or []
    gemini_ready = bool(snapshot.get("vision_gemini_ready") or snapshot["models"].get("gemini_configured"))
    voice_info = snapshot.get("voice") or DEFAULT_VOICE_INFO
    stt_ready = bool(voice_info.get("stt", {}).get("groq_ready") or voice_info.get("stt", {}).get("offline_ready"))
    tts_ready = bool(voice_info.get("tts", {}).get("edge_ready") or voice_info.get("tts", {}).get("offline_ready"))

    render_kpi_grid(
        [
            ("Saved Sessions", str(len(snapshot["sessions"])), "Persistent SQLite chats"),
            ("Knowledge Docs", str(len(snapshot["documents"])), "Indexed for hybrid RAG"),
            ("Pending Approvals", str(pending_tasks), "Awaiting human review"),
            ("Checklist Progress", f"{pct_done}%", f"{done_items}/{total_items} tasks completed"),
        ]
    )

    # Instant Command Palette Bar
    with st.container(key="bento_cmdbar"):
        st.caption("⚡ INSTANT COMMAND BAR — ASK ANYTHING & JUMP STRAIGHT INTO LIVE STREAMING")
        with st.form("dash_cmd_form", clear_on_submit=True):
            c_in, c_go = st.columns([5, 1])
            with c_in:
                quick_query = st.text_input(
                    "Quick Command",
                    placeholder="Ask SolveMate AI to research, calculate in Python, or plan your next milestone...",
                    label_visibility="collapsed",
                    max_chars=1000,
                )
            with c_go:
                launch_cmd = st.form_submit_button("Launch ⚡", type="primary", width="stretch")

        if launch_cmd and quick_query.strip():
            launch_prompt_in_chat_cb(quick_query.strip())
            st.rerun()

        chip_cols = st.columns(4)
        quick_chips = [
            (
                "🐍 Run Stats Check",
                "Use Python sandbox to compute mean, median, and standard deviation of [72, 85, 90, 78, 94].",
            ),
            (
                "🌐 FastAPI Updates",
                "Search the web for the latest FastAPI best practices and share source links.",
            ),
            (
                "📅 Study Pace Math",
                "I have 150 pages left before 2027-01-15. How many days are left and pages per day needed?",
            ),
            (
                "👁 Open Vision Studio",
                "__OPEN_VISION__",
            ),
        ]
        for idx, (lbl, prompt_val) in enumerate(quick_chips):
            with chip_cols[idx]:
                if prompt_val == "__OPEN_VISION__":
                    st.button(
                        lbl,
                        key=f"cmd_chip_{idx}",
                        width="stretch",
                        on_click=set_page_cb,
                        args=("Vision Studio",),
                    )
                else:
                    st.button(
                        lbl,
                        key=f"cmd_chip_{idx}",
                        width="stretch",
                        on_click=launch_prompt_in_chat_cb,
                        args=(prompt_val,),
                    )

    col_left, col_right = st.columns([3, 2], gap="large")

    with col_left:
        render_section_heading("Quick Launch Modules")

        q1, q2 = st.columns(2, gap="medium")
        with q1:
            with st.container(key="bento_chat"):
                render_bento_card_header(
                    "💬",
                    "AI Chat & Voice Mode",
                    "SSE + Mic",
                    "Talk with mic or type across Ollama, Groq, or Gemini with live streaming & spoken replies.",
                )
                st.button(
                    "Open AI Chat & Voice ->",
                    type="primary",
                    width="stretch",
                    on_click=set_page_cb,
                    args=("AI Chat",),
                )

        with q2:
            with st.container(key="bento_vision"):
                render_bento_card_header(
                    "👁",
                    "Vision Studio",
                    "Ollama / Gemini",
                    "Choose Offline (Ollama) or Online (Gemini) directly for screenshots, OCR & diagrams.",
                )
                st.button(
                    "Open Vision Studio ->",
                    width="stretch",
                    on_click=set_page_cb,
                    args=("Vision Studio",),
                )

        q3, q4 = st.columns(2, gap="medium")
        with q3:
            with st.container(key="bento_workflow"):
                render_bento_card_header(
                    "⚡",
                    "LangGraph Studio",
                    "4-Stage Graph",
                    "Automated Research -> Plan -> Verify pipeline with auto-retry, markdown reports & n8n HITL bridge.",
                )
                st.button(
                    "Open Workflow Studio ->",
                    width="stretch",
                    on_click=set_page_cb,
                    args=("AI Workflow",),
                )

        with q4:
            with st.container(key="bento_sandbox"):
                render_bento_card_header(
                    "🐍",
                    "Python Code Sandbox",
                    "AST Guard",
                    "Run validated Python scripts inside a 5-second isolated subprocess for statistics, math & data checks.",
                )
                st.button(
                    "Open Python Sandbox ->",
                    width="stretch",
                    on_click=set_page_cb,
                    args=("Python Sandbox",),
                )

    with col_right:
        render_section_heading("Live Engine Stack")
        is_online = snapshot["health"] is not None
        vision_ready = len(vision_models) > 0 or gemini_ready
        vision_label = (
            "Both Ready" if (vision_models and gemini_ready)
            else ("Offline" if vision_models
                  else ("Gemini" if gemini_ready else "Setup"))
        )
        voice_label = (
            "STT + TTS" if (stt_ready and tts_ready)
            else ("TTS Only" if tts_ready else "Setup")
        )

        with st.container(key="bento_stack"):
            render_capability_matrix(
                [
                    ("Backend API", "Online" if is_online else "Offline", is_online),
                    ("SSE Stream", "Active" if is_online else "Offline", is_online),
                    ("Vision Reader", vision_label, vision_ready),
                    ("Voice Mode", voice_label, stt_ready or tts_ready),
                    ("Hybrid RAG", f"{len(snapshot['documents'])} Docs", len(snapshot["documents"]) > 0),
                    ("HITL Queue", f"{pending_tasks} Wait", pending_tasks == 0),
                ]
            )

        render_section_heading("Recent Activity")
        with st.container(key="bento_activity"):
            recent_sessions = snapshot["sessions"][:4]
            if not recent_sessions:
                st.info("No recent chats yet. Use the Instant Command Bar above or open AI Chat.")
            else:
                for sess in recent_sessions:
                    c_info, c_btn = st.columns([4, 1])
                    with c_info:
                        st.markdown(f"**{sess.get('title', 'Untitled Chat')[:42]}**")
                        st.caption(f"{sess.get('updated_at', '')[:19].replace('T', ' ')} UTC")
                    with c_btn:
                        st.button(
                            "Open",
                            key=f"dash_open_{sess['session_id']}",
                            width="stretch",
                            on_click=select_session_cb,
                            args=(sess["session_id"], True),
                        )
                    st.divider()


# --- Page 2: Advanced AI Chat + Voice Command Mode (Step 30) ---


def _execute_chat_prompt(prompt_text: str) -> None:
    st.session_state.messages.append({"role": "user", "content": prompt_text})

    payload: dict[str, Any] = {
        "message": prompt_text,
        "provider": st.session_state.selected_provider,
        "model_name": st.session_state.selected_model,
        "auto_route": bool(st.session_state.auto_route),
    }
    if st.session_state.active_session_id:
        payload["session_id"] = st.session_state.active_session_id

    with st.chat_message("user"):
        st.markdown(prompt_text)

    with st.chat_message("assistant"):
        status_box = st.status(
            f"Streaming {st.session_state.selected_provider} / {st.session_state.selected_model}...",
            expanded=True,
        )
        answer_ph = st.empty()

        streamed_text = ""
        steps: list[dict[str, Any]] = []
        meta_label = f"{st.session_state.selected_provider} / {st.session_state.selected_model}"
        resolved_session_id = st.session_state.active_session_id
        error_msg: str | None = None

        try:
            for event_name, evt in stream_chat_sse(payload):
                if event_name == "status":
                    msg = str(evt.get("message", "Working..."))
                    status_box.write(msg)
                    if evt.get("session_id"):
                        resolved_session_id = str(evt["session_id"])
                    if evt.get("provider_used") and evt.get("model_used"):
                        meta_label = f"{evt['provider_used']} / {evt['model_used']}"

                elif event_name == "step":
                    step_item = evt.get("step")
                    if isinstance(step_item, dict):
                        steps.append(step_item)

                elif event_name == "reset_answer":
                    streamed_text = ""
                    answer_ph.empty()

                elif event_name == "token":
                    chunk = str(evt.get("text", ""))
                    if chunk:
                        streamed_text += chunk
                        answer_ph.markdown(streamed_text + "▌")

                elif event_name == "done":
                    if evt.get("session_id"):
                        resolved_session_id = str(evt["session_id"])
                    if evt.get("provider_used") and evt.get("model_used"):
                        meta_label = f"{evt['provider_used']} / {evt['model_used']}"
                    final_answer = str(evt.get("answer", streamed_text)).strip()
                    if final_answer:
                        streamed_text = final_answer
                    if isinstance(evt.get("steps"), list):
                        steps = evt["steps"]

                elif event_name == "error":
                    error_msg = str(evt.get("detail", "Streaming failed."))

        except requests.exceptions.ConnectionError:
            error_msg = "Cannot connect to FastAPI backend. Start uvicorn on port 8000."
        except requests.exceptions.Timeout:
            error_msg = f"Stream timed out after {REQUEST_TIMEOUT_SECONDS}s. Check Ollama."
        except requests.exceptions.HTTPError as exc:
            error_msg = "Backend returned an error."
            if exc.response is not None:
                try:
                    error_msg = str(exc.response.json().get("detail", error_msg))
                except ValueError:
                    pass
        except requests.exceptions.RequestException as exc:
            error_msg = f"Streaming network error: {exc}"

        if error_msg:
            status_box.update(label="Execution failed", state="error")
            answer_ph.empty()
            st.error(error_msg)
            st.session_state.messages.append(
                {
                    "role": "assistant",
                    "content": f"Error: {error_msg}",
                    "steps": steps,
                }
            )
        else:
            final_text = streamed_text or "No response returned."
            answer_ph.markdown(final_text)
            status_box.update(label=f"Ready ({meta_label})", state="complete", expanded=False)
            st.session_state.active_session_id = resolved_session_id
            st.session_state.messages.append(
                {
                    "role": "assistant",
                    "content": final_text,
                    "steps": steps,
                    "meta": meta_label,
                }
            )
            if st.session_state.voice_auto_speak and final_text:
                new_idx = len(st.session_state.messages) - 1
                tts_err = _synthesize_message_audio(new_idx, final_text)
                if tts_err:
                    st.session_state.ui_error = f"Auto-Speak error: {tts_err}"
            invalidate_workspace_cache()
            st.rerun()


def _render_voice_command_panel(voice_info: dict[str, Any]) -> None:
    stt_info = voice_info.get("stt", {})
    tts_info = voice_info.get("tts", {})
    groq_ready = bool(stt_info.get("groq_ready"))
    offline_stt_ready = bool(stt_info.get("offline_ready"))
    edge_ready = bool(tts_info.get("edge_ready"))
    offline_tts_ready = bool(tts_info.get("offline_ready", True))
    edge_voices: dict[str, str] = tts_info.get("edge_voices") or DEFAULT_VOICE_INFO["tts"]["edge_voices"]

    # Smart defaults based on installed packages / keys
    if st.session_state.voice_tts_provider == "edge" and not edge_ready and offline_tts_ready:
        st.session_state.voice_tts_provider = "offline"

    with st.expander("🎙 Voice Command Mode (Bolkar Sawaal Poochein & Jawab Sunein)", expanded=False):
        col_mic, col_cfg = st.columns([3, 2], gap="large")

        with col_mic:
            st.caption("SPEECH-TO-TEXT (MIC INPUT)")
            stt_options = ["groq", "offline"]
            if st.session_state.voice_stt_provider not in stt_options:
                st.session_state.voice_stt_provider = "groq"

            chosen_stt = st.radio(
                "STT Engine",
                options=stt_options,
                key="voice_stt_provider",
                horizontal=True,
                label_visibility="collapsed",
                format_func=lambda p: (
                    f"☁ Online · Groq Whisper ({'Ready' if groq_ready else 'Needs GROQ_API_KEY'})"
                    if p == "groq"
                    else f"💻 Offline · Local Whisper ({'Ready' if offline_stt_ready else 'Not Installed'})"
                ),
            )

            lang_options = ["auto", "hi", "en"]
            if st.session_state.voice_stt_language not in lang_options:
                st.session_state.voice_stt_language = "auto"

            chosen_lang = st.selectbox(
                "Voice Language",
                options=lang_options,
                key="voice_stt_language",
                format_func=lambda l: (
                    "Auto Detect (Hindi + English)" if l == "auto"
                    else ("Hindi (हिन्दी)" if l == "hi" else "English")
                ),
            )

            mic_key = f"voice_mic_{st.session_state.voice_audio_nonce}"
            audio_input_fn = getattr(st, "audio_input", None)
            if callable(audio_input_fn):
                recorded_audio = audio_input_fn("Click mic to record your question", key=mic_key)
            else:
                recorded_audio = st.file_uploader(
                    "Upload voice clip (WAV/MP3/WebM)",
                    type=["wav", "mp3", "webm", "ogg", "m4a"],
                    key=mic_key,
                )

            stt_can_run = (chosen_stt == "groq" and groq_ready) or (
                chosen_stt == "offline" and offline_stt_ready
            )
            if not stt_can_run:
                if chosen_stt == "groq":
                    st.warning("Groq Whisper ke liye `.env` mein `GROQ_API_KEY` set karein.")
                else:
                    st.info(
                        "Offline Whisper install nahi hai (space bachane ke liye). "
                        "Upar **Online · Groq Whisper** select karein."
                    )

            if st.button(
                "🎙 Transcribe & Send to Chat",
                type="primary",
                width="stretch",
                disabled=(recorded_audio is None or not stt_can_run),
            ):
                with st.spinner("Listening & transcribing voice..."):
                    res, err = call_backend(
                        "POST",
                        "/api/voice/transcribe",
                        data={
                            "provider": chosen_stt,
                            "language": chosen_lang,
                        },
                        files={
                            "file": (
                                getattr(recorded_audio, "name", None) or "recording.wav",
                                recorded_audio.getvalue(),
                                getattr(recorded_audio, "type", None) or "audio/wav",
                            )
                        },
                        timeout=60,
                    )
                if err:
                    st.error(err)
                else:
                    transcript = str((res or {}).get("text", "")).strip()
                    if not transcript:
                        st.warning("Aawaz clear nahi aayi — mic ke paas bolkar dubara record karein.")
                    else:
                        st.session_state.voice_audio_nonce += 1
                        st.session_state.queued_prompt = transcript
                        st.rerun()

        with col_cfg:
            st.caption("TEXT-TO-SPEECH (AI VOICE REPLY)")
            tts_options = ["edge", "offline"]
            if st.session_state.voice_tts_provider not in tts_options:
                st.session_state.voice_tts_provider = "edge" if edge_ready else "offline"

            chosen_tts = st.radio(
                "TTS Engine",
                options=tts_options,
                key="voice_tts_provider",
                horizontal=True,
                label_visibility="collapsed",
                format_func=lambda p: (
                    f"☁ Online · Neural ({'Ready' if edge_ready else 'pip install edge-tts'})"
                    if p == "edge"
                    else f"💻 Offline · Windows ({'Ready' if offline_tts_ready else 'Unavailable'})"
                ),
            )

            if chosen_tts == "edge":
                voice_keys = list(edge_voices.keys())
                if st.session_state.voice_tts_voice not in voice_keys:
                    st.session_state.voice_tts_voice = voice_keys[0]
                st.selectbox(
                    "Neural Voice",
                    options=voice_keys,
                    key="voice_tts_voice",
                    format_func=lambda v: edge_voices.get(v, v),
                )
            else:
                st.caption("Windows built-in offline voice active (0 MB extra space).")

            st.toggle(
                "Auto-Speak AI Replies",
                key="voice_auto_speak",
                help="ON rakhne par har naye AI reply ka audio apne aap play ho jayega.",
            )
            st.caption("Tip: Kisi bhi AI reply ke neeche **🔊 Listen** click karke bhi sun sakte hain.")


def render_chat_page(snapshot: dict[str, Any]) -> None:
    active_sid = st.session_state.active_session_id
    voice_info = snapshot.get("voice") or DEFAULT_VOICE_INFO

    render_hero(
        "AI Chat & Voice Studio",
        f"Active Session: {active_sid}" if active_sid else "Type ya mic se bolein — live SSE streaming, tools & SQLite persistence.",
        chips=[
            f"{st.session_state.selected_provider}: {st.session_state.selected_model}",
            "Live SSE",
            "Voice Ready" if voice_info.get("stt", {}).get("groq_ready") else "TTS Ready",
            "Web + RAG + Sandbox",
        ],
    )

    _render_voice_command_panel(voice_info)

    if st.session_state.messages:
        col_sp, col_dl = st.columns([5, 1])
        with col_dl:
            st.download_button(
                "⬇ Export Chat (.md)",
                data=build_chat_transcript_md(st.session_state.messages),
                file_name=f"solvemate_chat_{(active_sid or 'new')[:8]}.md",
                mime="text/markdown",
                width="stretch",
            )
    else:
        st.caption("TRY A QUICK PROMPT")
        starters = [
            (
                "🐍",
                "Python Sandbox Stats",
                "Sandbox",
                "Use Python sandbox to calculate mean, median, and standard deviation of [42, 55, 63, 71, 89, 94].",
            ),
            (
                "🌐",
                "Live Web Research",
                "Web",
                "Search the web for the latest FastAPI release highlights and share source links.",
            ),
            (
                "📅",
                "Deadline & Pace",
                "Planner",
                "I have 120 pages left before 2027-01-10. How many days are left and how many pages per day should I study?",
            ),
        ]
        cols = st.columns(3, gap="medium")
        for idx, (icon, card_title, tag, card_prompt) in enumerate(starters):
            with cols[idx]:
                with st.container(key=f"bento_starter_{idx}"):
                    render_bento_card_header(
                        icon,
                        card_title,
                        tag,
                        card_prompt[:92] + ("..." if len(card_prompt) > 92 else ""),
                    )
                    st.button(
                        "Run Prompt ->",
                        key=f"starter_{idx}",
                        width="stretch",
                        on_click=queue_prompt_cb,
                        args=(card_prompt,),
                    )

    active_audio = st.session_state.voice_last_audio
    for idx, msg in enumerate(st.session_state.messages):
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg["role"] == "assistant":
                c_meta, c_listen = st.columns([5, 1])
                with c_meta:
                    if msg.get("meta"):
                        st.caption(f"Engine: `{msg['meta']}`")
                with c_listen:
                    if st.button("🔊 Listen", key=f"listen_msg_{idx}", width="stretch"):
                        with st.spinner("Generating voice..."):
                            tts_err = _synthesize_message_audio(idx, msg.get("content", ""))
                        if tts_err:
                            st.error(tts_err)
                        else:
                            st.rerun()

                if active_audio and active_audio.get("msg_idx") == idx:
                    st.audio(
                        active_audio["bytes"],
                        format=active_audio.get("mime", "audio/mpeg"),
                        autoplay=bool(active_audio.get("autoplay", False)),
                    )
                    active_audio["autoplay"] = False

                render_execution_steps(msg.get("steps", []))

    if st.session_state.queued_prompt:
        queued = st.session_state.queued_prompt
        st.session_state.queued_prompt = None
        _execute_chat_prompt(queued)

    user_prompt = st.chat_input(
        "Ask anything (math, Python sandbox, web search, deadlines, or uploaded PDFs)...",
        max_chars=2000,
    )
    if user_prompt:
        _execute_chat_prompt(user_prompt)


# --- Page 3: LangGraph Workflow Studio + n8n HITL Bridge (Step 35) ---


def render_workflow_page(snapshot: dict[str, Any]) -> None:
    render_hero(
        "LangGraph Workflow Studio",
        "Automated multi-stage pipeline with self-verification and human-in-the-loop n8n approval bridge.",
        chips=["StateGraph", "Auto-Verify & Retry", "n8n HITL Bridge"],
    )

    wf = st.session_state.last_workflow
    render_pipeline_stepper(
        completed=wf is not None,
        verified=bool(wf.get("verification_passed")) if wf else False,
        attempts=int(wf.get("attempts", 0)) if wf else 0,
        queued_count=len(wf.get("queued_tasks", [])) if wf else 0,
    )

    with st.container(key="bento_wf_input"):
        goal = st.text_area(
            "Define your goal or complex problem",
            placeholder="Example: Create a 2-week Python and DSA interview preparation plan for a college student.",
            height=115,
            max_chars=2000,
        )
        c_opt, c_btn = st.columns([3, 2])
        with c_opt:
            use_web = st.toggle("Enable live Web Search during Stage 01 (Research)", value=False)
        with c_btn:
            run_clicked = st.button("⚡ Execute Multi-Step Workflow", type="primary", width="stretch")

    if run_clicked:
        cleaned = goal.strip()
        if not cleaned:
            st.warning("Please enter a goal first.")
        else:
            with st.status("Executing LangGraph Workflow...", expanded=True) as status:
                st.write("Stage 01: Gathering local RAG documents & optional web context...")
                st.write("Stage 02-03: Drafting structured plan & running programmatic quality gate...")
                data, err = call_backend(
                    "POST",
                    "/api/workflow/run",
                    payload={"goal": cleaned, "use_web_search": use_web},
                    timeout=180,
                )
                if err:
                    status.update(label="Workflow failed", state="error")
                else:
                    status.update(label="Workflow completed & actions queued!", state="complete", expanded=False)

            if err:
                st.error(err)
            elif data:
                st.session_state.last_workflow = data
                st.session_state.wf_run_nonce += 1
                st.session_state.wf_n8n_notice = None
                invalidate_workspace_cache()
                st.rerun()

    if wf:
        st.divider()
        top_l, top_r = st.columns([4, 1])
        with top_l:
            st.subheader(wf.get("report_title", "Workflow Output"))
        with top_r:
            full_md = f"# {wf.get('report_title', 'Report')}\n\n{wf.get('report_markdown', '')}\n"
            st.download_button(
                "⬇ Download .md",
                data=full_md,
                file_name="solvemate_workflow_report.md",
                mime="text/markdown",
                width="stretch",
            )

        if wf.get("verification_passed"):
            st.success(f"Verification Gate Passed · Attempts: {wf.get('attempts', 1)}")
        else:
            issues = wf.get("verification_issues", [])
            st.warning(
                f"Verification warnings (Attempts: {wf.get('attempts', 1)}):\n"
                + "\n".join(f"- {i}" for i in issues)
            )

        tab_ov, tab_md = st.tabs(["Executive Summary & Steps", "Full Markdown Report"])
        with tab_ov:
            st.markdown(f"**Summary:** {wf.get('summary', '')}")
            st.markdown("**Action Steps:**")
            for idx, step in enumerate(wf.get("action_steps", []), start=1):
                st.markdown(f"{idx}. {step}")
        with tab_md:
            st.markdown(wf.get("report_markdown", ""))

        # Step 35: Workflow Studio -> n8n Approval Bridge (HITL Safe)
        st.divider()
        with st.container(key="bento_wf_n8n_bridge"):
            render_bento_card_header(
                "🔗",
                "Workflow -> n8n Approval Bridge",
                "HITL Safe",
                "Queue this generated report for your n8n webhook. It will wait in Approvals & Tasks until you click Approve & Execute.",
            )

            if st.session_state.wf_n8n_notice:
                c_ok, c_rev = st.columns([4, 1])
                with c_ok:
                    st.success(st.session_state.wf_n8n_notice)
                with c_rev:
                    st.button(
                        "Review Queue ->",
                        key="wf_n8n_go_approvals",
                        type="primary",
                        width="stretch",
                        on_click=set_page_cb,
                        args=("Approvals & Checklists",),
                    )

            nonce = st.session_state.wf_run_nonce
            default_title = (wf.get("report_title") or "Workflow Report").strip()[:160]
            default_url = snapshot.get("n8n_webhook_url") or DEFAULT_N8N_URL

            with st.form(f"wf_n8n_bridge_form_{nonce}"):
                c_title, c_url = st.columns([1, 1])
                with c_title:
                    n8n_title = st.text_input(
                        "Webhook Task Title",
                        value=default_title,
                        max_chars=160,
                    )
                with c_url:
                    n8n_url = st.text_input(
                        "Target n8n Webhook URL",
                        value=default_url,
                        max_chars=500,
                    )

                include_full_md = st.checkbox(
                    "Include full Markdown report & action steps in JSON payload",
                    value=True,
                )
                queue_n8n_clicked = st.form_submit_button(
                    "🚀 Queue Report to n8n (HITL)",
                    type="primary",
                    width="stretch",
                )

            if queue_n8n_clicked:
                clean_title = n8n_title.strip()
                clean_url = n8n_url.strip()
                if not clean_title:
                    st.warning("Task title cannot be empty.")
                else:
                    message_text = (
                        wf.get("summary")
                        or wf.get("report_markdown")
                        or clean_title
                    ).strip()[:3900]

                    extra_payload: dict[str, Any] = {
                        "origin": "workflow_studio",
                        "verification_passed": bool(wf.get("verification_passed", False)),
                        "attempts": int(wf.get("attempts", 1)),
                        "action_steps": list(wf.get("action_steps", []))[:25],
                    }
                    if include_full_md:
                        extra_payload["report_markdown"] = str(
                            wf.get("report_markdown", "")
                        )[:7000]

                    queued_task, q_err = call_backend(
                        "POST",
                        "/api/n8n/queue",
                        payload={
                            "title": clean_title,
                            "message": message_text,
                            "payload_json": json.dumps(extra_payload, ensure_ascii=False),
                            "webhook_url": clean_url,
                        },
                        timeout=15,
                    )
                    if q_err:
                        st.error(q_err)
                    elif queued_task:
                        wf.setdefault("queued_tasks", []).append(queued_task)
                        st.session_state.wf_n8n_notice = (
                            f"Queued n8n task #{queued_task.get('id')} ('{queued_task.get('title')}') "
                            "with status 'pending_approval'. Approve it in Approvals & Tasks to send."
                        )
                        invalidate_workspace_cache()
                        st.rerun()

        queued = wf.get("queued_tasks", [])
        if queued:
            c_msg, c_go = st.columns([4, 1])
            with c_msg:
                st.info(f"{len(queued)} action(s) queued for your approval.")
            with c_go:
                st.button(
                    "Review Queue ->",
                    type="primary",
                    width="stretch",
                    on_click=set_page_cb,
                    args=("Approvals & Checklists",),
                )


# --- Page 4: Vision Studio (Manual Offline Ollama vs Online Gemini Switch) ---


def render_vision_page(snapshot: dict[str, Any]) -> None:
    vision_models = snapshot.get("vision_models") or []
    models_info = snapshot["models"]
    gemini_ready = bool(snapshot.get("vision_gemini_ready") or models_info.get("gemini_configured"))

    render_hero(
        "Vision Studio (Image Reader)",
        "Apni marzi se Offline (Ollama) ya Online (Gemini) select karein — screenshots, OCR, errors & diagrams ke liye.",
        chips=[
            f"Offline: {vision_models[0]}" if vision_models else "Offline: No VLM",
            "Online: Gemini Ready" if gemini_ready else "Online: Needs API Key",
            "PNG / JPEG / WebP · 8 MB",
        ],
    )

    presets = [
        (
            "🐞 Debug Error",
            "Read the error message and code in this screenshot. Explain the root cause and give the exact fix.",
        ),
        (
            "📝 OCR Text",
            "Transcribe all readable text from this image accurately, preserving line breaks and structure.",
        ),
        (
            "📊 Explain Diagram",
            "Explain this chart, diagram, or architecture clearly with bullet points and key takeaways.",
        ),
        (
            "📚 Study Notes",
            "Summarize these notes into clean, easy-to-revise bullet points and highlight important formulas or terms.",
        ),
    ]

    st.caption("QUICK ANALYSIS PRESETS")
    p_cols = st.columns(len(presets))
    for idx, (label, text_val) in enumerate(presets):
        with p_cols[idx]:
            st.button(
                label,
                key=f"vis_pre_{idx}",
                width="stretch",
                on_click=set_vision_prompt_cb,
                args=(text_val,),
            )

    col_left, col_right = st.columns([1, 1], gap="large")

    active_image = None
    with col_left:
        with st.container(key="bento_vis_input"):
            st.caption("IMAGE INPUT")
            uploaded_img = st.file_uploader(
                "Upload screenshot or photo (max 8 MB)",
                type=["png", "jpg", "jpeg", "webp"],
                key="vision_file_uploader",
            )
            use_camera = st.checkbox("Use Webcam Camera instead", value=False, key="vision_use_cam")
            if use_camera:
                cam_img = st.camera_input("Capture image", key="vision_cam_input")
                active_image = cam_img or uploaded_img
            else:
                active_image = uploaded_img

            if active_image is not None:
                st.image(active_image, caption=active_image.name, use_container_width=True)

    with col_right:
        with st.container(key="bento_vis_controls"):
            st.caption("CHOOSE ENGINE (OFFLINE YA GEMINI)")
            v_providers = ["ollama", "gemini"]
            if st.session_state.vision_provider not in v_providers:
                st.session_state.vision_provider = "ollama"

            chosen_v_prov = st.radio(
                "Vision Mode",
                options=v_providers,
                key="vision_provider",
                horizontal=True,
                label_visibility="collapsed",
                format_func=lambda p: (
                    f"💻 Offline · Ollama ({len(vision_models)} ready)"
                    if p == "ollama"
                    else f"☁ Online · Gemini ({'Ready' if gemini_ready else 'Needs Key'})"
                ),
            )

            if chosen_v_prov == "ollama":
                if not vision_models:
                    st.warning(
                        "Koi local Ollama vision model detect nahi hua. Ollama running check karein, "
                        "ya upar **Online · Gemini** choose karein."
                    )
                v_model_opts = vision_models if vision_models else ["(no local vision model found)"]
            else:
                if not gemini_ready:
                    st.warning(
                        "Online Gemini ke liye `.env` mein `GEMINI_API_KEY` add karein "
                        "aur sidebar mein **Refresh Workspace** click karein."
                    )
                v_model_opts = models_info.get("gemini_models") or [
                    "gemini-3.8-flash",
                    "gemini-3.5-flash-lite",
                ]

            if (
                "vision_model_select" not in st.session_state
                or st.session_state.vision_model_select not in v_model_opts
            ):
                st.session_state.vision_model_select = v_model_opts[0]

            chosen_v_model = st.selectbox(
                "Vision Model",
                options=v_model_opts,
                key="vision_model_select",
            )

            v_prompt = st.text_area(
                "What should SolveMate AI inspect?",
                key="vision_prompt",
                height=140,
                max_chars=1500,
            )

            can_submit = active_image is not None and (
                (chosen_v_prov == "ollama" and bool(vision_models))
                or (chosen_v_prov == "gemini" and gemini_ready)
            )
            btn_label = (
                "💻 Analyze Offline (Ollama)"
                if chosen_v_prov == "ollama"
                else "☁ Analyze Online (Gemini)"
            )
            run_vision = st.button(
                btn_label,
                type="primary",
                width="stretch",
                disabled=not can_submit,
            )

    if run_vision and active_image is not None:
        with st.spinner(f"Analyzing with {chosen_v_prov} / {chosen_v_model}..."):
            res, err = call_backend(
                "POST",
                "/api/vision/analyze",
                data={
                    "prompt": v_prompt.strip(),
                    "provider": chosen_v_prov,
                    "model_name": chosen_v_model,
                },
                files={
                    "file": (
                        active_image.name,
                        active_image.getvalue(),
                        active_image.type or "application/octet-stream",
                    )
                },
                timeout=180,
            )
        if err:
            st.error(err)
        elif res:
            st.session_state.vision_result = res

    v_res = st.session_state.vision_result
    if v_res:
        render_section_heading("Vision Analysis Result")
        with st.container(key="bento_vis_output"):
            st.caption(
                f"Engine: `{v_res.get('provider_used', '')} / {v_res.get('model_used', '')}` · "
                f"File: `{v_res.get('filename', '')}` ({v_res.get('mime_type', '')})"
            )
            st.markdown(v_res.get("answer", ""))

            c_dl, c_chat = st.columns(2)
            with c_dl:
                st.download_button(
                    "⬇ Download Analysis (.md)",
                    data=f"# Vision Analysis ({v_res.get('filename', 'image')})\n\n{v_res.get('answer', '')}\n",
                    file_name="solvemate_vision_analysis.md",
                    mime="text/markdown",
                    width="stretch",
                )
            with c_chat:
                followup_prompt = (
                    f"Based on this image analysis, help me take the next step:\n\n"
                    f"{v_res.get('answer', '')[:1200]}"
                )
                st.button(
                    "Continue in AI Chat ->",
                    type="primary",
                    width="stretch",
                    on_click=launch_prompt_in_chat_cb,
                    args=(followup_prompt,),
                )


# --- Page 5: Python Sandbox Playground ---


def render_sandbox_page() -> None:
    render_hero(
        "Python Code & Data Sandbox",
        "AST-validated isolated subprocess runner (5s timeout, strict import allowlist, zero filesystem access).",
        chips=["AST Guard", "5s Timeout", "Agent Tool Enabled"],
    )

    templates = {
        "Statistics": (
            "import statistics\n"
            "data = [78, 84, 91, 88, 95, 82]\n"
            "print('Mean   :', round(statistics.mean(data), 2))\n"
            "print('Median :', statistics.median(data))\n"
            "print('StdDev :', round(statistics.stdev(data), 2))\n"
        ),
        "Prime Sieve": (
            "def primes_up_to(n):\n"
            "    return [x for x in range(2, n + 1) if all(x % d != 0 for d in range(2, int(x**0.5) + 1))]\n"
            "p = primes_up_to(100)\n"
            "print(f'Found {len(p)} primes:', p)\n"
        ),
        "JSON Summary": (
            "import json\n"
            "raw = '[{\"task\": \"DSA\", \"hrs\": 2.5}, {\"task\": \"Python\", \"hrs\": 1.5}, {\"task\": \"ML\", \"hrs\": 3.0}]'\n"
            "items = json.loads(raw)\n"
            "print('Total Hours:', sum(i['hrs'] for i in items))\n"
            "for i in items:\n"
            "    print(f\"- {i['task']}: {i['hrs']}h\")\n"
        ),
        "Security Block Test": (
            "import os\n"
            "print(os.listdir('.'))\n"
        ),
    }

    st.caption("QUICK TEMPLATES")
    t_cols = st.columns(len(templates))
    for idx, (label, snippet) in enumerate(templates.items()):
        with t_cols[idx]:
            st.button(
                label,
                key=f"tpl_{idx}",
                width="stretch",
                on_click=set_sandbox_code_cb,
                args=(snippet,),
            )

    with st.container(key="bento_sb_editor"):
        code_input = st.text_area(
            "Python Script",
            key="sandbox_code",
            height=220,
            max_chars=4000,
        )

        if st.button("▶ Run Code in Safe Sandbox", type="primary", width="stretch"):
            if not code_input.strip():
                st.warning("Enter Python code first.")
            else:
                with st.spinner("Validating AST & running in isolated subprocess..."):
                    res, err = call_backend("POST", "/api/sandbox/run", payload={"code": code_input}, timeout=15)
                if err:
                    st.error(err)
                else:
                    st.session_state.sandbox_result = res

    res = st.session_state.sandbox_result
    if res:
        with st.container(key="bento_sb_output"):
            if res.get("success"):
                st.success("Execution Succeeded")
                st.code(res.get("stdout") or "(No printed output)", language="text")
            else:
                st.error(res.get("error") or "Blocked / Failed")
                if res.get("stderr"):
                    st.code(res["stderr"], language="text")


# --- Page 6: Approvals & Checklists ---


def render_approvals_page(snapshot: dict[str, Any]) -> None:
    render_hero(
        "Approvals & Execution Hub",
        "Human-in-the-loop safety gate: inspect payloads before writing files, checklists, or firing webhooks.",
        chips=["Zero Auto-Execute", "Checklist Tracker", "n8n Ready"],
    )

    tab_tasks, tab_checklists, tab_webhook = st.tabs(
        ["Approval Queue", "Active Checklists", "Queue Webhook (n8n)"]
    )

    with tab_tasks:
        filter_status = st.segmented_control(
            "Filter by status",
            options=["All", "pending_approval", "executed", "rejected"],
            default="All",
            label_visibility="collapsed",
        )
        filtered = snapshot["tasks"]
        if filter_status and filter_status != "All":
            filtered = [t for t in filtered if t.get("status") == filter_status]

        if not filtered:
            st.info("No tasks matching this filter.")
        else:
            for task in filtered:
                tid = task["id"]
                status = task["status"]
                with st.container(key=f"bento_task_{tid}"):
                    st.markdown(
                        f"**#{tid} · {task['title']}** &nbsp; `{task['action_type']}` &nbsp; "
                        + status_badge_html(status),
                        unsafe_allow_html=True,
                    )
                    if task.get("result_text"):
                        st.caption(task["result_text"])

                    with st.expander("Inspect Action Payload", expanded=False):
                        st.json(task.get("payload", {}))

                    if status == "pending_approval":
                        c1, c2, c3 = st.columns([2, 2, 1])
                        with c1:
                            st.button(
                                "✓ Approve & Execute",
                                key=f"app_{tid}",
                                type="primary",
                                width="stretch",
                                on_click=task_action_cb,
                                args=(tid, "approve"),
                            )
                        with c2:
                            st.button(
                                "✕ Reject",
                                key=f"rej_{tid}",
                                width="stretch",
                                on_click=task_action_cb,
                                args=(tid, "reject"),
                            )
                        with c3:
                            st.button(
                                "🗑",
                                key=f"del_t_{tid}",
                                width="stretch",
                                on_click=task_action_cb,
                                args=(tid, "delete"),
                            )
                    else:
                        st.button(
                            "Delete Record",
                            key=f"del_t_{tid}",
                            on_click=task_action_cb,
                            args=(tid, "delete"),
                        )

    with tab_checklists:
        items = snapshot["checklists"]
        if not items:
            st.info("No checklist items yet. Approve a 'save_checklist' task from the Approval Queue.")
        else:
            done_cnt = sum(1 for i in items if i["is_done"])
            progress = done_cnt / len(items)
            st.progress(progress, text=f"Completion: {done_cnt}/{len(items)} ({int(progress * 100)}%)")

            for item in items:
                cid = item["id"]
                with st.container(key=f"bento_chk_{cid}"):
                    col_chk, col_del = st.columns([6, 1])
                    with col_chk:
                        st.checkbox(
                            f"**[{item['project_name']}]** {item['item_text']}",
                            value=bool(item["is_done"]),
                            key=f"chk_{cid}",
                            on_change=toggle_checklist_cb,
                            args=(cid,),
                        )
                    with col_del:
                        st.button(
                            "🗑",
                            key=f"del_c_{cid}",
                            width="stretch",
                            on_click=delete_checklist_cb,
                            args=(cid,),
                        )

    with tab_webhook:
        with st.container(key="bento_webhook"):
            st.caption("Queue an external n8n or webhook POST request (requires approval before firing).")
            default_wh_url = snapshot.get("n8n_webhook_url") or DEFAULT_N8N_URL
            with st.form("webhook_form", clear_on_submit=True):
                wh_title = st.text_input("Task Title", placeholder="Send summary to n8n webhook")
                wh_url = st.text_input("Webhook URL", placeholder=default_wh_url)
                wh_json = st.text_area(
                    "JSON Payload",
                    value='{"source": "SolveMate AI", "message": "Hello from Command Center"}',
                    height=110,
                )
                if st.form_submit_button("Queue Webhook for Approval", type="primary"):
                    try:
                        parsed_data = json.loads(wh_json)
                    except json.JSONDecodeError as exc:
                        st.error(f"Invalid JSON: {exc}")
                    else:
                        if not wh_title.strip() or not wh_url.strip():
                            st.warning("Title and URL are required.")
                        else:
                            _, q_err = call_backend(
                                "POST",
                                "/api/tasks",
                                payload={
                                    "title": wh_title.strip(),
                                    "action_type": "webhook_post",
                                    "payload": {"url": wh_url.strip(), "data": parsed_data},
                                },
                                timeout=15,
                            )
                            if q_err:
                                st.error(q_err)
                            else:
                                invalidate_workspace_cache()
                                st.success("Queued! Open the Approval Queue tab to approve and execute.")


# --- Page 7: Quick Task Planner ---


def render_planner_page() -> None:
    render_hero(
        "Quick Structured Planner",
        "Fast single-pass problem analyzer with category tagging, action steps, and clarification detector.",
        chips=["Pydantic Schema", "Quality Gate"],
    )

    with st.container(key="bento_planner_in"):
        problem_text = st.text_area(
            "Describe your problem",
            placeholder="Example: I have exams in 3 weeks with 4 tough subjects and keep getting distracted...",
            height=130,
            max_chars=2000,
        )
        run_plan = st.button("Generate Structured Plan", type="primary", width="stretch")

    if run_plan:
        cleaned = problem_text.strip()
        if not cleaned:
            st.warning("Please describe your problem first.")
            return

        with st.spinner("Analyzing problem..."):
            data, error = call_backend("POST", "/api/plan", payload={"message": cleaned})

        if error or not data:
            st.error(error or "Empty response from backend.")
            return

        plan = data.get("plan", {})
        quality_issues = data.get("quality_issues", [])

        with st.container(key="bento_planner_out"):
            st.markdown(f"### Analysis · `{plan.get('category', 'general').upper()}`")
            st.write(plan.get("problem_summary", ""))

            st.markdown("#### Proposed Action Steps")
            for idx, step in enumerate(plan.get("action_steps", []), start=1):
                st.markdown(f"{idx}. {step}")

            questions = plan.get("clarification_questions", [])
            if plan.get("needs_clarification") and questions:
                st.markdown("#### Clarification Questions")
                for idx, question in enumerate(questions, start=1):
                    st.markdown(f"{idx}. {question}")

            if quality_issues:
                st.warning("Quality Check Warnings:\n" + "\n".join(f"- {i}" for i in quality_issues))
            else:
                st.success("Quality Check Passed: action steps and questions are properly separated.")


# --- Page 8: Knowledge Vault (RAG) ---


def render_documents_page(snapshot: dict[str, Any]) -> None:
    render_hero(
        "Knowledge Vault (Hybrid RAG)",
        "Upload PDF, TXT, or Markdown files — indexed locally using Ollama embeddings + keyword scoring.",
        chips=["nomic-embed-text", "SQLite Vector Store", "Local Private"],
    )

    with st.container(key="bento_rag_upload"):
        uploaded_file = st.file_uploader("Upload a document (max 10 MB)", type=["pdf", "txt", "md"])
        if uploaded_file is not None:
            if st.button("⚡ Upload & Index Document", type="primary"):
                with st.spinner(f"Chunking & embedding {uploaded_file.name}..."):
                    files_payload = {
                        "file": (
                            uploaded_file.name,
                            uploaded_file.getvalue(),
                            uploaded_file.type or "application/octet-stream",
                        )
                    }
                    data, err = call_backend(
                        "POST", "/api/documents/upload", files=files_payload, timeout=180
                    )
                if err:
                    st.error(err)
                elif data:
                    invalidate_workspace_cache()
                    st.success(
                        f"Indexed `{data.get('filename')}` "
                        f"({data.get('page_count')} page(s), {data.get('chunk_count')} chunk(s))."
                    )
                    st.rerun()

    render_section_heading("Indexed Files")
    docs = snapshot["documents"]
    if not docs:
        st.info("Your Knowledge Vault is empty. Upload a PDF or notes file above.")
        return

    for doc in docs:
        doc_id = doc.get("id")
        with st.container(key=f"bento_doc_{doc_id}"):
            info_col, btn_col = st.columns([5, 1])
            with info_col:
                st.markdown(f"**📄 `{doc.get('filename', '')}`**")
                st.caption(
                    f"Pages: {doc.get('page_count', 0)} · "
                    f"Chunks: {doc.get('chunk_count', 0)} · "
                    f"Added: {doc.get('created_at', '')[:19].replace('T', ' ')} UTC"
                )
            with btn_col:
                st.button(
                    "Delete",
                    key=f"del_doc_{doc_id}",
                    width="stretch",
                    on_click=delete_document_cb,
                    args=(doc_id,),
                )


# --- Page 9: Consent-Based Memory ---


def render_memory_page(snapshot: dict[str, Any]) -> None:
    render_hero(
        "Consent-Based Memory Manager",
        "Explicitly approve what SolveMate AI remembers across sessions. Stored strictly locally in SQLite.",
        chips=["Consent Guarded", "Local SQLite", "Full Control"],
    )

    with st.container(key="bento_mem_form"):
        st.subheader("Add or Update Preference")
        with st.form("add_memory_form", clear_on_submit=True):
            col1, col2 = st.columns([2, 1])
            with col1:
                memory_key = st.text_input(
                    "Preference Key",
                    placeholder="e.g., preferred_style, career_goal",
                    max_chars=100,
                )
            with col2:
                category = st.selectbox("Category", options=["preference", "goal", "workflow", "general"])

            memory_value = st.text_area(
                "Preference Details",
                placeholder="e.g., Keep explanations concise with numbered steps.",
                height=90,
                max_chars=500,
            )
            consent_given = st.checkbox(
                "I explicitly give consent to store this preference locally in SQLite.",
                value=False,
            )

            if st.form_submit_button("Save Preference", type="primary"):
                if not memory_key.strip() or not memory_value.strip():
                    st.warning("Both Preference Key and Details are required.")
                elif not consent_given:
                    st.error("Explicit consent is required before saving any memory.")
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
                        invalidate_workspace_cache()
                        st.success(f"Saved preference `{memory_key.strip().lower()}`.")
                        st.rerun()

    render_section_heading("Active Preferences")
    memories = snapshot["memories"]
    if not memories:
        st.info("No saved memories yet.")
        return

    for item in memories:
        mem_id = item.get("id")
        with st.container(key=f"bento_mem_{mem_id}"):
            info_col, btn_col = st.columns([5, 1])
            with info_col:
                st.markdown(
                    f"**`{item.get('memory_key', '')}`** &nbsp;·&nbsp; *{item.get('category', 'preference')}*"
                )
                st.write(item.get("memory_value", ""))
                st.caption(f"Updated: {item.get('updated_at', '')[:19].replace('T', ' ')} UTC")
            with btn_col:
                st.button(
                    "Delete",
                    key=f"del_mem_{mem_id}",
                    width="stretch",
                    on_click=delete_memory_cb,
                    args=(mem_id,),
                )


# --- Main Entrypoint ---


def main() -> None:
    init_session_state()
    inject_custom_css(st.session_state.ui_theme)

    force_models = bool(st.session_state.force_refresh_models)
    st.session_state.force_refresh_models = False
    snapshot = _fetch_snapshot_cached(BACKEND_URL, refresh_models=force_models)

    active_page = render_sidebar(snapshot)

    if st.session_state.ui_error:
        st.error(st.session_state.ui_error)
        st.session_state.ui_error = None

    if active_page == "Command Center":
        render_dashboard_page(snapshot)
    elif active_page == "AI Chat":
        render_chat_page(snapshot)
    elif active_page == "AI Workflow":
        render_workflow_page(snapshot)
    elif active_page == "Vision Studio":
        render_vision_page(snapshot)
    elif active_page == "Python Sandbox":
        render_sandbox_page()
    elif active_page == "Approvals & Checklists":
        render_approvals_page(snapshot)
    elif active_page == "Task Planner":
        render_planner_page()
    elif active_page == "Documents (RAG)":
        render_documents_page(snapshot)
    else:
        render_memory_page(snapshot)


if __name__ == "__main__":
    main()