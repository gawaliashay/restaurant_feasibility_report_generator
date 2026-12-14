# src/rag/retriever.py

"""
Retriever.

Responsibilities:
- Execute semantic search.
- Return RetrievedChunk objects.

No business logic.
"""

from src.configuration.config_loader import config_loader
from src.logging_exception.logger import logger
from src.rag.model_schema import RetrievedChunk
from src.rag.vector_store import get_vector_store


class Retriever:
    """Find the compliance chunks most similar to a query."""

    def __init__(self):
        retrieval_config = config_loader.get("rag_retrieval", {})
        self.top_k = retrieval_config.get("top_k", 4)
        self.score_threshold = retrieval_config.get("score_threshold", 0.3)
        self.vector_store = get_vector_store()

    def retrieve(self, query: str) -> list[RetrievedChunk]:
        """Top matching chunks whose similarity score is at least the threshold."""
        results = self.vector_store.search(query=query, top_k=self.top_k, score_threshold=self.score_threshold)
        logger.info("RAG retrieval completed", query=query[:50], chunks=len(results))
        return [
            RetrievedChunk(text=r.get("text", ""), score=r.get("score", 0.0), metadata=r.get("metadata", {}))
            for r in results
        ]


_retriever = None


def get_retriever() -> Retriever:
    """Get or create the singleton retriever instance."""
    global _retriever
    if _retriever is None:
        _retriever = Retriever()
    return _retriever