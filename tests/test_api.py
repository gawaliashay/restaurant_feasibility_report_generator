import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent.parent))  # app/ is not an installed package (same as other tests)

from app import main


def test_api_job_saves_research_and_records_it_in_the_report():
    """An API run saves its research file and passes it to the report export, like the CLI."""
    request = main.ResearchRequest(restaurant_concept="cafe", investment="1", target_demographic="students",
                                   local_area="kothrud", city="Pune", state="Maharashtra", pincode="411038")
    main.research_jobs["job-1"] = {}
    with patch.object(main, "ResearchWorkflow") as research, patch.object(main, "ReportWorkflow") as report, \
         patch.object(main, "ReportCompiler"), \
         patch.object(main, "save_research_results", return_value="processed_evidence/r.json") as save, \
         patch.object(main, "export_report", return_value={"md": "", "json": ""}) as export:
        research.return_value.run.side_effect = lambda state: state
        report.return_value.run.side_effect = lambda state: state
        main.execute_research("job-1", request)

    assert save.call_args.args[0]["local_area"] == "kothrud"       # saved with the request's inputs
    assert export.call_args.args[2] == "processed_evidence/r.json"  # report JSON records the file
    assert main.research_jobs["job-1"]["status"] == "completed"
