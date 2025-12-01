import asyncio
import uuid
import logging
import os
import requests
from typing import Dict, Any, Optional
from datetime import datetime
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

class JobManager:
    """Gestor de trabajos de enriquecimiento con rate limiting, cooldown, descarga e ingesta."""

    _jobs: Dict[str, Dict[str, Any]] = {}

    def __init__(self, rate_limiter=None, use_cache=True):
        from ..search.duckduckgo import DuckDuckGoProvider
        from ..search.searxng import SearXNGProvider
        from ..search.eric import ERICProvider
        from ..scoring import ReliabilityScorer
        from ..redis_rate_limiter import RedisRateLimiter
        from ..rate_limiter import RateLimiter
        from ..downloader import DocumentDownloader
        from ..redis_cache import RedisCache

        # Search providers
        self.providers = [
            DuckDuckGoProvider(),
            SearXNGProvider(),
            ERICProvider()
        ]

        self.scorer = ReliabilityScorer()

        # Try to use Redis rate limiter, fallback to in-memory
        self.rate_limiter = rate_limiter
        if not self.rate_limiter:
            try:
                redis_host = os.getenv("REDIS_HOST", "localhost")
                redis_port = int(os.getenv("REDIS_PORT", "6379"))
                redis_password = os.getenv("REDIS_PASSWORD", None)
                redis_enabled = os.getenv("REDIS_ENABLED", "true").lower() == "true"

                if redis_enabled:
                    self.rate_limiter = RedisRateLimiter(redis_host, redis_port, redis_password)
                    if self.rate_limiter.enabled:
                        logger.info("Using Redis-based rate limiter")
                    else:
                        logger.warning("Redis rate limiter failed, using in-memory fallback")
                        self.rate_limiter = RateLimiter()
                else:
                    self.rate_limiter = RateLimiter()
                    logger.info("Using in-memory rate limiter (Redis disabled)")
            except Exception as e:
                logger.warning(f"Failed to initialize Redis rate limiter: {e}. Using in-memory fallback.")
                self.rate_limiter = RateLimiter()

        self.downloader = DocumentDownloader()

        # Redis cache for search results
        self.cache = None
        if use_cache:
            try:
                redis_host = os.getenv("REDIS_HOST", "localhost")
                redis_port = int(os.getenv("REDIS_PORT", "6379"))
                redis_password = os.getenv("REDIS_PASSWORD", None)
                self.cache = RedisCache(redis_host, redis_port, redis_password)
            except Exception as e:
                logger.warning(f"Redis cache disabled: {e}")

    async def create_job(self, query: str, user_id: str = "anonymous", use_cache_only: bool = False) -> tuple[Optional[str], Optional[str]]:
        """
        Crea un nuevo trabajo y retorna su ID.

        Args:
            query: Search query
            user_id: User identifier
            use_cache_only: If True, only uses cached results (bypasses cooldown)

        Returns:
            Tuple of (job_id or None, error_message or None)
        """
        # Check rate limit (allow cache-only searches to bypass cooldown)
        allowed, error_msg = await self.rate_limiter.check_and_record(user_id, use_cache=use_cache_only)

        # Si hay cooldown pero se permite búsqueda en caché, proceder
        if error_msg == "cache_only":
            use_cache_only = True
            allowed = True
        elif not allowed:
            return None, error_msg

        job_id = str(uuid.uuid4())
        self._jobs[job_id] = {
            "id": job_id,
            "query": query,
            "user_id": user_id,
            "status": "pending",
            "created_at": datetime.now().isoformat(),
            "results": [],
            "downloaded_files": [],
            "ingested_documents": [],
            "cache_only": use_cache_only,  # Flag para procesar solo caché
            "error": None
        }

        # Iniciar proceso en background
        asyncio.create_task(self._process_job(job_id, query, use_cache_only=use_cache_only))
        return job_id, None

    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Obtiene el estado de un trabajo."""
        return self._jobs.get(job_id)
    
    def get_stats(self, user_id: str) -> Dict:
        """Get rate limit stats for a user."""
        stats = self.rate_limiter.get_stats(user_id)
        
        # Add cache stats if available
        if self.cache and self.cache.enabled:
            stats["cache"] = self.cache.get_stats()
        
        return stats

    async def _process_job(self, job_id: str, query: str, use_cache_only: bool = False):
        """Proceso principal del pipeline de enriquecimiento."""
        try:
            # Check cache first
            cached_results = None
            if self.cache and self.cache.enabled:
                cached_results = self.cache.get(query)

            if cached_results:
                logger.info(f"Job {job_id}: Using cached results")
                self._jobs[job_id]["results"] = cached_results
                self._jobs[job_id]["status"] = "completed"
                self._jobs[job_id]["completed_at"] = datetime.now().isoformat()
                self._jobs[job_id]["from_cache"] = True
                return

            # Si está en cooldown, solo usar caché (no continuar con búsqueda web)
            if use_cache_only:
                logger.info(f"Job {job_id}: Cooldown activo. Sin resultados en caché, finalizando sin búsqueda web.")
                self._jobs[job_id]["status"] = "completed"
                self._jobs[job_id]["completed_at"] = datetime.now().isoformat()
                self._jobs[job_id]["results"] = []
                self._jobs[job_id]["message"] = "Cooldown activo. Usa caché local. Intenta de nuevo en 5 minutos para búsqueda web completa."
                return

            self._jobs[job_id]["status"] = "searching"
            
            # 1. Buscar en paralelo con todos los providers (Forzando PDF)
            pdf_query = f"{query} filetype:pdf"
            tasks = [provider.search(pdf_query, limit=5) for provider in self.providers]
            results_lists = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Flatten results
            all_results = []
            for results in results_lists:
                if isinstance(results, list):
                    all_results.extend(results)
            
            logger.info(f"Job {job_id}: Found {len(all_results)} total results")
            
            # 2. Filter by educational domains
            filtered_results = self._filter_educational_domains(all_results)
            logger.info(f"Job {job_id}: {len(filtered_results)} results after domain filter")
            
            # 3. Score results
            scored_results = []
            for result in filtered_results:
                score = self.scorer.score_result(
                    url=result.url,
                    title=result.title,
                    snippet=result.snippet,
                    metadata=result.metadata
                )
                result.score = score
                scored_results.append(result)
            
            # Sort by score
            scored_results.sort(key=lambda x: x.score, reverse=True)
            
            # 4. Keep only results with score > 60
            high_quality = [r for r in scored_results if r.score > 60]
            logger.info(f"Job {job_id}: {len(high_quality)} high-quality results (score > 60)")
            
            # 5. Select top 3
            top_results = high_quality[:3]
            
            # 6. Download PDFs and auto-ingest
            self._jobs[job_id]["status"] = "downloading"
            final_results = []
            
            for result in top_results:
                result_dict = {
                    "title": result.title,
                    "url": result.url,
                    "snippet": result.snippet,
                    "source": result.source,
                    "score": result.score,
                    "metadata": result.metadata
                }
                
                # Try to download if it's a PDF
                if result.url.lower().endswith('.pdf'):
                    filename = f"{uuid.uuid4().hex}.pdf"
                    success, filepath_or_error = await self.downloader.download(result.url, filename)
                    
                    if success:
                        result_dict["downloaded"] = True
                        result_dict["local_path"] = filepath_or_error
                        self._jobs[job_id]["downloaded_files"].append(filepath_or_error)
                        
                        # Auto-ingest via Ingestion Service
                        ingested = await self._auto_ingest(filepath_or_error, result.metadata)
                        if ingested:
                            result_dict["ingested"] = True
                            result_dict["document_id"] = ingested.get("document_id")
                            self._jobs[job_id]["ingested_documents"].append(ingested.get("document_id"))
                        else:
                            result_dict["ingested"] = False
                    else:
                        result_dict["downloaded"] = False
                        result_dict["download_error"] = filepath_or_error
                
                final_results.append(result_dict)
            
            self._jobs[job_id]["results"] = final_results
            self._jobs[job_id]["status"] = "completed"
            self._jobs[job_id]["completed_at"] = datetime.now().isoformat()
            
            # Cache results
            if self.cache and self.cache.enabled:
                self.cache.set(query, final_results, ttl_hours=24)
            
        except Exception as e:
            logger.error(f"Job {job_id} failed: {str(e)}", exc_info=True)
            self._jobs[job_id]["status"] = "failed"
            self._jobs[job_id]["error"] = str(e)
    
    def _filter_educational_domains(self, results):
        """Filter results to keep only educational domains."""
        educational_tlds = ['.edu', '.org', '.gov', '.ac.', '.gob']
        filtered = []
        
        for result in results:
            try:
                domain = urlparse(result.url).netloc.lower()
                if any(tld in domain for tld in educational_tlds):
                    filtered.append(result)
            except:
                continue
                
        return filtered
    
    async def _auto_ingest(self, file_path: str, metadata: dict) -> Optional[dict]:
        """
        Automatically ingest a downloaded document via Ingestion Service.
        
        Args:
            file_path: Path to the downloaded file
            metadata: Metadata from search result
            
        Returns:
            Ingestion result dict or None
        """
        try:
            ingestion_url = os.getenv("INGESTION_SERVICE_URL", "http://127.0.0.1:8001")
            
            response = requests.post(
                f"{ingestion_url}/api/v1/ingest",
                json={
                    "file_path": file_path,
                    "auto_classify": True,
                    "metadata": metadata
                },
                timeout=60  # Ingestion can take time
            )
            
            if response.status_code == 200:
                logger.info(f"Successfully ingested: {file_path}")
                return response.json()
            else:
                logger.error(f"Ingestion failed: {response.status_code}")
                return None
                
        except Exception as e:
            logger.error(f"Auto-ingestion error: {e}")
            return None

