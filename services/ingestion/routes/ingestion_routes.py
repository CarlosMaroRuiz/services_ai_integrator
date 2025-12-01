"""Rutas REST para el servicio de Ingesta.

Expone los endpoints del servicio de ingesta:
- POST /api/v1/ingest: Procesar documento
- GET /api/v1/jobs/{job_id}: Obtener estado del job
- GET /api/v1/duplicates: Detectar duplicados
- GET /api/v1/stats: Estadísticas del servicio
"""

import logging
import os
from fastapi import APIRouter, UploadFile, File, Query, HTTPException, BackgroundTasks, Depends
from fastapi.responses import JSONResponse
from pathlib import Path
from sqlalchemy.orm import Session
import tempfile
import shutil

from ..core.ingestion_service import IngestionService, IngestionServiceError
from ..models.schemas import (
    IngestionRequest,
    IngestionResponse,
    IngestionStatus,
    JobStatusResponse
)
from ..models.response_helper import APIResponse
from ..database import get_db, DatabaseService

logger = logging.getLogger(__name__)

# Crear router
router = APIRouter(prefix="/api/v1", tags=["ingestion"])

# Instancia global del servicio (sin BD inicialmente)
_ingestion_service: IngestionService = None


def get_ingestion_service(db: Session = Depends(get_db)) -> IngestionService:
    """Obtener instancia del servicio con BD inyectada."""
    global _ingestion_service
    try:
        logger.info(f"[DEBUG] get_ingestion_service called, db={db is not None}")
        if _ingestion_service is None:
            logger.info("[DEBUG] Creating new IngestionService instance...")
            _ingestion_service = IngestionService(
                chunk_size=int(os.getenv("CHUNK_SIZE", "512")),
                chunk_overlap=int(os.getenv("CHUNK_OVERLAP", "100")),
                db=db
            )
            logger.info("[DEBUG] IngestionService instance created successfully")
        return _ingestion_service
    except Exception as e:
        logger.error(f"[ERROR] Failed to create IngestionService: {str(e)}", exc_info=True)
        import traceback
        traceback.print_exc()
        raise


# Test endpoint to verify service is reachable
@router.get("/test", tags=["test"])
async def test_endpoint():
    """Simple test endpoint without dependencies"""
    logger.info("[TEST] Test endpoint called!")
    return APIResponse.success(
        data={"message": "Ingestion service is reachable"},
        message="Servicio de ingesta operativo"
    )


@router.post(
    "/ingest",
    response_model=IngestionResponse,
    summary="Procesar documento",
    description="Ingesta un documento y retorna chunks con embeddings"
)
async def ingest_document(
    request: IngestionRequest,
    service: IngestionService = Depends(get_ingestion_service)
) -> IngestionResponse:
    """Procesar un documento completo.

    Ejecuta el pipeline de ingesta:
    1. Extrae texto
    2. Divide en chunks
    3. Genera embeddings
    4. Calcula hashes
    5. Guarda en PostgreSQL + pgvector
    6. Retorna resultados

    Args:
        request: IngestionRequest con detalles del documento
        service: IngestionService con BD inyectada

    Returns:
        IngestionResponse con chunks y embeddings
    """
    try:
        logger.info(f"Ingesta solicitada: {request.file_id}")

        # Procesar documento
        result = service.process_document(
            file_path=request.file_path,
            file_type=request.file_type,
            job_id=request.job_id,
            user_id=request.user_id,
            metadata={
                "file_id": request.file_id,
                "user_id": request.user_id,
                "chunk_size": request.chunk_size,
                "chunk_overlap": request.chunk_overlap
            }
        )

        # Preparar respuesta
        response = IngestionResponse(
            job_id=result["job_id"],
            status=IngestionStatus.COMPLETED,
            document_id=result["document_id"],
            chunks_created=result["chunks_count"],
            tokens_total=result["total_tokens"],
            embedding_dimension=result["embedding_dimension"],
            processing_time_ms=result["processing_time_ms"],
            error=None,
            created_at=result["timestamp"]
        )

        logger.info(f"Ingesta completada: {request.file_id}")
        
        # Retornar con formato estandarizado
        return APIResponse.success(
            data=response.dict(),
            message="Documento procesado exitosamente"
        )

    except IngestionServiceError as e:
        logger.error(f"Error en ingesta: {str(e)}")
        
        # Verificar si es error de duplicado
        if "duplicado" in str(e).lower():
            # Extraer hash del mensaje de error si está presente
            error_msg = str(e)
            doc_hash = error_msg.split(":")[-1].strip() if ":" in error_msg else "unknown"
            return APIResponse.duplicate_error(doc_hash)
        
        return APIResponse.validation_error(str(e))
        
    except Exception as e:
        logger.error(f"Error inesperado: {str(e)}", exc_info=True)
        return APIResponse.error(
            message="Error interno del servidor",
            details={"error_detail": str(e)}
        )


