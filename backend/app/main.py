"""
FastAPI Backend Entry Point for SolveMate AI (Level 5 — SSE Streaming + Manual Vision Switch).
"""

import json
import logging
from contextlib import asynccontextmanager
from typing import Any, Literal
from uuid import uuid4

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from backend.app.agents.main_agent import run_agent_query, stream_agent_query
from backend.app.agents.planner import ProblemPlan, analyze_problem, check_plan_quality
from backend.app.agents.workflow import run_workflow
from backend.app.automation.task_executor import (
    approve_and_execute_task,
    create_pending_task,
    delete_checklist_item,
    delete_task,
    init_automation_db,
    list_checklists,
    list_tasks,
    reject_task,
    toggle_checklist_item,
)
from backend.app.core.config import get_settings
from backend.app.core.llm_factory import (
    DEFAULT_GEMINI_MODELS,
    get_gemini_api_key,
    get_groq_api_key,
    has_gemini_api_key,
    list_available_providers,
)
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
from backend.app.tools.code_sandbox import execute_python_sandbox
from backend.app.tools.vision import (
    DEFAULT_VISION_PROMPT,
    MAX_IMAGE_BYTES,
    analyze_image_bytes,
    list_ollama_vision_models,
)

settings = get_settings()
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("solvemate.api")


def _format_sse(event: str, data: dict[str, Any]) -> str:
    """Format one Server-Sent Event frame with mandatory trailing blank line."""
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _format_provider_error(exc: Exception, fallback_hint: str) -> str:
    """Return a clean, key-scrubbed error summary for UI display."""
    raw = " ".join(str(exc).split())
    for secret in (get_gemini_api_key(), get_groq_api_key()):
        if secret:
            raw = raw.replace(secret, "[KEY]")
    if len(raw) > 260:
        raw = f"{raw[:257]}..."
    if raw:
        return f"{type(exc).__name__}: {raw} | {fallback_hint}"
    return f"{type(exc).__name__} | {fallback_hint}"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    init_rag_db()
    init_automation_db()
    logger.info("SolveMate AI backend startup complete.")
    yield


app = FastAPI(
    title=settings.app_name,
    description="Think. Research. Plan. Execute. Verify. — Local AI Problem-Solving Agent API",
    version="0.8.3",
    lifespan=lifespan,
)


# --- Request / Response Schemas ---


class ProblemRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    session_id: str | None = Field(default=None, max_length=100)
    provider: Literal["ollama", "groq", "gemini"] = Field(default="ollama")
    model_name: str | None = Field(default=None, max_length=120)
    auto_route: bool = Field(default=False)


class WorkflowRequest(BaseModel):
    goal: str = Field(..., min_length=1, max_length=2000)
    use_web_search: bool = Field(default=False)


class SandboxRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=4000)


class SandboxResponse(BaseModel):
    success: bool
    stdout: str
    stderr: str
    error: str | None = None


class VisionResponse(BaseModel):
    provider_used: str
    model_used: str
    mime_type: str
    filename: str
    answer: str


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
    provider_used: str = "ollama"
    model_used: str = ""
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


class TaskItem(BaseModel):
    id: int
    title: str
    action_type: Literal["save_markdown_report", "save_checklist", "webhook_post"]
    payload: dict[str, Any]
    status: Literal["pending_approval", "executed", "rejected", "failed"]
    result_text: str
    created_at: str
    updated_at: str


class ManualTaskRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=160)
    action_type: Literal["save_markdown_report", "save_checklist", "webhook_post"]
    payload: dict[str, Any]


class WorkflowResponse(BaseModel):
    report_title: str
    summary: str
    action_steps: list[str]
    report_markdown: str
    verification_passed: bool
    verification_issues: list[str]
    attempts: int
    queued_tasks: list[TaskItem]


class ChecklistItem(BaseModel):
    id: int
    project_name: str
    item_text: str
    is_done: bool
    created_at: str


class ChecklistToggleRequest(BaseModel):
    is_done: bool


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


@app.get("/api/models", tags=["System"])
def get_available_models(refresh: bool = Query(default=False)) -> dict[str, Any]:
    return list_available_providers(force_refresh=refresh)


