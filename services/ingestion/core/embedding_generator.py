"""Generador de embeddings usando sentence-transformers."""

from sentence_transformers import SentenceTransformer
from typing import List
import numpy as np
import logging

logger = logging.getLogger(__name__)


class EmbeddingGenerator:
    """Genera embeddings vectoriales para texto usando SBERT."""

    def __init__(
        self,
        model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    ):
        """Inicializar generador de embeddings.

        Args:
            model_name: Nombre del modelo (por defecto MiniLM-L6-v2)
                       Este modelo genera embeddings de 384 dimensiones
        """
        logger.info(f"Cargando modelo: {model_name}")

        self.model = SentenceTransformer(model_name)
        self.embedding_dim = 384  # MiniLM-L6-v2 produce 384-dim vectors

        logger.info(f"Modelo cargado. Dimensión de embeddings: {self.embedding_dim}")

    def generate(self, text: str) -> List[float]:
        """Genera embedding para un texto.

        Args:
            text: Texto para el que generar embedding

        Returns:
            Vector de embedding (lista de floats)

        Raises:
            ValueError: Si el texto está vacío
        """
        if not text or not text.strip():
            raise ValueError("El texto no puede estar vacío")

        try:
            embedding = self.model.encode(text, convert_to_numpy=True)
            return embedding.tolist()
        except Exception as e:
            logger.error(f"Error generando embedding: {str(e)}")
            raise ValueError(f"No se pudo generar embedding: {str(e)}")

    def generate_batch(self, texts: List[str]) -> List[List[float]]:
        """Genera embeddings para múltiples textos.

        Más eficiente que generar uno por uno.

        Args:
            texts: Lista de textos

        Returns:
            Lista de embeddings (listas de floats)

        Raises:
            ValueError: Si la lista está vacía
        """
        if not texts:
            raise ValueError("La lista de textos no puede estar vacía")

        logger.info(f"Generando {len(texts)} embeddings en batch")

        try:
            embeddings = self.model.encode(texts, convert_to_numpy=True)
            return [emb.tolist() for emb in embeddings]
        except Exception as e:
            logger.error(f"Error generando embeddings en batch: {str(e)}")
            raise ValueError(f"No se pudo generar embeddings: {str(e)}")

    def similarity(self, text1: str, text2: str) -> float:
        """Calcula similitud coseno entre dos textos.

        Args:
            text1: Primer texto
            text2: Segundo texto

        Returns:
            Similitud coseno (0-1)
        """
        try:
            emb1 = self.generate(text1)
            emb2 = self.generate(text2)

            arr1 = np.array(emb1)
            arr2 = np.array(emb2)

            # Similitud coseno
            similarity = np.dot(arr1, arr2) / (
                np.linalg.norm(arr1) * np.linalg.norm(arr2)
            )

            return float(similarity)
        except Exception as e:
            logger.error(f"Error calculando similitud: {str(e)}")
            raise ValueError(f"No se pudo calcular similitud: {str(e)}")

    def similarity_batch(self, texts: List[str], reference_text: str) -> List[float]:
        """Calcula similitud entre múltiples textos y un texto de referencia.

        Args:
            texts: Lista de textos a comparar
            reference_text: Texto de referencia

        Returns:
            Lista de similitudes
        """
        try:
            embeddings = self.generate_batch(texts)
            ref_embedding = np.array(self.generate(reference_text))

            similarities = []
            for emb in embeddings:
                arr = np.array(emb)
                sim = np.dot(arr, ref_embedding) / (
                    np.linalg.norm(arr) * np.linalg.norm(ref_embedding)
                )
                similarities.append(float(sim))

            return similarities
        except Exception as e:
            logger.error(f"Error calculando similitudes en batch: {str(e)}")
            raise ValueError(f"No se pudo calcular similitudes: {str(e)}")
