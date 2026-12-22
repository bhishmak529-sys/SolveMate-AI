<div align="center">

# SolveMate AI

**Local-First, Multi-Modal AI Agent Workspace**  
*Think · Research · Plan · Execute · Verify*

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-Workspace_UI-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangChain_%2B_LangGraph-Agent_Core-1C3C3C?style=for-the-badge)
![Ollama](https://img.shields.io/badge/Ollama-Local_First-000000?style=for-the-badge)
![SQLite](https://img.shields.io/badge/SQLite-Persistence-003B57?style=for-the-badge&logo=sqlite&logoColor=white)

</div>

---

## Overview

**SolveMate AI** is a full-stack, local-first AI agent workspace built with **FastAPI**, **Streamlit**, **LangChain / LangGraph**, and **SQLite**. It runs privately on local **Ollama** models by default while seamlessly supporting cloud fallbacks (**Google Gemini** and **Groq**) for high-speed reasoning, vision, and speech-to-text.

Unlike standard chat wrappers, SolveMate AI combines **live SSE tool-calling**, **document RAG**, **sandboxed Python execution**, **vision analysis**, **voice commands (STT/TTS)**, and **Human-in-the-Loop (HITL) n8n webhook automation** inside a unified desktop-style workspace.

---

## Architecture

```text
┌──────────────────────────────────────────────────────────────────────────┐
│                     Streamlit Workspace UI (:8501)                       │
│  Command Center | AI Chat & Voice | Workflow | Vision | Sandbox | HITL  │
└────────────────────────────────────┬─────────────────────────────────────┘
                                     │ HTTP / Live SSE Stream
                                     ▼
┌──────────────────────────────────────────────────────────────────────────┐
│                       FastAPI Backend (:8000)                            │
│  ┌──────────────────────┐   ┌───────────────────────┐   ┌─────────────┐ │
│  │  LangGraph Agent     │   │  Multi-Model Factory  │   │ Voice &     │ │
│  │  • SSE Streaming     │◄─►│  • Ollama (Local)     │   │ Vision API  │ │
│  │  • Auto-Routing      │   │  • Google Gemini      │   │ • Groq STT  │ │
│  │  • Call Limiter      │   │  • Groq Cloud         │   │ • Edge TTS  │ │
│  └──────────┬───────────┘   └───────────────────────┘   └─────────────┘ │
│             │                                                            │
│   ┌─────────┴─────────────────────────────────────────────┐             │
│   │ Tool Suite                                            │             │
│   │ • Web Search  • PDF RAG  • Python Sandbox  • Math/Time│             │
│   │ • queue_n8n_webhook (queues pending_approval only)    │             │
│   └─────────────────────────┬─────────────────────────────┘             │
│                             ▼                                            │
│  ┌──────────────────────┐   ┌─────────────────────────────────────────┐ │
│  │ SQLite Persistence   │   │ HITL Task Executor (`task_executor.py`) │ │
│  │ • Chat Sessions      │   │ Pending Queue ─► Human Approval ─► n8n  │ │
│  │ • User Memories      │   │ (POST /webhook/solvemate — never auto)  │ │
│  └──────────────────────┘   └─────────────────────────────────────────┘ │
└──────────────────────────────────────────────────────────────────────────┘
```

---

## Core Capabilities

| Module | What It Does |
| :--- | :--- |
| **AI Chat & Live SSE** | Real-time token streaming with live tool-call traces (`status`, `step`, `token`, `done`) and session history persistence. |
| **Multi-Model Engine** | Local-first **Ollama** inference with automatic model routing plus optional **Gemini** and **Groq** cloud engines. |
| **Voice Command Mode** | Record voice queries via **Groq Whisper STT** and listen to cleaned Markdown-free answers via **Edge TTS** or offline TTS. |
| **Vision Studio** | Analyze images locally via Ollama vision models or online via Gemini Vision with automatic `503` model fallback. |
| **Knowledge Vault (RAG)** | Upload PDFs/documents and query grounded excerpts using `search_documents`. |
| **Python Sandbox** | Execute short Python scripts safely for data analysis, math verification, and statistics (`run_python_sandbox`). |
| **Workflow & Quick Planner** | Structured multi-step workflow execution (`workflow.py`) and task planning (`planner.py`). |
| **Approvals & n8n Automation** | Agent queues outbound webhook payloads (`queue_n8n_webhook`) as `pending_approval`; payloads fire only after explicit user approval in **Approvals & Tasks**. |
| **Memory Manager** | Stores user-approved preferences in SQLite to personalize responses without overriding safety rules. |

---

## Project Structure

```text
SolveMate-AI/
├── backend/
│   ├── app/
│   │   ├── agents/
│   │   │   ├── main_agent.py       # Tool-calling agent + SSE streaming
│   │   │   ├── planner.py          # Quick planner logic
│   │   │   └── workflow.py         # Multi-step workflow engine
│   │   ├── automation/
│   │   │   └── task_executor.py    # HITL approval queue & webhook executor
│   │   ├── core/
│   │   │   ├── config.py           # Environment & settings loader
│   │   │   └── llm_factory.py      # Ollama / Gemini / Groq factory & auto-router
│   │   ├── memory/
│   │   │   └── database.py         # SQLite sessions, messages & user memory
│   │   ├── rag/
│   │   │   └── pdf_rag.py          # Document indexing & retrieval tool
│   │   ├── tools/
│   │   │   ├── basic_tools.py      # Datetime, deadlines, safe calculator
│   │   │   ├── code_sandbox.py     # Sandboxed Python runner
│   │   │   ├── n8n_tool.py         # HITL-safe n8n webhook queue tool
│   │   │   ├── vision.py           # Local + cloud vision analysis
│   │   │   ├── voice.py            # STT/TTS pipeline & text cleaner
│   │   │   └── web_search.py       # Live web search tool
│   │   └── main.py                 # FastAPI REST & SSE server
│   └── verify_llm.py               # Quick local LLM connectivity check
├── frontend/
│   ├── app.py                      # Streamlit multi-page workspace UI
│   └── ui_components.py            # Reusable styling & UI helpers
├── tests/
│   ├── test_api.py                 # Core API & vision endpoint tests
│   ├── test_voice.py               # Voice status, STT, TTS & cleaner tests
│   └── test_n8n.py                 # n8n tool validation & HITL queue tests
├── .streamlit/config.toml          # Streamlit theme & server config
├── .env.example                    # Safe configuration template
├── requirements.txt                # Python dependencies
└── start_app.ps1                   # One-click Windows launcher
```

---

## Quick Start (Windows / Local)

### 1. Prerequisites
* **Python 3.11+**
* **Ollama** installed and running locally (`http://localhost:11434`)
* At least one local Ollama model pulled (example: `ollama pull qwen3:4b`)

### 2. Clone & Install

```powershell
git clone [https://github.com/bhishmak529-sys/SolveMate-AI.git](https://github.com/bhishmak529-sys/SolveMate-AI.git)
cd SolveMate-AI

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. Configure Environment

Copy `.env.example` to `.env` and fill in your optional cloud API keys:

```powershell
Copy-Item .env.example .env
```

```env
APP_NAME=SolveMate AI
APP_ENV=development
LOG_LEVEL=INFO

# Local Ollama Settings
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen3:4b
OLLAMA_TEMPERATURE=0.2
OLLAMA_NUM_CTX=4096

# Optional Cloud Providers (Vision / Voice / Fast Reasoning)
GEMINI_API_KEY=your_gemini_api_key_here
GROQ_API_KEY=your_groq_api_key_here

# Default n8n Webhook Target (Human-in-the-Loop Approved)
N8N_WEBHOOK_URL=http://localhost:5678/webhook/solvemate
```

### 4. Launch Workspace

```powershell
.\start_app.ps1
```

* **Workspace UI:** `http://localhost:8501`
* **FastAPI Docs:** `http://localhost:8000/docs`

---

## Human-in-the-Loop (HITL) n8n Automation

SolveMate AI never auto-fires external webhooks. Every automation request follows a strict 3-step safety loop:

1. **Request in Chat or Voice:**  
   *"Send a summary to n8n titled 'Study Check' with message 'Daily goals completed'"*
2. **Queue (`pending_approval`):**  
   The agent invokes `queue_n8n_webhook`, saving the validated JSON payload and target URL (`N8N_WEBHOOK_URL`) in the approval queue.
3. **Human Verification:**  
   Open **Approvals & Tasks** in the sidebar, inspect the payload, and click **Approve & Execute** to send the live `POST` request to your local or cloud n8n webhook (`POST /webhook/solvemate`).

---

## Running Tests

The unit test suite runs offline using mocks for external APIs and webhooks:

```powershell
python -m unittest discover -s tests -v
```

Expected output: **17 tests passing (`OK`)** across API, Vision, Voice (STT/TTS), and n8n HITL modules.

---

## Security & Privacy Notes

* `.env` and local SQLite data (`data/`) are excluded via `.gitignore` — never commit real API keys.
* External actions (n8n webhooks) require explicit human confirmation before execution.
* Local Ollama mode keeps standard chat, RAG, and sandbox workflows on your machine.