"""
WebSocket API Endpoints
Real-time bidirectional communication endpoints for market data and trading
"""
import json
import asyncio
from typing import Optional
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, Query, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.websocket import (
    connection_manager, 
    market_data_ws_manager, 
    trading_ws_manager
)
from app.services.market_data_service import MarketDataService
from app.services.trading_service import TradingService
from app.services.account_service import AccountService
from app.schemas.common import BaseResponse
from app.core.logging import get_logger

logger = get_logger(__name__)

router = APIRouter()


@router.websocket("/market-data")
async def websocket_market_data_endpoint(
    websocket: WebSocket,
    client_id: Optional[str] = Query(None, description="Client identifier")
):
    """WebSocket endpoint for real-time market data streaming"""
    connection_id = None
    try:
        # Accept connection
        connection_id = await connection_manager.connect(websocket, client_id)
        
        # Send welcome message
        await connection_manager.send_personal_message({
            "type": "welcome",
            "connection_id": connection_id,
            "message": "Connected to market data stream",
            "available_commands": [
                "subscribe", "unsubscribe", "get_quote", "ping"
            ]
        }, connection_id)
        
        # Message handling loop
        while True:
            try:
                # Receive message from client
                data = await websocket.receive_text()
                message = json.loads(data)
                
                # Handle the message
                await connection_manager.handle_message(connection_id, message)
                
            except WebSocketDisconnect:
                logger.info(f"Market data WebSocket disconnected: {connection_id}")
                break
            except json.JSONDecodeError:
                await connection_manager.send_personal_message({
                    "type": "error",
                    "message": "Invalid JSON format"
                }, connection_id)
            except Exception as e:
                logger.error(f"Error in market data WebSocket: {str(e)}")
                await connection_manager.send_personal_message({
                    "type": "error",
                    "message": "Internal server error"
                }, connection_id)
                
    except Exception as e:
        logger.error(f"Error establishing market data WebSocket connection: {str(e)}")
    finally:
        if connection_id:
            await connection_manager.disconnect(connection_id)


@router.websocket("/trading")
async def websocket_trading_endpoint(
    websocket: WebSocket,
    client_id: Optional[str] = Query(None, description="Client identifier")
):
    """WebSocket endpoint for real-time trading updates"""
    connection_id = None
    try:
        # Accept connection
        connection_id = await connection_manager.connect(websocket, client_id)
        
        # Send welcome message
        await connection_manager.send_personal_message({
            "type": "welcome",
            "connection_id": connection_id,
            "message": "Connected to trading stream",
            "available_commands": [
                "get_positions", "get_orders", "get_account", "ping"
            ]
        }, connection_id)
        
        # Message handling loop
        while True:
            try:
                # Receive message from client
                data = await websocket.receive_text()
                message = json.loads(data)
                
                # Handle the message
                await connection_manager.handle_message(connection_id, message)
                
            except WebSocketDisconnect:
                logger.info(f"Trading WebSocket disconnected: {connection_id}")
                break
            except json.JSONDecodeError:
                await connection_manager.send_personal_message({
                    "type": "error",
                    "message": "Invalid JSON format"
                }, connection_id)
            except Exception as e:
                logger.error(f"Error in trading WebSocket: {str(e)}")
                await connection_manager.send_personal_message({
                    "type": "error",
                    "message": "Internal server error"
                }, connection_id)
                
    except Exception as e:
        logger.error(f"Error establishing trading WebSocket connection: {str(e)}")
    finally:
        if connection_id:
            await connection_manager.disconnect(connection_id)


@router.websocket("/general")
async def websocket_general_endpoint(
    websocket: WebSocket,
    client_id: Optional[str] = Query(None, description="Client identifier")
):
    """General WebSocket endpoint for mixed communications"""
    connection_id = None
    try:
        # Accept connection
        connection_id = await connection_manager.connect(websocket, client_id)
        
        # Send welcome message
        await connection_manager.send_personal_message({
            "type": "welcome",
            "connection_id": connection_id,
            "message": "Connected to general stream",
            "available_commands": [
                "subscribe", "unsubscribe", "get_quote", "get_positions", 
                "get_orders", "get_account", "ping"
            ]
        }, connection_id)
        
        # Message handling loop
        while True:
            try:
                # Receive message from client
                data = await websocket.receive_text()
                message = json.loads(data)
                
                # Handle the message
                await connection_manager.handle_message(connection_id, message)
                
            except WebSocketDisconnect:
                logger.info(f"General WebSocket disconnected: {connection_id}")
                break
            except json.JSONDecodeError:
                await connection_manager.send_personal_message({
                    "type": "error",
                    "message": "Invalid JSON format"
                }, connection_id)
            except Exception as e:
                logger.error(f"Error in general WebSocket: {str(e)}")
                await connection_manager.send_personal_message({
                    "type": "error",
                    "message": "Internal server error"
                }, connection_id)
                
    except Exception as e:
        logger.error(f"Error establishing general WebSocket connection: {str(e)}")
    finally:
        if connection_id:
            await connection_manager.disconnect(connection_id)


