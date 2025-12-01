"""
Almacenamiento para rate limiting.

Gestiona contadores de solicitudes por usuario y ventanas de tiempo.
Implementación simple en memoria (puede reemplazarse por Redis).
"""

import asyncio
import time
from datetime import datetime, timedelta
from typing import Dict, Tuple, Optional
from ..config.settings import get_settings


class RateLimiterStore:
    """
    Backend simple en memoria para rate limiting.

    Puede reemplazarse por Redis para entornos distribuidos.
    Guarda timestamps por cliente y aplica límites de solicitudes.
    """

    _instance = None

    def __init__(self):
        """Inicializa el almacenamiento."""
        self.settings = get_settings()
        self.storage: Dict[str, list] = {}
        self.lock = asyncio.Lock()

    @classmethod
    def get_instance(cls):
        """Patrón singleton."""
        if cls._instance is None:
            cls._instance = RateLimiterStore()
        return cls._instance

    async def is_allowed(
        self,
        key: str,
        limit: int = None,
        window: int = None
    ) -> Tuple[bool, int]:
        """
        Verifica si la solicitud está permitida.

        Args:
            key: Clave de identificación (user_id)
            limit: Límite de solicitudes (default: de settings)
            window: Ventana de tiempo en segundos (default: 86400)

        Returns:
            Tupla (allowed, ttl_seconds)
        """
        if limit is None:
            limit = self.settings.MAX_SEARCHES_PER_USER_PER_DAY
        if window is None:
            window = 86400  # 24 horas

        async with self.lock:
            now = time.time()

            # Inicializar bucket
            if key not in self.storage:
                self.storage[key] = []

            # Filtrar solo timestamps dentro de la ventana
            self.storage[key] = [
                ts for ts in self.storage[key]
                if ts > now - window
            ]

            # Si excedió el límite
            if len(self.storage[key]) >= limit:
                ttl = int(window - (now - self.storage[key][0]))
                return False, max(0, ttl)

            # Registrar solicitud
            self.storage[key].append(now)
            ttl = int(window - (now - self.storage[key][0]))
            return True, ttl

    async def remaining(self, key: str, limit: int = None) -> int:
        """
        Obtiene solicitudes restantes.

        Args:
            key: Clave de identificación
            limit: Límite total (default: de settings)

        Returns:
            Cantidad de solicitudes restantes
        """
        if limit is None:
            limit = self.settings.MAX_SEARCHES_PER_USER_PER_DAY

        async with self.lock:
            now = time.time()
            window = 86400  # 24 horas

            # Limpiar solicitudes antiguas
            if key in self.storage:
                self.storage[key] = [
                    ts for ts in self.storage[key]
                    if ts > now - window
                ]

            current = len(self.storage.get(key, []))
            return max(0, limit - current)

    async def get_request_count(self, key: str) -> int:
        """
        Obtiene cantidad de solicitudes actuales.

        Args:
            key: Clave de identificación

        Returns:
            Cantidad de solicitudes
        """
        async with self.lock:
            now = time.time()
            window = 86400

            if key in self.storage:
                self.storage[key] = [
                    ts for ts in self.storage[key]
                    if ts > now - window
                ]

            return len(self.storage.get(key, []))

    async def reset_user(self, key: str) -> None:
        """
        Reinicia contador del usuario.

        Args:
            key: Clave de identificación
        """
        async with self.lock:
            if key in self.storage:
                self.storage[key] = []

    async def get_ttl(self, key: str, window: int = None) -> Optional[int]:
        """
        Obtiene tiempo hasta reset.

        Args:
            key: Clave de identificación
            window: Ventana de tiempo (default: 86400)

        Returns:
            TTL en segundos o None
        """
        if window is None:
            window = 86400

        async with self.lock:
            if key not in self.storage or not self.storage[key]:
                return None

            now = time.time()
            oldest = self.storage[key][0]
            reset_time = oldest + window
            ttl = int(reset_time - now)

            return max(0, ttl)

    async def cleanup(self) -> int:
        """
        Limpia buckets vacíos.

        Returns:
            Cantidad de buckets limpiados
        """
        async with self.lock:
            now = time.time()
            window = 86400
            cleaned = 0

            keys_to_delete = []
            for key in self.storage:
                self.storage[key] = [
                    ts for ts in self.storage[key]
                    if ts > now - window
                ]
                if not self.storage[key]:
                    keys_to_delete.append(key)

            for key in keys_to_delete:
                del self.storage[key]
                cleaned += 1

            return cleaned

    async def get_stats(self) -> Dict:
        """
        Obtiene estadísticas del store.

        Returns:
            Dict con estadísticas
        """
        async with self.lock:
            total_users = len(self.storage)
            total_requests = sum(
                len(reqs) for reqs in self.storage.values()
            )

            return {
                "total_users": total_users,
                "total_requests": total_requests,
                "timestamp": datetime.now().isoformat()
            }
