"""
Market Data Schemas
Pydantic models for market data API requests and responses
"""
from decimal import Decimal
from datetime import datetime, date, time
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, validator
from enum import Enum

from app.schemas.common import BaseResponse, ListResponse


class MarketSession(str, Enum):
    """Market trading sessions"""
    SYDNEY = "sydney"
    TOKYO = "tokyo"
    LONDON = "london"
    NEW_YORK = "new_york"
    PRE_MARKET = "pre_market"
    POST_MARKET = "post_market"


class TimeFrame(str, Enum):
    """Chart timeframes for OHLCV data"""
    M1 = "M1"      # 1 minute
    M5 = "M5"      # 5 minutes
    M15 = "M15"    # 15 minutes
    M30 = "M30"    # 30 minutes
    H1 = "H1"      # 1 hour
    H4 = "H4"      # 4 hours
    D1 = "D1"      # 1 day
    W1 = "W1"      # 1 week
    MN1 = "MN1"    # 1 month


class SubscriptionType(str, Enum):
    """Market data subscription types"""
    TICK = "tick"
    OHLCV = "ohlcv"
    BOTH = "both"


# Symbol Information Schemas
class SymbolInfoBase(BaseModel):
    """Base symbol information schema"""
    symbol: str = Field(..., max_length=20, description="Trading symbol")
    description: Optional[str] = Field(None, max_length=200, description="Symbol description")
    base_currency: Optional[str] = Field(None, max_length=10, description="Base currency")
    quote_currency: Optional[str] = Field(None, max_length=10, description="Quote currency")
    category: Optional[str] = Field(None, max_length=50, description="Symbol category")
    
    # Trading specifications
    digits: int = Field(5, ge=0, le=8, description="Price decimal places")
    point: Decimal = Field(..., gt=0, description="Point value")
    spread: Optional[int] = Field(None, ge=0, description="Current spread in points")
    
    # Volume specifications
    volume_min: Decimal = Field(Decimal('0.01'), gt=0, description="Minimum volume")
    volume_max: Decimal = Field(Decimal('100.0'), gt=0, description="Maximum volume")
    volume_step: Decimal = Field(Decimal('0.01'), gt=0, description="Volume step")
    volume_limit: Optional[Decimal] = Field(None, gt=0, description="Volume limit")
    
    # Contract specifications
    contract_size: Decimal = Field(Decimal('100000'), gt=0, description="Contract size")
    tick_value: Optional[Decimal] = Field(None, description="Tick value")
    tick_size: Optional[Decimal] = Field(None, description="Tick size")
    
    # Margin requirements
    margin_initial: Optional[Decimal] = Field(None, ge=0, description="Initial margin")
    margin_maintenance: Optional[Decimal] = Field(None, ge=0, description="Maintenance margin")
    margin_hedged: Optional[Decimal] = Field(None, ge=0, description="Hedged margin")
    
    # Trading hours
    trade_mode: Optional[int] = Field(None, ge=0, le=4, description="Trading mode")
    trade_execution: Optional[int] = Field(None, description="Execution type")
    trade_stops_level: Optional[int] = Field(None, ge=0, description="Minimum stops distance")
    trade_freeze_level: Optional[int] = Field(None, ge=0, description="Freeze distance")
    
    # Swap rates
    swap_long: Optional[Decimal] = Field(None, description="Long swap rate")
    swap_short: Optional[Decimal] = Field(None, description="Short swap rate")
    swap_rollover3days: Optional[int] = Field(None, ge=0, le=6, description="Triple swap day")
    
    is_active: bool = True

    @validator('symbol')
    def validate_symbol(cls, v):
        if not v or len(v.strip()) == 0:
            raise ValueError('Symbol cannot be empty')
        return v.upper().strip()


class SymbolInfoCreate(SymbolInfoBase):
    """Create symbol information schema"""
    pass


class SymbolInfoUpdate(BaseModel):
    """Update symbol information schema"""
    description: Optional[str] = Field(None, max_length=200)
    spread: Optional[int] = Field(None, ge=0)
    volume_min: Optional[Decimal] = Field(None, gt=0)
    volume_max: Optional[Decimal] = Field(None, gt=0)
    volume_step: Optional[Decimal] = Field(None, gt=0)
    margin_initial: Optional[Decimal] = Field(None, ge=0)
    margin_maintenance: Optional[Decimal] = Field(None, ge=0)
    swap_long: Optional[Decimal] = None
    swap_short: Optional[Decimal] = None
    is_active: Optional[bool] = None


class SymbolInfoResponse(SymbolInfoBase):
    """Symbol information response schema"""
    id: int
    last_updated: datetime
    created_at: datetime

    class Config:
        from_attributes = True


