import asyncio
from typing import List
from .base import SearchProvider, SearchResult
from .duckduckgo import DuckDuckGoProvider
from .searxng import SearXNGProvider
from .eric import ERICProvider
import logging

logger = logging.getLogger(__name__)

class SearchAggregator:
    """Agregador que ejecuta búsquedas en paralelo."""
    
    def __init__(self):
        self.providers: List[SearchProvider] = [
            DuckDuckGoProvider(),
            SearXNGProvider(),
            ERICProvider()
        ]

    async def search(self, query: str, limit_per_provider: int = 5) -> List[SearchResult]:
        """
        Ejecuta búsqueda en todos los proveedores.
        
        Args:
            query: Término de búsqueda
            limit_per_provider: Límite por proveedor
            
        Returns:
            Lista combinada de resultados
        """
        tasks = []
        for provider in self.providers:
            tasks.append(provider.search(query, limit_per_provider))
        
        # Ejecutar en paralelo
        results_lists = await asyncio.gather(*tasks, return_exceptions=True)
        
        all_results = []
        for i, result in enumerate(results_lists):
            if isinstance(result, Exception):
                logger.error(f"Error en proveedor {self.providers[i].name}: {str(result)}")
                continue
            if result:
                all_results.extend(result)
                
        # Deduplicar por URL
        seen_urls = set()
        unique_results = []
        for r in all_results:
            if r.url not in seen_urls:
                seen_urls.add(r.url)
                unique_results.append(r)
                
        return unique_results
