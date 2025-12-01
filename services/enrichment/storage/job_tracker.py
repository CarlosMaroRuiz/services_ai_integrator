import json
import asyncio
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional


class JobTracker:
    """
    JobTracker central del sistema de enriquecimiento.

    Funciones:
    - Crear jobs
    - Actualizar estados
    - Registrar progreso
    - Persistencia en disco (/tmp/web_enrichment/jobs.json)
    - Lectura rápida por el orquestador (get_status)
    """

    _instance = None
    _file_path = Path("/tmp/web_enrichment/jobs.json")

    def __init__(self):
        self.jobs: Dict[str, Dict[str, Any]] = {}
        self.lock = asyncio.Lock()
        self._load_from_disk()

    # ---------- Singleton ----------
    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = JobTracker()
        return cls._instance

    # ---------- Persistence ----------
    def _load_from_disk(self) -> None:
        if self._file_path.exists():
            try:
                self.jobs = json.loads(self._file_path.read_text())
            except:
                self.jobs = {}

    def _save_to_disk(self) -> None:
        self._file_path.parent.mkdir(parents=True, exist_ok=True)
        self._file_path.write_text(json.dumps(self.jobs, indent=2))

    # ---------- Job Management ----------
    async def create_job(self, job_id: str, payload: Dict[str, Any]) -> None:
        async with self.lock:
            self.jobs[job_id] = {
                "job_id": job_id,
                "status": "INITIALIZED",
                "created_at": datetime.now().isoformat(),
                "updated_at": datetime.now().isoformat(),
                "metadata": payload,
                "progress": {},
                "error": None,
            }
            self._save_to_disk()

    async def update_job(self, job_id: str, data: Dict[str, Any]) -> None:
        async with self.lock:
            job = self.jobs.get(job_id, {})

            job.update({
                "updated_at": datetime.now().isoformat(),
                **data
            })

            self.jobs[job_id] = job
            self._save_to_disk()

    async def append_progress(self, job_id: str, key: str, value: Any) -> None:
        async with self.lock:
            if job_id not in self.jobs:
                return

            self.jobs[job_id]["progress"][key] = value
            self.jobs[job_id]["updated_at"] = datetime.now().isoformat()

            self._save_to_disk()

    async def fail_job(self, job_id: str, error: str) -> None:
        await self.update_job(job_id, {
            "status": "FAILED",
            "error": error
        })

    async def complete_job(
        self,
        job_id: str,
        result: Dict[str, Any]
    ) -> None:
        await self.update_job(job_id, {
            "status": "COMPLETED",
            "result": result,
            "completed_at": datetime.now().isoformat(),
        })

    # ---------- Read-only ----------
    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        return self.jobs.get(job_id)

    async def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Obtiene información de un job de forma asíncrona."""
        async with self.lock:
            return self.jobs.get(job_id)

    async def get_all_jobs(self) -> Dict[str, Dict[str, Any]]:
        """Obtiene todos los jobs."""
        async with self.lock:
            return self.jobs.copy()

    async def get_jobs_by_user(self, user_id: str) -> Dict[str, Dict[str, Any]]:
        """Obtiene jobs de un usuario específico."""
        async with self.lock:
            return {
                job_id: job
                for job_id, job in self.jobs.items()
                if job.get("metadata", {}).get("user_id") == user_id
            }

    async def get_jobs_by_status(self, status: str) -> Dict[str, Dict[str, Any]]:
        """Obtiene jobs con estado específico."""
        async with self.lock:
            return {
                job_id: job
                for job_id, job in self.jobs.items()
                if job.get("status") == status
            }
