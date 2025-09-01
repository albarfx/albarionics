"""
WebSocket Integration Tests
Comprehensive test suite for Sprint 2.4: WebSocket Implementation
"""
import pytest
import asyncio
import json
from datetime import datetime
from decimal import Decimal
from unittest.mock import Mock, AsyncMock, patch
from fastapi.testclient import TestClient
from fastapi import WebSocket

from app.core.websocket import (
    ConnectionManager, MarketDataWebSocketManager, TradingWebSocketManager,
    connection_manager, market_data_ws_manager, trading_ws_manager
)
from app.schemas.market_data import TickDataMessage, OHLCVDataMessage, MarketStatusMessage, TimeFrame


class TestConnectionManager:
    """Test suite for ConnectionManager"""

    @pytest.fixture
    def manager(self):
        """Fresh connection manager instance"""
        return ConnectionManager()

    @pytest.fixture
    def mock_websocket(self):
        """Mock WebSocket connection"""
        websocket = Mock(spec=WebSocket)
        websocket.accept = AsyncMock()
        websocket.send_text = AsyncMock()
        websocket.headers = {"user-agent": "test-client"}
        websocket.client = Mock()
        websocket.client.host = "127.0.0.1"
        return websocket

    @pytest.mark.asyncio
    async def test_connect_websocket(self, manager, mock_websocket):
        """Test WebSocket connection establishment"""
        connection_id = await manager.connect(mock_websocket, "test_client")
        
        assert connection_id == "test_client"
        assert connection_id in manager.active_connections
        assert connection_id in manager.connection_metadata
        assert connection_id in manager.connection_subscriptions
        assert connection_id in manager.connection_stats
        mock_websocket.accept.assert_called_once()

    @pytest.mark.asyncio
    async def test_connect_websocket_auto_id(self, manager, mock_websocket):
        """Test WebSocket connection with auto-generated ID"""
        connection_id = await manager.connect(mock_websocket)
        
        assert connection_id is not None
        assert len(connection_id) == 36  # UUID length
        assert connection_id in manager.active_connections

    @pytest.mark.asyncio
    async def test_disconnect_websocket(self, manager, mock_websocket):
        """Test WebSocket disconnection"""
        connection_id = await manager.connect(mock_websocket, "test_client")
        
        # Subscribe to a symbol
        await manager.subscribe_to_symbol(connection_id, "EURUSD")
        
        # Disconnect
        await manager.disconnect(connection_id)
        
        assert connection_id not in manager.active_connections
        assert connection_id not in manager.connection_metadata
        assert connection_id not in manager.connection_subscriptions
        assert connection_id not in manager.connection_stats
        assert "EURUSD" not in manager.symbol_subscriptions

    @pytest.mark.asyncio
    async def test_send_personal_message(self, manager, mock_websocket):
        """Test sending message to specific connection"""
        connection_id = await manager.connect(mock_websocket, "test_client")
        
        message = {"type": "test", "data": "hello"}
        await manager.send_personal_message(message, connection_id)
        
        mock_websocket.send_text.assert_called_once()
        sent_message = json.loads(mock_websocket.send_text.call_args[0][0])
        assert sent_message == message
        
        # Check stats updated
        stats = manager.connection_stats[connection_id]
        assert stats["messages_sent"] == 1
        assert stats["bytes_sent"] > 0

    @pytest.mark.asyncio
    async def test_send_message_connection_error(self, manager, mock_websocket):
        """Test handling connection error during message send"""
        connection_id = await manager.connect(mock_websocket, "test_client")
        
        # Mock send_text to raise exception
        mock_websocket.send_text.side_effect = Exception("Connection lost")
        
        message = {"type": "test", "data": "hello"}
        await manager.send_personal_message(message, connection_id)
        
        # Connection should be removed after error
        assert connection_id not in manager.active_connections

    @pytest.mark.asyncio
    async def test_subscribe_to_symbol(self, manager, mock_websocket):
        """Test symbol subscription"""
        connection_id = await manager.connect(mock_websocket, "test_client")
        
        await manager.subscribe_to_symbol(connection_id, "EURUSD")
        
        assert "EURUSD" in manager.connection_subscriptions[connection_id]
        assert connection_id in manager.symbol_subscriptions["EURUSD"]

    @pytest.mark.asyncio
    async def test_unsubscribe_from_symbol(self, manager, mock_websocket):
        """Test symbol unsubscription"""
        connection_id = await manager.connect(mock_websocket, "test_client")
        
        # Subscribe first
        await manager.subscribe_to_symbol(connection_id, "EURUSD")
        
        # Then unsubscribe
        await manager.unsubscribe_from_symbol(connection_id, "EURUSD")
        
        assert "EURUSD" not in manager.connection_subscriptions[connection_id]
        assert "EURUSD" not in manager.symbol_subscriptions

    @pytest.mark.asyncio
    async def test_broadcast_to_symbol_subscribers(self, manager):
        """Test broadcasting to symbol subscribers"""
        # Create multiple connections
        websocket1 = Mock(spec=WebSocket)
        websocket1.accept = AsyncMock()
        websocket1.send_text = AsyncMock()
        websocket1.headers = {"user-agent": "test-client-1"}
        websocket1.client = Mock()
        websocket1.client.host = "127.0.0.1"
        
        websocket2 = Mock(spec=WebSocket)
        websocket2.accept = AsyncMock()
        websocket2.send_text = AsyncMock()
        websocket2.headers = {"user-agent": "test-client-2"}
        websocket2.client = Mock()
        websocket2.client.host = "127.0.0.1"
        
        conn1 = await manager.connect(websocket1, "client1")
        conn2 = await manager.connect(websocket2, "client2")
        
        # Subscribe both to EURUSD
        await manager.subscribe_to_symbol(conn1, "EURUSD")
        await manager.subscribe_to_symbol(conn2, "EURUSD")
        
        # Broadcast message
        message = {"type": "tick", "symbol": "EURUSD", "bid": 1.0845}
        await manager.broadcast_to_symbol_subscribers(message, "EURUSD")
        
        # Both should receive the message
        websocket1.send_text.assert_called_once()
        websocket2.send_text.assert_called_once()

    @pytest.mark.asyncio
    async def test_broadcast_to_all(self, manager):
        """Test broadcasting to all connections"""
        # Create multiple connections
        websocket1 = Mock(spec=WebSocket)
        websocket1.accept = AsyncMock()
        websocket1.send_text = AsyncMock()
        websocket1.headers = {"user-agent": "test-client-1"}
        websocket1.client = Mock()
        websocket1.client.host = "127.0.0.1"
        
        websocket2 = Mock(spec=WebSocket)
        websocket2.accept = AsyncMock()
        websocket2.send_text = AsyncMock()
        websocket2.headers = {"user-agent": "test-client-2"}
        websocket2.client = Mock()
        websocket2.client.host = "127.0.0.1"
        
        await manager.connect(websocket1, "client1")
        await manager.connect(websocket2, "client2")
        
        # Broadcast message
        message = {"type": "announcement", "data": "System maintenance"}
        await manager.broadcast_to_all(message)
        
        # Both should receive the message
        websocket1.send_text.assert_called_once()
        websocket2.send_text.assert_called_once()

    @pytest.mark.asyncio
    async def test_handle_message_success(self, manager, mock_websocket):
        """Test successful message handling"""
        connection_id = await manager.connect(mock_websocket, "test_client")
        
        # Register a test handler
        async def test_handler(conn_id, message):
            assert conn_id == connection_id
            assert message["type"] == "test"
        
        manager.register_message_handler("test", test_handler)
        
        # Handle message
        message = {"type": "test", "data": "hello"}
        await manager.handle_message(connection_id, message)
        
        # Check stats updated
        stats = manager.connection_stats[connection_id]
        assert stats["messages_received"] == 1
        assert stats["bytes_received"] > 0

    @pytest.mark.asyncio
    async def test_handle_message_unknown_type(self, manager, mock_websocket):
        """Test handling unknown message type"""
        connection_id = await manager.connect(mock_websocket, "test_client")
        
        message = {"type": "unknown", "data": "hello"}
        await manager.handle_message(connection_id, message)
        
        # Should send error message
        mock_websocket.send_text.assert_called()
        error_message = json.loads(mock_websocket.send_text.call_args[0][0])
        assert error_message["type"] == "error"

    @pytest.mark.asyncio
    async def test_handle_message_handler_error(self, manager, mock_websocket):
        """Test handling message when handler raises exception"""
        connection_id = await manager.connect(mock_websocket, "test_client")
        
        # Register a handler that raises exception
        async def error_handler(conn_id, message):
            raise Exception("Handler error")
        
        manager.register_message_handler("error_test", error_handler)
        
        message = {"type": "error_test", "data": "hello"}
        await manager.handle_message(connection_id, message)
        
        # Should send error message and increment error count
        mock_websocket.send_text.assert_called()
        stats = manager.connection_stats[connection_id]
        assert stats["errors"] == 1

    def test_get_connection_count(self, manager):
        """Test getting connection count"""
        assert manager.get_connection_count() == 0
        
        # Add some mock connections
        manager.active_connections["conn1"] = Mock()
        manager.active_connections["conn2"] = Mock()
        
        assert manager.get_connection_count() == 2

    def test_get_symbol_subscriber_count(self, manager):
        """Test getting symbol subscriber count"""
        assert manager.get_symbol_subscriber_count("EURUSD") == 0
        
        # Add some mock subscribers
        manager.symbol_subscriptions["EURUSD"] = {"conn1", "conn2", "conn3"}
        
        assert manager.get_symbol_subscriber_count("EURUSD") == 3

    def test_get_connection_info(self, manager):
        """Test getting connection information"""
        # No connection
        assert manager.get_connection_info("nonexistent") is None
        
        # Add mock connection data
        manager.connection_metadata["conn1"] = {"connected_at": datetime.utcnow()}
        manager.connection_stats["conn1"] = {"messages_sent": 5}
        manager.connection_subscriptions["conn1"] = {"EURUSD", "GBPUSD"}
        
        info = manager.get_connection_info("conn1")
        assert info is not None
        assert info["messages_sent"] == 5
        assert "EURUSD" in info["subscriptions"]

    def test_get_system_stats(self, manager):
        """Test getting system statistics"""
        # Add mock data
        manager.active_connections["conn1"] = Mock()
        manager.connection_stats["conn1"] = {
            "messages_sent": 10,
            "messages_received": 5,
            "bytes_sent": 1000,
            "bytes_received": 500,
            "errors": 1
        }
        manager.symbol_subscriptions["EURUSD"] = {"conn1"}
        
        stats = manager.get_system_stats()
        
        assert stats["active_connections"] == 1
        assert stats["total_messages_sent"] == 10
        assert stats["total_messages_received"] == 5
        assert stats["total_bytes_sent"] == 1000
        assert stats["total_bytes_received"] == 500
        assert stats["total_errors"] == 1
        assert stats["unique_symbols"] == 1


