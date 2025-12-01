"""Modelos SQLAlchemy para el servicio de Ingesta."""

from sqlalchemy import Column, String, Integer, Float, DateTime, ForeignKey, Index, JSON, LargeBinary, create_engine, text
from sqlalchemy.orm import relationship, declarative_base
from sqlalchemy.dialects.postgresql import UUID
from pgvector.sqlalchemy import Vector
from datetime import datetime
import uuid

Base = declarative_base()


class Document(Base):
    """Modelo para documentos ingestionados."""
    __tablename__ = "documents"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    filename = Column(String(255), nullable=False)
    file_type = Column(String(10), nullable=False)  # pdf, docx, txt
    file_size = Column(Integer, nullable=False)
    original_hash = Column(String(64), unique=True, nullable=False)  # SHA-256
    upload_date = Column(DateTime, default=datetime.utcnow, nullable=False)
    user_id = Column(String(255), nullable=True)
    job_id = Column(String(255), nullable=True)
    source = Column(String(50), default="ingestion")
    doc_metadata = Column(JSON, default=dict, nullable=False)  # Renamed: 'metadata' is reserved
    status = Column(String(20), default="completed", nullable=False)  # pending, processing, completed, failed

    # Relationships
    chunks = relationship("DocumentChunk", back_populates="document", cascade="all, delete-orphan")
    hashes = relationship("DocumentHash", back_populates="document", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Document(id={self.id}, filename={self.filename}, file_type={self.file_type})>"


class DocumentChunk(Base):
    """Modelo para chunks de documentos."""
    __tablename__ = "document_chunks"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id = Column(UUID(as_uuid=True), ForeignKey("documents.id"), nullable=False)
    chunk_index = Column(Integer, nullable=False)
    content = Column(String, nullable=False)
    tokens = Column(Integer, nullable=False)
    embedding = Column(Vector(384), nullable=False)
    chunk_hash = Column(String(64), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    document = relationship("Document", back_populates="chunks")

    # Index for vector similarity search
    __table_args__ = (
        Index("idx_chunks_embedding", "embedding", postgresql_using="ivfflat"),
        Index("idx_chunks_document_id", "document_id"),
    )

    def __repr__(self):
        return f"<DocumentChunk(id={self.id}, document_id={self.document_id}, chunk_index={self.chunk_index})>"


class DocumentHash(Base):
    """Modelo para hashes de deduplicación."""
    __tablename__ = "document_hashes"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id = Column(UUID(as_uuid=True), ForeignKey("documents.id"), nullable=False)
    hash_value = Column(String(64), unique=True, nullable=False)
    hash_type = Column(String(10), default="sha256")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    document = relationship("Document", back_populates="hashes")

    # Index for hash lookups
    __table_args__ = (
        Index("idx_hashes_hash_value", "hash_value"),
        Index("idx_hashes_document_id", "document_id"),
    )

    def __repr__(self):
        return f"<DocumentHash(id={self.id}, hash_value={self.hash_value[:16]}...)>"


class IngestionJob(Base):
    """Modelo para rastrear trabajos de ingesta."""
    __tablename__ = "ingestion_jobs"

    id = Column(String(255), primary_key=True)
    document_id = Column(UUID(as_uuid=True), ForeignKey("documents.id"), nullable=True)
    status = Column(String(20), default="pending")  # pending, processing, completed, failed
    progress_percent = Column(Integer, default=0)
    chunks_count = Column(Integer, default=0)
    total_tokens = Column(Integer, default=0)
    processing_time_ms = Column(Float, default=0.0)
    error_message = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Index for job lookups
    __table_args__ = (
        Index("idx_jobs_status", "status"),
        Index("idx_jobs_created_at", "created_at"),
    )

    def __repr__(self):
        return f"<IngestionJob(id={self.id}, status={self.status})>"


class IngestionStatistics(Base):
    """Modelo para estadísticas del servicio."""
    __tablename__ = "ingestion_statistics"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    total_documents = Column(Integer, default=0)
    total_chunks = Column(Integer, default=0)
    total_tokens = Column(Integer, default=0)
    total_embeddings_generated = Column(Integer, default=0)
    average_processing_time_ms = Column(Float, default=0.0)
    duplicates_detected = Column(Integer, default=0)
    last_updated = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<IngestionStatistics(id={self.id}, total_documents={self.total_documents})>"
