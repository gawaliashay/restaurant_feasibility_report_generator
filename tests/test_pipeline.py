import json
from unittest.mock import patch

from src.pipeline_runners.pipeline import save_research_results


def test_research_file_saves_business_inputs(tmp_path):
    """The research file keeps the inputs it was collected for, so a later report matches it."""
    state = {"local_area": "kothrud", "city": "Pune",
             "research_results": {"market_analysis": {"evidence": []}}, "section_reports": {}, "errors": []}
    with patch("src.pipeline_runners.pipeline.config_loader") as mock_config:
        mock_config.get.return_value = str(tmp_path)
        path = save_research_results(state)

    saved = json.loads(open(path, encoding="utf-8").read())
    assert saved["inputs"] == {"local_area": "kothrud", "city": "Pune"}
    assert saved["results"] == {"market_analysis": {"evidence": []}}
