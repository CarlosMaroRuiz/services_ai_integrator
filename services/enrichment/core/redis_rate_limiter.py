"""
Redis-based rate limiting and cooldown management for enrichment service.
Replaces in-memory storage with distributed Redis backend.
"""
import logging
from typing import Optional, Dict
from datetime import datetime, timedelta
import os

try:
    import redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False
    redis = None

logger = logging.getLogger(__name__)


class RedisRateLimiter:
    """Distributed rate limiting using Redis for external searches."""

    MAX_SEARCHES_PER_DAY = 5
    COOLDOWN_SECONDS = 300  # 5 minutes

    def __init__(
        self,
        host: str = None,
        port: int = None,
        password: str = None,
        db: int = 0
    ):
        """
        Initialize Redis rate limiter.

        Args:
            host: Redis host (default: from env REDIS_HOST)
            port: Redis port (default: from env REDIS_PORT)
            password: Redis password (default: from env REDIS_PASSWORD)
            db: Redis database number
        """
        self.host = host or os.getenv("REDIS_HOST", "localhost")
        self.port = port or int(os.getenv("REDIS_PORT", "6379"))
        self.password = password or os.getenv("REDIS_PASSWORD", None) or None
        self.db = db
        self.enabled = False
        self.client = None

        if not REDIS_AVAILABLE:
            logger.warning("Redis module not installed. Redis rate limiter disabled.")
            return

        try:
            self.client = redis.Redis(
                host=self.host,
                port=self.port,
                password=self.password,
                db=self.db,
                decode_responses=True,
                socket_connect_timeout=2,
                socket_keepalive=True
            )
            # Test connection
            self.client.ping()
            self.enabled = True
            logger.info(f"Redis rate limiter connected: {self.host}:{self.port}")
        except Exception as e:
            logger.warning(f"Redis rate limiter not available: {e}. Falling back to in-memory.")
            self.client = None
            self.enabled = False

    async def check_and_record(self, user_id: str, use_cache: bool = False) -> tuple[bool, Optional[str]]:
        """
        Check if user can perform a search and record it using Redis.

        Args:
            user_id: User identifier
            use_cache: If True, allows search using cached results without cooldown penalty

        Returns:
            Tuple of (allowed: bool, error_message: Optional[str])
        """
        if not self.enabled or not self.client:
            logger.warning("Redis not available, check and record skipped")
            return True, None

        try:
            now = datetime.now()

            # 1. Check cooldown (skip if using cache)
            cooldown_key = f"enrichment:cooldown:{user_id}"
            last_search_ts = self.client.get(cooldown_key)

            if not use_cache and last_search_ts:
                last_search = datetime.fromisoformat(last_search_ts)
                time_since_last = now - last_search
                cooldown_remaining = timedelta(seconds=self.COOLDOWN_SECONDS) - time_since_last

                if cooldown_remaining.total_seconds() > 0:
                    minutes_left = int(cooldown_remaining.total_seconds() / 60) + 1
                    # Permite búsqueda en caché sin contar el cooldown
                    logger.info(f"User {user_id} cooldown active, allowing cache-only search")
                    return True, "cache_only"  # Señal especial para usar solo caché

            # 2. Check daily rate limit
            search_count_key = f"enrichment:searches:{user_id}"
            search_count = self.client.incr(search_count_key)

            # Set expiration for search counter (24 hours)
            if search_count == 1:
                self.client.expire(search_count_key, 86400)

            if search_count > self.MAX_SEARCHES_PER_DAY:
                # Decrement since we're rejecting this search
                self.client.decr(search_count_key)
                error_msg = f"Límite diario alcanzado ({self.MAX_SEARCHES_PER_DAY} búsquedas/día)."
                logger.info(f"User {user_id} rate limit exceeded: {error_msg}")
                return False, error_msg

            # 3. Record the search timestamp for cooldown (only for non-cache searches)
            if not use_cache:
                self.client.setex(
                    cooldown_key,
                    self.COOLDOWN_SECONDS + 1,
                    now.isoformat()
                )

            logger.info(
                f"User {user_id} search recorded. Count: {search_count}/{self.MAX_SEARCHES_PER_DAY}, cache_only={use_cache}"
            )
            return True, None

        except Exception as e:
            logger.error(f"Redis check_and_record error: {e}", exc_info=True)
            # Fail open to in-memory behavior
            return True, None

    def get_stats(self, user_id: str) -> Dict:
        """
        Get usage statistics for a user from Redis.

        Args:
            user_id: User identifier

        Returns:
            Dict with usage statistics
        """
        if not self.enabled or not self.client:
            return {
                "searches_today": 0,
                "searches_remaining": self.MAX_SEARCHES_PER_DAY,
                "cooldown_seconds": None,
                "redis_available": False
            }

        try:
            now = datetime.now()

            # Get search count
            search_count_key = f"enrichment:searches:{user_id}"
            search_count = self.client.get(search_count_key)
            searches_today = int(search_count) if search_count else 0

            # Get cooldown status
            cooldown_key = f"enrichment:cooldown:{user_id}"
            last_search_ts = self.client.get(cooldown_key)
            cooldown_remaining = None

            if last_search_ts:
                try:
                    last_search = datetime.fromisoformat(last_search_ts)
                    time_since_last = now - last_search
                    cooldown_delta = timedelta(seconds=self.COOLDOWN_SECONDS) - time_since_last
                    if cooldown_delta.total_seconds() > 0:
                        cooldown_remaining = int(cooldown_delta.total_seconds())
                except Exception as e:
                    logger.error(f"Error parsing last_search timestamp: {e}")

            return {
                "searches_today": searches_today,
                "searches_remaining": max(0, self.MAX_SEARCHES_PER_DAY - searches_today),
                "cooldown_seconds": cooldown_remaining,
                "redis_available": True
            }

        except Exception as e:
            logger.error(f"Redis get_stats error: {e}")
            return {
                "searches_today": 0,
                "searches_remaining": self.MAX_SEARCHES_PER_DAY,
                "cooldown_seconds": None,
                "redis_available": False,
                "error": str(e)
            }

    async def reset_user(self, user_id: str) -> bool:
        """
        Reset all rate limiting data for a user (admin operation).

        Args:
            user_id: User identifier

        Returns:
            True if successful
        """
        if not self.enabled or not self.client:
            logger.warning("Redis not available, cannot reset user")
            return False

        try:
            search_count_key = f"enrichment:searches:{user_id}"
            cooldown_key = f"enrichment:cooldown:{user_id}"

            self.client.delete(search_count_key, cooldown_key)
            logger.info(f"Reset rate limiting for user {user_id}")
            return True

        except Exception as e:
            logger.error(f"Redis reset_user error: {e}")
            return False

    def health_check(self) -> bool:
        """
        Check if Redis connection is healthy.

        Returns:
            True if Redis is available and responding
        """
        if not self.enabled or not self.client:
            return False

        try:
            self.client.ping()
            return True
        except Exception:
            return False
