"""
Dynamic Position Sizing Models for Real-World Trading Operations.
Provides intelligent position sizing based on market conditions, volatility, and risk metrics.
"""

from sqlalchemy import Column, String, Numeric, DateTime, Boolean, Integer, Text, Enum as SQLEnum
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import uuid
from datetime import datetime
from enum import Enum
from typing import Optional

from app.core.database import Base


class VolatilityRegime(str, Enum):
    """Market volatility regime classifications."""
    VERY_LOW = "very_low"      # VIX < 12, ATR < 0.5%
    LOW = "low"                # VIX 12-16, ATR 0.5-0.8%
    NORMAL = "normal"          # VIX 16-20, ATR 0.8-1.2%
    HIGH = "high"              # VIX 20-30, ATR 1.2-2.0%
    VERY_HIGH = "very_high"    # VIX > 30, ATR > 2.0%


class LiquidityRegime(str, Enum):
    """Market liquidity regime classifications."""
    VERY_LOW = "very_low"      # Spread > 3x normal, low volume
    LOW = "low"                # Spread 2-3x normal
    NORMAL = "normal"          # Normal spread and volume
    HIGH = "high"              # Tight spreads, high volume
    VERY_HIGH = "very_high"    # Very tight spreads, very high volume


class SizingMethod(str, Enum):
    """Position sizing methodologies."""
    FIXED_PERCENT = "fixed_percent"           # Fixed percentage of equity
    VOLATILITY_ADJUSTED = "volatility_adjusted"  # Adjusted for volatility
    ATR_BASED = "atr_based"                  # Based on Average True Range
    KELLY_CRITERION = "kelly_criterion"       # Optimal Kelly sizing
    VAR_BASED = "var_based"                  # Value at Risk based
    LIQUIDITY_ADJUSTED = "liquidity_adjusted"  # Adjusted for liquidity
    CORRELATION_ADJUSTED = "correlation_adjusted"  # Portfolio correlation adjusted
    DYNAMIC_COMPOSITE = "dynamic_composite"   # Composite of multiple methods


