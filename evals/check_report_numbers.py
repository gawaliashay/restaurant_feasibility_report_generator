# evals/check_report_numbers.py

"""
Check that the numbers in a generated report come from the research evidence.

Two checks, no LLM and no API calls:
1. Competitor table: each cell (type, rating, reviews, price, services) must
   match the google_local evidence for that place, and the place needs 20+ reviews.
2. Grounded numbers: every number in the five evidence-based report sections
   must appear in that section's own research evidence (the only evidence the
   LLM saw when writing it).

Usage:
    python -m evals.check_report_numbers                          # latest report + latest research results
    python -m evals.check_report_numbers REPORT.md RESEARCH.json
"""

import glob
import json
import os
import re
import sys
from typing import Any

from src.configuration.config_loader import config_loader

# Report heading -> research section it is written from (configs.yaml report_sections)
EVIDENCE_SECTIONS = {
    "Market Analysis": "market_analysis",
    "Competitive Analysis": "competitive_analysis",
    "Location Analysis": "location_analysis",
    "Customer Demographics": "customer_demographics",
    "Compliance Requirements": "compliance_requirements",
}
MIN_REVIEWS = 20
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def normalize_number(token: str) -> str | None:
    """'1,000' -> '1000', '4.50' -> '4.5'. Single-digit counts return None (skipped)."""
    value = float(token.strip(",").replace(",", ""))
    if value.is_integer():
        return None if value < 10 else str(int(value))
    return str(value)


def numbers_in(text: str) -> set[str]:
    """All normalized numbers in a piece of text."""
    found = (normalize_number(token) for token in NUMBER.findall(text))
    return {number for number in found if number}


def get_section(report: str, heading: str) -> str:
    """Text under '## heading', up to the next '## ' heading."""
    match = re.search(rf"^## {re.escape(heading)}\s*$(.*?)(?=^## |\Z)", report, re.M | re.S)
    return match.group(1) if match else ""


def read_table(section: str) -> list[dict[str, str]]:
    """Rows of the first markdown table in a section, as {header: cell}."""
    lines = [line.strip() for line in section.splitlines() if line.strip().startswith("|")]
    if len(lines) < 3:
        return []
    headers = _cells(lines[0])
    return [dict(zip(headers, _cells(line))) for line in lines[2:]]


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip("|").split("|")]


def find_place(name: str, places: list[dict[str, Any]]) -> dict[str, Any] | None:
    """google_local item whose title matches the table name ('Windmill' ~ 'Windmill Pune')."""
    key = _name_key(name)
    for place in places:
        other = _name_key(place.get("title", ""))
        if key and other and (key in other or other in key):
            return place
    return None


def _name_key(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def _same_number(shown: str, actual: Any) -> bool:
    try:
        return float(shown.replace(",", "")) == float(actual)
    except (TypeError, ValueError):
        return False


def _same_price(shown: str, actual: Any) -> bool:
    def clean(price: Any) -> str:
        return re.sub(r"[\s₹,]", "", str(price)).replace("-", "–")
    return clean(shown) == clean(actual)


def _same_text(shown: str, actual: Any) -> bool:
    """Same comma-separated words, ignoring case and order ('Takeout, dine-in' == 'dine-in, takeout')."""
    def words(text: Any) -> set[str]:
        return {part.strip().lower() for part in str(text).split(",") if part.strip()}
    return words(shown) == words(actual)


# Table column -> google_local evidence field, and how to compare them
TABLE_COLUMNS = [
    ("Type", "type", _same_text),
    ("Rating", "rating", _same_number),
    ("Google reviews", "reviews", _same_number),
    ("Price", "price", _same_price),
    ("Services", "service_options", _same_text),
]


def check_competitor_table(section: str, places: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare each competitor table cell with the google_local evidence."""
    counts = {"correct": 0, "wrong": 0, "left_blank": 0, "rule_breaks": 0}
    notes: list[str] = []

    for row in read_table(section):
        name = row.get("Name", "")
        place = find_place(name, places)
        if place is None:
            counts["wrong"] += 1
            notes.append(f"{name}: not found in google_local evidence")
            continue

        extra = place.get("extra", {})
        for column, field, same in TABLE_COLUMNS:
            if column not in row:
                continue  # this report's table has no such column
            shown, actual = row[column], extra.get(field)
            if not shown:
                if actual:
                    counts["left_blank"] += 1
                    notes.append(f"{name}: {column} left blank, evidence has {actual}")
            elif actual is None or not same(shown, actual):
                counts["wrong"] += 1
                notes.append(f"{name}: {column} shown as {shown}, evidence has {actual}")
            else:
                counts["correct"] += 1

        if (extra.get("reviews") or 0) < MIN_REVIEWS:
            counts["rule_breaks"] += 1
            notes.append(f"{name}: only {extra.get('reviews')} reviews, table needs {MIN_REVIEWS}+")

    return {**counts, "notes": notes}


def check_grounding(report: str, evidence: dict[str, list[dict[str, Any]]]) -> dict[str, list[str]]:
    """Per section: report numbers missing from that section's own evidence."""
    missing = {}
    for heading, research_section in EVIDENCE_SECTIONS.items():
        allowed = numbers_in(" ".join(evidence_text(item) for item in evidence.get(research_section, [])))
        missing[heading] = sorted(numbers_in(get_section(report, heading)) - allowed, key=float)
    return missing


def load_evidence(path: str) -> dict[str, list[dict[str, Any]]]:
    """Research section name -> its evidence items."""
    with open(path, encoding="utf-8") as f:
        results = json.load(f).get("results", {})
    return {name: section.get("evidence", []) for name, section in results.items()}


def evidence_text(item: dict[str, Any]) -> str:
    extra_values = " ".join(str(value) for value in (item.get("extra") or {}).values())
    return f"{item.get('title', '')} {item.get('content', '')} {extra_values}"


def _latest(folder_key: str, default: str, pattern: str) -> str:
    folder = (config_loader.get(f"paths.{folder_key}") or default).rstrip("/\\")
    files = glob.glob(os.path.join(folder, pattern))
    if not files:
        raise SystemExit(f"No files match {pattern} in {folder}")
    return max(files, key=os.path.getctime)


def main(args: list[str]) -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # ₹ on the Windows console
    report_path = args[0] if args else _latest("reports", "reports", "report_*.md")
    evidence_path = args[1] if len(args) > 1 else _latest(
        "processed_evidence", "processed_evidence", "research_results_*.json"
    )

    with open(report_path, encoding="utf-8") as f:
        report = f.read()
    evidence = load_evidence(evidence_path)
    places = [item for item in evidence.get("competitive_analysis", []) if item.get("tool") == "google_local"]

    table = check_competitor_table(get_section(report, "Competitive Analysis"), places)
    grounding = check_grounding(report, evidence)

    print(f"Report:   {report_path}")
    print(f"Evidence: {evidence_path}\n")
    print("1. Competitor table vs google_local evidence")
    print(f"   Correct: {table['correct']}/{table['correct'] + table['wrong']}   "
          f"Wrong: {table['wrong']}   Left blank: {table['left_blank']}   "
          f"Rule breaks: {table['rule_breaks']}")
    for note in table["notes"]:
        print(f"   - {note}")

    print("\n2. Numbers not found in the section's own evidence")
    for heading, missing in grounding.items():
        print(f"   {heading}: {', '.join(missing) if missing else 'none'}")
    print(f"   Total: {sum(len(missing) for missing in grounding.values())}")


if __name__ == "__main__":
    main(sys.argv[1:])
