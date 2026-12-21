"""
FastAPI Backend Entry Point for SolveMate AI (Level 2 Complete).
"""

import logging
from contextlib import asynccontextmanager
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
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
from backend.app.rag.pdf_rag import (
    delete_document,
    ingest_document_bytes,
    init_rag_db,
    list_documents,
)

settings = get_settings()
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("solvemate.api")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    init_rag_db()
    logger.info("SolveMate AI backend startup complete.")
    yield


app = FastAPI(
    title=settings.app_name,
    description="Think. Research. Plan. Execute. Verify. — Local AI Problem-Solving Agent API",
    version="0.3.0",
    lifespan=lifespan,
)


# --- Request / Response Schemas ---


class ProblemRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    session_id: str | None = Field(default=None, max_length=100)


class HealthResponse(BaseModel):
    status: str
    app_name: str
    environment: str
    model: str
    ollama_base_url: str


class PlanResponse(BaseModel):
    plan: ProblemPlan
    quality_issues: list[str]


class ExecutionStep(BaseModel):
    step_type: Literal["tool_call", "tool_result"]
    tool_name: str
    detail: str


class ChatResponse(BaseModel):
    session_id: str
    answer: str
    steps: list[ExecutionStep]


class SessionSummary(BaseModel):
    session_id: str
    title: str
    created_at: str
    updated_at: str


class StoredMessage(BaseModel):
    id: int
    session_id: str
    role: Literal["user", "assistant"]
    content: str
    steps: list[ExecutionStep]
    created_at: str


class MemoryCreateRequest(BaseModel):
    memory_key: str = Field(..., min_length=1, max_length=100)
    memory_value: str = Field(..., min_length=1, max_length=500)
    category: str = Field(default="preference", max_length=50)
    consent_given: bool = Field(default=False)


class MemoryItem(BaseModel):
    id: int
    memory_key: str
    memory_value: str
    category: str
    consent_given: bool
    created_at: str
    updated_at: str


class DocumentItem(BaseModel):
    id: int
    filename: str
    page_count: int
    chunk_count: int
    created_at: str


class DeleteResponse(BaseModel):
    deleted: bool
    message: str


# --- System Endpoints ---


@app.get("/health", response_model=HealthResponse, tags=["System"])
def health_check() -> HealthResponse:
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
    return [SessionSummary(**item) for item in list_sessions()]


@app.get(
    "/api/sessions/{session_id}/messages",
    response_model=list[StoredMessage],
    tags=["Sessions"],
)
def get_messages_for_session(
    session_id: str,
    limit: int = Query(default=50, ge=1, le=100),
) -> list[StoredMessage]:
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
    deleted = delete_session(session_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Session not found.")
    return DeleteResponse(deleted=True, message=f"Session '{session_id}' deleted.")


# --- Consent-Based User Memory Endpoints ---


@app.get("/api/memories", response_model=list[MemoryItem], tags=["Memory"])
def get_all_memories() -> list[MemoryItem]:
    return [MemoryItem(**item) for item in list_user_memories()]


@app.post("/api/memories", response_model=MemoryItem, status_code=201, tags=["Memory"])
def add_or_update_memory(request: MemoryCreateRequest) -> MemoryItem:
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
    deleted = delete_user_memory(memory_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Memory item not found.")
    return DeleteResponse(deleted=True, message=f"Memory ID {memory_id} deleted.")


# --- Document RAG Endpoints ---


@app.get("/api/documents", response_model=list[DocumentItem], tags=["Documents"])
def get_all_documents() -> list[DocumentItem]:
    return [DocumentItem(**doc) for doc in list_documents()]


@app.post("/api/documents/upload", response_model=DocumentItem, status_code=201, tags=["Documents"])
def upload_document(file: UploadFile = File(...)) -> DocumentItem:
    filename = (file.filename or "").strip()
    if not filename:
        raise HTTPException(status_code=400, detail="Filename is required.")

    file_bytes = file.file.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(file_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="File exceeds 10 MB size limit.")

    try:
        doc = ingest_document_bytes(filename, file_bytes)
        return DocumentItem(**doc)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception:
        logger.exception("Error while ingesting document")
        raise HTTPException(status_code=500, detail="Failed to process document.") from None


@app.delete("/api/documents/{doc_id}", response_model=DeleteResponse, tags=["Documents"])
def remove_document(doc_id: int) -> DeleteResponse:
    deleted = delete_document(doc_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Document not found.")
    return DeleteResponse(deleted=True, message=f"Document ID {doc_id} deleted.")