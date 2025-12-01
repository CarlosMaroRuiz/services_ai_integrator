"""
Servicio de manejo de documentos.

Coordina descarga, validación y seguridad de documentos.
Interfaz de alto nivel para herramientas de documentos.
"""

from typing import Dict, Any, Optional
from ..core.agent.tools.document_tools import (
    DocumentDownloaderTool,
    DocumentValidatorTool,
    MalwareScannerTool,
    FileSizeEstimatorTool
)


class DocumentHandler:
    """
    Servicio para descargar y validar documentos.

    Garantiza seguridad y calidad de archivos.
    """

    def __init__(self):
        """Inicializa herramientas de documentos."""
        self.downloader = DocumentDownloaderTool()
        self.validator = DocumentValidatorTool()
        self.malware_scanner = MalwareScannerTool()
        self.size_estimator = FileSizeEstimatorTool()

    async def download_and_validate(
        self,
        url: str,
        max_size_mb: int = 50,
        timeout_seconds: int = 30
    ) -> Dict[str, Any]:
        """
        Descarga y valida documento completamente.

        Args:
            url: URL del documento
            max_size_mb: Tamaño máximo permitido
            timeout_seconds: Timeout de descarga

        Returns:
            Dict con información del documento o error
        """
        try:
            # 1. Estimar tamaño
            size_result = await self.size_estimator.execute(
                url=url,
                max_size_mb=max_size_mb
            )

            if not size_result.get("result", {}).get("success", False):
                return {
                    "success": False,
                    "url": url,
                    "error": "Documento excede tamaño máximo"
                }

            # 2. Descargar
            download_result = await self.downloader.execute(
                url=url,
                max_size_mb=max_size_mb,
                timeout_seconds=timeout_seconds
            )

            if not download_result.get("result", {}).get("success", False):
                return {
                    "success": False,
                    "url": url,
                    "error": "Error descargando documento"
                }

            file_path = download_result.get("result", {}).get("file_path")

            # 3. Validar formato
            validation_result = await self.validator.execute(
                file_path=file_path,
                allowed_formats=["pdf", "docx", "txt"]
            )

            if not validation_result.get("result", {}).get("is_valid", False):
                return {
                    "success": False,
                    "url": url,
                    "file_path": file_path,
                    "error": "Formato de documento inválido"
                }

            # 4. Escanear malware
            scan_result = await self.malware_scanner.execute(
                file_path=file_path
            )

            if not scan_result.get("result", {}).get("is_safe", False):
                return {
                    "success": False,
                    "url": url,
                    "file_path": file_path,
                    "error": "Documento contiene amenazas de seguridad"
                }

            # Éxito
            return {
                "success": True,
                "url": url,
                "file_path": file_path,
                "filename": download_result.get("result", {}).get("filename"),
                "size_bytes": download_result.get("result", {}).get("size_bytes"),
                "format": validation_result.get("result", {}).get("format"),
                "is_safe": True
            }

        except Exception as e:
            return {
                "success": False,
                "url": url,
                "error": str(e)
            }

    async def estimate_size(
        self,
        url: str,
        max_size_mb: int = 50
    ) -> Dict[str, Any]:
        """
        Estima tamaño de documento.

        Args:
            url: URL del documento
            max_size_mb: Tamaño máximo permitido

        Returns:
            Dict con información de tamaño
        """
        result = await self.size_estimator.execute(
            url=url,
            max_size_mb=max_size_mb
        )
        return result.get("result", {})

    async def validate_format(
        self,
        file_path: str,
        allowed_formats: list = None
    ) -> Dict[str, Any]:
        """
        Valida formato de archivo.

        Args:
            file_path: Ruta del archivo
            allowed_formats: Formatos permitidos

        Returns:
            Dict con información de validación
        """
        if allowed_formats is None:
            allowed_formats = ["pdf", "docx", "txt"]

        result = await self.validator.execute(
            file_path=file_path,
            allowed_formats=allowed_formats
        )
        return result.get("result", {})

    async def scan_malware(
        self,
        file_path: str
    ) -> Dict[str, Any]:
        """
        Escanea documento por malware.

        Args:
            file_path: Ruta del archivo

        Returns:
            Dict con resultado del escaneo
        """
        result = await self.malware_scanner.execute(
            file_path=file_path
        )
        return result.get("result", {})
