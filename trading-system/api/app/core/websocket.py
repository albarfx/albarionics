"""
WebSocket Manager
Core WebSocket infrastructure for real-time bidirectional communication
"""
import json
import logging
import asyncio
from datetime import datetime
from typing import Dict, List, Set, Optional, Any, Callable
from fastapi import WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session
import uuid

from app.core.logging import get_logger
from app.schemas.market_data import (
    TickDataMessage, OHLCVDataMessage, MarketStatusMessage
)

logger = get_logger(__name__)


class ConnectionManager:
    """Manages WebSocket connections and message broadcasting"""

    def __init__(self):
        # Active connections by connection ID
        self.active_connections: Dict[str, WebSocket] = {}
        
        # Connection metadata
        self.connection_metadata: Dict[str, Dict[str, Any]] = {}
        
        # Subscriptions by symbol
        self.symbol_subscriptions: Dict[str, Set[str]] = {}
        
        # Subscriptions by connection
        self.connection_subscriptions: Dict[str, Set[str]] = {}
        
        # Message handlers
        self.message_handlers: Dict[str, Callable] = {}
        
        # Connection stats
        self.connection_stats: Dict[str, Dict[str, Any]] = {}

    async def connect(self, websocket: WebSocket, client_id: Optional[str] = None) -> str:
        """Accept a new WebSocket connection"""
        await websocket.accept()
        
        # Generate connection ID if not provided
        connection_id = client_id or str(uuid.uuid4())
        
        # Store connection
        self.active_connections[connection_id] = websocket
        
        # Initialize metadata
        self.connection_metadata[connection_id] = {
            "connected_at": datetime.utcnow(),
            "client_id": client_id,
            "user_agent": websocket.headers.get("user-agent", ""),
            "ip_address": websocket.client.host if websocket.client else "unknown"
        }
        
        # Initialize subscriptions
        self.connection_subscriptions[connection_id] = set()
        
        # Initialize stats
        self.connection_stats[connection_id] = {
            "messages_sent": 0,
            "messages_received": 0,
            "bytes_sent": 0,
            "bytes_received": 0,
            "last_activity": datetime.utcnow(),
            "errors": 0
        }
        
        logger.info(f"WebSocket connection established: {connection_id}")
        return connection_id

    async def disconnect(self, connection_id: str):
        """Remove a WebSocket connection"""
        if connection_id in self.active_connections:
            # Remove from symbol subscriptions
            for symbol in self.connection_subscriptions.get(connection_id, set()):
                if symbol in self.symbol_subscriptions:
                    self.symbol_subscriptions[symbol].discard(connection_id)
                    if not self.symbol_subscriptions[symbol]:
                        del self.symbol_subscriptions[symbol]
            
            # Clean up connection data
            del self.active_connections[connection_id]
            self.connection_metadata.pop(connection_id, None)
            self.connection_subscriptions.pop(connection_id, None)
            self.connection_stats.pop(connection_id, None)
            
            logger.info(f"WebSocket connection closed: {connection_id}")

    async def send_personal_message(self, message: dict, connection_id: str):
        """Send a message to a specific connection"""
        if connection_id in self.active_connections:
            try:
                websocket = self.active_connections[connection_id]
                message_str = json.dumps(message, default=str)
                await websocket.send_text(message_str)
                
                # Update stats
                stats = self.connection_stats[connection_id]
                stats["messages_sent"] += 1
                stats["bytes_sent"] += len(message_str)
                stats["last_activity"] = datetime.utcnow()
                
            except Exception as e:
                logger.error(f"Error sending message to {connection_id}: {str(e)}")
                await self.disconnect(connection_id)

    async def broadcast_to_symbol_subscribers(self, message: dict, symbol: str):
        """Broadcast a message to all subscribers of a symbol"""
        if symbol in self.symbol_subscriptions:
            subscribers = self.symbol_subscriptions[symbol].copy()
            for connection_id in subscribers:
                await self.send_personal_message(message, connection_id)

    async def broadcast_to_all(self, message: dict):
        """Broadcast a message to all connected clients"""
        connection_ids = list(self.active_connections.keys())
        for connection_id in connection_ids:
            await self.send_personal_message(message, connection_id)

    async def subscribe_to_symbol(self, connection_id: str, symbol: str):
        """Subscribe a connection to symbol updates"""
        if connection_id in self.active_connections:
            # Add to connection subscriptions
            self.connection_subscriptions[connection_id].add(symbol)
            
            # Add to symbol subscriptions
            if symbol not in self.symbol_subscriptions:
                self.symbol_subscriptions[symbol] = set()
            self.symbol_subscriptions[symbol].add(connection_id)
            
            logger.info(f"Connection {connection_id} subscribed to {symbol}")

    async def unsubscribe_from_symbol(self, connection_id: str, symbol: str):
        """Unsubscribe a connection from symbol updates"""
        if connection_id in self.connection_subscriptions:
            self.connection_subscriptions[connection_id].discard(symbol)
            
            if symbol in self.symbol_subscriptions:
                self.symbol_subscriptions[symbol].discard(connection_id)
                if not self.symbol_subscriptions[symbol]:
                    del self.symbol_subscriptions[symbol]
            
            logger.info(f"Connection {connection_id} unsubscribed from {symbol}")

    async def handle_message(self, connection_id: str, message: dict):
        """Handle incoming message from client"""
        try:
            message_type = message.get("type")
            
            # Update stats
            stats = self.connection_stats[connection_id]
            stats["messages_received"] += 1
            stats["bytes_received"] += len(json.dumps(message, default=str))
            stats["last_activity"] = datetime.utcnow()
            
            if message_type in self.message_handlers:
                await self.message_handlers[message_type](connection_id, message)
            else:
                logger.warning(f"Unknown message type: {message_type}")
                await self.send_personal_message({
                    "type": "error",
                    "message": f"Unknown message type: {message_type}"
                }, connection_id)
                
        except Exception as e:
            logger.error(f"Error handling message from {connection_id}: {str(e)}")
            stats = self.connection_stats[connection_id]
            stats["errors"] += 1
            
            await self.send_personal_message({
                "type": "error",
                "message": "Error processing message"
            }, connection_id)

    def register_message_handler(self, message_type: str, handler: Callable):
        """Register a message handler for a specific message type"""
        self.message_handlers[message_type] = handler

    def get_connection_count(self) -> int:
        """Get total number of active connections"""
        return len(self.active_connections)

    def get_symbol_subscriber_count(self, symbol: str) -> int:
        """Get number of subscribers for a symbol"""
        return len(self.symbol_subscriptions.get(symbol, set()))

    def get_connection_info(self, connection_id: str) -> Optional[Dict[str, Any]]:
        """Get information about a specific connection"""
        if connection_id in self.connection_metadata:
            return {
                **self.connection_metadata[connection_id],
                **self.connection_stats[connection_id],
                "subscriptions": list(self.connection_subscriptions.get(connection_id, set()))
            }
        return None

    def get_system_stats(self) -> Dict[str, Any]:
        """Get overall system statistics"""
        total_messages_sent = sum(stats["messages_sent"] for stats in self.connection_stats.values())
        total_messages_received = sum(stats["messages_received"] for stats in self.connection_stats.values())
        total_bytes_sent = sum(stats["bytes_sent"] for stats in self.connection_stats.values())
        total_bytes_received = sum(stats["bytes_received"] for stats in self.connection_stats.values())
        total_errors = sum(stats["errors"] for stats in self.connection_stats.values())
        
        return {
            "active_connections": len(self.active_connections),
            "total_subscriptions": sum(len(subs) for subs in self.symbol_subscriptions.values()),
            "unique_symbols": len(self.symbol_subscriptions),
            "total_messages_sent": total_messages_sent,
            "total_messages_received": total_messages_received,
            "total_bytes_sent": total_bytes_sent,
            "total_bytes_received": total_bytes_received,
            "total_errors": total_errors,
            "uptime": datetime.utcnow()  # Would need to track actual start time
        }


