"""
Market Data Models
Database models for market data, tick data, OHLCV bars, and symbol information
"""
from decimal import Decimal
from datetime import datetime, date, time
from typing import Optional, List
from sqlalchemy import Column, Integer, String, Numeric, DateTime, Date, Time, Boolean, ForeignKey, Text, Index, BigInteger
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum

from app.core.database import Base


class MarketSession(str, enum.Enum):
    """Market trading sessions"""
    SYDNEY = "sydney"
    TOKYO = "tokyo"
    LONDON = "london"
    NEW_YORK = "new_york"
    PRE_MARKET = "pre_market"
    POST_MARKET = "post_market"


class TimeFrame(str, enum.Enum):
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


class SymbolInfo(Base):
    """Symbol specifications and trading information"""
    __tablename__ = "symbol_info"

    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String(20), unique=True, nullable=False, index=True)
    
    # Basic information
    description = Column(String(200), nullable=True)
    base_currency = Column(String(10), nullable=True)
    quote_currency = Column(String(10), nullable=True)
    category = Column(String(50), nullable=True)  # forex, stocks, commodities, etc.
    
    # Trading specifications
    digits = Column(Integer, nullable=False, default=5)
    point = Column(Numeric(15, 8), nullable=False)
    spread = Column(Integer, nullable=True)  # Current spread in points
    
    # Volume specifications
    volume_min = Column(Numeric(15, 2), nullable=False, default=Decimal('0.01'))
    volume_max = Column(Numeric(15, 2), nullable=False, default=Decimal('100.0'))
    volume_step = Column(Numeric(15, 2), nullable=False, default=Decimal('0.01'))
    volume_limit = Column(Numeric(15, 2), nullable=True)
    
    # Contract specifications
    contract_size = Column(Numeric(15, 2), nullable=False, default=Decimal('100000'))
    tick_value = Column(Numeric(15, 8), nullable=True)
    tick_size = Column(Numeric(15, 8), nullable=True)
    
    # Margin requirements
    margin_initial = Column(Numeric(15, 2), nullable=True)
    margin_maintenance = Column(Numeric(15, 2), nullable=True)
    margin_hedged = Column(Numeric(15, 2), nullable=True)
    
    # Trading hours
    trade_mode = Column(Integer, nullable=True)  # 0=disabled, 1=longonly, 2=shortonly, 3=closeonly, 4=full
    trade_execution = Column(Integer, nullable=True)  # Execution type
    trade_stops_level = Column(Integer, nullable=True)  # Minimum distance for stops
    trade_freeze_level = Column(Integer, nullable=True)  # Freeze distance
    
    # Swap rates
    swap_long = Column(Numeric(15, 8), nullable=True)
    swap_short = Column(Numeric(15, 8), nullable=True)
    swap_rollover3days = Column(Integer, nullable=True)  # Day of week for triple swap
    
    # Status and metadata
    is_active = Column(Boolean, default=True)
    last_updated = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    tick_data = relationship("TickData", back_populates="symbol_info")
    ohlcv_data = relationship("OHLCVData", back_populates="symbol_info")
    market_sessions = relationship("MarketSessionInfo", back_populates="symbol_info")


class MarketSessionInfo(Base):
    """Market session information for symbols"""
    __tablename__ = "market_session_info"

    id = Column(Integer, primary_key=True, index=True)
    symbol_id = Column(Integer, ForeignKey("symbol_info.id"), nullable=False, index=True)
    session = Column(String(20), nullable=False)  # MarketSession enum
    
    # Session times (UTC)
    open_time = Column(Time, nullable=False)
    close_time = Column(Time, nullable=False)
    
    # Days of week (0=Sunday, 6=Saturday)
    days_of_week = Column(String(20), nullable=False)  # e.g., "1,2,3,4,5" for Mon-Fri
    
    # Session characteristics
    is_main_session = Column(Boolean, default=False)
    liquidity_level = Column(String(20), nullable=True)  # high, medium, low
    typical_spread = Column(Integer, nullable=True)  # Typical spread during session
    
    # Metadata
    timezone = Column(String(50), nullable=False, default="UTC")
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    symbol_info = relationship("SymbolInfo", back_populates="market_sessions")


