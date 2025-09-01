"""
Advanced Risk Management Models

This module defines database models for advanced risk management features including
VaR calculations, correlation analysis, stress testing, and portfolio risk analytics.
"""

from datetime import datetime, date
from decimal import Decimal
from enum import Enum
from typing import Optional, Dict, Any
from sqlalchemy import (
    Column, Integer, String, DateTime, Date, Numeric, Boolean, Text, 
    ForeignKey, JSON, BigInteger, Index, UniqueConstraint
)
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func
import uuid

from app.core.database import Base


class VaRMethod(str, Enum):
    """Value at Risk calculation methods"""
    HISTORICAL = "historical"
    MONTE_CARLO = "monte_carlo"
    PARAMETRIC = "parametric"
    CORNISH_FISHER = "cornish_fisher"


class StressTestType(str, Enum):
    """Stress test scenario types"""
    HISTORICAL = "historical"
    HYPOTHETICAL = "hypothetical"
    MONTE_CARLO = "monte_carlo"
    CORRELATION_BREAKDOWN = "correlation_breakdown"
    LIQUIDITY_STRESS = "liquidity_stress"


class RiskHorizon(str, Enum):
    """Risk calculation time horizons"""
    INTRADAY = "intraday"
    ONE_DAY = "1d"
    FIVE_DAY = "5d"
    TEN_DAY = "10d"
    TWENTY_DAY = "20d"
    MONTHLY = "1m"
    QUARTERLY = "3m"


