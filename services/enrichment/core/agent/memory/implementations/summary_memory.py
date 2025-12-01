"""Summary Memory: buffer con resumen de mensajes antiguos."""

from typing import List, Optional, Dict, Any
from ..memory_adapter import MemoryAdapter, Message
import json
from pathlib import Path


class SummaryMemory(MemoryAdapter):
    """Memoria con resumen: mantiene recientes y resume antiguos."""

    def __init__(self, max_messages: int = 50, summary_threshold: int = 20):
        """Inicializa."""
        super().__init__(max_messages)
        self.summary_threshold = summary_threshold
        self.summary = ""

    async def add_message(
        self,
        role: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Añade mensaje."""
        message = Message(role=role, content=content, metadata=metadata)
        self.messages.append(message)

        if len(self.messages) > self.summary_threshold:
            await self._create_summary()

        self._truncate_messages()

    async def get_history(self, limit: Optional[int] = None) -> List[Message]:
        """Obtiene histórico."""
        return self.messages[-limit:] if limit else self.messages.copy()

    async def get_formatted_history(self) -> str:
        """Obtiene historial formateado."""
        result = []
        if self.summary:
            result.append(f"[RESUMEN ANTERIOR]\n{self.summary}\n")

        for msg in self.messages:
            result.append(self._format_message_for_llm(msg))

        return "\n".join(result)

    async def search(self, query: str, limit: int = 5) -> List[Message]:
        """Busca en mensajes."""
        query_lower = query.lower()
        results = [
            msg for msg in self.messages
            if query_lower in msg.content.lower()
        ]
        return results[:limit]

    async def clear(self) -> None:
        """Limpia."""
        self.messages = []
        self.summary = ""

    async def save_state(self, filepath: str) -> None:
        """Guarda estado."""
        data = {
            "messages": [msg.to_dict() for msg in self.messages],
            "summary": self.summary,
            "type": "summary_memory"
        }
        Path(filepath).parent.mkdir(parents=True, exist_ok=True)
        Path(filepath).write_text(json.dumps(data, indent=2))

    async def load_state(self, filepath: str) -> None:
        """Carga estado."""
        path = Path(filepath)
        if path.exists():
            data = json.loads(path.read_text())
            self.messages = [
                Message(role=msg["role"], content=msg["content"], metadata=msg.get("metadata"))
                for msg in data.get("messages", [])
            ]
            self.summary = data.get("summary", "")

    async def _create_summary(self) -> None:
        """Crea resumen de mensajes antiguos."""
        if len(self.messages) <= self.summary_threshold:
            return

        to_summarize = self.messages[:len(self.messages) - self.summary_threshold]
        self.summary = f"Conversación anterior: {len(to_summarize)} mensajes"
        self.messages = self.messages[len(to_summarize):]
