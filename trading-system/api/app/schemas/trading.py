"""
Trading-related Pydantic schemas for the MT5 Trading System.
Contains schemas for trades, orders, positions, and related operations.
"""

from pydantic import BaseModel, Field, validator
from typing import Optional, List
from datetime import datetime
from decimal import Decimal
from enum import Enum
import uuid

from .common import BaseResponse, ListResponse, FilterParams


class OrderType(str, Enum):
    """Order type enumeration - Enhanced for Phase 2.1."""
    BUY = "buy"                          # Market Buy (0)
    SELL = "sell"                        # Market Sell (1)
    BUY_LIMIT = "buy_limit"              # Buy Limit (2)
    SELL_LIMIT = "sell_limit"            # Sell Limit (3)
    BUY_STOP = "buy_stop"                # Buy Stop (4)
    SELL_STOP = "sell_stop"              # Sell Stop (5)
    BUY_STOP_LIMIT = "buy_stop_limit"    # Buy Stop Limit (6)
    SELL_STOP_LIMIT = "sell_stop_limit"  # Sell Stop Limit (7)


class TradeStatus(str, Enum):
    """Trade status enumeration."""
    OPEN = "open"
    CLOSED = "closed"
    CANCELLED = "cancelled"


class OrderStatus(str, Enum):
    """Order status enumeration - Enhanced for Phase 2.1."""
    PENDING = "pending"      # Order is pending
    FILLED = "filled"        # Order is filled
    CANCELLED = "cancelled"  # Order is cancelled
    REJECTED = "rejected"    # Order is rejected
    EXPIRED = "expired"      # Order is expired
    PARTIAL = "partial"      # Order is partially filled


class OrderState(str, Enum):
    """Order state enumeration for advanced order lifecycle management."""
    CREATED = "created"      # Order created but not yet sent
    SUBMITTED = "submitted"  # Order submitted to broker
    PENDING = "pending"      # Order is pending execution
    FILLED = "filled"        # Order completely filled
    PARTIAL = "partial"      # Order partially filled
    CANCELLED = "cancelled"  # Order cancelled
    REJECTED = "rejected"    # Order rejected by broker
    EXPIRED = "expired"      # Order expired
    MODIFIED = "modified"    # Order has been modified


class PositionType(str, Enum):
    """Position type enumeration."""
    BUY = "buy"
    SELL = "sell"


# Trade Schemas
class TradeBase(BaseModel):
    """Base trade schema with common fields."""
    symbol: str = Field(..., min_length=1, max_length=20, description="Trading symbol (e.g., EURUSD)")
    order_type: OrderType = Field(..., description="Type of order")
    volume: Decimal = Field(..., gt=0, description="Trade volume in lots")
    stop_loss: Optional[Decimal] = Field(default=None, gt=0, description="Stop loss price")
    take_profit: Optional[Decimal] = Field(default=None, gt=0, description="Take profit price")

    @validator('symbol')
    def validate_symbol(cls, v):
        """Validate symbol format."""
        if not v.replace('_', '').replace('.', '').isalnum():
            raise ValueError('Symbol must contain only alphanumeric characters, dots, and underscores')
        return v.upper()

    @validator('take_profit')
    def validate_take_profit(cls, v, values):
        """Validate take profit relative to stop loss."""
        if v is not None and 'stop_loss' in values and values['stop_loss'] is not None:
            # Additional validation logic can be added here based on order type
            pass
        return v

    class Config:
        use_enum_values = True


class TradeCreate(TradeBase):
    """Schema for creating a new trade."""
    account_id: str = Field(..., min_length=1, max_length=50, description="Trading account ID")
    open_price: Decimal = Field(..., gt=0, description="Opening price")
    
    class Config:
        schema_extra = {
            "example": {
                "account_id": "MT5_DEMO_12345",
                "symbol": "EURUSD",
                "order_type": "buy",
                "volume": "0.10",
                "open_price": "1.0850",
                "stop_loss": "1.0800",
                "take_profit": "1.0900"
            }
        }


