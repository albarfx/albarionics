"""
Execution Quality and Slippage Monitoring Models for Real-World Trading Operations.
Tracks trade execution quality, slippage analysis, and execution performance metrics.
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


class ExecutionVenue(str, Enum):
    """Execution venue types."""
    BROKER_A = "broker_a"
    BROKER_B = "broker_b"
    ECN = "ecn"
    STP = "stp"
    MARKET_MAKER = "market_maker"
    DARK_POOL = "dark_pool"


class ExecutionQuality(str, Enum):
    """Execution quality ratings."""
    EXCELLENT = "excellent"    # Slippage < 0.1 pips
    GOOD = "good"             # Slippage 0.1-0.5 pips
    FAIR = "fair"             # Slippage 0.5-1.0 pips
    POOR = "poor"             # Slippage 1.0-2.0 pips
    VERY_POOR = "very_poor"   # Slippage > 2.0 pips


class OrderType(str, Enum):
    """Order types for execution analysis."""
    MARKET = "market"
    LIMIT = "limit"
    STOP = "stop"
    STOP_LIMIT = "stop_limit"


class TradeExecution(Base):
    """Individual trade execution record with detailed execution metrics."""
    __tablename__ = "trade_executions"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    trade_id = Column(String(50), nullable=False, index=True)
    account_id = Column(String(50), nullable=False, index=True)
    
    # Basic execution details
    symbol = Column(String(20), nullable=False, index=True)
    order_type = Column(SQLEnum(OrderType), nullable=False)
    side = Column(String(10), nullable=False)  # buy, sell
    volume = Column(Numeric(10, 2), nullable=False)
    
    # Price information
    requested_price = Column(Numeric(10, 5), nullable=True)  # NULL for market orders
    executed_price = Column(Numeric(10, 5), nullable=False)
    market_price_at_request = Column(Numeric(10, 5), nullable=False)
    market_price_at_execution = Column(Numeric(10, 5), nullable=False)
    
    # Slippage calculations
    price_slippage = Column(Numeric(10, 5), nullable=False)  # executed - requested
    market_slippage = Column(Numeric(10, 5), nullable=False)  # executed - market_at_request
    slippage_pips = Column(Numeric(8, 2), nullable=False)
    slippage_bps = Column(Numeric(8, 2), nullable=False)  # basis points
    
    # Timing information
    order_timestamp = Column(DateTime(timezone=True), nullable=False)
    execution_timestamp = Column(DateTime(timezone=True), nullable=False)
    execution_latency_ms = Column(Integer, nullable=False)
    
    # Execution venue and quality
    execution_venue = Column(SQLEnum(ExecutionVenue), nullable=False)
    execution_quality = Column(SQLEnum(ExecutionQuality), nullable=False)
    
    # Market conditions at execution
    bid_price = Column(Numeric(10, 5), nullable=True)
    ask_price = Column(Numeric(10, 5), nullable=True)
    spread = Column(Numeric(10, 5), nullable=True)
    market_volatility = Column(Numeric(8, 4), nullable=True)  # ATR or similar
    
    # Execution costs
    commission = Column(Numeric(10, 2), default=0)
    swap = Column(Numeric(10, 2), default=0)
    total_cost = Column(Numeric(10, 2), nullable=False)
    
    # Quality metrics
    fill_ratio = Column(Numeric(5, 4), default=1.0)  # Partial fills
    reject_count = Column(Integer, default=0)
    requote_count = Column(Integer, default=0)
    
    # Additional metadata
    execution_metadata = Column(JSONB, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    slippage_analysis = relationship("SlippageAnalysis", back_populates="execution")


class SlippageAnalysis(Base):
    """Detailed slippage analysis for trade executions."""
    __tablename__ = "slippage_analysis"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    execution_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    
    # Analysis period
    analysis_date = Column(DateTime(timezone=True), nullable=False, index=True)
    symbol = Column(String(20), nullable=False, index=True)
    account_id = Column(String(50), nullable=False, index=True)
    
    # Slippage statistics
    avg_slippage_pips = Column(Numeric(8, 2), nullable=False)
    median_slippage_pips = Column(Numeric(8, 2), nullable=False)
    max_slippage_pips = Column(Numeric(8, 2), nullable=False)
    min_slippage_pips = Column(Numeric(8, 2), nullable=False)
    std_slippage_pips = Column(Numeric(8, 2), nullable=False)
    
    # Slippage distribution
    positive_slippage_count = Column(Integer, default=0)  # Favorable slippage
    negative_slippage_count = Column(Integer, default=0)  # Unfavorable slippage
    zero_slippage_count = Column(Integer, default=0)
    
    # Quality distribution
    excellent_executions = Column(Integer, default=0)
    good_executions = Column(Integer, default=0)
    fair_executions = Column(Integer, default=0)
    poor_executions = Column(Integer, default=0)
    very_poor_executions = Column(Integer, default=0)
    
    # Market impact analysis
    market_impact_bps = Column(Numeric(8, 2), nullable=True)
    timing_cost_bps = Column(Numeric(8, 2), nullable=True)
    opportunity_cost_bps = Column(Numeric(8, 2), nullable=True)
    
    # Execution efficiency metrics
    execution_shortfall = Column(Numeric(10, 2), nullable=True)  # Implementation shortfall
    arrival_price_slippage = Column(Numeric(8, 2), nullable=True)
    decision_price_slippage = Column(Numeric(8, 2), nullable=True)
    
    # Sample size
    total_executions = Column(Integer, nullable=False)
    total_volume = Column(Numeric(15, 2), nullable=False)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    execution = relationship("TradeExecution", back_populates="slippage_analysis")


class ExecutionBenchmark(Base):
    """Execution benchmarks for different symbols and market conditions."""
    __tablename__ = "execution_benchmarks"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Benchmark scope
    symbol = Column(String(20), nullable=False, index=True)
    order_type = Column(SQLEnum(OrderType), nullable=False)
    execution_venue = Column(SQLEnum(ExecutionVenue), nullable=False)
    
    # Market condition categories
    volatility_regime = Column(String(20), nullable=False)  # low, medium, high
    liquidity_regime = Column(String(20), nullable=False)   # low, medium, high
    session_type = Column(String(20), nullable=False)       # london, new_york, tokyo, etc.
    
    # Benchmark metrics
    benchmark_slippage_pips = Column(Numeric(8, 2), nullable=False)
    benchmark_latency_ms = Column(Integer, nullable=False)
    benchmark_fill_ratio = Column(Numeric(5, 4), nullable=False)
    benchmark_reject_rate = Column(Numeric(5, 4), nullable=False)
    
    # Percentile thresholds
    p25_slippage = Column(Numeric(8, 2), nullable=False)
    p50_slippage = Column(Numeric(8, 2), nullable=False)
    p75_slippage = Column(Numeric(8, 2), nullable=False)
    p90_slippage = Column(Numeric(8, 2), nullable=False)
    p95_slippage = Column(Numeric(8, 2), nullable=False)
    
    # Sample statistics
    sample_size = Column(Integer, nullable=False)
    last_updated = Column(DateTime(timezone=True), nullable=False)
    
    # Validity period
    valid_from = Column(DateTime(timezone=True), nullable=False)
    valid_until = Column(DateTime(timezone=True), nullable=True)
    
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class ExecutionAlert(Base):
    """Alerts for poor execution quality or unusual slippage."""
    __tablename__ = "execution_alerts"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    execution_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    
    # Alert details
    alert_type = Column(String(50), nullable=False, index=True)  # high_slippage, poor_fill, etc.
    severity = Column(String(20), nullable=False)  # low, medium, high, critical
    
    # Alert conditions
    threshold_value = Column(Numeric(10, 4), nullable=False)
    actual_value = Column(Numeric(10, 4), nullable=False)
    deviation_percentage = Column(Numeric(8, 2), nullable=False)
    
    # Context information
    symbol = Column(String(20), nullable=False, index=True)
    account_id = Column(String(50), nullable=False, index=True)
    execution_venue = Column(SQLEnum(ExecutionVenue), nullable=False)
    
    # Alert status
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


class VenuePerformance(Base):
    """Performance metrics for different execution venues."""
    __tablename__ = "venue_performance"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Venue identification
    execution_venue = Column(SQLEnum(ExecutionVenue), nullable=False, index=True)
    symbol = Column(String(20), nullable=False, index=True)
    
    # Performance period
    performance_date = Column(DateTime(timezone=True), nullable=False, index=True)
    period_type = Column(String(20), nullable=False)  # daily, weekly, monthly
    
    # Volume and trade statistics
    total_trades = Column(Integer, nullable=False)
    total_volume = Column(Numeric(15, 2), nullable=False)
    avg_trade_size = Column(Numeric(10, 2), nullable=False)
    
    # Execution quality metrics
    avg_slippage_pips = Column(Numeric(8, 2), nullable=False)
    median_slippage_pips = Column(Numeric(8, 2), nullable=False)
    worst_slippage_pips = Column(Numeric(8, 2), nullable=False)
    best_slippage_pips = Column(Numeric(8, 2), nullable=False)
    
    # Latency metrics
    avg_latency_ms = Column(Integer, nullable=False)
    median_latency_ms = Column(Integer, nullable=False)
    p95_latency_ms = Column(Integer, nullable=False)
    p99_latency_ms = Column(Integer, nullable=False)
    
    # Fill quality
    avg_fill_ratio = Column(Numeric(5, 4), nullable=False)
    reject_rate = Column(Numeric(5, 4), nullable=False)
    requote_rate = Column(Numeric(5, 4), nullable=False)
    
    # Cost analysis
    total_commission = Column(Numeric(12, 2), nullable=False)
    total_spread_cost = Column(Numeric(12, 2), nullable=False)
    total_slippage_cost = Column(Numeric(12, 2), nullable=False)
    
    # Quality distribution
    excellent_percentage = Column(Numeric(5, 2), nullable=False)
    good_percentage = Column(Numeric(5, 2), nullable=False)
    fair_percentage = Column(Numeric(5, 2), nullable=False)
    poor_percentage = Column(Numeric(5, 2), nullable=False)
    very_poor_percentage = Column(Numeric(5, 2), nullable=False)
    
    # Ranking metrics
    venue_rank = Column(Integer, nullable=True)  # Rank among all venues for this symbol
    performance_score = Column(Numeric(8, 4), nullable=False)  # Composite score
    
    # Market conditions context
    avg_volatility = Column(Numeric(8, 4), nullable=True)
    avg_spread = Column(Numeric(8, 4), nullable=True)
    market_sessions_covered = Column(String(100), nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class ExecutionCostAnalysis(Base):
    """Detailed execution cost analysis including market impact and timing costs."""
    __tablename__ = "execution_cost_analysis"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    execution_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    
    # Analysis details
    analysis_timestamp = Column(DateTime(timezone=True), nullable=False)
    symbol = Column(String(20), nullable=False, index=True)
    account_id = Column(String(50), nullable=False, index=True)
    
    # Cost components (in basis points)
    market_impact_cost = Column(Numeric(8, 2), nullable=False)
    timing_cost = Column(Numeric(8, 2), nullable=False)
    opportunity_cost = Column(Numeric(8, 2), nullable=False)
    commission_cost = Column(Numeric(8, 2), nullable=False)
    spread_cost = Column(Numeric(8, 2), nullable=False)
    
    # Total costs
    total_explicit_cost = Column(Numeric(8, 2), nullable=False)  # Commission + spread
    total_implicit_cost = Column(Numeric(8, 2), nullable=False)  # Market impact + timing
    total_execution_cost = Column(Numeric(8, 2), nullable=False)  # All costs combined
    
    # Implementation shortfall components
    arrival_price = Column(Numeric(10, 5), nullable=False)
    decision_price = Column(Numeric(10, 5), nullable=False)
    execution_price = Column(Numeric(10, 5), nullable=False)
    
    # Shortfall analysis
    decision_shortfall = Column(Numeric(8, 2), nullable=False)  # decision - arrival
    execution_shortfall = Column(Numeric(8, 2), nullable=False)  # execution - decision
    total_shortfall = Column(Numeric(8, 2), nullable=False)     # execution - arrival
    
    # Market conditions during execution
    pre_trade_volatility = Column(Numeric(8, 4), nullable=True)
    post_trade_volatility = Column(Numeric(8, 4), nullable=True)
    market_participation_rate = Column(Numeric(5, 4), nullable=True)  # Our volume / market volume
    
    # Benchmark comparison
    benchmark_cost = Column(Numeric(8, 2), nullable=True)
    cost_vs_benchmark = Column(Numeric(8, 2), nullable=True)
    
    # Quality assessment
    cost_efficiency_score = Column(Numeric(5, 2), nullable=False)  # 0-100 scale
    execution_alpha = Column(Numeric(8, 2), nullable=True)  # Outperformance vs benchmark
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
