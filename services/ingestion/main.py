"""Punto de entrada del Servicio de Ingesta.

FastAPI application para ingesta de documentos.
Puerto: 8001
TCP: 5001 (0xDEADBEEF)
Integrado con PostgreSQL + pgvector para persistencia.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import logging
from datetime import datetime
import sys
from pathlib import Path

# Agregar raíz del proyecto al path
root_dir = Path(__file__).parent.parent.parent
sys.path.insert(0, str(root_dir))

from .routes.ingestion_routes import router
from .database import init_db, health_check as db_health_check
from .models.response_helper import APIResponse

# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    """Crear y configurar la aplicación FastAPI."""

    app = FastAPI(
        title="Servicio de Ingesta",
        description="Servicio especializado en ingesta de documentos educativos",
        version="1.0.0",
        docs_url="/docs",
        openapi_url="/openapi.json",
        redoc_url="/redoc"
    )

    # Configurar CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        max_age=600
    )

    # Event handlers
    @app.on_event("startup")
    async def startup_event():
        """Evento de inicio."""
        logger.info("=" * 60)
        logger.info("Iniciando Servicio de Ingesta v1.0.0")
        logger.info("=" * 60)
        logger.info("Puerto HTTP: 8001")
        logger.info("Puerto TCP: 5001 (0xDEADBEEF)")
        logger.info("Rutas registradas: POST /api/v1/ingest, GET /api/v1/jobs/{job_id}")

        # Inicializar base de datos
        try:
            logger.info("Inicializando base de datos...")
            init_db()
            logger.info("✓ Base de datos inicializada")

            if db_health_check():
                logger.info("✓ Conexión a PostgreSQL verificada")
            else:
                logger.warning("⚠ No se pudo conectar a PostgreSQL - operando en modo fallback")

        except Exception as e:
            logger.error(f"✗ Error inicializando BD: {str(e)}")
            logger.warning("⚠ Continuando sin base de datos - usando cache en memoria")

        logger.info("=" * 60)

    @app.on_event("shutdown")
    async def shutdown_event():
        """Evento de cierre."""
        logger.info("Cerrando Servicio de Ingesta")

    # Health check
    @app.get("/api/v1/health")
    async def health_check():
        """Health check del servicio."""
        db_status = "connected" if db_health_check() else "disconnected"

        return APIResponse.success(
            data={
                "service": "ingestion",
                "version": "1.0.0",
                "timestamp": datetime.now().isoformat(),
                "database": db_status,
                "mode": "persistent" if db_status == "connected" else "memory"
            },
            message="Servicio saludable"
        )

    # Root endpoint
    @app.get("/")
    async def root():
        """Root endpoint."""
        return APIResponse.success(
            data={
                "service": "Servicio de Ingesta",
                "version": "1.0.0",
                "endpoints": {
                    "health": "/api/v1/health",
                    "docs": "/docs",
                    "redoc": "/redoc",
                    "ingest": "/api/v1/ingest (POST)",
                    "ingest_file": "/api/v1/ingest/file (POST)",
                    "job_status": "/api/v1/jobs/{job_id} (GET)",
                    "duplicates": "/api/v1/duplicates (GET)",
                    "stats": "/api/v1/stats (GET)"
                }
            },
            message="Bienvenido al Servicio de Ingesta"
        )

    # Incluir rutas
    app.include_router(router)

    return app


# Crear instancia global
app = create_app()


if __name__ == "__main__":
    # Mostrar banner
    print("=" * 60)
    print("  Ingestion Service v1.0.0")
    print("  Puerto: 8001")
    print("  Descripción: Extraccion de texto y embeddings")
    print("=" * 60)

    uvicorn.run(
        "services.ingestion.main:app",
        host="0.0.0.0",
        port=8001,
        reload=True,
        log_level="info"
    )
