"""
FastAPI Backend Entry Point for SolveMate AI (Level 2 — Memory & Sessions).

Exposes REST API endpoints for:
- System health checks
- Structured problem planning
- Memory-enabled tool-calling agent chat
- Chat session history management
- Consent-based user memory management
"""

import logging
from contextlib import asynccontextmanager
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from backend.app.agents.main_agent import run_agent_query
from backend.app.agents.planner import ProblemPlan, analyze_problem, check_plan_quality
from backend.app.core.config import get_settings
from backend.app.memory.database import (
    delete_session,
    delete_user_memory,
    get_session_messages,
    init_db,
    list_sessions,
    list_user_memories,
    save_user_memory,
)

settings = get_settings()

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("solvemate.api")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize required local resources cleanly when FastAPI starts."""
    init_db()
    logger.info("SolveMate AI backend startup complete.")
    yield


app = FastAPI(
    title=settings.app_name,
    description="Think. Research. Plan. Execute. Verify. — Local AI Problem-Solving Agent API",
    version="0.2.0",
    lifespan=lifespan,
)


# --- Request / Response Schemas ---


class ProblemRequest(BaseModel):
    """Input payload for structured problem planning."""

    message: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="User's problem in natural language.",
        examples=[
            "I have exams in 3 weeks with 4 tough subjects and I keep getting distracted by my phone."
        ],
    )


class ChatRequest(BaseModel):
    """Input payload for memory-enabled chat."""

    message: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="User's message in natural language.",
        examples=[
            "Remember for this chat: my exam is on 2027-01-10 and I have 120 pages left."
        ],
    )
    session_id: str | None = Field(
        default=None,
        max_length=100,
        description="Optional session ID to continue an existing conversation. Auto-generated if omitted.",
        examples=["study-session-1"],
    )


class HealthResponse(BaseModel):
    """Status payload returned by /health."""

    status: str
    app_name: str
    environment: str
    model: str
    ollama_base_url: str


class PlanResponse(BaseModel):
    """Structured plan plus basic quality verification results."""

    plan: ProblemPlan
    quality_issues: list[str]


class ExecutionStep(BaseModel):
    """Single tool call or tool result recorded during an agent run."""

    step_type: Literal["tool_call", "tool_result"]
    tool_name: str
    detail: str


class ChatResponse(BaseModel):
    """Final agent answer, active session ID, and transparent execution trace."""

    session_id: str
    answer: str
    steps: list[ExecutionStep]


class SessionSummary(BaseModel):
    """Metadata for a stored chat session."""

    session_id: str
    title: str
    created_at: str
    updated_at: str


class StoredMessage(BaseModel):
    """Single persisted message inside a chat session."""

    id: int
    session_id: str
    role: Literal["user", "assistant"]
    content: str
    steps: list[ExecutionStep]
    created_at: str


class MemoryCreateRequest(BaseModel):
    """Payload to store a user preference with explicit consent."""

    memory_key: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Short identifier (e.g., preferred_style, user_role).",
        examples=["preferred_style"],
    )
    memory_value: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="Preference or context value to remember.",
        examples=["Keep answers concise with numbered steps."],
    )
    category: str = Field(
        default="preference",
        max_length=50,
        description="Category label (preference, goal, workflow, general).",
        examples=["preference"],
    )
    consent_given: bool = Field(
        default=False,
        description="Must be explicitly true to allow saving this memory.",
        examples=[True],
    )


class MemoryItem(BaseModel):
    """Stored consent-based user memory record."""

    id: int
    memory_key: str
    memory_value: str
    category: str
    consent_given: bool
    created_at: str
    updated_at: str


class DeleteResponse(BaseModel):
    """Confirmation payload for delete endpoints."""

    deleted: bool
    message: str


# --- System Endpoints ---


@app.get("/health", response_model=HealthResponse, tags=["System"])
def health_check() -> HealthResponse:
    """Verify the API server is running and show non-sensitive runtime config."""
    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        environment=settings.app_env,
        model=settings.ollama_model,
        ollama_base_url=settings.ollama_base_url,
    )


# --- Agent Endpoints ---


@app.post("/api/plan", response_model=PlanResponse, tags=["Agent"])
def create_plan(request: ProblemRequest) -> PlanResponse:
    """Analyze a problem and return a structured ProblemPlan with quality checks."""
    cleaned_message = request.message.strip()
    if not cleaned_message:
        raise HTTPException(status_code=400, detail="Message cannot be blank or whitespace only.")

    try:
        plan = analyze_problem(cleaned_message)
        issues = check_plan_quality(plan)
        return PlanResponse(plan=plan, quality_issues=issues)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception:
        logger.exception("Error while running /api/plan")
        raise HTTPException(
            status_code=500,
            detail="Failed to generate plan. Check that Ollama is running locally.",
        ) from None


@app.post("/api/chat", response_model=ChatResponse, tags=["Agent"])
def chat_with_agent(request: ChatRequest) -> ChatResponse:
    """Send a message to SolveMate AI's memory-enabled agent and persist the turn."""
    cleaned_message = request.message.strip()
    if not cleaned_message:
        raise HTTPException(status_code=400, detail="Message cannot be blank or whitespace only.")

    active_session_id = (
        request.session_id.strip()
        if request.session_id and request.session_id.strip()
        else str(uuid4())
    )

    try:
        result = run_agent_query(cleaned_message, session_id=active_session_id)
        steps = [ExecutionStep(**step) for step in result.get("steps", [])]
        return ChatResponse(
            session_id=active_session_id,
            answer=result.get("answer", ""),
            steps=steps,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception:
        logger.exception("Error while running /api/chat")
        raise HTTPException(
            status_code=500,
            detail="Agent execution failed. Check that Ollama is running locally.",
        ) from None


# --- Session History Endpoints ---


@app.get("/api/sessions", response_model=list[SessionSummary], tags=["Sessions"])
def get_all_sessions() -> list[SessionSummary]:
    """List all saved chat sessions ordered by most recently updated."""
    sessions = list_sessions()
    return [SessionSummary(**item) for item in sessions]


@app.get(
    "/api/sessions/{session_id}/messages",
    response_model=list[StoredMessage],
    tags=["Sessions"],
)
def get_messages_for_session(
    session_id: str,
    limit: int = Query(default=50, ge=1, le=100),
) -> list[StoredMessage]:
    """Retrieve stored messages for a specific chat session."""
    cleaned_id = session_id.strip()
    if not cleaned_id:
        raise HTTPException(status_code=400, detail="session_id cannot be empty.")

    messages = get_session_messages(cleaned_id, limit=limit)
    return [
        StoredMessage(
            id=msg["id"],
            session_id=msg["session_id"],
            role=msg["role"],
            content=msg["content"],
            steps=[ExecutionStep(**step) for step in msg.get("steps", [])],
            created_at=msg["created_at"],
        )
        for msg in messages
    ]


@app.delete("/api/sessions/{session_id}", response_model=DeleteResponse, tags=["Sessions"])
def remove_session(session_id: str) -> DeleteResponse:
    """Delete a chat session and all of its stored messages."""
    deleted = delete_session(session_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Session not found.")
    return DeleteResponse(deleted=True, message=f"Session '{session_id}' deleted.")


# --- Consent-Based User Memory Endpoints ---


@app.get("/api/memories", response_model=list[MemoryItem], tags=["Memory"])
def get_all_memories() -> list[MemoryItem]:
    """List all consent-based user memories."""
    memories = list_user_memories()
    return [MemoryItem(**item) for item in memories]


@app.post("/api/memories", response_model=MemoryItem, status_code=201, tags=["Memory"])
def add_or_update_memory(request: MemoryCreateRequest) -> MemoryItem:
    """Save or update a user memory ONLY when explicit consent_given is true."""
    try:
        saved = save_user_memory(
            memory_key=request.memory_key,
            memory_value=request.memory_value,
            category=request.category,
            consent_given=request.consent_given,
        )
        return MemoryItem(**saved)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete("/api/memories/{memory_id}", response_model=DeleteResponse, tags=["Memory"])
def remove_memory(memory_id: int) -> DeleteResponse:
    """Delete a stored user memory by its numeric ID."""
    deleted = delete_user_memory(memory_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Memory item not found.")
    return DeleteResponse(deleted=True, message=f"Memory ID {memory_id} deleted.")