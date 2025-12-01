from typing import List
from urllib.parse import urlparse
from ..search.base import SearchResult

class ContentFilter:
    """Filtros de contenido y dominio."""
    
    EDUCATIONAL_DOMAINS = {
        '.edu', '.ac', '.gov', '.org', 
        'wikipedia.org', 'khanacademy.org', 'coursera.org', 'edx.org',
        'sciencedirect.com', 'researchgate.net', 'academia.edu',
        'eric.ed.gov', 'redalyc.org', 'scielo.org'
    }
    
    BLOCKED_DOMAINS = {
        'facebook.com', 'twitter.com', 'instagram.com', 'tiktok.com',
        'youtube.com', 'pinterest.com', 'reddit.com'
    }

    @classmethod
    def is_educational_domain(cls, url: str) -> bool:
        """Verifica si el dominio es educativo o confiable."""
        try:
            domain = urlparse(url).netloc.lower()
            
            # Verificar bloqueados
            if any(blocked in domain for blocked in cls.BLOCKED_DOMAINS):
                return False
                
            # Verificar permitidos
            if any(edu in domain for edu in cls.EDUCATIONAL_DOMAINS):
                return True
                
            return False
        except:
            return False

    @classmethod
    def filter_results(cls, results: List[SearchResult]) -> List[SearchResult]:
        """Filtra resultados manteniendo solo los de dominios educativos."""
        return [r for r in results if cls.is_educational_domain(r.url)]
