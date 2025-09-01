"""
Performance Analytics Database Models

Comprehensive performance analysis models for trading system including:
- Real-time P&L calculations with attribution analysis
- Performance metrics (Sharpe, Sortino, Calmar ratios)
- Trade analysis and statistics with detailed breakdowns
- Benchmark comparisons and relative performance
- Risk-adjusted return calculations
"""

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Dict, List, Optional, Any
from uuid import UUID, uuid4

from sqlalchemy import Column, String, DateTime, Numeric, Integer, Boolean, Text, JSON, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID as PostgresUUID
from sqlalchemy.orm import relationship
from sqlalchemy.ext.declarative import declarative_base

from app.core.database import Base


class PerformancePeriod(str, Enum):
    """Performance calculation periods"""
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"
    YEARLY = "yearly"
    INCEPTION = "inception"


class BenchmarkType(str, Enum):
    """Benchmark comparison types"""
    MARKET_INDEX = "market_index"
    RISK_FREE_RATE = "risk_free_rate"
    CUSTOM_PORTFOLIO = "custom_portfolio"
    PEER_STRATEGY = "peer_strategy"


class TradeClassification(str, Enum):
    """Trade classification for analysis"""
    WINNING = "winning"
    LOSING = "losing"
    BREAKEVEN = "breakeven"


class PerformanceMetrics(Base):
    """
    Comprehensive performance metrics calculation and storage
    
    Stores calculated performance metrics including returns, ratios,
    and risk-adjusted measures for different time periods.
    """
    __tablename__ = "performance_metrics"

    id = Column(PostgresUUID(as_uuid=True), primary_key=True, default=uuid4)
    account_id = Column(PostgresUUID(as_uuid=True), ForeignKey("accounts.id"), nullable=False)
    strategy_id = Column(PostgresUUID(as_uuid=True), ForeignKey("strategies.id"), nullable=True)
    
    # Time period information
    period_type = Column(String(20), nullable=False)  # PerformancePeriod enum
    start_date = Column(DateTime, nullable=False)
    end_date = Column(DateTime, nullable=False)
    
    # Basic return metrics
    total_return = Column(Numeric(15, 6), nullable=False)  # Total return percentage
    annualized_return = Column(Numeric(15, 6), nullable=False)  # Annualized return
    cumulative_return = Column(Numeric(15, 6), nullable=False)  # Cumulative return
    
    # Volatility metrics
    volatility = Column(Numeric(15, 6), nullable=False)  # Annualized volatility
    downside_volatility = Column(Numeric(15, 6), nullable=False)  # Downside deviation
    
    # Risk-adjusted ratios
    sharpe_ratio = Column(Numeric(15, 6), nullable=True)  # Sharpe ratio
    sortino_ratio = Column(Numeric(15, 6), nullable=True)  # Sortino ratio
    calmar_ratio = Column(Numeric(15, 6), nullable=True)  # Calmar ratio
    information_ratio = Column(Numeric(15, 6), nullable=True)  # Information ratio
    treynor_ratio = Column(Numeric(15, 6), nullable=True)  # Treynor ratio
    
    # Drawdown metrics
    max_drawdown = Column(Numeric(15, 6), nullable=False)  # Maximum drawdown
    max_drawdown_duration = Column(Integer, nullable=False)  # Days in max drawdown
    current_drawdown = Column(Numeric(15, 6), nullable=False)  # Current drawdown
    
    # Win/Loss statistics
    win_rate = Column(Numeric(15, 6), nullable=False)  # Percentage of winning trades
    profit_factor = Column(Numeric(15, 6), nullable=False)  # Gross profit / Gross loss
    average_win = Column(Numeric(15, 6), nullable=False)  # Average winning trade
    average_loss = Column(Numeric(15, 6), nullable=False)  # Average losing trade
    largest_win = Column(Numeric(15, 6), nullable=False)  # Largest winning trade
    largest_loss = Column(Numeric(15, 6), nullable=False)  # Largest losing trade
    
    # Trade statistics
    total_trades = Column(Integer, nullable=False)  # Total number of trades
    winning_trades = Column(Integer, nullable=False)  # Number of winning trades
    losing_trades = Column(Integer, nullable=False)  # Number of losing trades
    
    # Portfolio metrics
    beta = Column(Numeric(15, 6), nullable=True)  # Beta vs benchmark
    alpha = Column(Numeric(15, 6), nullable=True)  # Alpha vs benchmark
    correlation = Column(Numeric(15, 6), nullable=True)  # Correlation with benchmark
    tracking_error = Column(Numeric(15, 6), nullable=True)  # Tracking error
    
    # Additional metrics
    var_95 = Column(Numeric(15, 6), nullable=True)  # 95% Value at Risk
    expected_shortfall_95 = Column(Numeric(15, 6), nullable=True)  # 95% Expected Shortfall
    skewness = Column(Numeric(15, 6), nullable=True)  # Return distribution skewness
    kurtosis = Column(Numeric(15, 6), nullable=True)  # Return distribution kurtosis
    
    # Calculation metadata
    calculation_timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    risk_free_rate = Column(Numeric(15, 6), nullable=True)  # Risk-free rate used
    benchmark_return = Column(Numeric(15, 6), nullable=True)  # Benchmark return
    
    # Relationships
    account = relationship("Account", back_populates="performance_metrics")
    strategy = relationship("Strategy", back_populates="performance_metrics")

    __table_args__ = (
        Index("idx_performance_metrics_account_period", "account_id", "period_type"),
        Index("idx_performance_metrics_strategy_period", "strategy_id", "period_type"),
        Index("idx_performance_metrics_dates", "start_date", "end_date"),
        Index("idx_performance_metrics_timestamp", "calculation_timestamp"),
    )


