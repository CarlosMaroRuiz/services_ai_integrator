import logging
import os
import sys
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import create_engine

# Add parent directories to path
root_dir = Path(__file__).parent.parent.parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

from .core.chat_service import ChatService
from .schemas import (
    QueryRequest,
    QueryResponse,
    SessionRequest,
    SessionResponse,
    HistoryRequest,
    HealthResponse,
)


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Chat Service",
    description="Conversational AI with semantic search and LLM integration",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global chat service
chat_service = None


def get_db_engine():
    """Get database engine from config"""
    try:
        from sys import path
        from pathlib import Path
        root_dir = str(Path(__file__).parent.parent.parent)
        if root_dir not in path:
            path.insert(0, root_dir)

        from config import DatabaseConfig
        db_config = DatabaseConfig()
        engine = create_engine(
            db_config.url,
            pool_size=10,
            max_overflow=20,
            echo=False,
            pool_pre_ping=True
        )
        return engine
    except Exception as e:
        logger.error(f"Error getting DB engine: {e}")
        raise


@app.on_event("startup")
async def startup_event():
    """Initialize chat service on startup"""
    global chat_service
    try:
        logger.info("Initializing Chat Service...")
        db_engine = get_db_engine()
        chat_service = ChatService(db_engine)
        logger.info("Chat Service initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize Chat Service: {e}")
        raise


@app.get("/api/v1/health", tags=["Health"])
async def health_check():
    """Health check endpoint (orchestrator compatible)"""
    try:
        if chat_service is None:
            raise HTTPException(status_code=503, detail="Chat service not initialized")

        return {
            "status": "healthy",
            "service": "chat",
            "version": "1.0.0"
        }
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(status_code=503, detail=str(e))


@app.get("/api/v1/chat/health", response_model=HealthResponse, tags=["Health"])
async def chat_health_check():
    """Health check endpoint"""
    try:
        if chat_service is None:
            raise HTTPException(status_code=503, detail="Chat service not initialized")

        return HealthResponse(
            status="healthy",
            services={
                "chat": "operational",
                "semantic_search": "operational",
                "llm": "operational"
            }
        )
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(status_code=503, detail=str(e))


@app.post("/api/v1/chat/start", response_model=SessionResponse, tags=["Session"])
async def start_session(request: SessionRequest):
    """Start a new chat session"""
    try:
        if chat_service is None:
            raise HTTPException(status_code=503, detail="Service not initialized")

        session_id = chat_service.start_session(
            request.user_id,
            request.document_ids
        )

        session_info = chat_service.session_manager.get_session_info(session_id)

        return SessionResponse(
            session_id=session_id,
            user_id=request.user_id,
            created_at=session_info["created_at"],
            status="active"
        )

    except Exception as e:
        logger.error(f"Error starting session: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v1/chat/query", response_model=QueryResponse, tags=["Chat"])
async def process_query(request: QueryRequest):
    """Process a chat query"""
    try:
        if chat_service is None:
            raise HTTPException(status_code=503, detail="Service not initialized")

        result = await chat_service.process_query(
            request.session_id,
            request.query,
            request.top_k,
            request.threshold,
            request.allow_general_conversation,
            request.auto_web_search,
            request.enable_web_search
        )

        return QueryResponse(
            session_id=result["session_id"],
            query=result["query"],
            response=result["response"],
            sources=result["sources"],
            confidence=result["confidence"],
            tokens_used=result["total_tokens"],
            web_search_available=result.get("web_search_available", False),
            web_search_needed=result.get("web_search_needed", False),
            web_search_message=result.get("web_search_message")
        )

    except Exception as e:
        logger.error(f"Error processing query: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v1/chat/batch", tags=["Chat"])
async def batch_queries(session_id: str, queries: list[str]):
    """Process multiple queries"""
    try:
        if chat_service is None:
            raise HTTPException(status_code=503, detail="Service not initialized")

        results = await chat_service.batch_process(session_id, queries)
        return {"results": results}

    except Exception as e:
        logger.error(f"Error processing batch queries: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v1/chat/history", tags=["Chat"])
async def get_history(request: HistoryRequest):
    """Get chat history"""
    try:
        if chat_service is None:
            raise HTTPException(status_code=503, detail="Service not initialized")

        history = chat_service.get_history(
            request.session_id,
            request.limit,
            request.offset
        )

        return {"history": history}

    except Exception as e:
        logger.error(f"Error getting history: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/chat/stats/{session_id}", tags=["Chat"])
async def get_stats(session_id: str):
    """Get session statistics"""
    try:
        if chat_service is None:
            raise HTTPException(status_code=503, detail="Service not initialized")

        stats = chat_service.get_stats(session_id)
        return stats

    except Exception as e:
        logger.error(f"Error getting stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/api/v1/chat/session/{session_id}", tags=["Session"])
async def close_session(session_id: str):
    """Close a chat session"""
    try:
        if chat_service is None:
            raise HTTPException(status_code=503, detail="Service not initialized")

        chat_service.close_session(session_id)
        return {"status": "closed", "session_id": session_id}

    except Exception as e:
        logger.error(f"Error closing session: {e}")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn

    host = os.getenv("CHAT_HOST", "0.0.0.0")
    port = int(os.getenv("CHAT_PORT", 8004))

    uvicorn.run(app, host=host, port=port)
