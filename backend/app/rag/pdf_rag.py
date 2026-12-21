"""
Local PDF & Document RAG Module for SolveMate AI (Level 2).
Uses pypdf, SQLite storage, and local Ollama embeddings with keyword fallback.
"""

import io
import json
import logging
import math
import os
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from langchain_core.tools import tool
from langchain_ollama import OllamaEmbeddings
from pypdf import PdfReader

from backend.app.core.config import get_settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("solvemate.rag")

DEFAULT_DB_PATH = Path(os.getenv("SQLITE_DB_PATH", "data/solvemate.db"))
EMBED_MODEL = os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _get_connection(db_path: Path | str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_rag_db(db_path: Path | str = DEFAULT_DB_PATH) -> None:
    """Create RAG document and chunk tables in SQLite."""
    with _get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS rag_documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                page_count INTEGER NOT NULL DEFAULT 1,
                chunk_count INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS rag_chunks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                doc_id INTEGER NOT NULL,
                page_number INTEGER NOT NULL DEFAULT 1,
                chunk_index INTEGER NOT NULL,
                content TEXT NOT NULL,
                embedding_json TEXT NOT NULL DEFAULT '[]',
                FOREIGN KEY (doc_id) REFERENCES rag_documents(id) ON DELETE CASCADE
            );
            """
        )


def _chunk_text(text: str, chunk_size: int = 800, overlap: int = 150) -> list[str]:
    cleaned = re.sub(r"\s+", " ", text).strip()
    if not cleaned:
        return []
    chunks: list[str] = []
    start = 0
    while start < len(cleaned):
        end = start + chunk_size
        chunks.append(cleaned[start:end].strip())
        if end >= len(cleaned):
            break
        start = max(0, end - overlap)
    return chunks


def _get_embedder() -> OllamaEmbeddings:
    settings = get_settings()
    return OllamaEmbeddings(
        model=EMBED_MODEL,
        base_url=settings.ollama_base_url,
    )


def _embed_texts(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    try:
        return _get_embedder().embed_documents(texts)
    except Exception as exc:
        logger.warning("Ollama embeddings unavailable (%s); falling back to keyword search.", exc)
        return [[] for _ in texts]


def _embed_query(text: str) -> list[float]:
    try:
        return _get_embedder().embed_query(text)
    except Exception as exc:
        logger.warning("Query embedding unavailable (%s); using keyword fallback.", exc)
        return []


def _cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def _keyword_score(query: str, text: str) -> float:
    q_tokens = set(re.findall(r"[a-z0-9]+", query.lower()))
    if not q_tokens:
        return 0.0
    t_tokens = set(re.findall(r"[a-z0-9]+", text.lower()))
    return len(q_tokens.intersection(t_tokens)) / len(q_tokens)


def ingest_document_bytes(
    filename: str,
    file_bytes: bytes,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    """Extract text from PDF/TXT/MD bytes, chunk, embed, and store in SQLite."""
    init_rag_db(db_path)
    clean_name = Path(filename).name.strip() or "uploaded_document"
    ext = Path(clean_name).suffix.lower()

    pages: list[tuple[int, str]] = []
    if ext == ".pdf":
        reader = PdfReader(io.BytesIO(file_bytes))
        for page_num, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            if text:
                pages.append((page_num, text))
        page_count = len(reader.pages)
    elif ext in (".txt", ".md"):
        text = file_bytes.decode("utf-8", errors="ignore").strip()
        if text:
            pages.append((1, text))
        page_count = 1
    else:
        raise ValueError("Only .pdf, .txt, and .md files are supported.")

    chunk_records: list[tuple[int, int, str]] = []
    idx = 0
    for page_num, page_text in pages:
        for chunk in _chunk_text(page_text):
            chunk_records.append((page_num, idx, chunk))
            idx += 1

    if not chunk_records:
        raise ValueError("No readable text could be extracted from this file.")

    embeddings = _embed_texts([c[2] for c in chunk_records])
    now = _utc_now()

    with _get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO rag_documents (filename, page_count, chunk_count, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (clean_name, page_count, len(chunk_records), now),
        )
        doc_id = int(cursor.lastrowid)

        conn.executemany(
            """
            INSERT INTO rag_chunks (doc_id, page_number, chunk_index, content, embedding_json)
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (doc_id, page_num, c_idx, content, json.dumps(vec))
                for (page_num, c_idx, content), vec in zip(chunk_records, embeddings)
            ],
        )

    return {
        "id": doc_id,
        "filename": clean_name,
        "page_count": page_count,
        "chunk_count": len(chunk_records),
        "created_at": now,
    }


def list_documents(db_path: Path | str = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    init_rag_db(db_path)
    with _get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM rag_documents ORDER BY id DESC"
        ).fetchall()
    return [dict(row) for row in rows]


def delete_document(doc_id: int, db_path: Path | str = DEFAULT_DB_PATH) -> bool:
    init_rag_db(db_path)
    with _get_connection(db_path) as conn:
        cursor = conn.execute("DELETE FROM rag_documents WHERE id = ?", (doc_id,))
    return cursor.rowcount > 0


def query_documents(
    query: str,
    top_k: int = 4,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> list[dict[str, Any]]:
    """Retrieve top matching document chunks using hybrid vector + keyword scoring."""
    init_rag_db(db_path)
    cleaned_query = query.strip()
    if not cleaned_query:
        return []

    query_vec = _embed_query(cleaned_query)

    with _get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT c.id, c.doc_id, d.filename, c.page_number, c.content, c.embedding_json
            FROM rag_chunks c
            JOIN rag_documents d ON d.id = c.doc_id
            """
        ).fetchall()

    scored: list[dict[str, Any]] = []
    for row in rows:
        vec = json.loads(row["embedding_json"])
        kw = _keyword_score(cleaned_query, row["content"])
        if query_vec and vec:
            sim = _cosine_similarity(query_vec, vec)
            score = (0.75 * sim) + (0.25 * kw)
        else:
            score = kw

        if score > 0.05:
            scored.append(
                {
                    "filename": row["filename"],
                    "page_number": row["page_number"],
                    "score": round(score, 4),
                    "content": row["content"],
                }
            )

    scored.sort(key=lambda item: item["score"], reverse=True)
    return scored[: max(1, min(top_k, 8))]


@tool("search_documents")
def search_documents(query: str) -> str:
    """Search uploaded PDF, TXT, or Markdown documents stored in SolveMate AI for relevant excerpts."""
    matches = query_documents(query, top_k=4)
    if not matches:
        return "No relevant excerpts found in uploaded documents."

    lines: list[str] = []
    for idx, m in enumerate(matches, start=1):
        lines.append(
            f"{idx}. [{m['filename']} | Page {m['page_number']} | score={m['score']}]\n"
            f"   {m['content']}"
        )
    return "\n\n".join(lines)


RAG_TOOLS = [search_documents]


if __name__ == "__main__":
    print("=== SolveMate AI: Document RAG Verification ===")
    sample = (
        b"SolveMate AI uses FastAPI for the backend, Streamlit for the frontend, "
        b"SQLite for persistent chat sessions, and local Ollama models for privacy."
    )
    doc = ingest_document_bytes("verify_notes.txt", sample)
    print("1. Ingested :", doc)
    print("2. Search   :\n", search_documents.invoke({"query": "What backend does SolveMate AI use?"}))
    deleted = delete_document(doc["id"])
    print("3. Cleanup  : deleted =", deleted)
    print("===============================================")