# src/workflow/report/competitor_table.py

"""
Competitor table built in code from google_local evidence.

The LLM used to copy ratings and review counts into this table and sometimes
got them wrong. Here every cell is copied straight from the evidence, so the
facts are always the real ones; the LLM only writes the commentary around it.
"""

import re
from typing import Any

MIN_REVIEWS = 20  # fewer reviews: too new or too small to count as an established competitor
MAX_ROWS = 10
REQUIRED_FIELDS = ["type", "rating", "reviews", "price"]  # services are often blank for street stalls: "not listed"
BUDGET_MAX, MID_MAX = 600, 1200  # price groups, by the top of each place's price range (₹)


def build_competitor_table(evidence: list[dict[str, Any]]) -> str:
    """Markdown table of established competitors with complete listings, or "" if there are none."""
    places = _established_places(evidence)
    complete = [place for place in places if _is_complete(place)]
    incomplete = [place for place in places if not _is_complete(place)]
    if not complete:
        return ""

    rows = complete[:MAX_ROWS]
    lines = [
        f"Established competitors ({MIN_REVIEWS}+ Google reviews, complete listings): "
        f"{len(rows)}, most reviewed first. Prices: {_price_range(rows)}.",
        "| Name | Type | Rating | Google reviews | Price | Services |",
        "|---|---|---|---|---|---|",
    ]
    for place in rows:
        extra = place["extra"]
        name = f"[{place['title']}]({place['url']})" if place.get("url") else place["title"]  # click: Google Maps
        cells = [
            name, extra["type"], extra["rating"],
            f"{extra['reviews']:,}", extra["price"], extra.get("service_options") or "not listed",
        ]
        lines.append("| " + " | ".join(_cell(value) for value in cells) + " |")

    lines += ["", f"Price groups (top of each price range): {_price_groups(rows)}"]

    highlights = [f"- {_cell(place['title'])}: {_cell(place['extra']['review_highlight'])}"
                  for place in rows if place["extra"].get("review_highlight")]
    if highlights:
        lines += ["", "Reviews Google highlights:", *highlights]  # only places that have one: no empty cells

    if incomplete:
        busy = ", ".join(
            f"{_cell(place['title'])} ({place['extra']['reviews']:,} reviews)" for place in incomplete[:3]
        )
        lines += ["", f"Also busy nearby, with incomplete Google listings: {busy}."]

    return "\n".join(lines)


def _established_places(evidence: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """google_local places with 20+ reviews, one per name, most reviewed first."""
    places = [
        item for item in evidence
        if item.get("tool") == "google_local" and _reviews(item) >= MIN_REVIEWS
    ]
    places.sort(key=_reviews, reverse=True)

    unique, seen = [], set()
    for place in places:
        name = place.get("title", "").strip().lower()
        if name and name not in seen:
            seen.add(name)
            unique.append(place)
    return unique


def _reviews(item: dict[str, Any]) -> int:
    reviews = (item.get("extra") or {}).get("reviews")
    return reviews if isinstance(reviews, int) else 0


def _is_complete(place: dict[str, Any]) -> bool:
    """Every field is filled and the price has numbers ('₹₹' has none, so it cannot be grouped)."""
    return all(place["extra"].get(field) for field in REQUIRED_FIELDS) and bool(_prices(place))


def _prices(place: dict[str, Any]) -> list[int]:
    """Numbers in a Google price, e.g. '₹400–1,400' -> [400, 1400]."""
    return [int(number.replace(",", "")) for number in re.findall(r"\d[\d,]*", str(place["extra"]["price"]))]


def _price_range(places: list[dict[str, Any]]) -> str:
    """Lowest to highest price in the table, e.g. '₹200 to ₹1,600'. Google writes 'under ₹200' as '₹1–200'."""
    prices = [price for place in places for price in _prices(place) if price > 1]
    return f"₹{min(prices):,} to ₹{max(prices):,}"


def _price_groups(places: list[dict[str, Any]]) -> str:
    """Each place in Budget / Mid / Premium by the top of its price range."""
    budget, mid, premium = [], [], []
    for place in places:
        top = max(_prices(place))
        if top <= BUDGET_MAX:
            budget.append(_cell(place["title"]))
        elif top <= MID_MAX:
            mid.append(_cell(place["title"]))
        else:
            premium.append(_cell(place["title"]))
    groups = [(f"Budget (up to ₹{BUDGET_MAX:,})", budget), (f"Mid (up to ₹{MID_MAX:,})", mid),
              (f"Premium (above ₹{MID_MAX:,})", premium)]
    return " ".join(f"{label}: {', '.join(names)}." for label, names in groups if names)


def _cell(value: Any) -> str:
    """Table-safe text: a '|' inside a name would split the markdown cell."""
    return str(value).replace("|", "/").strip()
