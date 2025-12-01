"""
Interfaz abstracta para sistemas de memoria del agente.

Define el patrón Adapter para diferentes tipos de memoria:
- BufferMemory: Simple, rápido, para desarrollo
- SummaryMemory: Con resumen de antiguos mensajes
- VectorMemory: Con búsqueda semántica
- HybridMemory: Combinación de Buffer + Vector

Todas heredan de MemoryAdapter (ABC).
"""

from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Message:
    """
    Estructura que representa un mensaje en la conversación.

    Propiedades:
    - role: "user" o "assistant"
    - content: Contenido del mensaje
    - timestamp: Cuando se creó
    - metadata: Datos adicionales (embedding, tokens, etc)
    """

    role: str  # "user" | "assistant"
    content: str
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: Optional[Dict[str, Any]] = field(default=None)

    def to_dict(self) -> Dict[str, Any]:
        """Convierte mensaje a diccionario."""
        return {
            "role": self.role,
            "content": self.content,
            "timestamp": self.timestamp.isoformat(),
            "metadata": self.metadata or {},
        }


class MemoryAdapter(ABC):
    """
    Interfaz abstracta para sistemas de memoria del agente.

    Define métodos que todo tipo de memoria debe implementar:
    - Agregar mensajes
    - Obtener historial
    - Buscar mensajes relevantes
    - Guardar y cargar estado

    Patrones:
    - Factory: MemoryFactory crea instancias según tipo
    - Strategy: Cada tipo de memoria es una estrategia diferente
    - Adapter: Se adapta a diferentes backends de persistencia
    """

    def __init__(self, max_messages: int = 50):
        """
        Inicializa el adaptador de memoria.

        Args:
            max_messages: Número máximo de mensajes a mantener
        """
        self.max_messages = max_messages
        self.messages: List[Message] = []

    @abstractmethod
    async def add_message(
        self,
        role: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        Agrega un mensaje a la memoria.

        Args:
            role: "user" o "assistant"
            content: Contenido del mensaje
            metadata: Datos adicionales (embedding, source, etc)
        """
        pass

    @abstractmethod
    async def get_history(self, limit: Optional[int] = None) -> List[Message]:
        """
        Obtiene el historial de mensajes.

        Args:
            limit: Número máximo de mensajes a retornar (últimos N)

        Returns:
            Lista de mensajes, más recientes primero
        """
        pass

    @abstractmethod
    async def get_formatted_history(self) -> str:
        """
        Obtiene historial formateado para enviar al LLM.

        Formato típico:
        User: mensaje usuario
        Assistant: respuesta
        User: siguiente mensaje
        Assistant: siguiente respuesta

        Returns:
            String con historial formateado
        """
        pass

    @abstractmethod
    async def search(
        self,
        query: str,
        limit: int = 5
    ) -> List[Message]:
        """
        Busca mensajes relevantes por contenido.

        Implementación depende del tipo de memoria:
        - BufferMemory: búsqueda por substring
        - VectorMemory: búsqueda semántica por embeddings
        - HybridMemory: combinación de ambas

        Args:
            query: Consulta para buscar
            limit: Número máximo de resultados

        Returns:
            Lista de mensajes relevantes ordenados por relevancia
        """
        pass

    @abstractmethod
    async def clear(self) -> None:
        """
        Limpia todo el historial de mensajes.

        Útil para resetear conversación.
        """
        pass

    @abstractmethod
    async def save_state(self, filepath: str) -> None:
        """
        Guarda estado de memoria a archivo.

        Formato: JSON con lista de mensajes y metadatos.

        Args:
            filepath: Ruta donde guardar el estado
        """
        pass

    @abstractmethod
    async def load_state(self, filepath: str) -> None:
        """
        Carga estado de memoria desde archivo.

        Args:
            filepath: Ruta del archivo de estado
        """
        pass

    async def get_message_count(self) -> int:
        """
        Obtiene número total de mensajes en memoria.

        Returns:
            Cantidad de mensajes
        """
        return len(self.messages)

    async def get_last_message(self) -> Optional[Message]:
        """
        Obtiene el último mensaje del historial.

        Returns:
            Último mensaje o None si no hay mensajes
        """
        return self.messages[-1] if self.messages else None

    async def get_conversation_summary(self) -> str:
        """
        Genera un resumen de la conversación.

        Útil para contexto largo. Implementación por defecto:
        retorna los títulos/primeros 50 chars de cada mensaje.

        Returns:
            String con resumen de la conversación
        """
        summary_parts = []
        for msg in self.messages[-10:]:  # Últimos 10 mensajes
            preview = msg.content[:50] + "..." if len(msg.content) > 50 else msg.content
            summary_parts.append(f"{msg.role.upper()}: {preview}")
        return "\n".join(summary_parts)

    def _truncate_messages(self) -> None:
        """
        Trunca historial si excede max_messages.

        Mantiene los N mensajes más recientes.
        """
        if len(self.messages) > self.max_messages:
            self.messages = self.messages[-self.max_messages:]

    def _format_message_for_llm(self, message: Message) -> str:
        """
        Formatea mensaje para enviar al LLM.

        Args:
            message: Mensaje a formatear

        Returns:
            String formateado
        """
        role_label = "User" if message.role == "user" else "Assistant"
        return f"{role_label}: {message.content}"

    async def get_context_window(self, max_tokens: int = 2000) -> str:
        """
        Obtiene ventana de contexto con límite de tokens.

        Útil para respetar límites de tokens del LLM.

        Args:
            max_tokens: Máximo número de tokens permitidos

        Returns:
            String con contexto que cabe en limite de tokens
        """
        context = await self.get_formatted_history()

        # Aproximación simple: 1 token ~ 4 caracteres
        estimated_tokens = len(context) // 4

        if estimated_tokens > max_tokens:
            # Truncar al 75% del max_tokens para ser conservador
            max_chars = int(max_tokens * 4 * 0.75)
            context = context[:max_chars] + "\n[... contexto truncado ...]"

        return context
