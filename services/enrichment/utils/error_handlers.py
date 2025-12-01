"""
Manejadores de errores centralizados para la API.

Incluye:
- Registro estructurado de errores
- Formato estándar de respuestas JSON
- Excepciones personalizadas
"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from typing import Callable, Dict, Any
from datetime import datetime
from ..storage.error_log import ErrorLog


class ErrorHandlers:
    """Registra manejadores centralizados para excepciones FastAPI."""

    @staticmethod
    def setup_handlers(app: FastAPI) -> None:
        """
        Configura manejadores de excepción en FastAPI.

        Args:
            app: Instancia de FastAPI
        """
        error_log = ErrorLog.get_instance()

        @app.exception_handler(ValueError)
        async def value_error_handler(request: Request, exc: ValueError):
            """Maneja errores de tipo ValueError."""
            return JSONResponse(
                status_code=400,
                content={
                    "detail": str(exc),
                    "error_type": "ValueError",
                    "timestamp": datetime.now().isoformat()
                }
            )

        @app.exception_handler(KeyError)
        async def key_error_handler(request: Request, exc: KeyError):
            """Maneja errores de clave faltante."""
            return JSONResponse(
                status_code=400,
                content={
                    "detail": f"Key not found: {str(exc)}",
                    "error_type": "KeyError",
                    "timestamp": datetime.now().isoformat()
                }
            )

        @app.exception_handler(Exception)
        async def general_exception_handler(request: Request, exc: Exception):
            """Maneja cualquier excepción no controlada."""

            # Guardar error en ErrorLog
            await error_log.log_error(
                job_id="unknown",
                error_type=type(exc).__name__,
                message=str(exc),
                context={
                    "path": request.url.path,
                    "method": request.method
                }
            )

            return JSONResponse(
                status_code=500,
                content={
                    "detail": "Internal server error",
                    "error_type": type(exc).__name__,
                    "timestamp": datetime.now().isoformat()
                }
            )


def handle_http_exception(status_code: int, detail: str) -> JSONResponse:
    """
    Crea una respuesta HTTP de error estándar.

    Args:
        status_code: Código HTTP
        detail: Mensaje descriptivo del error

    Returns:
        JSONResponse estructurado
    """
    return JSONResponse(
        status_code=status_code,
        content={
            "detail": detail,
            "timestamp": datetime.now().isoformat()
        }
    )


def get_error_message(exception: Exception) -> str:
    """
    Obtiene un mensaje legible desde una excepción.

    Args:
        exception: Excepción capturada

    Returns:
        Texto descriptivo del error
    """
    text = str(exception)
    return text if text else type(exception).__name__


# ============================================================
#   EXCEPCIONES PERSONALIZADAS
# ============================================================

class CustomException(Exception):
    """Excepción personalizada base para la API."""

    def __init__(self, message: str, error_code: str = None):
        self.message = message
        self.error_code = error_code or type(self).__name__
        super().__init__(self.message)


class ValidationException(CustomException):
    """Excepción lanzada cuando hay errores de validación."""
    pass


class RateLimitException(CustomException):
    """Excepción lanzada cuando se supera el rate limit."""
    pass


class DocumentException(CustomException):
    """Errores relacionados con documentos."""
    pass


class SearchException(CustomException):
    """Errores relacionados con búsquedas."""
    pass


class IngestException(CustomException):
    """Errores en procesos de ingesta."""
    pass
