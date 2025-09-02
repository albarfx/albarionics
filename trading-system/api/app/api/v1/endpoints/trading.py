"""
Trading endpoints for the MT5 Trading System API.
Handles trade execution, position management, and order operations.
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
import time
import uuid

from app.core.database import get_db
from app.core.database_ha import get_ha_write_db, get_ha_read_db, ha_transactional, db_circuit_breaker
from app.services.trading_service import TradingService
from app.services.base_service import NotFoundError, DatabaseError
from app.schemas.trading import (
    TradeCreate, TradeUpdate, TradeClose, TradeResponse, TradeListResponse,
    OrderCreate, OrderUpdate, OrderResponse, OrderListResponse,
    PositionResponse, PositionListResponse,
    TradeFilterParams, OrderFilterParams, PositionFilterParams,
    TradingStatusResponse
)
from app.schemas.common import PaginationParams, DataResponse

router = APIRouter()
trading_service = TradingService()


@router.get("/", response_model=DataResponse)
async def trading_info():
    """Get trading API information."""
    return DataResponse(
        data={
            "service": "Trading API",
            "version": "1.0.0",
            "endpoints": {
                "trades": "/trades",
                "positions": "/positions",
                "orders": "/orders"
            },
            "status": "active"
        },
        message="Trading API information retrieved successfully",
        timestamp=time.time()
    )


# Trade Endpoints
@router.get("/trades", response_model=TradeListResponse)
async def get_trades(
    pagination: PaginationParams = Depends(),
    filters: TradeFilterParams = Depends(),
    session: AsyncSession = Depends(get_db)
):
    """Get list of trades with filtering and pagination."""
    try:
        trades, total = await trading_service.get_trades(
            session=session,
            filters=filters,
            skip=(pagination.page - 1) * pagination.per_page,
            limit=pagination.per_page
        )
        
        total_pages = max(1, (total + pagination.per_page - 1) // pagination.per_page)
        
        return TradeListResponse(
            data=[TradeResponse.from_orm(trade) for trade in trades],
            total=total,
            page=pagination.page,
            per_page=pagination.per_page,
            total_pages=total_pages,
            message="Trades retrieved successfully",
            timestamp=time.time()
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve trades: {str(e)}")


@router.post("/trades", response_model=DataResponse[TradeResponse])
async def create_trade(
    trade_data: TradeCreate,
    session: AsyncSession = Depends(get_db)
):
    """Create a new trade."""
    try:
        # Use standard database connection for reliable operation
        trade = await trading_service.create_trade(session, trade_data)
        await session.commit()
        
        return DataResponse(
            data=TradeResponse.from_orm(trade),
            message="Trade created successfully",
            timestamp=time.time()
        )
        
    except DatabaseError as e:
        await session.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        await session.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to create trade: {str(e)}")


@router.get("/trades/{trade_id}", response_model=DataResponse[TradeResponse])
async def get_trade(
    trade_id: uuid.UUID,
    session: AsyncSession = Depends(get_db)
):
    """Get a specific trade by ID."""
    try:
        trade = await trading_service.get_trade(session, trade_id)
        if not trade:
            raise HTTPException(status_code=404, detail="Trade not found")
        
        return DataResponse(
            data=TradeResponse.from_orm(trade),
            message="Trade retrieved successfully",
            timestamp=time.time()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve trade: {str(e)}")


@router.put("/trades/{trade_id}", response_model=DataResponse[TradeResponse])
async def update_trade(
    trade_id: uuid.UUID,
    trade_data: TradeUpdate,
    session: AsyncSession = Depends(get_db)
):
    """Update a trade."""
    try:
        trade = await trading_service.update_trade(session, trade_id, trade_data)
        if not trade:
            raise HTTPException(status_code=404, detail="Trade not found")
        
        await session.commit()
        
        return DataResponse(
            data=TradeResponse.from_orm(trade),
            message="Trade updated successfully",
            timestamp=time.time()
        )
        
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Trade not found")
    except DatabaseError as e:
        await session.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        await session.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to update trade: {str(e)}")


@router.post("/trades/{trade_id}/close", response_model=DataResponse[TradeResponse])
async def close_trade(
    trade_id: uuid.UUID,
    close_data: TradeClose,
    session: AsyncSession = Depends(get_db)
):
    """Close a trade."""
    try:
        trade = await trading_service.close_trade(session, trade_id, close_data)
        await session.commit()
        
        return DataResponse(
            data=TradeResponse.from_orm(trade),
            message="Trade closed successfully",
            timestamp=time.time()
        )
        
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Trade not found")
    except DatabaseError as e:
        await session.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        await session.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to close trade: {str(e)}")


# Order Endpoints
@router.get("/orders", response_model=OrderListResponse)
async def get_orders(
    pagination: PaginationParams = Depends(),
    filters: OrderFilterParams = Depends(),
    session: AsyncSession = Depends(get_db)
):
    """Get list of orders with filtering and pagination."""
    try:
        orders, total = await trading_service.get_orders(
            session=session,
            filters=filters,
            skip=(pagination.page - 1) * pagination.per_page,
            limit=pagination.per_page
        )
        
        total_pages = max(1, (total + pagination.per_page - 1) // pagination.per_page)
        
        return OrderListResponse(
            data=[OrderResponse.from_orm(order) for order in orders],
            total=total,
            page=pagination.page,
            per_page=pagination.per_page,
            total_pages=total_pages,
            message="Orders retrieved successfully",
            timestamp=time.time()
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve orders: {str(e)}")


@router.post("/orders", response_model=DataResponse[OrderResponse])
async def create_order(
    order_data: OrderCreate,
    session: AsyncSession = Depends(get_db)
):
    """Create a new pending order."""
    try:
        order = await trading_service.create_order(session, order_data)
        await session.commit()
        
        return DataResponse(
            data=OrderResponse.from_orm(order),
            message="Order created successfully",
            timestamp=time.time()
        )
        
    except DatabaseError as e:
        await session.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        await session.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to create order: {str(e)}")


@router.put("/orders/{order_id}", response_model=DataResponse[OrderResponse])
async def update_order(
    order_id: uuid.UUID,
    order_data: OrderUpdate,
    session: AsyncSession = Depends(get_db)
):
    """Update an order."""
    try:
        order = await trading_service.update_order(session, order_id, order_data)
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")
        
        await session.commit()
        
        return DataResponse(
            data=OrderResponse.from_orm(order),
            message="Order updated successfully",
            timestamp=time.time()
        )
        
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Order not found")
    except DatabaseError as e:
        await session.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        await session.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to update order: {str(e)}")


@router.delete("/orders/{order_id}", response_model=DataResponse[OrderResponse])
async def cancel_order(
    order_id: uuid.UUID,
    session: AsyncSession = Depends(get_db)
):
    """Cancel a pending order."""
    try:
        order = await trading_service.cancel_order(session, order_id)
        await session.commit()
        
        return DataResponse(
            data=OrderResponse.from_orm(order),
            message="Order cancelled successfully",
            timestamp=time.time()
        )
        
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Order not found")
    except DatabaseError as e:
        await session.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        await session.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to cancel order: {str(e)}")


# Position Endpoints
@router.get("/positions", response_model=PositionListResponse)
async def get_positions(
    pagination: PaginationParams = Depends(),
    filters: PositionFilterParams = Depends(),
    session: AsyncSession = Depends(get_db)
):
    """Get active positions with filtering and pagination."""
    try:
        positions, total = await trading_service.get_positions(
            session=session,
            filters=filters,
            skip=(pagination.page - 1) * pagination.per_page,
            limit=pagination.per_page
        )
        
        total_pages = max(1, (total + pagination.per_page - 1) // pagination.per_page)
        
        return PositionListResponse(
            data=[PositionResponse.from_orm(position) for position in positions],
            total=total,
            page=pagination.page,
            per_page=pagination.per_page,
            total_pages=total_pages,
            message="Positions retrieved successfully",
            timestamp=time.time()
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve positions: {str(e)}")


@router.get("/positions/{position_id}", response_model=DataResponse[PositionResponse])
async def get_position(
    position_id: uuid.UUID,
    session: AsyncSession = Depends(get_db)
):
    """Get a specific position by ID."""
    try:
        position = await trading_service.get_position(session, position_id)
        if not position:
            raise HTTPException(status_code=404, detail="Position not found")
        
        return DataResponse(
            data=PositionResponse.from_orm(position),
            message="Position retrieved successfully",
            timestamp=time.time()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve position: {str(e)}")


# Trading Status
@router.get("/status", response_model=TradingStatusResponse)
async def trading_status(
    account_id: Optional[str] = Query(None, description="Filter by account ID"),
    session: AsyncSession = Depends(get_db)
):
    """Get trading system status."""
    try:
        status_data = await trading_service.get_trading_status(session, account_id)
        
        return TradingStatusResponse(
            **status_data,
            message="Trading status retrieved successfully",
            timestamp=time.time()
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve trading status: {str(e)}")
