from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from pydantic import BaseModel

class SearchResult(BaseModel):
    """Modelo estandarizado para resultados de búsqueda."""
    title: str
    url: str
    snippet: str
    source: str
    score: float = 0.0
    metadata: Dict[str, Any] = {}

class SearchProvider(ABC):
    """Clase base abstracta para proveedores de búsqueda."""
    
    @abstractmethod
    async def search(self, query: str, limit: int = 10) -> List[SearchResult]:
        """
        Realiza una búsqueda.
        
        Args:
            query: Término de búsqueda
            limit: Número máximo de resultados
            
        Returns:
            Lista de SearchResult
        """
        pass
    
    @property
    @abstractmethod
    def name(self) -> str:
        """Nombre del proveedor."""
        pass
