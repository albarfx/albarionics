"""
Market data models for the MT5 Trading System.
SQLAlchemy models for tick data, OHLC bars, and market information.
"""

from sqlalchemy import Column, String, Numeric, DateTime, Boolean, Integer, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func
import uuid

from app.core.database import Base


class TickData(Base):
    """Tick data model for real-time price feeds."""
    __tablename__ = "tick_data"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    symbol = Column(String(20), nullable=False, index=True)
    timestamp = Column(DateTime(timezone=True), nullable=False, index=True)
    bid = Column(Numeric(10, 5), nullable=False)
    ask = Column(Numeric(10, 5), nullable=False)
    volume = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Composite index for efficient queries
    __table_args__ = (
        Index('idx_tick_symbol_timestamp', 'symbol', 'timestamp'),
    )


class OHLCData(Base):
    """OHLC bar data model for historical price data."""
    __tablename__ = "ohlc_data"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    symbol = Column(String(20), nullable=False, index=True)
    timeframe = Column(String(10), nullable=False)  # 1M, 5M, 15M, 1H, 4H, 1D
    timestamp = Column(DateTime(timezone=True), nullable=False, index=True)
    open_price = Column(Numeric(10, 5), nullable=False)
    high_price = Column(Numeric(10, 5), nullable=False)
    low_price = Column(Numeric(10, 5), nullable=False)
    close_price = Column(Numeric(10, 5), nullable=False)
    volume = Column(Integer, default=0)
    tick_count = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Composite index for efficient queries
    __table_args__ = (
        Index('idx_ohlc_symbol_timeframe_timestamp', 'symbol', 'timeframe', 'timestamp'),
    )


class Symbol(Base):
    """Trading symbol information model."""
    __tablename__ = "symbols"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    symbol = Column(String(20), unique=True, nullable=False, index=True)
    description = Column(String(100), nullable=True)
    base_currency = Column(String(3), nullable=True)
    quote_currency = Column(String(3), nullable=True)
    contract_size = Column(Numeric(15, 2), default=1)
    tick_size = Column(Numeric(10, 5), nullable=False)
    tick_value = Column(Numeric(10, 5), nullable=False)
    min_volume = Column(Numeric(10, 2), default=0.01)
    max_volume = Column(Numeric(10, 2), default=100)
    volume_step = Column(Numeric(10, 2), default=0.01)
    spread = Column(Numeric(10, 5), default=0)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
