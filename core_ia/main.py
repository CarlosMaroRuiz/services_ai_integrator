import logging
import os
import sys
from pathlib import Path
from datetime import datetime
from fastapi import FastAPI, HTTPException, File, UploadFile, Form
from fastapi.middleware.cors import CORSMiddleware
import tempfile
import shutil
from sqlalchemy import create_engine
import httpx
import asyncio

# Add project root to path for banner import
root_dir = Path(__file__).parent.parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

from .core.orchestrator import ServiceOrchestrator
from .schemas.models import (
    HealthResponse,
    DocumentUploadRequest,
    DocumentResponse,
    DocumentListResponse,
    ServiceStatus,
    ChatRequest,
    ChatResponse,
)
from .routes import generation
from .utils.response_helper import APIResponse

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Core IA Orchestrator",
    description="Central API gateway for Plataforma Educativa Inteligente",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(generation.router, prefix="/api/v1/generation", tags=["Generation"])

# Global orchestrator
orchestrator = None


def get_db_engine():
    """Get database engine from config"""
    try:
        from sys import path
        from pathlib import Path
        root_dir = str(Path(__file__).parent.parent)
        if root_dir not in path:
            path.insert(0, root_dir)

        from config import DatabaseConfig
        db_config = DatabaseConfig()
        engine = create_engine(
            db_config.url,
            pool_size=10,
            max_overflow=20,
            echo=False,
            pool_pre_ping=True
        )
        return engine
    except Exception as e:
        logger.error(f"Error getting DB engine: {e}")
        raise


@app.on_event("startup")
async def startup_event():
    """Initialize orchestrator on startup"""
    global orchestrator
    try:
        logger.info("Initializing Core IA Orchestrator...")
        db_engine = get_db_engine()
        orchestrator = ServiceOrchestrator(db_engine)
        logger.info("Core IA Orchestrator initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize Core IA Orchestrator: {e}")
        raise


@app.get("/api/v1/health", tags=["Health"])
async def health_check():
    """Check health of Core IA and all microservices"""
    try:
        services_status = {
            "ingestion": "operational",
            "verification": "operational",
            "classification": "operational",
            "chat": "operational",
            "enrichment": "operational",
            "generation": "operational"
        }

        # If orchestrator is available, check actual health
        if orchestrator is not None:
            try:
                services_status = await orchestrator.check_services_health()
            except Exception as e:
                logger.warning(f"Could not check services health: {e}")

        overall_status = "healthy" if all(
            s == "operational" for s in services_status.values()
        ) else "degraded"

        return APIResponse.success(
            data={
                "services": services_status,
                "timestamp": str(datetime.now()),
                "core_ia": "operational"
            },
            message=f"Sistema {overall_status}"
        )
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return APIResponse.error(
            message="Error al verificar el estado del sistema",
            status_code=500,
            details={
                "services": {
                    "ingestion": "unknown",
                    "verification": "unknown",
                    "classification": "unknown",
                    "chat": "unknown",
                    "enrichment": "unknown",
                    "generation": "unknown"
                },
                "error_detail": str(e)
            }
        )


@app.post("/api/v1/documents/upload", response_model=DocumentResponse, tags=["Documents"])
async def upload_document(
    file: UploadFile = File(...),
    auto_classify: str = Form(default="true"),
    user_id: str = Form(default=None)
):
    """Upload and ingest a document from file"""
    temp_file_path = None
    try:
        if orchestrator is None:
            raise HTTPException(status_code=503, detail="Orchestrator not initialized")

        # Create temporary file
        temp_dir = tempfile.gettempdir()
        temp_file_path = os.path.join(temp_dir, file.filename)

        # Save uploaded file temporarily
        with open(temp_file_path, "wb") as temp_file:
            content = await file.read()
            temp_file.write(content)

        # Convert auto_classify string to boolean
        auto_classify_bool = auto_classify.lower() in ['true', '1', 'yes', 'on']

        result = await orchestrator.ingest_document(
            file_path=temp_file_path,
            auto_classify=auto_classify_bool,
            user_id=user_id
        )

        return APIResponse.success(
            data={
                "document_id": result["document_id"],
                "status": "ingested",
                "chunks_count": result["chunks_count"],
                "classification": result.get("classification")
            },
            message="Documento procesado exitosamente"
        )

    except Exception as e:
        logger.error(f"Error uploading document: {e}")
        return APIResponse.error(
            message="Error al procesar el documento",
            details={"error_detail": str(e)}
        )
    finally:
        # Clean up temporary file
        if temp_file_path and os.path.exists(temp_file_path):
            try:
                os.remove(temp_file_path)
            except Exception as e:
                logger.warning(f"Could not delete temp file {temp_file_path}: {e}")


@app.get("/api/v1/documents", response_model=DocumentListResponse, tags=["Documents"])
async def list_documents(skip: int = 0, limit: int = 10):
    """Get list of documents"""
    try:
        if orchestrator is None:
            raise HTTPException(status_code=503, detail="Orchestrator not initialized")

        documents = await orchestrator.get_documents(skip=skip, limit=limit)

        return APIResponse.success(
            data={
                "documents": documents,
                "total": len(documents),
                "skip": skip,
                "limit": limit
            },
            message="Lista de documentos obtenida exitosamente"
        )

    except Exception as e:
        logger.error(f"Error listing documents: {e}")
        return APIResponse.error(
            message="Error al obtener la lista de documentos",
            details={"error_detail": str(e)}
        )


