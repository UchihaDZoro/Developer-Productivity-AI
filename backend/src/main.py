"""
Super_DAD Backend Application
FastAPI application for the Super_DAD AI Developer Assistant
"""

import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.httpsredirect import HTTPSRedirectMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
import asyncio
import logging
from typing import Optional

from .config import settings
from .api.v1.router import api_router
from .core.events import lifespan
from .core.exceptions import setup_exception_handlers
from .core.middleware import setup_middleware
from .core.database import init_db, close_db_connection
from .core.logging import setup_logging

# Configure logging
logger = logging.getLogger(__name__)

def create_application() -> FastAPI:
    """Create and configure the FastAPI application"""
    
    # Create FastAPI app with lifespan
    app = FastAPI(
        title="Super_DAD API",
        description="Super_DAD: AI Developer Assistant Backend",
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan
    )
    
    # Setup CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.ALLOWED_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # Add middleware
    app.add_middleware(GZipMiddleware, minimum_size=1000)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.ALLOWED_HOSTS)
    
    # Add HTTPS redirect in production
    if not settings.DEBUG:
        app.add_middleware(HTTPSRedirectMiddleware)
    
    # Setup exception handlers
    setup_exception_handlers(app)
    
    # Include routers
    app.include_router(api_router, prefix="/api/v1")
    
    # Health check endpoint
    @app.get("/health")
    async def health_check():
        return {"status": "healthy", "service": "super-dad-backend"}
    
    # Root endpoint
    @app.get("/")
    async def root():
        return {
            "message": "Welcome to Super_DAD API",
            "version": "1.0.0",
            "docs": "/docs",
            "health": "/health"
        }
    
    return app

# Create the FastAPI application
app = create_application()

if __name__ == "__main__":
    import uvicorn
    
    # Run the application
    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_level="info"
    )