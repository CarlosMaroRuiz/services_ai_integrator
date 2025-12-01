import logging
import httpx
import asyncio
from datetime import datetime
from typing import Dict, List, Optional
from sqlalchemy import create_engine, text

logger = logging.getLogger(__name__)


class ServiceOrchestrator:
    """Orchestrates interactions between all microservices"""

    # Service configurations
    SERVICES = {
        "ingestion": {"host": "127.0.0.1", "port": 8001, "path": "/api/v1/ingest"},
        "verification": {"host": "127.0.0.1", "port": 8002, "path": "/api/v1/verify"},
        "classification": {"host": "127.0.0.1", "port": 8003, "path": "/api/v1/classify"},
        "chat": {"host": "127.0.0.1", "port": 8004, "path": "/api/v1/chat"},
        "enrichment": {"host": "127.0.0.1", "port": 8005, "path": "/api/v1/enrichment"},
        "generation": {"host": "127.0.0.1", "port": 8006, "path": "/api/v1/generation"},
    }

    def __init__(self, db_engine):
        """Initialize orchestrator with database engine"""
        self.db_engine = db_engine
        self.http_client = None
        logger.info("ServiceOrchestrator initialized")

    async def _get_http_client(self):
        """Get or create HTTP client"""
        if self.http_client is None:
            self.http_client = httpx.AsyncClient(timeout=300.0)  # Increased to 300s for large files
        return self.http_client

    async def check_services_health(self) -> Dict[str, str]:
        """Check health status of all services"""
        services_status = {}
        client = await self._get_http_client()

        for service_name, config in self.SERVICES.items():
            try:
                url = f"http://{config['host']}:{config['port']}/api/v1/health"
                response = await asyncio.wait_for(
                    client.get(url),
                    timeout=3.0
                )
                if response.status_code == 200:
                    services_status[service_name] = "operational"
                else:
                    services_status[service_name] = "degraded"
                    logger.warning(f"{service_name} returned status {response.status_code}")
            except asyncio.TimeoutError:
                services_status[service_name] = "timeout"
                logger.warning(f"{service_name} health check timed out")
            except Exception as e:
                services_status[service_name] = "unreachable"
                logger.error(f"Error checking {service_name} health: {e}")

        return services_status

    async def ingest_document(
        self,
        file_path: str,
        auto_classify: bool = True,
        user_id: Optional[str] = None
    ) -> Dict:
        """Orchestrate document ingestion flow"""
        try:
            from pathlib import Path as PathlibPath

            client = await self._get_http_client()

            # Determine file type from extension
            file_ext = PathlibPath(file_path).suffix.lower().lstrip('.')
            if file_ext not in ['pdf', 'docx', 'txt']:
                file_ext = 'pdf'  # Default to pdf if unknown

            # Read file content
            with open(file_path, 'rb') as f:
                file_content = f.read()

            # Get filename from path
            file_name = PathlibPath(file_path).name

            # Call Ingestion Service with file upload endpoint
            ingest_url = f"http://{self.SERVICES['ingestion']['host']}:{self.SERVICES['ingestion']['port']}/api/v1/ingest/file"

            # Prepare multipart form data
            files = {
                'file': (file_name, file_content, 'application/octet-stream')
            }
            params = {
                'chunk_size': 512,
                'chunk_overlap': 100
            }

            response = await client.post(ingest_url, files=files, params=params)
            response.raise_for_status()
            result = response.json()

            logger.info(f"Document ingested: {result.get('document_id')}")

            return {
                "document_id": result.get("document_id"),
                "chunks_count": result.get("chunks_created", 0),
                "classification": result.get("classification")
            }

        except Exception as e:
            logger.error(f"Error in document ingestion orchestration: {e}")
            logger.error(f"Exception type: {type(e).__name__}")
            logger.error(f"Exception args: {e.args}")
            import traceback
            logger.error(f"Traceback: {traceback.format_exc()}")
            raise

    async def get_documents(self, skip: int = 0, limit: int = 10) -> List[Dict]:
        """Get documents from database"""
        try:
            with self.db_engine.connect() as conn:
                query = text("""
                    SELECT DISTINCT ON (d.id)
                        d.id, d.filename, d.file_type, d.created_at,
                        COUNT(c.id) as chunk_count
                    FROM documents d
                    LEFT JOIN document_chunks c ON c.document_id = d.id
                    GROUP BY d.id, d.filename, d.file_type, d.created_at
                    ORDER BY d.id
                    LIMIT :limit OFFSET :skip
                """)

                result = conn.execute(
                    query,
                    {"skip": skip, "limit": limit}
                )

                documents = []
                for row in result:
                    documents.append({
                        "document_id": row[0],
                        "filename": row[1],
                        "file_type": row[2],
                        "created_at": row[3],
                        "chunks_count": row[4] or 0
                    })

                return documents

        except Exception as e:
            logger.error(f"Error getting documents: {e}")
            return []

    async def get_document(self, document_id: str) -> Optional[Dict]:
        """Get specific document details"""
        try:
            with self.db_engine.connect() as conn:
                query = text("""
                    SELECT d.id, d.filename, d.file_type, d.created_at,
                           COUNT(c.id) as chunk_count
                    FROM documents d
                    LEFT JOIN document_chunks c ON c.document_id = d.id
                    WHERE d.id = :doc_id
                    GROUP BY d.id, d.filename, d.file_type, d.created_at
                """)

                result = conn.execute(query, {"doc_id": document_id})
                row = result.fetchone()

                if not row:
                    return None

                return {
                    "document_id": row[0],
                    "filename": row[1],
                    "file_type": row[2],
                    "created_at": row[3],
                    "chunks_count": row[4] or 0
                }

        except Exception as e:
            logger.error(f"Error getting document {document_id}: {e}")
            return None

    async def delete_document(self, document_id: str) -> bool:
        """Delete a document and its chunks"""
        try:
            with self.db_engine.begin() as conn:
                # Delete chunks first (foreign key constraint)
                delete_chunks = text("""
                    DELETE FROM document_chunks
                    WHERE document_id = :doc_id
                """)
                conn.execute(delete_chunks, {"doc_id": document_id})

                # Delete document
                delete_doc = text("""
                    DELETE FROM documents
                    WHERE id = :doc_id
                """)
                result = conn.execute(delete_doc, {"doc_id": document_id})

                success = result.rowcount > 0
                if success:
                    logger.info(f"Document deleted: {document_id}")
                else:
                    logger.warning(f"Document not found: {document_id}")

                return success

        except Exception as e:
            logger.error(f"Error deleting document {document_id}: {e}")
            return False

    async def chat_query(
        self,
        session_id: str,
        query: str,
        top_k: int = 3,
        threshold: float = 0.5,
        auto_web_search: bool = True
    ) -> Dict:
        """Send chat query to Chat Service"""
        try:
            client = await self._get_http_client()

            chat_url = f"http://{self.SERVICES['chat']['host']}:{self.SERVICES['chat']['port']}/api/v1/chat/query"

            payload = {
                "session_id": session_id,
                "query": query,
                "top_k": top_k,
                "threshold": threshold,
                "auto_web_search": auto_web_search
            }

            response = await client.post(chat_url, json=payload)
            response.raise_for_status()
            result = response.json()

            logger.info(f"Chat query processed for session: {session_id}")
            return result

        except Exception as e:
            logger.error(f"Error processing chat query: {e}")
            raise

    async def verify_document(self, document_id: str) -> Dict:
        """Verify document integrity and metadata using Verification Service"""
        try:
            client = await self._get_http_client()

            verify_url = f"http://{self.SERVICES['verification']['host']}:{self.SERVICES['verification']['port']}/api/v1/verify/{document_id}"

            response = await client.post(verify_url)
            response.raise_for_status()
            result = response.json()

            logger.info(f"Document verified: {document_id}")
            return result

        except Exception as e:
            logger.error(f"Error verifying document {document_id}: {e}")
            raise

    async def classify_document(self, document_id: str, content: Optional[str] = None) -> Dict:
        """Classify document using Classification Service"""
        try:
            client = await self._get_http_client()

            classify_url = f"http://{self.SERVICES['classification']['host']}:{self.SERVICES['classification']['port']}/api/v1/classify"

            payload = {
                "document_id": document_id
            }
            if content:
                payload["content"] = content

            response = await client.post(classify_url, json=payload)
            response.raise_for_status()
            result = response.json()

            logger.info(f"Document classified: {document_id}")
            return result

        except Exception as e:
            logger.error(f"Error classifying document {document_id}: {e}")
            raise

    def get_timestamp(self) -> datetime:
        """Get current timestamp"""
        return datetime.utcnow()

    async def close(self):
        """Close HTTP client"""
        if self.http_client:
            await self.http_client.aclose()
