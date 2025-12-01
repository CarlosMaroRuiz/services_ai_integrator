"""
Servicio de cola de reingesta.

Gestiona documentos listos para ser enviados al servicio de ingesta.
Mantiene estado y proporciona interfaz para encolar y procesar.
"""

from typing import Dict, Any, List, Optional
from datetime import datetime
from ..core.agent.tools.ingestion_tools import (
    ReingestionEnqueuerTool,
    TCPSenderTool,
    JobTrackerTool
)


class ReingestionQueue:
    """
    Servicio para gestionar cola de reingesta.

    Coordina preparación y envío de documentos al servicio de ingesta.
    """

    def __init__(self):
        """Inicializa herramientas de reingesta."""
        self.enqueuer = ReingestionEnqueuerTool()
        self.tcp_sender = TCPSenderTool()
        self.job_tracker = JobTrackerTool()
        self.queue: List[Dict[str, Any]] = []

    async def enqueue_document(
        self,
        file_path: str,
        job_id: str,
        user_id: str,
        query: str,
        confidence_score: float,
        title: str = None,
        url: str = None
    ) -> Dict[str, Any]:
        """
        Encola documento para reingesta.

        Args:
            file_path: Ruta del archivo
            job_id: ID del job
            user_id: ID del usuario
            query: Consulta original
            confidence_score: Score de confianza (0-100)
            title: Título del documento
            url: URL de origen

        Returns:
            Dict con payload preparado
        """
        try:
            # Preparar payload
            result = await self.enqueuer.execute(
                file_path=file_path,
                job_id=job_id,
                user_id=user_id,
                query=query,
                confidence_score=confidence_score,
                title=title or "",
                url=url or ""
            )

            if result.get("result", {}).get("success", False):
                payload = result.get("result", {}).get("payload")

                # Agregar a cola local
                self.queue.append({
                    "job_id": job_id,
                    "file_path": file_path,
                    "payload": payload,
                    "status": "QUEUED",
                    "created_at": datetime.now().isoformat(),
                    "ready_for_tcp": result.get("result", {}).get("ready_for_tcp", False)
                })

                return {
                    "success": True,
                    "job_id": job_id,
                    "payload": payload,
                    "queue_size": len(self.queue)
                }
            else:
                return {
                    "success": False,
                    "job_id": job_id,
                    "error": "Error preparando payload"
                }

        except Exception as e:
            return {
                "success": False,
                "job_id": job_id,
                "error": str(e)
            }

    async def send_to_ingestion(
        self,
        payload: Dict[str, Any],
        host: str = "ingestion-service",
        port: int = 5000,
        timeout_seconds: int = 10,
        retry_attempts: int = 3
    ) -> Dict[str, Any]:
        """
        Envía documento a servicio de ingesta.

        Args:
            payload: Payload preparado
            host: Host del servicio de ingesta
            port: Puerto del servicio de ingesta
            timeout_seconds: Timeout de envío
            retry_attempts: Número de reintentos

        Returns:
            Dict con resultado del envío
        """
        try:
            result = await self.tcp_sender.execute(
                payload=payload,
                host=host,
                port=port,
                timeout=timeout_seconds,
                retry_count=retry_attempts
            )

            return {
                "success": result.get("result", {}).get("success", False),
                "status": result.get("result", {}).get("status", "FAILED"),
                "response": result.get("result", {}).get("response"),
                "attempts": result.get("result", {}).get("attempts", 0)
            }

        except Exception as e:
            return {
                "success": False,
                "status": "FAILED",
                "error": str(e)
            }

    async def track_job(
        self,
        job_id: str,
        status: str,
        documents_count: int = 0,
        error: str = None
    ) -> Dict[str, Any]:
        """
        Registra estado del job en tracking.

        Args:
            job_id: ID del job
            status: Estado del job (QUEUED, PROCESSING, COMPLETED, FAILED)
            documents_count: Cantidad de documentos
            error: Error si aplica

        Returns:
            Dict con resultado del tracking
        """
        try:
            result = await self.job_tracker.execute(
                job_id=job_id,
                status=status,
                documents_count=documents_count,
                error=error or ""
            )

            return {
                "success": result.get("result", {}).get("tracked", False),
                "job_id": job_id,
                "status": status,
                "timestamp": datetime.now().isoformat()
            }

        except Exception as e:
            return {
                "success": False,
                "job_id": job_id,
                "error": str(e)
            }

    async def get_queue_size(self) -> int:
        """Obtiene tamaño actual de la cola."""
        return len(self.queue)

    async def get_queued_items(self) -> List[Dict[str, Any]]:
        """Obtiene items en la cola."""
        return self.queue.copy()

    async def clear_processed(self) -> None:
        """Limpia items ya procesados."""
        self.queue = [
            item for item in self.queue
            if item.get("status") == "QUEUED"
        ]
