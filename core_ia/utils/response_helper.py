"""Helper para respuestas estandarizadas de la API Core IA.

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

    @staticmethod
    def service_unavailable(service_name: str, error_detail: str = None) -> JSONResponse:
        """Crear respuesta de servicio no disponible.
        
        Args:
            service_name: Nombre del servicio
            error_detail: Detalle del error (opcional)
            
        Returns:
            JSONResponse con formato estandarizado
        """
        details = {
            "error_type": "service_unavailable",
            "service": service_name
        }
        
        if error_detail:
            details["error_detail"] = error_detail
            
        return APIResponse.error(
            message=f"Servicio {service_name} no disponible",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            details=details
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
        500: "Error interno del servidor",
        503: "Servicio no disponible"
    }
    
    return status_messages.get(status_code, f"Estado HTTP {status_code}")
