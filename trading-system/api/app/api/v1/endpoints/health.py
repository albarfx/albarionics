"""
Health check endpoints for the MT5 Trading System API.
Provides system health monitoring and status information.
"""

from fastapi import APIRouter, Depends
from typing import Dict, Any
import time

from app.core.database import DatabaseHealthCheck
from app.core.redis import RedisHealthCheck
from app.core.metrics import get_metrics_health

router = APIRouter()


@router.get("/basic")
async def basic_health() -> Dict[str, Any]:
    """
    Basic health check endpoint.
    Returns simple status without checking dependencies.
    """
    return {
        "status": "healthy",
        "timestamp": time.time(),
        "service": "MT5 Trading System API",
        "version": "1.0.0"
    }


@router.get("/detailed")
async def detailed_health() -> Dict[str, Any]:
    """
    Detailed health check endpoint.
    Checks all system components and dependencies.
    """
    health_status = {
        "status": "healthy",
        "timestamp": time.time(),
        "service": "MT5 Trading System API",
        "version": "1.0.0",
        "components": {}
    }
    
    # Check database health
    try:
        db_healthy = await DatabaseHealthCheck.check_connection()
        db_info = await DatabaseHealthCheck.get_connection_info()
        health_status["components"]["database"] = {
            "status": "healthy" if db_healthy else "unhealthy",
            "details": db_info
        }
        if not db_healthy:
            health_status["status"] = "degraded"
    except Exception as e:
        health_status["components"]["database"] = {
            "status": "unhealthy",
            "error": str(e)
        }
        health_status["status"] = "degraded"
    
    # Check Redis health
    try:
        redis_healthy = await RedisHealthCheck.check_connection()
        redis_info = await RedisHealthCheck.get_connection_info()
        health_status["components"]["redis"] = {
            "status": "healthy" if redis_healthy else "unhealthy",
            "details": redis_info
        }
        if not redis_healthy:
            health_status["status"] = "degraded"
    except Exception as e:
        health_status["components"]["redis"] = {
            "status": "unhealthy",
            "error": str(e)
        }
        health_status["status"] = "degraded"
    
    # Check metrics system
    try:
        metrics_info = get_metrics_health()
        health_status["components"]["metrics"] = metrics_info
    except Exception as e:
        health_status["components"]["metrics"] = {
            "status": "unhealthy",
            "error": str(e)
        }
    
    return health_status


@router.get("/ready")
async def readiness_check() -> Dict[str, Any]:
    """
    Kubernetes readiness probe endpoint.
    Returns 200 if service is ready to accept traffic.
    """
    # Check critical dependencies
    db_healthy = await DatabaseHealthCheck.check_connection()
    redis_healthy = await RedisHealthCheck.check_connection()
    
    if db_healthy and redis_healthy:
        return {
            "status": "ready",
            "timestamp": time.time()
        }
    else:
        # Return 503 Service Unavailable if not ready
        from fastapi import HTTPException
        raise HTTPException(
            status_code=503,
            detail={
                "status": "not_ready",
                "timestamp": time.time(),
                "database": "healthy" if db_healthy else "unhealthy",
                "redis": "healthy" if redis_healthy else "unhealthy"
            }
        )


@router.get("/live")
async def liveness_check() -> Dict[str, Any]:
    """
    Kubernetes liveness probe endpoint.
    Returns 200 if service is alive and functioning.
    """
    return {
        "status": "alive",
        "timestamp": time.time()
    }


@router.get("/startup")
async def startup_check() -> Dict[str, Any]:
    """
    Kubernetes startup probe endpoint.
    Returns 200 when service has completed startup.
    """
    # For now, just return alive status
    # In the future, this could check if initialization is complete
    return {
        "status": "started",
        "timestamp": time.time()
    }


@router.post("/basic")
async def tradingbot_heartbeat(heartbeat_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    TradingBot heartbeat endpoint.
    Accepts heartbeat data from MT5 TradingBot Expert Advisor.
    """
    return {
        "status": "heartbeat_received",
        "timestamp": time.time(),
        "service": "MT5 Trading System API",
        "version": "1.0.0",
        "heartbeat_acknowledged": True,
        "received_data": {
            "account": heartbeat_data.get("account"),
            "server": heartbeat_data.get("server"),
            "terminal": heartbeat_data.get("terminal"),
            "ea_version": heartbeat_data.get("ea_version"),
            "positions_count": heartbeat_data.get("positions_count"),
            "orders_count": heartbeat_data.get("orders_count")
        }
    }
