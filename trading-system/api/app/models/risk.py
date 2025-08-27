"""
Risk management models for the MT5 Trading System.
SQLAlchemy models for risk limits, events, and monitoring.
"""

from sqlalchemy import Column, String, Numeric, DateTime, Boolean, ForeignKey, Text
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import uuid

from app.core.database import Base


class RiskLimit(Base):
    """Risk limit configuration model."""
    __tablename__ = "risk_limits"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    account_id = Column(String(50), ForeignKey("accounts.account_id"), nullable=False)
    limit_type = Column(String(50), nullable=False)  # max_position_size, daily_loss, drawdown, etc.
    symbol = Column(String(20), nullable=True)  # NULL for account-level limits
    limit_value = Column(Numeric(15, 2), nullable=False)
    current_value = Column(Numeric(15, 2), default=0)
    threshold_warning = Column(Numeric(5, 2), default=80)  # Warning at 80% of limit
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class RiskEvent(Base):
    """Risk event logging model."""
    __tablename__ = "risk_events"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    account_id = Column(String(50), ForeignKey("accounts.account_id"), nullable=False)
    event_type = Column(String(50), nullable=False)  # limit_breach, warning, violation
    severity = Column(String(20), nullable=False)  # low, medium, high, critical
    limit_type = Column(String(50), nullable=False)
    symbol = Column(String(20), nullable=True)
    current_value = Column(Numeric(15, 2), nullable=False)
    limit_value = Column(Numeric(15, 2), nullable=False)
    message = Column(Text, nullable=False)
    metadata = Column(JSONB, nullable=True)
    resolved = Column(Boolean, default=False)
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class RiskProfile(Base):
    """Risk profile configuration for accounts."""
    __tablename__ = "risk_profiles"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    account_id = Column(String(50), ForeignKey("accounts.account_id"), nullable=False)
    profile_name = Column(String(50), nullable=False)
    max_position_size = Column(Numeric(10, 2), nullable=False)
    max_daily_loss = Column(Numeric(15, 2), nullable=False)
    max_drawdown_percent = Column(Numeric(5, 2), nullable=False)
    max_correlation = Column(Numeric(5, 2), default=70)  # Max correlation between positions
    max_leverage = Column(Numeric(8, 2), default=100)
    allowed_symbols = Column(JSONB, nullable=True)  # List of allowed symbols
    forbidden_symbols = Column(JSONB, nullable=True)  # List of forbidden symbols
    trading_hours = Column(JSONB, nullable=True)  # Allowed trading hours
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class DrawdownHistory(Base):
    """Historical drawdown tracking."""
    __tablename__ = "drawdown_history"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    account_id = Column(String(50), ForeignKey("accounts.account_id"), nullable=False)
    timestamp = Column(DateTime(timezone=True), nullable=False)
    equity = Column(Numeric(15, 2), nullable=False)
    peak_equity = Column(Numeric(15, 2), nullable=False)
    drawdown_amount = Column(Numeric(15, 2), nullable=False)
    drawdown_percent = Column(Numeric(5, 2), nullable=False)
    is_new_peak = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class PositionRisk(Base):
    """Position-level risk metrics."""
    __tablename__ = "position_risk"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    position_id = Column(String(50), nullable=False, index=True)
    account_id = Column(String(50), ForeignKey("accounts.account_id"), nullable=False)
    symbol = Column(String(20), nullable=False)
    risk_amount = Column(Numeric(15, 2), nullable=False)  # Amount at risk (to stop loss)
    risk_percent = Column(Numeric(5, 2), nullable=False)  # Percent of account at risk
    position_size_percent = Column(Numeric(5, 2), nullable=False)  # Position size as % of equity
    leverage_used = Column(Numeric(8, 2), nullable=False)
    correlation_score = Column(Numeric(5, 2), default=0)  # Correlation with other positions
    var_1d = Column(Numeric(15, 2), nullable=True)  # 1-day Value at Risk
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
