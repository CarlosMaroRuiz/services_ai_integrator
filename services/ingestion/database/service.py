"""Servicio de base de datos para operaciones de ingesta."""

import logging
import uuid
from typing import Optional, List, Dict, Any
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import func, desc

from .models import Document, DocumentChunk, DocumentHash, IngestionJob, IngestionStatistics

logger = logging.getLogger(__name__)


class DatabaseService:
    """Servicio para operaciones de base de datos."""

    @staticmethod
    def save_document(
        db: Session,
        filename: str,
        file_type: str,
        file_size: int,
        original_hash: str,
        user_id: Optional[str] = None,
        job_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Document:
        """Guardar un documento en la base de datos.

        Args:
            db: Sesión de base de datos
            filename: Nombre del archivo
            file_type: Tipo de archivo (pdf, docx, txt)
            file_size: Tamaño del archivo en bytes
            original_hash: Hash SHA-256 del documento
            user_id: ID del usuario (opcional)
            job_id: ID del job (opcional)
            metadata: Metadatos adicionales (opcional)

        Returns:
            Objeto Document guardado

        Raises:
            ValueError: Si el hash ya existe (documento duplicado)
        """
        # Verificar duplicado
        existing = db.query(Document).filter_by(original_hash=original_hash).first()
        if existing:
            raise ValueError(f"Documento duplicado detectado: {original_hash}")

        document = Document(
            filename=filename,
            file_type=file_type,
            file_size=file_size,
            original_hash=original_hash,
            user_id=user_id,
            job_id=job_id,
            doc_metadata=metadata or {},
            status="completed"
        )

        db.add(document)
        db.commit()
        db.refresh(document)

        logger.info(f"Documento guardado: {document.id} ({filename})")
        return document

    @staticmethod
    def save_chunk(
        db: Session,
        document_id: uuid.UUID,
        chunk_index: int,
        content: str,
        tokens: int,
        embedding: List[float],
        chunk_hash: str
    ) -> DocumentChunk:
        """Guardar un chunk de documento.

        Args:
            db: Sesión de base de datos
            document_id: ID del documento
            chunk_index: Índice del chunk
            content: Contenido del chunk
            tokens: Cantidad de tokens
            embedding: Vector de embedding (384 dimensiones)
            chunk_hash: Hash SHA-256 del chunk

        Returns:
            Objeto DocumentChunk guardado
        """
        chunk = DocumentChunk(
            document_id=document_id,
            chunk_index=chunk_index,
            content=content,
            tokens=tokens,
            embedding=embedding,
            chunk_hash=chunk_hash
        )

        db.add(chunk)
        db.commit()
        db.refresh(chunk)

        logger.debug(f"Chunk guardado: {chunk.id} (índice {chunk_index})")
        return chunk

    @staticmethod
    def save_hash(
        db: Session,
        document_id: uuid.UUID,
        hash_value: str,
        hash_type: str = "sha256"
    ) -> DocumentHash:
        """Guardar un hash para deduplicación.

        Args:
            db: Sesión de base de datos
            document_id: ID del documento
            hash_value: Valor del hash
            hash_type: Tipo de hash (sha256, md5, etc)

        Returns:
            Objeto DocumentHash guardado
        """
        doc_hash = DocumentHash(
            document_id=document_id,
            hash_value=hash_value,
            hash_type=hash_type
        )

        db.add(doc_hash)
        db.commit()
        db.refresh(doc_hash)

        logger.debug(f"Hash guardado: {hash_value[:16]}...")
        return doc_hash

    @staticmethod
    def get_document_by_id(db: Session, document_id: uuid.UUID) -> Optional[Document]:
        """Obtener documento por ID.

        Args:
            db: Sesión de base de datos
            document_id: ID del documento

        Returns:
            Documento encontrado o None
        """
        return db.query(Document).filter_by(id=document_id).first()

    @staticmethod
    def get_document_by_hash(db: Session, hash_value: str) -> Optional[Document]:
        """Obtener documento por hash.

        Args:
            db: Sesión de base de datos
            hash_value: Hash SHA-256

        Returns:
            Documento encontrado o None
        """
        doc_hash = db.query(DocumentHash).filter_by(hash_value=hash_value).first()
        if doc_hash:
            return db.query(Document).filter_by(id=doc_hash.document_id).first()
        return None

    @staticmethod
    def get_chunks_by_document(
        db: Session,
        document_id: uuid.UUID,
        limit: Optional[int] = None
    ) -> List[DocumentChunk]:
        """Obtener chunks de un documento.

        Args:
            db: Sesión de base de datos
            document_id: ID del documento
            limit: Límite de resultados (opcional)

        Returns:
            Lista de chunks
        """
        query = db.query(DocumentChunk).filter_by(document_id=document_id).order_by(
            DocumentChunk.chunk_index
        )

        if limit:
            query = query.limit(limit)

        return query.all()

    @staticmethod
    def search_by_similarity(
        db: Session,
        embedding: List[float],
        limit: int = 10,
        threshold: float = 0.5
    ) -> List[Dict[str, Any]]:
        """Buscar chunks similares por embedding.

        Args:
            db: Sesión de base de datos
            embedding: Vector de embedding (384 dimensiones)
            limit: Número máximo de resultados
            threshold: Umbral de similitud (0-1)

        Returns:
            Lista de chunks similares con sus documentos
        """
        # Usar la búsqueda de pgvector con operador <->
        from sqlalchemy import text

        query = text("""
            SELECT
                dc.id,
                dc.document_id,
                dc.chunk_index,
                dc.content,
                dc.tokens,
                1 - (dc.embedding <-> :embedding) as similarity,
                d.filename,
                d.file_type
            FROM document_chunks dc
            JOIN documents d ON dc.document_id = d.id
            WHERE 1 - (dc.embedding <-> :embedding) > :threshold
            ORDER BY dc.embedding <-> :embedding
            LIMIT :limit
        """)

        results = db.execute(
            query,
            {
                "embedding": embedding,
                "threshold": threshold,
                "limit": limit
            }
        ).fetchall()

        return [
            {
                "chunk_id": str(r[0]),
                "document_id": str(r[1]),
                "chunk_index": r[2],
                "content": r[3],
                "tokens": r[4],
                "similarity": float(r[5]),
                "filename": r[6],
                "file_type": r[7]
            }
            for r in results
        ]

    @staticmethod
    def create_job(
        db: Session,
        job_id: str,
        document_id: Optional[uuid.UUID] = None
    ) -> IngestionJob:
        """Crear un job de ingesta.

        Args:
            db: Sesión de base de datos
            job_id: ID del job
            document_id: ID del documento (opcional)

        Returns:
            Objeto IngestionJob creado
        """
        job = IngestionJob(
            id=job_id,
            document_id=document_id,
            status="pending"
        )

        db.add(job)
        db.commit()
        db.refresh(job)

        logger.debug(f"Job creado: {job_id}")
        return job

    @staticmethod
    def update_job(
        db: Session,
        job_id: str,
        status: str,
        progress_percent: int = 0,
        chunks_count: int = 0,
        total_tokens: int = 0,
        processing_time_ms: float = 0.0,
        error_message: Optional[str] = None
    ) -> Optional[IngestionJob]:
        """Actualizar estado de un job.

        Args:
            db: Sesión de base de datos
            job_id: ID del job
            status: Nuevo estado
            progress_percent: Porcentaje de progreso (0-100)
            chunks_count: Cantidad de chunks creados
            total_tokens: Total de tokens procesados
            processing_time_ms: Tiempo de procesamiento en ms
            error_message: Mensaje de error (si aplica)

        Returns:
            Job actualizado o None si no existe
        """
        job = db.query(IngestionJob).filter_by(id=job_id).first()

        if not job:
            logger.warning(f"Job no encontrado: {job_id}")
            return None

        job.status = status
        job.progress_percent = min(progress_percent, 100)
        job.chunks_count = chunks_count
        job.total_tokens = total_tokens
        job.processing_time_ms = processing_time_ms
        job.error_message = error_message
        job.updated_at = datetime.utcnow()

        db.commit()
        db.refresh(job)

        logger.debug(f"Job actualizado: {job_id} -> {status}")
        return job

    @staticmethod
    def get_job(db: Session, job_id: str) -> Optional[IngestionJob]:
        """Obtener estado de un job.

        Args:
            db: Sesión de base de datos
            job_id: ID del job

        Returns:
            Job encontrado o None
        """
        return db.query(IngestionJob).filter_by(id=job_id).first()

    @staticmethod
    def get_statistics(db: Session) -> Dict[str, Any]:
        """Obtener estadísticas del servicio.

        Args:
            db: Sesión de base de datos

        Returns:
            Dict con estadísticas
        """
        total_documents = db.query(func.count(Document.id)).scalar() or 0
        total_chunks = db.query(func.count(DocumentChunk.id)).scalar() or 0
        total_tokens = db.query(func.sum(DocumentChunk.tokens)).scalar() or 0
        total_jobs = db.query(func.count(IngestionJob.id)).scalar() or 0
        completed_jobs = db.query(func.count(IngestionJob.id)).filter_by(
            status="completed"
        ).scalar() or 0
        failed_jobs = db.query(func.count(IngestionJob.id)).filter_by(
            status="failed"
        ).scalar() or 0

        avg_processing_time = db.query(
            func.avg(IngestionJob.processing_time_ms)
        ).filter(IngestionJob.status == "completed").scalar() or 0.0

        return {
            "total_documents": total_documents,
            "total_chunks": total_chunks,
            "total_tokens": int(total_tokens),
            "total_jobs": total_jobs,
            "completed_jobs": completed_jobs,
            "failed_jobs": failed_jobs,
            "processing_jobs": total_jobs - completed_jobs - failed_jobs,
            "average_processing_time_ms": float(avg_processing_time),
            "timestamp": datetime.utcnow().isoformat()
        }

    @staticmethod
    def cleanup_old_jobs(db: Session, days: int = 30) -> int:
        """Limpiar jobs antiguos.

        Args:
            db: Sesión de base de datos
            days: Número de días atrás para considerar como antiguo

        Returns:
            Cantidad de jobs eliminados
        """
        from datetime import timedelta

        cutoff_date = datetime.utcnow() - timedelta(days=days)
        deleted = db.query(IngestionJob).filter(
            IngestionJob.created_at < cutoff_date
        ).delete()

        db.commit()

        if deleted > 0:
            logger.info(f"Se eliminaron {deleted} jobs antiguos (más de {days} días)")

        return deleted
