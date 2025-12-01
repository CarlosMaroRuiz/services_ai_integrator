"""Conexión a base de datos PostgreSQL con soporte para pgvector."""

import os
import logging
import sys
from pathlib import Path
from typing import Generator, Optional
from sqlalchemy import create_engine, text, event
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import QueuePool
from pgvector.sqlalchemy import Vector

from .models import Base

logger = logging.getLogger(__name__)

# Importar configuración centralizada
try:
    from config import DatabaseConfig
    DATABASE_URL = DatabaseConfig.url
    db_config = DatabaseConfig
except ImportError:
    # Fallback si config.py no está disponible (usar variables de ambiente)
    DB_HOST = os.getenv("DB_HOST", "3.218.71.3")
    DB_PORT = os.getenv("DB_PORT", "5432")
    DB_NAME = os.getenv("DB_NAME", "core_ia")
    DB_USER = os.getenv("DB_USER", "ia_user")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "Secure_IA_Password_2024!")
    DATABASE_URL = f"postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

    # Crear objeto config fake
    class DatabaseConfig:
        HOST = DB_HOST
        PORT = DB_PORT
        NAME = DB_NAME
        USER = DB_USER
        PASSWORD = DB_PASSWORD
        POOL_SIZE = int(os.getenv("DB_POOL_SIZE", "10"))
        MAX_OVERFLOW = int(os.getenv("DB_MAX_OVERFLOW", "20"))
        ECHO = os.getenv("SQL_ECHO", "false").lower() == "true"

    db_config = DatabaseConfig

# Lazy initialization
_engine = None
_session_factory = None


def get_engine():
    """Get or create the database engine."""
    global _engine
    if _engine is None:
        _engine = create_engine(
            DATABASE_URL,
            poolclass=QueuePool,
            pool_size=10,
            max_overflow=20,
            pool_pre_ping=True,  # Test connections before using them
            echo=os.getenv("SQL_ECHO", "false").lower() == "true",
            connect_args={
                "connect_timeout": 10,
                "options": "-c statement_timeout=30000"  # 30 second statement timeout
            }
        )

        # Register event listener for pgvector
        @event.listens_for(_engine, "connect")
        def receive_connect(dbapi_conn, connection_record):
            """Enable pgvector on each connection."""
            try:
                with dbapi_conn.cursor() as cursor:
                    cursor.execute("CREATE EXTENSION IF NOT EXISTS vector")
                dbapi_conn.commit()
            except Exception as e:
                logger.debug(f"pgvector extension already enabled or error: {e}")
                try:
                    dbapi_conn.rollback()
                except:
                    pass

    return _engine


def get_session_factory():
    """Get or create the session factory."""
    global _session_factory
    if _session_factory is None:
        _session_factory = sessionmaker(autocommit=False, autoflush=False, bind=get_engine())
    return _session_factory


# Module-level exports for backward compatibility
engine = None
SessionLocal = None


def _initialize_lazy():
    """Initialize engine and session factory lazily."""
    global engine, SessionLocal
    if engine is None:
        engine = get_engine()
    if SessionLocal is None:
        SessionLocal = get_session_factory()


# Try to initialize on import, but don't fail if DB is not available
try:
    _initialize_lazy()
except Exception as e:
    logger.debug(f"Database engine initialization will be deferred: {e}")


def get_db() -> Generator[Session, None, None]:
    """Dependency injection for database session."""
    _initialize_lazy()
    db = get_session_factory()()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Initialize database with all tables and extensions.

    Raises:
        Exception: If database initialization fails
    """
    try:
        _initialize_lazy()
        eng = get_engine()

        # Enable pgvector extension
        with eng.connect() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            conn.commit()
            logger.info("✓ pgvector extension enabled")

        # Create all tables
        Base.metadata.create_all(bind=eng)
        logger.info("✓ All tables created successfully")

    except Exception as e:
        error_msg = str(e)
        logger.error(f"✗ Database initialization failed: {error_msg}")
        
        # Proporcionar información útil según el tipo de error
        if "connection refused" in error_msg.lower():
            logger.error(f"   Host: {db_config.HOST}, Port: {db_config.PORT}")
            logger.error("   Posibles causas:")
            logger.error("   1. PostgreSQL no está corriendo en el VPS")
            logger.error("   2. Firewall bloqueando el puerto")
            logger.error("   3. PostgreSQL no está escuchando en todas las interfaces")
            logger.error("   Solución: Ejecuta 'python diagnose_postgres.py' o 'python fix_postgres_vps.py'")
        elif "authentication failed" in error_msg.lower() or "password" in error_msg.lower():
            logger.error("   Posible causa: Credenciales incorrectas")
            logger.error(f"   Verifica DB_USER y DB_PASSWORD en .env")
        elif "database" in error_msg.lower() and "does not exist" in error_msg.lower():
            logger.error(f"   Posible causa: Base de datos '{db_config.NAME}' no existe")
            logger.error("   Solución: Crea la base de datos en el VPS")
        
        raise


def health_check() -> bool:
    """Check database connectivity.

    Returns:
        True if database is accessible, False otherwise
    """
    try:
        _initialize_lazy()
        eng = get_engine()
        with eng.connect() as conn:
            conn.execute(text("SELECT 1"))
        logger.debug("✓ Database health check passed")
        return True
    except Exception as e:
        error_msg = str(e)
        logger.debug(f"✗ Database health check failed: {error_msg}")
        return False


def drop_all_tables() -> None:
    """Drop all tables (use with caution - development only)."""
    try:
        _initialize_lazy()
        eng = get_engine()
        Base.metadata.drop_all(bind=eng)
        logger.warning("⚠ All tables dropped")
    except Exception as e:
        logger.error(f"✗ Failed to drop tables: {str(e)}")
        raise
