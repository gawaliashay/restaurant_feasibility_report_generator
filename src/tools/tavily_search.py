# src/tools/tavily_search.py

"""
Tavily web search client.
"""

from functools import lru_cache
from typing import Any

from langchain_tavily import TavilySearch

from src.configuration.config_loader import config_loader


@lru_cache(maxsize=1)
def _get_client() -> TavilySearch:
    """Create the Tavily client once and reuse it."""
    api_key = config_loader.get("apis.tavily.api_key")
    if not api_key:
        raise ValueError("Tavily API key is not configured")
    return TavilySearch(max_results=config_loader.get("apis.tavily.max_results", 5), tavily_api_key=api_key)


def tavily_search(query: str) -> list[dict[str, Any]]:
    """Search the web."""
    response = _get_client().invoke({"query": query})
    if isinstance(response, str):  # nothing found: the library returns a message instead of results
        return []
    if response.get("error"):  # the library returns errors instead of raising them
        raise RuntimeError(str(response["error"]))
    return response.get("results", [])
