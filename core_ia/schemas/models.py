from pydantic import BaseModel, Field
from typing import Dict, List, Optional
from datetime import datetime


class ServiceStatus(BaseModel):
    """Status of a single service"""
    name: str
    status: str
    port: int
    response_time: Optional[float] = None
    last_check: Optional[datetime] = None


class HealthResponse(BaseModel):
    """Health check response"""
    status: str = Field(..., description="Overall health status: healthy, degraded, or unhealthy")
    services: Dict[str, str] = Field(..., description="Individual service statuses")
    timestamp: datetime = Field(..., description="Timestamp of health check")


class DocumentUploadRequest(BaseModel):
    """Request to upload and ingest a document"""
    file_path: str = Field(..., description="Path to the document file")
    auto_classify: bool = Field(default=True, description="Auto-classify document")
    user_id: Optional[str] = Field(default=None, description="User ID for the request")


class DocumentResponse(BaseModel):
    """Response for document operations"""
    document_id: str
    status: str = Field(..., description="Status: ingested, available, deleted, etc")
    chunks_count: int = Field(default=0, description="Number of chunks created")
    classification: Optional[str] = Field(default=None, description="Document classification")
    message: str


class DocumentListResponse(BaseModel):
    """Response for document list"""
    documents: List[Dict] = Field(..., description="List of documents")
    total: int = Field(..., description="Total number of documents")
    skip: int = Field(..., description="Number of documents skipped")
    limit: int = Field(..., description="Limit applied")


class ChatRequest(BaseModel):
    """Request for chat query"""
    session_id: str = Field(..., description="Chat session ID")
    query: str = Field(..., description="User query")
    top_k: int = Field(default=3, description="Number of relevant chunks to retrieve")
    threshold: float = Field(default=0.5, description="Similarity threshold")
    auto_web_search: bool = Field(default=True, description="Enable automatic web search when local documents are insufficient")


class ChatResponse(BaseModel):
    """Response for chat query"""
    response: str = Field(..., description="Generated response")
    session_id: str = Field(..., description="Chat session ID")
    sources: List[Dict] = Field(default=[], description="Source documents used")
