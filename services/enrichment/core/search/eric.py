from typing import List
import aiohttp
import logging
from .base import SearchProvider, SearchResult

logger = logging.getLogger(__name__)

class ERICProvider(SearchProvider):
    """Proveedor de búsqueda usando ERIC (Institute of Education Sciences)."""
    
    def __init__(self):
        self.base_url = "https://api.ies.ed.gov/eric"

    @property
    def name(self) -> str:
        return "eric"

    async def search(self, query: str, limit: int = 10) -> List[SearchResult]:
        """Realiza búsqueda en ERIC API."""
        # Nota: ERIC API requiere formato específico.
        # Esta es una implementación simplificada asumiendo acceso público básico.
        params = {
            "search": query,
            "format": "json",
            "rows": limit
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(self.base_url, params=params) as response:
                    if response.status != 200:
                        logger.error(f"ERIC error status: {response.status}")
                        return []
                    
                    # ERIC a veces devuelve text/plain
                    try:
                        data = await response.json(content_type=None)
                    except Exception as e:
                        logger.error(f"ERIC invalid JSON: {e}")
                        return []

                    docs = data.get("response", {}).get("docs", [])
                    
                    formatted_results = []
                    for doc in docs:
                        formatted_results.append(SearchResult(
                            title=doc.get("title", ""),
                            url=f"https://eric.ed.gov/?id={doc.get('id', '')}", # Construir URL pública
                            snippet=doc.get("description", "") or doc.get("abstract", ""),
                            source=self.name,
                            metadata={
                                "author": doc.get("author", []),
                                "publication_date": doc.get("publicationdateyear", "")
                            }
                        ))
                    
                    return formatted_results
                    
        except Exception as e:
            logger.error(f"Error en ERIC search: {str(e)}")
            return []
