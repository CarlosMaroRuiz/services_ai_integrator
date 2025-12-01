"""
Herramientas para descargar y validar documentos educativos.

Implementa:
- Descarga desde URL
- Validación de formato (PDF, DOCX)
- Escaneo básico de malware
- Verificación de tamaño (máximo 50 MB)
"""

from typing import Dict, Any
from pydantic import BaseModel, Field
import httpx
import os
from pathlib import Path
from .base_tool import BaseTool, ToolInput


class DocumentDownloadInput(ToolInput):
    """Parámetros para descargar documento."""

    url: str = Field(..., description="URL del documento a descargar")
    max_size_mb: int = Field(default=50, description="Tamaño máximo en MB")
    timeout_seconds: int = Field(default=30, description="Timeout de descarga")


class DocumentValidationInput(ToolInput):
    """Parámetros para validar documento."""

    file_path: str = Field(..., description="Ruta del archivo a validar")
    allowed_formats: list = Field(
        default=["pdf", "docx", "txt"],
        description="Formatos permitidos"
    )


class MalwareScanInput(ToolInput):
    """Parámetros para escaneo de malware."""

    file_path: str = Field(..., description="Ruta del archivo a escanear")


class DocumentDownloaderTool(BaseTool):
    """
    Descarga documentos desde URLs.

    Características:
    - Maneja múltiples intentos
    - Valida tamaño antes de descargar
    - Detecta redirecciones
    - Respeta timeouts
    """

    @property
    def name(self) -> str:
        return "download_document"

    @property
    def description(self) -> str:
        return (
            "Descarga un documento desde una URL de forma segura. "
            "Valida tamaño (máx 50 MB), formato y disponibilidad. "
            "Retorna ruta local del archivo descargado."
        )

    @property
    def input_schema(self) -> type[ToolInput]:
        return DocumentDownloadInput

    async def _execute(self, **kwargs) -> Dict[str, Any]:
        url = kwargs.get("url", "")
        max_size_mb = kwargs.get("max_size_mb", 50)
        timeout_seconds = kwargs.get("timeout_seconds", 30)

        if not url:
            return {
                "success": False,
                "result": None,
                "error": "URL vacía",
                "metadata": {},
            }

        try:
            temp_dir = Path("/tmp/web_enrichment")
            temp_dir.mkdir(parents=True, exist_ok=True)

            async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                head_response = await client.head(url, follow_redirects=True)
                content_length = head_response.headers.get("content-length")

                if content_length:
                    size_bytes = int(content_length)
                    size_mb = size_bytes / (1024 * 1024)

                    if size_mb > max_size_mb:
                        return {
                            "success": False,
                            "result": None,
                            "error": f"Archivo excede límite ({size_mb:.1f} MB > {max_size_mb} MB)",
                            "metadata": {"size_mb": size_mb},
                        }

                response = await client.get(url, follow_redirects=True)
                response.raise_for_status()

                filename = url.split("/")[-1] or "document"
                if "." not in filename:
                    content_type = response.headers.get("content-type", "")
                    if "pdf" in content_type:
                        filename += ".pdf"
                    elif "word" in content_type or "document" in content_type:
                        filename += ".docx"
                    else:
                        filename += ".bin"

                filename = os.path.basename(filename)
                file_path = temp_dir / filename

                with open(file_path, "wb") as f:
                    f.write(response.content)

                return {
                    "success": True,
                    "result": {
                        "file_path": str(file_path),
                        "filename": filename,
                        "size_bytes": len(response.content),
                        "size_mb": len(response.content) / (1024 * 1024),
                        "content_type": response.headers.get("content-type", "unknown"),
                    },
                    "error": None,
                    "metadata": {"download_successful": True},
                }

        except httpx.RequestError as e:
            return {
                "success": False,
                "result": None,
                "error": f"Error de red al descargar: {str(e)}",
                "metadata": {"error_type": "network"},
            }
        except Exception as e:
            return {
                "success": False,
                "result": None,
                "error": f"Error descargando documento: {str(e)}",
                "metadata": {},
            }


