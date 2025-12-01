# -*- coding: utf-8 -*-
"""
Servicio principal de enriquecimiento web.

Coordina todo el flujo de búsqueda, evaluación y descarga de documentos.

Componentes:
- Búsqueda de recursos
- Evaluación de confiabilidad
- Descarga y validación
- Reingesta de documentos
"""

from typing import Dict, Any, List
from datetime import datetime

from ..core.agent.orchestrator import get_enrichment_orchestrator
from ..config.settings import get_settings


class EnrichmentService:
    """
    Servicio de enriquecimiento web.

    Coordina todo el proceso de enriquecimiento usando el agente orquestador.
    """

    def __init__(self):
        """Inicializa el servicio."""
        self.settings = get_settings()

    async def execute_enrichment(
        self,
        query: str,
        user_id: str,
        job_id: str,
        similarity_score: float,
        educational_level: str = "general",
        language: str = "spanish",
    ) -> Dict[str, Any]:
        """
        Ejecuta el flujo completo de enriquecimiento web.

        Args:
            query: Consulta de búsqueda.
            user_id: ID del usuario.
            job_id: ID del job.
            similarity_score: Score de similitud local (0-1).
            educational_level: Nivel educativo objetivo.
            language: Idioma deseado.

        Returns:
            Dict con información del enriquecimiento.
        """
        try:
            # Obtener orquestador del agente
            orchestrator = await get_enrichment_orchestrator()

            # Ejecutar pipeline del agente
            result = await orchestrator.execute_enrichment(
                query=query,
                user_id=user_id,
                job_id=job_id,
                similarity_score=similarity_score,
                educational_level=educational_level,
                language=language
            )

            return result

        except Exception as e:
            # Respuesta segura y estándar de error
            now = datetime.now().isoformat()

            return {
                "success": False,
                "job_id": job_id,
                "query": query,
                "documents_found": 0,
                "documents_downloaded": 0,
                "documents_ingested": 0,
                "confidence_scores": [],
                "status": "FAILED",
                "error": str(e),
                "started_at": now,
                "completed_at": now,
                "duration_seconds": 0
            }

    # ---------------------------------------------------------------------
    #  Métodos opcionales: estos se manejan por el agente
    #  pero los dejamos declarados para extender el servicio en el futuro.
    # ---------------------------------------------------------------------

    async def search_resources(
        self,
        query: str,
        language: str = "spanish",
        limit: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Busca recursos educativos (delegado al agente).

        Args:
            query: Consulta de búsqueda
            language: Idioma de búsqueda
            limit: Número máximo de resultados

        Returns:
            Lista de resultados
        """
        raise NotImplementedError(
            "La búsqueda de recursos es manejada internamente por el orquestador."
        )

    async def evaluate_source(
        self,
        url: str,
        title: str,
        snippet: str,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Evalúa confiabilidad de una fuente (delegado al agente).

        Args:
            url: URL
            title: Título del recurso
            snippet: Fragmento HTML o texto

        Returns:
            Dict con score y evaluación
        """
        raise NotImplementedError(
            "La evaluación de fuentes es manejada internamente por el orquestador."
        )

    async def download_and_validate(
        self,
        url: str,
        max_size_mb: int = 50
    ) -> Dict[str, Any]:
        """
        Descarga y valida documentos (delegado al agente).

        Args:
            url: URL del documento
            max_size_mb: Límite de tamaño permitido

        Returns:
            Dict con la info del documento
        """
        raise NotImplementedError(
            "La descarga y validación se maneja dentro del orquestador."
        )
