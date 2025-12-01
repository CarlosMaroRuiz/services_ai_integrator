# -*- coding: utf-8 -*-
"""
Controlador HTTP para enriquecimiento web.

Gestiona solicitudes HTTP y coordina con servicios subyacentes.

Responsabilidades:
- Validar solicitudes entrantes
- Coordinar ejecución de enriquecimiento
- Retornar respuestas formateadas
- Manejo de errores
"""

from typing import Dict, Any, Optional
from datetime import datetime

from ..services.enrichment_service import EnrichmentService
from ..storage.job_tracker import JobTracker
from ..config.settings import get_settings


class EnrichmentController:
    """
    Controlador para solicitudes de enriquecimiento web.

    Actúa como intermediario entre HTTP y la lógica de negocio.
    """

    def __init__(self):
        """Inicializa el controlador."""
        self.service = EnrichmentService()
        self.job_tracker = JobTracker()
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
        Ejecuta el proceso de enriquecimiento web.

        Args:
            query: Consulta de búsqueda.
            user_id: ID del usuario.
            job_id: ID único del job.
            similarity_score: Score de similitud (0-1).
            educational_level: Nivel educativo.
            language: Idioma.

        Returns:
            Dict con el resultado del enriquecimiento.
        """
        try:
            # Validar entrada
            self._validate_input(
                query=query,
                user_id=user_id,
                similarity_score=similarity_score
            )

            # Registrar inicio del job
            await self.job_tracker.create_job(
                job_id=job_id,
                payload={
                    "user_id": user_id,
                    "query": query,
                    "similarity_score": similarity_score,
                    "educational_level": educational_level,
                    "language": language,
                    "status": "PROCESSING"
                }
            )

            # Ejecutar servicio
            result = await self.service.execute_enrichment(
                query=query,
                user_id=user_id,
                job_id=job_id,
                similarity_score=similarity_score,
                educational_level=educational_level,
                language=language
            )

            # Actualizar job
            await self.job_tracker.update_job(
                job_id=job_id,
                data={
                    "status": result.get("status", "COMPLETED"),
                    "documents_found": result.get("documents_found", 0),
                    "documents_downloaded": result.get("documents_downloaded", 0),
                    "documents_ingested": result.get("documents_ingested", 0)
                }
            )

            return result

        except ValueError as e:
            # Error de validación
            error_msg = str(e)
            await self.job_tracker.update_job(
                job_id=job_id,
                data={
                    "status": "FAILED",
                    "error": error_msg
                }
            )
            return self._build_error_response(
                job_id, query, error_msg
            )

        except Exception as e:
            # Error inesperado
            error_msg = f"Error en enriquecimiento: {str(e)}"
            await self.job_tracker.update_job(
                job_id=job_id,
                data={
                    "status": "FAILED",
                    "error": error_msg
                }
            )
            return self._build_error_response(
                job_id, query, error_msg
            )

    async def get_job_status(self, job_id: str) -> Optional[Dict[str, Any]]:
        """
        Obtiene el estado de un job.

        Args:
            job_id: ID del job

        Returns:
            Dict con el estado o None si no existe.
        """
        try:
            return await self.job_tracker.get_job(job_id)
        except Exception:
            return None

    # ------------------------------------------------------------
    #   VALIDACIÓN
    # ------------------------------------------------------------
    def _validate_input(
        self,
        query: str,
        user_id: str,
        similarity_score: float
    ) -> None:
        """
        Valida la entrada de la solicitud.

        Raises:
            ValueError si la validación falla.
        """
        if not query or not query.strip():
            raise ValueError("La consulta no puede estar vacía.")

        if not user_id or not user_id.strip():
            raise ValueError("El user_id no puede estar vacío.")

        if not isinstance(similarity_score, (int, float)):
            raise ValueError("similarity_score debe ser un número.")

        if similarity_score < 0 or similarity_score > 1:
            raise ValueError("similarity_score debe estar entre 0 y 1.")

    # ------------------------------------------------------------
    #   RESPUESTA DE ERROR UNIFICADA
    # ------------------------------------------------------------
    def _build_error_response(
        self,
        job_id: str,
        query: str,
        error_msg: str
    ) -> Dict[str, Any]:
        """
        Construye una respuesta estándar de error.
        """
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
            "error": error_msg,
            "started_at": now,
            "completed_at": now,
            "duration_seconds": 0
        }
