import json
from unittest.mock import patch

from src.pipeline_runners import pipeline, report_pipeline_runner
from src.pipeline_runners.pipeline import save_research_results


def test_research_file_saves_business_inputs(tmp_path):
    """The research file keeps the inputs it was collected for, so a later report matches it."""
    state = {"local_area": "kothrud", "city": "Pune",
             "research_results": {"market_analysis": {"evidence": []}}, "section_reports": {}}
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


def test_run_pipeline_saves_research_and_passes_it_to_the_export():
    """The research file is saved and recorded in the report export (CLI and API share this)."""
    with patch.object(pipeline, "ResearchWorkflow") as research, patch.object(pipeline, "ReportWorkflow") as report, \
         patch.object(pipeline, "ReportCompiler"), \
         patch.object(pipeline, "save_research_results", return_value="processed_evidence/r.json") as save, \
         patch.object(pipeline, "export_report", return_value={"md": "r.md", "json": "r.json"}) as export:
        research.return_value.run.side_effect = lambda state: state
        report.return_value.run.side_effect = lambda state: state
        files = pipeline.run_pipeline({"local_area": "kothrud"})

    assert save.call_args.args[0]["local_area"] == "kothrud"       # saved with the request's inputs
    assert export.call_args.args[2] == "processed_evidence/r.json"  # report JSON records the file
    assert files == {"md": "r.md", "json": "r.json"}