# Market Session Schemas
class MarketSessionInfoBase(BaseModel):
    """Base market session schema"""
    session: MarketSession = Field(..., description="Market session")
    open_time: time = Field(..., description="Session open time (UTC)")
    close_time: time = Field(..., description="Session close time (UTC)")
    days_of_week: str = Field(..., description="Days of week (comma-separated)")
    is_main_session: bool = Field(False, description="Is main trading session")
    liquidity_level: Optional[str] = Field(None, description="Liquidity level")
    typical_spread: Optional[int] = Field(None, ge=0, description="Typical spread")
    timezone: str = Field("UTC", description="Timezone")
    is_active: bool = True

    @validator('days_of_week')
    def validate_days_of_week(cls, v):
        try:
            days = [int(d.strip()) for d in v.split(',')]
            if not all(0 <= d <= 6 for d in days):
                raise ValueError('Days must be between 0-6')
            return ','.join(str(d) for d in sorted(set(days)))
        except ValueError:
            raise ValueError('Invalid days of week format')


class MarketSessionInfoCreate(MarketSessionInfoBase):
    """Create market session schema"""
    symbol: str = Field(..., max_length=20, description="Symbol")


class MarketSessionInfoResponse(MarketSessionInfoBase):
    """Market session response schema"""
    id: int
    symbol_id: int
    created_at: datetime

    class Config:
        from_attributes = True


# Tick Data Schemas
class TickDataBase(BaseModel):
    """Base tick data schema"""
    bid: Decimal = Field(..., gt=0, description="Bid price")
    ask: Decimal = Field(..., gt=0, description="Ask price")
    last: Optional[Decimal] = Field(None, gt=0, description="Last trade price")
    volume: Optional[Decimal] = Field(None, ge=0, description="Tick volume")
    real_volume: Optional[Decimal] = Field(None, ge=0, description="Real volume")
    timestamp: datetime = Field(..., description="Tick timestamp")
    server_time: Optional[datetime] = Field(None, description="Server timestamp")
    flags: Optional[int] = Field(None, description="Tick flags")
    spread: Optional[int] = Field(None, ge=0, description="Spread in points")

    @validator('ask')
    def validate_ask_greater_than_bid(cls, v, values):
        if 'bid' in values and v <= values['bid']:
            raise ValueError('Ask price must be greater than bid price')
        return v


class TickDataCreate(TickDataBase):
    """Create tick data schema"""
    symbol: str = Field(..., max_length=20, description="Symbol")


class TickDataResponse(TickDataBase):
    """Tick data response schema"""
    id: int
    symbol_id: int
    created_at: datetime

    class Config:
        from_attributes = True


# OHLCV Data Schemas
class OHLCVDataBase(BaseModel):
    """Base OHLCV data schema"""
    timeframe: TimeFrame = Field(..., description="Chart timeframe")
    open_price: Decimal = Field(..., gt=0, description="Open price")
    high_price: Decimal = Field(..., gt=0, description="High price")
    low_price: Decimal = Field(..., gt=0, description="Low price")
    close_price: Decimal = Field(..., gt=0, description="Close price")
    tick_volume: Decimal = Field(Decimal('0'), ge=0, description="Tick volume")
    real_volume: Optional[Decimal] = Field(None, ge=0, description="Real volume")
    timestamp: datetime = Field(..., description="Bar open time")
    close_time: datetime = Field(..., description="Bar close time")
    spread: Optional[int] = Field(None, ge=0, description="Average spread")
    ticks_count: Optional[int] = Field(None, ge=0, description="Number of ticks")
    is_complete: bool = Field(True, description="Is bar complete")
    data_source: Optional[str] = Field(None, max_length=50, description="Data source")

    @validator('high_price')
    def validate_high_price(cls, v, values):
        if 'open_price' in values and v < values['open_price']:
            raise ValueError('High price cannot be less than open price')
        if 'low_price' in values and v < values['low_price']:
            raise ValueError('High price cannot be less than low price')
        if 'close_price' in values and v < values['close_price']:
            raise ValueError('High price cannot be less than close price')
        return v

    @validator('low_price')
    def validate_low_price(cls, v, values):
        if 'open_price' in values and v > values['open_price']:
            raise ValueError('Low price cannot be greater than open price')
        if 'close_price' in values and v > values['close_price']:
            raise ValueError('Low price cannot be greater than close price')
        return v

    @validator('close_time')
    def validate_close_time(cls, v, values):
        if 'timestamp' in values and v <= values['timestamp']:
            raise ValueError('Close time must be after open time')
        return v


class OHLCVDataCreate(OHLCVDataBase):
    """Create OHLCV data schema"""
    symbol: str = Field(..., max_length=20, description="Symbol")


