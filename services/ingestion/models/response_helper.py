"""Helper para respuestas estandarizadas de la API.

Todas las respuestas siguen el formato:
{
    "success": boolean,
    "data": generic,
    "status": string
}
"""

from typing import Any, Optional, Dict
from fastapi.responses import JSONResponse
from fastapi import status
from fastapi.encoders import jsonable_encoder


class APIResponse:
    """Helper para crear respuestas estandarizadas."""

    @staticmethod
    def success(
        data: Any,
        message: str = "Operación exitosa",
        status_code: int = status.HTTP_200_OK
    ) -> JSONResponse:
        """Crear respuesta exitosa estandarizada.
        
        Args:
            data: Datos de la respuesta
            message: Mensaje descriptivo del estado
            status_code: Código HTTP (por defecto 200)
            
        Returns:
            JSONResponse con formato estandarizado
        """
        return JSONResponse(
            status_code=status_code,
            content=jsonable_encoder({
                "success": True,
                "data": data,
                "status": message
            })
        )

    @staticmethod
    def error(
        message: str,
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        details: Optional[Dict] = None
    ) -> JSONResponse:
        """Crear respuesta de error estandarizada.
        
        Args:
            message: Mensaje de error
            status_code: Código HTTP de error
            details: Detalles adicionales del error (opcional)
            
        Returns:
            JSONResponse con formato estandarizado
        """
        error_data = {
            "error": message
        }
        
        if details:
            error_data.update(details)
            
        return JSONResponse(
            status_code=status_code,
            content=jsonable_encoder({
                "success": False,
                "data": error_data,
                "status": _get_status_message(status_code)
            })
        )

    @staticmethod
    def duplicate_error(document_hash: str) -> JSONResponse:
        """Crear respuesta específica para error de documento duplicado.
        
        Args:
            document_hash: Hash del documento duplicado
            
        Returns:
            JSONResponse con formato estandarizado
        """
        return APIResponse.error(
            message=f"El documento ya existe en el sistema",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            details={
                "error_type": "duplicate_document",
                "document_hash": document_hash
            }
        )

    @staticmethod
    def validation_error(message: str, field: Optional[str] = None) -> JSONResponse:
        """Crear respuesta de error de validación.
        
        Args:
            message: Mensaje de error
            field: Campo que causó el error (opcional)
            
        Returns:
            JSONResponse con formato estandarizado
        """
        details = {"error_type": "validation_error"}
        if field:
            details["field"] = field
            
        return APIResponse.error(
            message=message,
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            details=details
        )

    @staticmethod
    def not_found(resource: str, resource_id: str) -> JSONResponse:
        """Crear respuesta de recurso no encontrado.
        
        Args:
            resource: Nombre del recurso
            resource_id: ID del recurso
            
        Returns:
            JSONResponse con formato estandarizado
        """
        return APIResponse.error(
            message=f"{resource} no encontrado",
            status_code=status.HTTP_404_NOT_FOUND,
            details={
                "error_type": "not_found",
                "resource": resource,
                "resource_id": resource_id
            }
        )


def _get_status_message(status_code: int) -> str:
    """Obtener mensaje descriptivo basado en código HTTP.
    
    Args:
        status_code: Código HTTP
        
    Returns:
        Mensaje descriptivo en español
    """
    status_messages = {
        200: "Operación exitosa",
        201: "Recurso creado exitosamente",
        400: "Solicitud inválida",
        404: "Recurso no encontrado",
        422: "Error de validación",
        500: "Error interno del servidor"
    }
    
    return status_messages.get(status_code, f"Estado HTTP {status_code}")
