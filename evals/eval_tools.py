# evals/eval_tools.py

"""
Check the research tools from a saved research file. No AI, no API calls.

For every search in configs.yaml: how many evidence items it kept, or why it failed.
"Kept" means after cleanup and the size limit, so 0 can also mean the budget left no room.

Usage:
    python -m evals.eval_tools                    # newest research file
    python -m evals.eval_tools RESEARCH.json
"""

import glob
import json
import os
import sys
from collections import Counter

from src.configuration.config_loader import config_loader
from src.pipeline_runners.pipeline import build_state


def newest_research() -> str:
    folder = config_loader.get("paths.processed_evidence") or "processed_evidence"
    return max(glob.glob(os.path.join(folder, "research_results_*.json")))


def main(path: str) -> None:
    with open(path, encoding="utf-8") as f:
        saved = json.load(f)
    inputs = saved.get("inputs") or build_state()  # older files did not save their inputs
    counts = {"searches": 0, "failed": 0, "empty": 0}

    print("TOOL CHECK (no AI used - read from the saved research file)")
    print(f"Research file: {path}\n")
    for name, section in config_loader.get("research.sections", {}).items():
        result = saved["results"].get(name, {})
        kept = Counter((item["tool"], item["query"]) for item in result.get("evidence", []))
        failed = {(error["tool"], error["query"]): error["error"] for error in result.get("errors", [])}
        print(name)
        for tool in section.get("tools", []):
            for template in section.get("queries", {}).get(tool, []):
                query = template.format(**inputs)
                counts["searches"] += 1
                if (tool, query) in failed:
                    counts["failed"] += 1
                    print(f"  FAILED  {tool:14} {query[:50]:50}  {failed[(tool, query)][:60]}")
                elif kept[(tool, query)] == 0:
                    counts["empty"] += 1
                    print(f"  EMPTY   {tool:14} {query[:50]:50}  0 items kept")
                else:
                    print(f"  OK      {tool:14} {query[:50]:50}  {kept[(tool, query)]} items kept")
        print()

    print(f"Searches: {counts['searches']}   failed: {counts['failed']}   nothing kept: {counts['empty']}")
    print("Speed per tool: see the tool runs in LangSmith.")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else newest_research())
