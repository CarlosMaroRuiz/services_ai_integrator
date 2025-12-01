"""Manager para gestionar ciclo de vida de memoria."""

from typing import Optional
from .memory_adapter import MemoryAdapter
from .memory_factory import create_memory_instance
from ....config.settings import get_settings


class MemoryManager:
    """Manager centralizado de memoria."""

    _instance: Optional['MemoryManager'] = None
    _memory: Optional[MemoryAdapter] = None

    def __new__(cls):
        """Patrón singleton."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        """Inicializa el manager."""
        if self._memory is None:
            settings = get_settings()
            self._memory = create_memory_instance(settings.MEMORY_TYPE)

    @property
    def memory(self) -> MemoryAdapter:
        """Obtiene instancia de memoria actual."""
        if self._memory is None:
            self.__init__()
        return self._memory

    async def switch_memory_type(self, memory_type: str) -> None:
        """
        Cambia tipo de memoria.

        Args:
            memory_type: Nuevo tipo de memoria
        """
        # Guardar estado actual
        old_state_file = "/tmp/memory_backup.json"
        await self._memory.save_state(old_state_file)

        # Crear nueva instancia
        self._memory = create_memory_instance(memory_type)

        # Cargar estado anterior
        await self._memory.load_state(old_state_file)

    async def clear_memory(self) -> None:
        """Limpia toda la memoria."""
        await self._memory.clear()

    async def save_memory(self, filepath: str) -> None:
        """Guarda memoria a archivo."""
        await self._memory.save_state(filepath)

    async def load_memory(self, filepath: str) -> None:
        """Carga memoria desde archivo."""
        await self._memory.load_state(filepath)

    async def get_memory_stats(self) -> dict:
        """Obtiene estadísticas de memoria."""
        return {
            "message_count": await self._memory.get_message_count(),
            "last_message": await self._memory.get_last_message(),
            "conversation_summary": await self._memory.get_conversation_summary()
        }


# Obtener instancia global del manager
def get_memory_manager() -> MemoryManager:
    """Obtiene instancia global del memory manager."""
    return MemoryManager()


async def get_memory() -> MemoryAdapter:
    """Obtiene la memoria actual."""
    return get_memory_manager().memory