class MarketDataWebSocketManager:
    """Specialized WebSocket manager for market data streaming"""

    def __init__(self, connection_manager: ConnectionManager):
        self.connection_manager = connection_manager
        self.setup_message_handlers()

    def setup_message_handlers(self):
        """Setup message handlers for market data operations"""
        self.connection_manager.register_message_handler("subscribe", self.handle_subscribe)
        self.connection_manager.register_message_handler("unsubscribe", self.handle_unsubscribe)
        self.connection_manager.register_message_handler("get_quote", self.handle_get_quote)
        self.connection_manager.register_message_handler("ping", self.handle_ping)

    async def handle_subscribe(self, connection_id: str, message: dict):
        """Handle subscription requests"""
        try:
            symbol = message.get("symbol")
            subscription_type = message.get("subscription_type", "tick")  # tick, ohlcv, both
            timeframes = message.get("timeframes", [])
            
            if not symbol:
                await self.connection_manager.send_personal_message({
                    "type": "error",
                    "message": "Symbol is required for subscription"
                }, connection_id)
                return
            
            # Subscribe to symbol
            await self.connection_manager.subscribe_to_symbol(connection_id, symbol)
            
            # Send confirmation
            await self.connection_manager.send_personal_message({
                "type": "subscription_confirmed",
                "symbol": symbol,
                "subscription_type": subscription_type,
                "timeframes": timeframes,
                "timestamp": datetime.utcnow()
            }, connection_id)
            
        except Exception as e:
            logger.error(f"Error handling subscribe: {str(e)}")
            await self.connection_manager.send_personal_message({
                "type": "error",
                "message": "Error processing subscription"
            }, connection_id)

    async def handle_unsubscribe(self, connection_id: str, message: dict):
        """Handle unsubscription requests"""
        try:
            symbol = message.get("symbol")
            
            if not symbol:
                await self.connection_manager.send_personal_message({
                    "type": "error",
                    "message": "Symbol is required for unsubscription"
                }, connection_id)
                return
            
            # Unsubscribe from symbol
            await self.connection_manager.unsubscribe_from_symbol(connection_id, symbol)
            
            # Send confirmation
            await self.connection_manager.send_personal_message({
                "type": "unsubscription_confirmed",
                "symbol": symbol,
                "timestamp": datetime.utcnow()
            }, connection_id)
            
        except Exception as e:
            logger.error(f"Error handling unsubscribe: {str(e)}")
            await self.connection_manager.send_personal_message({
                "type": "error",
                "message": "Error processing unsubscription"
            }, connection_id)

    async def handle_get_quote(self, connection_id: str, message: dict):
        """Handle real-time quote requests"""
        try:
            symbol = message.get("symbol")
            
            if not symbol:
                await self.connection_manager.send_personal_message({
                    "type": "error",
                    "message": "Symbol is required for quote request"
                }, connection_id)
                return
            
            # This would integrate with MarketDataService to get real-time quote
            # For now, send a placeholder response
            await self.connection_manager.send_personal_message({
                "type": "quote_response",
                "symbol": symbol,
                "bid": "1.08450",
                "ask": "1.08465",
                "spread": 15,
                "timestamp": datetime.utcnow()
            }, connection_id)
            
        except Exception as e:
            logger.error(f"Error handling get_quote: {str(e)}")
            await self.connection_manager.send_personal_message({
                "type": "error",
                "message": "Error getting quote"
            }, connection_id)

    async def handle_ping(self, connection_id: str, message: dict):
        """Handle ping requests for connection health check"""
        await self.connection_manager.send_personal_message({
            "type": "pong",
            "timestamp": datetime.utcnow()
        }, connection_id)

    async def broadcast_tick_data(self, symbol: str, tick_data: TickDataMessage):
        """Broadcast tick data to subscribers"""
        message = {
            "type": "tick_data",
            "data": tick_data.dict()
        }
        await self.connection_manager.broadcast_to_symbol_subscribers(message, symbol)

    async def broadcast_ohlcv_data(self, symbol: str, ohlcv_data: OHLCVDataMessage):
        """Broadcast OHLCV data to subscribers"""
        message = {
            "type": "ohlcv_data",
            "data": ohlcv_data.dict()
        }
        await self.connection_manager.broadcast_to_symbol_subscribers(message, symbol)

    async def broadcast_market_status(self, symbol: str, status_data: MarketStatusMessage):
        """Broadcast market status changes to subscribers"""
        message = {
            "type": "market_status",
            "data": status_data.dict()
        }
        await self.connection_manager.broadcast_to_symbol_subscribers(message, symbol)

    async def broadcast_price_alert(self, symbol: str, alert_data: dict):
        """Broadcast price alert notifications to subscribers"""
        message = {
            "type": "price_alert",
            "data": alert_data
        }
        await self.connection_manager.broadcast_to_symbol_subscribers(message, symbol)


