"""
Main FastAPI application for the MT5 Trading System.
This is the entry point for the API server.
"""

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import logging
import time
import uuid
from typing import Dict, Any

from app.core.config import settings, get_cors_origins
from app.core.database import init_database, close_database, DatabaseHealthCheck
from app.core.redis import init_redis, close_redis, RedisHealthCheck, get_redis_client
from app.core.metrics import init_metrics, MetricsMiddleware
from app.core.exceptions import TradingSystemException, get_exception_status_code, format_exception_response
from app.core.logging import setup_logging, get_logger, LoggingMiddleware
from app.core.websocket import websocket_heartbeat
from app.core.middleware import setup_security_middleware
from app.api.v1.api import api_router

# Configure enhanced logging
setup_logging(
    log_level=getattr(settings, 'LOG_LEVEL', 'INFO'),
    log_format='json'
)
logger = get_logger('app.main')


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager.
    Handles startup and shutdown events.
    """
    # Startup
    logger.info(f"Starting {settings.APP_NAME} v{settings.VERSION}")
    logger.info(f"Environment: {settings.ENVIRONMENT}")
    logger.info(f"Debug mode: {settings.DEBUG}")
    
    try:
        # Initialize database
        await init_database()
        logger.info("Database initialized successfully")
        
        # Initialize Redis
        await init_redis()
        logger.info("Redis initialized successfully")
        
        # Initialize metrics
        if settings.METRICS_ENABLED:
            init_metrics()
            logger.info("Metrics initialized successfully")
        
        # Start WebSocket heartbeat background task
        import asyncio
        heartbeat_task = asyncio.create_task(websocket_heartbeat())
        logger.info("WebSocket heartbeat task started")
        
        logger.info("Application startup completed")
        
    except Exception as e:
        logger.error(f"Failed to initialize application: {e}")
        raise
    
    yield
    
    # Shutdown
    logger.info("Shutting down application...")
    
    try:
        # Close database connections
        await close_database()
        logger.info("Database connections closed")
        
        # Close Redis connections
        await close_redis()
        logger.info("Redis connections closed")
        
        # Cancel WebSocket heartbeat task
        if 'heartbeat_task' in locals():
            heartbeat_task.cancel()
            try:
                await heartbeat_task
            except asyncio.CancelledError:
                pass
            logger.info("WebSocket heartbeat task cancelled")
        
        logger.info("Application shutdown completed")
        
    except Exception as e:
        logger.error(f"Error during shutdown: {e}")


# Create FastAPI application
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.VERSION,
    description="High-frequency automated trading system with MT5 integration",
    openapi_url=f"{settings.API_V1_PREFIX}/openapi.json" if settings.DEBUG else None,
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
    lifespan=lifespan,
)

# Setup comprehensive security middleware
try:
    redis_client = get_redis_client()
    setup_security_middleware(app, redis_client)
    logger.info("Security middleware configured successfully")
except Exception as e:
    logger.warning(f"Failed to setup security middleware with Redis: {e}")
    # Fallback to security middleware without Redis
    setup_security_middleware(app, None)
    logger.info("Security middleware configured without Redis")

# Add trusted host middleware for production
if settings.is_production:
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=["trading.yourdomain.com", "api.yourdomain.com"]
    )

# Add metrics middleware
if settings.METRICS_ENABLED:
    app.add_middleware(MetricsMiddleware)


# Global exception handler
@app.exception_handler(TradingSystemException)
async def trading_exception_handler(request: Request, exc: TradingSystemException):
    """Handle custom trading system exceptions."""
    request_id = getattr(request.state, "request_id", "unknown")
    
    logger.error(
        f"Trading system error - ID: {request_id}, Error: {exc.__class__.__name__}, "
        f"Message: {str(exc)}"
    )
    
    return JSONResponse(
        status_code=400,
        content={
            "success": False,
            "error": exc.__class__.__name__,
            "message": str(exc),
            "request_id": request_id,
            "timestamp": time.time(),
        }
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle unexpected exceptions."""
    request_id = getattr(request.state, "request_id", "unknown")
    
    logger.error(
        f"Unexpected error - ID: {request_id}, Error: {exc.__class__.__name__}, "
        f"Message: {str(exc)}", 
        exc_info=True
    )
    
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": "InternalServerError",
            "message": "An unexpected error occurred" if settings.is_production else str(exc),
            "request_id": request_id,
            "timestamp": time.time(),
        }
    )


# Health check endpoints
@app.get("/health", tags=["Health"])
async def health_check() -> Dict[str, Any]:
    """
    Basic health check endpoint.
    Returns the application status and basic information.
    """
    return {
        "status": "healthy",
        "service": settings.APP_NAME,
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT,
        "timestamp": time.time(),
    }


@app.get("/health/detailed", tags=["Health"])
async def detailed_health_check() -> Dict[str, Any]:
    """
    Detailed health check endpoint.
    Checks all system components including database and Redis.
    """
    health_status = {
        "status": "healthy",
        "service": settings.APP_NAME,
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT,
        "timestamp": time.time(),
        "components": {}
    }
    
    # Check database
    try:
        db_healthy = await DatabaseHealthCheck.check_connection()
        db_info = await DatabaseHealthCheck.get_connection_info()
        health_status["components"]["database"] = {
            "status": "healthy" if db_healthy else "unhealthy",
            "connection_info": db_info
        }
    except Exception as e:
        health_status["components"]["database"] = {
            "status": "unhealthy",
            "error": str(e)
        }
        health_status["status"] = "degraded"
    
    # Check Redis
    try:
        redis_healthy = await RedisHealthCheck.check_connection()
        redis_info = await RedisHealthCheck.get_connection_info()
        health_status["components"]["redis"] = {
            "status": "healthy" if redis_healthy else "unhealthy",
            "connection_info": redis_info
        }
    except Exception as e:
        health_status["components"]["redis"] = {
            "status": "unhealthy",
            "error": str(e)
        }
        health_status["status"] = "degraded"
    
    return health_status


@app.get("/health/ready", tags=["Health"])
async def readiness_check() -> Dict[str, Any]:
    """
    Readiness check endpoint for Kubernetes.
    Returns 200 if the service is ready to accept traffic.
    """
    # Check critical components
    db_healthy = await DatabaseHealthCheck.check_connection()
    redis_healthy = await RedisHealthCheck.check_connection()
    
    if db_healthy and redis_healthy:
        return {
            "status": "ready",
            "timestamp": time.time(),
        }
    else:
        return JSONResponse(
            status_code=503,
            content={
                "status": "not_ready",
                "timestamp": time.time(),
                "database": "healthy" if db_healthy else "unhealthy",
                "redis": "healthy" if redis_healthy else "unhealthy",
            }
        )


@app.get("/health/live", tags=["Health"])
async def liveness_check() -> Dict[str, Any]:
    """
    Liveness check endpoint for Kubernetes.
    Returns 200 if the service is alive (basic functionality).
    """
    return {
        "status": "alive",
        "timestamp": time.time(),
    }


# Include API routes
app.include_router(api_router, prefix=settings.API_V1_PREFIX)


# Root endpoint
@app.get("/", tags=["Root"])
async def root() -> Dict[str, Any]:
    """Root endpoint with basic API information."""
    return {
        "service": settings.APP_NAME,
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT,
        "api_docs": "/docs" if settings.DEBUG else "disabled",
        "health_check": "/health",
        "api_prefix": settings.API_V1_PREFIX,
        "timestamp": time.time(),
    }


if __name__ == "__main__":
    import uvicorn
    
    # Run the application
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG,
        log_level=settings.LOG_LEVEL.lower(),
        access_log=True,
    )
