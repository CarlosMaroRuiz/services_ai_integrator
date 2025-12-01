"""
Servicios de búsqueda independientes.

Complementarios a las herramientas del agente.
Pueden usarse fuera del contexto del agente para búsquedas directas.
"""

from typing import List, Dict, Any
from ..core.agent.tools.search_tools import (
    DuckDuckGoSearchTool,
    SearXNGSearchTool,
    ERICSearchTool,
    ParallelSearchTool
)


class SearchService:
    """
    Servicio de búsqueda de recursos educativos.

    Proporciona interfaz de alto nivel para búsquedas.
    """

    def __init__(self):
        """Inicializa el servicio con herramientas."""
        self.duckduckgo = DuckDuckGoSearchTool()
        self.searxng = SearXNGSearchTool()
        self.eric = ERICSearchTool()
        self.parallel = ParallelSearchTool()

    async def search_general(
        self,
        query: str,
        language: str = "spanish",
        limit: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Búsqueda general con DuckDuckGo.

        Args:
            query: Consulta
            language: Idioma
            limit: Límite de resultados

        Returns:
            Lista de resultados
        """
        result = await self.duckduckgo.execute(
            query=query,
            language=language,
            limit=limit
        )
        return result.get("result", {}).get("results", [])

    async def search_decentralized(
        self,
        query: str,
        language: str = "spanish",
        limit: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Búsqueda descentralizada con SearXNG.

        Args:
            query: Consulta
            language: Idioma
            limit: Límite de resultados

        Returns:
            Lista de resultados
        """
        result = await self.searxng.execute(
            query=query,
            language=language,
            limit=limit
        )
        return result.get("result", {}).get("results", [])

    async def search_academic(
        self,
        query: str,
        language: str = "spanish",
        limit: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Búsqueda académica con ERIC.

        Args:
            query: Consulta
            language: Idioma
            limit: Límite de resultados

        Returns:
            Lista de resultados académicos
        """
        result = await self.eric.execute(
            query=query,
            language=language,
            limit=limit
        )
        return result.get("result", {}).get("results", [])

    async def search_parallel(
        self,
        query: str,
        language: str = "spanish",
        limit: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Búsqueda paralela en múltiples motores.

        Args:
            query: Consulta
            language: Idioma
            limit: Límite de resultados

        Returns:
            Lista de resultados deduplicados
        """
        result = await self.parallel.execute(
            query=query,
            language=language,
            limit_per_engine=limit
        )
        return result.get("result", {}).get("results", [])
