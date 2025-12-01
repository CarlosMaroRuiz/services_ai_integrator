from fastapi import APIRouter, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from services.generation.schemas import GenerationRequest, GenerationResponse, GenerationStatusResponse, GenerationStatus, GenerationType
from services.generation.core.generator import ContentGenerator
from services.generation.core.document_builder import DocumentBuilder
import uuid
import datetime
import os
from typing import Dict

router = APIRouter()

# In-memory storage for jobs (replace with DB in production)
jobs: Dict[str, dict] = {}

generator = ContentGenerator()
builder = DocumentBuilder()

async def process_generation_job(job_id: str, request: GenerationRequest, type: GenerationType):
    try:
        jobs[job_id]["status"] = GenerationStatus.PROCESSING
        
        # 1. Generate content
        content = await generator.generate_content(request, type)
        
        # 2. Build document
        filename = f"{type.value}_{job_id}"
        # Generate both DOCX and PDF
        docx_path = builder.create_docx(content, filename)
        pdf_path = builder.create_pdf(content, filename)
        
        jobs[job_id]["status"] = GenerationStatus.COMPLETED
        jobs[job_id]["completed_at"] = datetime.datetime.now()
        jobs[job_id]["result_url"] = f"/api/v1/generation/{job_id}/download"
        jobs[job_id]["files"] = {"docx": docx_path, "pdf": pdf_path}
        
    except Exception as e:
        jobs[job_id]["status"] = GenerationStatus.FAILED
        jobs[job_id]["error"] = str(e)
        print(f"Job {job_id} failed: {e}")

@router.post("/study-guide", response_model=GenerationResponse)
async def create_study_guide(request: GenerationRequest, background_tasks: BackgroundTasks):
    job_id = str(uuid.uuid4())
    jobs[job_id] = {
        "id": job_id,
        "status": GenerationStatus.PENDING,
        "created_at": datetime.datetime.now(),
        "type": GenerationType.STUDY_GUIDE
    }
    
    background_tasks.add_task(process_generation_job, job_id, request, GenerationType.STUDY_GUIDE)
    
    return GenerationResponse(
        job_id=job_id,
        status=GenerationStatus.PENDING,
        message="Study guide generation started"
    )

@router.post("/lesson-plan", response_model=GenerationResponse)
async def create_lesson_plan(request: GenerationRequest, background_tasks: BackgroundTasks):
    job_id = str(uuid.uuid4())
    jobs[job_id] = {
        "id": job_id,
        "status": GenerationStatus.PENDING,
        "created_at": datetime.datetime.now(),
        "type": GenerationType.LESSON_PLAN
    }
    
    background_tasks.add_task(process_generation_job, job_id, request, GenerationType.LESSON_PLAN)
    
    return GenerationResponse(
        job_id=job_id,
        status=GenerationStatus.PENDING,
        message="Lesson plan generation started"
    )

@router.get("/{job_id}/status", response_model=GenerationStatusResponse)
async def get_job_status(job_id: str):
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = jobs[job_id]
    return GenerationStatusResponse(
        job_id=job_id,
        status=job["status"],
        result_url=job.get("result_url"),
        error=job.get("error"),
        created_at=job["created_at"],
        completed_at=job.get("completed_at")
    )

@router.get("/{job_id}/download")
async def download_result(job_id: str, format: str = "pdf"):
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = jobs[job_id]
    if job["status"] != GenerationStatus.COMPLETED:
        raise HTTPException(status_code=400, detail="Job not completed yet")
    
    files = job.get("files", {})
    file_path = files.get(format.lower())
    
    if not file_path or not os.path.exists(file_path):
         # Fallback to whatever is available if specific format missing
         file_path = files.get("pdf") or files.get("docx")
         
    if not file_path or not os.path.exists(file_path):
        raise HTTPException(status_code=500, detail="Generated file not found")
        
    return FileResponse(
        file_path,
        filename=os.path.basename(file_path),
        media_type="application/octet-stream"
    )
