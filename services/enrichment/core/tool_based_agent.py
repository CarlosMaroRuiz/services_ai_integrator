"""
Agente que ejecuta herramientas REALES de enriquecimiento web.

Este agente reemplaza SimpleDeepSeekAgent para ejecutar búsquedas reales,
evaluaciones y descargas de documentos.
"""

from typing import Dict, Any, List
import asyncio
import re
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from .agent.tool_executor import ToolExecutor


class ToolBasedAgent:
    """
    Agente que ejecuta herramientas reales en lugar de solo usar LLM.

    Flujo:
    1. Parsea parámetros del prompt
    2. Ejecuta ToolExecutor con búsquedas reales
    3. Retorna resultados estructurados
    """

    def __init__(self, tools: List[Any]):
        """
        Inicializa el agente con herramientas.

        Args:
            tools: Lista de BaseTool instances
        """
        self.tools = tools
        self.tool_executor = ToolExecutor(tools)

    async def invoke(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Ejecuta el agente usando herramientas REALES.

        Args:
            input_data: Diccionario con "messages"

        Returns:
            Resultado con mensajes y resultados de herramientas
        """
        print(f"DEBUG: ToolBasedAgent.invoke llamado con {len(input_data.get('messages', []))} mensajes")
        messages = input_data.get("messages", [])

        if not messages:
            return {"messages": []}

        # Extraer prompt del usuario
        user_content = ""
        for msg in messages:
            if isinstance(msg, dict):
                if msg.get('role') == 'user':
                    user_content = msg.get('content', '')
                    break
            elif hasattr(msg, 'content'):
                user_content = msg.content
                break

        # Parsear parámetros del prompt
        params = self._parse_enrichment_params(user_content)

        try:
            # EJECUTAR HERRAMIENTAS REALES
            result = await self.tool_executor.execute_enrichment_flow(
                query=params.get("query", ""),
                user_id=params.get("user_id", "unknown"),
                job_id=params.get("job_id", "unknown"),
                similarity_score=params.get("similarity_score", 0.65),
                educational_level=params.get("educational_level", "general"),
                language=params.get("language", "spanish")
            )

            # Formatear respuesta
            output_text = result.get("output", "No output")
            response_msg = AIMessage(content=output_text)

            return {
                "messages": [response_msg],
                "tool_result": result
            }

        except Exception as e:
            error_msg = AIMessage(content=f"Error ejecutando herramientas: {str(e)}")
            return {"messages": [error_msg]}

    def _parse_enrichment_params(self, prompt: str) -> Dict[str, Any]:
        """
        Parsea parámetros del prompt de enriquecimiento.

        Args:
            prompt: Texto del prompt

        Returns:
            Diccionario con parámetros extraídos
        """
        params = {}

        # Extraer query
        query_match = re.search(r'Consulta:\s*"([^"]+)"', prompt)
        if query_match:
            params["query"] = query_match.group(1)

        # Extraer user_id
        user_match = re.search(r'Usuario:\s*(\S+)', prompt)
        if user_match:
            params["user_id"] = user_match.group(1)

        # Extraer job_id
        job_match = re.search(r'Job ID:\s*(\S+)', prompt)
        if job_match:
            params["job_id"] = job_match.group(1)

        # Extraer similarity_score
        score_match = re.search(r'Score de similitud local:\s*([\d.]+)', prompt)
        if score_match:
            params["similarity_score"] = float(score_match.group(1))

        # Extraer nivel educativo
        level_match = re.search(r'Nivel educativo:\s*(\w+)', prompt)
        if level_match:
            params["educational_level"] = level_match.group(1)

        # Extraer idioma
        lang_match = re.search(r'Idioma de b.squeda:\s*(\w+)', prompt)
        if lang_match:
            params["language"] = lang_match.group(1)

        return params
