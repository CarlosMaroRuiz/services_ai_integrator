"""
Redis cache integration for Enrichment Service.
"""
import json
import logging
from typing import Optional, List, Dict, Any
from datetime import timedelta
import hashlib

try:
    import redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False
    redis = None

logger = logging.getLogger(__name__)

class RedisCache:
    """Redis cache for search results."""
    
    def __init__(self, host: str = "localhost", port: int = 6379, password: str = None, db: int = 0):
        """
        Initialize Redis connection.

        Args:
            host: Redis host
            port: Redis port
            password: Redis password (optional)
            db: Redis database number
        """
        self.client = None
        self.enabled = False

        if not REDIS_AVAILABLE:
            logger.warning("Redis module not installed. Redis cache disabled.")
            return

        try:
            self.client = redis.Redis(
                host=host,
                port=port,
                password=password,
                db=db,
                decode_responses=True,
                socket_connect_timeout=2
            )
            # Test connection
            self.client.ping()
            self.enabled = True
            logger.info(f"Redis connected: {host}:{port}")
        except Exception as e:
            logger.warning(f"Redis not available: {e}. Cache disabled.")
            self.client = None
            self.enabled = False
    
    def _make_key(self, query: str) -> str:
        """Generate cache key from query."""
        # Normalize query and create hash
        normalized = query.lower().strip()
        hash_obj = hashlib.md5(normalized.encode())
        return f"enrichment:search:{hash_obj.hexdigest()}"
    
    def get(self, query: str) -> Optional[List[Dict[str, Any]]]:
        """
        Get cached search results.
        
        Args:
            query: Search query
            
        Returns:
            Cached results or None
        """
        if not self.enabled:
            return None
        
        try:
            key = self._make_key(query)
            data = self.client.get(key)
            
            if data:
                logger.info(f"Cache HIT for query: {query[:50]}...")
                return json.loads(data)
            
            logger.debug(f"Cache MISS for query: {query[:50]}...")
            return None
            
        except Exception as e:
            logger.error(f"Redis get error: {e}")
            return None
    
    def set(self, query: str, results: List[Dict[str, Any]], ttl_hours: int = 24):
        """
        Cache search results.
        
        Args:
            query: Search query
            results: Results to cache
            ttl_hours: Time to live in hours
        """
        if not self.enabled:
            return
        
        try:
            key = self._make_key(query)
            data = json.dumps(results)
            
            self.client.setex(
                key,
                timedelta(hours=ttl_hours),
                data
            )
            logger.info(f"Cached {len(results)} results for: {query[:50]}...")
            
        except Exception as e:
            logger.error(f"Redis set error: {e}")
    
    def delete(self, query: str):
        """Delete cached results for a query."""
        if not self.enabled:
            return
        
        try:
            key = self._make_key(query)
            self.client.delete(key)
            logger.info(f"Deleted cache for: {query[:50]}...")
            
        except Exception as e:
            logger.error(f"Redis delete error: {e}")
    
    def clear_all(self):
        """Clear all enrichment caches."""
        if not self.enabled:
            return
        
        try:
            pattern = "enrichment:search:*"
            keys = self.client.keys(pattern)
            if keys:
                self.client.delete(*keys)
                logger.info(f"Cleared {len(keys)} cache entries")
            
        except Exception as e:
            logger.error(f"Redis clear error: {e}")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        if not self.enabled:
            return {"enabled": False}
        
        try:
            info = self.client.info()
            pattern = "enrichment:search:*"
            cache_keys = len(self.client.keys(pattern))
            
            return {
                "enabled": True,
                "connected": True,
                "cached_queries": cache_keys,
                "used_memory": info.get("used_memory_human"),
                "total_keys": info.get("db0", {}).get("keys", 0)
            }
        except Exception as e:
            logger.error(f"Redis stats error: {e}")
            return {"enabled": True, "connected": False, "error": str(e)}
