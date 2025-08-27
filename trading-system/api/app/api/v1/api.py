"""
Main API router for version 1 of the MT5 Trading System API.
Includes all endpoint routers and API configuration.
"""

from fastapi import APIRouter

from app.api.v1.endpoints import health, trading, accounts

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
            "accounts": "/accounts"
        },
        "documentation": "/docs"
    }