class TickData(Base):
    """Real-time tick data storage"""
    __tablename__ = "tick_data"

    id = Column(BigInteger, primary_key=True, index=True)
    symbol_id = Column(Integer, ForeignKey("symbol_info.id"), nullable=False, index=True)
    
    # Price data
    bid = Column(Numeric(15, 8), nullable=False)
    ask = Column(Numeric(15, 8), nullable=False)
    last = Column(Numeric(15, 8), nullable=True)  # Last trade price
    
    # Volume data
    volume = Column(Numeric(15, 2), nullable=True)  # Tick volume
    real_volume = Column(Numeric(15, 2), nullable=True)  # Real volume if available
    
    # Timing
    timestamp = Column(DateTime(timezone=True), nullable=False, index=True)
    server_time = Column(DateTime(timezone=True), nullable=True)  # Broker server time
    
    # Flags and metadata
    flags = Column(Integer, nullable=True)  # Tick flags from MT5
    spread = Column(Integer, nullable=True)  # Spread in points
    
    # Performance optimization
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    symbol_info = relationship("SymbolInfo", back_populates="tick_data")
    
    # Indexes for performance
    __table_args__ = (
        Index('idx_tick_symbol_time', 'symbol_id', 'timestamp'),
        Index('idx_tick_timestamp', 'timestamp'),
    )


class OHLCVData(Base):
    """OHLCV bar data for different timeframes"""
    __tablename__ = "ohlcv_data"

    id = Column(BigInteger, primary_key=True, index=True)
    symbol_id = Column(Integer, ForeignKey("symbol_info.id"), nullable=False, index=True)
    timeframe = Column(String(10), nullable=False, index=True)  # TimeFrame enum
    
    # OHLCV data
    open_price = Column(Numeric(15, 8), nullable=False)
    high_price = Column(Numeric(15, 8), nullable=False)
    low_price = Column(Numeric(15, 8), nullable=False)
    close_price = Column(Numeric(15, 8), nullable=False)
    
    # Volume data
    tick_volume = Column(Numeric(15, 2), nullable=False, default=Decimal('0'))
    real_volume = Column(Numeric(15, 2), nullable=True)
    
    # Timing
    timestamp = Column(DateTime(timezone=True), nullable=False, index=True)  # Bar open time
    close_time = Column(DateTime(timezone=True), nullable=False)  # Bar close time
    
    # Additional metrics
    spread = Column(Integer, nullable=True)  # Average spread during bar
    ticks_count = Column(Integer, nullable=True)  # Number of ticks in bar
    
    # Data quality
    is_complete = Column(Boolean, default=True)  # Whether bar is complete
    data_source = Column(String(50), nullable=True)  # Source of data (MT5, external, etc.)
    
    # Metadata
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    symbol_info = relationship("SymbolInfo", back_populates="ohlcv_data")
    
    # Indexes for performance
    __table_args__ = (
        Index('idx_ohlcv_symbol_timeframe_time', 'symbol_id', 'timeframe', 'timestamp'),
        Index('idx_ohlcv_timestamp', 'timestamp'),
        # Unique constraint to prevent duplicate bars
        Index('idx_ohlcv_unique', 'symbol_id', 'timeframe', 'timestamp', unique=True),
    )


class MarketDataSubscription(Base):
    """Track market data subscriptions and streaming"""
    __tablename__ = "market_data_subscriptions"

    id = Column(Integer, primary_key=True, index=True)
    symbol_id = Column(Integer, ForeignKey("symbol_info.id"), nullable=False, index=True)
    
    # Subscription details
    subscription_type = Column(String(20), nullable=False)  # tick, ohlcv, both
    timeframes = Column(String(100), nullable=True)  # Comma-separated timeframes for OHLCV
    
    # Client information
    client_id = Column(String(100), nullable=True)  # WebSocket client ID
    session_id = Column(String(100), nullable=True)  # Session identifier
    
    # Subscription status
    is_active = Column(Boolean, default=True)
    last_data_time = Column(DateTime(timezone=True), nullable=True)
    error_count = Column(Integer, default=0)
    last_error = Column(Text, nullable=True)
    
    # Performance metrics
    messages_sent = Column(BigInteger, default=0)
    bytes_sent = Column(BigInteger, default=0)
    avg_latency_ms = Column(Integer, nullable=True)
    
    # Timing
    subscribed_at = Column(DateTime(timezone=True), server_default=func.now())
    last_activity = Column(DateTime(timezone=True), server_default=func.now())
    expires_at = Column(DateTime(timezone=True), nullable=True)
    
    # Relationships
    symbol_info = relationship("SymbolInfo")


