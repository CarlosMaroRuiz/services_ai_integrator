"""Factory para crear instancias de Memory según tipo configurado."""

from typing import Optional
from .memory_adapter import MemoryAdapter
from .implementations.buffer_memory import BufferMemory
from .implementations.summary_memory import SummaryMemory
from .implementations.vector_memory import VectorMemory
from .implementations.hybrid_memory import HybridMemory
from ....config.settings import get_settings


class MemoryFactory:
    """Factory para crear instancias de memoria."""

    @staticmethod
    def create_memory(memory_type: Optional[str] = None) -> MemoryAdapter:
        """
        Crea instancia de memoria según tipo.

        Args:
            memory_type: Tipo de memoria (buffer, summary, vector, hybrid)

        Returns:
            Instancia de MemoryAdapter
        """
        settings = get_settings()

        if memory_type is None:
            memory_type = settings.MEMORY_TYPE

        memory_type = memory_type.lower()
        max_messages = settings.MEMORY_MAX_MESSAGES

        if memory_type == "buffer":
            return BufferMemory(max_messages=max_messages)
        elif memory_type == "summary":
            return SummaryMemory(
                max_messages=max_messages,
                summary_threshold=settings.MEMORY_SUMMARY_THRESHOLD
            )
        elif memory_type == "vector":
            return VectorMemory(max_messages=max_messages)
        elif memory_type == "hybrid":
            return HybridMemory(max_messages=max_messages)
        else:
            # Default a buffer
            return BufferMemory(max_messages=max_messages)

    @staticmethod
    def get_available_types() -> list:
        """Retorna tipos de memoria disponibles."""
        return ["buffer", "summary", "vector", "hybrid"]

    @staticmethod
    def describe_memory(memory_type: str) -> str:
        """Describe un tipo de memoria."""
        descriptions = {
            "buffer": "Buffer simple: todos los mensajes en memoria",
            "summary": "Buffer con resumen de mensajes antiguos",
            "vector": "Búsqueda semántica con embeddings",
            "hybrid": "Combinación de buffer + vector"
        }
        return descriptions.get(memory_type, "Tipo desconocido")


# Instancia global de factory
_factory = MemoryFactory()


def create_memory_instance(memory_type: Optional[str] = None) -> MemoryAdapter:
    """Función conveniente para crear memoria."""
    return _factory.create_memory(memory_type)


def get_memory_types() -> list:
    """Función conveniente para obtener tipos disponibles."""
    return _factory.get_available_types()