class TradeAnalysis(Base):
    """
    Detailed trade-by-trade analysis and statistics
    
    Provides comprehensive analysis of individual trades including
    performance attribution, holding periods, and classification.
    """
    __tablename__ = "trade_analysis"

    id = Column(PostgresUUID(as_uuid=True), primary_key=True, default=uuid4)
    trade_id = Column(PostgresUUID(as_uuid=True), ForeignKey("trades.id"), nullable=False)
    account_id = Column(PostgresUUID(as_uuid=True), ForeignKey("accounts.id"), nullable=False)
    strategy_id = Column(PostgresUUID(as_uuid=True), ForeignKey("strategies.id"), nullable=True)
    
    # Trade classification
    classification = Column(String(20), nullable=False)  # TradeClassification enum
    
    # P&L analysis
    gross_pnl = Column(Numeric(15, 2), nullable=False)  # Gross P&L
    net_pnl = Column(Numeric(15, 2), nullable=False)  # Net P&L after costs
    commission = Column(Numeric(15, 2), nullable=False)  # Commission paid
    swap = Column(Numeric(15, 2), nullable=False)  # Swap/rollover costs
    
    # Return analysis
    return_pct = Column(Numeric(15, 6), nullable=False)  # Return percentage
    return_annualized = Column(Numeric(15, 6), nullable=False)  # Annualized return
    
    # Risk metrics
    max_adverse_excursion = Column(Numeric(15, 2), nullable=False)  # MAE
    max_favorable_excursion = Column(Numeric(15, 2), nullable=False)  # MFE
    risk_reward_ratio = Column(Numeric(15, 6), nullable=False)  # Risk/reward ratio
    
    # Timing analysis
    holding_period_hours = Column(Numeric(15, 2), nullable=False)  # Holding period in hours
    entry_efficiency = Column(Numeric(15, 6), nullable=False)  # Entry timing efficiency
    exit_efficiency = Column(Numeric(15, 6), nullable=False)  # Exit timing efficiency
    
    # Market conditions
    market_volatility = Column(Numeric(15, 6), nullable=True)  # Market volatility during trade
    market_trend = Column(String(20), nullable=True)  # Market trend (up/down/sideways)
    
    # Performance attribution
    alpha_contribution = Column(Numeric(15, 6), nullable=True)  # Alpha contribution
    beta_contribution = Column(Numeric(15, 6), nullable=True)  # Beta contribution
    
    # Analysis metadata
    analysis_timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationships
    trade = relationship("Trade", back_populates="analysis")
    account = relationship("Account", back_populates="trade_analyses")
    strategy = relationship("Strategy", back_populates="trade_analyses")

    __table_args__ = (
        Index("idx_trade_analysis_trade", "trade_id"),
        Index("idx_trade_analysis_account", "account_id"),
        Index("idx_trade_analysis_strategy", "strategy_id"),
        Index("idx_trade_analysis_classification", "classification"),
        Index("idx_trade_analysis_timestamp", "analysis_timestamp"),
    )


