from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime


class QueryRequest(BaseModel):
    """Request model for chat queries"""
    session_id: str = Field(..., description="Session ID")
    query: str = Field(..., description="User query")
    top_k: int = Field(5, ge=1, le=20, description="Number of documents to retrieve")
    threshold: float = Field(0.5, ge=0.0, le=1.0, description="Similarity threshold")
    allow_general_conversation: bool = Field(True, description="Allow general conversation without documents")
    auto_web_search: bool = Field(False, description="DEPRECATED: Use enable_web_search instead")
    enable_web_search: bool = Field(False, description="User explicitly enabled web search (requires user confirmation)")


class Message(BaseModel):
    """Message model"""
    id: Optional[str] = None
    session_id: str
    role: str  # "user" or "assistant"
    content: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class SessionRequest(BaseModel):
    """Request to start a new chat session"""
    user_id: str = Field(..., description="User ID")
    document_ids: Optional[List[str]] = Field(None, description="Document IDs to use as context")


class SessionResponse(BaseModel):
    """Response with session information"""
    session_id: str
    user_id: str
    created_at: datetime
    status: str = "active"


class QueryResponse(BaseModel):
    """Response model for chat queries"""
    session_id: str
    query: str
    response: str
    sources: List[dict] = Field(default_factory=list)
    confidence: float = Field(..., ge=0.0, le=1.0)
    tokens_used: int = 0
    web_search_available: bool = Field(False, description="Whether web search is available for this query")
    web_search_needed: bool = Field(False, description="Whether web search is recommended (no local docs found)")
    web_search_message: Optional[str] = Field(None, description="Message prompting user to enable web search")


class ContextDocument(BaseModel):
    """Document used for context"""
    doc_id: str
    similarity: float
    content: str
    metadata: Optional[dict] = None


class HistoryRequest(BaseModel):
    """Request to get session history"""
    session_id: str
    limit: int = Field(50, ge=1, le=500)
    offset: int = Field(0, ge=0)


class HealthResponse(BaseModel):
    """Health check response"""
    status: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    services: dict = Field(default_factory=dict)
