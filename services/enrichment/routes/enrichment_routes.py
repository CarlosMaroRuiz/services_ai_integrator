"""
Enrichment Service API Routes.
"""
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from typing import Optional
from services.enrichment.core.manager.job_manager import JobManager

router = APIRouter()
job_manager = JobManager()

class SearchRequest(BaseModel):
    query: str
    user_id: Optional[str] = "anonymous"
    use_cache_only: Optional[bool] = False

class SearchResponse(BaseModel):
    job_id: str
    status: str
    message: str

@router.post("/search-external", response_model=SearchResponse)
async def search_external(request: SearchRequest):
    """
    Trigger external web search for educational resources.
    Rate limited to 5 searches per user per day with 5-minute cooldown.
    """
    job_id, error_msg = await job_manager.create_job(request.query, request.user_id, request.use_cache_only)
    
    if error_msg:
        raise HTTPException(status_code=429, detail=error_msg)
    
    return SearchResponse(
        job_id=job_id,
        status="pending",
        message="External search started"
    )

@router.post("/search")
async def search(request: SearchRequest):
    """
    Simple search endpoint for ChatService integration.
    Triggers web search and returns documents_added count.
    """
    job_id, error_msg = await job_manager.create_job(request.query, request.user_id, request.use_cache_only)
    
    if error_msg:
        # Return success=False but don't raise exception
        return {
            "success": False,
            "documents_added": 0,
            "error": error_msg
        }
    
    # Wait for job completion (simple polling for now)
    import asyncio
    max_retries = 30
    for _ in range(max_retries):
        job = job_manager.get_job(job_id)
        if job["status"] in ["completed", "failed"]:
            break
        await asyncio.sleep(1)
    
    # Extract PDF URLs from results
    pdf_urls = []
    documents_added = 0
    
    if job["status"] == "completed":
        for result in job["results"]:
            if result.get("url", "").lower().endswith(".pdf"):
                pdf_urls.append(result["url"])
            if result.get("ingested"):
                documents_added += 1
                
    return {
        "success": job["status"] == "completed",
        "documents_added": documents_added,
        "pdf_urls": pdf_urls,
        "job_id": job_id,
        "error": job.get("error")
    }

@router.get("/status/{job_id}")
async def get_job_status(job_id: str):
    """Get the status of an enrichment job."""
    job = job_manager.get_job(job_id)
    
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    return job

@router.get("/stats")
async def get_stats(user_id: str = Query(default="anonymous")):
    """Get rate limit statistics for a user."""
    return job_manager.get_stats(user_id)

@router.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "healthy", "service": "enrichment"}