class TradeUpdate(BaseModel):
    """Schema for updating an existing trade."""
    stop_loss: Optional[Decimal] = Field(default=None, gt=0, description="New stop loss price")
    take_profit: Optional[Decimal] = Field(default=None, gt=0, description="New take profit price")
    
    class Config:
        schema_extra = {
            "example": {
                "stop_loss": "1.0790",
                "take_profit": "1.0920"
            }
        }


class TradeClose(BaseModel):
    """Schema for closing a trade."""
    close_price: Decimal = Field(..., gt=0, description="Closing price")
    volume: Optional[Decimal] = Field(default=None, gt=0, description="Volume to close (partial close)")
    
    class Config:
        schema_extra = {
            "example": {
                "close_price": "1.0875",
                "volume": "0.05"
            }
        }


class TradeResponse(TradeBase):
    """Schema for trade response."""
    id: uuid.UUID = Field(..., description="Trade UUID")
    trade_id: str = Field(..., description="External trade ID from broker")
    account_id: str = Field(..., description="Trading account ID")
    open_price: Decimal = Field(..., description="Opening price")
    close_price: Optional[Decimal] = Field(default=None, description="Closing price")
    commission: Optional[Decimal] = Field(default=None, description="Commission paid")
    swap: Optional[Decimal] = Field(default=None, description="Swap/rollover charges")
    profit: Optional[Decimal] = Field(default=None, description="Realized profit/loss")
    status: TradeStatus = Field(..., description="Current trade status")
    opened_at: datetime = Field(..., description="When the trade was opened")
    closed_at: Optional[datetime] = Field(default=None, description="When the trade was closed")
    trade_metadata: Optional[dict] = Field(default=None, description="Additional trade metadata")
    created_at: datetime = Field(..., description="When the record was created")
    updated_at: Optional[datetime] = Field(default=None, description="When the record was last updated")

    class Config:
        from_attributes = True
        schema_extra = {
            "example": {
                "id": "123e4567-e89b-12d3-a456-426614174000",
                "trade_id": "MT5_TRADE_789123",
                "account_id": "MT5_DEMO_12345",
                "symbol": "EURUSD",
                "order_type": "buy",
                "volume": "0.10",
                "open_price": "1.0850",
                "close_price": "1.0875",
                "stop_loss": "1.0800",
                "take_profit": "1.0900",
                "commission": "0.50",
                "swap": "0.00",
                "profit": "25.00",
                "status": "closed",
                "opened_at": "2025-08-27T10:30:00Z",
                "closed_at": "2025-08-27T14:15:00Z",
                "trade_metadata": {"strategy": "scalping"},
                "created_at": "2025-08-27T10:30:00Z",
                "updated_at": "2025-08-27T14:15:00Z"
            }
        }


# Order Schemas
class OrderBase(BaseModel):
    """Base order schema with common fields."""
    symbol: str = Field(..., min_length=1, max_length=20, description="Trading symbol")
    order_type: OrderType = Field(..., description="Type of order")
    volume: Decimal = Field(..., gt=0, description="Order volume in lots")
    price: Decimal = Field(..., gt=0, description="Order price")
    stop_loss: Optional[Decimal] = Field(default=None, gt=0, description="Stop loss price")
    take_profit: Optional[Decimal] = Field(default=None, gt=0, description="Take profit price")
    expiration: Optional[datetime] = Field(default=None, description="Order expiration time")

    @validator('symbol')
    def validate_symbol(cls, v):
        """Validate symbol format."""
        return v.upper()

    class Config:
        use_enum_values = True


class OrderCreate(OrderBase):
    """Schema for creating a new order."""
    account_id: str = Field(..., min_length=1, max_length=50, description="Trading account ID")
    
    class Config:
        schema_extra = {
            "example": {
                "account_id": "MT5_DEMO_12345",
                "symbol": "GBPUSD",
                "order_type": "buy_limit",
                "volume": "0.20",
                "price": "1.2500",
                "stop_loss": "1.2450",
                "take_profit": "1.2600",
                "expiration": "2025-08-28T23:59:59Z"
            }
        }


