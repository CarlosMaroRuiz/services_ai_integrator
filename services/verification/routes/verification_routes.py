"""Rutas REST para el servicio de Verificación.

Expone los endpoints del servicio de verificación:
- POST /api/v1/verification/check-duplicate: Verificar si es duplicado
- POST /api/v1/verification/batch: Verificar múltiples documentos
- GET /api/v1/verification/stats: Estadísticas del servicio
"""

import logging
from fastapi import APIRouter, HTTPException, Depends
from datetime import datetime

from ..core.verification_service import VerificationService, VerificationServiceError
from ..models.schemas import (
    VerificationRequest,
    VerificationResponse,
    BatchVerificationRequest,
    BatchVerificationResponse,
    VerificationStatsResponse
)

logger = logging.getLogger(__name__)

# Crear router
router = APIRouter(prefix="/api/v1/verification", tags=["verification"])

# Instancia global del servicio
_verification_service: VerificationService = None


def get_verification_service() -> VerificationService:
    """Obtener instancia del servicio de verificación."""
    global _verification_service
    if _verification_service is None:
        _verification_service = VerificationService(
            hash_similarity_threshold=0.95,
            metadata_similarity_threshold=0.85
        )
    return _verification_service


@router.post(
    "/check-duplicate",
    response_model=VerificationResponse,
    summary="Verificar si documento es duplicado",
    description="Verifica si un documento es duplicado basado en hash, embedding y metadatos"
)
async def check_duplicate(
    request: VerificationRequest,
    service: VerificationService = Depends(get_verification_service)
) -> VerificationResponse:
    """Verificar si un documento es duplicado.

    Ejecuta verificación multicapa:
    1. Búsqueda exacta de hash
    2. Similitud de embeddings
    3. Análisis de metadatos

    Args:
        request: VerificationRequest con detalles del documento
        service: VerificationService inyectado

    Returns:
        VerificationResponse con resultado de verificación
    """
    try:
        logger.info(f"Verificación solicitada: hash={request.document_hash[:16]}...")

        result = service.check_duplicate(
            document_hash=request.document_hash,
            document_embedding=request.document_embedding,
            metadata=request.metadata.dict() if request.metadata else None,
            document_id=request.document_id
        )

        # Convertir resultado a response model
        response = VerificationResponse(
            document_hash=result["document_hash"],
            is_duplicate=result["is_duplicate"],
            confidence=result["confidence"],
            duplicate_of=result.get("duplicate_of"),
            match_type=result.get("match_type"),
            reason=result["reason"],
            similar_documents=[
                {
                    "document_id": doc["document_id"],
                    "similarity": doc.get("similarity", 0.0),
                    "match_type": result.get("match_type"),
                    "found_in": doc.get("found_in", "unknown")
                }
                for doc in result.get("similar_documents", [])
            ],
            action=result["action"],
            timestamp=datetime.now()
        )

        status = "DUPLICADO" if result["is_duplicate"] else "ÚNICO"
        logger.info(
            f"Verificación completada: {status} "
            f"(confianza: {result['confidence']:.2%})"
        )

        return response

    except VerificationServiceError as e:
        logger.error(f"Error en verificación: {str(e)}")
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        logger.error(f"Error inesperado: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Error interno del servidor")


@router.post(
    "/batch",
    response_model=BatchVerificationResponse,
    summary="Verificar múltiples documentos",
    description="Verifica múltiples documentos en un solo request"
)
async def batch_verify(
    request: BatchVerificationRequest,
    service: VerificationService = Depends(get_verification_service)
) -> BatchVerificationResponse:
    """Verificar múltiples documentos en batch.

    Args:
        request: BatchVerificationRequest con lista de documentos
        service: VerificationService inyectado

    Returns:
        BatchVerificationResponse con resultados
    """
    try:
        logger.info(f"Verificación en batch solicitada: {len(request.documents)} documentos")

        # Convertir requests a formato interno
        docs_to_verify = []
        for req in request.documents:
            docs_to_verify.append({
                "hash": req.document_hash,
                "embedding": req.document_embedding,
                "metadata": req.metadata.dict() if req.metadata else None,
                "id": req.document_id
            })

        results = service.batch_verify(docs_to_verify)

        # Convertir resultados a response models
        response_results = []
        duplicates_count = 0

        for result in results:
            if result.get("error"):
                logger.warning(f"Error en documento batch: {result.get('error')}")
                continue

            is_duplicate = result.get("is_duplicate", False)
            if is_duplicate:
                duplicates_count += 1

            response_results.append(
                VerificationResponse(
                    document_hash=result["document_hash"],
                    is_duplicate=is_duplicate,
                    confidence=result.get("confidence", 0.0),
                    duplicate_of=result.get("duplicate_of"),
                    match_type=result.get("match_type"),
                    reason=result.get("reason", ""),
                    similar_documents=[
                        {
                            "document_id": doc["document_id"],
                            "similarity": doc.get("similarity", 0.0),
                            "found_in": doc.get("found_in", "unknown")
                        }
                        for doc in result.get("similar_documents", [])
                    ],
                    action=result["action"],
                    timestamp=datetime.now()
                )
            )

        response = BatchVerificationResponse(
            results=response_results,
            total_documents=len(request.documents),
            duplicates_found=duplicates_count,
            timestamp=datetime.now()
        )

        logger.info(
            f"Verificación batch completada: "
            f"Total: {len(request.documents)}, "
            f"Duplicados: {duplicates_count}"
        )

        return response

    except Exception as e:
        logger.error(f"Error en verificación batch: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Error interno del servidor")


@router.get(
    "/stats",
    response_model=VerificationStatsResponse,
    summary="Estadísticas del servicio",
    description="Obtiene estadísticas del servicio de verificación"
)
async def get_statistics(
    service: VerificationService = Depends(get_verification_service)
) -> VerificationStatsResponse:
    """Obtener estadísticas del servicio.

    Returns:
        VerificationStatsResponse con estadísticas
    """
    try:
        stats = service.get_statistics()
        response = VerificationStatsResponse(
            cached_documents=stats["cached_documents"],
            hash_similarity_threshold=stats["hash_similarity_threshold"],
            metadata_similarity_threshold=stats["metadata_similarity_threshold"],
            timestamp=datetime.fromisoformat(stats["timestamp"])
        )
        return response

    except Exception as e:
        logger.error(f"Error obteniendo estadísticas: {str(e)}")
        raise HTTPException(status_code=500, detail="Error interno del servidor")


@router.get(
    "/health",
    summary="Health check",
    description="Verifica si el servicio está funcionando"
)
async def health_check() -> dict:
    """Health check del servicio.

    Returns:
        Dict con estado del servicio
    """
    return {
        "status": "healthy",
        "service": "verification",
        "timestamp": datetime.now().isoformat()
    }
