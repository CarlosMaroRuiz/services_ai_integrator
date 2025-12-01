"""Servicio de Clasificación y Extracción de Tópicos.

Implementa pipeline de ML con:
- KMeans clustering (10 clusters)
- BERTopic para tópicos latentes
- KeyBERT para extracción de keywords

Puerto: 8003
"""

import logging
import sys
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

root_dir = Path(__file__).parent.parent.parent
sys.path.insert(0, str(root_dir))

from services.classification.routes.classification_routes import router as classification_router

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Servicio de Clasificación",
    description="Microservicio de clasificación y extracción de tópicos",
    version="1.0.0",
    docs_url="/docs",
    openapi_url="/openapi.json"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

app.include_router(classification_router)


@app.on_event("startup")
async def startup_event():
    """Evento de inicio."""
    logger.info("Servicio de Clasificación inicializado correctamente")
    logger.info("Rutas disponibles:")
    logger.info("  POST /api/v1/classification/classify - Clasificar documento")
    logger.info("  POST /api/v1/classification/batch - Procesar lote")
    logger.info("  GET /api/v1/classification/stats - Ver estadísticas")


@app.on_event("shutdown")
async def shutdown_event():
    """Evento de cierre."""
    logger.info("Servicio de Clasificación cerrando...")


@app.get("/api/v1/health")
async def health_check():
    """Health check del servicio."""
    return {
        "status": "healthy",
        "service": "classification",
        "version": "1.0.0"
    }


@app.get("/")
async def root():
    """Endpoint raíz."""
    return {
        "service": "Servicio de Clasificación",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/api/v1/health"
    }


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Manejador global de excepciones."""
    logger.error(f"Error: {str(exc)}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"error": "Error interno del servidor", "detail": str(exc)}
    )


if __name__ == "__main__":
    import os

    host = os.getenv("CLASSIFICATION_HOST", "0.0.0.0")
    port = int(os.getenv("CLASSIFICATION_PORT", "8003"))
    workers = int(os.getenv("CLASSIFICATION_WORKERS", "1"))

    uvicorn.run(
        "services.classification.main:app",
        host=host,
        port=port,
        workers=workers,
        reload=False
    )
