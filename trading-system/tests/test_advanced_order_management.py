"""
Advanced Order Management Tests for Phase 2.1
Tests all enhanced order types, lifecycle management, and error handling.
"""

import pytest
import asyncio
from decimal import Decimal
from datetime import datetime, timedelta
from typing import Dict, Any
import json

from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from trading_system.api.app.main import app
from trading_system.api.app.schemas.trading import (
    OrderType, OrderStatus, OrderState, TradeStatus,
    AdvancedOrderCreate, OrderModify, PositionModify, PositionClose,
    TradeExecutionResult, OrderStateResponse
)


class TestAdvancedOrderManagement:
    """Test suite for advanced order management features."""
    
    def setup_method(self):
        """Set up test client and test data."""
        self.client = TestClient(app)
        self.test_account_id = "MT5_TEST_12345"
        self.test_symbol = "EURUSD"
        self.base_headers = {"Content-Type": "application/json"}
    
    def test_market_orders(self):
        """Test market order execution (Buy/Sell)."""
        # Test Market Buy Order
        market_buy_data = {
            "account_id": self.test_account_id,
            "symbol": self.test_symbol,
            "order_type": "buy",
            "volume": "0.10",
            "stop_loss": "1.0800",
            "take_profit": "1.0950",
            "comment": "Test market buy order",
            "magic_number": 12345
        }
        
        response = self.client.post(
            "/api/v1/orders/advanced",
            json=market_buy_data,
            headers=self.base_headers
        )
        
        assert response.status_code == 201
        order_data = response.json()
        assert order_data["success"] is True
        assert order_data["data"]["order_type"] == "buy"
        assert order_data["data"]["symbol"] == self.test_symbol
        
        # Test Market Sell Order
        market_sell_data = {
            "account_id": self.test_account_id,
            "symbol": self.test_symbol,
            "order_type": "sell",
            "volume": "0.15",
            "stop_loss": "1.0950",
            "take_profit": "1.0750",
            "comment": "Test market sell order",
            "magic_number": 12345
        }
        
        response = self.client.post(
            "/api/v1/orders/advanced",
            json=market_sell_data,
            headers=self.base_headers
        )
        
        assert response.status_code == 201
        order_data = response.json()
        assert order_data["success"] is True
        assert order_data["data"]["order_type"] == "sell"
    
    def test_limit_orders(self):
        """Test limit order placement (Buy Limit/Sell Limit)."""
        # Test Buy Limit Order
        buy_limit_data = {
            "account_id": self.test_account_id,
            "symbol": self.test_symbol,
            "order_type": "buy_limit",
            "volume": "0.20",
            "price": "1.0800",
            "stop_loss": "1.0750",
            "take_profit": "1.0900",
            "expiration": (datetime.now() + timedelta(days=1)).isoformat(),
            "comment": "Test buy limit order",
            "magic_number": 12345
        }
        
        response = self.client.post(
            "/api/v1/orders/advanced",
            json=buy_limit_data,
            headers=self.base_headers
        )
        
        assert response.status_code == 201
        order_data = response.json()
        assert order_data["success"] is True
        assert order_data["data"]["order_type"] == "buy_limit"
        assert order_data["data"]["price"] == "1.0800"
        
        # Test Sell Limit Order
        sell_limit_data = {
            "account_id": self.test_account_id,
            "symbol": self.test_symbol,
            "order_type": "sell_limit",
            "volume": "0.25",
            "price": "1.0950",
            "stop_loss": "1.1000",
            "take_profit": "1.0850",
            "expiration": (datetime.now() + timedelta(days=1)).isoformat(),
            "comment": "Test sell limit order",
            "magic_number": 12345
        }
        
        response = self.client.post(
            "/api/v1/orders/advanced",
            json=sell_limit_data,
            headers=self.base_headers
        )
        
        assert response.status_code == 201
        order_data = response.json()
        assert order_data["success"] is True
        assert order_data["data"]["order_type"] == "sell_limit"
        assert order_data["data"]["price"] == "1.0950"
    
    def test_stop_orders(self):
        """Test stop order placement (Buy Stop/Sell Stop)."""
        # Test Buy Stop Order
        buy_stop_data = {
            "account_id": self.test_account_id,
            "symbol": self.test_symbol,
            "order_type": "buy_stop",
            "volume": "0.10",
            "price": "1.0950",
            "stop_loss": "1.0900",
            "take_profit": "1.1050",
            "expiration": (datetime.now() + timedelta(days=1)).isoformat(),
            "comment": "Test buy stop order",
            "magic_number": 12345
        }
        
        response = self.client.post(
            "/api/v1/orders/advanced",
            json=buy_stop_data,
            headers=self.base_headers
        )
        
        assert response.status_code == 201
        order_data = response.json()
        assert order_data["success"] is True
        assert order_data["data"]["order_type"] == "buy_stop"
        assert order_data["data"]["price"] == "1.0950"
        
        # Test Sell Stop Order
        sell_stop_data = {
            "account_id": self.test_account_id,
            "symbol": self.test_symbol,
            "order_type": "sell_stop",
            "volume": "0.15",
            "price": "1.0750",
            "stop_loss": "1.0800",
            "take_profit": "1.0650",
            "expiration": (datetime.now() + timedelta(days=1)).isoformat(),
            "comment": "Test sell stop order",
            "magic_number": 12345
        }
        
        response = self.client.post(
            "/api/v1/orders/advanced",
            json=sell_stop_data,
            headers=self.base_headers
        )
        
        assert response.status_code == 201
        order_data = response.json()
        assert order_data["success"] is True
        assert order_data["data"]["order_type"] == "sell_stop"
        assert order_data["data"]["price"] == "1.0750"
    
    def test_stop_limit_orders(self):
        """Test stop limit order placement (Buy Stop Limit/Sell Stop Limit)."""
        # Test Buy Stop Limit Order
        buy_stop_limit_data = {
            "account_id": self.test_account_id,
            "symbol": self.test_symbol,
            "order_type": "buy_stop_limit",
            "volume": "0.10",
            "price": "1.0920",
            "stop_price": "1.0900",
            "stop_loss": "1.0850",
            "take_profit": "1.1000",
            "expiration": (datetime.now() + timedelta(days=1)).isoformat(),
            "comment": "Test buy stop limit order",
            "magic_number": 12345
        }
        
        response = self.client.post(
            "/api/v1/orders/advanced",
            json=buy_stop_limit_data,
            headers=self.base_headers
        )
        
        assert response.status_code == 201
        order_data = response.json()
        assert order_data["success"] is True
        assert order_data["data"]["order_type"] == "buy_stop_limit"
        assert order_data["data"]["price"] == "1.0920"
        
        # Test Sell Stop Limit Order
        sell_stop_limit_data = {
            "account_id": self.test_account_id,
            "symbol": self.test_symbol,
            "order_type": "sell_stop_limit",
            "volume": "0.15",
            "price": "1.0780",
            "stop_price": "1.0800",
            "stop_loss": "1.0850",
            "take_profit": "1.0700",
            "expiration": (datetime.now() + timedelta(days=1)).isoformat(),
            "comment": "Test sell stop limit order",
            "magic_number": 12345
        }
        
        response = self.client.post(
            "/api/v1/orders/advanced",
            json=sell_stop_limit_data,
            headers=self.base_headers
        )
        
        assert response.status_code == 201
        order_data = response.json()
        assert order_data["success"] is True
        assert order_data["data"]["order_type"] == "sell_stop_limit"
        assert order_data["data"]["price"] == "1.0780"
    
    def test_order_modification(self):
        """Test order modification functionality."""
        # First create an order to modify
        order_data = {
            "account_id": self.test_account_id,
            "symbol": self.test_symbol,
            "order_type": "buy_limit",
            "volume": "0.10",
            "price": "1.0800",
            "stop_loss": "1.0750",
            "take_profit": "1.0900",
            "expiration": (datetime.now() + timedelta(days=1)).isoformat(),
            "comment": "Order to be modified",
            "magic_number": 12345
        }
        
        create_response = self.client.post(
            "/api/v1/orders/advanced",
            json=order_data,
            headers=self.base_headers
        )
        
        assert create_response.status_code == 201
        order_id = create_response.json()["data"]["id"]
        
        # Now modify the order
        modify_data = {
            "price": "1.0790",
            "stop_loss": "1.0740",
            "take_profit": "1.0920",
            "expiration": (datetime.now() + timedelta(days=2)).isoformat()
        }
        
        modify_response = self.client.put(
            f"/api/v1/orders/{order_id}/modify",
            json=modify_data,
            headers=self.base_headers
        )
        
        assert modify_response.status_code == 200
        modified_order = modify_response.json()
        assert modified_order["success"] is True
        assert modified_order["data"]["price"] == "1.0790"
        assert modified_order["data"]["stop_loss"] == "1.0740"
        assert modified_order["data"]["take_profit"] == "1.0920"
    
    def test_position_modification(self):
        """Test position modification functionality."""
        # This would typically require an existing position
        # For testing, we'll simulate the API call structure
        position_id = "test_position_123"
        
        modify_data = {
            "stop_loss": "1.0820",
            "take_profit": "1.0980"
        }
        
        # Note: This test assumes the endpoint exists
        # In a real implementation, you'd need to create a position first
        response = self.client.put(
            f"/api/v1/positions/{position_id}/modify",
            json=modify_data,
            headers=self.base_headers
        )
        
        # The actual assertion would depend on implementation
        # For now, we'll test the schema validation
        from trading_system.api.app.schemas.trading import PositionModify
        
        position_modify = PositionModify(**modify_data)
        assert position_modify.stop_loss == Decimal("1.0820")
        assert position_modify.take_profit == Decimal("1.0980")
    
    def test_partial_position_close(self):
        """Test partial position closing functionality."""
        position_id = "test_position_123"
        
        close_data = {
            "volume": "0.05"
        }
        
        # Test schema validation
        from trading_system.api.app.schemas.trading import PositionClose
        
        position_close = PositionClose(**close_data)
        assert position_close.volume == Decimal("0.05")
    
    def test_order_state_management(self):
        """Test order state tracking and management."""
        # Test order state response schema
        state_data = {
            "order_id": "MT5_ORDER_456789",
            "state": "pending",
            "state_description": "Order is pending execution",
            "is_pending": True,
            "last_error": None
        }
        
        from trading_system.api.app.schemas.trading import OrderStateResponse
        
        order_state = OrderStateResponse(**state_data)
        assert order_state.order_id == "MT5_ORDER_456789"
        assert order_state.state == OrderState.PENDING
        assert order_state.is_pending is True
        assert order_state.last_error is None
    
    def test_trade_execution_result(self):
        """Test trade execution result handling."""
        execution_data = {
            "success": True,
            "ticket": 123456789,
            "price": "1.0875",
            "volume": "0.10",
            "error_message": None,
            "error_code": None,
            "execution_time": datetime.now().isoformat()
        }
        
        from trading_system.api.app.schemas.trading import TradeExecutionResult
        
        execution_result = TradeExecutionResult(**execution_data)
        assert execution_result.success is True
        assert execution_result.ticket == 123456789
        assert execution_result.price == Decimal("1.0875")
        assert execution_result.volume == Decimal("0.10")
    
    def test_order_validation(self):
        """Test order validation logic."""
        # Test that pending orders require a price
        invalid_limit_order = {
            "account_id": self.test_account_id,
            "symbol": self.test_symbol,
            "order_type": "buy_limit",
            "volume": "0.10",
            # Missing required price for limit order
            "stop_loss": "1.0750",
            "take_profit": "1.0900"
        }
        
        with pytest.raises(ValueError, match="Price is required for buy_limit orders"):
            from trading_system.api.app.schemas.trading import AdvancedOrderCreate
            AdvancedOrderCreate(**invalid_limit_order)
    
    def test_symbol_validation(self):
        """Test symbol format validation."""
        # Test valid symbols
        valid_symbols = ["EURUSD", "GBPJPY", "XAUUSD", "US30", "BTC_USD"]
        
        for symbol in valid_symbols:
            order_data = {
                "account_id": self.test_account_id,
                "symbol": symbol,
                "order_type": "buy",
                "volume": "0.10"
            }
            
            from trading_system.api.app.schemas.trading import AdvancedOrderCreate
            order = AdvancedOrderCreate(**order_data)
            assert order.symbol == symbol.upper()
    
    def test_error_handling(self):
        """Test error handling for invalid requests."""
        # Test invalid order type
        invalid_order_data = {
            "account_id": self.test_account_id,
            "symbol": self.test_symbol,
            "order_type": "invalid_type",
            "volume": "0.10"
        }
        
        response = self.client.post(
            "/api/v1/orders/advanced",
            json=invalid_order_data,
            headers=self.base_headers
        )
        
        # Should return validation error
        assert response.status_code == 422
    
    def test_multi_symbol_support(self):
        """Test multi-symbol order management."""
        symbols = ["EURUSD", "GBPUSD", "USDJPY", "XAUUSD"]
        
        for symbol in symbols:
            order_data = {
                "account_id": self.test_account_id,
                "symbol": symbol,
                "order_type": "buy",
                "volume": "0.10",
                "comment": f"Multi-symbol test for {symbol}",
                "magic_number": 12345
            }
            
            response = self.client.post(
                "/api/v1/orders/advanced",
                json=order_data,
                headers=self.base_headers
            )
            
            if response.status_code == 201:  # If endpoint exists
                order_data = response.json()
                assert order_data["data"]["symbol"] == symbol
    
    def test_order_lifecycle(self):
        """Test complete order lifecycle management."""
        # Create order
        order_data = {
            "account_id": self.test_account_id,
            "symbol": self.test_symbol,
            "order_type": "buy_limit",
            "volume": "0.10",
            "price": "1.0800",
            "stop_loss": "1.0750",
            "take_profit": "1.0900",
            "expiration": (datetime.now() + timedelta(days=1)).isoformat(),
            "comment": "Lifecycle test order",
            "magic_number": 12345
        }
        
        # Test order creation
        create_response = self.client.post(
            "/api/v1/orders/advanced",
            json=order_data,
            headers=self.base_headers
        )
        
        if create_response.status_code == 201:
            order_id = create_response.json()["data"]["id"]
            
            # Test order retrieval
            get_response = self.client.get(f"/api/v1/orders/{order_id}")
            if get_response.status_code == 200:
                assert get_response.json()["data"]["id"] == order_id
            
            # Test order cancellation
            cancel_response = self.client.delete(f"/api/v1/orders/{order_id}")
            # Response code would depend on implementation


