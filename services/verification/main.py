"""Servicio de Verificación y Deduplicación.

Microservicio que previene la ingesta de documentos duplicados mediante:
- Análisis de hash SHA-256 (búsqueda exacta)
- Similitud semántica de embeddings
- Análisis de metadatos

Puerto: 8002
Endpoint base: /api/v1/verification
"""

import logging
import sys
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

# Agregar ruta raíz al path para importar config
root_dir = Path(__file__).parent.parent.parent
sys.path.insert(0, str(root_dir))

from services.verification.routes.verification_routes import router as verification_router

# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Crear aplicación FastAPI
app = FastAPI(
    title="Servicio de Verificación",
    description="Microservicio de deduplicación y verificación de documentos",
    version="1.0.0",
    docs_url="/docs",
    openapi_url="/openapi.json"
)

# Configurar CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

# Registrar routers
app.include_router(verification_router)


@app.on_event("startup")
async def startup_event():
    """Evento de inicio del servicio."""
    logger.info("=" * 60)
    logger.info("Iniciando Servicio de Verificación v1.0.0")
    logger.info("=" * 60)
    logger.info("Puerto HTTP: 8002")
    logger.info("Rutas registradas:")
    logger.info("  POST /api/v1/verification/check-duplicate")
    logger.info("  POST /api/v1/verification/batch")
    logger.info("  GET /api/v1/verification/stats")
    logger.info("  GET /api/v1/verification/health")
    logger.info("=" * 60)


@app.on_event("shutdown")
async def shutdown_event():
    """Evento de cierre del servicio."""
    logger.info("Servicio de Verificación cerrando...")


@app.get("/api/v1/health")
async def health_check():
    """Health check global del servicio."""
    return {
        "status": "healthy",
        "service": "verification",
        "version": "1.0.0"
    }


@app.get("/")
async def root():
    """Endpoint raíz con información del servicio."""
    return {
        "service": "Servicio de Verificación y Deduplicación",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/api/v1/health"
    }


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Manejador global de excepciones."""
    logger.error(f"Error no manejado: {str(exc)}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "error": "Error interno del servidor",
            "detail": str(exc)
        }
    )


if __name__ == "__main__":
    import os

    host = os.getenv("VERIFICATION_HOST", "0.0.0.0")
    port = int(os.getenv("VERIFICATION_PORT", "8002"))
    workers = int(os.getenv("VERIFICATION_WORKERS", "1"))

    # Mostrar banner
    print_service_banner(
        "Verification Service",
        port,
        "1.0.0",
        "Deduplicacion y verificacion"
    )

    uvicorn.run(
        "services.verification.main:app",
        host=host,
        port=port,
        workers=workers,
        reload=False
    )