class MarketDataStats(Base):
    """Market data statistics and quality metrics"""
    __tablename__ = "market_data_stats"

    id = Column(Integer, primary_key=True, index=True)
    symbol_id = Column(Integer, ForeignKey("symbol_info.id"), nullable=False, index=True)
    date = Column(Date, nullable=False, index=True)
    
    # Tick data statistics
    total_ticks = Column(BigInteger, default=0)
    valid_ticks = Column(BigInteger, default=0)
    invalid_ticks = Column(BigInteger, default=0)
    duplicate_ticks = Column(BigInteger, default=0)
    
    # Price statistics
    min_bid = Column(Numeric(15, 8), nullable=True)
    max_bid = Column(Numeric(15, 8), nullable=True)
    min_ask = Column(Numeric(15, 8), nullable=True)
    max_ask = Column(Numeric(15, 8), nullable=True)
    avg_spread = Column(Numeric(15, 8), nullable=True)
    
    # Volume statistics
    total_volume = Column(Numeric(15, 2), default=Decimal('0'))
    avg_volume_per_tick = Column(Numeric(15, 2), nullable=True)
    
    # Data quality metrics
    data_gaps_count = Column(Integer, default=0)
    max_gap_seconds = Column(Integer, nullable=True)
    data_quality_score = Column(Numeric(5, 2), nullable=True)  # 0-100 quality score
    
    # Session statistics
    session_start = Column(DateTime(timezone=True), nullable=True)
    session_end = Column(DateTime(timezone=True), nullable=True)
    active_hours = Column(Numeric(5, 2), nullable=True)
    
    # Metadata
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    symbol_info = relationship("SymbolInfo")
    
    # Unique constraint
    __table_args__ = (
        Index('idx_stats_symbol_date', 'symbol_id', 'date', unique=True),
    )


class PriceAlert(Base):
    """Price alerts and notifications"""
    __tablename__ = "price_alerts"

    id = Column(Integer, primary_key=True, index=True)
    symbol_id = Column(Integer, ForeignKey("symbol_info.id"), nullable=False, index=True)
    
    # Alert configuration
    alert_type = Column(String(20), nullable=False)  # price_above, price_below, spread_above, etc.
    target_price = Column(Numeric(15, 8), nullable=True)
    condition = Column(String(50), nullable=False)  # >, <, >=, <=, ==
    
    # Alert details
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=True)
    priority = Column(String(20), default="medium")  # low, medium, high, critical
    
    # Notification settings
    notify_email = Column(Boolean, default=False)
    notify_sms = Column(Boolean, default=False)
    notify_webhook = Column(Boolean, default=False)
    webhook_url = Column(String(500), nullable=True)
    
    # Status
    is_active = Column(Boolean, default=True)
    is_triggered = Column(Boolean, default=False)
    trigger_count = Column(Integer, default=0)
    last_triggered = Column(DateTime(timezone=True), nullable=True)
    
    # User information
    user_id = Column(String(100), nullable=True)  # User who created the alert
    account_id = Column(String(50), nullable=True)  # Associated trading account
    
    # Timing
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    expires_at = Column(DateTime(timezone=True), nullable=True)
    
    # Relationships
    symbol_info = relationship("SymbolInfo")


# Add relationships to existing models
def add_market_data_relationships():
    """Add market data relationships to existing models"""
    from app.models.trading import Account
    
    # Account can have market data subscriptions
    # This would be added if needed for account-specific market data tracking


# Utility functions for market data
class MarketDataUtils:
    """Utility functions for market data operations"""
    
    @staticmethod
    def get_timeframe_seconds(timeframe: TimeFrame) -> int:
        """Get timeframe duration in seconds"""
        timeframe_map = {
            TimeFrame.M1: 60,
            TimeFrame.M5: 300,
            TimeFrame.M15: 900,
            TimeFrame.M30: 1800,
            TimeFrame.H1: 3600,
            TimeFrame.H4: 14400,
            TimeFrame.D1: 86400,
            TimeFrame.W1: 604800,
            TimeFrame.MN1: 2592000  # Approximate month
        }
        return timeframe_map.get(timeframe, 60)
    
    @staticmethod
    def normalize_price(price: float, digits: int) -> Decimal:
        """Normalize price to correct decimal places"""
        return Decimal(str(price)).quantize(Decimal('0.' + '0' * digits))
    
    @staticmethod
    def calculate_spread_points(bid: Decimal, ask: Decimal, point: Decimal) -> int:
        """Calculate spread in points"""
        if point > 0:
            return int((ask - bid) / point)
        return 0
    
    @staticmethod
    def is_market_open(symbol_sessions: List[MarketSessionInfo], current_time: datetime) -> bool:
        """Check if market is currently open for symbol"""
        current_weekday = current_time.weekday()  # 0=Monday, 6=Sunday
        current_time_only = current_time.time()
        
        for session in symbol_sessions:
            if not session.is_active:
                continue
                
            # Parse days of week
            session_days = [int(d) for d in session.days_of_week.split(',')]
            
            # Convert Python weekday (0=Monday) to our format (0=Sunday)
            weekday = (current_weekday + 1) % 7
            
            if weekday in session_days:
                if session.open_time <= current_time_only <= session.close_time:
                    return True
                    
        return False
