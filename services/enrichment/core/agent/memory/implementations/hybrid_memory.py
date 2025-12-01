"""Hybrid Memory: combinación de buffer + vector."""

from typing import List, Optional, Dict, Any
from ..memory_adapter import MemoryAdapter, Message
from .buffer_memory import BufferMemory
from .vector_memory import VectorMemory
import json
from pathlib import Path


class HybridMemory(MemoryAdapter):
    """Memoria híbrida: combina buffer + búsqueda vectorial."""

    def __init__(self, max_messages: int = 50):
        """Inicializa con buffer y vector memory."""
        super().__init__(max_messages)
        self.buffer = BufferMemory(max_messages)
        self.vector = VectorMemory(max_messages)

    async def add_message(
        self,
        role: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Añade a ambos sistemas."""
        await self.buffer.add_message(role, content, metadata)
        await self.vector.add_message(role, content, metadata)
        self.messages = self.buffer.messages.copy()

    async def get_history(self, limit: Optional[int] = None) -> List[Message]:
        """Obtiene del buffer."""
        return await self.buffer.get_history(limit)

    async def get_formatted_history(self) -> str:
        """Obtiene del buffer."""
        return await self.buffer.get_formatted_history()

    async def search(self, query: str, limit: int = 5) -> List[Message]:
        """Busca usando vector memory (semántica)."""
        return await self.vector.search(query, limit)

    async def clear(self) -> None:
        """Limpia ambos sistemas."""
        await self.buffer.clear()
        await self.vector.clear()
        self.messages = []

    async def save_state(self, filepath: str) -> None:
        """Guarda ambos sistemas."""
        data = {
            "buffer": json.loads(json.dumps([msg.to_dict() for msg in self.buffer.messages])),
            "embeddings": self.vector.embeddings,
            "type": "hybrid_memory"
        }
        Path(filepath).parent.mkdir(parents=True, exist_ok=True)
        Path(filepath).write_text(json.dumps(data, indent=2))

    async def load_state(self, filepath: str) -> None:
        """Carga ambos sistemas."""
        path = Path(filepath)
        if path.exists():
            data = json.loads(path.read_text())

            self.buffer.messages = [
                Message(role=msg["role"], content=msg["content"], metadata=msg.get("metadata"))
                for msg in data.get("buffer", [])
            ]

            self.vector.messages = self.buffer.messages.copy()
            self.vector.embeddings = data.get("embeddings", {})
            self.messages = self.buffer.messages.copy()