class TestMarketDataWebSocketManager:
    """Test suite for MarketDataWebSocketManager"""

    @pytest.fixture
    def connection_manager(self):
        """Mock connection manager"""
        return Mock(spec=ConnectionManager)

    @pytest.fixture
    def ws_manager(self, connection_manager):
        """Market data WebSocket manager"""
        return MarketDataWebSocketManager(connection_manager)

    @pytest.mark.asyncio
    async def test_handle_subscribe_success(self, ws_manager, connection_manager):
        """Test successful subscription handling"""
        connection_manager.subscribe_to_symbol = AsyncMock()
        connection_manager.send_personal_message = AsyncMock()
        
        message = {
            "symbol": "EURUSD",
            "subscription_type": "tick",
            "timeframes": ["M1", "M5"]
        }
        
        await ws_manager.handle_subscribe("conn1", message)
        
        connection_manager.subscribe_to_symbol.assert_called_once_with("conn1", "EURUSD")
        connection_manager.send_personal_message.assert_called_once()
        
        # Check confirmation message
        call_args = connection_manager.send_personal_message.call_args
        confirmation = call_args[0][0]
        assert confirmation["type"] == "subscription_confirmed"
        assert confirmation["symbol"] == "EURUSD"

    @pytest.mark.asyncio
    async def test_handle_subscribe_missing_symbol(self, ws_manager, connection_manager):
        """Test subscription handling with missing symbol"""
        connection_manager.send_personal_message = AsyncMock()
        
        message = {"subscription_type": "tick"}
        
        await ws_manager.handle_subscribe("conn1", message)
        
        # Should send error message
        connection_manager.send_personal_message.assert_called_once()
        call_args = connection_manager.send_personal_message.call_args
        error_message = call_args[0][0]
        assert error_message["type"] == "error"

    @pytest.mark.asyncio
    async def test_handle_unsubscribe_success(self, ws_manager, connection_manager):
        """Test successful unsubscription handling"""
        connection_manager.unsubscribe_from_symbol = AsyncMock()
        connection_manager.send_personal_message = AsyncMock()
        
        message = {"symbol": "EURUSD"}
        
        await ws_manager.handle_unsubscribe("conn1", message)
        
        connection_manager.unsubscribe_from_symbol.assert_called_once_with("conn1", "EURUSD")
        connection_manager.send_personal_message.assert_called_once()
        
        # Check confirmation message
        call_args = connection_manager.send_personal_message.call_args
        confirmation = call_args[0][0]
        assert confirmation["type"] == "unsubscription_confirmed"

    @pytest.mark.asyncio
    async def test_handle_get_quote(self, ws_manager, connection_manager):
        """Test quote request handling"""
        connection_manager.send_personal_message = AsyncMock()
        
        message = {"symbol": "EURUSD"}
        
        await ws_manager.handle_get_quote("conn1", message)
        
        connection_manager.send_personal_message.assert_called_once()
        call_args = connection_manager.send_personal_message.call_args
        response = call_args[0][0]
        assert response["type"] == "quote_response"
        assert response["symbol"] == "EURUSD"

    @pytest.mark.asyncio
    async def test_handle_ping(self, ws_manager, connection_manager):
        """Test ping handling"""
        connection_manager.send_personal_message = AsyncMock()
        
        await ws_manager.handle_ping("conn1", {})
        
        connection_manager.send_personal_message.assert_called_once()
        call_args = connection_manager.send_personal_message.call_args
        response = call_args[0][0]
        assert response["type"] == "pong"

    @pytest.mark.asyncio
    async def test_broadcast_tick_data(self, ws_manager, connection_manager):
        """Test tick data broadcasting"""
        connection_manager.broadcast_to_symbol_subscribers = AsyncMock()
        
        tick_data = TickDataMessage(
            symbol="EURUSD",
            bid=Decimal("1.08450"),
            ask=Decimal("1.08465"),
            timestamp=datetime.utcnow()
        )
        
        await ws_manager.broadcast_tick_data("EURUSD", tick_data)
        
        connection_manager.broadcast_to_symbol_subscribers.assert_called_once()
        call_args = connection_manager.broadcast_to_symbol_subscribers.call_args
        message = call_args[0][0]
        assert message["type"] == "tick_data"
        assert message["data"]["symbol"] == "EURUSD"

    @pytest.mark.asyncio
    async def test_broadcast_ohlcv_data(self, ws_manager, connection_manager):
        """Test OHLCV data broadcasting"""
        connection_manager.broadcast_to_symbol_subscribers = AsyncMock()
        
        ohlcv_data = OHLCVDataMessage(
            symbol="EURUSD",
            timeframe=TimeFrame.M1,
            open_price=Decimal("1.08450"),
            high_price=Decimal("1.08470"),
            low_price=Decimal("1.08440"),
            close_price=Decimal("1.08460"),
            tick_volume=Decimal("100"),
            timestamp=datetime.utcnow(),
            is_complete=True
        )
        
        await ws_manager.broadcast_ohlcv_data("EURUSD", ohlcv_data)
        
        connection_manager.broadcast_to_symbol_subscribers.assert_called_once()
        call_args = connection_manager.broadcast_to_symbol_subscribers.call_args
        message = call_args[0][0]
        assert message["type"] == "ohlcv_data"
        assert message["data"]["symbol"] == "EURUSD"

    @pytest.mark.asyncio
    async def test_broadcast_market_status(self, ws_manager, connection_manager):
        """Test market status broadcasting"""
        connection_manager.broadcast_to_symbol_subscribers = AsyncMock()
        
        status_data = MarketStatusMessage(
            symbol="EURUSD",
            is_open=True,
            session="london"
        )
        
        await ws_manager.broadcast_market_status("EURUSD", status_data)
        
        connection_manager.broadcast_to_symbol_subscribers.assert_called_once()
        call_args = connection_manager.broadcast_to_symbol_subscribers.call_args
        message = call_args[0][0]
        assert message["type"] == "market_status"

    @pytest.mark.asyncio
    async def test_broadcast_price_alert(self, ws_manager, connection_manager):
        """Test price alert broadcasting"""
        connection_manager.broadcast_to_symbol_subscribers = AsyncMock()
        
        alert_data = {
            "alert_id": 123,
            "title": "EURUSD Above 1.09",
            "message": "Price alert triggered"
        }
        
        await ws_manager.broadcast_price_alert("EURUSD", alert_data)
        
        connection_manager.broadcast_to_symbol_subscribers.assert_called_once()
        call_args = connection_manager.broadcast_to_symbol_subscribers.call_args
        message = call_args[0][0]
        assert message["type"] == "price_alert"
        assert message["data"]["alert_id"] == 123


