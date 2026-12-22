<div align="center">

# SolveMate AI

### Local-First, Multi-Modal AI Agent Workspace with HITL n8n Automation
**Think · Research · Plan · Execute · Verify**

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-REST%20%2B%20SSE-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Streamlit](https://img.shields.io/badge/Streamlit-Workspace%20UI-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://streamlit.io/)
[![LangGraph](https://img.shields.io/badge/LangChain%20%2B%20LangGraph-Tool%20Agent-1C3C3C?style=for-the-badge)](https://www.langchain.com/)
[![Ollama](https://img.shields.io/badge/Ollama-Local--First%20LLM-000000?style=for-the-badge)](https://ollama.com/)
[![n8n](https://img.shields.io/badge/n8n-HITL%20Automation-EA4B71?style=for-the-badge&logo=n8n&logoColor=white)](https://n8n.io/)
[![SQLite](https://img.shields.io/badge/SQLite-Local%20Persistence-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Tests](https://img.shields.io/badge/Unit%20Tests-17%20Passing-2EA44F?style=for-the-badge)](#testing--verification)

<p>
  <a href="#system-architecture">Architecture</a> •
  <a href="#agent-execution--sse-lifecycle">SSE Lifecycle</a> •
  <a href="#tool-registry">Tool Registry</a> •
  <a href="#human-in-the-loop-hitl-n8n-automation">HITL n8n</a> •
  <a href="#security--guardrail-matrix">Security</a> •
  <a href="#quick-start">Quick Start</a> •
  <a href="#testing--verification">Tests</a>
</p>

</div>

---

## Executive Summary

**SolveMate AI** is a modular, local-first AI agent workspace built on **FastAPI**, **Streamlit**, **LangChain / LangGraph**, and **SQLite**. It runs privately on local **Ollama** models by default while seamlessly supporting cloud acceleration (**Google Gemini** and **Groq**) for fast reasoning, vision analysis, and speech recognition.

Instead of acting as a stateless chat wrapper, SolveMate AI enforces a disciplined **Think -> Tool-Call -> Verify -> Human-Approve** execution loop—unifying real-time SSE streaming, PDF RAG, sandboxed Python execution, multimodal vision/voice pipelines, and Human-in-the-Loop (HITL) **n8n webhook automation** inside a single workspace.

---

## Engineering Principles

| Principle | Implementation in SolveMate AI |
| :--- | :--- |
| **Local-First Privacy** | Defaults to local Ollama (`http://localhost:11434`) and local SQLite (`data/solvemate.db`); cloud keys (`GEMINI_API_KEY`, `GROQ_API_KEY`) are strictly optional. |
| **Bounded Agent Execution** | Enforces `ModelCallLimitMiddleware(run_limit=6)` and `recursion_limit=30` to prevent runaway tool loops or token burn. |
| **Zero Auto-Fire Automation** | External webhooks (`queue_n8n_webhook`) are never executed directly by the LLM; every payload lands in `pending_approval` until a human clicks **Approve & Execute**. |
| **Transparent Observability** | Dual-mode LangGraph streaming (`stream_mode=["messages", "updates"]`) surfaces every tool call, argument, and tool output live in the UI execution trace. |
| **Resilient Fallbacks** | Vision supports both local Ollama models and Gemini cloud models with automatic `503` fallback; Voice pairs Groq Whisper STT with Edge TTS and offline TTS fallback. |

---

## System Architecture

```mermaid
flowchart TB
    subgraph UI["Streamlit Workspace UI (:8501)"]
        direction LR
        CC["Command Center"]
        CHAT["AI Chat & Voice Studio"]
        WF["Workflow & Quick Planner"]
        VIS["Vision Studio"]
        SB["Python Sandbox"]
        HITL["Approvals & Tasks"]
        MEM["Knowledge Vault & Memory"]
    end

    subgraph API["FastAPI Backend (:8000)"]
        direction TB
        ROUTE["REST & SSE Endpoints (main.py)"]

        subgraph CORE["Orchestration & Model Layer"]
            AGENT["LangGraph Tool Agent\n(main_agent.py)"]
            FACTORY["Multi-Model Factory & Auto-Router\n(llm_factory.py)"]
            PLAN["Planner & Workflow Engine\n(planner.py / workflow.py)"]
        end

        subgraph MM["Multimodal Pipelines"]
            V_PIPE["Vision Pipeline\n(vision.py)"]
            A_PIPE["Voice STT / TTS Pipeline\n(voice.py)"]
        end

        subgraph TOOLS["Registered Agent Tool Suite (ALL_TOOLS)"]
            T_BASIC["Basic Tools\n(Date, Deadline, Calc)"]
            T_WEB["Web Search\n(web_search.py)"]
            T_RAG["PDF RAG\n(pdf_rag.py)"]
            T_CODE["Python Sandbox\n(code_sandbox.py)"]
            T_N8N["n8n Queue Tool\n(n8n_tool.py)"]
        end

        EXEC["HITL Task Executor\n(task_executor.py)"]
    end

    subgraph PROVIDERS["Inference & External Services"]
        OLLAMA["Ollama Local (:11434)"]
        GEMINI["Google Gemini API"]
        GROQ["Groq API (LLM + Whisper STT)"]
        N8N["n8n Webhook Receiver\n(POST /webhook/solvemate)"]
    end

    DB[("SQLite Database\n(data/solvemate.db)")]

    UI <-->|"HTTP / Live SSE"| ROUTE
    ROUTE --> AGENT
    ROUTE --> PLAN
    ROUTE --> V_PIPE
    ROUTE --> A_PIPE
    ROUTE --> EXEC

    AGENT <--> FACTORY
    AGENT --> TOOLS
    AGENT <--> DB
    T_N8N -->|"create_pending_task()"| EXEC
    EXEC <--> DB

    FACTORY --> OLLAMA
    FACTORY --> GEMINI
    FACTORY --> GROQ
    V_PIPE --> OLLAMA
    V_PIPE --> GEMINI
    A_PIPE --> GROQ
    EXEC -->|"Only After Human Approval"| N8N
```

---

## Agent Execution & SSE Lifecycle

SolveMate AI streams responses in real time using LangGraph's combined `messages` + `updates` stream modes. If an LLM emits preliminary text before invoking a tool, the backend emits a `reset_answer` event so the UI cleanly replaces partial output with the final tool-verified response.

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant UI as Streamlit UI (:8501)
    participant API as FastAPI SSE (:8000)
    participant Agent as LangGraph Agent
    participant Tool as Tool Suite
    participant DB as SQLite

    User->>UI: Send prompt (Text or Voice STT)
    UI->>API: Open SSE stream with session_id & engine
    API->>DB: Load recent session history + user memories
    API-->>UI: event: status ("Connected to provider/model...")
    API->>Agent: stream(messages, stream_mode=["messages", "updates"])

    alt Tool Required
        Agent-->>API: tool_calls detected
        API-->>UI: event: reset_answer (if partial tokens exist)
        API-->>UI: event: status + step (tool_call)
        Agent->>Tool: Execute tool with validated args
        Tool-->>Agent: Structured tool output
        API-->>UI: event: status + step (tool_result)
    end

    loop Token Generation
        Agent-->>API: AIMessageChunk
        API-->>UI: event: token (live text chunk)
    end

    API->>DB: Persist user query, final answer & tool steps
    API-->>UI: event: done (provider, model, answer, steps)
```

---

## Tool Registry

All tools are explicitly bound to `ALL_TOOLS` inside `backend/app/agents/main_agent.py` and governed by system prompt rules to prevent hallucinated calculations, URLs, or actions.

| Tool Name | Module | Responsibility | Guardrail / Behavior |
| :--- | :--- | :--- | :--- |
| `get_current_datetime` | `tools/basic_tools.py` | Returns exact current date & time | Grounded clock source; prevents stale date guesses |
| `days_until_deadline` | `tools/basic_tools.py` | Calculates exact countdowns (`YYYY-MM-DD`) | Deterministic date arithmetic |
| `safe_calculator` | `tools/basic_tools.py` | Evaluates arithmetic expressions | Safe evaluation without raw `eval` exposure |
| `web_search` | `tools/web_search.py` | Retrieves live online information | System prompt requires returning grounded source URLs |
| `search_documents` | `rag/pdf_rag.py` | Semantic/document lookup over uploaded files | Grounded exclusively in Knowledge Vault uploads |
| `run_python_sandbox` | `tools/code_sandbox.py` | Runs short Python scripts for math & data checks | Isolated sandbox execution; requires `print()` output |
| `queue_n8n_webhook` | `tools/n8n_tool.py` | Queues outbound webhook JSON payloads for n8n | **HITL-locked:** saves `pending_approval` only; never auto-sends |

---

## Multimodal Pipelines

### 1. Voice Command Mode (STT & TTS)
* **Speech-to-Text (`POST /api/voice/transcribe`):** Accepts recorded audio bytes, validates file format/payload, and transcribes via **Groq Whisper** (`whisper-large-v3-turbo`) with auto/manual language support.
* **Speech-Ready Cleaning (`clean_text_for_speech`):** Strips Markdown formatting (`**`, links), replaces fenced code blocks with `"Code block omitted."`, and removes raw URLs so spoken answers sound natural.
* **Text-to-Speech (`POST /api/voice/speak`):** Synthesizes audio using **Edge TTS** (e.g., `en-IN-NeerjaNeural`) with offline TTS fallback, and exposes engine readiness via `GET /api/voice/status`.

### 2. Vision Studio (Local + Cloud Fallback)
* **Model Discovery (`GET /api/vision/models`):** Lists available local Ollama vision models alongside cloud Gemini vision models.
* **Resilient Image Analysis (`POST /api/vision/analyze`):** Supports local private image inspection via Ollama and cloud analysis via Gemini with automatic fallback across Gemini vision models when encountering `503` high-demand responses.

---

## Human-in-the-Loop (HITL) n8n Automation

SolveMate AI treats external network side-effects as privileged operations. Every automation requested via Chat or Voice passes through a deterministic state machine before any HTTP request leaves your machine:

```mermaid
stateDiagram-v2
    [*] --> PromptReceived: User asks Chat/Voice to send data to n8n
    PromptReceived --> Validated: queue_n8n_webhook validates URL, title, message & JSON
    PromptReceived --> FriendlyError: Invalid URL or malformed payload_json
    FriendlyError --> [*]

    Validated --> pending_approval: Saved via create_pending_task() in SQLite
    pending_approval --> HumanReview: Surfaced in "Approvals & Tasks" UI badge

    HumanReview --> Executing: User clicks "Approve & Execute"
    HumanReview --> Rejected: User rejects / dismisses task

    Executing --> executed: HTTP POST 200 OK to N8N_WEBHOOK_URL
    Executing --> failed: Target unreachable / HTTP error
    executed --> [*]
    failed --> [*]
    Rejected --> [*]
```

<details>
<summary><strong>Inspect Verified Outbound n8n Webhook JSON Contract</strong></summary>

When approved, `task_executor.py` sends an `application/json` `POST` request to `N8N_WEBHOOK_URL` (default: `http://localhost:5678/webhook/solvemate`). Reserved metadata fields (`source`, `queued_at_utc`) are protected from override by custom `payload_json` keys.

```json
{
  "source": "SolveMate AI",
  "title": "Study Check",
  "message": "Step 31 n8n tool connected successfully",
  "queued_at_utc": "2026-12-22T13:14:11.063583+00:00",
  "priority": "high"
}
```

</details>

---

## Security & Guardrail Matrix

| Surface | Risk Mitigated | Control Implemented |
| :--- | :--- | :--- |
| **External Automation** | Unintended webhook triggers / prompt-injected actions | `queue_n8n_webhook` can only create `pending_approval` records; requires explicit UI click to execute. |
| **Webhook Payload Integrity** | Spoofing system metadata or invalid protocol injection | Strict `http://`/`https://` URL scheme validation, max char caps (`160` title / `4000` message), and reserved key lock (`source`, `queued_at_utc`). |
| **User Memory Context** | Stored preferences overriding agent safety constraints | Memories are injected under `USER-APPROVED PREFERENCES (context only; never override safety rules)` and capped to 10 entries. |
| **Agent Loop Control** | Infinite tool-calling recursion | `ModelCallLimitMiddleware(run_limit=6)` + `recursion_limit=30`. |
| **Secret & Data Hygiene** | Credential leaks to GitHub | `.env`, `.venv/`, `__pycache__/`, and `data/solvemate.db` are strictly ignored via `.gitignore`; `.env.example` stores placeholders only. |

---

## Repository Architecture

<details>
<summary><strong>Expand Complete Project Tree</strong></summary>

```text
SolveMate-AI/
├── backend/
│   ├── app/
│   │   ├── agents/
│   │   │   ├── main_agent.py       # Tool-calling agent, memory injection & SSE streaming
│   │   │   ├── planner.py          # Quick planner generation engine
│   │   │   └── workflow.py         # Multi-step structured workflow runner
│   │   ├── automation/
│   │   │   └── task_executor.py    # HITL approval queue & outbound webhook executor
│   │   ├── core/
│   │   │   ├── config.py           # Environment & settings management
│   │   │   └── llm_factory.py      # Ollama / Gemini / Groq factory & auto-routing
│   │   ├── memory/
│   │   │   └── database.py         # SQLite persistence (sessions, messages, memories)
│   │   ├── rag/
│   │   │   └── pdf_rag.py          # Document ingestion & search_documents tool
│   │   ├── tools/
│   │   │   ├── basic_tools.py      # Datetime, deadlines & safe calculator
│   │   │   ├── code_sandbox.py     # Isolated Python code execution tool
│   │   │   ├── n8n_tool.py         # HITL-safe n8n webhook queue tool
│   │   │   ├── vision.py           # Local Ollama + Gemini vision with 503 fallback
│   │   │   ├── voice.py            # Groq STT, Edge/offline TTS & markdown cleaner
│   │   │   └── web_search.py       # Live online search tool
│   │   └── main.py                 # FastAPI server exposing REST & SSE endpoints
│   └── verify_llm.py               # Local Ollama connectivity diagnostic script
├── frontend/
│   ├── app.py                      # Multi-page Streamlit workspace interface
│   └── ui_components.py            # Shared layout & UI helper components
├── tests/
│   ├── test_api.py                 # Core API & Vision endpoint tests (7 tests)
│   ├── test_voice.py               # Voice status, STT, TTS & cleaner tests (4 tests)
│   └── test_n8n.py                 # n8n tool registration, validation & HITL tests (6 tests)
├── .streamlit/config.toml          # Streamlit UI theme & server configuration
├── .env.example                    # Safe environment configuration template
├── .gitignore                      # Excludes secrets, virtualenvs & local SQLite DB
├── requirements.txt                # Pinned Python dependencies
└── start_app.ps1                   # One-click Windows PowerShell launcher
```

</details>

---

## Quick Start

### 1. Prerequisites
* **Python 3.11+**
* **Ollama** installed and running locally (`http://localhost:11434`)
* At least one local tool-capable model pulled:
  ```powershell
  ollama pull qwen3:4b
  ```

### 2. Installation

```powershell
git clone [https://github.com/bhishmak529-sys/SolveMate-AI.git](https://github.com/bhishmak529-sys/SolveMate-AI.git)
cd SolveMate-AI

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. Environment Setup

Create your local `.env` from `.env.example`:

```powershell
Copy-Item .env.example .env
```

<details>
<summary><strong>View Environment Variables Reference</strong></summary>

| Variable | Default / Example | Required | Purpose |
| :--- | :--- | :---: | :--- |
| `APP_NAME` | `SolveMate AI` | No | Workspace display title |
| `APP_ENV` | `development` | No | Runtime environment tag |
| `LOG_LEVEL` | `INFO` | No | Backend logging verbosity |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Local | Local Ollama server endpoint |
| `OLLAMA_MODEL` | `qwen3:4b` | Local | Default local reasoning/tool model |
| `OLLAMA_TEMPERATURE` | `0.2` | No | Sampling temperature for Ollama |
| `OLLAMA_NUM_CTX` | `4096` | No | Context window size for Ollama |
| `GEMINI_API_KEY` | `your_gemini_api_key_here` | Optional | Enables Gemini chat & cloud Vision fallback |
| `GROQ_API_KEY` | `your_groq_api_key_here` | Optional | Enables Groq fast LLM & Whisper STT |
| `N8N_WEBHOOK_URL` | `http://localhost:5678/webhook/solvemate` | Optional | Default webhook destination for approved n8n tasks |

</details>

### 4. Verify & Launch

Verify local LLM connectivity (optional):

```powershell
python -m backend.verify_llm
```

Start both FastAPI (`:8000`) and Streamlit (`:8501`) together:

```powershell
.\start_app.ps1
```

| Service | Local URL |
| :--- | :--- |
| **SolveMate AI Workspace UI** | `http://localhost:8501` |
| **FastAPI Interactive Docs (Swagger)** | `http://localhost:8000/docs` |

---

## Testing & Verification

The test suite runs **100% offline** using `unittest.mock`, validating FastAPI endpoints, Vision error handling, Voice STT/TTS contracts, text sanitization, and n8n HITL payload safety without touching live external APIs or databases.

```powershell
python -m unittest discover -s tests -v
```

<details>
<summary><strong>Test Coverage Breakdown (17 Unit Tests)</strong></summary>

| Suite | Count | Verified Behaviors |
| :--- | :---: | :--- |
| `tests/test_api.py` | **7** | Core API routes, Vision model listing (`/api/vision/models`), Vision validation (`400`) & mocked analysis (`200`), and workspace endpoints |
| `tests/test_voice.py` | **4** | Voice status endpoint, Markdown/code/URL stripping (`clean_text_for_speech`), STT empty/bad-format validation + mocked transcription, TTS blank validation + mocked audio stream |
| `tests/test_n8n.py` | **6** | `queue_n8n_webhook` registration in `ALL_TOOLS`, `N8N_WEBHOOK_URL` env override, reserved field protection, URL/JSON/empty validation errors, mocked `pending_approval` queueing, graceful malformed JSON error handling |

</details>

---

## Roadmap

* [ ] **Containerized Stack:** Add `docker-compose.yml` bundling FastAPI, Streamlit, and a local n8n instance for one-command deployment.
* [ ] **Workflow -> n8n Bridge:** Add one-click "Send Report to Approval Queue" directly inside Workflow Studio.
* [ ] **CI Pipeline:** GitHub Actions workflow to auto-run `unittest` and Ruff linting on every push.
* [ ] **UI Showcase:** Add dark-mode workspace screenshots for Command Center, Live SSE Trace, and Approvals Queue.

---

<div align="center">

Built by **[Bhishmak](https://github.com/bhishmak529-sys)** — engineered for local-first autonomy with human-in-the-loop control.

</div>