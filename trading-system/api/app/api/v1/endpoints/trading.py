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


@router.post("/trades", response_model=DataResponse)
async def create_trade(
    trade_data: TradeCreate,
    session: AsyncSession = Depends(get_db)
):
    """Create a new trade using direct SQL approach."""
    try:
        # Import required modules
        from sqlalchemy import text
        import uuid
        from datetime import datetime
        
        # Generate identifiers
        trade_uuid = uuid.uuid4()
        trade_id = f"TRADE_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}"
        now = datetime.utcnow()
        
        # Direct SQL execution
        result = await session.execute(text("""
            INSERT INTO trades (id, trade_id, account_id, symbol, order_type, volume, open_price, status, opened_at, created_at, updated_at)
            VALUES (:id, :trade_id, :account_id, :symbol, :order_type, :volume, :open_price, :status, :opened_at, :created_at, :updated_at)
            RETURNING id, trade_id, account_id, symbol, order_type, volume, open_price, status, opened_at, created_at, updated_at
        """), {
            'id': trade_uuid,
            'trade_id': trade_id,
            'account_id': trade_data.account_id,
            'symbol': trade_data.symbol.upper(),
            'order_type': trade_data.order_type,
            'volume': float(trade_data.volume),
            'open_price': float(trade_data.open_price),
            'status': 'open',
            'opened_at': now,
            'created_at': now,
            'updated_at': now
        })
        
        row = result.fetchone()
        await session.commit()
        
        # Create response
        trade_response = {
            "id": str(row.id),
            "trade_id": row.trade_id,
            "account_id": row.account_id,
            "symbol": row.symbol,
            "order_type": row.order_type,
            "volume": str(row.volume),
            "open_price": str(row.open_price),
            "status": row.status,
            "opened_at": row.opened_at.isoformat(),
            "created_at": row.created_at.isoformat(),
            "updated_at": row.updated_at.isoformat()
        }
        
        return DataResponse(
            data=trade_response,
            message="Trade created successfully",
            timestamp=time.time()
        )
        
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


