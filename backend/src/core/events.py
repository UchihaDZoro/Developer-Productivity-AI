"""
Event handlers for FastAPI application lifecycle
"""

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from .database import init_db, close_db_connection
from src.config import settings

logger = logging.getLogger(__name__)

async def create_start_app_handler():
    """
    Handler for application startup events
    """
    async def start_app():
        logger.info(f"Starting {settings.APP_NAME} in {settings.ENVIRONMENT} mode")
        
        # Initialize database
        try:
            await init_db()
            logger.info("Database initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize database: {e}")
            raise
        
        # Initialize other services here
        logger.info("Application startup completed")
    
    return start_app

async def create_stop_app_handler():
    """
    Handler for application shutdown events
    """
    async def stop_app():
        logger.info(f"Shutting down {settings.APP_NAME}")
        
        # Close database connection
        try:
            await close_db_connection()
            logger.info("Database connection closed")
        except Exception as e:
            logger.error(f"Error closing database connection: {e}")
        
        # Clean up other resources here
        logger.info("Application shutdown completed")
    
    return stop_app

@asynccontextmanager
async def lifespan(app):
    """
    Lifespan context manager for FastAPI application
    """
    # Startup
    start_handler = await create_start_app_handler()
    await start_handler()
    
    yield
    
    # Shutdown
    stop_handler = await create_stop_app_handler()
    await stop_handler()

# Export
__all__ = [
    "create_start_app_handler",
    "create_stop_app_handler",
    "lifespan"
]