"""
Market Session Management Models for Real-World Trading Operations.
Handles trading sessions, market hours, and timezone-aware trading controls.
"""

from sqlalchemy import Column, String, Time, Boolean, DateTime, Integer, Text, Enum as SQLEnum
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import uuid
from datetime import datetime, time
from enum import Enum
from typing import Optional

from app.core.database import Base


class MarketSessionType(str, Enum):
    """Market session types."""
    SYDNEY = "sydney"
    TOKYO = "tokyo"
    LONDON = "london"
    NEW_YORK = "new_york"
    EXTENDED = "extended"
    PRE_MARKET = "pre_market"
    POST_MARKET = "post_market"


class MarketStatus(str, Enum):
    """Market status types."""
    OPEN = "open"
    CLOSED = "closed"
    PRE_MARKET = "pre_market"
    POST_MARKET = "post_market"
    HOLIDAY = "holiday"
    MAINTENANCE = "maintenance"


class TradingSessionRule(Base):
    """Trading session rules for different markets and instruments."""
    __tablename__ = "trading_session_rules"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    market_name = Column(String(50), nullable=False, index=True)  # FOREX, NYSE, NASDAQ, etc.
    symbol_pattern = Column(String(50), nullable=True)  # Pattern to match symbols (e.g., "EUR*", "US*")
    session_type = Column(SQLEnum(MarketSessionType), nullable=False)
    timezone = Column(String(50), nullable=False)  # e.g., "America/New_York", "Europe/London"
    
    # Session times (in market timezone)
    session_start = Column(Time, nullable=False)
    session_end = Column(Time, nullable=False)
    
    # Trading controls
    allow_trading = Column(Boolean, default=True)
    allow_position_opening = Column(Boolean, default=True)
    allow_position_closing = Column(Boolean, default=True)
    
    # Days of week (0=Monday, 6=Sunday)
    monday = Column(Boolean, default=True)
    tuesday = Column(Boolean, default=True)
    wednesday = Column(Boolean, default=True)
    thursday = Column(Boolean, default=True)
    friday = Column(Boolean, default=True)
    saturday = Column(Boolean, default=False)
    sunday = Column(Boolean, default=False)
    
    # Additional settings
    priority = Column(Integer, default=0)  # Higher priority rules override lower ones
    description = Column(Text, nullable=True)
    metadata = Column(JSONB, nullable=True)
    
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    market_holidays = relationship("MarketHoliday", back_populates="session_rule")
    session_overrides = relationship("SessionOverride", back_populates="session_rule")


class MarketHoliday(Base):
    """Market holidays and special trading days."""
    __tablename__ = "market_holidays"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_rule_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    
    holiday_date = Column(DateTime(timezone=True), nullable=False, index=True)
    holiday_name = Column(String(100), nullable=False)
    market_status = Column(SQLEnum(MarketStatus), nullable=False, default=MarketStatus.CLOSED)
    
    # Special session times for partial trading days
    special_open_time = Column(Time, nullable=True)
    special_close_time = Column(Time, nullable=True)
    
    # Trading controls for holiday
    allow_trading = Column(Boolean, default=False)
    allow_position_opening = Column(Boolean, default=False)
    allow_position_closing = Column(Boolean, default=True)  # Usually allow closing on holidays
    
    description = Column(Text, nullable=True)
    is_recurring = Column(Boolean, default=False)  # For annual holidays
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    session_rule = relationship("TradingSessionRule", back_populates="market_holidays")


class SessionOverride(Base):
    """Temporary session overrides for maintenance, special events, etc."""
    __tablename__ = "session_overrides"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_rule_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    
    override_start = Column(DateTime(timezone=True), nullable=False, index=True)
    override_end = Column(DateTime(timezone=True), nullable=False, index=True)
    
    override_status = Column(SQLEnum(MarketStatus), nullable=False)
    reason = Column(String(200), nullable=False)  # "Maintenance", "Emergency", etc.
    
    # Override trading controls
    allow_trading = Column(Boolean, default=False)
    allow_position_opening = Column(Boolean, default=False)
    allow_position_closing = Column(Boolean, default=True)
    
    # Special session times during override
    special_open_time = Column(Time, nullable=True)
    special_close_time = Column(Time, nullable=True)
    
    description = Column(Text, nullable=True)
    created_by = Column(String(100), nullable=True)  # User who created the override
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    session_rule = relationship("TradingSessionRule", back_populates="session_overrides")


class MarketSessionStatus(Base):
    """Real-time market session status tracking."""
    __tablename__ = "market_session_status"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    market_name = Column(String(50), nullable=False, index=True)
    symbol = Column(String(20), nullable=True, index=True)  # Specific symbol or NULL for market-wide
    
    current_status = Column(SQLEnum(MarketStatus), nullable=False, index=True)
    session_type = Column(SQLEnum(MarketSessionType), nullable=True)
    
    # Current session times
    current_session_start = Column(DateTime(timezone=True), nullable=True)
    current_session_end = Column(DateTime(timezone=True), nullable=True)
    next_session_start = Column(DateTime(timezone=True), nullable=True)
    
    # Trading permissions
    can_open_positions = Column(Boolean, default=False)
    can_close_positions = Column(Boolean, default=True)
    can_modify_orders = Column(Boolean, default=True)
    
    # Market conditions
    is_volatile_session = Column(Boolean, default=False)
    liquidity_level = Column(String(20), default="normal")  # low, normal, high
    
    # Metadata
    status_reason = Column(String(200), nullable=True)
    last_status_change = Column(DateTime(timezone=True), nullable=False, index=True)
    metadata = Column(JSONB, nullable=True)
    
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class TradingRestriction(Base):
    """Dynamic trading restrictions based on market conditions."""
    __tablename__ = "trading_restrictions"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    restriction_name = Column(String(100), nullable=False, index=True)
    
    # Scope
    market_name = Column(String(50), nullable=True)
    symbol_pattern = Column(String(50), nullable=True)
    account_pattern = Column(String(50), nullable=True)
    
    # Restriction details
    restriction_type = Column(String(50), nullable=False)  # "position_limit", "volume_limit", "no_new_positions"
    restriction_value = Column(String(100), nullable=True)  # JSON string for complex restrictions
    
    # Time-based restrictions
    effective_start = Column(DateTime(timezone=True), nullable=False)
    effective_end = Column(DateTime(timezone=True), nullable=True)
    
    # Conditions
    trigger_conditions = Column(JSONB, nullable=True)  # Conditions that activate this restriction
    
    # Status
    is_active = Column(Boolean, default=True)
    auto_expire = Column(Boolean, default=False)
    
    reason = Column(Text, nullable=False)
    created_by = Column(String(100), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
