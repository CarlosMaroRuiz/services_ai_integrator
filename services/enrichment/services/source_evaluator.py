"""
Servicio de evaluación de fuentes.

Coordina el sistema de scoring de fuentes educativas.
Actúa como interfaz de alto nivel para las herramientas de evaluación.
"""

from typing import Dict, Any
from ..core.agent.tools.evaluation_tools import (
    DomainEvaluatorTool,
    AuthorityEvaluatorTool,
    RecencyEvaluatorTool,
    LicenseEvaluatorTool,
    MetricsEvaluatorTool,
    ConfidenceScoringTool
)


class SourceEvaluator:
    """
    Servicio para evaluar confiabilidad de fuentes.

    Combina múltiples criterios en un score final.
    """

    def __init__(self):
        """Inicializa evaluadores."""
        self.domain_eval = DomainEvaluatorTool()
        self.authority_eval = AuthorityEvaluatorTool()
        self.recency_eval = RecencyEvaluatorTool()
        self.license_eval = LicenseEvaluatorTool()
        self.metrics_eval = MetricsEvaluatorTool()
        self.confidence_tool = ConfidenceScoringTool()

    async def evaluate_source(
        self,
        url: str,
        title: str,
        snippet: str,
        author: str = None,
        publication_date: str = None,
        citations: int = None
    ) -> Dict[str, Any]:
        """
        Evalúa una fuente completamente.

        Args:
            url: URL de la fuente
            title: Título
            snippet: Fragmento
            author: Autor
            publication_date: Fecha de publicación
            citations: Número de citas

        Returns:
            Dict con scores y evaluación final
        """
        try:
            # Evaluar dominio
            domain_result = await self.domain_eval.execute(
                url=url,
                title=title,
                snippet=snippet
            )
            domain_score = domain_result.get("result", {}).get("score", 0)

            # Evaluar autoridad
            authority_result = await self.authority_eval.execute(
                url=url,
                title=title,
                author=author or ""
            )
            authority_score = authority_result.get("result", {}).get("score", 0)

            # Evaluar recencia
            recency_result = await self.recency_eval.execute(
                publication_date=publication_date
            )
            recency_score = recency_result.get("result", {}).get("score", 0)

            # Evaluar licencia
            license_result = await self.license_eval.execute(
                url=url,
                title=title
            )
            license_score = license_result.get("result", {}).get("score", 0)

            # Evaluar métricas
            metrics_result = await self.metrics_eval.execute(
                citations=citations or 0
            )
            metrics_score = metrics_result.get("result", {}).get("score", 0)

            # Calcular score final
            final_result = await self.confidence_tool.execute(
                domain_score=domain_score,
                authority_score=authority_score,
                recency_score=recency_score,
                license_score=license_score,
                metrics_score=metrics_score
            )

            return {
                "url": url,
                "title": title,
                "scores": {
                    "domain": domain_score,
                    "authority": authority_score,
                    "recency": recency_score,
                    "license": license_score,
                    "metrics": metrics_score
                },
                "final_score": final_result.get("result", {}).get("total_score", 0),
                "is_accepted": final_result.get("result", {}).get("is_accepted", False),
                "confidence_category": final_result.get("result", {}).get("confidence_category", "low")
            }

        except Exception as e:
            return {
                "url": url,
                "title": title,
                "error": str(e),
                "final_score": 0,
                "is_accepted": False
            }

    async def evaluate_domain(self, url: str) -> int:
        """Evalúa solo dominio. Retorna 0-30."""
        result = await self.domain_eval.execute(url=url, title="", snippet="")
        return result.get("result", {}).get("score", 0)

    async def evaluate_authority(self, author: str, url: str = "") -> int:
        """Evalúa solo autoridad. Retorna 0-20."""
        result = await self.authority_eval.execute(url=url, title="", author=author)
        return result.get("result", {}).get("score", 0)

    async def evaluate_recency(self, publication_date: str = None) -> int:
        """Evalúa solo recencia. Retorna 0-20."""
        result = await self.recency_eval.execute(publication_date=publication_date)
        return result.get("result", {}).get("score", 0)

    async def evaluate_license(self, url: str) -> int:
        """Evalúa solo licencia. Retorna 0-15."""
        result = await self.license_eval.execute(url=url, title="")
        return result.get("result", {}).get("score", 0)

    async def evaluate_metrics(self, citations: int = 0) -> int:
        """Evalúa solo métricas. Retorna 0-15."""
        result = await self.metrics_eval.execute(citations=citations)
        return result.get("result", {}).get("score", 0)
