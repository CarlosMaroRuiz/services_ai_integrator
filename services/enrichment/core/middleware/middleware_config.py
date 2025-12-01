"""
Configuración de middleware.

Define parámetros para rate limiting, CORS, y otros middlewares.
"""

from pydantic import BaseModel
from typing import Optional, List


class RateLimiterConfig(BaseModel):
    """Configuración de rate limiter."""

    requests: int = 100           # solicitudes permitidas
    window_seconds: int = 60      # ventana en segundos
    header_key: Optional[str] = None  # opcional: usar un header como identificador
    exclude_paths: List[str] = ["/api/v1/health", "/docs", "/openapi.json"]


class CORSConfig(BaseModel):
    """Configuración de CORS."""

    allow_origins: List[str] = ["*"]
    allow_credentials: bool = True
    allow_methods: List[str] = ["*"]
    allow_headers: List[str] = ["*"]
    max_age: int = 600


class MiddlewareConfig(BaseModel):
    """Configuración general de middlewares."""

    rate_limiter: RateLimiterConfig = RateLimiterConfig()
    cors: CORSConfig = CORSConfig()
    enable_trustedhost: bool = False
    trusted_hosts: List[str] = ["localhost", "127.0.0.1"]
    enable_gzip: bool = True
    gzip_minimum_size: int = 1000
