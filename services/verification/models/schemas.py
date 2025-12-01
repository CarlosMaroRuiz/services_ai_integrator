"""Esquemas Pydantic para validación de datos - Servicio de Verificación."""

from pydantic import BaseModel, Field
from typing import List, Optional, Dict
from datetime import datetime
from enum import Enum


class MatchType(str, Enum):
    """Tipos de coincidencia en verificación."""
    EXACT_HASH = "exact_hash"
    SEMANTIC_SIMILARITY = "semantic_similarity"
    METADATA_MATCH = "metadata_match"
    NO_MATCH = "no_match"


class VerificationAction(str, Enum):
    """Acciones recomendadas después de verificación."""
    ACCEPT = "accept"
    REJECT = "reject"
    MANUAL_REVIEW = "manual_review"


class DocumentMetadata(BaseModel):
    """Metadatos del documento."""
    title: Optional[str] = None
    author: Optional[str] = None
    date: Optional[str] = None
    subject: Optional[str] = None
    file_type: Optional[str] = None
    file_size: Optional[int] = None


class SimilarDocument(BaseModel):
    """Información de documento similar encontrado."""
    document_id: str
    similarity: float = Field(..., ge=0.0, le=1.0)
    match_type: Optional[MatchType] = None
    found_in: str = Field(default="cache")


class VerificationRequest(BaseModel):
    """Request para verificar un documento."""
    document_hash: str = Field(..., description="Hash SHA-256 del documento")
    document_embedding: List[float] = Field(
        ...,
        description="Embedding vectorial del documento (384 dimensiones)"
    )
    metadata: Optional[DocumentMetadata] = None
    document_id: Optional[str] = None


class VerificationResponse(BaseModel):
    """Response de verificación de documento."""
    document_hash: str
    is_duplicate: bool
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confianza en resultado")
    duplicate_of: Optional[str] = None
    match_type: Optional[MatchType] = None
    reason: str
    similar_documents: List[SimilarDocument] = []
    action: VerificationAction
    timestamp: datetime


class BatchVerificationRequest(BaseModel):
    """Request para verificar múltiples documentos."""
    documents: List[VerificationRequest]


class BatchVerificationResponse(BaseModel):
    """Response de verificación en batch."""
    results: List[VerificationResponse]
    total_documents: int
    duplicates_found: int
    timestamp: datetime


class VerificationStatsResponse(BaseModel):
    """Estadísticas del servicio de verificación."""
    cached_documents: int
    hash_similarity_threshold: float
    metadata_similarity_threshold: float
    timestamp: datetime
