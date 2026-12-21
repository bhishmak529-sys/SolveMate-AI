"""
Multi-Step LangGraph Workflow for SolveMate AI (Level 3).
Pipeline: Research -> Plan -> Verify (with retry) -> Propose Human-Approved Actions.
"""

import logging
import re
import sys
from typing import Any, TypedDict

from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import ChatOllama
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

from backend.app.automation.task_executor import create_pending_task, delete_task, init_automation_db
from backend.app.core.config import get_settings
from backend.app.rag.pdf_rag import query_documents
from backend.app.tools.web_search import web_search

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("solvemate.workflow")


class WorkflowPlanOutput(BaseModel):
    report_title: str = Field(description="Short title for this solution report (3-8 words).")
    summary: str = Field(description="Clear 2-3 sentence executive summary.")
    action_steps: list[str] = Field(
        description="3 to 6 concrete, ordered action items starting with verbs. No questions."
    )
    report_markdown: str = Field(
        description="Detailed markdown report containing overview, key findings, and actionable steps."
    )


class WorkflowState(TypedDict):
    goal: str
    use_web_search: bool
    research_context: str
    report_title: str
    summary: str
    action_steps: list[str]
    report_markdown: str
    verification_passed: bool
    verification_issues: list[str]
    attempts: int
    queued_tasks: list[dict[str, Any]]


def research_node(state: WorkflowState) -> dict[str, Any]:
    """Gather context from local uploaded documents and optional free web search."""
    goal = state["goal"]
    sections: list[str] = []

    doc_matches = query_documents(goal, top_k=3)
    if doc_matches:
        doc_lines = [
            f"- [{m['filename']} p.{m['page_number']}]: {m['content']}"
            for m in doc_matches
        ]
        sections.append("LOCAL DOCUMENTS:\n" + "\n".join(doc_lines))

    if state.get("use_web_search", False):
        web_result = web_search.invoke({"query": goal, "max_results": 3})
        sections.append("WEB RESEARCH:\n" + str(web_result))

    context = "\n\n".join(sections) if sections else "No external documents or web search used."
    logger.info("Research node complete (context_chars=%d)", len(context))
    return {"research_context": context}


def plan_node(state: WorkflowState) -> dict[str, Any]:
    """Generate structured plan and markdown report using local Ollama model."""
    settings = get_settings()
    attempts = state.get("attempts", 0) + 1
    prev_issues = state.get("verification_issues", [])

    llm = ChatOllama(
        model=settings.ollama_model,
        base_url=settings.ollama_base_url,
        temperature=0.2,
        num_ctx=settings.ollama_num_ctx,
    ).with_structured_output(WorkflowPlanOutput)

    retry_hint = ""
    if prev_issues:
        retry_hint = (
            "\nFIX THESE ISSUES FROM THE PREVIOUS DRAFT:\n"
            + "\n".join(f"- {issue}" for issue in prev_issues)
        )

    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                (
                    "You are SolveMate AI's Planning & Synthesis Agent. "
                    "Produce a practical, well-structured plan and markdown report.\n"
                    "RULES:\n"
                    "1. Provide at least 3 and up to 6 concrete action_steps (imperative verbs, NO questions).\n"
                    "2. Write a useful report_markdown (at least 100 characters) with headings and bullets.\n"
                    "3. Only cite sources/facts present in the provided research context; do not invent URLs."
                    f"{retry_hint}"
                ),
            ),
            (
                "human",
                "Goal:\n{goal}\n\nResearch Context:\n{research_context}",
            ),
        ]
    )

    logger.info("Plan node running (attempt=%d)...", attempts)
    result: WorkflowPlanOutput = (prompt | llm).invoke(
        {
            "goal": state["goal"],
            "research_context": state["research_context"][:3500],
        }
    )

    return {
        "report_title": result.report_title.strip() or "SolveMate Action Plan",
        "summary": result.summary.strip(),
        "action_steps": [s.strip() for s in result.action_steps if s.strip()],
        "report_markdown": result.report_markdown.strip(),
        "attempts": attempts,
    }