@router.post(
    "/ingest/file",
    response_model=IngestionResponse,
    summary="Procesar archivo subido",
    description="Ingesta un archivo subido y retorna chunks con embeddings"
)
async def ingest_uploaded_file(
    file: UploadFile = File(...),
    chunk_size: int = Query(512, ge=100, le=2000),
    chunk_overlap: int = Query(100, ge=0, le=500),
    service: IngestionService = Depends(get_ingestion_service)
) -> IngestionResponse:
    """Procesar archivo subido.

    Guarda el archivo temporalmente, lo procesa y limpia.

    Args:
        file: Archivo subido
        chunk_size: Tamaño de chunks
        chunk_overlap: Superposición de chunks

    Returns:
        IngestionResponse con chunks y embeddings
    """
    temp_path = None

    try:
        logger.info(f"[DEBUG] ingest_uploaded_file called: filename={file.filename}, chunk_size={chunk_size}, chunk_overlap={chunk_overlap}")
        
        # Detectar tipo de archivo
        file_ext = Path(file.filename).suffix.lower().lstrip(".")
        if file_ext not in ["pdf", "docx", "txt"]:
            raise HTTPException(
                status_code=422,
                detail=f"Tipo de archivo no soportado: {file_ext}"
            )

        # Guardar archivo temporalmente
        temp_dir = tempfile.gettempdir()
        temp_path = os.path.join(temp_dir, file.filename)

        with open(temp_path, "wb") as buffer:
            content = await file.read()
            buffer.write(content)

        logger.info(f"Archivo guardado temporalmente: {temp_path}")

        # Procesar documento
        result = service.process_document(
            file_path=temp_path,
            file_type=file_ext,
            metadata={
                "original_filename": file.filename,
                "file_size": len(content),
                "content_type": file.content_type,
                "chunk_size": chunk_size,
                "chunk_overlap": chunk_overlap
            }
        )

        # Preparar respuesta
        response = IngestionResponse(
            job_id=result["job_id"],
            status=IngestionStatus.COMPLETED,
            document_id=result["document_id"],
            chunks_created=result["chunks_count"],
            tokens_total=result["total_tokens"],
            embedding_dimension=result["embedding_dimension"],
            processing_time_ms=result["processing_time_ms"],
            error=None,
            created_at=result["timestamp"]
        )

        logger.info(f"Archivo procesado: {file.filename}")
        
        # Retornar con formato estandarizado
        return APIResponse.success(
            data=response.dict(),
            message="Archivo procesado exitosamente"
        )

    except IngestionServiceError as e:
        logger.error(f"Error en ingesta de archivo: {str(e)}")
        
        # Verificar si es error de duplicado
        if "duplicado" in str(e).lower():
            # Extraer hash del mensaje de error si está presente
            error_msg = str(e)
            doc_hash = error_msg.split(":")[-1].strip() if ":" in error_msg else "unknown"
            return APIResponse.duplicate_error(doc_hash)
        
        return APIResponse.validation_error(str(e))
        
    except Exception as e:
        logger.error(f"Error inesperado en ingest_uploaded_file: {str(e)}", exc_info=True)
        import traceback
        traceback.print_exc()
        return APIResponse.error(
            message="Error interno del servidor",
            details={"error_detail": str(e)}
        )
    finally:
        # Limpiar archivo temporal
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
                logger.debug(f"Archivo temporal eliminado: {temp_path}")
            except Exception as e:
                logger.warning(f"No se pudo eliminar archivo temporal: {e}")


@router.get(
    "/jobs/{job_id}",
    response_model=JobStatusResponse,
    summary="Obtener estado del job",
    description="Obtiene el estado y progreso de un job de ingesta"
)
async def get_job_status(
    job_id: str,
    service: IngestionService = Depends(get_ingestion_service)
) -> JobStatusResponse:
    """Obtener estado de un job.

    Args:
        job_id: ID del job
        service: IngestionService con BD inyectada

    Returns:
        JobStatusResponse con estado actual
    """
    try:
        status_data = service.get_job_status(job_id)

        if status_data.get("status") == "not_found":
            raise HTTPException(status_code=404, detail=f"Job {job_id} no encontrado")

        response = JobStatusResponse(
            job_id=status_data["job_id"],
            status=status_data.get("status", "unknown"),
            progress_percent=_calculate_progress(status_data),
            message=_get_status_message(status_data),
            document_id=status_data.get("document_id")
        )

        return APIResponse.success(
            data=response.dict(),
            message="Estado del job obtenido exitosamente"
        )

    except HTTPException as he:
        # Si es un 404, usar nuestro formato estandarizado
        if he.status_code == 404:
            return APIResponse.not_found("Job", job_id)
        raise
    except Exception as e:
        logger.error(f"Error obteniendo estado del job: {str(e)}")
        return APIResponse.error(
            message="Error interno del servidor",
            details={"error_detail": str(e)}
        )


