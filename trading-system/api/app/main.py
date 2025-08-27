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

from app.core.config import settings, get_cors_origins, get_log_config
from app.core.database import init_database, close_database, DatabaseHealthCheck
from app.core.redis import init_redis, close_redis, RedisHealthCheck
from app.core.metrics import init_metrics, MetricsMiddleware
from app.core.exceptions import TradingSystemException
from app.api.v1.api import api_router

# Configure logging
logging.config.dictConfig(get_log_config())
logger = logging.getLogger(__name__)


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

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_cors_origins(),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# Add trusted host middleware for production
if settings.is_production:
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=["trading.yourdomain.com", "api.yourdomain.com"]
    )

# Add metrics middleware
if settings.METRICS_ENABLED:
    app.add_middleware(MetricsMiddleware)


# Request ID middleware for tracing
@app.middleware("http")
async def add_request_id(request: Request, call_next):
    """Add unique request ID for tracing and logging."""
    request_id = str(uuid.uuid4())
    request.state.request_id = request_id
    
    # Add request ID to response headers
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    
    return response


# Logging middleware
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log all requests with timing information."""
    start_time = time.time()
    request_id = getattr(request.state, "request_id", "unknown")
    
    # Log request
    logger.info(
        f"Request started - ID: {request_id}, Method: {request.method}, "
        f"URL: {request.url}, Client: {request.client.host if request.client else 'unknown'}"
    )
    
    # Process request
    response = await call_next(request)
    
    # Calculate processing time
    process_time = time.time() - start_time
    
    # Log response
    logger.info(
        f"Request completed - ID: {request_id}, Status: {response.status_code}, "
        f"Time: {process_time:.4f}s"
    )
    
    # Add timing header
    response.headers["X-Process-Time"] = str(process_time)
    
    return response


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
