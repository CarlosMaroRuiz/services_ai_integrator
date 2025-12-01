"""
Herramientas para envío de documentos al Servicio de Ingesta.

Implementa:
- Preparación de payload para reingesta
- Envío vía TCP al Servicio de Ingesta
- Rastreo de job en almacenamiento local
- Manejo de reintentos con backoff exponencial
"""

from typing import Dict, Any, Optional
from pydantic import BaseModel, Field
import json
from datetime import datetime
from pathlib import Path
from .base_tool import BaseTool, ToolInput


class ReingestionInput(ToolInput):
    """Parámetros para preparar reingesta."""

    file_path: str = Field(..., description="Ruta del archivo a reingestar")
    job_id: str = Field(..., description="ID del job de enriquecimiento")
    user_id: str = Field(..., description="ID del usuario")
    query: str = Field(..., description="Consulta original que generó el enriquecimiento")
    confidence_score: float = Field(..., description="Score de confiabilidad del documento")
    title: Optional[str] = Field(None, description="Título del documento")
    url: Optional[str] = Field(None, description="URL original del documento")


class TCPSendInput(ToolInput):
    """Parámetros para envío TCP."""

    payload: dict = Field(..., description="Payload serializado para Ingesta")
    host: str = Field(default="ingestion-service", description="Host del servicio de Ingesta")
    port: int = Field(default=5000, description="Puerto TCP del servicio de Ingesta")
    timeout_seconds: int = Field(default=10, description="Timeout de conexión")
    retry_count: int = Field(default=0, description="Intento actual (0-2)")


class ReingestionEnqueuerTool(BaseTool):
    """
    Prepara documento para envío al Servicio de Ingesta.

    Estructura el payload con:
    - Metadatos del documento
    - Información del job
    - Detalles del usuario
    - Score de confiabilidad
    - Ruta del archivo
    """

    @property
    def name(self) -> str:
        return "enqueue_for_reingestion"

    @property
    def description(self) -> str:
        return (
            "Prepara un documento enriquecido para envío al Servicio de Ingesta. "
            "Estructura payload con metadatos, calidad y trazabilidad. "
            "Retorna payload listo para envío TCP."
        )

    @property
    def input_schema(self) -> type[ToolInput]:
        return ReingestionInput

    async def _execute(self, **kwargs) -> Dict[str, Any]:
        file_path = kwargs.get("file_path")
        job_id = kwargs.get("job_id")
        user_id = kwargs.get("user_id")
        query = kwargs.get("query")
        confidence_score = kwargs.get("confidence_score", 0.0)
        title = kwargs.get("title")
        url = kwargs.get("url")

        if not all([file_path, job_id, user_id]):
            return {
                "success": False,
                "result": None,
                "error": "Parámetros requeridos incompletos",
                "metadata": {},
            }

        try:
            path = Path(file_path)

            if not path.exists():
                return {
                    "success": False,
                    "result": None,
                    "error": f"Archivo no existe: {file_path}",
                    "metadata": {},
                }

            file_format = path.suffix.lstrip(".").lower()
            size_bytes = path.stat().st_size
            size_mb = size_bytes / (1024 * 1024)

            payload = {
                "job_id": f"{job_id}_doc_{int(datetime.now().timestamp())}",
                "user_id": user_id,
                "source": "web_enrichment",
                "original_query": query,
                "document": {
                    "title": title or f"Documento enriquecido {job_id}",
                    "url": url,
                    "file_path": str(path),
                    "format": file_format,
                    "size_bytes": size_bytes,
                    "size_mb": round(size_mb, 2),
                    "confidence_score": confidence_score,
                },
                "metadata": {
                    "source_type": "web_enrichment",
                    "enrichment_date": datetime.now().isoformat(),
                    "confidence_category": self._get_confidence_category(confidence_score),
                },
                "priority": "HIGH" if confidence_score >= 0.85 else "NORMAL",
                "timestamp": datetime.now().isoformat(),
            }

            return {
                "success": True,
                "result": {
                    "payload": payload,
                    "payload_size_bytes": len(json.dumps(payload).encode()),
                    "ready_for_tcp": True,
                },
                "error": None,
                "metadata": {
                    "job_id": payload["job_id"],
                    "file_size_mb": size_mb,
                    "confidence_score": confidence_score,
                },
            }

        except Exception as e:
            return {
                "success": False,
                "result": None,
                "error": f"Error preparando reingesta: {str(e)}",
                "metadata": {},
            }

    def _get_confidence_category(self, score: float) -> str:
        if score >= 0.85:
            return "very_high"
        elif score >= 0.70:
            return "high"
        elif score >= 0.60:
            return "moderate"
        return "low"


