"""Esquemas Pydantic para validación - Servicio de Clasificación."""

from pydantic import BaseModel, Field
from typing import List, Optional, Dict
from datetime import datetime


class KeywordScore(BaseModel):
    """Keyword extraído con score de relevancia."""
    keyword: str
    score: float = Field(..., ge=0.0, le=1.0)


class Topic(BaseModel):
    """Tópico identificado."""
    id: int
    name: str
    probability: float = Field(..., ge=0.0, le=1.0)


class Category(BaseModel):
    """Categoría con score de confianza."""
    name: str
    confidence: float = Field(..., ge=0.0, le=1.0)


class ClusteringInfo(BaseModel):
    """Información de clustering KMeans."""
    cluster_id: int
    cluster_size: int
    distance_to_centroid: float
    cluster_coherence: float = Field(..., ge=0.0, le=1.0)


class ClassificationRequest(BaseModel):
    """Request para clasificar un documento."""
    document_id: str
    embedding: List[float] = Field(..., description="Embedding de 384 dimensiones")
    text_sample: str = Field(..., description="Muestra de texto del documento")
    keywords: Optional[List[str]] = None


class ClassificationResponse(BaseModel):
    """Response de clasificación."""
    document_id: str
    primary_category: str
    primary_confidence: float = Field(..., ge=0.0, le=1.0)
    secondary_categories: List[Category]
    keywords: List[KeywordScore]
    topics: List[Topic]
    clustering: ClusteringInfo
    silhouette_score: Optional[float]
    timestamp: datetime


class BatchClassificationRequest(BaseModel):
    """Request para clasificar múltiples documentos."""
    documents: List[ClassificationRequest]


class BatchClassificationResponse(BaseModel):
    """Response de clasificación en batch."""
    total_documents: int
    classified: int
    errors: int
    results: List[ClassificationResponse]
    metrics: Dict
    timestamp: datetime


class ClassificationStatsResponse(BaseModel):
    """Estadísticas del servicio."""
    cached_classifications: int
    n_clusters: int
    kmeans_initialized: bool
    timestamp: datetime
