import json
from pathlib import Path
from unittest.mock import patch

from src.workflow.report.report_exporter import export_report


def test_report_json_saves_sections_and_research_file(tmp_path):
    """The report JSON keeps each section (with its prompt) and the research file it came from."""
    state = {"section_reports": {"market_report": {"status": "success", "prompt": "P"}}}
    with patch("src.workflow.report.report_exporter.config_loader") as mock_config:
        mock_config.get.return_value = str(tmp_path)
        files = export_report("# Report", state, research_file="processed_evidence/research_results_1.json")

    saved = json.loads(Path(files["json"]).read_text(encoding="utf-8"))
    assert saved["research_file"] == "processed_evidence/research_results_1.json"
    assert saved["sections"]["market_report"]["prompt"] == "P"
