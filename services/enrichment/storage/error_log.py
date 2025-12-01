"""
Sistema de registro de errores.

Mantiene log de errores en archivos y memoria.
Proporciona búsqueda y análisis de errores.
"""

import json
import asyncio
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, List, Optional


class ErrorLog:
    """
    Sistema centralizado de logging de errores.

    Registra errores con contexto y permite análisis posteriores.
    """

    _instance = None
    _file_path = Path("/tmp/web_enrichment/errors.log")

    def __init__(self):
        """Inicializa el log de errores, cargando los existentes."""
        self.errors: List[Dict[str, Any]] = []
        self.lock = asyncio.Lock()
        self._load_from_disk()

    @classmethod
    def get_instance(cls):
        """Implementación del patrón singleton."""
        if cls._instance is None:
            cls._instance = ErrorLog()
        return cls._instance

    # ================================================================
    #  CARGA Y GUARDADO EN DISCO
    # ================================================================

    def _load_from_disk(self) -> None:
        """Carga errores desde el archivo de disco (si existe)."""
        if self._file_path.exists():
            try:
                raw = self._file_path.read_text(encoding="utf-8")
                lines = raw.split("\n")
                self.errors = [
                    json.loads(line) for line in lines if line.strip()
                ]
            except Exception:
                # Si hay archivos corruptos o inválidos, no se detiene el sistema
                self.errors = []

    def _save_to_disk(self) -> None:
        """Guarda el log completo en disco."""
        self._file_path.parent.mkdir(parents=True, exist_ok=True)
        lines = [json.dumps(error, ensure_ascii=False) for error in self.errors]
        self._file_path.write_text("\n".join(lines), encoding="utf-8")

    # ================================================================
    #  REGISTRO DE ERRORES
    # ================================================================

    async def log_error(
        self,
        job_id: str,
        error_type: str,
        message: str,
        context: Dict[str, Any] = None,
        user_id: str = None
    ) -> None:
        """
        Registra un error con metadata.

        Args:
            job_id: ID del job asociado
            error_type: Tipo de excepción
            message: Mensaje descriptivo
            context: Contexto adicional
            user_id: ID del usuario (opcional)
        """
        async with self.lock:
            error_record = {
                "timestamp": datetime.now().isoformat(),
                "job_id": job_id,
                "error_type": error_type,
                "message": message,
                "context": context or {},
                "user_id": user_id
            }

            self.errors.append(error_record)

            # Mantiene solo los últimos 1000 errores
            if len(self.errors) > 1000:
                self.errors = self.errors[-1000:]

            self._save_to_disk()

    # ================================================================
    #  CONSULTAS Y FILTROS
    # ================================================================

    async def get_errors(
        self,
        limit: int = 100,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """Retorna errores paginados."""
        async with self.lock:
            return self.errors[offset:offset + limit]

    async def get_errors_by_job(
        self,
        job_id: str
    ) -> List[Dict[str, Any]]:
        """Obtiene errores correspondientes a un job específico."""
        async with self.lock:
            return [
                error for error in self.errors
                if error.get("job_id") == job_id
            ]

    async def get_errors_by_user(
        self,
        user_id: str,
        hours: int = 24
    ) -> List[Dict[str, Any]]:
        """Obtiene errores de un usuario dentro de un período de horas."""
        async with self.lock:
            cutoff = datetime.now() - timedelta(hours=hours)
            return [
                error for error in self.errors
                if error.get("user_id") == user_id
                and datetime.fromisoformat(error.get("timestamp", "")) > cutoff
            ]

    async def get_errors_by_type(
        self,
        error_type: str,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """Filtra errores por tipo."""
        async with self.lock:
            return [
                error for error in self.errors
                if error.get("error_type") == error_type
            ][:limit]

    async def get_error_summary(
        self,
        hours: int = 24
    ) -> Dict[str, Any]:
        """
        Devuelve estadísticas de errores recientes.
        """
        async with self.lock:
            cutoff = datetime.now() - timedelta(hours=hours)
            recent_errors = [
                error for error in self.errors
                if datetime.fromisoformat(error.get("timestamp", "")) > cutoff
            ]

            error_types = {}
            for error in recent_errors:
                etype = error.get("error_type", "unknown")
                error_types[etype] = error_types.get(etype, 0) + 1

            return {
                "total_errors": len(recent_errors),
                "period_hours": hours,
                "error_types": error_types,
                "timestamp": datetime.now().isoformat()
            }

    # ================================================================
    #  LIMPIEZA
    # ================================================================

    async def clear_old_errors(
        self,
        days: int = 7
    ) -> int:
        """
        Elimina errores con antigüedad mayor a N días.

        Returns:
            Número de errores eliminados.
        """
        async with self.lock:
            cutoff = datetime.now() - timedelta(days=days)
            before = len(self.errors)

            self.errors = [
                error for error in self.errors
                if datetime.fromisoformat(error.get("timestamp", "")) > cutoff
            ]

            deleted = before - len(self.errors)

            if deleted > 0:
                self._save_to_disk()

            return deleted
