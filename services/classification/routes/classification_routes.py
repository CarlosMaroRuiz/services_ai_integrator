"""Rutas REST para el servicio de Clasificación."""

import logging
from fastapi import APIRouter, HTTPException, Depends
from datetime import datetime

from ..core.classification_service import ClassificationService, ClassificationServiceError
from ..models.schemas import (
    ClassificationRequest,
    ClassificationResponse,
    BatchClassificationRequest,
    BatchClassificationResponse,
    ClassificationStatsResponse
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/classification", tags=["classification"])

_classification_service: ClassificationService = None


def get_classification_service() -> ClassificationService:
    """Obtener instancia del servicio."""
    global _classification_service
    if _classification_service is None:
        _classification_service = ClassificationService(n_clusters=10)
    return _classification_service


@router.post("/classify", response_model=ClassificationResponse)
async def classify_document(
    request: ClassificationRequest,
    service: ClassificationService = Depends(get_classification_service)
) -> ClassificationResponse:
    """Clasificar un documento."""
    try:
        logger.info(f"Clasificando: {request.document_id}")

        result = service.classify_document(
            document_id=request.document_id,
            embedding=request.embedding,
            text_sample=request.text_sample,
            keywords=request.keywords
        )

        response = ClassificationResponse(
            document_id=result["document_id"],
            primary_category=result["primary_category"],
            primary_confidence=result["primary_confidence"],
            secondary_categories=[
                {"name": cat["name"], "confidence": cat["confidence"]}
                for cat in result["secondary_categories"]
            ],
            keywords=result["keywords"],
            topics=result["topics"],
            clustering={
                "cluster_id": result["clustering"]["cluster_id"],
                "cluster_size": result["clustering"]["cluster_size"],
                "distance_to_centroid": result["clustering"]["distance_to_centroid"],
                "cluster_coherence": result["clustering"]["cluster_coherence"]
            },
            silhouette_score=result.get("silhouette_score"),
            timestamp=datetime.now()
        )

        logger.info(f"Clasificación completada: {request.document_id}")
        return response

    except ClassificationServiceError as e:
        logger.error(f"Error: {str(e)}")
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        logger.error(f"Error: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Error interno")


@router.post("/batch", response_model=BatchClassificationResponse)
async def batch_classify(
    request: BatchClassificationRequest,
    service: ClassificationService = Depends(get_classification_service)
) -> BatchClassificationResponse:
    """Clasificar múltiples documentos."""
    try:
        logger.info(f"Batch de {len(request.documents)} documentos")

        docs = [
            {
                "id": doc.document_id,
                "embedding": doc.embedding,
                "text": doc.text_sample,
                "keywords": doc.keywords
            }
            for doc in request.documents
        ]

        result = service.batch_classify(docs)

        return BatchClassificationResponse(
            total_documents=result["total_documents"],
            classified=result["classified"],
            errors=result["errors"],
            results=[
                ClassificationResponse(
                    document_id=r["document_id"],
                    primary_category=r["primary_category"],
                    primary_confidence=r["primary_confidence"],
                    secondary_categories=r["secondary_categories"],
                    keywords=r["keywords"],
                    topics=r["topics"],
                    clustering=r["clustering"],
                    silhouette_score=r.get("silhouette_score"),
                    timestamp=datetime.fromisoformat(r["timestamp"])
                )
                for r in result["results"]
            ],
            metrics=result["metrics"],
            timestamp=datetime.now()
        )

    except Exception as e:
        logger.error(f"Error en batch: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Error interno")


@router.get("/stats", response_model=ClassificationStatsResponse)
async def get_statistics(
    service: ClassificationService = Depends(get_classification_service)
) -> ClassificationStatsResponse:
    """Obtener estadísticas."""
    stats = service.get_statistics()
    return ClassificationStatsResponse(
        cached_classifications=stats["cached_classifications"],
        n_clusters=stats["n_clusters"],
        kmeans_initialized=stats["kmeans_initialized"],
        timestamp=datetime.now()
    )


@router.get("/health")
async def health_check() -> dict:
    """Health check."""
    return {
        "status": "healthy",
        "service": "classification",
        "timestamp": datetime.now().isoformat()
    }
