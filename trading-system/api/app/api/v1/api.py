"""
Main API router for version 1 of the MT5 Trading System API.
Includes all endpoint routers and API configuration.
"""

from fastapi import APIRouter

from app.api.v1.endpoints import health, trading, accounts, risk, market_data, websocket, strategy, advanced_risk, performance, notifications, auth, ml, advanced_strategies

api_router = APIRouter()

# Include all endpoint routers
api_router.include_router(
    health.router,
    prefix="/health",
    tags=["Health"]
)

api_router.include_router(
    trading.router,
    prefix="/trading",
    tags=["Trading"]
)

api_router.include_router(
    accounts.router,
    prefix="/accounts",
    tags=["Accounts"]
)

api_router.include_router(
    risk.router,
    prefix="/risk",
    tags=["Risk Management"]
)

api_router.include_router(
    market_data.router,
    prefix="/market-data",
    tags=["Market Data"]
)

api_router.include_router(
    websocket.router,
    prefix="/ws",
    tags=["WebSocket"]
)

api_router.include_router(
    strategy.router,
    prefix="/strategy",
    tags=["Strategy Framework"]
)

api_router.include_router(
    advanced_risk.router,
    prefix="/advanced-risk",
    tags=["Advanced Risk Management"]
)

api_router.include_router(
    performance.router,
    prefix="/performance",
    tags=["Performance Analytics"]
)

api_router.include_router(
    notifications.router,
    prefix="/notifications",
    tags=["Notification & Alerting System"]
)

api_router.include_router(
    auth.router,
    prefix="/auth",
    tags=["Authentication & Authorization"]
)

api_router.include_router(
    ml.router,
    prefix="/ml",
    tags=["Machine Learning"]
)

api_router.include_router(
    advanced_strategies.router,
    prefix="/advanced-strategies",
    tags=["Advanced Strategies"]
)

# Root API endpoint
@api_router.get("/", tags=["API Info"])
async def api_info():
    """Get API version information."""
    return {
        "api_version": "v1",
        "service": "MT5 Trading System",
        "endpoints": {
            "health": "/health",
            "trading": "/trading",
            "accounts": "/accounts",
            "risk": "/risk",
            "advanced_risk": "/advanced-risk",
            "performance": "/performance",
            "market_data": "/market-data",
            "websocket": "/ws",
            "strategy": "/strategy",
            "advanced_strategies": "/advanced-strategies",
            "notifications": "/notifications",
            "auth": "/auth",
            "ml": "/ml"
        },
        "documentation": "/docs"
    }
