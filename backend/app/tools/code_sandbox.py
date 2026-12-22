"""
Safe Python Code & Data Sandbox Tool for SolveMate AI (Level 4).
Validates AST against an allowlist and runs code in an isolated subprocess with a strict timeout.
"""

import ast
import subprocess
import sys
from typing import Any

from langchain_core.tools import tool

ALLOWED_IMPORTS = {
    "math",
    "statistics",
    "datetime",
    "json",
    "re",
    "random",
    "collections",
    "itertools",
    "fractions",
    "decimal",
    "csv",
    "io",
}

BLOCKED_CALLS = {
    "__import__",
    "eval",
    "exec",
    "compile",
    "open",
    "input",
    "breakpoint",
    "getattr",
    "setattr",
    "delattr",
    "globals",
    "locals",
    "vars",
}

MAX_CODE_LENGTH = 4000
MAX_OUTPUT_CHARS = 3000
EXECUTION_TIMEOUT_SECONDS = 5


def _validate_code_ast(code: str) -> str | None:
    """Return an error string if the code contains disallowed imports, calls, or dunder access."""
    if not code.strip():
        return "Code cannot be empty."
    if len(code) > MAX_CODE_LENGTH:
        return f"Code exceeds maximum length of {MAX_CODE_LENGTH} characters."

    try:
        tree = ast.parse(code, mode="exec")
    except SyntaxError as exc:
        return f"SyntaxError on line {exc.lineno}: {exc.msg}"

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root_mod = alias.name.split(".")[0]
                if root_mod not in ALLOWED_IMPORTS:
                    return f"Blocked import: '{alias.name}'. Allowed modules: {sorted(ALLOWED_IMPORTS)}"

        elif isinstance(node, ast.ImportFrom):
            root_mod = (node.module or "").split(".")[0]
            if root_mod not in ALLOWED_IMPORTS:
                return f"Blocked import from: '{node.module}'. Allowed modules: {sorted(ALLOWED_IMPORTS)}"

        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in BLOCKED_CALLS:
                return f"Blocked function call: '{node.func.id}'"
            if isinstance(node.func, ast.Attribute) and node.func.attr in BLOCKED_CALLS:
                return f"Blocked method call: '{node.func.attr}'"

        elif isinstance(node, ast.Attribute):
            if node.attr.startswith("__") and node.attr.endswith("__"):
                return f"Blocked dunder attribute access: '{node.attr}'"

        elif isinstance(node, ast.Name):
            if node.id.startswith("__") and node.id.endswith("__"):
                return f"Blocked dunder name: '{node.id}'"

    return None


def execute_python_sandbox(code: str) -> dict[str, Any]:
    """Safely validate and execute short Python scripts in an isolated subprocess."""
    cleaned_code = code.strip()
    validation_error = _validate_code_ast(cleaned_code)
    if validation_error:
        return {
            "success": False,
            "stdout": "",
            "stderr": "",
            "error": validation_error,
        }

    try:
        proc = subprocess.run(
            [sys.executable, "-I", "-c", cleaned_code],
            capture_output=True,
            text=True,
            timeout=EXECUTION_TIMEOUT_SECONDS,
        )
        stdout = (proc.stdout or "")[:MAX_OUTPUT_CHARS]
        stderr = (proc.stderr or "")[:MAX_OUTPUT_CHARS]
        if proc.returncode != 0:
            return {
                "success": False,
                "stdout": stdout,
                "stderr": stderr,
                "error": f"Exited with status {proc.returncode}",
            }
        return {
            "success": True,
            "stdout": stdout,
            "stderr": stderr,
            "error": None,
        }
    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "stdout": "",
            "stderr": "",
            "error": f"Execution timed out after {EXECUTION_TIMEOUT_SECONDS} seconds.",
        }
    except Exception as exc:
        return {
            "success": False,
            "stdout": "",
            "stderr": "",
            "error": f"Sandbox error: {exc}",
        }


@tool("run_python_sandbox")
def run_python_sandbox(code: str) -> str:
    """Execute safe Python code for math, statistics, data processing, or algorithm verification. Use print() to output results."""
    result = execute_python_sandbox(code)
    if not result["success"]:
        err_detail = result["stderr"] or result["error"] or "Execution failed."
        return f"Sandbox Error: {err_detail}"

    output = result["stdout"].strip()
    return output if output else "(Code ran successfully with no printed output.)"


SANDBOX_TOOLS = [run_python_sandbox]


if __name__ == "__main__":
    print("=== SolveMate AI: Python Sandbox Test ===")
    safe_code = "import statistics\nnums = [12, 18, 25, 31, 44]\nprint('Mean:', statistics.mean(nums), 'Median:', statistics.median(nums))"
    print("1. Safe Run   :", execute_python_sandbox(safe_code))
    blocked_code = "import os\nprint(os.listdir('.'))"
    print("2. Blocked Run:", execute_python_sandbox(blocked_code))
    print("=========================================")
    