@router.get(
    "/duplicates",
    summary="Detectar duplicados",
    description="Detecta documentos similares basados en embeddings"
)
async def detect_duplicates(
    text: str = Query(..., min_length=10),
    threshold: float = Query(0.95, ge=0.0, le=1.0),
    service: IngestionService = Depends(get_ingestion_service)
) -> JSONResponse:
    """Detectar documentos duplicados.

    Args:
        text: Texto a comparar
        threshold: Umbral de similitud (0-1)
        service: IngestionService con BD inyectada

    Returns:
        JSON con documentos similares encontrados
    """
    try:
        similar_docs = service.detect_duplicates(text, threshold)

        return APIResponse.success(
            data={
                "query_text_length": len(text),
                "threshold": threshold,
                "duplicates_found": len(similar_docs),
                "documents": similar_docs
            },
            message="Búsqueda de duplicados completada"
        )

    except Exception as e:
        logger.error(f"Error detectando duplicados: {str(e)}")
        return APIResponse.error(
            message="Error interno del servidor",
            details={"error_detail": str(e)}
        )


@router.get(
    "/stats",
    summary="Estadísticas del servicio",
    description="Obtiene estadísticas generales del servicio de ingesta"
)
async def get_statistics(
    service: IngestionService = Depends(get_ingestion_service),
    db: Session = Depends(get_db)
) -> JSONResponse:
    """Obtener estadísticas del servicio.

    Returns:
        JSON con estadísticas
    """
    try:
        # Intentar obtener estadísticas de BD primero
        if db:
            stats = DatabaseService.get_statistics(db)
        else:
            stats = service.get_statistics()
        
        return APIResponse.success(
            data=stats,
            message="Estadísticas obtenidas exitosamente"
        )

    except Exception as e:
        logger.error(f"Error obteniendo estadísticas: {str(e)}")
        return APIResponse.error(
            message="Error interno del servidor",
            details={"error_detail": str(e)}
        )


@router.post(
    "/ingest-async",
    response_model=dict,
    summary="Procesar documento asíncrono",
    description="Inicia un job de ingesta asíncrono y retorna job_id"
)
async def ingest_document_async(
    request: IngestionRequest,
    background_tasks: BackgroundTasks,
    service: IngestionService = Depends(get_ingestion_service)
) -> dict:
    """Procesar documento de forma asíncrona.

    Retorna inmediatamente con un job_id para tracking.
    El procesamiento ocurre en background.

    Args:
        request: IngestionRequest con detalles del documento
        background_tasks: BackgroundTasks de FastAPI
        service: IngestionService con BD inyectada

    Returns:
        Dict con job_id y estado inicial
    """
    try:
        job_id = service.process_document_async(
            file_path=request.file_path,
            file_type=request.file_type,
            job_id=request.job_id,
            metadata={
                "file_id": request.file_id,
                "user_id": request.user_id,
                "chunk_size": request.chunk_size,
                "chunk_overlap": request.chunk_overlap
            }
        )

        logger.info(f"Job asíncrono creado: {job_id}")

        return APIResponse.success(
            data={
                "job_id": job_id,
                "status": "pending",
                "check_url": f"/api/v1/jobs/{job_id}"
            },
            message="Job creado. Use GET /api/v1/jobs/{job_id} para obtener estado"
        )

    except Exception as e:
        logger.error(f"Error creando job asíncrono: {str(e)}")
        return APIResponse.error(
            message="Error interno del servidor",
            details={"error_detail": str(e)}
        )


def _calculate_progress(status_data: dict) -> int:
    """Calcular porcentaje de progreso basado en estado.

    Args:
        status_data: Datos del estado del job

    Returns:
        Porcentaje de progreso (0-100)
    """
    status = status_data.get("status", "unknown")

    progress_map = {
        "pending": 0,
        "processing": 50,
        "completed": 100,
        "failed": 100
    }

    return progress_map.get(status, 0)


def _get_status_message(status_data: dict) -> str:
    """Obtener mensaje descriptivo del estado.

    Args:
        status_data: Datos del estado del job

    Returns:
        Mensaje descriptivo
    """
    status = status_data.get("status", "unknown")
    error = status_data.get("error")

    messages = {
        "pending": "Job en cola, esperando procesamiento",
        "processing": "Procesando documento...",
        "completed": f"Ingesta completada. Chunks: {status_data.get('chunks_count', 0)}, Tokens: {status_data.get('total_tokens', 0)}",
        "failed": f"Error: {error}" if error else "Error desconocido",
        "not_found": "Job no encontrado"
    }

    return messages.get(status, "Estado desconocido")
