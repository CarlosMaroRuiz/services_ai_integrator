from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from enum import Enum
from datetime import datetime
import uuid

class GenerationType(str, Enum):
    STUDY_GUIDE = "study_guide"
    LESSON_PLAN = "lesson_plan"

class GenerationStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"

class GenerationRequest(BaseModel):
    topic: str = Field(..., description="Topic to generate material for")
    level: str = Field(..., description="Education level (e.g., primaria, secundaria)")
    duration_hours: Optional[int] = Field(None, description="Duration in hours (for lesson plans)")
    additional_instructions: Optional[str] = Field(None, description="Any specific instructions")

class GenerationResponse(BaseModel):
    job_id: str
    status: GenerationStatus
    message: str

class GenerationStatusResponse(BaseModel):
    job_id: str
    status: GenerationStatus
    result_url: Optional[str] = None
    error: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None