class TCPSenderTool(BaseTool):
    """
    Envía documento al Servicio de Ingesta vía TCP.

    Protocolo:
    - Formato: [4-byte length (big-endian)][JSON payload]
    - Reintentos: 3 con backoff exponencial
    """

    @property
    def name(self) -> str:
        return "send_via_tcp"

    @property
    def description(self) -> str:
        return (
            "Envía documento al Servicio de Ingesta vía TCP. "
            "Formato: [4-byte length][JSON]. "
            "Incluye reintentos con backoff exponencial."
        )

    @property
    def input_schema(self) -> type[ToolInput]:
        return TCPSendInput

    async def _execute(self, **kwargs) -> Dict[str, Any]:
        payload = kwargs.get("payload")
        host = kwargs.get("host")
        port = kwargs.get("port")
        timeout_seconds = kwargs.get("timeout_seconds")
        retry_count = kwargs.get("retry_count", 0)

        if not isinstance(payload, dict):
            return {
                "success": False,
                "result": None,
                "error": "Payload vacío o inválido",
                "metadata": {},
            }

        try:
            import socket
            import struct

            json_bytes = json.dumps(payload).encode("utf-8")
            header = struct.pack(">I", len(json_bytes))
            message = header + json_bytes

            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(timeout_seconds)

                sock.connect((host, port))
                sock.sendall(message)

                response_header = sock.recv(4)
                if len(response_header) == 4:
                    resp_len = struct.unpack(">I", response_header)[0]
                    response_data = sock.recv(resp_len)
                    response_json = json.loads(response_data.decode("utf-8"))
                else:
                    response_json = {"status": "RECEIVED"}

                sock.close()

                return {
                    "success": True,
                    "result": {
                        "status": "SENT",
                        "host": host,
                        "port": port,
                        "message_size_bytes": len(message),
                        "response": response_json,
                        "job_id": payload.get("job_id"),
                    },
                    "error": None,
                    "metadata": {
                        "tcp_send": True,
                        "attempt": retry_count + 1,
                        "success": True,
                    },
                }

            except Exception as exc:
                raise ConnectionError(str(exc))

        except ConnectionError as e:
            return {
                "success": False,
                "result": None,
                "error": str(e),
                "metadata": {
                    "tcp_send": True,
                    "attempt": retry_count + 1,
                    "should_retry": retry_count < 2,
                    "next_retry_wait_seconds": 2 ** (retry_count + 1),
                },
            }

        except Exception as e:
            return {
                "success": False,
                "result": None,
                "error": f"Error enviando TCP: {str(e)}",
                "metadata": {},
            }


class JobTrackerTool(BaseTool):
    """
    Rastrea estado de jobs de enriquecimiento en almacenamiento local.
    """

    def __init__(self):
        self.jobs_file = Path("/tmp/web_enrichment/jobs.json")
        self.jobs_file.parent.mkdir(parents=True, exist_ok=True)
        self._ensure_jobs_file()

    def _ensure_jobs_file(self):
        if not self.jobs_file.exists():
            self.jobs_file.write_text(json.dumps({}))

    @property
    def name(self) -> str:
        return "track_job"

    @property
    def description(self) -> str:
        return (
            "Rastrea estado de un job de enriquecimiento. "
            "Registra: estado, timestamps, documentos y errores."
        )

    @property
    def input_schema(self) -> type[ToolInput]:
        class JobTrackInput(ToolInput):
            job_id: str = Field(..., description="ID del job")
            status: str = Field(..., description="Estado: QUEUED, PROCESSING, COMPLETED, FAILED")
            documents_count: int = Field(default=0, description="Número de documentos")
            error: Optional[str] = Field(None, description="Mensaje de error si aplica")

        return JobTrackInput

    async def _execute(self, **kwargs) -> Dict[str, Any]:
        job_id = kwargs.get("job_id")
        status = kwargs.get("status")
        documents_count = kwargs.get("documents_count", 0)
        error = kwargs.get("error")

        if not job_id or not status:
            return {
                "success": False,
                "result": None,
                "error": "job_id y status requeridos",
                "metadata": {},
            }

        try:
            jobs_data = json.loads(self.jobs_file.read_text())

            if job_id in jobs_data:
                job_entry = jobs_data[job_id]
                job_entry["status"] = status
                job_entry["updated_at"] = datetime.now().isoformat()
                job_entry["documents_count"] = documents_count
                if error:
                    job_entry["error"] = error
            else:
                job_entry = {
                    "job_id": job_id,
                    "status": status,
                    "created_at": datetime.now().isoformat(),
                    "updated_at": datetime.now().isoformat(),
                    "documents_count": documents_count,
                }
                if error:
                    job_entry["error"] = error

                jobs_data[job_id] = job_entry

            self.jobs_file.write_text(json.dumps(jobs_data, indent=2))

            return {
                "success": True,
                "result": {"job_id": job_id, "status": status},
                "error": None,
                "metadata": {"job_tracking": True},
            }

        except Exception as e:
            return {
                "success": False,
                "result": None,
                "error": f"Error rastreando job: {str(e)}",
                "metadata": {},
            }
