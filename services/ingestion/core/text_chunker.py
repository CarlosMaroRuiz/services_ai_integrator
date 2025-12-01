"""Divisor inteligente de texto en chunks."""

import re
import logging
from typing import List

logger = logging.getLogger(__name__)


class TextChunker:
    """Divide texto en chunks inteligentes manteniendo contexto."""

    def __init__(self, chunk_size: int = 512, overlap: int = 100):
        """Inicializar chunker.

        Args:
            chunk_size: Tamaño target en tokens (aproximado)
            overlap: Número de tokens de superposición entre chunks
        """
        self.chunk_size = chunk_size
        self.overlap = overlap

        logger.info(
            f"TextChunker inicializado: "
            f"chunk_size={chunk_size}, overlap={overlap}"
        )

    @staticmethod
    def count_tokens(text: str) -> int:
        """Cuenta aproximadamente los tokens en un texto.

        Aproximación simple: 1 token ≈ 4 caracteres

        Args:
            text: Texto a contar

        Returns:
            Número aproximado de tokens
        """
        # Aproximación: 1 token ≈ 4 caracteres
        return max(1, len(text) // 4)

    def chunk(self, text: str) -> List[str]:
        """Divide texto en chunks inteligentes.

        Intenta respetar límites de oraciones para mantener contexto.

        Args:
            text: Texto a dividir

        Returns:
            Lista de chunks

        Raises:
            ValueError: Si el texto está vacío
        """
        if not text or not text.strip():
            raise ValueError("El texto no puede estar vacío")

        logger.info(f"Chunking de texto: {len(text)} caracteres")

        # Limpieza básica
        text = re.sub(r'\s+', ' ', text).strip()

        chunks = []
        current_chunk = ""
        current_tokens = 0

        # Dividir por oraciones (puntuación)
        sentences = re.split(r'(?<=[.!?])\s+', text)

        logger.info(f"Texto dividido en {len(sentences)} oraciones")

        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue

            sentence_tokens = self.count_tokens(sentence)

            # Si agregar la oración supera el límite
            if current_tokens + sentence_tokens > self.chunk_size:
                # Guardar chunk actual si tiene contenido
                if current_chunk:
                    chunks.append(current_chunk.strip())
                    current_chunk = ""
                    current_tokens = 0

                # Si la oración es muy larga, dividirla más
                if sentence_tokens > self.chunk_size:
                    # Dividir por palabras
                    words = sentence.split()
                    word_chunk = ""
                    word_tokens = 0

                    for word in words:
                        word_token_count = self.count_tokens(word)
                        if word_tokens + word_token_count > self.chunk_size:
                            if word_chunk:
                                chunks.append(word_chunk.strip())
                            word_chunk = word
                            word_tokens = word_token_count
                        else:
                            if word_chunk:
                                word_chunk += " " + word
                            else:
                                word_chunk = word
                            word_tokens += word_token_count

                    if word_chunk:
                        chunks.append(word_chunk.strip())
                        current_chunk = ""
                        current_tokens = 0
                else:
                    # Comenzar nuevo chunk con esta oración
                    current_chunk = sentence
                    current_tokens = sentence_tokens
            else:
                # Agregar oración al chunk actual
                if current_chunk:
                    current_chunk += " " + sentence
                else:
                    current_chunk = sentence
                current_tokens += sentence_tokens

        # Agregar chunk final si tiene contenido
        if current_chunk:
            chunks.append(current_chunk.strip())

        logger.info(
            f"Texto dividido en {len(chunks)} chunks. "
            f"Tamaño promedio: {sum(self.count_tokens(c) for c in chunks) // len(chunks) if chunks else 0} tokens"
        )

        return chunks

    def chunk_with_overlap(self, text: str) -> List[str]:
        """Divide texto en chunks con superposición.

        Útil para mantener contexto entre chunks.

        Args:
            text: Texto a dividir

        Returns:
            Lista de chunks con superposición
        """
        chunks = self.chunk(text)

        if len(chunks) <= 1:
            return chunks

        logger.info(f"Agregando superposición: {self.overlap} tokens")

        # Crear chunks con superposición
        overlapped_chunks = [chunks[0]]

        for i in range(1, len(chunks)):
            prev_chunk = chunks[i - 1]
            curr_chunk = chunks[i]

            # Extraer últimas palabras del chunk anterior (overlap)
            prev_words = prev_chunk.split()
            overlap_word_count = max(
                1,
                int(len(prev_words) * (self.overlap / self.count_tokens(prev_chunk)))
            )

            overlap_text = " ".join(prev_words[-overlap_word_count:])
            new_chunk = overlap_text + " " + curr_chunk

            overlapped_chunks.append(new_chunk)

        return overlapped_chunks
