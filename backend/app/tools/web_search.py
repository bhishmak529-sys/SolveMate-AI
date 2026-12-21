"""
Free Web Search Tool for SolveMate AI (Level 2).
"""

import logging

from ddgs import DDGS
from langchain_core.tools import tool

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("solvemate.tools.web_search")


@tool("web_search")
def web_search(query: str, max_results: int = 5) -> str:
    """Search the web for up-to-date information and return titles, URLs, and snippets."""
    cleaned_query = query.strip()
    if not cleaned_query:
        return "Error: Search query cannot be empty."

    safe_max = max(1, min(max_results, 5))

    try:
        results = DDGS().text(cleaned_query, max_results=safe_max)
        if not results:
            return f"No web results found for: {cleaned_query}"

        formatted_lines: list[str] = []
        for idx, item in enumerate(results, start=1):
            title = item.get("title", "No title").strip()
            href = item.get("href", "").strip()
            body = item.get("body", "").strip()
            formatted_lines.append(f"{idx}. {title}\n   URL: {href}\n   Snippet: {body}")

        return "\n\n".join(formatted_lines)
    except Exception as exc:
        logger.error("Web search failed: %s", exc)
        return f"Error: Web search failed ({exc})."


WEB_TOOLS = [web_search]


if __name__ == "__main__":
    print("=== SolveMate AI: Web Search Tool Test ===")
    print(web_search.invoke({"query": "FastAPI latest version Python", "max_results": 3}))
    print("==========================================")