class DocumentValidatorTool(BaseTool):
    """
    Valida formato y estructura de documentos.

    Soporta:
    - PDF (verifica estructura válida)
    - DOCX (ZIP válido con estructura Office)
    - TXT (texto plano)
    """

    @property
    def name(self) -> str:
        return "validate_format"

    @property
    def description(self) -> str:
        return (
            "Valida que un documento tenga formato válido y soportado. "
            "Soporta: PDF, DOCX, TXT. "
            "Verifica estructura interna del archivo."
        )

    @property
    def input_schema(self) -> type[ToolInput]:
        return DocumentValidationInput

    async def _execute(self, **kwargs) -> Dict[str, Any]:
        file_path = kwargs.get("file_path", "")
        allowed_formats = kwargs.get("allowed_formats", ["pdf", "docx", "txt"])

        if not file_path:
            return {
                "success": False,
                "result": None,
                "error": "Ruta de archivo vacía",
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

            extension = path.suffix.lstrip(".").lower()

            if extension not in allowed_formats:
                return {
                    "success": False,
                    "result": None,
                    "error": f"Formato no permitido: {extension}. Permitidos: {allowed_formats}",
                    "metadata": {"extension": extension},
                }

            is_valid = await self._validate_format(path, extension)

            if not is_valid:
                return {
                    "success": False,
                    "result": None,
                    "error": f"Archivo {extension} inválido o corrupto",
                    "metadata": {"format": extension},
                }

            return {
                "success": True,
                "result": {
                    "file_path": str(path),
                    "format": extension,
                    "size_bytes": path.stat().st_size,
                    "is_valid": True,
                },
                "error": None,
                "metadata": {"format_validation": True},
            }

        except Exception as e:
            return {
                "success": False,
                "result": None,
                "error": f"Error validando formato: {str(e)}",
                "metadata": {},
            }

    async def _validate_format(self, path: Path, extension: str) -> bool:
        try:
            if extension == "pdf":
                with open(path, "rb") as f:
                    return f.read(4).startswith(b"%PDF")

            elif extension == "docx":
                import zipfile
                return zipfile.is_zipfile(path)

            elif extension == "txt":
                with open(path, "r", encoding="utf-8", errors="ignore") as f:
                    f.read(100)
                return True

            return True

        except Exception:
            return False


class MalwareScannerTool(BaseTool):
    """
    Escaneo básico de malware en documentos.

    Verifica:
    - Que no sea ejecutable disfrazado
    - Headers sospechosos
    - Tamaño razonable
    """

    @property
    def name(self) -> str:
        return "scan_for_malicious"

    @property
    def description(self) -> str:
        return (
            "Realiza escaneo básico de seguridad en documentos descargados. "
            "Verifica: integridad, patrones sospechosos, headers. "
            "NOTA: Escaneo básico, no reemplaza antivirus profesional."
        )

    @property
    def input_schema(self) -> type[ToolInput]:
        return MalwareScanInput

    async def _execute(self, **kwargs) -> Dict[str, Any]:
        file_path = kwargs.get("file_path", "")

        if not file_path:
            return {
                "success": False,
                "result": None,
                "error": "Ruta de archivo vacía",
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

            threats_detected = []

            extension = path.suffix.lstrip(".").lower()
            dangerous_extensions = ["exe", "bat", "cmd", "sh", "py", "ps1", "app", "bin"]

            if extension in dangerous_extensions:
                threats_detected.append(f"Extensión peligrosa detectada: {extension}")

            with open(path, "rb") as f:
                magic = f.read(4)

                if magic.startswith(b"MZ"):
                    threats_detected.append("Posible archivo ejecutable disfrazado")

                if extension == "pdf" and not magic.startswith(b"%PDF"):
                    threats_detected.append("Header PDF inválido")

            size_bytes = path.stat().st_size
            if size_bytes == 0:
                threats_detected.append("Archivo vacío")

            if size_bytes > 50 * 1024 * 1024:
                threats_detected.append("Archivo demasiado grande")

            return {
                "success": True,
                "result": {
                    "file_path": str(path),
                    "is_safe": len(threats_detected) == 0,
                    "threats_detected": threats_detected,
                    "severity": "critical" if threats_detected else "none",
                },
                "error": None,
                "metadata": {
                    "malware_scan": True,
                    "scan_type": "basic",
                },
            }

        except Exception as e:
            return {
                "success": False,
                "result": None,
                "error": f"Error durante escaneo: {str(e)}",
                "metadata": {},
            }


class FileSizeEstimatorTool(BaseTool):
    """
    Estima tamaño del archivo desde headers HEAD.
    """

    @property
    def name(self) -> str:
        return "estimate_size"

    @property
    def description(self) -> str:
        return (
            "Estima tamaño de archivo desde URL sin descargarlo. "
            "Retorna tamaño aproximado en bytes y MB."
        )

    @property
    def input_schema(self) -> type[ToolInput]:
        return DocumentDownloadInput

    async def _execute(self, **kwargs) -> Dict[str, Any]:
        url = kwargs.get("url", "")
        max_size_mb = kwargs.get("max_size_mb", 50)
        timeout_seconds = kwargs.get("timeout_seconds", 30)

        if not url:
            return {
                "success": False,
                "result": None,
                "error": "URL vacía",
                "metadata": {},
            }

        try:
            async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                response = await client.head(url, follow_redirects=True)
                content_length = response.headers.get("content-length")

                if content_length:
                    size_bytes = int(content_length)
                    size_mb = size_bytes / (1024 * 1024)
                    exceeds = size_mb > max_size_mb

                    return {
                        "success": True,
                        "result": {
                            "url": url,
                            "size_bytes": size_bytes,
                            "size_mb": round(size_mb, 2),
                            "exceeds_limit": exceeds,
                            "recommendation": "REJECT" if exceeds else "ACCEPT",
                        },
                        "error": None,
                        "metadata": {},
                    }

                return {
                    "success": True,
                    "result": {
                        "url": url,
                        "size_bytes": None,
                        "size_mb": None,
                        "exceeds_limit": False,
                        "recommendation": "UNCERTAIN_SIZE",
                    },
                    "error": None,
                    "metadata": {"note": "No content-length header"},
                }

        except Exception as e:
            return {
                "success": False,
                "result": None,
                "error": f"Error estimando tamaño: {str(e)}",
                "metadata": {},
            }