class MarketCondition(Base):
    """Real-time market condition assessment for position sizing."""
    __tablename__ = "market_conditions"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    symbol = Column(String(20), nullable=False, index=True)
    
    # Timestamp
    assessment_time = Column(DateTime(timezone=True), nullable=False, index=True)
    
    # Volatility metrics
    current_volatility = Column(Numeric(8, 4), nullable=False)  # Current volatility %
    atr_14 = Column(Numeric(10, 5), nullable=False)            # 14-period ATR
    atr_normalized = Column(Numeric(8, 4), nullable=False)     # ATR as % of price
    volatility_percentile = Column(Numeric(5, 2), nullable=False)  # Historical percentile
    volatility_regime = Column(SQLEnum(VolatilityRegime), nullable=False)
    
    # Liquidity metrics
    bid_ask_spread = Column(Numeric(10, 5), nullable=False)
    spread_normalized = Column(Numeric(8, 4), nullable=False)  # Spread as % of price
    average_volume = Column(Numeric(15, 2), nullable=False)    # Recent average volume
    volume_percentile = Column(Numeric(5, 2), nullable=False) # Volume percentile
    liquidity_regime = Column(SQLEnum(LiquidityRegime), nullable=False)
    
    # Market microstructure
    order_book_depth = Column(Numeric(15, 2), nullable=True)   # Total depth
    market_impact_estimate = Column(Numeric(8, 4), nullable=True)  # Expected impact %
    
    # Trend and momentum
    trend_strength = Column(Numeric(5, 2), nullable=True)      # -100 to +100
    momentum_score = Column(Numeric(5, 2), nullable=True)      # -100 to +100
    
    # Risk metrics
    correlation_risk = Column(Numeric(5, 4), nullable=True)    # Portfolio correlation
    concentration_risk = Column(Numeric(5, 2), nullable=True) # Position concentration %
    
    # Session information
    trading_session = Column(String(20), nullable=False)       # london, new_york, etc.
    session_liquidity_factor = Column(Numeric(5, 4), nullable=False, default=1.0)
    
    # Metadata
    data_quality_score = Column(Numeric(5, 2), nullable=False, default=100.0)
    metadata = Column(JSONB, nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    position_sizes = relationship("DynamicPositionSize", back_populates="market_condition")


class PositionSizingRule(Base):
    """Configurable position sizing rules based on market conditions."""
    __tablename__ = "position_sizing_rules"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    rule_name = Column(String(100), nullable=False, index=True)
    
    # Rule scope
    symbol_pattern = Column(String(50), nullable=True)         # Pattern to match symbols
    account_pattern = Column(String(50), nullable=True)        # Pattern to match accounts
    
    # Market condition filters
    volatility_regime_filter = Column(String(100), nullable=True)  # JSON array of regimes
    liquidity_regime_filter = Column(String(100), nullable=True)   # JSON array of regimes
    session_filter = Column(String(100), nullable=True)            # JSON array of sessions
    
    # Sizing methodology
    primary_method = Column(SQLEnum(SizingMethod), nullable=False)
    fallback_method = Column(SQLEnum(SizingMethod), nullable=True)
    
    # Base sizing parameters
    base_risk_percent = Column(Numeric(5, 2), nullable=False, default=1.0)  # Base risk %
    max_position_percent = Column(Numeric(5, 2), nullable=False, default=10.0)  # Max position %
    min_position_size = Column(Numeric(10, 2), nullable=False, default=0.01)    # Min size
    max_position_size = Column(Numeric(10, 2), nullable=False, default=100.0)   # Max size
    
    # Volatility adjustments
    volatility_multiplier = Column(Numeric(5, 4), nullable=False, default=1.0)
    volatility_floor = Column(Numeric(8, 4), nullable=False, default=0.005)     # Min volatility
    volatility_ceiling = Column(Numeric(8, 4), nullable=False, default=0.10)    # Max volatility
    
    # Liquidity adjustments
    liquidity_multiplier = Column(Numeric(5, 4), nullable=False, default=1.0)
    min_liquidity_threshold = Column(Numeric(8, 4), nullable=False, default=0.001)
    
    # Risk adjustments
    correlation_penalty = Column(Numeric(5, 4), nullable=False, default=0.0)    # Penalty factor
    concentration_limit = Column(Numeric(5, 2), nullable=False, default=25.0)   # Max concentration %
    
    # Time-based adjustments
    session_multipliers = Column(JSONB, nullable=True)      # Session-specific multipliers
    time_decay_factor = Column(Numeric(5, 4), nullable=True)  # Intraday decay
    
    # Rule status and priority
    priority = Column(Integer, default=0)                   # Higher priority = applied first
    is_active = Column(Boolean, default=True)
    
    # Metadata
    description = Column(Text, nullable=True)
    created_by = Column(String(100), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    position_sizes = relationship("DynamicPositionSize", back_populates="sizing_rule")


class DynamicPositionSize(Base):
    """Calculated dynamic position sizes based on market conditions."""
    __tablename__ = "dynamic_position_sizes"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Request details
    account_id = Column(String(50), nullable=False, index=True)
    symbol = Column(String(20), nullable=False, index=True)
    side = Column(String(10), nullable=False)               # buy, sell
    
    # Market condition reference
    market_condition_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    sizing_rule_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    
    # Calculation inputs
    account_equity = Column(Numeric(15, 2), nullable=False)
    risk_amount = Column(Numeric(12, 2), nullable=False)    # Dollar risk amount
    stop_distance_pips = Column(Numeric(8, 2), nullable=True)  # Stop loss distance
    entry_price = Column(Numeric(10, 5), nullable=True)
    
    # Sizing methodology used
    sizing_method = Column(SQLEnum(SizingMethod), nullable=False)
    
    # Base calculations
    base_position_size = Column(Numeric(10, 2), nullable=False)
    
    # Adjustment factors
    volatility_adjustment = Column(Numeric(5, 4), nullable=False, default=1.0)
    liquidity_adjustment = Column(Numeric(5, 4), nullable=False, default=1.0)
    correlation_adjustment = Column(Numeric(5, 4), nullable=False, default=1.0)
    session_adjustment = Column(Numeric(5, 4), nullable=False, default=1.0)
    risk_adjustment = Column(Numeric(5, 4), nullable=False, default=1.0)
    
    # Final calculations
    adjusted_position_size = Column(Numeric(10, 2), nullable=False)
    final_position_size = Column(Numeric(10, 2), nullable=False)    # After limits applied
    
    # Risk metrics
    position_risk_percent = Column(Numeric(5, 2), nullable=False)   # % of equity at risk
    position_value_percent = Column(Numeric(5, 2), nullable=False)  # % of equity in position
    expected_volatility = Column(Numeric(8, 4), nullable=False)     # Expected daily volatility
    
    # Quality metrics
    confidence_score = Column(Numeric(5, 2), nullable=False, default=100.0)  # Calculation confidence
    data_freshness_score = Column(Numeric(5, 2), nullable=False, default=100.0)  # Data recency
    
    # Calculation details
    calculation_method_details = Column(JSONB, nullable=True)
    adjustment_breakdown = Column(JSONB, nullable=True)
    
    # Timestamps
    calculated_at = Column(DateTime(timezone=True), nullable=False, index=True)
    valid_until = Column(DateTime(timezone=True), nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    market_condition = relationship("MarketCondition", back_populates="position_sizes")
    sizing_rule = relationship("PositionSizingRule", back_populates="position_sizes")


class VolatilityModel(Base):
    """Volatility models for different symbols and timeframes."""
    __tablename__ = "volatility_models"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    symbol = Column(String(20), nullable=False, index=True)
    
    # Model details
    model_type = Column(String(50), nullable=False)         # GARCH, EWMA, Historical, etc.
    timeframe = Column(String(10), nullable=False)          # 1D, 1H, etc.
    lookback_periods = Column(Integer, nullable=False)      # Number of periods used
    
    # Current volatility estimates
    current_volatility = Column(Numeric(8, 4), nullable=False)      # Current estimate
    volatility_forecast_1d = Column(Numeric(8, 4), nullable=True)   # 1-day forecast
    volatility_forecast_7d = Column(Numeric(8, 4), nullable=True)   # 7-day forecast
    volatility_forecast_30d = Column(Numeric(8, 4), nullable=True)  # 30-day forecast
    
    # Model parameters
    model_parameters = Column(JSONB, nullable=True)         # Model-specific parameters
    
    # Model quality metrics
    model_accuracy = Column(Numeric(5, 2), nullable=True)   # Historical accuracy %
    last_calibration = Column(DateTime(timezone=True), nullable=True)
    calibration_frequency_hours = Column(Integer, default=24)
    
    # Volatility regime classification
    volatility_percentile_30d = Column(Numeric(5, 2), nullable=True)
    volatility_percentile_90d = Column(Numeric(5, 2), nullable=True)
    volatility_percentile_1y = Column(Numeric(5, 2), nullable=True)
    
    # Status
    is_active = Column(Boolean, default=True)
    last_updated = Column(DateTime(timezone=True), nullable=False)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class LiquidityModel(Base):
    """Liquidity models for market impact estimation."""
    __tablename__ = "liquidity_models"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    symbol = Column(String(20), nullable=False, index=True)
    
    # Model details
    model_type = Column(String(50), nullable=False)         # Linear, Square-root, etc.
    calibration_period_days = Column(Integer, nullable=False, default=30)
    
    # Market impact parameters
    temporary_impact_coefficient = Column(Numeric(10, 6), nullable=False)
    permanent_impact_coefficient = Column(Numeric(10, 6), nullable=False)
    
    # Liquidity metrics
    average_daily_volume = Column(Numeric(15, 2), nullable=False)
    average_spread_bps = Column(Numeric(8, 2), nullable=False)
    market_depth_estimate = Column(Numeric(15, 2), nullable=True)
    
    # Impact thresholds (as % of ADV)
    low_impact_threshold = Column(Numeric(5, 4), nullable=False, default=0.01)    # 1% of ADV
    medium_impact_threshold = Column(Numeric(5, 4), nullable=False, default=0.05) # 5% of ADV
    high_impact_threshold = Column(Numeric(5, 4), nullable=False, default=0.10)   # 10% of ADV
    
    # Session-specific adjustments
    session_liquidity_factors = Column(JSONB, nullable=True)  # Multipliers by session
    
    # Model quality
    model_r_squared = Column(Numeric(5, 4), nullable=True)   # Model fit quality
    prediction_error = Column(Numeric(8, 4), nullable=True)  # Average prediction error
    
    # Status
    is_active = Column(Boolean, default=True)
    last_calibration = Column(DateTime(timezone=True), nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class PositionSizingAlert(Base):
    """Alerts for position sizing anomalies or risk conditions."""
    __tablename__ = "position_sizing_alerts"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    position_size_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    
    # Alert details
    alert_type = Column(String(50), nullable=False, index=True)  # oversized, high_risk, etc.
    severity = Column(String(20), nullable=False)               # low, medium, high, critical
    
    # Alert conditions
    threshold_value = Column(Numeric(10, 4), nullable=False)
    actual_value = Column(Numeric(10, 4), nullable=False)
    risk_level = Column(String(20), nullable=False)             # acceptable, elevated, high, extreme
    
    # Context
    symbol = Column(String(20), nullable=False, index=True)
    account_id = Column(String(50), nullable=False, index=True)
    
    # Alert message and recommendations
    alert_message = Column(Text, nullable=False)
    recommended_action = Column(Text, nullable=True)
    alternative_size = Column(Numeric(10, 2), nullable=True)    # Suggested alternative size
    
    # Status
    is_acknowledged = Column(Boolean, default=False)
    acknowledged_by = Column(String(100), nullable=True)
    acknowledged_at = Column(DateTime(timezone=True), nullable=True)
    
    # Resolution
    is_resolved = Column(Boolean, default=False)
    resolution_notes = Column(Text, nullable=True)
    resolved_by = Column(String(100), nullable=True)
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    
    # Metadata
    alert_metadata = Column(JSONB, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class PositionSizingPerformance(Base):
    """Performance tracking for position sizing decisions."""
    __tablename__ = "position_sizing_performance"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    position_size_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    
    # Trade outcome
    trade_id = Column(String(50), nullable=False, index=True)
    actual_position_size = Column(Numeric(10, 2), nullable=False)
    entry_price = Column(Numeric(10, 5), nullable=False)
    exit_price = Column(Numeric(10, 5), nullable=True)
    
    # Performance metrics
    realized_pnl = Column(Numeric(12, 2), nullable=True)
    realized_return_percent = Column(Numeric(8, 4), nullable=True)
    max_adverse_excursion = Column(Numeric(8, 4), nullable=True)    # MAE %
    max_favorable_excursion = Column(Numeric(8, 4), nullable=True)  # MFE %
    
    # Risk-adjusted metrics
    sharpe_ratio = Column(Numeric(8, 4), nullable=True)
    sortino_ratio = Column(Numeric(8, 4), nullable=True)
    calmar_ratio = Column(Numeric(8, 4), nullable=True)
    
    # Sizing effectiveness
    optimal_size_estimate = Column(Numeric(10, 2), nullable=True)   # Retrospective optimal size
    sizing_efficiency = Column(Numeric(5, 2), nullable=True)        # Actual vs optimal %
    
    # Market condition validation
    predicted_volatility = Column(Numeric(8, 4), nullable=False)
    realized_volatility = Column(Numeric(8, 4), nullable=True)
    volatility_forecast_accuracy = Column(Numeric(5, 2), nullable=True)
    
    # Trade duration
    trade_duration_hours = Column(Numeric(8, 2), nullable=True)
    
    # Status
    is_trade_closed = Column(Boolean, default=False)
    
    # Timestamps
    trade_entry_time = Column(DateTime(timezone=True), nullable=False)
    trade_exit_time = Column(DateTime(timezone=True), nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