class BenchmarkData(Base):
    """
    Benchmark data for performance comparison
    
    Stores benchmark returns and metrics for comparison
    with portfolio and strategy performance.
    """
    __tablename__ = "benchmark_data"

    id = Column(PostgresUUID(as_uuid=True), primary_key=True, default=uuid4)
    
    # Benchmark identification
    name = Column(String(100), nullable=False)  # Benchmark name
    symbol = Column(String(20), nullable=False)  # Benchmark symbol/ticker
    benchmark_type = Column(String(30), nullable=False)  # BenchmarkType enum
    description = Column(Text, nullable=True)  # Benchmark description
    
    # Time series data
    date = Column(DateTime, nullable=False)  # Date of the data point
    price = Column(Numeric(15, 6), nullable=False)  # Benchmark price/level
    return_1d = Column(Numeric(15, 6), nullable=False)  # 1-day return
    return_1w = Column(Numeric(15, 6), nullable=True)  # 1-week return
    return_1m = Column(Numeric(15, 6), nullable=True)  # 1-month return
    return_3m = Column(Numeric(15, 6), nullable=True)  # 3-month return
    return_1y = Column(Numeric(15, 6), nullable=True)  # 1-year return
    
    # Benchmark metrics
    volatility = Column(Numeric(15, 6), nullable=True)  # Benchmark volatility
    sharpe_ratio = Column(Numeric(15, 6), nullable=True)  # Benchmark Sharpe ratio
    max_drawdown = Column(Numeric(15, 6), nullable=True)  # Benchmark max drawdown
    
    # Data metadata
    data_source = Column(String(50), nullable=True)  # Data source
    last_updated = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationships
    comparisons = relationship("PerformanceComparison", back_populates="benchmark")

    __table_args__ = (
        Index("idx_benchmark_data_symbol_date", "symbol", "date"),
        Index("idx_benchmark_data_type", "benchmark_type"),
        Index("idx_benchmark_data_updated", "last_updated"),
    )


class PerformanceComparison(Base):
    """
    Performance comparison against benchmarks
    
    Stores comparative analysis between portfolio/strategy
    performance and various benchmarks.
    """
    __tablename__ = "performance_comparisons"

    id = Column(PostgresUUID(as_uuid=True), primary_key=True, default=uuid4)
    account_id = Column(PostgresUUID(as_uuid=True), ForeignKey("accounts.id"), nullable=False)
    strategy_id = Column(PostgresUUID(as_uuid=True), ForeignKey("strategies.id"), nullable=True)
    benchmark_id = Column(PostgresUUID(as_uuid=True), ForeignKey("benchmark_data.id"), nullable=False)
    
    # Comparison period
    period_type = Column(String(20), nullable=False)  # PerformancePeriod enum
    start_date = Column(DateTime, nullable=False)
    end_date = Column(DateTime, nullable=False)
    
    # Return comparison
    portfolio_return = Column(Numeric(15, 6), nullable=False)  # Portfolio return
    benchmark_return = Column(Numeric(15, 6), nullable=False)  # Benchmark return
    excess_return = Column(Numeric(15, 6), nullable=False)  # Excess return
    
    # Risk comparison
    portfolio_volatility = Column(Numeric(15, 6), nullable=False)  # Portfolio volatility
    benchmark_volatility = Column(Numeric(15, 6), nullable=False)  # Benchmark volatility
    tracking_error = Column(Numeric(15, 6), nullable=False)  # Tracking error
    
    # Risk-adjusted metrics
    information_ratio = Column(Numeric(15, 6), nullable=False)  # Information ratio
    beta = Column(Numeric(15, 6), nullable=False)  # Beta vs benchmark
    alpha = Column(Numeric(15, 6), nullable=False)  # Alpha vs benchmark
    correlation = Column(Numeric(15, 6), nullable=False)  # Correlation
    
    # Relative performance
    outperformance_days = Column(Integer, nullable=False)  # Days of outperformance
    total_days = Column(Integer, nullable=False)  # Total comparison days
    outperformance_ratio = Column(Numeric(15, 6), nullable=False)  # Outperformance ratio
    
    # Drawdown comparison
    portfolio_max_drawdown = Column(Numeric(15, 6), nullable=False)  # Portfolio max DD
    benchmark_max_drawdown = Column(Numeric(15, 6), nullable=False)  # Benchmark max DD
    relative_drawdown = Column(Numeric(15, 6), nullable=False)  # Relative drawdown
    
    # Comparison metadata
    comparison_timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationships
    account = relationship("Account", back_populates="performance_comparisons")
    strategy = relationship("Strategy", back_populates="performance_comparisons")
    benchmark = relationship("BenchmarkData", back_populates="comparisons")

    __table_args__ = (
        Index("idx_performance_comparison_account", "account_id"),
        Index("idx_performance_comparison_strategy", "strategy_id"),
        Index("idx_performance_comparison_benchmark", "benchmark_id"),
        Index("idx_performance_comparison_period", "period_type", "start_date", "end_date"),
        Index("idx_performance_comparison_timestamp", "comparison_timestamp"),
    )


