"""
Exception handlers for FastAPI application
"""

import logging
from typing import Any, Dict, Optional

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)

class SuperDADError(Exception):
    """Base exception for Super_DAD application"""
    def __init__(self, message: str, code: str = "INTERNAL_ERROR", status_code: int = 500):
        self.message = message
        self.code = code
        self.status_code = status_code
        super().__init__(self.message)

class ValidationError(SuperDADError):
    """Validation error"""
    def __init__(self, message: str, code: str = "VALIDATION_ERROR"):
        super().__init__(message, code, status_code=400)

class AuthenticationError(SuperDADError):
    """Authentication error"""
    def __init__(self, message: str, code: str = "AUTHENTICATION_ERROR"):
        super().__init__(message, code, status_code=401)

class AuthorizationError(SuperDADError):
    """Authorization error"""
    def __init__(self, message: str, code: str = "AUTHORIZATION_ERROR"):
        super().__init__(message, code, status_code=403)

class ResourceNotFoundError(SuperDADError):
    """Resource not found error"""
    def __init__(self, message: str, code: str = "RESOURCE_NOT_FOUND"):
        super().__init__(message, code, status_code=404)

class RateLimitError(SuperDADError):
    """Rate limit error"""
    def __init__(self, message: str, code: str = "RATE_LIMIT_EXCEEDED"):
        super().__init__(message, code, status_code=429)

class ServiceUnavailableError(SuperDADError):
    """Service unavailable error"""
    def __init__(self, message: str, code: str = "SERVICE_UNAVAILABLE"):
        super().__init__(message, code, status_code=503)

async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handle validation errors"""
    errors = []
    for error in exc.errors():
        errors.append({
            "field": ".".join(str(loc) for loc in error["loc"]),
            "message": error["msg"],
            "type": error["type"]
        })
    
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "Validation failed",
                "details": errors
            }
        }
    )

async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """Handle HTTP exceptions"""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": "HTTP_ERROR",
                "message": exc.detail,
                "status_code": exc.status_code
            }
        }
    )

async def superdad_exception_handler(request: Request, exc: SuperDADError):
    """Handle Super_DAD application exceptions"""
    logger.error(f"Super_DAD error: {exc.message}", exc_info=True)
    
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": exc.code,
                "message": exc.message,
                "status_code": exc.status_code
            }
        }
    )

async def generic_exception_handler(request: Request, exc: Exception):
    """Handle generic exceptions"""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": {
                "code": "INTERNAL_SERVER_ERROR",
                "message": "An internal server error occurred",
                "status_code": status.HTTP_500_INTERNAL_SERVER_ERROR
            }
        }
    )

def setup_exception_handlers(app: FastAPI):
    """Setup exception handlers for the FastAPI application"""
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(SuperDADError, superdad_exception_handler)
    app.add_exception_handler(Exception, generic_exception_handler)

# Export
__all__ = [
    "SuperDADError",
    "ValidationError",
    "AuthenticationError",
    "AuthorizationError",
    "ResourceNotFoundError",
    "RateLimitError",
    "ServiceUnavailableError",
    "setup_exception_handlers"
]