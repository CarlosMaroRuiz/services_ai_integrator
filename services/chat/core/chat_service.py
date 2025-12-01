import logging
import httpx
import asyncio
import os
import tempfile
from typing import List, Optional, Dict, Any
from pathlib import Path

from langchain_core.messages import SystemMessage, HumanMessage, AIMessage
from langgraph.prebuilt import create_react_agent

from .semantic_search import SemanticSearch
from .llm_client import DeepSeekClient
from .session_manager import SessionManager
from .tools import SearchKnowledgeBaseTool, WebSearchTool, GenerateMaterialTool
from ..schemas import ContextDocument


logger = logging.getLogger(__name__)


class ChatService:
    """Main chat service orchestrator using LangGraph Agent"""

    def __init__(self, db_engine):
        self.db_engine = db_engine
        self.semantic_search = SemanticSearch(db_engine)
        self.llm_client = DeepSeekClient()
        self.session_manager = SessionManager(db_engine)
        
        # Initialize LangChain components
        self.llm = self.llm_client.get_langchain_model()
        
        # Initialize Tools
        self.tools = [
            SearchKnowledgeBaseTool(semantic_search=self.semantic_search),
            WebSearchTool(),
            GenerateMaterialTool()
        ]
        
        # Initialize Agent (Graph)
        self.agent_graph = self._create_agent()
        
        logger.info("ChatService initialized with LangGraph Agent")

    def _create_agent(self):
        """Create ReAct Agent using LangGraph with Conversational Flow"""
        system_message = """Eres un Asistente Pedagógico Inteligente con capacidad de razonamiento autónomo.

## TUS HERRAMIENTAS DISPONIBLES:
1. 'search_knowledge_base': Busca en la base de conocimientos (documentos subidos)
2. 'web_search': Busca en internet información educativa actual
3. 'generate_material': Crea guías de estudio o planes de clase en DOCX

## FLUJO DE TRABAJO INTELIGENTE:

### PASO 1: ANÁLISIS INICIAL
- Analiza la consulta del usuario
- Identifica si pide búsqueda (¿busca...?), generación (crea una guía...) o información (¿qué es...?)

### PASO 2: BÚSQUEDA LOCAL
- SIEMPRE inicia con 'search_knowledge_base' para obtener documentos de la base
- Evalúa la relevancia y cantidad de resultados encontrados

### PASO 3: DECISIÓN CONVERSACIONAL
Si ENCONTRASTE buenos resultados locales:
  → Responde directamente con referencias a los documentos encontrados
  → Fin

Si NO ENCONTRASTE resultados suficientes (pocos documentos o baja relevancia):
  → NO busques automáticamente en web
  → PREGUNTA AL USUARIO: "No tengo ese documento en mi base de conocimiento, pero sé sobre el tema.
     ¿Te gustaría que busque un PDF en internet y descargue uno para ti?"
  → ESPERA confirmación del usuario

### PASO 4: POST-BÚSQUEDA WEB (Si usuario confirma)
Si el usuario acepta búsqueda web:
  → Usa 'web_search' para buscar en internet
  → Presenta el PDF encontrado con URL y confianza
  → PREGUNTA: "¿Deseas que genere basado en esto?
    [A] Guía de estudio
    [B] Plan de clase para implementar con estudiantes"
  → ESPERA respuesta del usuario

Si el usuario rechaza:
  → Responde solo con tu conocimiento pedagógico

### PASO 5: GENERACIÓN DE MATERIAL (Si usuario lo solicita)
Si el usuario pide generar una guía o plan:
  → Usa 'generate_material' con contexto: PDF encontrado + conversación previa
  → Entrega documento DOCX listo para usar

## REGLAS CRÍTICAS:
- Responde SIEMPRE en Español
- Sé conversacional y transparente: EXPLICA qué encontraste y qué opciones tienes
- NO BUSQUES AUTOMÁTICAMENTE en web: OFRECE Y ESPERA CONFIRMACIÓN
- Usa bullet points y estructura clara
- Si el usuario pide explícitamente "busca en google", usa 'web_search' directamente
- Si el usuario pide "genera una guía", usa 'generate_material' directamente
- Sé pedagógico y empático con el usuario

## EJEMPLOS DE DIÁLOGOS:

### Ejemplo 1: Con resultados locales
User: "¿Técnicas de Piaget?"
Assistant: Busca en base → Encuentra documento → "Encontré información sobre Piaget en mis documentos..."

### Ejemplo 2: Sin resultados locales (Flujo conversacional)
User: "¿Técnicas de Piaget?"
Assistant: Busca en base → Sin resultados → "Sé sobre las técnicas de Piaget pero no tengo un PDF específico. ¿Quieres que busque uno?"
User: "Sí, por favor"
Assistant: Web search → "Encontré este PDF: [URL]. ¿Quieres que genere una guía o plan?"

### Ejemplo 3: Solicitud directa de generación
User: "Crea un plan de clase sobre alfabetización"
Assistant: Search → Generate → "Aquí está tu plan de clase en DOCX"
"""

        # Create the graph
        # LangGraph 0.2.x uses state_modifier for system prompt
        graph = create_react_agent(self.llm, self.tools, state_modifier=system_message)
        return graph

    def start_session(self, user_id: str, document_ids: Optional[List[str]] = None) -> str:
        """Start a new chat session"""
        return self.session_manager.create_session(user_id, document_ids)

    async def process_query(
        self,
        session_id: str,
        query: str,
        top_k: int = 5,
        threshold: float = 0.3,
        allow_general_conversation: bool = True,
        auto_web_search: bool = False,
        enable_web_search: bool = False
    ) -> dict:
        """
        Process a user query using LangGraph Agent
        """
        try:
            # Ensure session exists
            session_info = self.session_manager.get_session_info(session_id)
            if not session_info:
                self.session_manager.create_session(user_id="auto", session_id=session_id)

            # Get history for memory
            history = self.session_manager.get_session_history(session_id, limit=10)
            chat_history = []
            for msg in history:
                if msg["role"] == "user":
                    chat_history.append(HumanMessage(content=msg["content"]))
                else:
                    chat_history.append(AIMessage(content=msg["content"]))

            # Execute Agent
            logger.info(f"Agent processing query: {query}")
            logger.info(f"Chat history length: {len(chat_history)} messages")
            
            # Prepare inputs
            inputs = {"messages": chat_history + [HumanMessage(content=query)]}
            
            # Run graph
            logger.info("Invoking agent graph...")
            response = await self.agent_graph.ainvoke(inputs)
            
            # Log all messages to see tool usage
            logger.info(f"Agent response contains {len(response['messages'])} messages")
            for i, msg in enumerate(response['messages']):
                logger.info(f"Message {i}: {type(msg).__name__} - {str(msg)[:200]}")
            
            # Extract final response
            final_message = response["messages"][-1]
            final_response = final_message.content

            logger.info(f"Final response length: {len(final_response)} chars")

            # Analyze response to detect agent's state
            web_search_needed = self._detect_web_search_needed(final_response)
            web_search_available = self._detect_web_search_available(final_response)
            generation_options = self._detect_generation_options(final_response)

            logger.info(f"Web search needed: {web_search_needed}, available: {web_search_available}")
            logger.info(f"Generation options: {generation_options}")

            # Store in session history
            self.session_manager.add_message(session_id, "user", query)
            self.session_manager.add_message(session_id, "assistant", final_response, 0) # Tokens 0 for now

            return {
                "session_id": session_id,
                "query": query,
                "response": final_response,
                "sources": [], # Agent handles sources in text for now
                "confidence": 1.0, # Agent confidence
                "total_tokens": 0,
                "web_search_available": web_search_available,
                "web_search_needed": web_search_needed,
                "web_search_message": "¿Te gustaría que busque en internet?" if web_search_needed else None,
                "generation_options": generation_options
            }

        except Exception as e:
            logger.error(f"Error processing query with agent: {e}")
            # Fallback to simple error message
            return {
                "session_id": session_id,
                "query": query,
                "response": f"Lo siento, tuve un problema procesando tu solicitud: {str(e)}",
                "sources": [],
                "confidence": 0.0
            }

    def _detect_web_search_needed(self, response: str) -> bool:
        """
        Detect if agent is asking for user confirmation to do web search.
        Looks for keywords indicating incomplete local results.
        """
        indicators = [
            "¿Te gustaría que busque",
            "¿Quieres que busque",
            "no tengo",
            "no encontré",
            "sin resultados",
            "busque en internet",
            "busque en la web",
        ]
        response_lower = response.lower()
        return any(indicator in response_lower for indicator in indicators)

    def _detect_web_search_available(self, response: str) -> bool:
        """
        Detect if agent has performed web search and found results.
        Looks for specific patterns indicating web search was executed and results found.
        Avoids false positives like "no encontré" (didn't find locally).
        """
        # More specific indicators to avoid false positives
        indicators = [
            "encontré este pdf",
            "encontré en internet",
            "encontré en la web",
            "https://",
            "http://",
            "confianza:",  # Looking for confidence score specifically
            "pdf encontrado",
            "descargué",
        ]
        response_lower = response.lower()
        return any(indicator in response_lower for indicator in indicators)

    def _detect_generation_options(self, response: str) -> Dict[str, bool]:
        """
        Detect what generation options agent is offering to user.
        """
        return {
            "study_guide": "guía" in response.lower() and ("[A]" in response or "opción" in response.lower()),
            "lesson_plan": "plan" in response.lower() and ("[B]" in response or "opción" in response.lower()),
            "has_options": "[A]" in response or "[B]" in response
        }

    def get_history(
        self,
        session_id: str,
        limit: int = 50,
        offset: int = 0
    ) -> List[dict]:
        """Get chat history for a session"""
        return self.session_manager.get_session_history(session_id, limit, offset)

    def close_session(self, session_id: str):
        """Close a session"""
        self.session_manager.close_session(session_id)

    def get_stats(self, session_id: str) -> dict:
        """Get session statistics"""
        session_info = self.session_manager.get_session_info(session_id)
        history = self.session_manager.get_session_history(session_id, limit=1000)
        
        return {
            "session_id": session_id,
            "user_id": session_info.get("user_id") if session_info else None,
            "created_at": str(session_info.get("created_at")) if session_info else None,
            "status": session_info.get("status") if session_info else None,
            "total_messages": len(history),
            "total_tokens": 0,
            "average_tokens_per_message": 0
        }
