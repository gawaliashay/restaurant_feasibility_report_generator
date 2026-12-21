# src/tools/google_trends.py

"""
Google Trends tool: search interest over time (0-100 scale) in India
for one or more comma-separated terms, via SerpAPI.
"""

from statistics import mean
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

    weeks = data.get("interest_over_time", {}).get("timeline_data", [])
    return {"tool": "google_trends", "status": "success", "data": _summarise_terms(weeks), "error": None}


def _summarise_terms(weeks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One summary per term, so the LLM sees the whole period and not just a few weeks."""
    if len(weeks) < 2:  # one point is not a trend
        return []

    scores: dict[str, list[int]] = {}
    for week in weeks:
        for value in week["values"]:
            scores.setdefault(value["query"], []).append(value["extracted_value"])

    half = len(weeks) // 2
    return [
        {
            "query": term,
            "source": "google_trends",
            "content": (
                f"Search interest for '{term}' in India, {weeks[0]['date']} to {weeks[-1]['date']}: "
                f"average {mean(values):.0f}, lowest {min(values)}, highest {max(values)}. "
                f"First half averaged {mean(values[:half]):.0f}, second half {mean(values[half:]):.0f}. "
                "This is a 0-100 popularity score, not a count."
            ),
        }
        for term, values in scores.items()
    ]
