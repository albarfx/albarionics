"""
Account-related Pydantic schemas for the MT5 Trading System.
Contains schemas for trading accounts, balance information, and account management.
"""

from pydantic import BaseModel, Field, validator
from typing import Optional, List
from datetime import datetime
from decimal import Decimal
from enum import Enum
import uuid

from .common import BaseResponse, ListResponse, FilterParams


class AccountType(str, Enum):
    """Account type enumeration."""
    DEMO = "demo"
    LIVE = "live"


class AccountStatus(str, Enum):
    """Account status enumeration."""
    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"
    CLOSED = "closed"


# Account Schemas
class AccountBase(BaseModel):
    """Base account schema with common fields."""
    broker: str = Field(..., min_length=1, max_length=50, description="Broker name")
    account_type: AccountType = Field(..., description="Account type (demo/live)")
    currency: str = Field(default="USD", min_length=3, max_length=3, description="Account currency")

    @validator('currency')
    def validate_currency(cls, v):
        """Validate currency format."""
        return v.upper()

    @validator('broker')
    def validate_broker(cls, v):
        """Validate broker name."""
        return v.strip()

    class Config:
        use_enum_values = True


class AccountCreate(AccountBase):
    """Schema for creating a new account."""
    account_id: str = Field(..., min_length=1, max_length=50, description="External account ID from broker")
    balance: Decimal = Field(default=0, ge=0, description="Initial account balance")
    
    class Config:
        schema_extra = {
            "example": {
                "account_id": "MT5_DEMO_12345",
                "broker": "MetaQuotes",
                "account_type": "demo",
                "currency": "USD",
                "balance": "10000.00"
            }
        }


class AccountUpdate(BaseModel):
    """Schema for updating an existing account."""
    broker: Optional[str] = Field(default=None, min_length=1, max_length=50, description="Broker name")
    account_type: Optional[AccountType] = Field(default=None, description="Account type")
    currency: Optional[str] = Field(default=None, min_length=3, max_length=3, description="Account currency")
    is_active: Optional[bool] = Field(default=None, description="Account active status")

    @validator('currency')
    def validate_currency(cls, v):
        """Validate currency format."""
        return v.upper() if v else v

    class Config:
        use_enum_values = True
        schema_extra = {
            "example": {
                "broker": "MetaQuotes Updated",
                "is_active": True
            }
        }


class AccountResponse(AccountBase):
    """Schema for account response."""
    id: uuid.UUID = Field(..., description="Account UUID")
    account_id: str = Field(..., description="External account ID from broker")
    balance: Decimal = Field(..., description="Current account balance")
    equity: Decimal = Field(..., description="Current account equity")
    margin: Decimal = Field(..., description="Used margin")
    free_margin: Decimal = Field(..., description="Free margin available")
    margin_level: Decimal = Field(..., description="Margin level percentage")
    is_active: bool = Field(..., description="Whether account is active")
    created_at: datetime = Field(..., description="When the account was created")
    updated_at: Optional[datetime] = Field(default=None, description="When the account was last updated")

    class Config:
        schema_extra = {
            "example": {
                "id": "123e4567-e89b-12d3-a456-426614174003",
                "account_id": "MT5_DEMO_12345",
                "broker": "MetaQuotes",
                "account_type": "demo",
                "currency": "USD",
                "balance": "9875.50",
                "equity": "9950.25",
                "margin": "325.00",
                "free_margin": "9625.25",
                "margin_level": "3061.54",
                "is_active": True,
                "created_at": "2025-08-27T08:00:00Z",
                "updated_at": "2025-08-27T21:43:00Z"
            }
        }


# Balance Schemas
class AccountBalanceUpdate(BaseModel):
    """Schema for updating account balance."""
    balance: Decimal = Field(..., ge=0, description="New account balance")
    equity: Decimal = Field(..., ge=0, description="New account equity")
    margin: Decimal = Field(default=0, ge=0, description="Used margin")
    free_margin: Decimal = Field(..., ge=0, description="Free margin available")
    margin_level: Decimal = Field(default=0, ge=0, description="Margin level percentage")

    class Config:
        schema_extra = {
            "example": {
                "balance": "9875.50",
                "equity": "9950.25",
                "margin": "325.00",
                "free_margin": "9625.25",
                "margin_level": "3061.54"
            }
        }


