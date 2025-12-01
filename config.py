"""Configuración centralizada para todos los microservicios.

Carga variables de ambiente desde .env en la raíz del proyecto.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Cargar .env desde la raíz del proyecto
root_dir = Path(__file__).parent
env_file = root_dir / ".env"

if env_file.exists():
    load_dotenv(env_file)
else:
    print(f"Advertencia: Archivo .env no encontrado en {env_file}")


# ============================================================================
# BASE DE DATOS
# ============================================================================
class DatabaseConfig:
    HOST = os.getenv("DB_HOST", "3.218.71.3")
    PORT = os.getenv("DB_PORT", "5432")
    NAME = os.getenv("DB_NAME", "core_ia")
    USER = os.getenv("DB_USER", "ia_user")
    PASSWORD = os.getenv("DB_PASSWORD", "Secure_IA_Password_2024!")
    POOL_SIZE = int(os.getenv("DB_POOL_SIZE", "10"))
    MAX_OVERFLOW = int(os.getenv("DB_MAX_OVERFLOW", "20"))
    ECHO = os.getenv("SQL_ECHO", "false").lower() == "true"

    @classmethod
    def get_url(cls):
        """Construir URL de conexión a PostgreSQL."""
        return f"postgresql://{cls.USER}:{cls.PASSWORD}@{cls.HOST}:{cls.PORT}/{cls.NAME}"

    # URL como atributo accesible directamente
    url = f"postgresql://{USER}:{PASSWORD}@{HOST}:{PORT}/{NAME}"


# ============================================================================
# SERVICIO DE INGESTA
# ============================================================================
class IngestionConfig:
    HOST = os.getenv("INGESTION_HOST", "0.0.0.0")
    PORT = int(os.getenv("INGESTION_PORT", "8001"))
    CHUNK_SIZE = int(os.getenv("INGESTION_CHUNK_SIZE", "512"))
    CHUNK_OVERLAP = int(os.getenv("INGESTION_CHUNK_OVERLAP", "100"))
    EMBEDDING_MODEL = os.getenv("INGESTION_EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
    EMBEDDING_DIMENSION = int(os.getenv("INGESTION_EMBEDDING_DIMENSION", "384"))


# ============================================================================
# PROTOCOLO TCP
# ============================================================================
class TCPConfig:
    PORT = int(os.getenv("TCP_PROTOCOL_PORT", "5001"))
    MAGIC_WORD = os.getenv("TCP_PROTOCOL_MAGIC", "0xDEADBEEF")


# ============================================================================
# LOGGING
# ============================================================================
class LoggingConfig:
    LEVEL = os.getenv("LOG_LEVEL", "INFO")
    DEBUG = os.getenv("DEBUG", "false").lower() == "true"


# ============================================================================
# EC2
# ============================================================================
class EC2Config:
    HOST = os.getenv("EC2_HOST", "3.218.71.3")
    USER = os.getenv("EC2_USER", "ubuntu")
    KEY_FILE = os.getenv("EC2_KEY_FILE", "bd_ia.pem")
    PORT = int(os.getenv("EC2_PORT", "22"))


# ============================================================================
# MICROSERVICIOS
# ============================================================================
class ServicesConfig:
    # Ingesta
    INGESTION = {
        "host": os.getenv("INGESTION_HOST", "0.0.0.0"),
        "port": int(os.getenv("INGESTION_PORT", "8001")),
    }

    # Verificación
    VERIFICATION = {
        "host": os.getenv("VERIFICATION_HOST", "0.0.0.0"),
        "port": int(os.getenv("VERIFICATION_PORT", "8002")),
    }

    # Clasificación
    CLASSIFICATION = {
        "host": os.getenv("CLASSIFICATION_HOST", "0.0.0.0"),
        "port": int(os.getenv("CLASSIFICATION_PORT", "8003")),
    }

    # Chat
    CHAT = {
        "host": os.getenv("CHAT_HOST", "0.0.0.0"),
        "port": int(os.getenv("CHAT_PORT", "8004")),
    }

    # Enriquecimiento
    ENRICHMENT = {
        "host": os.getenv("ENRICHMENT_HOST", "0.0.0.0"),
        "port": int(os.getenv("ENRICHMENT_PORT", "8005")),
    }

    # Generación
    GENERATION = {
        "host": os.getenv("GENERATION_HOST", "0.0.0.0"),
        "port": int(os.getenv("GENERATION_PORT", "8006")),
    }


# ============================================================================
# MODELOS
# ============================================================================
class ModelsConfig:
    EMBEDDING = os.getenv("MODEL_EMBEDDING", "sentence-transformers/all-MiniLM-L6-v2")
    CLASSIFICATION = os.getenv("MODEL_CLASSIFICATION", "distilbert-base-uncased")
    CHAT = os.getenv("MODEL_CHAT", "gpt2")


# ============================================================================
# REDIS CACHE
# ============================================================================
class RedisConfig:
    HOST = os.getenv("REDIS_HOST", "localhost")
    PORT = int(os.getenv("REDIS_PORT", "6379"))
    PASSWORD = os.getenv("REDIS_PASSWORD", None)
    DB = int(os.getenv("REDIS_DB", "0"))
    ENABLED = os.getenv("REDIS_ENABLED", "true").lower() == "true"


# Exportar configuraciones principales
__all__ = [
    "DatabaseConfig",
    "IngestionConfig",
    "TCPConfig",
    "LoggingConfig",
    "EC2Config",
    "ServicesConfig",
    "ModelsConfig",
    "RedisConfig",
]