def verify_node(state: WorkflowState) -> dict[str, Any]:
    """Programmatically verify plan completeness and quality."""
    issues: list[str] = []
    steps = state.get("action_steps", [])
    report = state.get("report_markdown", "")

    if len(steps) < 3:
        issues.append(f"Need at least 3 action_steps, got {len(steps)}.")
    for step in steps:
        if step.endswith("?"):
            issues.append(f"Action step must not be a question: '{step}'")
    if len(report) < 80:
        issues.append("report_markdown is too short; provide a fuller markdown report.")

    passed = len(issues) == 0
    logger.info("Verify node complete (passed=%s, issues=%d)", passed, len(issues))
    return {
        "verification_passed": passed,
        "verification_issues": issues,
    }


def route_after_verify(state: WorkflowState) -> str:
    if not state.get("verification_passed", False) and state.get("attempts", 0) < 2:
        return "plan"
    return "propose_actions"


def propose_actions_node(state: WorkflowState) -> dict[str, Any]:
    """Queue safe automation tasks for explicit human approval (never auto-executes)."""
    init_automation_db()
    title = state.get("report_title", "SolveMate Plan")
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", title.lower()).strip("_") or "solvemate_plan"

    queued: list[dict[str, Any]] = []

    if state.get("report_markdown"):
        queued.append(
            create_pending_task(
                title=f"Export Report: {title}",
                action_type="save_markdown_report",
                payload={
                    "filename": f"{slug}.md",
                    "content": f"# {title}\n\n{state['report_markdown']}\n",
                },
            )
        )

    if state.get("action_steps"):
        queued.append(
            create_pending_task(
                title=f"Add Checklist ({len(state['action_steps'])} items): {title}",
                action_type="save_checklist",
                payload={
                    "project": title,
                    "items": state["action_steps"],
                },
            )
        )

    logger.info("Queued %d task(s) for human approval.", len(queued))
    return {"queued_tasks": queued}


def build_workflow():
    graph = StateGraph(WorkflowState)
    graph.add_node("research", research_node)
    graph.add_node("plan", plan_node)
    graph.add_node("verify", verify_node)
    graph.add_node("propose_actions", propose_actions_node)

    graph.add_edge(START, "research")
    graph.add_edge("research", "plan")
    graph.add_edge("plan", "verify")
    graph.add_conditional_edges(
        "verify",
        route_after_verify,
        {
            "plan": "plan",
            "propose_actions": "propose_actions",
        },
    )
    graph.add_edge("propose_actions", END)
    return graph.compile()


def run_workflow(goal: str, use_web_search: bool = False) -> dict[str, Any]:
    cleaned_goal = goal.strip()
    if not cleaned_goal:
        raise ValueError("Goal cannot be empty.")

    app = build_workflow()
    initial_state: WorkflowState = {
        "goal": cleaned_goal,
        "use_web_search": use_web_search,
        "research_context": "",
        "report_title": "",
        "summary": "",
        "action_steps": [],
        "report_markdown": "",
        "verification_passed": False,
        "verification_issues": [],
        "attempts": 0,
        "queued_tasks": [],
    }
    return app.invoke(initial_state)


if __name__ == "__main__":
    print("=== SolveMate AI: Level 3 LangGraph Workflow Test ===")
    try:
        res = run_workflow(
            "Create a 2-week Python and DSA interview preparation plan for a college student.",
            use_web_search=False,
        )
        print("Title             :", res["report_title"])
        print("Attempts          :", res["attempts"])
        print("Verify Passed     :", res["verification_passed"])
        print("Steps Count       :", len(res["action_steps"]))
        print("Queued Tasks      :", [t["title"] for t in res["queued_tasks"]])

        for task in res["queued_tasks"]:
            delete_task(task["id"])
        print("Cleanup           : Temporary queued tasks deleted.")
        print("=====================================================")
    except Exception as exc:
        logger.error("Workflow test failed: %s", exc)
        sys.exit(1)