class AccountBalanceResponse(BaseResponse):
    """Schema for account balance response."""
    account_id: str = Field(..., description="Account ID")
    balance: Decimal = Field(..., description="Current account balance")
    equity: Decimal = Field(..., description="Current account equity")
    margin: Decimal = Field(..., description="Used margin")
    free_margin: Decimal = Field(..., description="Free margin available")
    margin_level: Decimal = Field(..., description="Margin level percentage")
    currency: str = Field(..., description="Account currency")
    last_updated: datetime = Field(..., description="When balance was last updated")

    class Config:
        schema_extra = {
            "example": {
                "success": True,
                "message": "Account balance retrieved successfully",
                "timestamp": 1756302000.123,
                "account_id": "MT5_DEMO_12345",
                "balance": "9875.50",
                "equity": "9950.25",
                "margin": "325.00",
                "free_margin": "9625.25",
                "margin_level": "3061.54",
                "currency": "USD",
                "last_updated": "2025-08-27T21:43:00Z"
            }
        }


# Account Statistics Schema
class AccountStatistics(BaseModel):
    """Account trading statistics."""
    total_trades: int = Field(ge=0, description="Total number of trades")
    winning_trades: int = Field(ge=0, description="Number of winning trades")
    losing_trades: int = Field(ge=0, description="Number of losing trades")
    total_profit: Decimal = Field(description="Total realized profit/loss")
    total_commission: Decimal = Field(ge=0, description="Total commission paid")
    total_swap: Decimal = Field(description="Total swap charges")
    win_rate: float = Field(ge=0, le=100, description="Win rate percentage")
    profit_factor: Optional[float] = Field(default=None, ge=0, description="Profit factor ratio")
    max_drawdown: Decimal = Field(ge=0, description="Maximum drawdown amount")
    max_drawdown_percent: float = Field(ge=0, le=100, description="Maximum drawdown percentage")

    class Config:
        schema_extra = {
            "example": {
                "total_trades": 150,
                "winning_trades": 95,
                "losing_trades": 55,
                "total_profit": "1250.75",
                "total_commission": "75.00",
                "total_swap": "-12.50",
                "win_rate": 63.33,
                "profit_factor": 1.85,
                "max_drawdown": "450.00",
                "max_drawdown_percent": 4.5
            }
        }


class AccountStatisticsResponse(BaseResponse):
    """Response schema for account statistics."""
    account_id: str = Field(..., description="Account ID")
    statistics: AccountStatistics = Field(..., description="Account trading statistics")
    period_start: datetime = Field(..., description="Statistics period start date")
    period_end: datetime = Field(..., description="Statistics period end date")

    class Config:
        schema_extra = {
            "example": {
                "success": True,
                "message": "Account statistics retrieved successfully",
                "timestamp": 1756302000.123,
                "account_id": "MT5_DEMO_12345",
                "statistics": {
                    "total_trades": 150,
                    "winning_trades": 95,
                    "losing_trades": 55,
                    "total_profit": "1250.75",
                    "total_commission": "75.00",
                    "total_swap": "-12.50",
                    "win_rate": 63.33,
                    "profit_factor": 1.85,
                    "max_drawdown": "450.00",
                    "max_drawdown_percent": 4.5
                },
                "period_start": "2025-08-01T00:00:00Z",
                "period_end": "2025-08-27T23:59:59Z"
            }
        }


# Account Connection Status Schema
class ConnectionStatus(str, Enum):
    """Connection status enumeration."""
    CONNECTED = "connected"
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    ERROR = "error"


class AccountConnectionStatus(BaseModel):
    """Account connection status information."""
    status: ConnectionStatus = Field(..., description="Current connection status")
    last_ping: Optional[datetime] = Field(default=None, description="Last successful ping time")
    ping_latency_ms: Optional[float] = Field(default=None, ge=0, description="Ping latency in milliseconds")
    error_message: Optional[str] = Field(default=None, description="Error message if connection failed")
    server_info: Optional[str] = Field(default=None, description="MT5 server information")

    class Config:
        use_enum_values = True
        schema_extra = {
            "example": {
                "status": "connected",
                "last_ping": "2025-08-27T21:43:00Z",
                "ping_latency_ms": 25.5,
                "error_message": None,
                "server_info": "MetaQuotes-Demo"
            }
        }


