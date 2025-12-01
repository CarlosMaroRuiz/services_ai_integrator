"""
Rate limiting and cooldown management for enrichment service.
"""
from typing import Dict, Optional
from datetime import datetime, timedelta
from collections import defaultdict
import asyncio

class RateLimiter:
    """Manage rate limiting and cooldown for external searches."""
    
    MAX_SEARCHES_PER_DAY = 5
    COOLDOWN_MINUTES = 5
    
    def __init__(self):
        # user_id -> list of search timestamps
        self._searches: Dict[str, list] = defaultdict(list)
        # user_id -> last search timestamp
        self._last_search: Dict[str, datetime] = {}
        self._lock = asyncio.Lock()
    
    async def check_and_record(self, user_id: str, use_cache: bool = False) -> tuple[bool, Optional[str]]:
        """
        Check if user can perform a search and record it.

        Args:
            user_id: User identifier
            use_cache: If True, allows search using cached results without cooldown

        Returns:
            Tuple of (allowed: bool, error_message: Optional[str])
        """
        async with self._lock:
            now = datetime.now()

            # 1. Check cooldown (skip if using cache)
            if not use_cache and user_id in self._last_search:
                time_since_last = now - self._last_search[user_id]
                cooldown_remaining = timedelta(minutes=self.COOLDOWN_MINUTES) - time_since_last

                if cooldown_remaining.total_seconds() > 0:
                    minutes_left = int(cooldown_remaining.total_seconds() / 60) + 1
                    # Permite búsqueda en caché sin contar el cooldown
                    return True, f"cache_only"  # Señal especial para usar solo caché
            
            # 2. Check daily rate limit
            # Clean old searches (older than 24 hours)
            cutoff = now - timedelta(days=1)
            if user_id in self._searches:
                self._searches[user_id] = [
                    ts for ts in self._searches[user_id] if ts > cutoff
                ]
            
            # Check if under limit
            search_count_today = len(self._searches.get(user_id, []))
            if search_count_today >= self.MAX_SEARCHES_PER_DAY:
                return False, f"Límite diario alcanzado ({self.MAX_SEARCHES_PER_DAY} búsquedas/día)."
            
            # 3. Record the search
            self._searches[user_id].append(now)
            self._last_search[user_id] = now
            
            return True, None
    
    def get_stats(self, user_id: str) -> Dict:
        """Get usage statistics for a user."""
        now = datetime.now()
        cutoff = now - timedelta(days=1)
        
        # Count searches today
        searches_today = [
            ts for ts in self._searches.get(user_id, []) if ts > cutoff
        ]
        
        # Check cooldown
        cooldown_remaining = None
        if user_id in self._last_search:
            time_since_last = now - self._last_search[user_id]
            cooldown_delta = timedelta(minutes=self.COOLDOWN_MINUTES) - time_since_last
            if cooldown_delta.total_seconds() > 0:
                cooldown_remaining = int(cooldown_delta.total_seconds())
        
        return {
            "searches_today": len(searches_today),
            "searches_remaining": max(0, self.MAX_SEARCHES_PER_DAY - len(searches_today)),
            "cooldown_seconds": cooldown_remaining
        }
