"""
Risk Management Models
Database models for risk management, limits, and monitoring
"""
from decimal import Decimal
from datetime import datetime, date
from typing import Optional
from sqlalchemy import Column, Integer, String, Numeric, DateTime, Date, Boolean, ForeignKey, Text, Enum as SQLEnum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum

from app.core.database import Base


class RiskLimitType(str, enum.Enum):
    """Risk limit types"""
    POSITION_SIZE = "position_size"
    DAILY_LOSS = "daily_loss"
    DRAWDOWN = "drawdown"
    EXPOSURE = "exposure"
    LEVERAGE = "leverage"
    VAR = "var"


class RiskStatus(str, enum.Enum):
    """Risk status levels"""
    SAFE = "safe"
    WARNING = "warning"
    CRITICAL = "critical"
    BREACH = "breach"


class PositionSizingMethod(str, enum.Enum):
    """Position sizing algorithms"""
    FIXED_PERCENT = "fixed_percent"
    VOLATILITY_BASED = "volatility_based"
    KELLY_CRITERION = "kelly_criterion"
    FIXED_FRACTIONAL = "fixed_fractional"
    ATR_BASED = "atr_based"


class RiskLimits(Base):
    """Risk limits configuration per account"""
    __tablename__ = "risk_limits"

    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(String(50), ForeignKey("accounts.account_id"), nullable=False, index=True)
    limit_type = Column(SQLEnum(RiskLimitType), nullable=False)
    
    # Limit values
    max_position_size = Column(Numeric(15, 2), nullable=True)  # Maximum position size per trade
    max_daily_loss = Column(Numeric(15, 2), nullable=True)     # Maximum daily loss amount
    max_drawdown_percent = Column(Numeric(5, 2), nullable=True)  # Maximum drawdown percentage
    max_exposure_percent = Column(Numeric(5, 2), nullable=True)  # Maximum exposure per symbol/currency
    max_leverage = Column(Numeric(10, 2), nullable=True)       # Maximum leverage ratio
    var_confidence = Column(Numeric(5, 4), nullable=True)      # VaR confidence level (0.95, 0.99)
    var_limit = Column(Numeric(15, 2), nullable=True)          # VaR limit amount
    
    # Position sizing configuration
    risk_percent_per_trade = Column(Numeric(5, 2), default=Decimal('2.0'))  # Risk per trade (%)
    position_sizing_method = Column(SQLEnum(PositionSizingMethod), default=PositionSizingMethod.FIXED_PERCENT)
    
    # Metadata
    symbol = Column(String(20), nullable=True)  # Symbol-specific limits (null for account-wide)
    currency = Column(String(10), nullable=True)  # Currency-specific limits
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    account = relationship("Account", back_populates="risk_limits")
    risk_events = relationship("RiskEvent", back_populates="risk_limit")


class AccountMetrics(Base):
    """Real-time account metrics and risk calculations"""
    __tablename__ = "account_metrics"

    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(String(50), ForeignKey("accounts.account_id"), nullable=False, index=True)
    
    # Account values
    equity = Column(Numeric(15, 2), nullable=False)
    balance = Column(Numeric(15, 2), nullable=False)
    margin_used = Column(Numeric(15, 2), nullable=False)
    margin_free = Column(Numeric(15, 2), nullable=False)
    margin_level = Column(Numeric(10, 2), nullable=False)
    
    # Risk metrics
    current_drawdown = Column(Numeric(15, 2), default=Decimal('0'))
    max_drawdown = Column(Numeric(15, 2), default=Decimal('0'))
    daily_pnl = Column(Numeric(15, 2), default=Decimal('0'))
    unrealized_pnl = Column(Numeric(15, 2), default=Decimal('0'))
    realized_pnl = Column(Numeric(15, 2), default=Decimal('0'))
    
    # Position metrics
    total_positions = Column(Integer, default=0)
    long_positions = Column(Integer, default=0)
    short_positions = Column(Integer, default=0)
    total_exposure = Column(Numeric(15, 2), default=Decimal('0'))
    
    # Risk calculations
    var_1day = Column(Numeric(15, 2), nullable=True)  # 1-day Value at Risk
    var_5day = Column(Numeric(15, 2), nullable=True)  # 5-day Value at Risk
    risk_score = Column(Numeric(5, 2), default=Decimal('0'))  # Overall risk score (0-100)
    risk_status = Column(SQLEnum(RiskStatus), default=RiskStatus.SAFE)
    
    # Timestamps
    calculation_time = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    account = relationship("Account", back_populates="account_metrics")


class DrawdownHistory(Base):
    """Historical drawdown tracking"""
    __tablename__ = "drawdown_history"

    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(String(50), ForeignKey("accounts.account_id"), nullable=False, index=True)
    
    # Drawdown data
    peak_equity = Column(Numeric(15, 2), nullable=False)
    trough_equity = Column(Numeric(15, 2), nullable=False)
    drawdown_amount = Column(Numeric(15, 2), nullable=False)
    drawdown_percent = Column(Numeric(5, 2), nullable=False)
    
    # Duration
    peak_date = Column(DateTime(timezone=True), nullable=False)
    trough_date = Column(DateTime(timezone=True), nullable=False)
    recovery_date = Column(DateTime(timezone=True), nullable=True)
    duration_days = Column(Integer, nullable=True)
    
    # Status
    is_recovered = Column(Boolean, default=False)
    is_max_drawdown = Column(Boolean, default=False)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    account = relationship("Account", back_populates="drawdown_history")