@app.get("/api/vision/models", tags=["Vision"])
def get_vision_models(refresh: bool = Query(default=False)) -> dict[str, Any]:
    return {
        "ollama_vision_models": list_ollama_vision_models(force_refresh=refresh),
        "gemini_configured": has_gemini_api_key(),
        "gemini_models": DEFAULT_GEMINI_MODELS,
    }


@app.get("/api/snapshot", tags=["System"])
def get_workspace_snapshot(refresh_models: bool = Query(default=False)) -> dict[str, Any]:
    return {
        "health": {
            "status": "ok",
            "app_name": settings.app_name,
            "environment": settings.app_env,
            "model": settings.ollama_model,
            "ollama_base_url": settings.ollama_base_url,
        },
        "models": list_available_providers(force_refresh=refresh_models),
        "vision_models": list_ollama_vision_models(force_refresh=refresh_models),
        "vision_gemini_ready": has_gemini_api_key(),
        "sessions": list_sessions(),
        "tasks": list_tasks(),
        "documents": list_documents(),
        "memories": list_user_memories(),
        "checklists": [
            {
                "id": item["id"],
                "project_name": item["project_name"],
                "item_text": item["item_text"],
                "is_done": bool(item["is_done"]),
                "created_at": item["created_at"],
            }
            for item in list_checklists()
        ],
    }


# --- Vision Endpoint ---


@app.post("/api/vision/analyze", response_model=VisionResponse, tags=["Vision"])
def analyze_uploaded_image(
    file: UploadFile = File(...),
    prompt: str = Form(default=DEFAULT_VISION_PROMPT),
    provider: Literal["ollama", "gemini"] = Form(default="ollama"),
    model_name: str | None = Form(default=None),
) -> VisionResponse:
    filename = (file.filename or "image").strip()
    image_bytes = file.file.read()
    if not image_bytes:
        raise HTTPException(status_code=400, detail="Uploaded image is empty.")
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=400, detail="Image exceeds 8 MB size limit.")

    try:
        result = analyze_image_bytes(
            image_bytes=image_bytes,
            prompt=prompt,
            filename=filename,
            provider=provider,
            model_name=(model_name or "").strip() or None,
        )
        return VisionResponse(**result)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Error while running /api/vision/analyze")
        hint = (
            "AI Studio mein API key restriction/verification check karein, ya Offline (Ollama) select karein."
            if provider == "gemini"
            else "Ollama running aur local vision model check karein, ya Online (Gemini) select karein."
        )
        raise HTTPException(
            status_code=500,
            detail=f"Vision analysis failed — {_format_provider_error(exc, hint)}",
        ) from None


# --- Code Sandbox Endpoint ---


@app.post("/api/sandbox/run", response_model=SandboxResponse, tags=["Sandbox"])
def run_sandbox_code(request: SandboxRequest) -> SandboxResponse:
    result = execute_python_sandbox(request.code)
    return SandboxResponse(**result)


