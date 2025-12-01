"""Vector Memory: búsqueda semántica con embeddings."""

from typing import List, Optional, Dict, Any
from ..memory_adapter import MemoryAdapter, Message
import json
from pathlib import Path


class VectorMemory(MemoryAdapter):
    """Memoria vectorial: búsqueda semántica con embeddings."""

    def __init__(self, max_messages: int = 50):
        """Inicializa."""
        super().__init__(max_messages)
        self.embeddings: Dict[int, List[float]] = {}

    async def add_message(
        self,
        role: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Añade mensaje con embedding."""
        message = Message(role=role, content=content, metadata=metadata)
        self.messages.append(message)

        try:
            from sentence_transformers import SentenceTransformer
            model = SentenceTransformer('sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2')
            embedding = model.encode(content)
            self.embeddings[len(self.messages) - 1] = embedding.tolist()
        except Exception:
            self.embeddings[len(self.messages) - 1] = []

        self._truncate_messages()

    async def get_history(self, limit: Optional[int] = None) -> List[Message]:
        """Obtiene histórico."""
        return self.messages[-limit:] if limit else self.messages.copy()

    async def get_formatted_history(self) -> str:
        """Obtiene historial formateado."""
        result = [self._format_message_for_llm(msg) for msg in self.messages]
        return "\n".join(result)

    async def search(self, query: str, limit: int = 5) -> List[Message]:
        """Busca semánticamente."""
        if not self.embeddings:
            return []

        try:
            from sentence_transformers import SentenceTransformer
            from sklearn.metrics.pairwise import cosine_similarity
            import numpy as np

            model = SentenceTransformer('sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2')
            query_embedding = model.encode(query)

            similarities = []
            for idx, emb in self.embeddings.items():
                if emb:
                    sim = cosine_similarity([query_embedding], [emb])[0][0]
                    similarities.append((idx, sim))

            similarities.sort(key=lambda x: x[1], reverse=True)
            return [self.messages[idx] for idx, _ in similarities[:limit]]
        except Exception:
            return self.messages[:limit]

    async def clear(self) -> None:
        """Limpia."""
        self.messages = []
        self.embeddings = {}

    async def save_state(self, filepath: str) -> None:
        """Guarda estado."""
        data = {
            "messages": [msg.to_dict() for msg in self.messages],
            "embeddings": self.embeddings,
            "type": "vector_memory"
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
            self.embeddings = data.get("embeddings", {})
