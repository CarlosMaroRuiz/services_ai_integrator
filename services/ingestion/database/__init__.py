"""Módulo de base de datos para el servicio de Ingesta."""

from .connection import get_db, engine, SessionLocal, init_db, health_check, drop_all_tables
from .models import Base, Document, DocumentChunk, DocumentHash, IngestionJob, IngestionStatistics
from .service import DatabaseService

__all__ = [
    "get_db",
    "engine",
    "SessionLocal",
    "init_db",
    "health_check",
    "drop_all_tables",
    "Base",
    "Document",
    "DocumentChunk",
    "DocumentHash",
    "IngestionJob",
    "IngestionStatistics",
    "DatabaseService",
]