# --- Agent & Workflow Endpoints ---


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
        result = run_agent_query(
            cleaned_message,
            session_id=active_session_id,
            provider=request.provider,
            model_name=request.model_name,
            auto_route=request.auto_route,
        )
        steps = [ExecutionStep(**step) for step in result.get("steps", [])]
        return ChatResponse(
            session_id=active_session_id,
            provider_used=result.get("provider_used", request.provider),
            model_used=result.get("model_used", ""),
            answer=result.get("answer", ""),
            steps=steps,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Error while running /api/chat")
        hint = "Selected provider ki API key/status check karein."
        raise HTTPException(
            status_code=500,
            detail=f"Agent execution failed — {_format_provider_error(exc, hint)}",
        ) from None


@app.post("/api/chat/stream", tags=["Agent"])
def chat_with_agent_stream(request: ChatRequest) -> StreamingResponse:
    cleaned_message = request.message.strip()
    if not cleaned_message:
        raise HTTPException(status_code=400, detail="Message cannot be blank or whitespace only.")

    active_session_id = (
        request.session_id.strip()
        if request.session_id and request.session_id.strip()
        else str(uuid4())
    )

    def event_generator():
        yield _format_sse(
            "status",
            {
                "message": "Checking memory, tools, and routing model...",
                "session_id": active_session_id,
            },
        )
        try:
            for event in stream_agent_query(
                cleaned_message,
                session_id=active_session_id,
                provider=request.provider,
                model_name=request.model_name,
                auto_route=request.auto_route,
            ):
                event_type = str(event.get("type", "status"))
                yield _format_sse(event_type, event)
        except ValueError as exc:
            yield _format_sse("error", {"detail": str(exc)})
        except Exception as exc:
            logger.exception("Error while running /api/chat/stream")
            hint = "Selected provider ki API key/status check karein ya uvicorn logs dekhein."
            yield _format_sse(
                "error",
                {"detail": f"Agent stream failed — {_format_provider_error(exc, hint)}"},
            )

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/api/workflow/run", response_model=WorkflowResponse, tags=["Workflow"])
def execute_workflow(request: WorkflowRequest) -> WorkflowResponse:
    cleaned_goal = request.goal.strip()
    if not cleaned_goal:
        raise HTTPException(status_code=400, detail="Goal cannot be blank.")

    try:
        res = run_workflow(cleaned_goal, use_web_search=request.use_web_search)
        return WorkflowResponse(
            report_title=res.get("report_title", ""),
            summary=res.get("summary", ""),
            action_steps=res.get("action_steps", []),
            report_markdown=res.get("report_markdown", ""),
            verification_passed=bool(res.get("verification_passed", False)),
            verification_issues=res.get("verification_issues", []),
            attempts=int(res.get("attempts", 1)),
            queued_tasks=[TaskItem(**t) for t in res.get("queued_tasks", [])],
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception:
        logger.exception("Error while running /api/workflow/run")
        raise HTTPException(
            status_code=500,
            detail="Workflow execution failed. Check that Ollama is running locally.",
        ) from None


# --- Human-Approval Automation & Checklist Endpoints ---


@app.get("/api/tasks", response_model=list[TaskItem], tags=["Automation"])
def get_all_tasks(status: str | None = Query(default=None)) -> list[TaskItem]:
    return [TaskItem(**t) for t in list_tasks(status=status)]


@app.post("/api/tasks", response_model=TaskItem, status_code=201, tags=["Automation"])
def queue_manual_task(request: ManualTaskRequest) -> TaskItem:
    task = create_pending_task(
        title=request.title,
        action_type=request.action_type,
        payload=request.payload,
    )
    return TaskItem(**task)


@app.post("/api/tasks/{task_id}/approve", response_model=TaskItem, tags=["Automation"])
def approve_task(task_id: int) -> TaskItem:
    try:
        updated = approve_and_execute_task(task_id)
        return TaskItem(**updated)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/tasks/{task_id}/reject", response_model=TaskItem, tags=["Automation"])
def decline_task(task_id: int) -> TaskItem:
    try:
        updated = reject_task(task_id)
        return TaskItem(**updated)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.delete("/api/tasks/{task_id}", response_model=DeleteResponse, tags=["Automation"])
def remove_task(task_id: int) -> DeleteResponse:
    deleted = delete_task(task_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Task not found.")
    return DeleteResponse(deleted=True, message=f"Task ID {task_id} deleted.")


@app.get("/api/checklists", response_model=list[ChecklistItem], tags=["Automation"])
def get_all_checklists() -> list[ChecklistItem]:
    return [
        ChecklistItem(
            id=item["id"],
            project_name=item["project_name"],
            item_text=item["item_text"],
            is_done=bool(item["is_done"]),
            created_at=item["created_at"],
        )
        for item in list_checklists()
    ]


@app.patch("/api/checklists/{item_id}", response_model=DeleteResponse, tags=["Automation"])
def update_checklist_status(item_id: int, request: ChecklistToggleRequest) -> DeleteResponse:
    updated = toggle_checklist_item(item_id, request.is_done)
    if not updated:
        raise HTTPException(status_code=404, detail="Checklist item not found.")
    return DeleteResponse(deleted=False, message=f"Checklist item {item_id} updated.")


@app.delete("/api/checklists/{item_id}", response_model=DeleteResponse, tags=["Automation"])
def remove_checklist_item(item_id: int) -> DeleteResponse:
    deleted = delete_checklist_item(item_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Checklist item not found.")
    return DeleteResponse(deleted=True, message=f"Checklist item {item_id} deleted.")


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