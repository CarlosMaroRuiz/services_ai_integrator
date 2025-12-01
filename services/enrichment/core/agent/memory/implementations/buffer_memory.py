"""
Implementación Buffer Memory.

Simple y rápida: mantiene todos los mensajes en memoria.
Útil para desarrollo y pruebas.
"""

from typing import List, Optional, Dict, Any
from ..memory_adapter import MemoryAdapter, Message
import json
from pathlib import Path


class BufferMemory(MemoryAdapter):
    """
    Memoria de buffer simple.

    Mantiene todos los mensajes en memoria sin límite de tamaño
    (sujeto a max_messages).
    Búsqueda por substring.
    """

    def __init__(self, max_messages: int = 50):
        """Inicializa buffer memory."""
        super().__init__(max_messages)

    async def add_message(
        self,
        role: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Añade mensaje al buffer."""
        message = Message(
            role=role,
            content=content,
            metadata=metadata
        )
        self.messages.append(message)
        self._truncate_messages()

    async def get_history(self, limit: Optional[int] = None) -> List[Message]:
        """Obtiene últimos N mensajes."""
        if limit is None:
            return self.messages.copy()
        return self.messages[-limit:] if limit > 0 else []

    async def get_formatted_history(self) -> str:
        """Obtiene historial formateado para LLM."""
        formatted = []
        for msg in self.messages:
            formatted.append(self._format_message_for_llm(msg))
        return "\n".join(formatted)

    async def search(
        self,
        query: str,
        limit: int = 5
    ) -> List[Message]:
        """Busca por substring en contenido."""
        query_lower = query.lower()
        results = [
            msg for msg in self.messages
            if query_lower in msg.content.lower()
        ]
        return results[:limit]

    async def clear(self) -> None:
        """Limpia todo el historial."""
        self.messages = []

    async def save_state(self, filepath: str) -> None:
        """Guarda estado a archivo JSON."""
        data = {
            "messages": [msg.to_dict() for msg in self.messages],
            "max_messages": self.max_messages,
            "type": "buffer_memory"
        }
        Path(filepath).parent.mkdir(parents=True, exist_ok=True)
        Path(filepath).write_text(json.dumps(data, indent=2))

    async def load_state(self, filepath: str) -> None:
        """Carga estado desde archivo JSON."""
        path = Path(filepath)
        if path.exists():
            data = json.loads(path.read_text())
            self.messages = [
                Message(
                    role=msg["role"],
                    content=msg["content"],
                    metadata=msg.get("metadata")
                )
                for msg in data.get("messages", [])
            ]
            self.max_messages = data.get("max_messages", self.max_messages)