class OHLCVDataResponse(OHLCVDataBase):
    """OHLCV data response schema"""
    id: int
    symbol_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# Market Data Subscription Schemas
class MarketDataSubscriptionBase(BaseModel):
    """Base market data subscription schema"""
    subscription_type: SubscriptionType = Field(..., description="Subscription type")
    timeframes: Optional[str] = Field(None, description="Timeframes for OHLCV")
    client_id: Optional[str] = Field(None, max_length=100, description="Client ID")
    session_id: Optional[str] = Field(None, max_length=100, description="Session ID")
    expires_at: Optional[datetime] = Field(None, description="Expiration time")

    @validator('timeframes')
    def validate_timeframes(cls, v, values):
        if v and values.get('subscription_type') in [SubscriptionType.OHLCV, SubscriptionType.BOTH]:
            try:
                timeframes = [tf.strip() for tf in v.split(',')]
                valid_timeframes = [tf.value for tf in TimeFrame]
                for tf in timeframes:
                    if tf not in valid_timeframes:
                        raise ValueError(f'Invalid timeframe: {tf}')
                return ','.join(timeframes)
            except Exception:
                raise ValueError('Invalid timeframes format')
        return v


class MarketDataSubscriptionCreate(MarketDataSubscriptionBase):
    """Create market data subscription schema"""
    symbol: str = Field(..., max_length=20, description="Symbol")


class MarketDataSubscriptionUpdate(BaseModel):
    """Update market data subscription schema"""
    subscription_type: Optional[SubscriptionType] = None
    timeframes: Optional[str] = None
    is_active: Optional[bool] = None
    expires_at: Optional[datetime] = None


class MarketDataSubscriptionResponse(MarketDataSubscriptionBase):
    """Market data subscription response schema"""
    id: int
    symbol_id: int
    is_active: bool
    last_data_time: Optional[datetime] = None
    error_count: int
    last_error: Optional[str] = None
    messages_sent: int
    bytes_sent: int
    avg_latency_ms: Optional[int] = None
    subscribed_at: datetime
    last_activity: datetime

    class Config:
        from_attributes = True


# Price Alert Schemas
class PriceAlertBase(BaseModel):
    """Base price alert schema"""
    alert_type: str = Field(..., max_length=20, description="Alert type")
    target_price: Optional[Decimal] = Field(None, gt=0, description="Target price")
    condition: str = Field(..., max_length=50, description="Alert condition")
    title: str = Field(..., max_length=200, description="Alert title")
    message: Optional[str] = Field(None, description="Alert message")
    priority: str = Field("medium", description="Alert priority")
    notify_email: bool = Field(False, description="Email notification")
    notify_sms: bool = Field(False, description="SMS notification")
    notify_webhook: bool = Field(False, description="Webhook notification")
    webhook_url: Optional[str] = Field(None, max_length=500, description="Webhook URL")
    user_id: Optional[str] = Field(None, max_length=100, description="User ID")
    account_id: Optional[str] = Field(None, max_length=50, description="Account ID")
    expires_at: Optional[datetime] = Field(None, description="Expiration time")

    @validator('condition')
    def validate_condition(cls, v):
        valid_conditions = ['>', '<', '>=', '<=', '==', '!=']
        if v not in valid_conditions:
            raise ValueError(f'Invalid condition. Must be one of: {valid_conditions}')
        return v

    @validator('priority')
    def validate_priority(cls, v):
        valid_priorities = ['low', 'medium', 'high', 'critical']
        if v not in valid_priorities:
            raise ValueError(f'Invalid priority. Must be one of: {valid_priorities}')
        return v


class PriceAlertCreate(PriceAlertBase):
    """Create price alert schema"""
    symbol: str = Field(..., max_length=20, description="Symbol")


class PriceAlertUpdate(BaseModel):
    """Update price alert schema"""
    target_price: Optional[Decimal] = Field(None, gt=0)
    condition: Optional[str] = Field(None, max_length=50)
    title: Optional[str] = Field(None, max_length=200)
    message: Optional[str] = None
    priority: Optional[str] = None
    notify_email: Optional[bool] = None
    notify_sms: Optional[bool] = None
    notify_webhook: Optional[bool] = None
    webhook_url: Optional[str] = Field(None, max_length=500)
    is_active: Optional[bool] = None
    expires_at: Optional[datetime] = None


class PriceAlertResponse(PriceAlertBase):
    """Price alert response schema"""
    id: int
    symbol_id: int
    is_active: bool
    is_triggered: bool
    trigger_count: int
    last_triggered: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True


