# src/tools/rag_search.py

"""
RAG retrieve client for the tool registry.

Calls the retriever directly (no chat LLM).
"""

from typing import Any

from src.rag.retriever import get_retriever


def rag_search(query: str) -> list[dict[str, Any]]:
    """Find the compliance chunks most similar to the query."""
    return [
        {
            "text": chunk.text,
            "score": chunk.score,
            "metadata": {
                "document_name": chunk.metadata.get("document_name"),
                "chunk_index": chunk.metadata.get("chunk_index"),
            },
        }
        for chunk in get_retriever().retrieve(query)
    ]
