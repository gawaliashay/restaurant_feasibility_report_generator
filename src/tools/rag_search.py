# src/tools/rag_search.py

"""
RAG retrieve client for the tool registry.

Calls the retriever directly (no chat LLM).
"""

from typing import Any

from src.logging_exception.logger import logger
from src.rag.retriever import get_retriever


def rag_search(query: str) -> dict[str, Any]:
    if not query or not query.strip():
        return {"tool": "rag", "status": "failed", "data": [], "error": "Query cannot be empty"}

    try:
        chunks = get_retriever().retrieve(query.strip())
        results = [
            {
                "text": chunk.text,
                "score": chunk.score,
                "metadata": {
                    "document_name": chunk.metadata.get("document_name"),
                    "chunk_index": chunk.metadata.get("chunk_index"),
                }
                if chunk.metadata
                else {},
            }
            for chunk in chunks
        ]
        return {"tool": "rag", "status": "success", "data": results, "error": None}
    except Exception as e:
        logger.exception("RAG retrieval failed", error=str(e))
        return {"tool": "rag", "status": "failed", "data": [], "error": str(e)}