class RiskEvent(Base):
    """Risk events and limit breaches"""
    __tablename__ = "risk_events"

    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(String(50), ForeignKey("accounts.account_id"), nullable=False, index=True)
    risk_limit_id = Column(Integer, ForeignKey("risk_limits.id"), nullable=True)
    
    # Event details
    event_type = Column(SQLEnum(RiskLimitType), nullable=False)
    risk_status = Column(SQLEnum(RiskStatus), nullable=False)
    
    # Values
    current_value = Column(Numeric(15, 2), nullable=False)
    limit_value = Column(Numeric(15, 2), nullable=False)
    breach_amount = Column(Numeric(15, 2), nullable=True)
    
    # Context
    symbol = Column(String(20), nullable=True)
    trade_id = Column(Integer, ForeignKey("trades.id"), nullable=True)
    position_ticket = Column(String(50), nullable=True)
    
    # Actions taken
    action_taken = Column(String(200), nullable=True)  # Description of automated action
    is_resolved = Column(Boolean, default=False)
    resolution_time = Column(DateTime(timezone=True), nullable=True)
    
    # Metadata
    message = Column(Text, nullable=True)
    severity = Column(Integer, default=1)  # 1=Low, 2=Medium, 3=High, 4=Critical
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    account = relationship("Account", back_populates="risk_events")
    risk_limit = relationship("RiskLimits", back_populates="risk_events")
    trade = relationship("Trade", back_populates="risk_events")


class DailyRiskSummary(Base):
    """Daily risk summary and statistics"""
    __tablename__ = "daily_risk_summary"

    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(String(50), ForeignKey("accounts.account_id"), nullable=False, index=True)
    summary_date = Column(Date, nullable=False, index=True)
    
    # Daily metrics
    starting_equity = Column(Numeric(15, 2), nullable=False)
    ending_equity = Column(Numeric(15, 2), nullable=False)
    daily_pnl = Column(Numeric(15, 2), nullable=False)
    daily_return_percent = Column(Numeric(8, 4), nullable=False)
    
    # Risk metrics
    max_drawdown = Column(Numeric(15, 2), nullable=False)
    max_exposure = Column(Numeric(15, 2), nullable=False)
    avg_position_size = Column(Numeric(15, 2), nullable=False)
    max_position_size = Column(Numeric(15, 2), nullable=False)
    
    # Trading activity
    total_trades = Column(Integer, default=0)
    winning_trades = Column(Integer, default=0)
    losing_trades = Column(Integer, default=0)
    win_rate = Column(Numeric(5, 2), default=Decimal('0'))
    
    # Risk events
    risk_events_count = Column(Integer, default=0)
    limit_breaches = Column(Integer, default=0)
    emergency_stops = Column(Integer, default=0)
    
    # Volatility
    daily_volatility = Column(Numeric(8, 4), nullable=True)
    var_1day = Column(Numeric(15, 2), nullable=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    account = relationship("Account", back_populates="daily_risk_summaries")


class PositionRisk(Base):
    """Position-level risk metrics"""
    __tablename__ = "position_risk"

    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(String(50), ForeignKey("accounts.account_id"), nullable=False, index=True)
    position_ticket = Column(String(50), nullable=False, index=True)
    symbol = Column(String(20), nullable=False, index=True)
    
    # Position details
    volume = Column(Numeric(15, 2), nullable=False)
    open_price = Column(Numeric(15, 5), nullable=False)
    current_price = Column(Numeric(15, 5), nullable=False)
    unrealized_pnl = Column(Numeric(15, 2), nullable=False)
    
    # Risk metrics
    position_value = Column(Numeric(15, 2), nullable=False)
    risk_amount = Column(Numeric(15, 2), nullable=False)  # Amount at risk (to stop loss)
    risk_percent = Column(Numeric(5, 2), nullable=False)  # Risk as % of account
    
    # Stop loss and take profit
    stop_loss = Column(Numeric(15, 5), nullable=True)
    take_profit = Column(Numeric(15, 5), nullable=True)
    stop_loss_distance = Column(Numeric(15, 5), nullable=True)  # Distance in price
    stop_loss_pips = Column(Integer, nullable=True)  # Distance in pips
    
    # Volatility and correlation
    daily_volatility = Column(Numeric(8, 4), nullable=True)
    beta = Column(Numeric(8, 4), nullable=True)  # Beta to portfolio/market
    correlation_score = Column(Numeric(8, 4), nullable=True)  # Correlation to other positions
    
    # Time metrics
    position_age_hours = Column(Integer, default=0)
    last_updated = Column(DateTime(timezone=True), server_default=func.now())
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    account = relationship("Account", back_populates="position_risks")


# Add relationships to existing models
def add_risk_relationships():
    """Add risk management relationships to existing models"""
    from app.models.trading import Account, Trade
    
    # Account relationships
    Account.risk_limits = relationship("RiskLimits", back_populates="account")
    Account.account_metrics = relationship("AccountMetrics", back_populates="account")
    Account.drawdown_history = relationship("DrawdownHistory", back_populates="account")
    Account.risk_events = relationship("RiskEvent", back_populates="account")
    Account.daily_risk_summaries = relationship("DailyRiskSummary", back_populates="account")
    Account.position_risks = relationship("PositionRisk", back_populates="account")
    
    # Trade relationships
    Trade.risk_events = relationship("RiskEvent", back_populates="trade")