class TestTradingWebSocketManager:
    """Test suite for TradingWebSocketManager"""

    @pytest.fixture
    def connection_manager(self):
        """Mock connection manager"""
        return Mock(spec=ConnectionManager)

    @pytest.fixture
    def ws_manager(self, connection_manager):
        """Trading WebSocket manager"""
        return TradingWebSocketManager(connection_manager)

    @pytest.mark.asyncio
    async def test_handle_get_positions(self, ws_manager, connection_manager):
        """Test positions request handling"""
        connection_manager.send_personal_message = AsyncMock()
        
        await ws_manager.handle_get_positions("conn1", {})
        
        connection_manager.send_personal_message.assert_called_once()
        call_args = connection_manager.send_personal_message.call_args
        response = call_args[0][0]
        assert response["type"] == "positions_response"

    @pytest.mark.asyncio
    async def test_handle_get_orders(self, ws_manager, connection_manager):
        """Test orders request handling"""
        connection_manager.send_personal_message = AsyncMock()
        
        await ws_manager.handle_get_orders("conn1", {})
        
        connection_manager.send_personal_message.assert_called_once()
        call_args = connection_manager.send_personal_message.call_args
        response = call_args[0][0]
        assert response["type"] == "orders_response"

    @pytest.mark.asyncio
    async def test_handle_get_account(self, ws_manager, connection_manager):
        """Test account request handling"""
        connection_manager.send_personal_message = AsyncMock()
        
        await ws_manager.handle_get_account("conn1", {})
        
        connection_manager.send_personal_message.assert_called_once()
        call_args = connection_manager.send_personal_message.call_args
        response = call_args[0][0]
        assert response["type"] == "account_response"

    @pytest.mark.asyncio
    async def test_broadcast_order_update(self, ws_manager, connection_manager):
        """Test order update broadcasting"""
        connection_manager.broadcast_to_all = AsyncMock()
        
        order_data = {
            "order_id": 123,
            "symbol": "EURUSD",
            "status": "filled"
        }
        
        await ws_manager.broadcast_order_update(order_data)
        
        connection_manager.broadcast_to_all.assert_called_once()
        call_args = connection_manager.broadcast_to_all.call_args
        message = call_args[0][0]
        assert message["type"] == "order_update"
        assert message["data"]["order_id"] == 123

    @pytest.mark.asyncio
    async def test_broadcast_position_update(self, ws_manager, connection_manager):
        """Test position update broadcasting"""
        connection_manager.broadcast_to_all = AsyncMock()
        
        position_data = {
            "position_id": 456,
            "symbol": "EURUSD",
            "volume": 0.1
        }
        
        await ws_manager.broadcast_position_update(position_data)
        
        connection_manager.broadcast_to_all.assert_called_once()
        call_args = connection_manager.broadcast_to_all.call_args
        message = call_args[0][0]
        assert message["type"] == "position_update"

    @pytest.mark.asyncio
    async def test_broadcast_account_update(self, ws_manager, connection_manager):
        """Test account update broadcasting"""
        connection_manager.broadcast_to_all = AsyncMock()
        
        account_data = {
            "account_id": "12345",
            "balance": 10000.0,
            "equity": 10500.0
        }
        
        await ws_manager.broadcast_account_update(account_data)
        
        connection_manager.broadcast_to_all.assert_called_once()
        call_args = connection_manager.broadcast_to_all.call_args
        message = call_args[0][0]
        assert message["type"] == "account_update"

    @pytest.mark.asyncio
    async def test_broadcast_risk_alert(self, ws_manager, connection_manager):
        """Test risk alert broadcasting"""
        connection_manager.broadcast_to_all = AsyncMock()
        
        risk_data = {
            "alert_type": "drawdown_limit",
            "message": "Maximum drawdown exceeded",
            "severity": "high"
        }
        
        await ws_manager.broadcast_risk_alert(risk_data)
        
        connection_manager.broadcast_to_all.assert_called_once()
        call_args = connection_manager.broadcast_to_all.call_args
        message = call_args[0][0]
        assert message["type"] == "risk_alert"


