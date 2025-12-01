from typing import List
try:
    from ddgs import DDGS  # New package name
except ImportError:
    from duckduckgo_search import DDGS  # Fallback to old package
from .base import SearchProvider, SearchResult
import logging

logger = logging.getLogger(__name__)

class DuckDuckGoProvider(SearchProvider):
    """Proveedor de búsqueda usando DuckDuckGo."""
    
    def __init__(self):
        self._ddgs = DDGS()

    @property
    def name(self) -> str:
        return "duckduckgo"

    async def search(self, query: str, limit: int = 10) -> List[SearchResult]:
        """
        Realiza búsqueda en DuckDuckGo.
        Nota: DDGS es síncrono, pero lo envolvemos para mantener la interfaz async.
        """
        try:
            # Instanciar aquí para evitar problemas de sesión
            ddgs = DDGS()
            # Usar defaults como en debug_ddg.py
            results = ddgs.text(query, max_results=limit)
            logger.info(f"DDG raw results count: {len(results) if results else 0}")
            
            formatted_results = []
            for r in results:
                formatted_results.append(SearchResult(
                    title=r.get("title", ""),
                    url=r.get("href", ""),
                    snippet=r.get("body", ""),
                    source=self.name,
                    metadata={}
                ))
            
            return formatted_results
            
        except Exception as e:
            logger.error(f"Error en DuckDuckGo search: {str(e)}")
            return []
