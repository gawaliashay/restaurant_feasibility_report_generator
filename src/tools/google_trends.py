# src/tools/google_trends.py

"""
Google Trends tool: search interest over time (0-100 scale) in India
for one or more comma-separated terms, via SerpAPI.
"""

from statistics import mean
from typing import Any

from src.tools.serpapi import serpapi_request


def google_trends(query: str) -> list[dict[str, Any]]:
    """Get search interest over time for comma-separated terms."""
    data = serpapi_request({"engine": "google_trends", "q": query, "geo": "IN"})
    return _summarise_terms(data.get("interest_over_time", {}).get("timeline_data", []))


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
