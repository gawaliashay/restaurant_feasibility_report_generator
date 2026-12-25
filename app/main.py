# app/main.py

"""HTTP API: start a feasibility report, check its status, download it.

Runs the same pipeline as the command line (run_pipeline). Jobs are kept in memory, so run
one process (--workers 1); a restart forgets jobs, but report files stay on disk.

uv run uvicorn app.main:app --reload                       # development
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000     # production (one worker, jobs are in memory)
"""
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from src.logging_exception.logger import logger
from src.pipeline_runners.pipeline import run_pipeline

app = FastAPI(title="Restaurant Feasibility Report API", version="1.0.0")

jobs: dict[str, dict] = {}
start_lock = threading.Lock()  # two requests at the same moment can't both start a run
MEDIA_TYPES = {"md": "text/markdown", "json": "application/json"}
HOME_PAGE = Path(__file__).parent / "static" / "index.html"
app.mount("/static", StaticFiles(directory=HOME_PAGE.parent), name="static")  # page files, e.g. the background pattern


class ReportRequest(BaseModel):
    restaurant_concept: str = Field(min_length=1, max_length=200)
    investment: str = Field(min_length=1, max_length=50)
    target_demographic: str = Field(min_length=1, max_length=200)
    special_note: str = Field(default="", max_length=500)
    local_area: str = Field(min_length=1, max_length=100)
    city: Literal["Pune"] = "Pune"  # the app covers Pune only
    state: Literal["Maharashtra"] = "Maharashtra"  # the law documents cover Maharashtra only
    country: Literal["India"] = "India"


class JobStatus(BaseModel):
    report_id: str
    status: Literal["running", "completed", "failed"]
    created_at: str
    error: str | None = None


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    """The demo page: a form that calls the endpoints below from the browser."""
    return FileResponse(HOME_PAGE)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/reports", response_model=JobStatus, status_code=202)
def start_report(request: ReportRequest, background_tasks: BackgroundTasks) -> JobStatus:
    """Start a report. A run takes minutes and calls paid APIs, so only one runs at a time."""
    with start_lock:
        if any(job["status"] == "running" for job in jobs.values()):
            raise HTTPException(status_code=409, detail="A report is already running; try again when it finishes.")
        report_id = str(uuid.uuid4())
        jobs[report_id] = {"status": "running", "created_at": datetime.now(timezone.utc).isoformat(),
                           "error": None, "files": {}}
    background_tasks.add_task(run_job, report_id, request)
    return status_of(report_id)


@app.get("/reports/{report_id}", response_model=JobStatus)
def report_status(report_id: str) -> JobStatus:
    return status_of(report_id)


@app.get("/reports/{report_id}/download")
def download_report(report_id: str, file_format: Literal["md", "json"] = "md") -> FileResponse:
    job = get_job(report_id)
    if job["status"] != "completed":
        raise HTTPException(status_code=409, detail=f"Report is {job['status']}, not completed.")
    path = Path(job["files"][file_format])
    if not path.exists():
        raise HTTPException(status_code=404, detail="Report file no longer exists.")
    return FileResponse(path, filename=f"report_{report_id}.{file_format}", media_type=MEDIA_TYPES[file_format])


def get_job(report_id: str) -> dict:
    if report_id not in jobs:
        raise HTTPException(status_code=404, detail="Report not found.")
    return jobs[report_id]


def status_of(report_id: str) -> JobStatus:
    job = get_job(report_id)
    return JobStatus(report_id=report_id, status=job["status"], created_at=job["created_at"], error=job["error"])


def run_job(report_id: str, request: ReportRequest) -> None:
    """Background task: run the pipeline and record the outcome (only the file paths are kept)."""
    try:
        state = {**request.model_dump(), "research_results": {}, "section_reports": {}}
        jobs[report_id]["files"] = run_pipeline(state)
        jobs[report_id]["status"] = "completed"
    except Exception:
        logger.exception("Report run failed", report_id=report_id)  # full traceback in the server log
        jobs[report_id]["status"] = "failed"
        jobs[report_id]["error"] = "Report run failed; see the server log."  # no internals or keys to the client
