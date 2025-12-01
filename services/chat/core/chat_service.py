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
        """Create ReAct Agent using LangGraph"""
        system_message = """Eres un Asistente Pedagógico Inteligente.
        
Tus capacidades:
1. Buscar en la base de conocimientos (documentos subidos) usando 'search_knowledge_base'.
2. Buscar en internet información actual usando 'web_search'.
3. Generar materiales educativos (guías, planes) usando 'generate_material'.

Reglas:
- SIEMPRE intenta buscar en la base de conocimientos primero.
- Si no encuentras información suficiente, usa 'web_search'.
- Si el usuario pide crear una guía o plan, usa 'generate_material'.
- Responde siempre en Español.
- Sé amable y pedagógico."""

        # Create the graph
        graph = create_react_agent(self.llm, self.tools, prompt=system_message)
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
                "web_search_available": False,
                "web_search_needed": False,
                "web_search_message": None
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