class OrderUpdate(BaseModel):
    """Schema for updating an existing order."""
    price: Optional[Decimal] = Field(default=None, gt=0, description="New order price")
    volume: Optional[Decimal] = Field(default=None, gt=0, description="New order volume")
    stop_loss: Optional[Decimal] = Field(default=None, gt=0, description="New stop loss price")
    take_profit: Optional[Decimal] = Field(default=None, gt=0, description="New take profit price")
    expiration: Optional[datetime] = Field(default=None, description="New expiration time")
    
    class Config:
        schema_extra = {
            "example": {
                "price": "1.2480",
                "volume": "0.15",
                "expiration": "2025-08-29T23:59:59Z"
            }
        }


# Advanced Order Management Schemas - Phase 2.1
class AdvancedOrderCreate(BaseModel):
    """Schema for creating advanced orders with enhanced features."""
    account_id: str = Field(..., min_length=1, max_length=50, description="Trading account ID")
    symbol: str = Field(..., min_length=1, max_length=20, description="Trading symbol")
    order_type: OrderType = Field(..., description="Type of order")
    volume: Decimal = Field(..., gt=0, description="Order volume in lots")
    price: Optional[Decimal] = Field(default=None, gt=0, description="Order price (required for pending orders)")
    stop_price: Optional[Decimal] = Field(default=None, gt=0, description="Stop price for stop-limit orders")
    stop_loss: Optional[Decimal] = Field(default=None, gt=0, description="Stop loss price")
    take_profit: Optional[Decimal] = Field(default=None, gt=0, description="Take profit price")
    expiration: Optional[datetime] = Field(default=None, description="Order expiration time")
    comment: Optional[str] = Field(default=None, max_length=100, description="Order comment")
    magic_number: Optional[int] = Field(default=None, description="Magic number for EA identification")
    
    @validator('symbol')
    def validate_symbol(cls, v):
        """Validate symbol format."""
        return v.upper()
    
    @validator('price')
    def validate_price_for_pending_orders(cls, v, values):
        """Validate that pending orders have a price."""
        if 'order_type' in values:
            order_type = values['order_type']
            if order_type in [OrderType.BUY_LIMIT, OrderType.SELL_LIMIT, 
                             OrderType.BUY_STOP, OrderType.SELL_STOP,
                             OrderType.BUY_STOP_LIMIT, OrderType.SELL_STOP_LIMIT]:
                if v is None:
                    raise ValueError(f'Price is required for {order_type} orders')
        return v
    
    class Config:
        use_enum_values = True
        schema_extra = {
            "example": {
                "account_id": "MT5_DEMO_12345",
                "symbol": "EURUSD",
                "order_type": "buy_stop_limit",
                "volume": "0.10",
                "price": "1.0900",
                "stop_price": "1.0880",
                "stop_loss": "1.0850",
                "take_profit": "1.0950",
                "expiration": "2025-08-30T23:59:59Z",
                "comment": "Stop limit breakout strategy",
                "magic_number": 12345
            }
        }


class OrderModify(BaseModel):
    """Schema for modifying existing orders."""
    price: Optional[Decimal] = Field(default=None, gt=0, description="New order price")
    stop_loss: Optional[Decimal] = Field(default=None, description="New stop loss price (0 to remove)")
    take_profit: Optional[Decimal] = Field(default=None, description="New take profit price (0 to remove)")
    expiration: Optional[datetime] = Field(default=None, description="New expiration time")
    
    class Config:
        schema_extra = {
            "example": {
                "price": "1.0885",
                "stop_loss": "1.0840",
                "take_profit": "1.0960",
                "expiration": "2025-08-31T23:59:59Z"
            }
        }


class PositionModify(BaseModel):
    """Schema for modifying existing positions."""
    stop_loss: Optional[Decimal] = Field(default=None, description="New stop loss price (0 to remove)")
    take_profit: Optional[Decimal] = Field(default=None, description="New take profit price (0 to remove)")
    
    class Config:
        schema_extra = {
            "example": {
                "stop_loss": "1.0820",
                "take_profit": "1.0980"
            }
        }


