import logging
import uuid
from datetime import datetime
from typing import List, Optional, Dict
from sqlalchemy import text


logger = logging.getLogger(__name__)


class SessionManager:
    """Manages chat sessions and history"""

    def __init__(self, db_engine):
        self.db_engine = db_engine
        self._init_tables()

    def _init_tables(self):
        """Initialize session and message tables if they don't exist"""
        try:
            with self.db_engine.connect() as conn:
                # Create sessions table
                conn.execute(text("""
                    CREATE TABLE IF NOT EXISTS chat_sessions (
                        id VARCHAR(36) PRIMARY KEY,
                        user_id VARCHAR(100) NOT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        status VARCHAR(20) DEFAULT 'active',
                        document_ids TEXT
                    )
                """))

                # Create messages table
                conn.execute(text("""
                    CREATE TABLE IF NOT EXISTS chat_messages (
                        id VARCHAR(36) PRIMARY KEY,
                        session_id VARCHAR(36) NOT NULL REFERENCES chat_sessions(id),
                        role VARCHAR(20) NOT NULL,
                        content TEXT NOT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        tokens_used INTEGER DEFAULT 0
                    )
                """))

                conn.commit()
                logger.info("Chat tables initialized")

        except Exception as e:
            logger.warning(f"Tables may already exist or error: {e}")

    def create_session(self, user_id: str, document_ids: Optional[List[str]] = None, session_id: Optional[str] = None) -> str:
        """Create a new chat session"""
        try:
            if session_id is None:
                session_id = str(uuid.uuid4())
            doc_ids_str = ",".join(document_ids) if document_ids else None

            with self.db_engine.connect() as conn:
                conn.execute(text("""
                    INSERT INTO chat_sessions (id, user_id, document_ids)
                    VALUES (:id, :user_id, :document_ids)
                """), {"id": session_id, "user_id": user_id, "document_ids": doc_ids_str})
                conn.commit()

            logger.info(f"Created session {session_id} for user {user_id}")
            return session_id

        except Exception as e:
            logger.error(f"Error creating session: {e}")
            raise

    def add_message(self, session_id: str, role: str, content: str, tokens_used: int = 0):
        """Add message to session history"""
        try:
            message_id = str(uuid.uuid4())

            with self.db_engine.connect() as conn:
                conn.execute(text("""
                    INSERT INTO chat_messages (id, session_id, role, content, tokens_used)
                    VALUES (:id, :session_id, :role, :content, :tokens_used)
                """), {
                    "id": message_id,
                    "session_id": session_id,
                    "role": role,
                    "content": content,
                    "tokens_used": tokens_used
                })

                # Update session timestamp
                conn.execute(text("""
                    UPDATE chat_sessions SET updated_at = CURRENT_TIMESTAMP
                    WHERE id = :session_id
                """), {"session_id": session_id})

                conn.commit()

            return message_id

        except Exception as e:
            logger.error(f"Error adding message: {e}")
            raise

    def get_session_history(
        self,
        session_id: str,
        limit: int = 50,
        offset: int = 0
    ) -> List[Dict]:
        """Get message history for a session"""
        try:
            with self.db_engine.connect() as conn:
                result = conn.execute(text("""
                    SELECT id, role, content, created_at, tokens_used
                    FROM chat_messages
                    WHERE session_id = :session_id
                    ORDER BY created_at ASC
                    LIMIT :limit OFFSET :offset
                """), {
                    "session_id": session_id,
                    "limit": limit,
                    "offset": offset
                })

                messages = []
                for row in result:
                    messages.append({
                        "id": row[0],
                        "role": row[1],
                        "content": row[2],
                        "created_at": row[3],
                        "tokens_used": row[4]
                    })

                return messages

        except Exception as e:
            logger.error(f"Error getting session history: {e}")
            return []

    def get_recent_context(self, session_id: str, num_messages: int = 5) -> str:
        """Get recent messages as context"""
        try:
            messages = self.get_session_history(session_id, limit=num_messages)
            context = "\n".join([
                f"{msg['role'].upper()}: {msg['content']}"
                for msg in messages
            ])
            return context

        except Exception as e:
            logger.error(f"Error getting recent context: {e}")
            return ""

    def get_session_info(self, session_id: str) -> Optional[Dict]:
        """Get session information"""
        try:
            with self.db_engine.connect() as conn:
                result = conn.execute(text("""
                    SELECT id, user_id, created_at, status, document_ids
                    FROM chat_sessions
                    WHERE id = :session_id
                """), {"session_id": session_id})

                row = result.fetchone()
                if row:
                    return {
                        "session_id": row[0],
                        "user_id": row[1],
                        "created_at": row[2],
                        "status": row[3],
                        "document_ids": row[4].split(",") if row[4] else []
                    }
                return None

        except Exception as e:
            logger.error(f"Error getting session info: {e}")
            return None

    def close_session(self, session_id: str):
        """Close a session"""
        try:
            with self.db_engine.connect() as conn:
                conn.execute(text("""
                    UPDATE chat_sessions SET status = 'closed'
                    WHERE id = :session_id
                """), {"session_id": session_id})
                conn.commit()

            logger.info(f"Closed session {session_id}")

        except Exception as e:
            logger.error(f"Error closing session: {e}")

    def count_session_tokens(self, session_id: str) -> int:
        """Count total tokens used in a session"""
        try:
            with self.db_engine.connect() as conn:
                result = conn.execute(text("""
                    SELECT COALESCE(SUM(tokens_used), 0)
                    FROM chat_messages
                    WHERE session_id = :session_id
                """), {"session_id": session_id})

                total = result.scalar()
                return int(total) if total else 0

        except Exception as e:
            logger.error(f"Error counting tokens: {e}")
            return 0
