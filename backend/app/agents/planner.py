"""
Problem Analyzer & Basic Planning Chain for SolveMate AI.

Uses a modern LangChain LCEL chain (ChatPromptTemplate | structured ChatOllama)
to turn a user's natural-language problem into a validated ProblemPlan object.
"""

import logging
import sys
from typing import Literal

from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import ChatOllama
from pydantic import BaseModel, Field

from backend.app.core.config import get_settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("solvemate.planner")


class ProblemPlan(BaseModel):
    """Structured analysis and initial action plan for a user's problem."""

    problem_summary: str = Field(
        description="1 to 2 sentence clear summary of the user's core problem."
    )
    category: Literal[
        "study",
        "career",
        "business",
        "freelancing",
        "research",
        "tech",
        "general",
    ] = Field(description="Most fitting category for this problem.")
    action_steps: list[str] = Field(
        description=(
            "3 to 5 concrete, ordered imperative instructions telling the user WHAT TO DO "
            "(each must start with an action verb such as 'List', 'Create', 'Schedule', 'Block', or 'Review'). "
            "Must NOT be questions and must NOT end with '?'."
        )
    )
    needs_clarification: bool = Field(
        description="True if important details are missing, else False."
    )
    clarification_questions: list[str] = Field(
        default_factory=list,
        description=(
            "Up to 3 short questions asking the user for missing details "
            "(each should end with '?'). Must be completely different from action_steps."
        ),
    )


def build_planner_chain():
    """Build and return the LangChain LCEL chain for problem planning."""
    settings = get_settings()

    llm = ChatOllama(
        model=settings.ollama_model,
        base_url=settings.ollama_base_url,
        temperature=settings.ollama_temperature,
        num_ctx=settings.ollama_num_ctx,
    )

    structured_llm = llm.with_structured_output(ProblemPlan)

    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                (
                    "You are the Planning Module of SolveMate AI. "
                    "Analyze the user's problem and produce a practical, honest plan. "
                    "Do not invent facts or claim external actions were performed.\n\n"
                    "STRICT RULES FOR SEPARATING FIELDS:\n"
                    "1. action_steps: Concrete commands telling the user what to do right now "
                    "(e.g., 'List all chapters by exam weightage.'). Never write questions here.\n"
                    "2. clarification_questions: Questions asking the user for missing facts "
                    "(e.g., 'How many hours per day can you study?'). "
                    "NEVER copy or repeat text from action_steps into clarification_questions, or vice versa."
                ),
            ),
            ("human", "User problem:\n{user_problem}"),
        ]
    )

    chain = prompt | structured_llm
    return chain


def check_plan_quality(plan: ProblemPlan) -> list[str]:
    """Run basic programmatic checks to catch common small-LLM mistakes."""
    issues: list[str] = []

    normalized_actions = {step.strip().lower() for step in plan.action_steps}
    normalized_questions = {q.strip().lower() for q in plan.clarification_questions}

    overlap = normalized_actions.intersection(normalized_questions)
    if overlap:
        issues.append("action_steps and clarification_questions contain duplicate items.")

    for step in plan.action_steps:
        if step.strip().endswith("?"):
            issues.append(f"Action step looks like a question: '{step}'")

    return issues


def analyze_problem(user_problem: str) -> ProblemPlan:
    """Run the planner chain on a user's problem statement."""
    cleaned_input = user_problem.strip()
    if not cleaned_input:
        raise ValueError("Problem description cannot be empty.")

    logger.info("Running Problem Planner chain...")
    chain = build_planner_chain()
    result: ProblemPlan = chain.invoke({"user_problem": cleaned_input})
    return result


if __name__ == "__main__":
    sample_problem = (
        "I am a college student with exams in 3 weeks and 4 tough subjects to cover. "
        "I keep getting distracted by my phone and don't know how to divide my study time."
    )

    try:
        plan = analyze_problem(sample_problem)
        quality_issues = check_plan_quality(plan)

        print("\n=== SolveMate AI: Structured Problem Plan ===")
        print(f"Category            : {plan.category}")
        print(f"Summary             : {plan.problem_summary}")
        print(f"Needs Clarification : {plan.needs_clarification}")

        print("\nAction Steps:")
        for i, step in enumerate(plan.action_steps, start=1):
            print(f"  {i}. {step}")

        if plan.clarification_questions:
            print("\nClarification Questions:")
            for i, q in enumerate(plan.clarification_questions, start=1):
                print(f"  {i}. {q}")

        if quality_issues:
            print("\n[QUALITY WARNING]")
            for issue in quality_issues:
                print(f"  - {issue}")
        else:
            print("\n[QUALITY CHECK] Passed: action steps and questions are properly separated.")
        print("=============================================")

    except Exception as exc:
        logger.error("Planner chain failed: %s", exc)
        sys.exit(1)