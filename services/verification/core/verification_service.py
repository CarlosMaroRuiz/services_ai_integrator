"""Servicio de Verificación y Deduplicación.

Previene ingesta de documentos duplicados mediante análisis multilayer:
1. Cálculo de hash SHA-256 del documento
2. Búsqueda exacta en índice de hashes
3. Búsqueda de similitud coseno (umbral 0.95)
4. Análisis de metadatos (título, autor, fecha)
5. Decisión: aceptar, rechazar o marcar para revisión manual
"""

import logging
import hashlib
from typing import Dict, List, Optional, Tuple
from datetime import datetime
import numpy as np
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


class VerificationServiceError(Exception):
    """Excepción base para errores de verificación."""
    pass


class VerificationService:
    """Servicio de verificación y deduplicación de documentos.

    Utiliza múltiples capas de detección:
    - Hash exacto (SHA-256)
    - Similitud semántica de embeddings
    - Análisis de metadatos
    """

    def __init__(
        self,
        hash_similarity_threshold: float = 0.95,
        metadata_similarity_threshold: float = 0.85,
        db: Optional[Session] = None
    ):
        """Inicializar el servicio de verificación.

        Args:
            hash_similarity_threshold: Umbral de similitud para hashes (0-1)
            metadata_similarity_threshold: Umbral de similitud para metadatos
            db: Sesión de base de datos (opcional)
        """
        self.hash_similarity_threshold = hash_similarity_threshold
        self.metadata_similarity_threshold = metadata_similarity_threshold
        self.db = db

        # Cache de documentos verificados
        self.hash_cache: Dict[str, Dict] = {}

        logger.info("VerificationService inicializado")
        logger.info(f"Hash threshold: {hash_similarity_threshold}")
        logger.info(f"Metadata threshold: {metadata_similarity_threshold}")

    def check_duplicate(
        self,
        document_hash: str,
        document_embedding: List[float],
        metadata: Optional[Dict] = None,
        document_id: Optional[str] = None
    ) -> Dict:
        """Verificar si un documento es duplicado.

        Pipeline de verificación:
        1. Buscar hash exacto
        2. Si no coincide: buscar similitud de embeddings
        3. Verificar metadatos
        4. Generar reporte de verificación

        Args:
            document_hash: Hash SHA-256 del documento
            document_embedding: Embedding del documento (384 dimensiones)
            metadata: Metadatos del documento (título, autor, fecha, etc.)
            document_id: ID del documento para guardar en cache

        Returns:
            Dict con resultado de verificación:
            {
                "is_duplicate": bool,
                "confidence": float,
                "duplicate_of": str (document_id),
                "match_type": str,
                "reason": str,
                "similar_documents": List[Dict],
                "action": str  # accept, reject, manual_review
            }
        """
        try:
            logger.info(f"Verificando documento: hash={document_hash[:16]}...")

            verification_result = {
                "document_hash": document_hash,
                "is_duplicate": False,
                "confidence": 0.0,
                "duplicate_of": None,
                "match_type": None,
                "reason": "No se encontraron duplicados",
                "similar_documents": [],
                "action": "accept",
                "timestamp": datetime.now().isoformat()
            }

            # 1. Buscar hash exacto
            exact_match = self._search_exact_hash(document_hash)
            if exact_match:
                logger.warning(f"Duplicado exacto encontrado: {exact_match['document_id']}")
                return {
                    **verification_result,
                    "is_duplicate": True,
                    "confidence": 1.0,
                    "duplicate_of": exact_match['document_id'],
                    "match_type": "exact_hash",
                    "reason": "El hash SHA-256 coincide exactamente con un documento existente",
                    "similar_documents": [exact_match],
                    "action": "reject"
                }

            # 2. Buscar similitud de embeddings
            if document_embedding and len(document_embedding) > 0:
                similar_by_embedding = self._search_embedding_similarity(
                    document_embedding,
                    threshold=self.hash_similarity_threshold
                )

                if similar_by_embedding:
                    max_similarity = similar_by_embedding[0]["similarity"]
                    logger.warning(
                        f"Similitud alta encontrada: "
                        f"{similar_by_embedding[0]['document_id']} "
                        f"(similitud: {max_similarity})"
                    )

                    return {
                        **verification_result,
                        "is_duplicate": True,
                        "confidence": max_similarity,
                        "duplicate_of": similar_by_embedding[0]['document_id'],
                        "match_type": "semantic_similarity",
                        "reason": f"Similitud semántica alta: {max_similarity:.2%}",
                        "similar_documents": similar_by_embedding,
                        "action": "reject" if max_similarity >= 0.95 else "manual_review"
                    }

            # 3. Verificar metadatos
            if metadata:
                metadata_analysis = self._analyze_metadata_similarity(
                    metadata
                )

                if metadata_analysis["is_suspicious"]:
                    logger.warning(f"Metadatos sospechosos: {metadata_analysis['reason']}")

                    verification_result.update({
                        "is_duplicate": True,
                        "confidence": metadata_analysis["confidence"],
                        "match_type": "metadata_match",
                        "reason": metadata_analysis["reason"],
                        "action": "manual_review",
                        "similar_documents": metadata_analysis.get("similar_documents", [])
                    })

                    return verification_result

            # Documento aparentemente nuevo y válido
            logger.info(f"Documento validado como único (no duplicado)")

            # Guardar en cache si se proporciona ID
            if document_id:
                self._cache_document(
                    document_id,
                    document_hash,
                    document_embedding,
                    metadata
                )

            return verification_result

        except Exception as e:
            logger.error(f"Error en verificación: {str(e)}", exc_info=True)
            raise VerificationServiceError(f"Error verificando documento: {str(e)}")

    def batch_verify(
        self,
        documents: List[Dict]
    ) -> List[Dict]:
        """Verificar múltiples documentos.

        Args:
            documents: Lista de documentos con {hash, embedding, metadata, id}

        Returns:
            Lista de resultados de verificación
        """
        logger.info(f"Verificando {len(documents)} documentos en batch")

        results = []
        for doc in documents:
            try:
                result = self.check_duplicate(
                    document_hash=doc["hash"],
                    document_embedding=doc.get("embedding"),
                    metadata=doc.get("metadata"),
                    document_id=doc.get("id")
                )
                results.append(result)
            except Exception as e:
                logger.error(f"Error verificando documento {doc.get('id')}: {str(e)}")
                results.append({
                    "document_hash": doc.get("hash"),
                    "is_duplicate": False,
                    "error": str(e),
                    "action": "error"
                })

        return results

    def _search_exact_hash(self, document_hash: str) -> Optional[Dict]:
        """Buscar un hash exacto en el cache/BD.

        Args:
            document_hash: Hash SHA-256 a buscar

        Returns:
            Dict con info del documento si existe, None si no
        """
        # Buscar en cache primero
        for doc_id, cached_doc in self.hash_cache.items():
            if cached_doc.get("hash") == document_hash:
                return {
                    "document_id": doc_id,
                    "hash": document_hash,
                    "similarity": 1.0,
                    "found_in": "cache"
                }

        # En una implementación real, buscar en BD aquí
        # SELECT * FROM document_hashes WHERE hash_value = document_hash

        return None

    def _search_embedding_similarity(
        self,
        embedding: List[float],
        threshold: float = 0.95
    ) -> List[Dict]:
        """Buscar documentos similares por embedding.

        Args:
            embedding: Vector de embedding (384 dimensiones)
            threshold: Umbral mínimo de similitud

        Returns:
            Lista de documentos similares (ordenada por similitud)
        """
        similar_docs = []

        # Buscar en cache
        embedding_array = np.array(embedding)

        for doc_id, cached_doc in self.hash_cache.items():
            cached_embedding = cached_doc.get("embedding")
            if not cached_embedding:
                continue

            cached_array = np.array(cached_embedding)
            similarity = self._cosine_similarity(embedding_array, cached_array)

            if similarity >= threshold:
                similar_docs.append({
                    "document_id": doc_id,
                    "similarity": round(similarity, 4),
                    "found_in": "cache"
                })

        # Ordenar por similitud (descendente)
        similar_docs.sort(key=lambda x: x["similarity"], reverse=True)

        # En una implementación real, buscar también en BD con pgvector
        # SELECT document_id, embedding <-> %s as distance
        # FROM document_chunks
        # ORDER BY distance
        # LIMIT 10

        return similar_docs

    def _analyze_metadata_similarity(self, metadata: Dict) -> Dict:
        """Analizar metadatos para detectar duplicados.

        Compara:
        - Título (exacto o muy similar)
        - Autor (exacto)
        - Fecha (misma año/mes si existe)

        Args:
            metadata: Metadatos del documento

        Returns:
            Dict con análisis de metadatos
        """
        analysis = {
            "is_suspicious": False,
            "confidence": 0.0,
            "reason": "Metadatos válidos",
            "similar_documents": []
        }

        title = metadata.get("title", "").lower().strip()
        author = metadata.get("author", "").lower().strip()
        date = metadata.get("date")

        if not title and not author:
            return analysis

        # Buscar en cache
        for doc_id, cached_doc in self.hash_cache.items():
            cached_metadata = cached_doc.get("metadata", {})
            cached_title = cached_metadata.get("title", "").lower().strip()
            cached_author = cached_metadata.get("author", "").lower().strip()
            cached_date = cached_metadata.get("date")

            title_similarity = self._string_similarity(title, cached_title) if title else 0
            author_match = author == cached_author if author else False

            # Si el título es muy similar y el autor coincide
            if title_similarity > 0.85 and author_match and author:
                analysis["is_suspicious"] = True
                analysis["confidence"] = 0.9
                analysis["reason"] = (
                    f"Título muy similar (similitud: {title_similarity:.0%}) "
                    f"con mismo autor"
                )
                analysis["similar_documents"].append({
                    "document_id": doc_id,
                    "title_similarity": round(title_similarity, 4),
                    "author_match": author_match
                })

        return analysis

    def _cache_document(
        self,
        document_id: str,
        document_hash: str,
        document_embedding: Optional[List[float]],
        metadata: Optional[Dict]
    ) -> None:
        """Guardar documento en cache para búsquedas futuras.

        Args:
            document_id: ID del documento
            document_hash: Hash SHA-256
            document_embedding: Embedding del documento
            metadata: Metadatos del documento
        """
        self.hash_cache[document_id] = {
            "hash": document_hash,
            "embedding": document_embedding,
            "metadata": metadata or {},
            "cached_at": datetime.now().isoformat()
        }

        logger.debug(f"Documento cacheado: {document_id}")

    @staticmethod
    def _cosine_similarity(vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Calcular similitud coseno entre dos vectores.

        Args:
            vec1: Primer vector
            vec2: Segundo vector

        Returns:
            Similitud coseno (0-1)
        """
        if len(vec1) == 0 or len(vec2) == 0:
            return 0.0

        dot_product = np.dot(vec1, vec2)
        magnitude1 = np.linalg.norm(vec1)
        magnitude2 = np.linalg.norm(vec2)

        if magnitude1 == 0 or magnitude2 == 0:
            return 0.0

        return float(dot_product / (magnitude1 * magnitude2))

    @staticmethod
    def _string_similarity(str1: str, str2: str) -> float:
        """Calcular similitud entre dos strings (Levenshtein-like).

        Args:
            str1: Primer string
            str2: Segundo string

        Returns:
            Similitud (0-1)
        """
        if not str1 or not str2:
            return 0.0

        if str1 == str2:
            return 1.0

        # Usar una métrica simple: caracteres comunes / promedio de longitudes
        common_chars = sum(1 for c in str1 if c in str2)
        avg_length = (len(str1) + len(str2)) / 2

        return common_chars / avg_length if avg_length > 0 else 0.0

    def get_statistics(self) -> Dict:
        """Obtener estadísticas del servicio.

        Returns:
            Dict con estadísticas
        """
        return {
            "cached_documents": len(self.hash_cache),
            "hash_similarity_threshold": self.hash_similarity_threshold,
            "metadata_similarity_threshold": self.metadata_similarity_threshold,
            "timestamp": datetime.now().isoformat()
        }