class PositionClose(BaseModel):
    """Schema for closing positions."""
    volume: Optional[Decimal] = Field(default=None, gt=0, description="Volume to close (partial close)")
    
    class Config:
        schema_extra = {
            "example": {
                "volume": "0.05"
            }
        }


class OrderStateResponse(BaseModel):
    """Schema for order state information."""
    order_id: str = Field(..., description="Order ID")
    state: OrderState = Field(..., description="Current order state")
    state_description: str = Field(..., description="Human-readable state description")
    is_pending: bool = Field(..., description="Whether the order is still pending")
    last_error: Optional[str] = Field(default=None, description="Last error message if any")
    
    class Config:
        use_enum_values = True
        schema_extra = {
            "example": {
                "order_id": "MT5_ORDER_456789",
                "state": "pending",
                "state_description": "Order is pending execution",
                "is_pending": True,
                "last_error": None
            }
        }


class TradeExecutionResult(BaseModel):
    """Schema for trade execution results."""
    success: bool = Field(..., description="Whether the execution was successful")
    ticket: Optional[int] = Field(default=None, description="Broker ticket number")
    price: Optional[Decimal] = Field(default=None, description="Execution price")
    volume: Optional[Decimal] = Field(default=None, description="Executed volume")
    error_message: Optional[str] = Field(default=None, description="Error message if failed")
    error_code: Optional[int] = Field(default=None, description="Broker error code")
    execution_time: Optional[datetime] = Field(default=None, description="Execution timestamp")
    
    class Config:
        schema_extra = {
            "example": {
                "success": True,
                "ticket": 123456789,
                "price": "1.0875",
                "volume": "0.10",
                "error_message": None,
                "error_code": None,
                "execution_time": "2025-08-27T14:30:15Z"
            }
        }


class OrderResponse(OrderBase):
    """Schema for order response."""
    id: uuid.UUID = Field(..., description="Order UUID")
    order_id: str = Field(..., description="External order ID from broker")
    account_id: str = Field(..., description="Trading account ID")
    status: OrderStatus = Field(..., description="Current order status")
    created_at: datetime = Field(..., description="When the order was created")
    updated_at: Optional[datetime] = Field(default=None, description="When the order was last updated")

    class Config:
        from_attributes = True
        schema_extra = {
            "example": {
                "id": "123e4567-e89b-12d3-a456-426614174001",
                "order_id": "MT5_ORDER_456789",
                "account_id": "MT5_DEMO_12345",
                "symbol": "GBPUSD",
                "order_type": "buy_limit",
                "volume": "0.20",
                "price": "1.2500",
                "stop_loss": "1.2450",
                "take_profit": "1.2600",
                "expiration": "2025-08-28T23:59:59Z",
                "status": "pending",
                "created_at": "2025-08-27T15:30:00Z",
                "updated_at": "2025-08-27T15:30:00Z"
            }
        }