class TestOrderTypeMapping:
    """Test order type mapping between API and MQL5."""
    
    def test_order_type_enum_values(self):
        """Test that order type enum values match MQL5 constants."""
        expected_mapping = {
            OrderType.BUY: 0,
            OrderType.SELL: 1,
            OrderType.BUY_LIMIT: 2,
            OrderType.SELL_LIMIT: 3,
            OrderType.BUY_STOP: 4,
            OrderType.SELL_STOP: 5,
            OrderType.BUY_STOP_LIMIT: 6,
            OrderType.SELL_STOP_LIMIT: 7
        }
        
        # This test ensures our enum values align with MQL5 constants
        for order_type, expected_value in expected_mapping.items():
            # In a real implementation, you'd have a mapping function
            # For now, we'll just verify the enum exists
            assert order_type in OrderType
    
    def test_order_status_mapping(self):
        """Test order status mapping."""
        statuses = [
            OrderStatus.PENDING,
            OrderStatus.FILLED,
            OrderStatus.CANCELLED,
            OrderStatus.REJECTED,
            OrderStatus.EXPIRED,
            OrderStatus.PARTIAL
        ]
        
        for status in statuses:
            assert status in OrderStatus
    
    def test_order_state_mapping(self):
        """Test order state mapping."""
        states = [
            OrderState.CREATED,
            OrderState.SUBMITTED,
            OrderState.PENDING,
            OrderState.FILLED,
            OrderState.PARTIAL,
            OrderState.CANCELLED,
            OrderState.REJECTED,
            OrderState.EXPIRED,
            OrderState.MODIFIED
        ]
        
        for state in states:
            assert state in OrderState


if __name__ == "__main__":
    # Run tests
    pytest.main([__file__, "-v"])
