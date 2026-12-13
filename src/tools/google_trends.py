# src/tools/google_trends.py

"""
Google Trends tool: search interest over time (0-100 scale) in India
for one or more comma-separated terms, via SerpAPI.
"""

from typing import Any

from src.tools.serpapi import SerpApiError, serpapi_request


def google_trends(query: str) -> dict[str, Any]:
    """Get search interest over time for comma-separated terms."""
    if not query or not query.strip():
        return {"tool": "google_trends", "status": "failed", "data": [], "error": "Query cannot be empty"}

    params = {"engine": "google_trends", "q": query.strip(), "geo": "IN"}
    try:
        data = serpapi_request(params)
    except SerpApiError as e:
        return {"tool": "google_trends", "status": "failed", "data": [], "error": str(e)}

    return {"tool": "google_trends", "status": "success", "data": _extract_trend_rows(data), "error": None}


def _extract_trend_rows(data: dict[str, Any]) -> list:
    """Pick the trend rows from whichever SerpAPI response shape came back."""
    if "interest_over_time" in data:
        rows = data["interest_over_time"].get("timeline_data", [])
    elif "timeline_data" in data:
        rows = data["timeline_data"]
    else:
        rows = data.get("related_queries", [])
    return rows if isinstance(rows, list) else []
