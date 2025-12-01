import logging
from typing import List, Tuple
from sqlalchemy import text
from sentence_transformers import SentenceTransformer

# Asegúrate de que esta ruta relativa sea correcta según tu estructura de carpetas
from ..schemas import ContextDocument

logger = logging.getLogger(__name__)

class SemanticSearch:
    """Handles semantic search in pgvector"""

    def __init__(self, db_engine, model_name: str = "sentence-transformers/all-MiniLM-L6-v2"):
        self.db_engine = db_engine
        self.model = SentenceTransformer(model_name)
        self.embedding_dim = self.model.get_sentence_embedding_dimension()
        logger.info(f"SemanticSearch initialized with model: {model_name} (dim={self.embedding_dim})")

    def _generate_embedding(self, text: str) -> List[float]:
        """Generate embedding for text"""
        try:
            embedding = self.model.encode(text, convert_to_tensor=False)
            return embedding.tolist()
        except Exception as e:
            logger.error(f"Error generating embedding: {e}")
            raise

    def search_similar(
        self,
        query: str,
        top_k: int = 5,
        threshold: float = 0.3
    ) -> List[ContextDocument]:
        """Search for similar documents using cosine similarity"""

        try:
            # Generate query embedding
            query_embedding = self._generate_embedding(query)

            # Search in database
            with self.db_engine.connect() as conn:
                # Query document_chunks and join with documents to get metadata
                sql_query = text("""
                    SELECT
                        dc.id,
                        dc.content,
                        d.doc_metadata,
                        d.filename,
                        dc.chunk_index,
                        1 - (dc.embedding <=> CAST(:embedding AS vector)) as similarity
                    FROM document_chunks dc
                    JOIN documents d ON dc.document_id = d.id
                    WHERE 1 - (dc.embedding <=> CAST(:embedding AS vector)) > :threshold
                    ORDER BY dc.embedding <=> CAST(:embedding AS vector)
                    LIMIT :top_k
                """)

                params = {
                    "embedding": str(query_embedding),
                    "threshold": threshold,
                    "top_k": top_k
                }

                result = conn.execute(sql_query, params)

                documents = []
                for row in result:
                    # Build metadata
                    metadata = row[2] or {}
                    metadata["filename"] = row[3]
                    metadata["chunk_index"] = row[4]

                    doc = ContextDocument(
                        doc_id=str(row[0]),
                        similarity=float(row[5]),
                        content=row[1],
                        metadata=metadata
                    )
                    documents.append(doc)

                logger.info(f"Found {len(documents)} similar documents for query")
                return documents

        except Exception as e:
            logger.error(f"Error in semantic search: {e}")
            raise

    def search_by_content(
        self,
        content: str,
        top_k: int = 5
    ) -> List[ContextDocument]:
        """Direct search by chunk content (for testing)"""
        try:
            with self.db_engine.connect() as conn:
                # Also update this to use document_chunks
                sql_query = text("""
                    SELECT
                        dc.id,
                        dc.content,
                        d.doc_metadata,
                        d.filename
                    FROM document_chunks dc
                    JOIN documents d ON dc.document_id = d.id
                    WHERE dc.content ILIKE :pattern
                    LIMIT :top_k
                """)

                result = conn.execute(
                    sql_query,
                    {
                        "pattern": f"%{content}%",
                        "top_k": top_k
                    }
                )

                documents = []
                for row in result:
                    metadata = row[2] or {}
                    metadata["filename"] = row[3]
                    
                    doc = ContextDocument(
                        doc_id=str(row[0]),
                        similarity=1.0,
                        content=row[1],
                        metadata=metadata
                    )
                    documents.append(doc)

                return documents

        except Exception as e:
            logger.error(f"Error in content search: {e}")
            raise

    def batch_search(
        self,
        queries: List[str],
        top_k: int = 5,
        threshold: float = 0.5
    ) -> List[List[ContextDocument]]:
        """Batch search for multiple queries"""
        results = []
        for query in queries:
            try:
                docs = self.search_similar(query, top_k, threshold)
                results.append(docs)
            except Exception as e:
                logger.error(f"Error in batch search for query '{query}': {e}")
                results.append([])

        return results