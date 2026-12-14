import json
from unittest.mock import patch

from src.pipeline_runners import report_pipeline_runner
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


def test_report_runner_uses_the_given_research_file(tmp_path):
    """A research file passed by the user is used instead of the newest one."""
    research = tmp_path / "research_results_old.json"
    research.write_text(json.dumps({"inputs": {"local_area": "warje"}, "results": {}}), encoding="utf-8")
    with patch.object(report_pipeline_runner, "ReportWorkflow") as workflow, \
         patch.object(report_pipeline_runner, "ReportCompiler"), \
         patch.object(report_pipeline_runner, "export_report", return_value={"md": "", "json": ""}) as export:
        workflow.return_value.run.side_effect = lambda state: state
        report_pipeline_runner.main(str(research))

    assert export.call_args.args[2] == str(research)            # report JSON records this file
    assert workflow.return_value.run.call_args.args[0]["local_area"] == "warje"  # and its inputs
