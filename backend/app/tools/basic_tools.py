"""
Initial local tools for SolveMate AI (Level 1 Foundation).

All tools here are fast, deterministic, zero-budget Python utilities decorated
with @tool from langchain_core.tools so an LLM agent can safely invoke them.
"""

import ast
import logging
import operator
from datetime import date, datetime
from typing import Callable

from langchain_core.tools import tool

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("solvemate.tools")

# Explicitly allow-listed math operations (safe alternative to eval())
_BINARY_OPS: dict[type[ast.operator], Callable[[float, float], float]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

_UNARY_OPS: dict[type[ast.unaryop], Callable[[float], float]] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


def _eval_math_node(node: ast.AST) -> int | float:
    """Safely evaluate a single AST node containing only basic arithmetic."""
    if isinstance(node, ast.Expression):
        return _eval_math_node(node.body)

    if isinstance(node, ast.Constant):
        # In Python, bool is a subclass of int, so explicitly exclude booleans
        if isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return node.value
        raise ValueError("Only numeric values are allowed.")

    if isinstance(node, ast.BinOp):
        op_type = type(node.op)
        if op_type not in _BINARY_OPS:
            raise ValueError(f"Unsupported operator: {op_type.__name__}")

        left = _eval_math_node(node.left)
        right = _eval_math_node(node.right)

        # Guard against huge power calculations freezing the CPU
        if op_type is ast.Pow and (abs(right) > 100 or abs(left) > 10**9):
            raise ValueError("Power calculation exceeds safe limits.")

        return _BINARY_OPS[op_type](left, right)

    if isinstance(node, ast.UnaryOp):
        op_type = type(node.op)
        if op_type not in _UNARY_OPS:
            raise ValueError(f"Unsupported unary operator: {op_type.__name__}")
        return _UNARY_OPS[op_type](_eval_math_node(node.operand))

    raise ValueError(f"Disallowed expression element: {type(node).__name__}")


@tool("safe_calculator")
def safe_calculator(expression: str) -> str:
    """Evaluate a basic arithmetic expression safely (supports +, -, *, /, //, %, **, and parentheses)."""
    cleaned = expression.strip()
    if not cleaned:
        return "Error: Expression cannot be empty."
    if len(cleaned) > 200:
        return "Error: Expression is too long (max 200 characters)."

    try:
        parsed_tree = ast.parse(cleaned, mode="eval")
        result = _eval_math_node(parsed_tree)

        if isinstance(result, float):
            formatted = str(int(result)) if result.is_integer() else str(round(result, 6))
        else:
            formatted = str(result)

        return f"{cleaned} = {formatted}"
    except ZeroDivisionError:
        return "Error: Division by zero is not allowed."
    except (ValueError, SyntaxError, TypeError, OverflowError) as exc:
        return f"Error: Could not evaluate expression safely ({exc})."


@tool("get_current_datetime")
def get_current_datetime() -> str:
    """Return the user's current local date, weekday, and time."""
    now = datetime.now()
    return now.strftime("Current local date and time: %Y-%m-%d %H:%M:%S (%A)")


@tool("days_until_deadline")
def days_until_deadline(target_date: str) -> str:
    """Calculate how many days remain until (or have passed since) a deadline date in YYYY-MM-DD format."""
    cleaned = target_date.strip()
    try:
        deadline = date.fromisoformat(cleaned)
    except ValueError:
        return "Error: Invalid date format. Please use YYYY-MM-DD (for example, 2027-01-15)."

    today = date.today()
    delta_days = (deadline - today).days
    weekday_name = deadline.strftime("%A")

    if delta_days > 0:
        return f"{delta_days} day(s) remaining until {deadline.isoformat()} ({weekday_name})."
    if delta_days == 0:
        return f"Deadline {deadline.isoformat()} ({weekday_name}) is today."
    return f"Deadline {deadline.isoformat()} ({weekday_name}) passed {abs(delta_days)} day(s) ago."


# Exported list so our LangChain agent can load all basic tools together
BASIC_TOOLS = [safe_calculator, get_current_datetime, days_until_deadline]


if __name__ == "__main__":
    print("=== SolveMate AI: Basic Tools Verification ===")
    print("1. Valid math       :", safe_calculator.invoke({"expression": "(45 * 4) / 3"}))
    print("2. Blocked unsafe   :", safe_calculator.invoke({"expression": "__import__('os').system('dir')"}))
    print("3. Division by zero :", safe_calculator.invoke({"expression": "10 / 0"}))
    print("4. Current datetime :", get_current_datetime.invoke({}))
    print("5. Deadline test    :", days_until_deadline.invoke({"target_date": "2027-01-10"}))
    print("6. Bad date test    :", days_until_deadline.invoke({"target_date": "10-01-2027"}))
    print("==============================================")