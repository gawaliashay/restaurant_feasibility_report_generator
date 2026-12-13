# src/tools/google_local.py

"""
Google Local tool: nearby businesses with type, rating, review count,
price and services, via SerpAPI.
"""

from typing import Any

from src.tools.serpapi import SerpApiError, serpapi_request


def google_local(query: str, location: str) -> dict[str, Any]:
    """Search local businesses near a location."""
    if not query or not query.strip():
        return {"tool": "google_local", "status": "failed", "data": [], "error": "Query cannot be empty"}
    if not location or not location.strip():
        return {"tool": "google_local", "status": "failed", "data": [], "error": "Location cannot be empty"}

    params = {
        "engine": "google_local",
        "q": query.strip(),
        "location": location.strip(),
        "hl": "en",
        "gl": "in",
    }
    try:
        data = serpapi_request(params)
    except SerpApiError as e:
        return {"tool": "google_local", "status": "failed", "data": [], "error": str(e)}

    return {"tool": "google_local", "status": "success", "data": data.get("local_results", []), "error": None}
