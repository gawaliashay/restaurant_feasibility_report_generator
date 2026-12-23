"""Full run: research → report → compile → export. Saves evidence JSON for report-only reruns."""

import json
import os
from datetime import datetime

from src.configuration.config_loader import config_loader
from src.graph_states.workflow_states import WorkflowState
from src.logging_exception.logger import logger
from src.workflow.research.research_workflow import ResearchWorkflow
from src.workflow.report.report_workflow import ReportWorkflow
from src.workflow.report.report_compiler import ReportCompiler
from src.workflow.report.report_exporter import export_report


def build_state() -> WorkflowState:
    business = config_loader.get("business_case.default", {})
    location = business.get("location", {})
    return {
        "restaurant_concept": business.get("restaurant_concept"),
        "investment": business.get("investment"),
        "target_demographic": business.get("target_demographic"),
        "special_note": business.get("special_note"),
        "local_area": location.get("local_area"),
        "city": location.get("city"),
        "state": location.get("state"),
        "country": location.get("country"),
        "research_results": {},
        "section_reports": {},
    }


def save_research_results(state: WorkflowState) -> str:
    """Save research evidence together with the business inputs it was collected for."""
    results = state.get("research_results", {})
    inputs = {key: value for key, value in state.items()
              if key not in ("research_results", "section_reports")}
    evidence_dir = (config_loader.get("paths.processed_evidence") or "processed_evidence").rstrip("/\\")
    os.makedirs(evidence_dir, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(evidence_dir, f"research_results_{stamp}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(
            {"timestamp": datetime.now().isoformat(), "inputs": inputs,
             "total_sections": len(results), "results": results},
            f,
            indent=2,
            default=str,
        )
    return path


def run_pipeline(state: WorkflowState) -> dict[str, str]:
    """Research → save evidence → report → compile → export. Returns the report file paths."""
    state = ResearchWorkflow().run(state)
    research_file = save_research_results(state)
    logger.info("Research saved", file=research_file)
    state = ReportWorkflow().run(state)
    return export_report(ReportCompiler().compile(dict(state)), dict(state), research_file)


def main() -> None:
    files = run_pipeline(build_state())
    print("Wrote", files["md"])
    print("Wrote", files["json"])


if __name__ == "__main__":
    main()
