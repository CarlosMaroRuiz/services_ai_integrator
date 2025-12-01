from pydantic_settings import BaseSettings
from pydantic import field_validator
from typing import Optional
import os
from pathlib import Path

# Agregar ruta raíz al path para importar config centralizada
import sys
root_dir = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(root_dir))

try:
    from config import DatabaseConfig
    CENTRAL_DB_HOST = DatabaseConfig.HOST
    CENTRAL_DB_PORT = DatabaseConfig.PORT
    CENTRAL_DB_NAME = DatabaseConfig.NAME
    CENTRAL_DB_USER = DatabaseConfig.USER
    CENTRAL_DB_PASSWORD = DatabaseConfig.PASSWORD
except ImportError:
    CENTRAL_DB_HOST = os.getenv("DB_HOST", "3.218.71.3")
    CENTRAL_DB_PORT = os.getenv("DB_PORT", "5432")
    CENTRAL_DB_NAME = os.getenv("DB_NAME", "core_ia")
    CENTRAL_DB_USER = os.getenv("DB_USER", "ia_user")
    CENTRAL_DB_PASSWORD = os.getenv("DB_PASSWORD", "ia_user_2024_password")


class Settings(BaseSettings):
    """Configuración general del servicio."""

    # Información del servicio
    SERVICE_NAME: str = "Servicio de Enriquecimiento Web"
    SERVICE_VERSION: str = "1.0.0"
    DEBUG: bool = False

    # Database Configuration (Centralizada)
    DB_HOST: str = CENTRAL_DB_HOST
    DB_PORT: int = CENTRAL_DB_PORT
    DB_NAME: str = CENTRAL_DB_NAME
    DB_USER: str = CENTRAL_DB_USER
    DB_PASSWORD: str = CENTRAL_DB_PASSWORD

    # DeepSeek Configuration
    DEEPSEEK_API_KEY: str = ""
    DEEPSEEK_API_BASE: str = "https://api.deepseek.com/v1"
    DEEPSEEK_MODEL: str = "deepseek-chat"
    DEEPSEEK_TEMPERATURE: float = 0.7
    DEEPSEEK_MAX_TOKENS: int = 2048

    # Memory Configuration
    MEMORY_TYPE: str = "buffer"  # buffer, summary, vector, hybrid
    MEMORY_MAX_MESSAGES: int = 50
    MEMORY_SUMMARY_THRESHOLD: int = 20

    # Rate Limiting
    MAX_SEARCHES_PER_USER_PER_DAY: int = 5
    COOLDOWN_MINUTES: int = 5
    MAX_DAILY_SEARCHES: int = 5
    SEARCH_COOLDOWN_MINUTES: int = 5
    RATE_LIMIT_REQUESTS: int = 100
    RATE_LIMIT_WINDOW_SECONDS: int = 60

    # Document Limits
    MAX_DOCUMENT_SIZE_MB: int = 50
    MAX_DOWNLOAD_TIMEOUT_SECONDS: int = 30
    DOCUMENT_FORMATS_ALLOWED: list[str] = ["pdf", "docx", "txt"]

    # Scoring Configuration
    DOMAIN_WEIGHT: int = 30
    AUTHORITY_WEIGHT: int = 20
    RECENCY_WEIGHT: int = 20
    LICENSE_WEIGHT: int = 15
    METRICS_WEIGHT: int = 15
    CONFIDENCE_THRESHOLD: int = 60

    # Search Configuration
    SEARCH_RESULTS_LIMIT: int = 5
    SEARCH_TIMEOUT_SECONDS: int = 10
    PARALLEL_SEARCH_ENGINES: int = 3

    # TCP Configuration - Ingestion Service
    INGESTION_SERVICE_HOST: str = os.getenv("INGESTION_HOST", "0.0.0.0")
    INGESTION_SERVICE_PORT: int = int(os.getenv("INGESTION_PORT", "8001"))
    TCP_RETRY_ATTEMPTS: int = 3
    TCP_TIMEOUT_SECONDS: int = 10

    # Storage Paths
    STORAGE_BASE_PATH: str = "/tmp/web_enrichment"
    JOBS_FILE_PATH: str = "/tmp/web_enrichment/jobs.json"
    ERROR_LOG_PATH: str = "/tmp/web_enrichment/errors.log"
    AGENT_STATE_PATH: str = "/tmp/web_enrichment/agent_state.json"

    # Logging Configuration
    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "enriquisimiento_web.log"

    # API Configuration
    API_HOST: str = os.getenv("ENRICHMENT_HOST", "0.0.0.0")
    API_PORT: int = int(os.getenv("ENRICHMENT_PORT", "8005"))
    API_WORKERS: int = 4

    class Config:
        env_file = ".env"
        case_sensitive = True
        extra = "ignore"  # Ignorar campos extra no definidos en Settings

    # --- FIX PARA PERMITIR "pdf,docx,txt" EN .env ---
    @field_validator("DOCUMENT_FORMATS_ALLOWED", mode="before")
    def split_formats(cls, value):
        """
        Permite:
        DOCUMENT_FORMATS_ALLOWED=["pdf","docx"]
        DOCUMENT_FORMATS_ALLOWED=pdf,docx
        """
        if isinstance(value, str):
            # Si parece JSON → intentar parsear
            if value.strip().startswith("["):
                import json
                return json.loads(value)
            # Si es string normal → dividir por comas
            return [v.strip() for v in value.split(",")]
        return value


# Singleton
_settings_instance: Optional[Settings] = None


def init_settings() -> Settings:
    """Inicializa configuración global."""
    global _settings_instance
    if _settings_instance is None:
        _settings_instance = Settings()
    return _settings_instance


def get_settings() -> Settings:
    """Devuelve configuración cargada."""
    return init_settings()
