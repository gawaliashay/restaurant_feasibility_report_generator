from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app import main

client = TestClient(main.app)  # runs background tasks before returning, so a job finishes inside the request
REQUEST = {"restaurant_concept": "cafe", "investment": "1", "target_demographic": "students",
           "local_area": "kothrud", "city": "Pune", "state": "Maharashtra"}


def setup_function():
    main.jobs.clear()


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_home_page_is_served():
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert '<form id="report-form">' in response.text


def test_empty_field_is_rejected_before_any_paid_call():
    with patch.object(main, "run_pipeline") as pipeline:
        response = client.post("/reports", json={**REQUEST, "city": ""})
    assert response.status_code == 422
    pipeline.assert_not_called()


@pytest.mark.parametrize("field, value", [("city", "Mumbai"), ("state", "Karnataka"), ("country", "Nepal")])
def test_location_outside_pune_is_rejected_before_any_paid_call(field, value):
    with patch.object(main, "run_pipeline") as pipeline:
        response = client.post("/reports", json={**REQUEST, field: value})
    assert response.status_code == 422
    pipeline.assert_not_called()


def test_report_run_completes_and_can_be_downloaded(tmp_path):
    report = tmp_path / "report.md"
    report.write_text("# Report", encoding="utf-8")
    with patch.object(main, "run_pipeline", return_value={"md": str(report), "json": str(report)}) as pipeline:
        response = client.post("/reports", json=REQUEST)

    assert response.status_code == 202
    assert pipeline.call_args.args[0]["local_area"] == "kothrud"  # request fields become the pipeline state
    report_id = response.json()["report_id"]
    assert client.get(f"/reports/{report_id}").json()["status"] == "completed"
    assert client.get(f"/reports/{report_id}/download").text == "# Report"


def test_failed_run_reports_a_safe_error():
    with patch.object(main, "run_pipeline", side_effect=RuntimeError("bad key sk-secret")):
        report_id = client.post("/reports", json=REQUEST).json()["report_id"]

    body = client.get(f"/reports/{report_id}").json()
    assert body["status"] == "failed"
    assert "sk-secret" not in body["error"]  # details go to the server log, not the client


def test_second_run_is_refused_while_one_is_running():
    main.jobs["busy"] = {"status": "running", "created_at": "", "error": None, "files": {}}
    with patch.object(main, "run_pipeline") as pipeline:
        response = client.post("/reports", json=REQUEST)
    assert response.status_code == 409
    pipeline.assert_not_called()


def test_unknown_report_is_404():
    assert client.get("/reports/nope").status_code == 404