class VaRCalculation(Base):
    """
    Value at Risk calculations with multiple methodologies
    """
    __tablename__ = "var_calculations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    account_id = Column(String(50), ForeignKey("accounts.account_id"), nullable=False)
    portfolio_id = Column(UUID(as_uuid=True), ForeignKey("strategies.id"), nullable=True)
    
    # Calculation parameters
    method = Column(String(20), nullable=False)  # VaRMethod enum
    confidence_level = Column(Numeric(5, 4), nullable=False)  # 0.95, 0.99, etc.
    time_horizon = Column(String(10), nullable=False)  # RiskHorizon enum
    lookback_days = Column(Integer, nullable=False, default=252)
    
    # VaR results
    var_amount = Column(Numeric(15, 2), nullable=False)
    var_percentage = Column(Numeric(8, 4), nullable=False)
    expected_shortfall = Column(Numeric(15, 2), nullable=True)  # Conditional VaR
    
    # Portfolio context
    portfolio_value = Column(Numeric(15, 2), nullable=False)
    currency = Column(String(10), nullable=False, default="USD")
    
    # Statistical details
    volatility = Column(Numeric(8, 4), nullable=True)
    skewness = Column(Numeric(8, 4), nullable=True)
    kurtosis = Column(Numeric(8, 4), nullable=True)
    worst_case_scenario = Column(Numeric(15, 2), nullable=True)
    
    # Monte Carlo specific
    simulation_runs = Column(Integer, nullable=True)
    random_seed = Column(Integer, nullable=True)
    
    # Validation metrics
    kupiec_test_pvalue = Column(Numeric(8, 6), nullable=True)  # Backtesting p-value
    violation_ratio = Column(Numeric(5, 4), nullable=True)  # Actual vs expected violations
    
    # Metadata
    calculation_time = Column(DateTime, nullable=False, default=datetime.utcnow)
    data_start_date = Column(Date, nullable=False)
    data_end_date = Column(Date, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    account = relationship("Account", back_populates="var_calculations")
    strategy = relationship("Strategy", back_populates="var_calculations")
    component_vars = relationship("ComponentVaR", back_populates="var_calculation", cascade="all, delete-orphan")

    # Indexes
    __table_args__ = (
        Index('idx_var_account_date', 'account_id', 'calculation_time'),
        Index('idx_var_method_confidence', 'method', 'confidence_level'),
        Index('idx_var_horizon', 'time_horizon'),
    )

    def __repr__(self):
        return f"<VaRCalculation(id={self.id}, method='{self.method}', var_amount={self.var_amount})>"


class ComponentVaR(Base):
    """
    Component VaR analysis - risk contribution by position/asset
    """
    __tablename__ = "component_var"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    var_calculation_id = Column(UUID(as_uuid=True), ForeignKey("var_calculations.id"), nullable=False)
    
    # Position/Asset identification
    symbol = Column(String(20), nullable=False)
    position_id = Column(String(50), nullable=True)
    asset_class = Column(String(50), nullable=True)
    
    # Risk contribution
    component_var = Column(Numeric(15, 2), nullable=False)
    marginal_var = Column(Numeric(15, 2), nullable=False)
    incremental_var = Column(Numeric(15, 2), nullable=False)
    
    # Position details
    position_value = Column(Numeric(15, 2), nullable=False)
    weight = Column(Numeric(8, 6), nullable=False)  # Portfolio weight
    
    # Risk metrics
    standalone_var = Column(Numeric(15, 2), nullable=False)
    diversification_benefit = Column(Numeric(15, 2), nullable=False)
    correlation_contribution = Column(Numeric(8, 4), nullable=False)
    
    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    var_calculation = relationship("VaRCalculation", back_populates="component_vars")

    # Indexes
    __table_args__ = (
        Index('idx_component_var_symbol', 'symbol'),
        Index('idx_component_var_calculation', 'var_calculation_id'),
    )

    def __repr__(self):
        return f"<ComponentVaR(symbol='{self.symbol}', component_var={self.component_var})>"


class CorrelationMatrix(Base):
    """
    Correlation matrices for portfolio risk analysis
    """
    __tablename__ = "correlation_matrices"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    account_id = Column(String(50), ForeignKey("accounts.account_id"), nullable=False)
    
    # Matrix parameters
    calculation_date = Column(Date, nullable=False)
    lookback_days = Column(Integer, nullable=False, default=60)
    frequency = Column(String(10), nullable=False, default="daily")  # daily, weekly, monthly
    
    # Matrix data
    symbols = Column(JSON, nullable=False)  # List of symbols in matrix
    correlation_data = Column(JSON, nullable=False)  # Correlation matrix as nested dict
    eigenvalues = Column(JSON, nullable=True)  # Principal component eigenvalues
    eigenvectors = Column(JSON, nullable=True)  # Principal component eigenvectors
    
    # Matrix statistics
    avg_correlation = Column(Numeric(8, 4), nullable=False)
    max_correlation = Column(Numeric(8, 4), nullable=False)
    min_correlation = Column(Numeric(8, 4), nullable=False)
    condition_number = Column(Numeric(12, 6), nullable=True)  # Matrix conditioning
    
    # Risk metrics
    portfolio_variance = Column(Numeric(12, 8), nullable=True)
    diversification_ratio = Column(Numeric(8, 4), nullable=True)
    effective_assets = Column(Numeric(8, 2), nullable=True)  # Effective number of assets
    
    # Metadata
    data_start_date = Column(Date, nullable=False)
    data_end_date = Column(Date, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    account = relationship("Account", back_populates="correlation_matrices")
    correlation_changes = relationship("CorrelationChange", back_populates="correlation_matrix", cascade="all, delete-orphan")

    # Indexes
    __table_args__ = (
        Index('idx_correlation_account_date', 'account_id', 'calculation_date'),
        Index('idx_correlation_lookback', 'lookback_days'),
    )

    def __repr__(self):
        return f"<CorrelationMatrix(id={self.id}, date={self.calculation_date}, symbols={len(self.symbols)})>"


class CorrelationChange(Base):
    """
    Significant correlation changes and alerts
    """
    __tablename__ = "correlation_changes"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    correlation_matrix_id = Column(UUID(as_uuid=True), ForeignKey("correlation_matrices.id"), nullable=False)
    
    # Asset pair
    symbol_1 = Column(String(20), nullable=False)
    symbol_2 = Column(String(20), nullable=False)
    
    # Correlation change
    previous_correlation = Column(Numeric(8, 4), nullable=False)
    current_correlation = Column(Numeric(8, 4), nullable=False)
    correlation_change = Column(Numeric(8, 4), nullable=False)
    change_percentage = Column(Numeric(8, 4), nullable=False)
    
    # Significance
    is_significant = Column(Boolean, nullable=False, default=False)
    significance_threshold = Column(Numeric(8, 4), nullable=False, default=Decimal("0.1"))
    
    # Risk impact
    portfolio_impact = Column(Numeric(15, 2), nullable=True)
    var_impact = Column(Numeric(15, 2), nullable=True)
    
    # Metadata
    detection_date = Column(DateTime, nullable=False, default=datetime.utcnow)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    correlation_matrix = relationship("CorrelationMatrix", back_populates="correlation_changes")

    # Indexes
    __table_args__ = (
        Index('idx_correlation_change_symbols', 'symbol_1', 'symbol_2'),
        Index('idx_correlation_change_significant', 'is_significant'),
    )

    def __repr__(self):
        return f"<CorrelationChange({self.symbol_1}-{self.symbol_2}: {self.correlation_change:.4f})>"


class StressTest(Base):
    """
    Stress testing scenarios and results
    """
    __tablename__ = "stress_tests"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    account_id = Column(String(50), ForeignKey("accounts.account_id"), nullable=False)
    portfolio_id = Column(UUID(as_uuid=True), ForeignKey("strategies.id"), nullable=True)
    
    # Test configuration
    test_name = Column(String(100), nullable=False)
    test_type = Column(String(20), nullable=False)  # StressTestType enum
    description = Column(Text, nullable=True)
    
    # Scenario definition
    scenario_parameters = Column(JSON, nullable=False)  # Shock parameters
    historical_period = Column(String(50), nullable=True)  # e.g., "2008-crisis", "covid-2020"
    
    # Portfolio context
    portfolio_value = Column(Numeric(15, 2), nullable=False)
    positions = Column(JSON, nullable=False)  # Position details at test time
    
    # Results
    stressed_portfolio_value = Column(Numeric(15, 2), nullable=False)
    total_loss = Column(Numeric(15, 2), nullable=False)
    loss_percentage = Column(Numeric(8, 4), nullable=False)
    
    # Risk metrics
    stressed_var = Column(Numeric(15, 2), nullable=True)
    tail_expectation = Column(Numeric(15, 2), nullable=True)
    recovery_time_estimate = Column(Integer, nullable=True)  # Days
    
    # Execution details
    execution_time = Column(DateTime, nullable=False, default=datetime.utcnow)
    computation_time_ms = Column(Integer, nullable=True)
    
    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    created_by = Column(String(100), nullable=True)
    
    # Relationships
    account = relationship("Account", back_populates="stress_tests")
    strategy = relationship("Strategy", back_populates="stress_tests")
    stress_results = relationship("StressTestResult", back_populates="stress_test", cascade="all, delete-orphan")

    # Indexes
    __table_args__ = (
        Index('idx_stress_test_account', 'account_id'),
        Index('idx_stress_test_type', 'test_type'),
        Index('idx_stress_test_execution', 'execution_time'),
    )

    def __repr__(self):
        return f"<StressTest(name='{self.test_name}', loss={self.loss_percentage:.2f}%)>"


class StressTestResult(Base):
    """
    Detailed stress test results by position/asset
    """
    __tablename__ = "stress_test_results"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    stress_test_id = Column(UUID(as_uuid=True), ForeignKey("stress_tests.id"), nullable=False)
    
    # Position identification
    symbol = Column(String(20), nullable=False)
    position_id = Column(String(50), nullable=True)
    asset_class = Column(String(50), nullable=True)
    
    # Pre-stress values
    original_value = Column(Numeric(15, 2), nullable=False)
    original_price = Column(Numeric(15, 8), nullable=False)
    position_size = Column(Numeric(15, 2), nullable=False)
    
    # Stress scenario impact
    price_shock = Column(Numeric(8, 4), nullable=False)  # Percentage shock
    stressed_price = Column(Numeric(15, 8), nullable=False)
    stressed_value = Column(Numeric(15, 2), nullable=False)
    
    # Loss calculation
    position_loss = Column(Numeric(15, 2), nullable=False)
    loss_percentage = Column(Numeric(8, 4), nullable=False)
    contribution_to_total = Column(Numeric(8, 4), nullable=False)
    
    # Risk metrics
    liquidity_impact = Column(Numeric(8, 4), nullable=True)
    correlation_impact = Column(Numeric(8, 4), nullable=True)
    
    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    stress_test = relationship("StressTest", back_populates="stress_results")

    # Indexes
    __table_args__ = (
        Index('idx_stress_result_symbol', 'symbol'),
        Index('idx_stress_result_test', 'stress_test_id'),
    )

    def __repr__(self):
        return f"<StressTestResult(symbol='{self.symbol}', loss={self.loss_percentage:.2f}%)>"


class RiskScenario(Base):
    """
    Predefined risk scenarios for stress testing
    """
    __tablename__ = "risk_scenarios"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Scenario identification
    name = Column(String(100), nullable=False, unique=True)
    category = Column(String(50), nullable=False)  # market_crash, currency_crisis, etc.
    description = Column(Text, nullable=True)
    
    # Scenario parameters
    asset_shocks = Column(JSON, nullable=False)  # Asset-specific shocks
    correlation_changes = Column(JSON, nullable=True)  # Correlation matrix changes
    volatility_multipliers = Column(JSON, nullable=True)  # Volatility scaling factors
    
    # Historical context
    historical_period = Column(String(50), nullable=True)
    historical_start_date = Column(Date, nullable=True)
    historical_end_date = Column(Date, nullable=True)
    
    # Scenario characteristics
    severity_level = Column(Integer, nullable=False, default=3)  # 1-5 scale
    probability_estimate = Column(Numeric(5, 4), nullable=True)  # Subjective probability
    expected_duration_days = Column(Integer, nullable=True)
    
    # Usage tracking
    usage_count = Column(Integer, default=0)
    last_used = Column(DateTime, nullable=True)
    
    # Metadata
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = Column(String(100), nullable=True)

    # Indexes
    __table_args__ = (
        Index('idx_risk_scenario_category', 'category'),
        Index('idx_risk_scenario_severity', 'severity_level'),
        Index('idx_risk_scenario_active', 'is_active'),
    )

    def __repr__(self):
        return f"<RiskScenario(name='{self.name}', severity={self.severity_level})>"


class PortfolioRiskMetrics(Base):
    """
    Comprehensive portfolio risk metrics and analytics
    """
    __tablename__ = "portfolio_risk_metrics"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    account_id = Column(String(50), ForeignKey("accounts.account_id"), nullable=False)
    portfolio_id = Column(UUID(as_uuid=True), ForeignKey("strategies.id"), nullable=True)
    
    # Calculation context
    calculation_date = Column(DateTime, nullable=False, default=datetime.utcnow)
    portfolio_value = Column(Numeric(15, 2), nullable=False)
    currency = Column(String(10), nullable=False, default="USD")
    
    # Basic risk metrics
    portfolio_volatility = Column(Numeric(8, 4), nullable=False)
    portfolio_beta = Column(Numeric(8, 4), nullable=True)
    tracking_error = Column(Numeric(8, 4), nullable=True)
    information_ratio = Column(Numeric(8, 4), nullable=True)
    
    # VaR metrics (multiple horizons)
    var_1d_95 = Column(Numeric(15, 2), nullable=True)
    var_1d_99 = Column(Numeric(15, 2), nullable=True)
    var_10d_95 = Column(Numeric(15, 2), nullable=True)
    var_10d_99 = Column(Numeric(15, 2), nullable=True)
    
    # Expected Shortfall
    es_1d_95 = Column(Numeric(15, 2), nullable=True)
    es_1d_99 = Column(Numeric(15, 2), nullable=True)
    
    # Concentration metrics
    herfindahl_index = Column(Numeric(8, 4), nullable=False)  # Concentration measure
    effective_positions = Column(Numeric(8, 2), nullable=False)
    largest_position_weight = Column(Numeric(8, 4), nullable=False)
    top_5_concentration = Column(Numeric(8, 4), nullable=False)
    
    # Diversification metrics
    diversification_ratio = Column(Numeric(8, 4), nullable=False)
    correlation_adjusted_var = Column(Numeric(15, 2), nullable=True)
    diversification_benefit = Column(Numeric(15, 2), nullable=False)
    
    # Tail risk metrics
    skewness = Column(Numeric(8, 4), nullable=True)
    kurtosis = Column(Numeric(8, 4), nullable=True)
    tail_ratio = Column(Numeric(8, 4), nullable=True)  # 95th/5th percentile ratio
    
    # Liquidity metrics
    avg_bid_ask_spread = Column(Numeric(8, 4), nullable=True)
    liquidity_score = Column(Numeric(8, 4), nullable=True)  # 0-100 scale
    days_to_liquidate = Column(Numeric(8, 2), nullable=True)
    
    # Performance attribution
    systematic_risk = Column(Numeric(15, 2), nullable=True)
    idiosyncratic_risk = Column(Numeric(15, 2), nullable=True)
    factor_exposures = Column(JSON, nullable=True)  # Factor loadings
    
    # Metadata
    lookback_days = Column(Integer, nullable=False, default=252)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    account = relationship("Account", back_populates="portfolio_risk_metrics")
    strategy = relationship("Strategy", back_populates="portfolio_risk_metrics")

    # Indexes
    __table_args__ = (
        Index('idx_portfolio_risk_account_date', 'account_id', 'calculation_date'),
        Index('idx_portfolio_risk_portfolio', 'portfolio_id'),
    )

    def __repr__(self):
        return f"<PortfolioRiskMetrics(account={self.account_id}, volatility={self.portfolio_volatility:.4f})>"


# Add relationships to existing models
def add_advanced_risk_relationships():
    """Add advanced risk management relationships to existing models"""
    from app.models.trading import Account
    from app.models.strategy import Strategy
    
    # Account relationships
    Account.var_calculations = relationship("VaRCalculation", back_populates="account")
    Account.correlation_matrices = relationship("CorrelationMatrix", back_populates="account")
    Account.stress_tests = relationship("StressTest", back_populates="account")
    Account.portfolio_risk_metrics = relationship("PortfolioRiskMetrics", back_populates="account")
    
    # Strategy relationships
    Strategy.var_calculations = relationship("VaRCalculation", back_populates="strategy")
    Strategy.stress_tests = relationship("StressTest", back_populates="strategy")
    Strategy.portfolio_risk_metrics = relationship("PortfolioRiskMetrics", back_populates="strategy")