class PerformanceAttribution(Base):
    """
    Performance attribution analysis
    
    Breaks down portfolio performance into various contributing
    factors for detailed analysis and understanding.
    """
    __tablename__ = "performance_attribution"

    id = Column(PostgresUUID(as_uuid=True), primary_key=True, default=uuid4)
    account_id = Column(PostgresUUID(as_uuid=True), ForeignKey("accounts.id"), nullable=False)
    strategy_id = Column(PostgresUUID(as_uuid=True), ForeignKey("strategies.id"), nullable=True)
    
    # Attribution period
    period_type = Column(String(20), nullable=False)  # PerformancePeriod enum
    start_date = Column(DateTime, nullable=False)
    end_date = Column(DateTime, nullable=False)
    
    # Total performance breakdown
    total_return = Column(Numeric(15, 6), nullable=False)  # Total portfolio return
    
    # Asset allocation attribution
    allocation_effect = Column(Numeric(15, 6), nullable=False)  # Asset allocation effect
    selection_effect = Column(Numeric(15, 6), nullable=False)  # Security selection effect
    interaction_effect = Column(Numeric(15, 6), nullable=False)  # Interaction effect
    
    # Factor attribution
    market_return = Column(Numeric(15, 6), nullable=False)  # Market return contribution
    sector_allocation = Column(Numeric(15, 6), nullable=False)  # Sector allocation effect
    security_selection = Column(Numeric(15, 6), nullable=False)  # Security selection effect
    currency_effect = Column(Numeric(15, 6), nullable=True)  # Currency effect
    
    # Risk factor attribution
    systematic_risk = Column(Numeric(15, 6), nullable=False)  # Systematic risk contribution
    idiosyncratic_risk = Column(Numeric(15, 6), nullable=False)  # Idiosyncratic risk
    
    # Detailed attribution by asset
    attribution_details = Column(JSON, nullable=True)  # Detailed attribution breakdown
    
    # Attribution metadata
    attribution_timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationships
    account = relationship("Account", back_populates="performance_attributions")
    strategy = relationship("Strategy", back_populates="performance_attributions")

    __table_args__ = (
        Index("idx_performance_attribution_account", "account_id"),
        Index("idx_performance_attribution_strategy", "strategy_id"),
        Index("idx_performance_attribution_period", "period_type", "start_date", "end_date"),
        Index("idx_performance_attribution_timestamp", "attribution_timestamp"),
    )


class PerformanceSummary(Base):
    """
    Performance summary dashboard data
    
    Aggregated performance data for quick dashboard views
    and summary reporting across different time periods.
    """
    __tablename__ = "performance_summaries"

    id = Column(PostgresUUID(as_uuid=True), primary_key=True, default=uuid4)
    account_id = Column(PostgresUUID(as_uuid=True), ForeignKey("accounts.id"), nullable=False)
    strategy_id = Column(PostgresUUID(as_uuid=True), ForeignKey("strategies.id"), nullable=True)
    
    # Summary period
    summary_date = Column(DateTime, nullable=False)  # Date of summary
    
    # Key performance indicators
    total_pnl = Column(Numeric(15, 2), nullable=False)  # Total P&L
    total_return_pct = Column(Numeric(15, 6), nullable=False)  # Total return %
    sharpe_ratio = Column(Numeric(15, 6), nullable=True)  # Sharpe ratio
    max_drawdown = Column(Numeric(15, 6), nullable=False)  # Maximum drawdown
    win_rate = Column(Numeric(15, 6), nullable=False)  # Win rate
    
    # Period returns
    return_1d = Column(Numeric(15, 6), nullable=True)  # 1-day return
    return_1w = Column(Numeric(15, 6), nullable=True)  # 1-week return
    return_1m = Column(Numeric(15, 6), nullable=True)  # 1-month return
    return_3m = Column(Numeric(15, 6), nullable=True)  # 3-month return
    return_6m = Column(Numeric(15, 6), nullable=True)  # 6-month return
    return_1y = Column(Numeric(15, 6), nullable=True)  # 1-year return
    return_ytd = Column(Numeric(15, 6), nullable=True)  # Year-to-date return
    return_inception = Column(Numeric(15, 6), nullable=True)  # Inception return
    
    # Trade statistics
    total_trades = Column(Integer, nullable=False)  # Total trades
    winning_trades = Column(Integer, nullable=False)  # Winning trades
    losing_trades = Column(Integer, nullable=False)  # Losing trades
    average_trade = Column(Numeric(15, 2), nullable=False)  # Average trade P&L
    
    # Risk metrics
    volatility = Column(Numeric(15, 6), nullable=False)  # Volatility
    var_95 = Column(Numeric(15, 6), nullable=True)  # 95% VaR
    current_drawdown = Column(Numeric(15, 6), nullable=False)  # Current drawdown
    
    # Benchmark comparison
    benchmark_excess_return = Column(Numeric(15, 6), nullable=True)  # Excess vs benchmark
    information_ratio = Column(Numeric(15, 6), nullable=True)  # Information ratio
    
    # Summary metadata
    last_updated = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationships
    account = relationship("Account", back_populates="performance_summaries")
    strategy = relationship("Strategy", back_populates="performance_summaries")

    __table_args__ = (
        Index("idx_performance_summary_account_date", "account_id", "summary_date"),
        Index("idx_performance_summary_strategy_date", "strategy_id", "summary_date"),
        Index("idx_performance_summary_updated", "last_updated"),
    )
