"""Modelos Pydantic para el servicio de Ingesta."""

from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime
from enum import Enum


class IngestionStatus(str, Enum):
    """Estados posibles de una ingesta."""
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    PENDING = "pending"


class DocumentChunkResponse(BaseModel):
    """Respuesta de un chunk de documento."""
    chunk_index: int
    content: str = Field(..., min_length=1)
    tokens: int
    embedding: Optional[List[float]] = None

    class Config:
        json_schema_extra = {
            "example": {
                "chunk_index": 0,
                "content": "Este es un chunk del documento...",
                "tokens": 127,
                "embedding": [0.123, -0.456, ...]
            }
        }


class IngestionRequest(BaseModel):
    """Request para ingesta de documento."""
    file_id: str = Field(..., min_length=1)
    user_id: str = Field(..., min_length=1)
    job_id: str = Field(..., min_length=1)
    file_path: str = Field(..., min_length=1)
    file_type: str = Field(..., pattern="^(pdf|docx|txt)$")
    chunk_size: int = Field(default=512, ge=100, le=2000)
    chunk_overlap: int = Field(default=100, ge=0, le=500)

    class Config:
        json_schema_extra = {
            "example": {
                "file_id": "file_abc123",
                "user_id": "user_xyz789",
                "job_id": "job_def456",
                "file_path": "/tmp/documento.pdf",
                "file_type": "pdf",
                "chunk_size": 512,
                "chunk_overlap": 100
            }
        }


class IngestionResponse(BaseModel):
    """Response después de ingesta exitosa."""
    job_id: str
    status: IngestionStatus
    document_id: Optional[str] = None
    chunks_created: int
    tokens_total: int
    embedding_dimension: int
    processing_time_ms: float
    error: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        json_schema_extra = {
            "example": {
                "job_id": "job_def456",
                "status": "completed",
                "document_id": "doc_ghi789",
                "chunks_created": 45,
                "tokens_total": 23450,
                "embedding_dimension": 384,
                "processing_time_ms": 3456.78,
                "error": None,
                "created_at": "2024-01-15T10:30:00Z"
            }
        }


class DocumentMetadata(BaseModel):
    """Metadatos del documento."""
    title: Optional[str] = None
    author: Optional[str] = None
    source: str = "ingestion"
    language: str = Field(default="spanish")
    created_at: datetime = Field(default_factory=datetime.now)

    class Config:
        json_schema_extra = {
            "example": {
                "title": "Guía de Multiplicación",
                "author": "Juan Pérez",
                "source": "ingestion",
                "language": "spanish",
                "created_at": "2024-01-15T10:30:00Z"
            }
        }


class JobStatusRequest(BaseModel):
    """Request para obtener estado de un job."""
    job_id: str = Field(..., min_length=1)

    class Config:
        json_schema_extra = {
            "example": {
                "job_id": "job_def456"
            }
        }


class JobStatusResponse(BaseModel):
    """Response del estado de un job."""
    job_id: str
    status: IngestionStatus
    progress_percent: int = Field(ge=0, le=100)
    message: str
    document_id: Optional[str] = None

    class Config:
        json_schema_extra = {
            "example": {
                "job_id": "job_def456",
                "status": "processing",
                "progress_percent": 75,
                "message": "Generando embeddings...",
                "document_id": None
            }
        }