# Market Data Query Schemas
class TickDataQuery(BaseModel):
    """Tick data query parameters"""
    symbol: str = Field(..., max_length=20, description="Symbol")
    start_time: Optional[datetime] = Field(None, description="Start time")
    end_time: Optional[datetime] = Field(None, description="End time")
    limit: int = Field(1000, ge=1, le=10000, description="Maximum records")
    offset: int = Field(0, ge=0, description="Offset for pagination")

    @validator('end_time')
    def validate_end_time(cls, v, values):
        if v and 'start_time' in values and values['start_time'] and v <= values['start_time']:
            raise ValueError('End time must be after start time')
        return v


class OHLCVDataQuery(BaseModel):
    """OHLCV data query parameters"""
    symbol: str = Field(..., max_length=20, description="Symbol")
    timeframe: TimeFrame = Field(..., description="Chart timeframe")
    start_time: Optional[datetime] = Field(None, description="Start time")
    end_time: Optional[datetime] = Field(None, description="End time")
    limit: int = Field(1000, ge=1, le=10000, description="Maximum records")
    offset: int = Field(0, ge=0, description="Offset for pagination")
    complete_only: bool = Field(True, description="Only complete bars")

    @validator('end_time')
    def validate_end_time(cls, v, values):
        if v and 'start_time' in values and values['start_time'] and v <= values['start_time']:
            raise ValueError('End time must be after start time')
        return v


# Market Data Statistics Schemas
class MarketDataStatsResponse(BaseModel):
    """Market data statistics response"""
    symbol_id: int
    date: date
    total_ticks: int
    valid_ticks: int
    invalid_ticks: int
    duplicate_ticks: int
    min_bid: Optional[Decimal] = None
    max_bid: Optional[Decimal] = None
    min_ask: Optional[Decimal] = None
    max_ask: Optional[Decimal] = None
    avg_spread: Optional[Decimal] = None
    total_volume: Decimal
    avg_volume_per_tick: Optional[Decimal] = None
    data_gaps_count: int
    max_gap_seconds: Optional[int] = None
    data_quality_score: Optional[Decimal] = None
    session_start: Optional[datetime] = None
    session_end: Optional[datetime] = None
    active_hours: Optional[Decimal] = None

    class Config:
        from_attributes = True


# WebSocket Message Schemas
class TickDataMessage(BaseModel):
    """WebSocket tick data message"""
    type: str = "tick"
    symbol: str
    bid: Decimal
    ask: Decimal
    last: Optional[Decimal] = None
    volume: Optional[Decimal] = None
    timestamp: datetime
    spread: Optional[int] = None


class OHLCVDataMessage(BaseModel):
    """WebSocket OHLCV data message"""
    type: str = "ohlcv"
    symbol: str
    timeframe: TimeFrame
    open_price: Decimal
    high_price: Decimal
    low_price: Decimal
    close_price: Decimal
    tick_volume: Decimal
    timestamp: datetime
    is_complete: bool


class MarketStatusMessage(BaseModel):
    """WebSocket market status message"""
    type: str = "market_status"
    symbol: str
    is_open: bool
    session: Optional[MarketSession] = None
    next_open: Optional[datetime] = None
    next_close: Optional[datetime] = None


# API Response Wrappers
class SymbolInfoListResponse(ListResponse[SymbolInfoResponse]):
    """Symbol info list response"""
    pass


class TickDataListResponse(ListResponse[TickDataResponse]):
    """Tick data list response"""
    pass


class OHLCVDataListResponse(ListResponse[OHLCVDataResponse]):
    """OHLCV data list response"""
    pass


class MarketDataSubscriptionListResponse(ListResponse[MarketDataSubscriptionResponse]):
    """Market data subscription list response"""
    pass


class PriceAlertListResponse(ListResponse[PriceAlertResponse]):
    """Price alert list response"""
    pass


class MarketDataStatsListResponse(ListResponse[MarketDataStatsResponse]):
    """Market data stats list response"""
    pass


# Real-time Market Data Schemas
class RealTimeQuote(BaseModel):
    """Real-time quote data"""
    symbol: str
    bid: Decimal
    ask: Decimal
    spread: int
    timestamp: datetime
    change: Optional[Decimal] = None
    change_percent: Optional[Decimal] = None


class MarketOverview(BaseModel):
    """Market overview data"""
    total_symbols: int
    active_symbols: int
    total_subscriptions: int
    active_subscriptions: int
    tick_rate_per_second: int
    data_quality_avg: Decimal
    last_updated: datetime


class MarketDataHealth(BaseModel):
    """Market data system health"""
    status: str  # healthy, degraded, down
    tick_data_lag_ms: int
    ohlcv_data_lag_ms: int
    subscription_errors: int
    data_quality_issues: int
    last_health_check: datetime
