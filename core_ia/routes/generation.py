from fastapi import APIRouter, HTTPException, Response
import requests
from config import ServicesConfig
from typing import Dict, Any
import sys
from pathlib import Path

# Add parent to path for utils import
root_dir = Path(__file__).parent.parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

from core_ia.utils.response_helper import APIResponse

router = APIRouter()

GENERATION_URL = f"http://{ServicesConfig.GENERATION['host']}:{ServicesConfig.GENERATION['port']}/api/v1/generation"

@router.post("/study-guide")
async def create_study_guide(request: Dict[str, Any]):
    try:
        response = requests.post(f"{GENERATION_URL}/study-guide", json=request)
        return Response(content=response.content, status_code=response.status_code, media_type=response.headers.get("content-type"))
    except requests.exceptions.RequestException as e:
        return APIResponse.service_unavailable("Generación", str(e))

@router.post("/lesson-plan")
async def create_lesson_plan(request: Dict[str, Any]):
    try:
        response = requests.post(f"{GENERATION_URL}/lesson-plan", json=request)
        return Response(content=response.content, status_code=response.status_code, media_type=response.headers.get("content-type"))
    except requests.exceptions.RequestException as e:
        return APIResponse.service_unavailable("Generación", str(e))

@router.get("/{job_id}/status")
async def get_job_status(job_id: str):
    try:
        response = requests.get(f"{GENERATION_URL}/{job_id}/status")
        return Response(content=response.content, status_code=response.status_code, media_type=response.headers.get("content-type"))
    except requests.exceptions.RequestException as e:
        return APIResponse.service_unavailable("Generación", str(e))

@router.get("/{job_id}/download")
async def download_result(job_id: str, format: str = "pdf"):
    try:
        # Stream the file response
        response = requests.get(f"{GENERATION_URL}/{job_id}/download", params={"format": format}, stream=True)
        return Response(
            content=response.content,
            status_code=response.status_code,
            media_type=response.headers.get("content-type"),
            headers={"Content-Disposition": response.headers.get("Content-Disposition", f"attachment; filename=result.{format}")}
        )
    except requests.exceptions.RequestException as e:
        return APIResponse.service_unavailable("Generación", str(e))