class AccountStatusResponse(BaseResponse):
    """Response schema for account status."""
    account_id: str = Field(..., description="Account ID")
    is_active: bool = Field(..., description="Whether account is active")
    trading_enabled: bool = Field(..., description="Whether trading is enabled for this account")
    connection: AccountConnectionStatus = Field(..., description="Connection status information")
    last_activity: Optional[datetime] = Field(default=None, description="Last trading activity")

    class Config:
        schema_extra = {
            "example": {
                "success": True,
                "message": "Account status retrieved successfully",
                "timestamp": 1756302000.123,
                "account_id": "MT5_DEMO_12345",
                "is_active": True,
                "trading_enabled": True,
                "connection": {
                    "status": "connected",
                    "last_ping": "2025-08-27T21:43:00Z",
                    "ping_latency_ms": 25.5,
                    "error_message": None,
                    "server_info": "MetaQuotes-Demo"
                },
                "last_activity": "2025-08-27T20:15:00Z"
            }
        }


# Filter and Query Schemas
class AccountFilterParams(FilterParams):
    """Filter parameters for account queries."""
    broker: Optional[str] = Field(default=None, description="Filter by broker")
    account_type: Optional[AccountType] = Field(default=None, description="Filter by account type")
    currency: Optional[str] = Field(default=None, description="Filter by currency")
    is_active: Optional[bool] = Field(default=None, description="Filter by active status")
    min_balance: Optional[Decimal] = Field(default=None, ge=0, description="Minimum balance filter")
    max_balance: Optional[Decimal] = Field(default=None, ge=0, description="Maximum balance filter")

    class Config:
        use_enum_values = True
        schema_extra = {
            "example": {
                "broker": "MetaQuotes",
                "account_type": "demo",
                "currency": "USD",
                "is_active": True,
                "min_balance": "1000.00"
            }
        }


# Response Schemas
class AccountListResponse(ListResponse):
    """Response schema for account list endpoints."""
    data: List[AccountResponse] = Field(description="List of accounts")


# Account Summary Schema
class AccountSummary(BaseModel):
    """Summary information for an account."""
    account_id: str = Field(..., description="Account ID")
    broker: str = Field(..., description="Broker name")
    account_type: AccountType = Field(..., description="Account type")
    currency: str = Field(..., description="Account currency")
    balance: Decimal = Field(..., description="Current balance")
    equity: Decimal = Field(..., description="Current equity")
    active_trades: int = Field(ge=0, description="Number of active trades")
    active_orders: int = Field(ge=0, description="Number of pending orders")
    daily_pnl: Decimal = Field(description="Today's profit/loss")
    is_active: bool = Field(..., description="Account active status")

    class Config:
        use_enum_values = True
        schema_extra = {
            "example": {
                "account_id": "MT5_DEMO_12345",
                "broker": "MetaQuotes",
                "account_type": "demo",
                "currency": "USD",
                "balance": "9875.50",
                "equity": "9950.25",
                "active_trades": 3,
                "active_orders": 2,
                "daily_pnl": "125.75",
                "is_active": True
            }
        }


class AccountSummaryResponse(BaseResponse):
    """Response schema for account summary."""
    accounts: List[AccountSummary] = Field(description="List of account summaries")
    total_accounts: int = Field(ge=0, description="Total number of accounts")
    active_accounts: int = Field(ge=0, description="Number of active accounts")
    total_equity: Decimal = Field(description="Total equity across all accounts")
    total_daily_pnl: Decimal = Field(description="Total daily P&L across all accounts")

    class Config:
        schema_extra = {
            "example": {
                "success": True,
                "message": "Account summary retrieved successfully",
                "timestamp": 1756302000.123,
                "accounts": [
                    {
                        "account_id": "MT5_DEMO_12345",
                        "broker": "MetaQuotes",
                        "account_type": "demo",
                        "currency": "USD",
                        "balance": "9875.50",
                        "equity": "9950.25",
                        "active_trades": 3,
                        "active_orders": 2,
                        "daily_pnl": "125.75",
                        "is_active": True
                    }
                ],
                "total_accounts": 1,
                "active_accounts": 1,
                "total_equity": "9950.25",
                "total_daily_pnl": "125.75"
            }
        }