# WebSocket Management Endpoints (HTTP)
@router.get("/connections", response_model=BaseResponse)
async def get_websocket_connections():
    """Get information about active WebSocket connections"""
    try:
        stats = connection_manager.get_system_stats()
        return BaseResponse(
            success=True,
            data=stats,
            message=f"Retrieved WebSocket system statistics"
        )
    except Exception as e:
        logger.error(f"Error getting WebSocket connections: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/connections/{connection_id}", response_model=BaseResponse)
async def get_websocket_connection_info(connection_id: str):
    """Get information about a specific WebSocket connection"""
    try:
        info = connection_manager.get_connection_info(connection_id)
        if not info:
            raise HTTPException(status_code=404, detail=f"Connection {connection_id} not found")
        
        return BaseResponse(
            success=True,
            data=info,
            message=f"Retrieved connection information for {connection_id}"
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting connection info: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/broadcast", response_model=BaseResponse)
async def broadcast_message_to_all(message: dict):
    """Broadcast a message to all connected WebSocket clients"""
    try:
        await connection_manager.broadcast_to_all(message)
        return BaseResponse(
            success=True,
            data={"recipients": connection_manager.get_connection_count()},
            message="Message broadcasted to all connections"
        )
    except Exception as e:
        logger.error(f"Error broadcasting message: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/broadcast/{symbol}", response_model=BaseResponse)
async def broadcast_message_to_symbol_subscribers(symbol: str, message: dict):
    """Broadcast a message to all subscribers of a specific symbol"""
    try:
        await connection_manager.broadcast_to_symbol_subscribers(message, symbol)
        subscriber_count = connection_manager.get_symbol_subscriber_count(symbol)
        return BaseResponse(
            success=True,
            data={"symbol": symbol, "recipients": subscriber_count},
            message=f"Message broadcasted to {subscriber_count} subscribers of {symbol}"
        )
    except Exception as e:
        logger.error(f"Error broadcasting message to symbol subscribers: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/send/{connection_id}", response_model=BaseResponse)
async def send_message_to_connection(connection_id: str, message: dict):
    """Send a message to a specific WebSocket connection"""
    try:
        if connection_id not in connection_manager.active_connections:
            raise HTTPException(status_code=404, detail=f"Connection {connection_id} not found")
        
        await connection_manager.send_personal_message(message, connection_id)
        return BaseResponse(
            success=True,
            data={"connection_id": connection_id},
            message=f"Message sent to connection {connection_id}"
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error sending message to connection: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.delete("/connections/{connection_id}", response_model=BaseResponse)
async def disconnect_websocket_connection(connection_id: str):
    """Forcefully disconnect a WebSocket connection"""
    try:
        if connection_id not in connection_manager.active_connections:
            raise HTTPException(status_code=404, detail=f"Connection {connection_id} not found")
        
        await connection_manager.disconnect(connection_id)
        return BaseResponse(
            success=True,
            data={"connection_id": connection_id},
            message=f"Connection {connection_id} disconnected"
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error disconnecting connection: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


# Market Data Integration Endpoints
@router.post("/market-data/tick/{symbol}", response_model=BaseResponse)
async def broadcast_tick_data(symbol: str, tick_data: dict):
    """Broadcast tick data to symbol subscribers"""
    try:
        # Create tick data message
        from app.schemas.market_data import TickDataMessage
        tick_message = TickDataMessage(**tick_data)
        
        # Broadcast to subscribers
        await market_data_ws_manager.broadcast_tick_data(symbol, tick_message)
        
        subscriber_count = connection_manager.get_symbol_subscriber_count(symbol)
        return BaseResponse(
            success=True,
            data={"symbol": symbol, "recipients": subscriber_count},
            message=f"Tick data broadcasted to {subscriber_count} subscribers"
        )
    except Exception as e:
        logger.error(f"Error broadcasting tick data: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/market-data/ohlcv/{symbol}", response_model=BaseResponse)
async def broadcast_ohlcv_data(symbol: str, ohlcv_data: dict):
    """Broadcast OHLCV data to symbol subscribers"""
    try:
        # Create OHLCV data message
        from app.schemas.market_data import OHLCVDataMessage
        ohlcv_message = OHLCVDataMessage(**ohlcv_data)
        
        # Broadcast to subscribers
        await market_data_ws_manager.broadcast_ohlcv_data(symbol, ohlcv_message)
        
        subscriber_count = connection_manager.get_symbol_subscriber_count(symbol)
        return BaseResponse(
            success=True,
            data={"symbol": symbol, "recipients": subscriber_count},
            message=f"OHLCV data broadcasted to {subscriber_count} subscribers"
        )
    except Exception as e:
        logger.error(f"Error broadcasting OHLCV data: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/market-data/status/{symbol}", response_model=BaseResponse)
async def broadcast_market_status(symbol: str, status_data: dict):
    """Broadcast market status changes to symbol subscribers"""
    try:
        # Create market status message
        from app.schemas.market_data import MarketStatusMessage
        status_message = MarketStatusMessage(**status_data)
        
        # Broadcast to subscribers
        await market_data_ws_manager.broadcast_market_status(symbol, status_message)
        
        subscriber_count = connection_manager.get_symbol_subscriber_count(symbol)
        return BaseResponse(
            success=True,
            data={"symbol": symbol, "recipients": subscriber_count},
            message=f"Market status broadcasted to {subscriber_count} subscribers"
        )
    except Exception as e:
        logger.error(f"Error broadcasting market status: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/market-data/alert/{symbol}", response_model=BaseResponse)
async def broadcast_price_alert(symbol: str, alert_data: dict):
    """Broadcast price alert to symbol subscribers"""
    try:
        # Broadcast to subscribers
        await market_data_ws_manager.broadcast_price_alert(symbol, alert_data)
        
        subscriber_count = connection_manager.get_symbol_subscriber_count(symbol)
        return BaseResponse(
            success=True,
            data={"symbol": symbol, "recipients": subscriber_count},
            message=f"Price alert broadcasted to {subscriber_count} subscribers"
        )
    except Exception as e:
        logger.error(f"Error broadcasting price alert: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


# Trading Integration Endpoints
@router.post("/trading/order-update", response_model=BaseResponse)
async def broadcast_order_update(order_data: dict, user_id: Optional[str] = None):
    """Broadcast order updates to relevant connections"""
    try:
        await trading_ws_manager.broadcast_order_update(order_data, user_id)
        
        recipient_count = connection_manager.get_connection_count()
        return BaseResponse(
            success=True,
            data={"recipients": recipient_count},
            message=f"Order update broadcasted to {recipient_count} connections"
        )
    except Exception as e:
        logger.error(f"Error broadcasting order update: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/trading/position-update", response_model=BaseResponse)
async def broadcast_position_update(position_data: dict, user_id: Optional[str] = None):
    """Broadcast position updates to relevant connections"""
    try:
        await trading_ws_manager.broadcast_position_update(position_data, user_id)
        
        recipient_count = connection_manager.get_connection_count()
        return BaseResponse(
            success=True,
            data={"recipients": recipient_count},
            message=f"Position update broadcasted to {recipient_count} connections"
        )
    except Exception as e:
        logger.error(f"Error broadcasting position update: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/trading/account-update", response_model=BaseResponse)
async def broadcast_account_update(account_data: dict, user_id: Optional[str] = None):
    """Broadcast account updates to relevant connections"""
    try:
        await trading_ws_manager.broadcast_account_update(account_data, user_id)
        
        recipient_count = connection_manager.get_connection_count()
        return BaseResponse(
            success=True,
            data={"recipients": recipient_count},
            message=f"Account update broadcasted to {recipient_count} connections"
        )
    except Exception as e:
        logger.error(f"Error broadcasting account update: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/trading/risk-alert", response_model=BaseResponse)
async def broadcast_risk_alert(risk_data: dict, user_id: Optional[str] = None):
    """Broadcast risk alerts to relevant connections"""
    try:
        await trading_ws_manager.broadcast_risk_alert(risk_data, user_id)
        
        recipient_count = connection_manager.get_connection_count()
        return BaseResponse(
            success=True,
            data={"recipients": recipient_count},
            message=f"Risk alert broadcasted to {recipient_count} connections"
        )
    except Exception as e:
        logger.error(f"Error broadcasting risk alert: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


# Health Check Endpoint
@router.get("/health", response_model=BaseResponse)
async def websocket_health_check():
    """Get WebSocket system health status"""
    try:
        stats = connection_manager.get_system_stats()
        
        # Determine health status
        health_status = "healthy"
        if stats["total_errors"] > 100:
            health_status = "degraded"
        if stats["active_connections"] == 0:
            health_status = "idle"
        
        health_data = {
            **stats,
            "health_status": health_status,
            "message_handlers": len(connection_manager.message_handlers)
        }
        
        return BaseResponse(
            success=True,
            data=health_data,
            message=f"WebSocket system is {health_status}"
        )
    except Exception as e:
        logger.error(f"Error getting WebSocket health: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")