# Trade Execution Results Endpoint
@router.post("/execution-results", response_model=DataResponse)
async def receive_trade_execution_result(
    execution_result: dict,
    session: AsyncSession = Depends(get_db)
):
    """Receive trade execution results from MT5 TradingBot."""
    try:
        # Log the execution result for monitoring
        print(f"Trade execution result received: {execution_result}")
        
        # Extract key information
        success = execution_result.get("success", False)
        ticket = execution_result.get("ticket", 0)
        error = execution_result.get("error", "")
        magic_number = execution_result.get("magic_number", 0)
        
        # Store execution result (you could save this to a database table if needed)
        # For now, we'll just acknowledge receipt
        
        response_message = "Trade execution result received successfully"
        if not success:
            response_message = f"Trade execution failed: {error}"
        
        return DataResponse(
            data={
                "acknowledged": True,
                "success": success,
                "ticket": ticket,
                "magic_number": magic_number,
                "processed_at": time.time()
            },
            message=response_message,
            timestamp=time.time()
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to process execution result: {str(e)}")


@router.post("/positions/sync", response_model=DataResponse)
async def sync_positions(
    positions_data: dict,
    session: AsyncSession = Depends(get_db)
):
    """Sync positions from MT5 TradingBot."""
    try:
        # Extract position data
        positions = positions_data.get("positions", [])
        magic_number = positions_data.get("magic_number", 0)
        
        # Process each position
        synced_positions = []
        for position in positions:
            synced_position = {
                "ticket": position.get("ticket"),
                "symbol": position.get("symbol"),
                "type": position.get("type"),
                "volume": position.get("volume"),
                "price_open": position.get("price_open"),
                "price_current": position.get("price_current"),
                "profit": position.get("profit"),
                "swap": position.get("swap"),
                "commission": position.get("commission"),
                "comment": position.get("comment")
            }
            synced_positions.append(synced_position)
        
        return DataResponse(
            data={
                "synced_positions": synced_positions,
                "magic_number": magic_number,
                "sync_count": len(synced_positions),
                "synced_at": time.time()
            },
            message="Positions synchronized successfully",
            timestamp=time.time()
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to sync positions: {str(e)}")


@router.post("/transactions", response_model=DataResponse)
async def report_transaction(
    transaction_data: dict,
    session: AsyncSession = Depends(get_db)
):
    """Report transaction from MT5 TradingBot."""
    try:
        # Extract transaction data
        transaction = {
            "type": transaction_data.get("type"),
            "deal": transaction_data.get("deal"),
            "order": transaction_data.get("order"),
            "symbol": transaction_data.get("symbol"),
            "volume": transaction_data.get("volume"),
            "price": transaction_data.get("price"),
            "timestamp": transaction_data.get("timestamp"),
            "magic_number": transaction_data.get("magic_number"),
            "retcode": transaction_data.get("retcode")
        }
        
        return DataResponse(
            data={
                "transaction_logged": True,
                "transaction": transaction,
                "logged_at": time.time()
            },
            message="Transaction reported successfully",
            timestamp=time.time()
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to report transaction: {str(e)}")


# Trade Execution Queue System
# Global queue to store pending trade execution requests
_trade_execution_queue = []

@router.post("/queue/add", response_model=DataResponse)
async def add_trade_to_queue(
    trade_request: dict,
    session: AsyncSession = Depends(get_db)
):
    """Add a trade execution request to the queue for TradingBot to process."""
    try:
        # Add request ID and timestamp
        trade_request["request_id"] = str(uuid.uuid4())
        trade_request["queued_at"] = time.time()
        trade_request["status"] = "pending"
        
        # Add to queue
        _trade_execution_queue.append(trade_request)
        
        return DataResponse(
            data={
                "request_id": trade_request["request_id"],
                "queued_at": trade_request["queued_at"],
                "queue_position": len(_trade_execution_queue)
            },
            message="Trade request added to execution queue",
            timestamp=time.time()
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to add trade to queue: {str(e)}")


@router.get("/queue/pending", response_model=DataResponse)
async def get_pending_trades(
    magic_number: Optional[int] = Query(None, description="Filter by magic number"),
    session: AsyncSession = Depends(get_db)
):
    """Get pending trade execution requests for TradingBot to process."""
    try:
        # Filter pending trades
        pending_trades = []
        for trade in _trade_execution_queue:
            if trade.get("status") == "pending":
                # Filter by magic number if specified
                if magic_number is None or trade.get("magic_number") == magic_number:
                    pending_trades.append(trade)
        
        return DataResponse(
            data=pending_trades,
            message=f"Retrieved {len(pending_trades)} pending trade requests",
            timestamp=time.time()
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get pending trades: {str(e)}")


@router.post("/queue/complete", response_model=DataResponse)
async def mark_trade_complete(
    completion_data: dict,
    session: AsyncSession = Depends(get_db)
):
    """Mark a trade execution request as completed."""
    try:
        request_id = completion_data.get("request_id")
        success = completion_data.get("success", False)
        error = completion_data.get("error", "")
        
        # Find and update the trade in queue
        for trade in _trade_execution_queue:
            if trade.get("request_id") == request_id:
                trade["status"] = "completed" if success else "failed"
                trade["completed_at"] = time.time()
                trade["execution_result"] = completion_data
                break
        
        return DataResponse(
            data={
                "request_id": request_id,
                "status": "completed" if success else "failed",
                "completed_at": time.time()
            },
            message="Trade execution status updated",
            timestamp=time.time()
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to mark trade complete: {str(e)}")


@router.get("/queue/status", response_model=DataResponse)
async def get_queue_status(session: AsyncSession = Depends(get_db)):
    """Get trade execution queue status."""
    try:
        pending_count = sum(1 for trade in _trade_execution_queue if trade.get("status") == "pending")
        completed_count = sum(1 for trade in _trade_execution_queue if trade.get("status") == "completed")
        failed_count = sum(1 for trade in _trade_execution_queue if trade.get("status") == "failed")
        
        return DataResponse(
            data={
                "total_requests": len(_trade_execution_queue),
                "pending": pending_count,
                "completed": completed_count,
                "failed": failed_count,
                "queue_health": "healthy" if pending_count < 100 else "overloaded"
            },
            message="Trade execution queue status retrieved",
            timestamp=time.time()
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get queue status: {str(e)}")
