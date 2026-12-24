# src/tools/rag_search.py

"""RAG search tool: the compliance chunks most similar to a query (no chat LLM)."""

from typing import Any

from src.configuration.config_loader import config_loader
from src.rag.vector_store import get_vector_store


def rag_search(query: str) -> list[dict[str, Any]]:
    """Top matching chunks whose similarity score is at least the threshold."""
    settings = config_loader.get("rag_retrieval", {})
    results = get_vector_store().search(
        query, top_k=settings.get("top_k", 4), score_threshold=settings.get("score_threshold", 0.3)
    )
    return [
        {
            "text": r["text"],
            "score": r["score"],
            "metadata": {"document_name": r["metadata"].get("document_name"), "chunk_index": r["metadata"].get("chunk_index")},
        }
        for r in results
    ]
