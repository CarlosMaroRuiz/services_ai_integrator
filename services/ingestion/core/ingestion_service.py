"""Servicio de Ingesta - Orquestador principal.

Coordina la extracción, chunking, embeddings y hash de documentos.
Este módulo orquesta todos los componentes core de la ingesta.
Incluye persistencia en PostgreSQL + pgvector.
"""

import logging
import time
import uuid
from typing import Dict, List, Optional, Tuple
from datetime import datetime
from pathlib import Path
from sqlalchemy.orm import Session

from .text_extractor import TextExtractor
from .text_chunker import TextChunker
from .embedding_generator import EmbeddingGenerator
from .hash_calculator import HashCalculator
from ..database.service import DatabaseService

logger = logging.getLogger(__name__)


class IngestionServiceError(Exception):
    """Excepción base para errores de ingesta."""
    pass


class IngestionService:
    """Orquestador principal del servicio de ingesta.

    Coordina:
    1. Extracción de texto
    2. Chunking inteligente
    3. Generación de embeddings
    4. Cálculo de hashes
    5. Almacenamiento de metadatos en PostgreSQL + pgvector
    """

    def __init__(
        self,
        chunk_size: int = 512,
        chunk_overlap: int = 100,
        embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2",
        db: Optional[Session] = None
    ):
        """Inicializar el servicio de ingesta.

        Args:
            chunk_size: Tamaño de chunks en tokens
            chunk_overlap: Superposición entre chunks
            embedding_model: Modelo de embeddings a usar
            db: Sesión de base de datos (opcional)
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.db = db

        # Inicializar componentes core
        self.text_extractor = TextExtractor()
        self.text_chunker = TextChunker(chunk_size, chunk_overlap)
        self.embedding_generator = EmbeddingGenerator(embedding_model)
        self.hash_calculator = HashCalculator()

        # Cache de documentos procesados (fallback si no hay BD)
        self.job_cache: Dict[str, Dict] = {}

        logger.info("IngestionService inicializado")
        logger.info(f"Chunk size: {chunk_size}, overlap: {chunk_overlap}")
        if db:
            logger.info("Base de datos conectada")

    def process_document(
        self,
        file_path: str,
        file_type: str,
        job_id: Optional[str] = None,
        metadata: Optional[Dict] = None,
        user_id: Optional[str] = None
    ) -> Dict:
        """Procesar un documento completo.

        Pipeline:
        1. Extraer texto
        2. Dividir en chunks
        3. Generar embeddings
        4. Calcular hashes
        5. Guardar en PostgreSQL + pgvector (si BD disponible)
        6. Retornar resultados

        Args:
            file_path: Ruta al archivo
            file_type: Tipo de archivo (pdf, docx, txt)
            job_id: ID del job (se genera si no se proporciona)
            metadata: Metadatos adicionales del documento
            user_id: ID del usuario (opcional)

        Returns:
            Dict con resultados de la ingesta

        Raises:
            IngestionServiceError: Si hay error en el proceso
        """
        job_id = job_id or str(uuid.uuid4())
        start_time = time.time()
        document_id = None

        try:
            logger.info(f"[{job_id}] Iniciando ingesta de {file_path}")

            # Crear job en BD si está disponible
            if self.db:
                DatabaseService.create_job(self.db, job_id)

            # 1. Validar archivo
            self._validate_file(file_path, file_type)
            logger.debug(f"[{job_id}] Validación completada")

            # 2. Extraer texto
            logger.info(f"[{job_id}] Extrayendo texto...")
            text = self.text_extractor.extract(file_path, file_type)

            if not text or len(text.strip()) == 0:
                raise IngestionServiceError("Documento vacío después de extracción")

            logger.info(f"[{job_id}] Texto extraído: {len(text)} caracteres")

            # 3. Calcular hash del documento original
            document_hash = self.hash_calculator.calculate_sha256(text)
            logger.debug(f"[{job_id}] Hash SHA-256: {document_hash[:16]}...")

            # 4. Dividir en chunks
            logger.info(f"[{job_id}] Dividiendo en chunks...")
            chunks = self.text_chunker.chunk(text)
            logger.info(f"[{job_id}] Chunks creados: {len(chunks)}")

            # 5. Generar embeddings para cada chunk
            logger.info(f"[{job_id}] Generando embeddings ({len(chunks)} chunks)...")
            chunks_with_embeddings = self._generate_chunk_embeddings(chunks)

            # 6. Calcular estadísticas
            total_tokens = sum(
                self.text_chunker.count_tokens(chunk["content"])
                for chunk in chunks_with_embeddings
            )

            # 7. Guardar en base de datos si está disponible
            if self.db:
                document_id = self._save_to_database(
                    file_path, file_type, document_hash,
                    chunks_with_embeddings, job_id, user_id, metadata
                )
                logger.info(f"[{job_id}] Documento guardado en BD: {document_id}")
            else:
                document_id = str(uuid.uuid4())
                logger.debug(f"[{job_id}] BD no disponible, usando ID en memoria")

            # 8. Crear respuesta
            processing_time_ms = (time.time() - start_time) * 1000

            result = {
                "job_id": job_id,
                "document_id": str(document_id),
                "status": "completed",
                "chunks": chunks_with_embeddings,
                "chunks_count": len(chunks_with_embeddings),
                "total_tokens": total_tokens,
                "embedding_dimension": self.embedding_generator.embedding_dim,
                "document_hash": document_hash,
                "document_hash_algorithm": "sha256",
                "processing_time_ms": round(processing_time_ms, 2),
                "timestamp": datetime.now().isoformat(),
                "metadata": metadata or {},
                "saved_to_database": self.db is not None
            }

            # Guardar en cache también
            self.job_cache[job_id] = result

            # Actualizar job en BD
            if self.db:
                DatabaseService.update_job(
                    self.db, job_id,
                    status="completed",
                    chunks_count=len(chunks_with_embeddings),
                    total_tokens=total_tokens,
                    processing_time_ms=processing_time_ms
                )

            logger.info(
                f"[{job_id}] Ingesta completada: "
                f"{len(chunks_with_embeddings)} chunks, "
                f"{total_tokens} tokens, "
                f"{processing_time_ms:.2f}ms"
            )

            return result

        except IngestionServiceError as e:
            logger.error(f"[{job_id}] Error en ingesta: {str(e)}")
            cache_entry = {
                "job_id": job_id,
                "status": "failed",
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }
            self.job_cache[job_id] = cache_entry

            # Actualizar BD si está disponible
            if self.db:
                DatabaseService.update_job(
                    self.db, job_id,
                    status="failed",
                    error_message=str(e)
                )

            raise

        except Exception as e:
            logger.error(f"[{job_id}] Error inesperado: {str(e)}", exc_info=True)
            cache_entry = {
                "job_id": job_id,
                "status": "failed",
                "error": f"Error inesperado: {str(e)}",
                "timestamp": datetime.now().isoformat()
            }
            self.job_cache[job_id] = cache_entry

            # Actualizar BD si está disponible
            if self.db:
                DatabaseService.update_job(
                    self.db, job_id,
                    status="failed",
                    error_message=f"Error inesperado: {str(e)}"
                )

            raise IngestionServiceError(f"Error procesando documento: {str(e)}")

    def process_document_async(
        self,
        file_path: str,
        file_type: str,
        job_id: Optional[str] = None,
        metadata: Optional[Dict] = None
    ) -> str:
        """Procesar documento de forma asíncrona (retorna job_id inmediatamente).

        Args:
            file_path: Ruta al archivo
            file_type: Tipo de archivo
            job_id: ID del job
            metadata: Metadatos adicionales

        Returns:
            Job ID para tracking
        """
        job_id = job_id or str(uuid.uuid4())

        # Marcar como pending
        self.job_cache[job_id] = {
            "job_id": job_id,
            "status": "pending",
            "progress_percent": 0,
            "message": "Job pendiente de procesamiento",
            "timestamp": datetime.now().isoformat()
        }

        # En una implementación real, esto se ejecutaría en un worker/celery
        try:
            self.process_document(file_path, file_type, job_id, metadata)
        except Exception as e:
            logger.error(f"[{job_id}] Error en procesamiento asíncrono: {str(e)}")

        return job_id

    def get_job_status(self, job_id: str) -> Dict:
        """Obtener estado de un job.

        Args:
            job_id: ID del job

        Returns:
            Dict con estado del job
        """
        if job_id not in self.job_cache:
            return {
                "job_id": job_id,
                "status": "not_found",
                "message": "Job no encontrado"
            }

        job_data = self.job_cache[job_id]
        status = job_data.get("status", "unknown")

        response = {
            "job_id": job_id,
            "status": status,
            "timestamp": job_data.get("timestamp")
        }

        if status == "completed":
            response.update({
                "document_id": job_data.get("document_id"),
                "chunks_count": job_data.get("chunks_count", 0),
                "total_tokens": job_data.get("total_tokens", 0),
                "processing_time_ms": job_data.get("processing_time_ms", 0)
            })
        elif status == "failed":
            response["error"] = job_data.get("error")

        return response

    def detect_duplicates(
        self,
        text: str,
        similarity_threshold: float = 0.95
    ) -> List[Dict]:
        """Detectar documentos duplicados basados en similitud.

        Args:
            text: Texto a comparar
            similarity_threshold: Umbral de similitud (0-1)

        Returns:
            Lista de documentos similares encontrados
        """
        similar_docs = []

        # Calcular embedding del texto de entrada
        text_embedding = self.embedding_generator.generate(text)

        # Comparar con documentos en cache
        for job_id, job_data in self.job_cache.items():
            if job_data.get("status") != "completed":
                continue

            # Comparar hash exacto primero (más rápido)
            stored_hash = job_data.get("document_hash")
            text_hash = self.hash_calculator.calculate_sha256(text)

            if text_hash == stored_hash:
                similar_docs.append({
                    "document_id": job_data.get("document_id"),
                    "job_id": job_id,
                    "similarity": 1.0,
                    "match_type": "exact_hash"
                })
                continue

            # Comparar embeddings (más flexible)
            for chunk in job_data.get("chunks", []):
                chunk_embedding = chunk.get("embedding")
                if not chunk_embedding:
                    continue

                similarity = self._cosine_similarity(
                    text_embedding,
                    chunk_embedding
                )

                if similarity >= similarity_threshold:
                    similar_docs.append({
                        "document_id": job_data.get("document_id"),
                        "job_id": job_id,
                        "chunk_index": chunk.get("chunk_index"),
                        "similarity": round(similarity, 4),
                        "match_type": "semantic_similarity"
                    })

        return similar_docs

    def _save_to_database(
        self,
        file_path: str,
        file_type: str,
        document_hash: str,
        chunks_with_embeddings: List[Dict],
        job_id: str,
        user_id: Optional[str] = None,
        metadata: Optional[Dict] = None
    ) -> str:
        """Guardar documento y chunks en la base de datos.

        Args:
            file_path: Ruta al archivo
            file_type: Tipo de archivo
            document_hash: Hash SHA-256 del documento
            chunks_with_embeddings: Lista de chunks con embeddings
            job_id: ID del job
            user_id: ID del usuario (opcional)
            metadata: Metadatos adicionales (opcional)

        Returns:
            ID del documento guardado

        Raises:
            IngestionServiceError: Si hay error al guardar
        """
        try:
            # Obtener información del archivo desde metadata si está disponible
            path = Path(file_path)
            filename = path.name
            
            # Intentar obtener file_size de metadata primero, o del archivo si aún existe
            if metadata and "file_size" in metadata:
                file_size = metadata["file_size"]
            else:
                try:
                    file_size = path.stat().st_size
                except (FileNotFoundError, OSError):
                    # Si el archivo ya no existe, usar un valor por defecto
                    logger.warning(f"[{job_id}] No se pudo obtener tamaño del archivo, usando 0")
                    file_size = 0

            # Guardar documento
            document = DatabaseService.save_document(
                db=self.db,
                filename=filename,
                file_type=file_type,
                file_size=file_size,
                original_hash=document_hash,
                user_id=user_id,
                job_id=job_id,
                metadata=metadata or {}
            )

            # Guardar chunks con embeddings
            for chunk_data in chunks_with_embeddings:
                DatabaseService.save_chunk(
                    db=self.db,
                    document_id=document.id,
                    chunk_index=chunk_data["chunk_index"],
                    content=chunk_data["content"],
                    tokens=chunk_data["tokens"],
                    embedding=chunk_data["embedding"],
                    chunk_hash=chunk_data["hash"]
                )

            # Guardar hash para deduplicación
            DatabaseService.save_hash(
                db=self.db,
                document_id=document.id,
                hash_value=document_hash,
                hash_type="sha256"
            )

            logger.info(f"[{job_id}] {len(chunks_with_embeddings)} chunks guardados en BD")
            return str(document.id)

        except ValueError as e:
            # Duplicado detectado
            logger.warning(f"[{job_id}] Documento duplicado: {str(e)}")
            raise IngestionServiceError(f"Documento duplicado: {str(e)}")
        except Exception as e:
            logger.error(f"[{job_id}] Error guardando en BD: {str(e)}", exc_info=True)
            raise IngestionServiceError(f"Error guardando en base de datos: {str(e)}")

    def _validate_file(self, file_path: str, file_type: str) -> None:
        """Validar que el archivo existe y es del tipo correcto.

        Args:
            file_path: Ruta al archivo
            file_type: Tipo de archivo esperado

        Raises:
            IngestionServiceError: Si la validación falla
        """
        path = Path(file_path)

        if not path.exists():
            raise IngestionServiceError(f"Archivo no existe: {file_path}")

        if not path.is_file():
            raise IngestionServiceError(f"No es un archivo: {file_path}")

        # Validar extensión
        valid_extensions = {
            "pdf": [".pdf"],
            "docx": [".docx"],
            "txt": [".txt"]
        }

        if file_type not in valid_extensions:
            raise IngestionServiceError(f"Tipo de archivo inválido: {file_type}")

        if path.suffix.lower() not in valid_extensions[file_type]:
            raise IngestionServiceError(
                f"Extensión no coincide con tipo: "
                f"{path.suffix} != {valid_extensions[file_type]}"
            )

        # Validar tamaño (máximo 50MB)
        max_size_bytes = 50 * 1024 * 1024
        if path.stat().st_size > max_size_bytes:
            raise IngestionServiceError(
                f"Archivo muy grande: {path.stat().st_size} bytes "
                f"(máximo {max_size_bytes} bytes)"
            )

    def _generate_chunk_embeddings(
        self,
        chunks: List[str]
    ) -> List[Dict]:
        """Generar embeddings para cada chunk.

        Args:
            chunks: Lista de chunks de texto

        Returns:
            Lista de chunks con embeddings
        """
        chunks_with_embeddings = []

        # Generar embeddings en batch para mayor eficiencia
        embeddings = self.embedding_generator.generate_batch(chunks)

        for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
            chunk_tokens = self.text_chunker.count_tokens(chunk)

            chunks_with_embeddings.append({
                "chunk_index": i,
                "content": chunk,
                "tokens": chunk_tokens,
                "embedding": embedding,
                "hash": self.hash_calculator.calculate_sha256(chunk)
            })

        return chunks_with_embeddings

    @staticmethod
    def _cosine_similarity(vec1: List[float], vec2: List[float]) -> float:
        """Calcular similitud coseno entre dos vectores.

        Args:
            vec1: Primer vector
            vec2: Segundo vector

        Returns:
            Similitud coseno (0-1)
        """
        import math

        if not vec1 or not vec2:
            return 0.0

        dot_product = sum(a * b for a, b in zip(vec1, vec2))
        magnitude1 = math.sqrt(sum(a ** 2 for a in vec1))
        magnitude2 = math.sqrt(sum(b ** 2 for b in vec2))

        if magnitude1 == 0 or magnitude2 == 0:
            return 0.0

        return dot_product / (magnitude1 * magnitude2)

    def get_statistics(self) -> Dict:
        """Obtener estadísticas del servicio.

        Returns:
            Dict con estadísticas
        """
        total_jobs = len(self.job_cache)
        completed = sum(
            1 for job in self.job_cache.values()
            if job.get("status") == "completed"
        )
        failed = sum(
            1 for job in self.job_cache.values()
            if job.get("status") == "failed"
        )

        total_chunks = sum(
            job.get("chunks_count", 0)
            for job in self.job_cache.values()
            if job.get("status") == "completed"
        )

        total_tokens = sum(
            job.get("total_tokens", 0)
            for job in self.job_cache.values()
            if job.get("status") == "completed"
        )

        return {
            "total_jobs": total_jobs,
            "completed": completed,
            "failed": failed,
            "processing": total_jobs - completed - failed,
            "total_chunks": total_chunks,
            "total_tokens": total_tokens,
            "embedding_dimension": self.embedding_generator.embedding_dim,
            "timestamp": datetime.now().isoformat()
        }
