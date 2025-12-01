"""
Punto de entrada principal del servicio de enriquecimiento web.

Inicializa FastAPI, middlewares, rutas y configuración.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import logging
import sys
from pathlib import Path
from datetime import datetime

# Add parent directories to path
root_dir = Path(__file__).parent.parent.parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

from .config.settings import init_settings, get_settings
from .core.middleware.rate_limiter_middleware import RateLimiterMiddleware
from .core.middleware.middleware_config import RateLimiterConfig
from .storage.rate_limiter_store import RateLimiterStore
from .routes.enrichment_routes import router as enrichment_router
from .utils.error_handlers import ErrorHandlers
from .core.manager.job_manager import JobManager


# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    """
    Crea y configura la aplicación FastAPI.

    Returns:
        FastAPI app configurada
    """
    # Inicializar configuración
    settings = init_settings()

    # Crear aplicación
    app = FastAPI(
        title=settings.SERVICE_NAME,
        description="Servicio inteligente de enriquecimiento web educativo",
        version=settings.SERVICE_VERSION,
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

    # Configurar Rate Limiter
    rate_limit_config = RateLimiterConfig(
        requests=settings.RATE_LIMIT_REQUESTS,
        window_seconds=settings.RATE_LIMIT_WINDOW_SECONDS,
        header_key="X-API-KEY",
        exclude_paths=["/api/v1/health", "/docs", "/openapi.json", "/redoc"]
    )

    rate_limiter_store = RateLimiterStore()

    app.add_middleware(
        RateLimiterMiddleware,
        config=rate_limit_config,
        store=rate_limiter_store
    )

    # Configurar manejadores de errores
    ErrorHandlers.setup_handlers(app)

    # Incluir rutas
    app.include_router(enrichment_router)

    # Event handlers
    @app.on_event("startup")
    async def startup_event():
        """Evento de inicio."""
        logger.info(f"Iniciando {settings.SERVICE_NAME} v{settings.SERVICE_VERSION}")
        logger.info(f"DEBUG: {settings.DEBUG}")
        logger.info(f"Memory type: {settings.MEMORY_TYPE}")

        # Inicializar JobManager para conectar Redis
        try:
            logger.info("Inicializando JobManager y conectando a Redis...")
            job_manager = JobManager()
            logger.info("JobManager inicializado correctamente")
        except Exception as e:
            logger.warning(f"Error inicializando JobManager: {e}")

    @app.on_event("shutdown")
    async def shutdown_event():
        """Evento de cierre."""
        logger.info(f"Cerrando {settings.SERVICE_NAME}")

    return app


# Crear instancia global
app = create_app()


@app.get("/")
async def root():
    """Ruta raíz."""
    settings = get_settings()
    return {
        "service": settings.SERVICE_NAME,
        "version": settings.SERVICE_VERSION,
        "status": "running",
        "timestamp": datetime.now().isoformat(),
        "docs": "/docs"
    }


@app.get("/api/v1/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "enrichment",
        "version": "1.0.0"
    }


if __name__ == "__main__":
    """Punto de entrada para ejecución directa."""
    settings = get_settings()

    uvicorn.run(
        "services.enrichment.main:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        workers=settings.API_WORKERS,
        reload=settings.DEBUG,
        log_level=settings.LOG_LEVEL.lower()
    )
