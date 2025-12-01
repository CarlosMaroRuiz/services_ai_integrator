"""
Middleware de rate limiting.

Limita solicitudes por IP, usuario o header personalizado.
Compatible con Redis o almacenamiento en memoria.
"""

from starlette.middleware.base import BaseHTTPMiddleware
from fastapi import Request
from starlette.responses import JSONResponse
from datetime import datetime
from typing import Set

from ...storage.rate_limiter_store import RateLimiterStore
from .middleware_config import RateLimiterConfig


class RateLimiterMiddleware(BaseHTTPMiddleware):
    """
    Middleware para limitar el número de solicitudes por IP o clave.

    Características:
    - Compatible con almacenamiento externo (Redis, memoria, etc.)
    - Excluye rutas configurables
    - Cabeceras X-RateLimit estándar
    - Soporte para header personalizado como identificador
    """

    def __init__(
        self,
        app,
        config: RateLimiterConfig,
        store: RateLimiterStore
    ):
        """Inicializa el middleware."""
        super().__init__(app)
        self.config = config
        self.store = store
        self.exclude_paths: Set[str] = set(config.exclude_paths)

    async def dispatch(self, request: Request, call_next):
        """
        Procesa la solicitud con rate limiting.

        Args:
            request: Solicitud HTTP
            call_next: Siguiente middleware/ruta

        Returns:
            Respuesta HTTP
        """
        # Excluir rutas configuradas
        if request.url.path in self.exclude_paths:
            return await call_next(request)

        # Obtener IP del cliente o header personalizado
        client_id = self._get_client_id(request)

        # Verificar límite
        allowed, ttl = await self.store.is_allowed(
            key=client_id,
            limit=self.config.requests,
            window=self.config.window_seconds
        )

        if not allowed:
            return JSONResponse(
                status_code=429,
                content={
                    "detail": "Rate limit exceeded",
                    "retry_after_seconds": ttl,
                    "client_id": client_id,
                    "timestamp": datetime.now().isoformat()
                },
                headers={"Retry-After": str(ttl)}
            )

        # Si está permitido, continuar
        response = await call_next(request)

        # Agregar cabeceras informativas
        remaining = await self.store.remaining(
            client_id,
            limit=self.config.requests
        )

        response.headers["X-RateLimit-Limit"] = str(self.config.requests)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        response.headers["X-RateLimit-Reset"] = str(ttl)
        response.headers["X-Client-ID"] = client_id

        return response

    def _get_client_id(self, request: Request) -> str:
        """
        Obtiene identificador del cliente.

        Prioridad:
        1. Header personalizado (si configurado)
        2. User-Agent + IP
        3. IP del cliente

        Args:
            request: Solicitud HTTP

        Returns:
            Identificador único del cliente
        """
        # Opción 1: Header personalizado
        if self.config.header_key:
            header_value = request.headers.get(self.config.header_key)
            if header_value:
                return header_value

        # Opción 2: IP del cliente
        client_ip = request.client.host if request.client else "unknown"

        # Opción 3: IP + User-Agent para mayor granularidad
        user_agent = request.headers.get("user-agent", "")
        if user_agent:
            # Crear hash simple de IP + User-Agent
            return f"{client_ip}:{hash(user_agent) % 10000}"

        return client_ip