# Position Schemas
class PositionResponse(BaseModel):
    """Schema for position response."""
    id: uuid.UUID = Field(..., description="Position UUID")
    position_id: str = Field(..., description="External position ID from broker")
    account_id: str = Field(..., description="Trading account ID")
    symbol: str = Field(..., description="Trading symbol")
    position_type: PositionType = Field(..., description="Position type (buy/sell)")
    volume: Decimal = Field(..., description="Position volume in lots")
    open_price: Decimal = Field(..., description="Average opening price")
    current_price: Optional[Decimal] = Field(default=None, description="Current market price")
    stop_loss: Optional[Decimal] = Field(default=None, description="Stop loss price")
    take_profit: Optional[Decimal] = Field(default=None, description="Take profit price")
    commission: Decimal = Field(default=0, description="Total commission paid")
    swap: Decimal = Field(default=0, description="Total swap/rollover charges")
    profit: Decimal = Field(default=0, description="Current unrealized profit/loss")
    opened_at: datetime = Field(..., description="When the position was opened")
    created_at: datetime = Field(..., description="When the record was created")
    updated_at: Optional[datetime] = Field(default=None, description="When the record was last updated")

    class Config:
        from_attributes = True
        use_enum_values = True
        schema_extra = {
            "example": {
                "id": "123e4567-e89b-12d3-a456-426614174002",
                "position_id": "MT5_POS_987654",
                "account_id": "MT5_DEMO_12345",
                "symbol": "EURUSD",
                "position_type": "buy",
                "volume": "0.50",
                "open_price": "1.0850",
                "current_price": "1.0865",
                "stop_loss": "1.0800",
                "take_profit": "1.0950",
                "commission": "2.50",
                "swap": "0.75",
                "profit": "75.00",
                "opened_at": "2025-08-27T09:15:00Z",
                "created_at": "2025-08-27T09:15:00Z",
                "updated_at": "2025-08-27T21:43:00Z"
            }
        }


# Filter and Query Schemas
class TradeFilterParams(FilterParams):
    """Filter parameters for trade queries."""
    account_id: Optional[str] = Field(default=None, description="Filter by account ID")
    symbol: Optional[str] = Field(default=None, description="Filter by symbol")
    status: Optional[TradeStatus] = Field(default=None, description="Filter by trade status")
    order_type: Optional[OrderType] = Field(default=None, description="Filter by order type")
    min_volume: Optional[Decimal] = Field(default=None, gt=0, description="Minimum volume filter")
    max_volume: Optional[Decimal] = Field(default=None, gt=0, description="Maximum volume filter")

    class Config:
        use_enum_values = True
        schema_extra = {
            "example": {
                "account_id": "MT5_DEMO_12345",
                "symbol": "EURUSD",
                "status": "closed",
                "start_date": "2025-08-01T00:00:00Z",
                "end_date": "2025-08-31T23:59:59Z"
            }
        }


class OrderFilterParams(FilterParams):
    """Filter parameters for order queries."""
    account_id: Optional[str] = Field(default=None, description="Filter by account ID")
    symbol: Optional[str] = Field(default=None, description="Filter by symbol")
    status: Optional[OrderStatus] = Field(default=None, description="Filter by order status")
    order_type: Optional[OrderType] = Field(default=None, description="Filter by order type")

    class Config:
        use_enum_values = True


class PositionFilterParams(BaseModel):
    """Filter parameters for position queries."""
    account_id: Optional[str] = Field(default=None, description="Filter by account ID")
    symbol: Optional[str] = Field(default=None, description="Filter by symbol")
    position_type: Optional[PositionType] = Field(default=None, description="Filter by position type")

    class Config:
        use_enum_values = True


# Response Schemas
class TradeListResponse(ListResponse):
    """Response schema for trade list endpoints."""
    data: List[TradeResponse] = Field(description="List of trades")


class OrderListResponse(ListResponse):
    """Response schema for order list endpoints."""
    data: List[OrderResponse] = Field(description="List of orders")


class PositionListResponse(ListResponse):
    """Response schema for position list endpoints."""
    data: List[PositionResponse] = Field(description="List of positions")


# Trading Status Schema
class TradingStatusResponse(BaseResponse):
    """Response schema for trading status."""
    trading_enabled: bool = Field(description="Whether trading is enabled")
    market_status: str = Field(description="Current market status")
    mt5_connection: str = Field(description="MT5 connection status")
    active_trades: int = Field(ge=0, description="Number of active trades")
    active_orders: int = Field(ge=0, description="Number of pending orders")
    active_positions: int = Field(ge=0, description="Number of open positions")

    class Config:
        schema_extra = {
            "example": {
                "success": True,
                "message": "Trading status retrieved successfully",
                "timestamp": 1756302000.123,
                "trading_enabled": True,
                "market_status": "open",
                "mt5_connection": "connected",
                "active_trades": 5,
                "active_orders": 2,
                "active_positions": 3
            }
        }