class TestWebSocketIntegration:
    """Integration tests for WebSocket functionality"""

    @pytest.mark.asyncio
    async def test_complete_subscription_flow(self):
        """Test complete subscription and broadcasting flow"""
        manager = ConnectionManager()
        ws_manager = MarketDataWebSocketManager(manager)
        
        # Mock WebSocket
        websocket = Mock(spec=WebSocket)
        websocket.accept = AsyncMock()
        websocket.send_text = AsyncMock()
        websocket.headers = {"user-agent": "test-client"}
        websocket.client = Mock()
        websocket.client.host = "127.0.0.1"
        
        # Connect
        connection_id = await manager.connect(websocket, "test_client")
        
        # Subscribe to symbol
        subscribe_message = {
            "symbol": "EURUSD",
            "subscription_type": "tick"
        }
        await ws_manager.handle_subscribe(connection_id, subscribe_message)
        
        # Verify subscription
        assert "EURUSD" in manager.symbol_subscriptions
        assert connection_id in manager.symbol_subscriptions["EURUSD"]
        
        # Broadcast tick data
        tick_data = TickDataMessage(
            symbol="EURUSD",
            bid=Decimal("1.08450"),
            ask=Decimal("1.08465"),
            timestamp=datetime.utcnow()
        )
        await ws_manager.broadcast_tick_data("EURUSD", tick_data)
        
        # Verify message was sent
        assert websocket.send_text.call_count >= 2  # Confirmation + tick data

    @pytest.mark.asyncio
    async def test_multiple_clients_subscription(self):
        """Test multiple clients subscribing to same symbol"""
        manager = ConnectionManager()
        ws_manager = MarketDataWebSocketManager(manager)
        
        # Create multiple mock WebSockets
        websockets = []
        connection_ids = []
        
        for i in range(3):
            websocket = Mock(spec=WebSocket)
            websocket.accept = AsyncMock()
            websocket.send_text = AsyncMock()
            websocket.headers = {"user-agent": f"test-client-{i}"}
            websocket.client = Mock()
            websocket.client.host = "127.0.0.1"
            
            connection_id = await manager.connect(websocket, f"client_{i}")
            
            # Subscribe to EURUSD
            await ws_manager.handle_subscribe(connection_id, {"symbol": "EURUSD"})
            
            websockets.append(websocket)
            connection_ids.append(connection_id)
        
        # Broadcast tick data
        tick_data = TickDataMessage(
            symbol="EURUSD",
            bid=Decimal("1.08450"),
            ask=Decimal("1.08465"),
            timestamp=datetime.utcnow()
        )
        await ws_manager.broadcast_tick_data("EURUSD", tick_data)
        
        # All clients should receive the message
        for websocket in websockets:
            assert websocket.send_text.call_count >= 2  # Confirmation + tick data

    @pytest.mark.asyncio
    async def test_connection_cleanup_on_disconnect(self):
        """Test proper cleanup when connection is lost"""
        manager = ConnectionManager()
        
        # Mock WebSocket
        websocket = Mock(spec=WebSocket)
        websocket.accept = AsyncMock()
        websocket.send_text = AsyncMock()
        websocket.headers = {"user-agent": "test-client"}
        websocket.client = Mock()
        websocket.client.host = "127.0.0.1"
        
        # Connect and subscribe
        connection_id = await manager.connect(websocket, "test_client")
        await manager.subscribe_to_symbol(connection_id, "EURUSD")
        await manager.subscribe_to_symbol(connection_id, "GBPUSD")
        
        # Verify subscriptions
        assert len(manager.symbol_subscriptions) == 2
        assert connection_id in manager.active_connections
        
        # Disconnect
        await manager.disconnect(connection_id)
        
        # Verify cleanup
        assert len(manager.symbol_subscriptions) == 0
        assert connection_id not in manager.active_connections
        assert connection_id not in manager.connection_metadata
        assert connection_id not in manager.connection_subscriptions
        assert connection_id not in manager.connection_stats

    @pytest.mark.asyncio
    async def test_error_handling_in_message_processing(self):
        """Test error handling during message processing"""
        manager = ConnectionManager()
        
        # Mock WebSocket
        websocket = Mock(spec=WebSocket)
        websocket.accept = AsyncMock()
        websocket.send_text = AsyncMock()
        websocket.headers = {"user-agent": "test-client"}
        websocket.client = Mock()
        websocket.client.host = "127.0.0.1"
        
        connection_id = await manager.connect(websocket, "test_client")
        
        # Register handler that raises exception
        async def error_handler(conn_id, message):
            raise Exception("Test error")
        
        manager.register_message_handler("error_test", error_handler)
        
        # Send message that will cause error
        message = {"type": "error_test", "data": "test"}
        await manager.handle_message(connection_id, message)
        
        # Should send error response and increment error count
        websocket.send_text.assert_called()
        stats = manager.connection_stats[connection_id]
        assert stats["errors"] == 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
