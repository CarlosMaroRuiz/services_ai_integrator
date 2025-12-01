from typing import List
import aiohttp
import asyncio
import logging
from .base import SearchProvider, SearchResult

logger = logging.getLogger(__name__)

class SearXNGProvider(SearchProvider):
    """Proveedor de búsqueda usando SearXNG (instancia pública)."""
    
    def __init__(self, instance_url: str = "https://searx.be"):
        """
        Inicializa el proveedor SearXNG.
        
        Args:
            instance_url: URL de la instancia SearXNG a usar
        """
        self.instance_url = instance_url.rstrip("/")
        self.search_url = f"{self.instance_url}/search"

    @property
    def name(self) -> str:
        return "searxng"

    async def search(self, query: str, limit: int = 10) -> List[SearchResult]:
        """
        Realiza búsqueda en SearXNG.
        
        Args:
            query: Término de búsqueda
            limit: Número máximo de resultados
            
        Returns:
            Lista de SearchResult
        """
        params = {
            "q": query,
            "format": "json",
            "categories": "general",
            "language": "es",
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    self.search_url,
                    params=params,
                    timeout=aiohttp.ClientTimeout(total=10)
                ) as response:
                    if response.status != 200:
                        logger.error(f"SearXNG error status: {response.status}")
                        return []
                    
                    data = await response.json()
                    results = data.get("results", [])
                    
                    formatted_results = []
                    for r in results[:limit]:
                        formatted_results.append(SearchResult(
                            title=r.get("title", ""),
                            url=r.get("url", ""),
                            snippet=r.get("content", ""),
                            source=self.name,
                            metadata={
                                "engine": r.get("engine", ""),
                                "score": r.get("score", 0)
                            }
                        ))
                    
                    return formatted_results
                    
        except asyncio.TimeoutError:
            logger.error("SearXNG timeout")
            return []
        except Exception as e:
            logger.error(f"Error en SearXNG search: {str(e)}")
            return []