class TradingWebSocketManager:
    """Specialized WebSocket manager for trading operations"""

    def __init__(self, connection_manager: ConnectionManager):
        self.connection_manager = connection_manager
        self.setup_message_handlers()

    def setup_message_handlers(self):
        """Setup message handlers for trading operations"""
        self.connection_manager.register_message_handler("get_positions", self.handle_get_positions)
        self.connection_manager.register_message_handler("get_orders", self.handle_get_orders)
        self.connection_manager.register_message_handler("get_account", self.handle_get_account)

    async def handle_get_positions(self, connection_id: str, message: dict):
        """Handle position requests"""
        # This would integrate with TradingService to get positions
        await self.connection_manager.send_personal_message({
            "type": "positions_response",
            "positions": [],
            "timestamp": datetime.utcnow()
        }, connection_id)

    async def handle_get_orders(self, connection_id: str, message: dict):
        """Handle order requests"""
        # This would integrate with TradingService to get orders
        await self.connection_manager.send_personal_message({
            "type": "orders_response",
            "orders": [],
            "timestamp": datetime.utcnow()
        }, connection_id)

    async def handle_get_account(self, connection_id: str, message: dict):
        """Handle account information requests"""
        # This would integrate with AccountService to get account info
        await self.connection_manager.send_personal_message({
            "type": "account_response",
            "account": {},
            "timestamp": datetime.utcnow()
        }, connection_id)

    async def broadcast_order_update(self, order_data: dict, user_id: Optional[str] = None):
        """Broadcast order updates to relevant connections"""
        message = {
            "type": "order_update",
            "data": order_data
        }
        
        if user_id:
            # Send to specific user's connections
            # This would require user authentication and connection mapping
            pass
        else:
            # Broadcast to all trading connections
            await self.connection_manager.broadcast_to_all(message)

    async def broadcast_position_update(self, position_data: dict, user_id: Optional[str] = None):
        """Broadcast position updates to relevant connections"""
        message = {
            "type": "position_update",
            "data": position_data
        }
        
        if user_id:
            # Send to specific user's connections
            pass
        else:
            # Broadcast to all trading connections
            await self.connection_manager.broadcast_to_all(message)

    async def broadcast_account_update(self, account_data: dict, user_id: Optional[str] = None):
        """Broadcast account updates to relevant connections"""
        message = {
            "type": "account_update",
            "data": account_data
        }
        
        if user_id:
            # Send to specific user's connections
            pass
        else:
            # Broadcast to all trading connections
            await self.connection_manager.broadcast_to_all(message)

    async def broadcast_risk_alert(self, risk_data: dict, user_id: Optional[str] = None):
        """Broadcast risk alerts to relevant connections"""
        message = {
            "type": "risk_alert",
            "data": risk_data
        }
        
        if user_id:
            # Send to specific user's connections
            pass
        else:
            # Broadcast to all trading connections
            await self.connection_manager.broadcast_to_all(message)


# Global WebSocket managers
connection_manager = ConnectionManager()
market_data_ws_manager = MarketDataWebSocketManager(connection_manager)
trading_ws_manager = TradingWebSocketManager(connection_manager)


async def websocket_heartbeat():
    """Background task to maintain WebSocket connections"""
    while True:
        try:
            # Send heartbeat to all connections
            heartbeat_message = {
                "type": "heartbeat",
                "timestamp": datetime.utcnow(),
                "server_time": datetime.utcnow()
            }
            
            await connection_manager.broadcast_to_all(heartbeat_message)
            
            # Wait 30 seconds before next heartbeat
            await asyncio.sleep(30)
            
        except Exception as e:
            logger.error(f"Error in WebSocket heartbeat: {str(e)}")
            await asyncio.sleep(5)  # Short delay before retry