@app.get("/api/v1/documents/{document_id}", response_model=DocumentResponse, tags=["Documents"])
async def get_document(document_id: str):
    """Get specific document details"""
    try:
        if orchestrator is None:
            raise HTTPException(status_code=503, detail="Orchestrator not initialized")

        doc = await orchestrator.get_document(document_id)

        if not doc:
            raise HTTPException(status_code=404, detail="Document not found")

        return APIResponse.success(
            data={
                "document_id": doc["document_id"],
                "status": "available",
                "chunks_count": doc.get("chunks_count", 0),
                "classification": doc.get("classification")
            },
            message="Documento obtenido exitosamente"
        )

    except HTTPException as he:
        if he.status_code == 404:
            return APIResponse.not_found("Documento", document_id)
        raise
    except Exception as e:
        logger.error(f"Error getting document: {e}")
        return APIResponse.error(
            message="Error al obtener el documento",
            details={"error_detail": str(e)}
        )


@app.delete("/api/v1/documents/{document_id}", tags=["Documents"])
async def delete_document(document_id: str):
    """Delete a document"""
    try:
        if orchestrator is None:
            raise HTTPException(status_code=503, detail="Orchestrator not initialized")

        success = await orchestrator.delete_document(document_id)

        if not success:
            raise HTTPException(status_code=404, detail="Document not found")

        return APIResponse.success(
            data={
                "document_id": document_id
            },
            message="Documento eliminado exitosamente"
        )

    except HTTPException as he:
        if he.status_code == 404:
            return APIResponse.not_found("Documento", document_id)
        raise
    except Exception as e:
        logger.error(f"Error deleting document: {e}")
        return APIResponse.error(
            message="Error al eliminar el documento",
            details={"error_detail": str(e)}
        )


@app.post("/api/v1/documents/{document_id}/verify", tags=["Documents"])
async def verify_document(document_id: str):
    """Verify document integrity and metadata"""
    try:
        if orchestrator is None:
            raise HTTPException(status_code=503, detail="Orchestrator not initialized")

        result = await orchestrator.verify_document(document_id)
        return APIResponse.success(
            data=result,
            message="Documento verificado exitosamente"
        )

    except HTTPException as he:
        if he.status_code == 404:
            return APIResponse.not_found("Documento", document_id)
        raise
    except Exception as e:
        logger.error(f"Error verifying document: {e}")
        return APIResponse.error(
            message="Error al verificar el documento",
            details={"error_detail": str(e)}
        )


@app.post("/api/v1/documents/{document_id}/classify", tags=["Documents"])
async def classify_document(document_id: str):
    """Classify document content"""
    try:
        if orchestrator is None:
            raise HTTPException(status_code=503, detail="Orchestrator not initialized")

        result = await orchestrator.classify_document(document_id)
        return APIResponse.success(
            data=result,
            message="Documento clasificado exitosamente"
        )

    except HTTPException as he:
        if he.status_code == 404:
            return APIResponse.not_found("Documento", document_id)
        raise
    except Exception as e:
        logger.error(f"Error classifying document: {e}")
        return APIResponse.error(
            message="Error al clasificar el documento",
            details={"error_detail": str(e)}
        )


@app.post("/api/v1/chat/query", response_model=ChatResponse, tags=["Chat"])
async def chat_query(request: ChatRequest):
    """Send chat query to Chat Service"""
    try:
        if orchestrator is None:
            raise HTTPException(status_code=503, detail="Orchestrator not initialized")

        result = await orchestrator.chat_query(
            session_id=request.session_id,
            query=request.query,
            top_k=request.top_k,
            threshold=request.threshold,
            auto_web_search=request.auto_web_search
        )

        return APIResponse.success(
            data=result,
            message="Consulta procesada exitosamente"
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error processing chat query: {e}")
        return APIResponse.error(
            message="Error al procesar la consulta",
            details={"error_detail": str(e)}
        )


@app.get("/api/v1/services/status", tags=["Services"])
async def services_status():
    """Get status of all services"""
    try:
        if orchestrator is None:
            raise HTTPException(status_code=503, detail="Orchestrator not initialized")

        services = await orchestrator.check_services_health()

        return APIResponse.success(
            data={
                "services": services,
                "timestamp": orchestrator.get_timestamp()
            },
            message="Estado de servicios obtenido exitosamente"
        )

    except Exception as e:
        logger.error(f"Error getting services status: {e}")
        return APIResponse.error(
            message="Error al obtener el estado de los servicios",
            details={"error_detail": str(e)}
        )


if __name__ == "__main__":
    import uvicorn

    host = os.getenv("CORE_IA_HOST", "0.0.0.0")
    port = int(os.getenv("CORE_IA_PORT", "8000"))

    uvicorn.run(app, host=host, port=port)
