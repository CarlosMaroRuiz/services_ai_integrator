from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import os
import sys
from pathlib import Path

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")))

from config import ServicesConfig, LoggingConfig
from services.generation.routes import router

app = FastAPI(
    title="Material Generation Service",
    description="Service for generating educational materials (study guides, lesson plans)",
    version="1.0.0"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routes
app.include_router(router, prefix="/api/v1/generation", tags=["generation"])

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "generation"}

@app.get("/api/v1/health")
async def health_check_v1():
    return {"status": "healthy", "service": "generation", "version": "1.0.0"}

if __name__ == "__main__":
    uvicorn.run(
        "services.generation.main:app",
        host="0.0.0.0",
        port=8006,
        reload=False
    )
