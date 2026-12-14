# app\main.py

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from pydantic import BaseModel
import uuid
import os
from datetime import datetime

from src.pipeline_runners.pipeline import save_research_results
from src.workflow.research.research_workflow import ResearchWorkflow
from src.workflow.report.report_workflow import ReportWorkflow
from src.workflow.report.report_compiler import ReportCompiler
from src.workflow.report.report_exporter import export_report

app = FastAPI(
    title="Restaurant Market Research API",
    description="AI-powered market research for restaurant investments",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# In-memory storage for research jobs (use Redis in production)
research_jobs = {}

# Pydantic models
class ResearchRequest(BaseModel):
    restaurant_concept: str
    investment: str
    target_demographic: str
    special_note: str = ""
    society: str = ""
    local_area: str
    city: str
    state: str
    pincode: str
    country: str = "India"

class ResearchResponse(BaseModel):
    report_id: str
    status: str
    message: str
    created_at: str
    estimated_completion: str

class ResearchStatus(BaseModel):
    report_id: str
    status: str
    progress: str
    current_stage: str
    created_at: str
    updated_at: str

# Health check
@app.get("/")
async def root():
    return {
        "message": "Restaurant Market Research API", 
        "version": "1.0.0",
        "status": "operational"
    }

@app.get("/health")
async def health_check():
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}

# Research endpoints
@app.post("/research/start", response_model=ResearchResponse)
async def start_research(request: ResearchRequest, background_tasks: BackgroundTasks):
    """Start a new restaurant market research analysis"""
    
    report_id = str(uuid.uuid4())
    
    research_jobs[report_id] = {
        "status": "queued",
        "progress": "0%",
        "current_stage": "Initializing",
        "request": request.model_dump(),
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat(),
        "result": None,
        "error": None
    }
    
    # Start research in background
    background_tasks.add_task(execute_research, report_id, request)
    
    return ResearchResponse(
        report_id=report_id,
        status="queued",
        message="Research analysis started successfully",
        created_at=research_jobs[report_id]["created_at"],
        estimated_completion="5-10 minutes"
    )

@app.get("/research/status/{report_id}", response_model=ResearchStatus)
async def get_research_status(report_id: str):
    """Check status of research analysis"""
    
    if report_id not in research_jobs:
        raise HTTPException(status_code=404, detail="Research job not found")
    
    job = research_jobs[report_id]
    
    return ResearchStatus(
        report_id=report_id,
        status=job["status"],
        progress=job["progress"],
        current_stage=job["current_stage"],
        created_at=job["created_at"],
        updated_at=job["updated_at"]
    )

@app.get("/reports/{report_id}/download")
async def download_report(report_id: str, format: str = "md"):
    """Download generated research report"""
    
    if report_id not in research_jobs:
        raise HTTPException(status_code=404, detail="Research job not found")
    
    job = research_jobs[report_id]
    
    if job["status"] != "completed":
        raise HTTPException(status_code=400, detail="Research not completed yet")
    
    if not job["result"] or "export_paths" not in job["result"]:
        raise HTTPException(status_code=404, detail="Report files not found")
    
    export_paths = job["result"].get("export_paths", {})
    
    if format not in export_paths:
        raise HTTPException(status_code=400, detail=f"Format {format} not available")
    
    file_path = export_paths[format]
    
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Report file not found")
    
    return FileResponse(
        path=file_path,
        filename=f"restaurant_research_report_{report_id}.{format}",
        media_type="application/octet-stream"
    )

# Background task function
def set_stage(report_id: str, progress: str, stage: str) -> None:
    """Record how far a background job has got."""
    research_jobs[report_id].update({
        "progress": progress,
        "current_stage": stage,
        "updated_at": datetime.now().isoformat(),
    })


def execute_research(report_id: str, request: ResearchRequest):
    """Run research + report in the background (same steps as the CLI pipeline)."""
    try:
        research_jobs[report_id]["status"] = "in_progress"
        set_stage(report_id, "10%", "Building research state")
        state = request.model_dump()  # request fields have the same names as the state's business inputs
        state["research_results"] = {}
        state["section_reports"] = {}
        state["errors"] = []

        set_stage(report_id, "30%", "Conducting market research")
        state = ResearchWorkflow().run(state)
        research_file = save_research_results(state)  # same evidence file as command-line runs

        set_stage(report_id, "70%", "Generating report sections")
        state = ReportWorkflow().run(state)
        final_report = ReportCompiler().compile(dict(state))

        set_stage(report_id, "90%", "Exporting report")
        state["export_paths"] = export_report(final_report, dict(state), research_file)

        research_jobs[report_id]["status"] = "completed"
        research_jobs[report_id]["result"] = dict(state)
        set_stage(report_id, "100%", "Report generation completed")

    except Exception as e:
        research_jobs[report_id]["status"] = "failed"
        research_jobs[report_id]["error"] = str(e)
        set_stage(report_id, "0%", "Error occurred")
