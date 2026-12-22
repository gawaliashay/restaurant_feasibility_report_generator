# src/tools/google_local.py

"""
Google Local tool: nearby businesses with type, rating, review count,
price, services and Google Maps link, via SerpAPI.
"""

from typing import Any

from src.tools.serpapi import serpapi_request


def google_local(query: str, location: str) -> list[dict[str, Any]]:
    """Search local businesses near a location."""
    data = serpapi_request({
        "engine": "google_local",
        "q": query,
        "location": location,
        "hl": "en",
        "gl": "in",
    })
    places = data.get("local_results", [])
    for place in places:
        if place.get("place_id"):  # Google's own ID for the place
            place["url"] = f"https://www.google.com/maps?cid={place['place_id']}"
    return places
