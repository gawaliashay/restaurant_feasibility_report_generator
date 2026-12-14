"""Report + compile from saved research JSON (no Google Local / Tavily)."""

import argparse
import glob
import json
import os
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from src.configuration.config_loader import config_loader
from src.pipeline_runners.pipeline import build_state
from src.workflow.report.report_compiler import ReportCompiler
from src.workflow.report.report_exporter import export_report
from src.workflow.report.report_workflow import ReportWorkflow


def main(research_file: str | None = None) -> None:
    """Write a report from a saved research file (default: the newest one)."""
    path = research_file
    if not path:
        evidence_dir = (config_loader.get("paths.processed_evidence") or "processed_evidence").rstrip("/\\")
        files = glob.glob(os.path.join(evidence_dir, "research_results_*.json"))
        if not files:
            print("No saved research. Run: python -m src.pipeline_runners.research_pipeline_runner")
            raise SystemExit(1)
        path = max(files)  # names carry the timestamp, so the largest name is the newest
    with open(path, encoding="utf-8") as f:
        saved = json.load(f)

    state = build_state()
    state.update(saved.get("inputs", {}))  # inputs of that research run; older files fall back to YAML
    state["research_results"] = saved.get("results", {})
    print("Loaded", path)

    state = ReportWorkflow().run(state)
    files = export_report(ReportCompiler().compile(dict(state)), dict(state), path)
    state["export_paths"] = files
    print("Wrote", files["md"])
    print("Wrote", files["json"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Write a report from saved research results.")
    parser.add_argument("research_file", nargs="?", help="research_results_*.json (default: newest)")
    main(parser.parse_args().research_file)
