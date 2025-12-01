from typing import List
from datetime import datetime
from urllib.parse import urlparse
from ..search.base import SearchResult
from .filters import ContentFilter

class ReliabilityScorer:
    """Calculadora de puntuación de confiabilidad."""
    
    @staticmethod
    def calculate_score(result: SearchResult) -> float:
        """
        Calcula score de 0.0 a 1.0
        
        Factores:
        - Dominio educativo (.edu, .gov): +0.4
        - Dominio org (.org): +0.2
        - Recencia (últimos 5 años): +0.2
        - HTTPS: +0.1
        - Snippet relevante (longitud > 50): +0.1
        """
        score = 0.0
        url = result.url.lower()
        domain = urlparse(url).netloc
        
        # 1. Dominio
        if '.edu' in domain or '.gov' in domain or '.ac.' in domain:
            score += 0.4
        elif '.org' in domain:
            score += 0.2
        elif ContentFilter.is_educational_domain(url):
            score += 0.3
            
        # 2. HTTPS
        if url.startswith('https://'):
            score += 0.1
            
        # 3. Recencia (si está disponible en metadata)
        pub_year = result.metadata.get('publication_date')
        if pub_year:
            try:
                year = int(str(pub_year)[:4])
                current_year = datetime.now().year
                if current_year - year <= 5:
                    score += 0.2
                elif current_year - year <= 10:
                    score += 0.1
            except:
                pass
        
        # 4. Calidad del snippet
        if len(result.snippet) > 50:
            score += 0.1
            
        # Normalizar a máximo 1.0
        return min(score, 1.0)

    @classmethod
    def score_results(cls, results: List[SearchResult]) -> List[SearchResult]:
        """Asigna score a una lista de resultados y los ordena."""
        for result in results:
            result.score = cls.calculate_score(result)
            
        # Ordenar por score descendente
        return sorted(results, key=lambda x: x.score, reverse=True)
